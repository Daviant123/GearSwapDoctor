-- GSD-Include on-screen box: your modes, one per line. Left click a line: the next value; right click: the one before.
-- Drag it anywhere (it remembers where, per character). //gs c hud shows / hides it; gsd_settings.hud = false starts it hidden.
-- Click the title line ([-] / [+]) to shrink it to one line and back (his ask 2026-12-04: "a minimizing option, i dont want it to
-- completely disappear"); //gs c hud min does the same. Puppetmaster: Maneuver 1-3 lines, click to pick each one ("for the pup make
-- sure i can click which manuevers that are being used"); kept per character, like the place and the shrunk box.

gsd.hud = {shown = false, lines = {}, min = false}

-- the maneuver picks, in the order a click goes through them ("By the puppet" = the puppet's own for that place)
local MANS = {'By the puppet', 'Fire', 'Ice', 'Wind', 'Earth', 'Thunder', 'Water', 'Light', 'Dark', 'None'}

-- which modes are shown, in this order (then the job's own, then any other with a choice)
local ORDER = {
    {'OffenseMode', 'Fight'}, {'HybridMode', 'Damage taken'}, {'WeaponskillMode', 'Weapon skill'}, {'RangedMode', 'Ranged'},
    {'CastingMode', 'Casting'}, {'IdleMode', 'Idle'}, {'DefenseMode', 'Defense'}, {'Weapons', 'Weapons'}, {'Content', 'Content'},
    {'MagicBurst', 'Magic burst'}, {'TH', 'Treasure Hunter'}, {'Kiting', 'Kiting'},
}
local SKIP = {RestingMode = true, PhysicalDefenseMode = true, MagicalDefenseMode = true}
-- GearSwap Doctor's Auto tank / Auto buff / Auto healer (his ask 2026-12-02: "those features should show up on this"): a line each when the
-- feature is on in the file; a click turns it on / off (//gs c gsd tank / buff / heal)
local FEAT = {{'autotank', 'tank', 'Auto tank'}, {'autobuff', 'buff', 'Auto buff'}, {'autoheal', 'heal', 'Auto healer'},
              {'automaneuver', 'maneuver', 'Auto maneuvers'}, {'autopet', 'pet', 'Auto puppet'}}
local function feat()
    local f = rawget(_G, 'gsd_feat')
    if type(f) == 'table' and type(f.cfg) == 'table' and type(f.auto) == 'table' then return f end
end

local function pos_file()
    local who = player and player.name or 'unknown'
    return (windower and windower.addon_path or '') .. 'data/gsd/hud_' .. who .. '.lua'
end

local function load_pos()
    local f = io and io.open(pos_file(), 'r')
    if not f then return nil end
    local src = tostring(f:read('*a'))
    f:close()
    gsd.hud.min = src:match('min%s*=%s*true') ~= nil
    local man = src:match('man%s*=%s*{([^}]*)}')
    if man then
        gsd.hud.man = {}
        for v in man:gmatch('"([^"]*)"') do gsd.hud.man[#gsd.hud.man + 1] = v end
    end
    local x, y = src:match('x%s*=%s*(%-?%d+).-y%s*=%s*(%-?%d+)')
    if x then return tonumber(x), tonumber(y) end
end

function gsd.hud_save_pos()
    local t = gsd.hud.box
    if not t or not io then return end
    local x, y = t:pos()
    local f = io.open(pos_file(), 'w')
    if not f then return end
    local extra = gsd.hud.min and ', min = true' or ''
    if gsd.hud.man then
        local q = {}
        for i, v in ipairs(gsd.hud.man) do q[i] = '"' .. tostring(v):gsub('"', '') .. '"' end
        extra = extra .. ', man = {' .. table.concat(q, ', ') .. '}'
    end
    f:write(string.format('return {x = %d, y = %d%s}\n', x or 0, y or 0, extra))
    f:close()
    gsd.hud.saved = {x, y}
end

-- Puppetmaster: the three maneuver picks (the Features tab's Maneuver 1-3; a click here changes them in game)
local function man_cfg()
    local f = feat()
    local c = f and f.cfg.automaneuver
    if type(c) == 'table' and c.on == true then return c end
end
local function man_text(i)
    local c = man_cfg()
    local v = c and c['man' .. i]
    if type(v) ~= 'string' or v == '' then v = 'By the puppet' end
    if v == 'By the puppet' then
        local f = feat()
        local own = f and type(f.puppet_maneuvers) == 'function' and f.puppet_maneuvers()
        return own and own[i] and ('Auto (' .. own[i] .. ')') or 'Auto (by the puppet)'
    end
    return v
end
function gsd.hud_maneuver(i, back)
    local c = man_cfg()
    if not c then return end
    local cur = c['man' .. i]
    if type(cur) ~= 'string' or cur == '' then cur = 'By the puppet' end
    local at = 1
    for k, v in ipairs(MANS) do if v == cur then at = k end end
    at = (at - 1 + (back and -1 or 1)) % #MANS + 1
    c['man' .. i] = MANS[at]
    c.list = nil
    gsd.hud.man = {}
    for k = 1, 3 do
        local v = c['man' .. k]
        gsd.hud.man[k] = (type(v) == 'string' and v ~= '') and v or 'By the puppet'
    end
    gsd.hud_save_pos()
    gsd.hud_update()
end

local function shown_modes()
    local out, seen = {}, {}
    local function add(name, label)
        local m = state[name]
        if seen[name] or SKIP[name] or type(m) ~= 'table' or not getmetatable(m) then return end
        if not m.boolean and #(m.list or {}) < 2 then return end       -- (a mode with one value has nothing to pick)
        if name == 'Weapons' and #(m.list or {}) < 2 then return end
        seen[name] = true
        out[#out + 1] = {name = name, label = label or m.description ~= '' and m.description or name}
    end
    for _, o in ipairs(ORDER) do add(o[1], o[2]) end
    local rest = {}
    for k in pairs(state) do if not seen[k] then rest[#rest + 1] = k end end
    table.sort(rest)
    for _, k in ipairs(rest) do add(k) end
    for _, l in ipairs(gsd.care_lines and gsd.care_lines() or {}) do out[#out + 1] = l end   -- (Sublimation / Refresh: selfcare.lua)
    local f = feat()
    if f then
        for _, a in ipairs(FEAT) do
            local c = f.cfg[a[1]]
            if type(c) == 'table' and c.on == true then
                out[#out + 1] = {feat = a[2], label = a[3]}
                if a[2] == 'maneuver' then
                    for i = 1, 3 do out[#out + 1] = {man = i, label = '  Maneuver ' .. i} end
                end
            end
        end
    end
    return out
end

local function value_text(name)
    local m = state[name]
    if name == 'Content' then
        local now = gsd.content_now and gsd.content_now() or 'None'
        if m.value == 'Auto' then return 'Auto (' .. now .. ')' end
        return m.value
    end
    return m:text()                                 -- (Auto shows what it picked: "Auto (Acc)")
end

function gsd.hud_text()
    gsd.hud.lines = shown_modes()
    if (gsd.now_set or '') == '' and gsd.status_set and gsd.trail_name then   -- (just loaded, nothing worn by it yet: the set it would wear)
        if pcall(gsd.status_set) then gsd.now_set = gsd.trail_name() end
    end
    local now = (gsd.now_set or '') ~= '' and gsd.now_set or '-'
    if #now > 60 then now = now:sub(1, 57) .. '...' end
    local job = (player and player.main_job or '') .. '/' .. (player and player.sub_job or '')
    if gsd.hud.min then return '[+] ' .. job .. '  GSD' end
    local rows = {'[-] ' .. job .. '  (click: change)', 'Wearing: ' .. now}
    for _, l in ipairs(gsd.hud.lines) do
        local v
        if l.care then v = gsd.care_text(l.care)
        elseif l.man then v = man_text(l.man)
        elseif l.feat then v = (feat() and feat().auto[l.feat]) and 'ON' or 'off'
        else v = value_text(l.name) end
        if (l.care or l.feat) and v ~= 'off' and gsd.kiting_by_hand() then v = v .. ' - WAITING: Kiting is on' end
        rows[#rows + 1] = string.format('%-15s %s', l.label, v)
    end
    for _, fn in ipairs((gsd.ext or {}).hud or {}) do      -- (the extra modules' lines: missing buffs, recasts ...)
        local ok, t = pcall(fn)
        if ok and type(t) == 'string' and t ~= '' then rows[#rows + 1] = t end
    end
    local out = table.concat(rows, '\n')
    local _, nl = out:gsub('\n', '')
    gsd.hud.rows = nl + 1                          -- (every row drawn, the modules' too: clicks are mapped by it)
    return out
end

function gsd.hud_update()
    if not gsd.hud.box then return end
    gsd.hud.box:text(gsd.hud_text())
end

local function line_at(x, y)
    local t = gsd.hud.box
    if not t or not gsd.hud.shown or not t:hover(x, y) then return nil end
    local _, top = t:pos()
    local _, h = t:extents()
    if gsd.hud.min then return {title = true} end
    local n = gsd.hud.rows or (#gsd.hud.lines + 2)   -- (every row drawn: the title, the set worn, the modes, the modules' rows)
    if not h or h <= 0 or not top then return nil end
    local i = math.floor((y - top) / (h / n))    -- (0: the title, 1: the set worn)
    if i <= 0 then return {title = true} end
    return gsd.hud.lines[i - 1]
end

local down
local function mouse(kind, x, y)
    -- 1 left down, 2 left up, 4 right down, 5 right up
    if kind == 1 or kind == 4 then
        if line_at(x, y) or (gsd.hud.box and gsd.hud.shown and gsd.hud.box:hover(x, y)) then
            down = {x, y, kind}
        else
            down = nil
        end
        return false
    elseif (kind == 2 or kind == 5) and down then
        local d = down
        down = nil
        if math.abs(x - d[1]) <= 3 and math.abs(y - d[2]) <= 3 then
            local l = line_at(x, y)
            if l and l.title then
                gsd.hud_minimize()
                return true
            elseif l and l.care then
                gsd.care_command({l.care})
                return true
            elseif l and l.man then
                gsd.hud_maneuver(l.man, kind == 5)
                return true
            elseif l and l.feat then
                self_command('gsd ' .. l.feat)
                gsd.hud_update()
                return true
            elseif l then
                self_command((kind == 2 and 'cycle ' or 'cycleback ') .. l.name)
                return true
            end
        else
            gsd.hud_save_pos()                   -- (it was dragged: keep the new place)
        end
    end
    return false
end

function gsd.hud_start()
    if type(texts) ~= 'table' or not texts.new then return end
    local x, y = load_pos()
    local ok, t = pcall(texts.new, '', {pos = {x = x or 20, y = y or 300}, bg = {alpha = 170, red = 20, green = 20, blue = 30},
        text = {font = 'Consolas', size = 10, red = 235, green = 235, blue = 235}, padding = 4,
        flags = {draggable = true}})
    if not ok or not t then return end
    gsd.hud.box = t
    local c = man_cfg()                          -- (the maneuvers picked in game last time, this character)
    if c and type(gsd.hud.man) == 'table' and #gsd.hud.man == 3 then
        for i = 1, 3 do c['man' .. i] = gsd.hud.man[i] end
        c.list = nil
    end
    gsd.hud_update()
    if (gsd.settings or {}).hud ~= false then
        t:show()
        gsd.hud.shown = true
    end
    if windower and windower.register_event and not gsd.hud.event then
        gsd.hud.event = windower.register_event('mouse', mouse)
    end
end

function gsd.hud_toggle()
    local t = gsd.hud.box
    if not t then gsd.say('the on-screen box needs Windower\'s texts library') return end
    gsd.hud.shown = not gsd.hud.shown
    if gsd.hud.shown then gsd.hud_update() t:show() else t:hide() end
    gsd.say('on-screen box ' .. (gsd.hud.shown and 'shown' or 'hidden'))
end

function gsd.hud_minimize(v)
    if v == 'on' then gsd.hud.min = true elseif v == 'off' then gsd.hud.min = false else gsd.hud.min = not gsd.hud.min end
    gsd.hud_update()
    gsd.hud_save_pos()
end

function gsd.hud_stop()
    local t = gsd.hud.box
    if not t then return end
    local x, y = t:pos()
    if not gsd.hud.saved or gsd.hud.saved[1] ~= x or gsd.hud.saved[2] ~= y then gsd.hud_save_pos() end
    pcall(t.destroy, t)
    gsd.hud.box = nil
end
