-- GSD-Include standin: stand-in gear for a missing piece.
-- A slot in a set can list two or three items instead of one:   head = {'Nyame Helm', 'Malignance Chapeau'}
-- GearSwap then wears the first one you own and can reach (inventory or Mog Wardrobes 1-8), so a piece left in your safe or on
-- another character leaves no empty slot. If none of them is with you, the first one listed stays (as before). 'empty' in a list
-- always counts as there (wear nothing). Item tables work too: {{name = "Moonlight Cape", augments = {...}}, 'Mecistopins Mantle'}.
-- Picked once when your sets are made, again a few seconds after your bags are read, every 20 s (a piece you just moved), when you
-- zone, and with //gs c standin (which also says which slots use a stand-in).
-- For hand-written files: GearSwap Doctor's set check and Create never write lists.
-- Switch: gsd_settings.stand_in = false (then the first one listed is always used).

local S = function() return gsd.settings or {} end
local KEYS = {main = true, sub = true, range = true, ranged = true, ammo = true, head = true, neck = true, ear1 = true, ear2 = true,
              left_ear = true, right_ear = true, lear = true, rear = true, body = true, hands = true, ring1 = true, ring2 = true,
              left_ring = true, right_ring = true, lring = true, rring = true, back = true, waist = true, legs = true, feet = true}
local function slot_keys() return gsd.SLOT_KEYS or KEYS end

gsd.standin = {list = {}, bags_seen = false}

local function name_of(v) return type(v) == 'table' and v.name or v end

-- a plain list of names / item tables (not one item table: that has a name)
local function is_list(v)
    if type(v) ~= 'table' or v.name ~= nil or v[1] == nil then return false end
    for _, e in ipairs(v) do
        local n = name_of(e)
        if type(n) ~= 'string' or n == '' then return false end
    end
    return true
end

local function bags_read()
    for _, b in ipairs(gsd.EQUIP_BAGS or {'inventory'}) do
        local t = player and player[b]
        if type(t) == 'table' and next(t) then return true end
    end
    return false
end

-- the entry to wear: the first one with you, else the first one listed
local function pick(opts)
    if S().stand_in == false or not gsd.where_is then return opts[1] end
    for _, e in ipairs(opts) do
        local n = name_of(e)
        if n == 'empty' or gsd.where_is(e) == 'wear' then return e end
    end
    return opts[1]
end

-- walk the sets once: every list becomes its pick; the lists are kept so a re-pick can change them in place
function gsd.standin_scan(fresh)
    if fresh or not gsd.standin.list then gsd.standin.list = {} end
    if type(sets) ~= 'table' then return end
    local keys, seen, have = slot_keys(), {}, {}
    for _, e in ipairs(gsd.standin.list) do have[tostring(e.set) .. e.slot] = true end   -- (a second look only adds lists not yet known)
    local function walk(t, depth)
        if type(t) ~= 'table' or depth > 10 or seen[t] then return end
        seen[t] = true
        for k, v in pairs(t) do
            if type(k) == 'string' and keys[k] and is_list(v) and not have[tostring(t) .. k] then
                table.insert(gsd.standin.list, {set = t, slot = k, opts = v})
            elseif type(v) == 'table' and not (type(k) == 'string' and keys[k]) then
                walk(v, depth + 1)
            end
        end
    end
    walk(sets, 0)
    gsd.standin_pick()
end

-- pick again (on zone, every 20 s, //gs c standin). Returns how many slots changed.
function gsd.standin_pick()
    local changed = 0
    for _, e in ipairs(gsd.standin.list) do
        local now = pick(e.opts)
        if e.set[e.slot] ~= now then e.set[e.slot] = now changed = changed + 1 end
    end
    return changed
end

-- which slots wear a stand-in now: {"head: Malignance Chapeau (Nyame Helm not with you)", ...}, each pair once
function gsd.standin_report()
    local out, done = {}, {}
    for _, e in ipairs(gsd.standin.list) do
        local first, now = name_of(e.opts[1]), name_of(e.set[e.slot])
        if now ~= first then
            local line = e.slot .. ': ' .. tostring(now) .. ' (' .. tostring(first) .. ' not with you)'
            if not done[line] then done[line] = true out[#out + 1] = line end
        end
    end
    table.sort(out)
    return out
end

gsd.on('sets', function()
    gsd.standin.bags_seen = bags_read()
    gsd.standin_scan(true)
    gsd.standin.next = os.clock() + 20
end)

gsd.on('start', function() gsd.standin_scan() end)   -- (again once the _rules file and the features have added their sets)
gsd.on('zone', function() gsd.standin_pick() end)

-- the bags are often read a few seconds after loading: pick again then, and tell once if any stand-in is in use
gsd.on('tick', function()
    local st = gsd.standin
    if #st.list == 0 then return end
    local t = os.clock()
    if not st.bags_seen then
        if (st.next_bag or 0) > t then return end
        st.next_bag = t + 2
        if not bags_read() then return end
        st.bags_seen = true
        if gsd.standin_pick() > 0 and gsd.equip_status and not (midaction and midaction()) then gsd.call(gsd.equip_status) end
        local r = gsd.standin_report()
        if #r > 0 and S().stand_in ~= false then
            gsd.say(#r .. ' slot(s) use a stand-in piece (//gs c standin: which)')
        end
        return
    end
    if (st.next or 0) > t then return end
    st.next = t + 20
    gsd.standin_pick()                              -- (only the sets change; the next swap wears it)
end)

gsd.on('command', function(args)
    if (args[1] or ''):lower() ~= 'standin' then return nil end
    if S().stand_in == false then gsd.say('stand-in gear is off (gsd_settings.stand_in = false)') return true end
    local n = gsd.standin_pick()
    if n > 0 and gsd.equip_status and not (midaction and midaction()) then gsd.call(gsd.equip_status) end
    if #gsd.standin.list == 0 then
        gsd.say('stand-in: no slot in your sets lists more than one item')
        return true
    end
    local r = gsd.standin_report()
    if #r == 0 then
        gsd.say('stand-in: ' .. #gsd.standin.list .. ' listed slot(s), all wear their first choice')
    else
        gsd.say('stand-in pieces in use: ' .. table.concat(r, '; '))
    end
    return true
end)

table.insert(gsd.help_lines, '//gs c standin: which slots wear a stand-in (a set slot can list two items: head = {"Nyame Helm", "Malignance Chapeau"})')
table.insert(gsd.help_lines, '  (gsd_settings.stand_in = false: always the first one listed)')
