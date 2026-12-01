-- GSD-Include on-screen box: your modes, one per line. Left click a line: the next value; right click: the one before.
-- Drag it anywhere (it remembers where, per character). //gs c hud shows / hides it; gsd_settings.hud = false starts it hidden.

gsd.hud = {shown = false, lines = {}}

-- which modes are shown, in this order (then the job's own, then any other with a choice)
local ORDER = {
    {'OffenseMode', 'Fight'}, {'HybridMode', 'Damage taken'}, {'WeaponskillMode', 'Weapon skill'}, {'RangedMode', 'Ranged'},
    {'CastingMode', 'Casting'}, {'IdleMode', 'Idle'}, {'DefenseMode', 'Defense'}, {'Weapons', 'Weapons'}, {'Content', 'Content'},
    {'MagicBurst', 'Magic burst'}, {'TH', 'Treasure Hunter'}, {'Kiting', 'Kiting'},
}
local SKIP = {RestingMode = true, PhysicalDefenseMode = true, MagicalDefenseMode = true}

local function pos_file()
    local who = player and player.name or 'unknown'
    return (windower and windower.addon_path or '') .. 'data/gsd/hud_' .. who .. '.lua'
end

local function load_pos()
    local f = io and io.open(pos_file(), 'r')
    if not f then return nil end
    local src = f:read('*a')
    f:close()
    local x, y = tostring(src):match('x%s*=%s*(%-?%d+).-y%s*=%s*(%-?%d+)')
    if x then return tonumber(x), tonumber(y) end
end

function gsd.hud_save_pos()
    local t = gsd.hud.box
    if not t or not io then return end
    local x, y = t:pos()
    local f = io.open(pos_file(), 'w')
    if not f then return end
    f:write(string.format('return {x = %d, y = %d}\n', x or 0, y or 0))
    f:close()
    gsd.hud.saved = {x, y}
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
    local rows = {(player and player.main_job or '') .. '/' .. (player and player.sub_job or '') .. '  (click: change)'}
    for _, l in ipairs(gsd.hud.lines) do
        rows[#rows + 1] = string.format('%-15s %s', l.label, value_text(l.name))
    end
    return table.concat(rows, '\n')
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
    local n = #gsd.hud.lines + 1                 -- (the title line first)
    if not h or h <= 0 or not top then return nil end
    local i = math.floor((y - top) / (h / n))    -- (0: the title)
    return gsd.hud.lines[i]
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
            if l then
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

function gsd.hud_stop()
    local t = gsd.hud.box
    if not t then return end
    local x, y = t:pos()
    if not gsd.hud.saved or gsd.hud.saved[1] ~= x or gsd.hud.saved[2] ~= y then gsd.hud_save_pos() end
    pcall(t.destroy, t)
    gsd.hud.box = nil
end
