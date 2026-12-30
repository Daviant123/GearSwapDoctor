-- GSD-Include verify: a gear check after every swap, with a one-key fix (his ask 2026-12-30, "build all").
-- About a second after the library puts your idle / fighting / resting set on, it reads what you really wear (the game's own
-- equipment list) and compares it with that set. A piece that didn't go on (in the Mog Safe, a typo in its name, not your job ...)
-- shows as a red line in the on-screen box and in chat, for example "Idle: Defending Ring not worn (in your Mog Safe)", and is
-- written to data/gsd/verify_<Name>.log. Rings and earrings count on either side. Slots that are locked (Weapons mode, //gs c lock,
-- a warp ring held, Doom) are skipped. A piece written with augments is checked by its name only (augments not checked).
-- Nothing is checked during a spell or ability: only the set that stays on afterwards.
--   //gs c fix       put the set on again (what didn't go on gets another try)
--   //gs c verify    check now and say what you wear that differs from the set
-- Off switch: gsd_settings.verify = false.

local S = function() return gsd.settings or {} end
local function on() return S().verify ~= false end
local function now() return os.clock() end

local DELAY, CONFIRM, RECHECK = 0.8, 1.2, 5     -- (seconds: first look, a second look before saying anything, again while shown)

-- slot names: the library's (ring1 ...) from every spelling a set or the game uses
local CANON = {main = 'main', sub = 'sub', range = 'range', ranged = 'range', ammo = 'ammo', head = 'head', neck = 'neck',
               ear1 = 'ear1', left_ear = 'ear1', lear = 'ear1', ear2 = 'ear2', right_ear = 'ear2', rear = 'ear2', body = 'body',
               hands = 'hands', ring1 = 'ring1', left_ring = 'ring1', lring = 'ring1', ring2 = 'ring2', right_ring = 'ring2',
               rring = 'ring2', back = 'back', waist = 'waist', legs = 'legs', feet = 'feet'}
local ORDER = {'main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist',
               'legs', 'feet'}
gsd.SLOT_ORDER = ORDER
-- GearSwap's slot numbers (its disable / encumbrance tables)
local SLOT_ID = {main = 0, sub = 1, range = 2, ammo = 3, head = 4, body = 5, hands = 6, legs = 7, feet = 8, neck = 9, waist = 10,
                 ear1 = 11, ear2 = 12, ring1 = 13, ring2 = 14, back = 15}
-- the game's equipment list: slot -> the library's name
local GAME_SLOT = {main = 'main', sub = 'sub', range = 'range', ammo = 'ammo', head = 'head', neck = 'neck', left_ear = 'ear1',
                   right_ear = 'ear2', body = 'body', hands = 'hands', left_ring = 'ring1', right_ring = 'ring2', back = 'back',
                   waist = 'waist', legs = 'legs', feet = 'feet'}
-- bag numbers -> the bag's key in windower.ffxi.get_items()
local BAG = {[0] = 'inventory', [8] = 'wardrobe', [10] = 'wardrobe2', [11] = 'wardrobe3', [12] = 'wardrobe4', [13] = 'wardrobe5',
             [14] = 'wardrobe6', [15] = 'wardrobe7', [16] = 'wardrobe8'}
-- where an item sits, in game words
local FAR = {safe = 'Mog Safe', ['safe 2'] = 'Mog Safe 2', storage = 'Storage', locker = 'Mog Locker', satchel = 'Mog Satchel',
             sack = 'Mog Sack', case = 'Mog Case'}
gsd.FAR_NAMES = FAR

local V = {missing = nil, said = nil}
gsd.verify = V

------------------------------------------------------------------------------------------------ names
local function res_items()
    local r = type(gearswap) == 'table' and gearswap.res or rawget(_G, 'res')
    return r and type(r.items) == 'table' and r.items or nil
end
local function id_name(id)
    local items = res_items()
    local it = items and items[id]
    return type(it) == 'table' and (it.english or it.en) or nil
end
-- one spelling for comparing: the game's short name, any case ("Dark Ring" = "dark ring"; the long log name works too)
local function norm(n)
    if type(n) ~= 'string' then return nil end
    local idx = gsd.item_names and gsd.item_names() or {}
    return (idx[n:lower()] or n):lower()
