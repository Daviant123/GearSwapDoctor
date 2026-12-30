-- GSD-Include preview: look at a set before you switch to it (his ask 2026-12-30, "build all").
-- //gs c preview <name> lists slot by slot what you wear now and what that set would put on. Pieces you can't reach show in red
-- with where they are (Mog Safe, Storage ...). Nothing is equipped, so it's safe mid-fight. The list goes in its own box for
-- 30 seconds (in chat when Windower's texts library isn't there).
--   //gs c preview              the set the library would put on now (idle / fighting / resting)
--   //gs c preview idle | engaged | resting      that set, as the library would pick it now (your modes, weapon, content ...)
--   //gs c preview Sortie | DT | Savage Blade    a set by its last name (sets.idle.Sortie, sets.engaged.DT, sets.precast.WS[...])
--   //gs c preview sets.precast.WS.Acc           a set by its whole name
--   //gs c preview off          hide the box
-- A slot the set leaves out keeps what you wear ("stays"). Off switch: gsd_settings.preview = false.

local S = function() return gsd.settings or {} end
local SHOW_FOR = 30                             -- (seconds the box stays up)
local ORDER = {'main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist',
               'legs', 'feet'}
local CANON = {main = 'main', sub = 'sub', range = 'range', ranged = 'range', ammo = 'ammo', head = 'head', neck = 'neck',
               ear1 = 'ear1', left_ear = 'ear1', lear = 'ear1', ear2 = 'ear2', right_ear = 'ear2', rear = 'ear2', body = 'body',
               hands = 'hands', ring1 = 'ring1', left_ring = 'ring1', lring = 'ring1', ring2 = 'ring2', right_ring = 'ring2',
               rring = 'ring2', back = 'back', waist = 'waist', legs = 'legs', feet = 'feet'}
local FAR = {safe = 'Mog Safe', ['safe 2'] = 'Mog Safe 2', storage = 'Storage', locker = 'Mog Locker', satchel = 'Mog Satchel',
             sack = 'Mog Sack', case = 'Mog Case'}
local RED, END = '\\cs(255,90,90)', '\\cr'

local P = {box = nil, hide_at = nil}
gsd.preview = P

local function piece(v)
    if type(v) == 'table' then v = v.name end
    if type(v) ~= 'string' or v == '' then return nil end
    return v
end
local function cut(s, n) s = tostring(s or '') if #s > n then return s:sub(1, n - 2) .. '..' end return s end

-- the library's set makers, without moving the trail the box and //gs c show read, and without the gear check remembering them
local function quietly(fn)
    local trail, now_set = gsd.trail, gsd.now_set
    gsd.previewing = true
    local ok, s = pcall(fn)
    local name = ok and gsd.trail_name and gsd.trail_name() or nil
    gsd.previewing = nil
    gsd.trail, gsd.now_set = trail, now_set
    if ok and type(s) == 'table' then return s, name end
    return nil
end

-- has gear in it (a slot key with a name)
local function has_gear(t)
    for k, v in pairs(t) do if type(k) == 'string' and CANON[k] and piece(v) then return true end end
    return false
end

-- the child of t whose key is k, any case
local function child(t, k)
    if type(t) ~= 'table' then return nil end
    if type(t[k]) == 'table' then return t[k], k end
    local kl = tostring(k):lower()
    for key, v in pairs(t) do
        if type(key) == 'string' and key:lower() == kl and type(v) == 'table' then return v, key end
    end
    return nil
end