end
local function piece_name(v)
    if type(v) == 'table' then v = v.name end
    if type(v) ~= 'string' or v == '' or v == 'empty' then return nil end
    return v
end

------------------------------------------------------------------------------------------------ what you wear
-- slot -> item name (nil: empty or not read). From the game's equipment list; GearSwap's own list if that can't be read.
function gsd.worn_now()
    local out, read = {}, false
    local w = type(windower) == 'table' and windower.ffxi
    if w and type(w.get_items) == 'function' then
        local ok, items = pcall(w.get_items)
        local eq = ok and type(items) == 'table' and items.equipment
        if type(eq) == 'table' then
            read = true
            for gslot, slot in pairs(GAME_SLOT) do
                local idx = tonumber(eq[gslot])
                local bag = tonumber(eq[gslot .. '_bag']) or 0
                if idx and idx > 0 then
                    local b = items[BAG[bag] or ''] or nil
                    local it = type(b) == 'table' and b[idx] or nil
                    if type(it) ~= 'table' then
                        local ok2, one = pcall(w.get_items, bag, idx)
                        it = ok2 and type(one) == 'table' and one or nil
                    end
                    local id = it and tonumber(it.id)
                    if id and id > 0 then out[slot] = id_name(id) or ('item ' .. id) end
                end
            end
        end
    end
    if not read then
        local eq = player and type(player.equipment) == 'table' and player.equipment
        if not eq then return nil end
        for k, v in pairs(eq) do
            local slot = CANON[k]
            local n = piece_name(v)
            if slot and n and not out[slot] then out[slot] = n end
        end
    end
    return out
end

------------------------------------------------------------------------------------------------ the set that should be on
-- The set the library equipped last for idle / fighting / resting: gsd.status_set is the one place that set is made, so a copy of
-- its answer is kept (only when it was put on: the 'worn' hook below checks it is the same set, by its name).
local made                                      -- {set, name}: the last answer of gsd.status_set
local base_status_set = gsd.status_set
gsd.status_set_plain = base_status_set          -- (for the preview: the same set without being remembered here)
if type(base_status_set) == 'function' then
    gsd.status_set = function(...)
        local s = base_status_set(...)
        if not gsd.previewing then made = {set = s, name = gsd.trail_name and gsd.trail_name() or ''} end
        return s
    end
end

local function short_label(name)                -- sets.idle.DT -> Idle DT, sets.engaged.Acc (defense PDT) -> Engaged Acc (defense PDT)
    local t = tostring(name or ''):gsub('^sets%.', '')
    local first, rest = t:match('^(%a+)(.*)$')
    if not first then return t ~= '' and t or 'Set' end
    rest = rest:gsub('^%.', ' '):gsub('%["', ' '):gsub('"%]', ''):gsub('%.', ' ')
    return first:sub(1, 1):upper() .. first:sub(2) .. rest
end