-- "sets.precast.WS["Savage Blade"].Acc" / "precast.WS.Savage Blade" -> its parts
local function path_parts(text)
    local t = text:gsub('^sets%.', ''):gsub('^sets%[', '[')
    local out = {}
    local i = 1
    while i <= #t do
        local q, inner = t:match('^%[(["\'])(.-)%1%]', i)
        if q then
            out[#out + 1] = inner
            i = i + #inner + 4
        else
            local word = t:match('^[^%.%[]+', i)
            if word then out[#out + 1] = word i = i + #word else i = i + 1 end
        end
    end
    return out
end

local function by_path(text)
    if not text:find('[%.%[]') then return nil end
    local s, names = sets, {'sets'}
    for _, k in ipairs(path_parts(text)) do
        local key
        s, key = child(s, k)
        if not s then return nil end
        names[#names + 1] = key:match('^[%a_][%w_]*$') and ('.' .. key) or ('["' .. key .. '"]')
    end
    return s, table.concat(names)
end

-- a set by its last name: under idle / engaged first (the one you'd use now first), then anywhere (closest to the top first)
local function by_name(name)
    local st = player and player.status
    local first = st == 'Engaged' and {'engaged', 'idle'} or {'idle', 'engaged'}
    for _, top in ipairs(first) do
        local s, key = child(sets[top], name)
        if s and has_gear(s) then return s, 'sets.' .. top .. (key:match('^[%a_][%w_]*$') and ('.' .. key) or ('["' .. key .. '"]')) end
    end
    local queue, seen, n = {{sets, 'sets', 0}}, {}, 0
    local nl = name:lower()
    while #queue > 0 and n < 3000 do               -- (a search, not every tick: only when asked)
        local q = table.remove(queue, 1)
        local t, path, depth = q[1], q[2], q[3]
        if not seen[t] then
            seen[t] = true
            for k, v in pairs(t) do
                n = n + 1
                if type(v) == 'table' and type(k) == 'string' and not CANON[k] then
                    local p = path .. (k:match('^[%a_][%w_]*$') and ('.' .. k) or ('["' .. k .. '"]'))
                    if k:lower() == nl and has_gear(v) then return v, p end
                    if depth < 6 then queue[#queue + 1] = {v, p, depth + 1} end
                end
            end
        end
    end
    return nil
end

local WORDS = {
    [''] = function() return quietly(gsd.status_set_plain or gsd.status_set) end,
    idle = function() return quietly(gsd.idle_set) end,
    engaged = function() return quietly(gsd.melee_set) end, fight = function() return quietly(gsd.melee_set) end,
    melee = function() return quietly(gsd.melee_set) end, tp = function() return quietly(gsd.melee_set) end,
    resting = function() return quietly(gsd.resting_set) end,
}

function gsd.preview_find(text)
    text = tostring(text or ''):gsub('^%s+', ''):gsub('%s+$', '')
    local w = WORDS[text:lower()]
    if w then return w() end
    local s, name = by_path(text)
    if s then return s, name end
    return by_name(text)
end

-- what you wear now, slot -> name
local function wearing()
    if gsd.worn_now then
        local ok, w = pcall(gsd.worn_now)
        if ok and type(w) == 'table' then return w end
    end
    local out = {}
    for k, v in pairs(player and type(player.equipment) == 'table' and player.equipment or {}) do
        if CANON[k] and piece(v) and not out[CANON[k]] then out[CANON[k]] = piece(v) end
    end
    return out
end

local function where(name)
    if name == 'empty' or not gsd.where_is then return nil end
    local ok, w = pcall(gsd.where_is, name)
    if not ok or w == 'wear' then return nil end
    if w then return FAR[w] or w end
    local seen = false
    for _, b in ipairs(gsd.EQUIP_BAGS or {}) do if type(player and player[b]) == 'table' and next(player[b]) then seen = true break end end
    return seen and 'not in your bags' or nil      -- (bags not read yet: say nothing)
end

-- the lines: a title, then one per slot the set names or you wear
function gsd.preview_lines(s, name)
    local want = {}
    for k, v in pairs(s) do
        local slot = type(k) == 'string' and CANON[k]
        if slot and piece(v) and not want[slot] then want[slot] = piece(v) end
    end
    local now = wearing()
    local rows = {'Preview ' .. cut(name or '?', 50) .. '  (nothing changed)', string.format('%-6s %-24s %s', 'slot', 'now', 'that set')}
    local away = 0
    for _, slot in ipairs(ORDER) do
        local w, n = want[slot], now[slot]
        if w or n then
            local right
            if not w then right = 'stays'
            elseif n and n:lower() == w:lower() then right = '= same'
            else
                local far = where(w)
                if far then right = RED .. cut(w, 26) .. ' (' .. far .. ')' .. END away = away + 1 else right = cut(w, 40) end
            end
            rows[#rows + 1] = string.format('%-6s %-24s %s', slot, cut(n or '-', 24), right)
        end
    end
    if away > 0 then rows[#rows + 1] = RED .. away .. ' piece(s) out of reach: move them to a wardrobe' .. END end
    return rows
end

local function plain(t) return (t:gsub('\\cs%([%d,]+%)', ''):gsub('\\cr', '')) end

local function show_rows(rows)
    if not P.box and type(texts) == 'table' and texts.new then
        local hp = gsd.hud and gsd.hud.box and gsd.hud.box.pos and {gsd.hud.box:pos()} or {}
        local ok, t = pcall(texts.new, '', {pos = {x = (hp[1] or 20) + 330, y = hp[2] or 300},
            bg = {alpha = 190, red = 20, green = 20, blue = 30}, text = {font = 'Consolas', size = 10, red = 235, green = 235, blue = 235},
            padding = 4, flags = {draggable = true}})
        if ok and t then P.box = t end
    end
    if P.box then
        P.box:text(table.concat(rows, '\n'))
        P.box:show()
        P.hide_at = os.clock() + SHOW_FOR
    else
        for _, r in ipairs(rows) do add_to_chat(122, 'GSD: ' .. plain(r)) end
    end
end

local function hide()
    if P.box then P.box:hide() end
    P.hide_at = nil
end

gsd.on('command', function(args)
    if (args[1] or ''):lower() ~= 'preview' then return nil end
    if S().preview == false then gsd.say('preview is off (gsd_settings.preview = false)') return true end
    local text = table.concat(args, ' ', 2)
    if text:lower() == 'off' or text:lower() == 'hide' then hide() return true end
    local s, name = gsd.preview_find(text)
    if type(s) ~= 'table' then gsd.say('no set called ' .. text .. ' (try //gs c preview idle, engaged, or a name like Sortie)') return true end
    show_rows(gsd.preview_lines(s, name))
    return true
end)

gsd.on('tick', function()
    if P.hide_at and os.clock() >= P.hide_at then hide() end
end)

gsd.on('unload', function()
    if P.box then pcall(P.box.destroy, P.box) P.box = nil end
end)

table.insert(gsd.help_lines, '//gs c preview [idle | engaged | <set name>]: what a set would put on next to what you wear; changes nothing')
table.insert(gsd.help_lines, '  red: out of reach (Mog Safe ...); //gs c preview off hides it; gsd_settings.preview = false: off')