local function locked(slot)
    local id = SLOT_ID[slot]
    local gs = type(gearswap) == 'table' and gearswap or nil
    if gs and type(gs.disable_table) == 'table' and gs.disable_table[id] then return true end
    if gs and type(gs.encumbrance_table) == 'table' and gs.encumbrance_table[id] then return true end   -- (encumbered: can't change)
    if type(gsd.held) == 'table' and gsd.held[slot] then return true end
    if (slot == 'main' or slot == 'sub') and state and type(state.Weapons) == 'table' and state.Weapons.value ~= nil
        and state.Weapons.value ~= 'None' then return true end
    if slot == 'range' and gsd.ranged_locked then return true end
    return false
end

-- where a piece is, as words for the line: '' (in reach), 'in your Mog Safe', 'not in your bags'
local function where_words(name)
    if not gsd.where_is then return '' end
    local ok, w = pcall(gsd.where_is, name)
    if not ok then return '' end
    if w == 'wear' then return "in your bags: job, level or augments?" end
    if w then return 'in your ' .. (FAR[w] or w) end
    local seen = false
    for _, b in ipairs(gsd.EQUIP_BAGS or {}) do if type(player and player[b]) == 'table' and next(player[b]) then seen = true break end end
    return seen and 'not in your inventory or wardrobes' or ''
end

-- the pieces of set s you don't wear: a list of {slot, name, aug, where}. nil when what you wear can't be read.
function gsd.verify_missing(s, worn)
    if type(s) ~= 'table' then return {} end
    worn = worn or gsd.worn_now()
    if not worn then return nil end
    local want = {}
    for k, v in pairs(s) do
        local slot = type(k) == 'string' and CANON[k]
        local n = slot and piece_name(v)
        if n and not want[slot] then want[slot] = {name = n, aug = type(v) == 'table' and v.augments ~= nil} end
    end
    local out = {}
    local function miss(slot, w)
        out[#out + 1] = {slot = slot, name = w.name, aug = w.aug, where = where_words(w.name)}
    end
    for _, slot in ipairs(ORDER) do
        local w = want[slot]
        if w and not locked(slot) and slot ~= 'ear1' and slot ~= 'ear2' and slot ~= 'ring1' and slot ~= 'ring2' then
            if norm(worn[slot]) ~= norm(w.name) then miss(slot, w) end
        end
    end
    for _, pair in ipairs({{'ear1', 'ear2'}, {'ring1', 'ring2'}}) do      -- (either side counts)
        local have = {}
        for _, slot in ipairs(pair) do if worn[slot] then have[#have + 1] = norm(worn[slot]) end end
        for _, slot in ipairs(pair) do
            local w = want[slot]
            if w and not locked(slot) then
                local found = false
                for i, h in ipairs(have) do if h == norm(w.name) then table.remove(have, i) found = true break end end
                if not found then miss(slot, w) end
            end
        end
    end
    return out
end

------------------------------------------------------------------------------------------------ checking
local pending                                   -- {set, label, at, tries}
local function busy()
    if midaction and midaction() then return true end
    if gsd.stop or gsd.casting then return true end
    if gsd.alert_active and gsd.alert_active() then return true end   -- (alerts.lua holds a move's set over this one for a few seconds)
    local st = player and player.status
    if st ~= nil and st ~= 'Idle' and st ~= 'Engaged' and st ~= 'Resting' then return true end   -- (dead, in a cutscene ...)
    for _, b in ipairs({'Sleep', 'Charm', 'Petrification', 'Terror', 'Stun'}) do if gsd.buff(b) then return true end end
    return false
end

local function piece_text(m)
    local t = m.name
    local extra = {}
    if m.where ~= '' then extra[#extra + 1] = m.where end
    if m.aug then extra[#extra + 1] = 'augments not checked' end
    if #extra > 0 then t = t .. ' (' .. table.concat(extra, ', ') .. ')' end
    return t
end

local function log_line(text)
    if not io or not windower or not windower.addon_path then return end
    local who = player and player.name or 'unknown'
    local f = io.open(windower.addon_path .. 'data/gsd/verify_' .. who .. '.log', 'a')
    if not f then return end
    f:write((os.date and os.date('%Y-%m-%d %H:%M:%S') or '') .. '  ' .. text .. '\n')
    f:close()
end

local function show(label, list)
    local before = V.missing and #V.missing or 0
    if not list or #list == 0 then
        V.missing, V.label = nil, nil
        if before > 0 then gsd.call(gsd.hud_update) end
        return
    end
    V.missing, V.label = list, label
    local parts = {}
    for _, m in ipairs(list) do parts[#parts + 1] = piece_text(m) end
    local text = label .. ': ' .. table.concat(parts, '; ') .. ' not worn'
    V.told = V.told or {}
    local new = V.said == nil                   -- (//gs c verify asks again: said)
    for _, m in ipairs(list) do if not V.told[m.name] then new = true end end
    if new then                                 -- (said once per piece, whatever set it's missing from; again once it was seen worn)
        V.said = text
        for _, m in ipairs(list) do V.told[m.name] = true end
        add_to_chat(167, 'GSD: ' .. text .. ' (//gs c fix: try again)')
        log_line(text)
    end
    gsd.call(gsd.hud_update)
end

local function check(p)
    local list = gsd.verify_missing(p.set)
    if list == nil then return 'unread' end
    if V.told and type(p.set) == 'table' then   -- (a piece told about and now worn: it may be said again later)
        local still = {}
        for _, m in ipairs(list) do still[m.name] = true end
        for _, v in pairs(p.set) do
            local n = piece_name(v)
            if n and V.told[n] and not still[n] then V.told[n] = nil end
        end
    end
    if #list == 0 then show(p.label, nil) V.said = nil return 'ok' end
    if p.tries == 0 then return 'again' end     -- (a second look before saying anything: gear can come on a little late)
    show(p.label, list)
    return 'shown'
end

gsd.on('worn', function()
    if not on() then return end
    local name = gsd.trail_name and gsd.trail_name() or ''
    if made and made.name == name and type(made.set) == 'table' then
        pending = {set = made.set, label = short_label(name), at = now() + DELAY, tries = 0}
        V.expected, V.expected_label = made.set, pending.label
    else
        pending = nil                           -- (a spell's or ability's set: only the set that stays on afterwards is checked)
    end
    made = nil
end)

gsd.on('tick', function()
    if not on() then
        if V.missing then show('', nil) end
        return
    end
    local t = now()
    if not pending then
        if V.missing and V.expected and t >= (V.recheck or 0) then          -- (shown: looked at again now and then, it clears by itself)
            V.recheck = t + RECHECK
            if not busy() then
                local list = gsd.verify_missing(V.expected)
                if list and #list == 0 then show('', nil) V.said = nil end
            end
        end
        return
    end
    if t < pending.at then return end
    if busy() then
        pending.waits = (pending.waits or 0) + 1
        if pending.waits > 40 then pending = nil else pending.at = t + 0.5 end
        return
    end
    local r = check(pending)
    if r == 'again' or r == 'unread' then
        pending.tries = pending.tries + 1
        pending.at = t + CONFIRM
        if r == 'unread' and pending.tries > 4 then pending = nil end
    else
        pending = nil
        V.recheck = t + RECHECK
    end
end)

gsd.on('zone', function() V.told = nil end)

gsd.on('hud', function()
    if not on() or not V.missing or #V.missing == 0 then return nil end
    local names = {}
    for _, m in ipairs(V.missing) do
        local w = m.where:match('^in your (.+)$')
        names[#names + 1] = m.name .. ((w and not m.where:find('job, level')) and (' (' .. w .. ')') or '')
    end
    local t = 'Gear not on: ' .. table.concat(names, ', ')
    if #t > 70 then t = t:sub(1, 67) .. '...' end
    return '\\cs(255,90,90)' .. t .. '\\cr'
end)

gsd.on('command', function(args)
    local c = (args[1] or ''):lower()
    if c == 'fix' then
        if not on() then gsd.say('the gear check is off (gsd_settings.verify = false)') return true end
        if gsd.stop then gsd.say('gear swaps are stopped (//gs c stop ' .. gsd.stop .. '): //gs c stop off first') return true end
        if midaction and midaction() then gsd.say('in the middle of an action: try again after it') return true end
        local s = V.expected
        if type(s) ~= 'table' then gsd.equip_status() gsd.say('set put on again') return true end
        equip(s)
        pending = {set = s, label = V.expected_label or 'Set', at = now() + DELAY, tries = 1}   -- (looked at once more, then said)
        local far = {}
        for _, m in ipairs(V.missing or {}) do if m.where:find('^in your ') and not m.where:find('job, level') then far[#far + 1] = m.name end end
        if #far > 0 then gsd.say('set put on again; ' .. table.concat(far, ', ') .. ' must go to a wardrobe first')
        else gsd.say('set put on again') end
        return true
    elseif c == 'verify' then
        if not on() then gsd.say('the gear check is off (gsd_settings.verify = false)') return true end
        local s = V.expected
        if type(s) ~= 'table' then gsd.say('gear check: no set put on yet (//gs c update)') return true end
        local list = gsd.verify_missing(s)
        if not list then gsd.say("gear check: what you wear can't be read yet") return true end
        local aug = 0
        for _, v in pairs(s) do if type(v) == 'table' and v.augments then aug = aug + 1 end end
        if #list == 0 then
            gsd.say((V.expected_label or 'Set') .. ': every piece is on' .. (aug > 0 and (' (' .. aug .. ' with augments: names only checked)') or ''))
            show('', nil) V.said = nil
        else
            V.said = nil
            show(V.expected_label or 'Set', list)
        end
        return true
    end
end)

table.insert(gsd.help_lines, '//gs c fix: put the set on again when the gear check says a piece is missing (red line in the box)')
table.insert(gsd.help_lines, '//gs c verify: check now what you wear against the set; gsd_settings.verify = false: no gear check')
