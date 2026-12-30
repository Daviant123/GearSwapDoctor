-- GSD-Include alerts: a big warning on screen (and a sound) when a monster starts a TP move or a spell at you (2026-12-30).
--
-- A monster readies a TP move aimed at you: a large line in the middle of the screen for 3 s, e.g. "Vulture: Hurricane Wing", and the
-- sound data/gsd/alert.wav if you put one there. Spells cast at you only for the moves on your list.
-- Your list (data/gsd_alerts.lua, shared by name by all your characters; only these commands write it):
--   //gs c alert add <move> [set] [say <words>]   e.g. //gs c alert add Hurricane Wing sets.defense.MDT
--                                                      //gs c alert add Mortal Ray say TURN AROUND
--   //gs c alert remove <move>   //gs c alert list   //gs c alert test (shows the box, to see where it is)
-- A move on the list with a set: that set goes on when the move starts (your weapons stay) and comes off when it lands, is
-- interrupted, or after 6 s. Auto (auto.lua) only goes to DT after you are hit; this is the warning before it.
-- Read only: it reads the game's action event and never sends anything but your own gear swap.
-- Switches (gsd_settings): alerts = true: on (off by default); alerts = {['Mortal Ray'] = 'sets.defense.MDT', ['Hurricane Wing'] = true}:
-- on, with these moves on the list too. alerts_all = false: only moves on the list get the box. alerts_sound = false: no sound.

gsd.alert = {list = {}, read_at = -100, active = nil, box = nil, box_until = nil}
local A = gsd.alert

local BEGIN, STOP = 24931, 28787
local SHOW_FOR, HOLD_FOR = 3, 6
local WEAPONS = {main = true, sub = true, range = true, ranged = true, ammo = true}

local function S() return gsd.settings or {} end
local function on() local v = S().alerts return v == true or type(v) == 'table' end
local function now() return os.clock() end
local function path(p) return (windower and windower.addon_path or '') .. p end
local function res()
    local r = type(gearswap) == 'table' and gearswap.res or rawget(_G, 'res')
    return type(r) == 'table' and r or nil
end
local function my_id()
    if player and player.id then return player.id end
    local f = windower and windower.ffxi and windower.ffxi.get_player
    local p = f and f()
    return p and p.id
end
local function mob(id)
    local f = windower and windower.ffxi and windower.ffxi.get_mob_by_id
    return f and id and f(id) or nil
end

------------------------------------------------------------------------------------------------ the list
-- file lines: {"Mortal Ray", "sets.defense.MDT", "TURN AROUND"},   (no set / words: "")
local function clean(s) return (tostring(s or ''):gsub('["\\\n\r]', '')) end

local function read_file()
    local out = {}
    local f = io and io.open(path('data/gsd_alerts.lua'), 'r')
    if not f then return out end
    local src = tostring(f:read('*a'))
    f:close()
    if src ~= '' and not src:find('}%s*$') then return nil end   -- (being written by another character right now: keep what we had)
    for name, set, note in src:gmatch('{%s*"(.-)"%s*,%s*"(.-)"%s*,%s*"(.-)"%s*}') do
        if name ~= '' then out[name:lower()] = {name = name, set = set ~= '' and set or nil, note = note ~= '' and note or nil} end
    end
    return out
end

local function write_file(list)
    local real = path('data/gsd_alerts.lua')
    local f = io and io.open(real .. '.tmp', 'w')        -- (written aside, then put in place: another window never reads half a file)
    if not f then return false end
    local keys = {}
    for k in pairs(list) do keys[#keys + 1] = k end
    table.sort(keys)
    f:write('-- GearSwap Doctor: moves that get a big warning (//gs c alert add / remove). Shared by all your characters.\nreturn {\n')
    for _, k in ipairs(keys) do
        local e = list[k]
        f:write(string.format('    {"%s", "%s", "%s"},\n', clean(e.name), clean(e.set), clean(e.note)))
    end
    f:write('}\n')
    f:close()
    if not os.rename(real .. '.tmp', real) then
        os.remove(real)
        if not os.rename(real .. '.tmp', real) then return false end
    end
    return true
end

-- the file's list plus the job file's own (gsd_settings.alerts as a table); read again at most every 30 s (another character may add)
function gsd.alert_list(fresh)
    if fresh or now() - A.read_at > 30 then
        A.read_at = now()
        local list = {}
        local own = S().alerts
        if type(own) == 'table' then
            for k, v in pairs(own) do
                local name = type(k) == 'string' and k or (type(v) == 'string' and v) or nil
                if name then
                    local e = {name = name}
                    if type(k) == 'string' and type(v) == 'string' then e.set = v
                    elseif type(v) == 'table' then e.set, e.note = v.set, v.note end
                    list[name:lower()] = e
                end
            end
        end
        local file = read_file()
        if file == nil then return A.list or list end
        for k, e in pairs(file) do list[k] = e end
        A.list = list
    end
    return A.list
end
function gsd.alert_listed(name) return name and gsd.alert_list()[tostring(name):lower()] ~= nil end

-- 'sets.defense.MDT' / 'sets.defense["Magic DT"]' / 'defense.MDT' -> the set (or nil)
function gsd.alert_set(name)
    if type(name) ~= 'string' or name == '' or type(sets) ~= 'table' then return nil end
    local s = sets
    local p = name:gsub('^sets', '')
    if p:sub(1, 1) ~= '.' and p:sub(1, 1) ~= '[' then p = '.' .. p end
    for key in p:gmatch('[%.%[]"?([^%.%[%]"]+)"?%]?') do
        if type(s) ~= 'table' then return nil end
        s = s[key] or s[tonumber(key) or key]
    end
    return type(s) == 'table' and s ~= sets and s or nil
end

-- the name as the game spells it (monster TP moves, then spells), or nil when it's no move the game knows
local function game_name(name)
    local r, low = res(), name:lower()
    for _, kind in ipairs({'monster_abilities', 'spells'}) do
        for _, m in pairs(r and type(r[kind]) == 'table' and r[kind] or {}) do
            local en = type(m) == 'table' and (m.en or m.english)
            if en and en:lower() == low then return en end
        end
    end
    return nil
end

------------------------------------------------------------------------------------------------ the box
local function box_text(t)
    if not A.box then
        if type(texts) ~= 'table' or not texts.new then return nil end
        local x, y = 400, 220
        local ws = windower and windower.get_windower_settings and windower.get_windower_settings()
        if type(ws) == 'table' and ws.ui_x_res then x, y = math.floor(ws.ui_x_res / 2) - 260, math.floor((ws.ui_y_res or 900) / 4) end
        local ok, b = pcall(texts.new, '', {pos = {x = x, y = y}, bg = {alpha = 190, red = 60, green = 0, blue = 0},
            text = {font = 'Arial', size = 26, red = 255, green = 235, blue = 90, stroke = {width = 2, alpha = 255}}, padding = 8,
            flags = {bold = true, draggable = true}})
        if not ok or not b then return nil end
        A.box = b
    end
    A.box:text(t)
    A.box:show()
    A.box_until = now() + SHOW_FOR
    return A.box
end

local function sound()
    if S().alerts_sound == false or not (windower and windower.play_sound) then return end
    local p = path('data/gsd/alert.wav')
    local f = io and io.open(p, 'rb')
    if not f then return end
    f:close()
    pcall(windower.play_sound, p)
end

function gsd.alert_show(text) box_text(text) sound() end

------------------------------------------------------------------------------------------------ the set for a move
local function without_weapons(s)
    local out = {}
    for k, v in pairs(s) do if not WEAPONS[k] then out[k] = v end end
    return out
end
local function redress() if send_command and not gsd.stop then send_command('gs c update') end end
function gsd.alert_active() return A.active ~= nil and now() <= A.active.ends end
local function stop_hold()
    if A.active then A.active = nil redress() end
end

-- after the library put on your idle / fighting set: the move's set on top while it is coming (never mid-action)
function gsd.alert_worn()
    local a = A.active
    if not a then return end
    if now() > a.ends then A.active = nil return end
    if midaction and midaction() then return end
    local kind = gsd.trail and gsd.trail[2]
    if kind ~= 'idle' and kind ~= 'engaged' and kind ~= 'resting' then return end
    equip(a.set)
    gsd.now_set = (gsd.now_set or '') .. ' (alert ' .. a.name .. ')'
end

------------------------------------------------------------------------------------------------ the game's action event
function gsd.alert_action(act)
    if not on() or type(act) ~= 'table' then return end
    local cat = act.category
    if cat ~= 7 and cat ~= 8 and cat ~= 11 and cat ~= 4 then return end
    local a = A.active
    if a and a.actor == act.actor_id then                          -- (the move landed, or was interrupted: your own set back)
        if (cat == 11 and a.cat == 7) or (cat == 4 and a.cat == 8) or ((cat == 7 or cat == 8) and act.param == STOP) then
            stop_hold()
            return
        end
    end
    if (cat ~= 7 and cat ~= 8) or act.param ~= BEGIN then return end
    local m = mob(act.actor_id)
    if not (m and m.is_npc and m.spawn_type == 16) then return end
    local t = act.targets and act.targets[1]
    local me = my_id()
    if not t or not me or t.id ~= me then return end
    local id = t.actions and t.actions[1] and t.actions[1].param
    local r = res()
    local list = cat == 7 and r and r.monster_abilities or r and r.spells
    local move = id and type(list) == 'table' and list[id]
    local name = move and (move.en or move.english) or nil
    if not name then return end
    local e = gsd.alert_list()[name:lower()]
    if not e and (cat == 8 or S().alerts_all == false) then return end
    local line = (m.name and m.name ~= '' and (m.name .. ': ') or '') .. name
    if e and e.note then line = line .. ': ' .. e.note end
    gsd.alert_show(line)
    local set = e and gsd.alert_set(e.set)
    if set and not gsd.stop then
        A.active = {set = without_weapons(set), actor = act.actor_id, cat = cat, name = name, ends = now() + HOLD_FOR}
        redress()
    end
end

------------------------------------------------------------------------------------------------ every quarter second
function gsd.alert_tick()
    local t = now()
    if A.box and A.box_until and t > A.box_until then A.box_until = nil pcall(A.box.hide, A.box) end
    if A.active and t > A.active.ends then stop_hold() end
end

------------------------------------------------------------------------------------------------ commands
local function say_entry(e)
    local s = e.name
    if e.set then s = s .. ' -> ' .. e.set end
    if e.note then s = s .. ' (says: ' .. e.note .. ')' end
    return s
end

function gsd.alert_command(args)
    local c = tostring(args[1] or ''):lower()
    if c ~= 'alert' and c ~= 'alerts' then return nil end
    local w = tostring(args[2] or ''):lower()
    if w == 'add' then
        local rest, note = {}, nil
        for i = 3, #args do
            if tostring(args[i]):lower() == 'say' and not note then note = table.concat(args, ' ', i + 1) break end
            rest[#rest + 1] = tostring(args[i])
        end
        local set
        if #rest > 1 and rest[#rest]:match('^sets[%.%[]') then set = table.remove(rest) end
        local name = table.concat(rest, ' ')
        if name == '' then gsd.say('//gs c alert add <move> [set] [say <words>]') return true end
        local known = game_name(name)
        if not known then gsd.say(name .. ': no TP move or spell by that name in the game files (added anyway; check the spelling)') end
        name = known or name
        if set and not gsd.alert_set(set) then gsd.say(set .. ' is not in this job file (kept: another job may have it)') end
        local list = read_file()                                   -- (read first: another character may have added one)
        if not list then gsd.say('the alert list is being written by another window: try again') return true end
        list[name:lower()] = {name = name, set = set, note = note ~= '' and note or nil}
        if not write_file(list) then gsd.say('could not write data/gsd_alerts.lua') return true end
        gsd.alert_list(true)
        gsd.say('alert added: ' .. say_entry(list[name:lower()]) .. (on() and '' or ' (alerts are off: gsd_settings.alerts = true)'))
    elseif w == 'remove' or w == 'del' then
        local name = table.concat(args, ' ', 3)
        local list = read_file()
        if not list then gsd.say('the alert list is being written by another window: try again') return true end
        if not list[name:lower()] then gsd.say(name .. ' is not on your alert list') return true end
        list[name:lower()] = nil
        if not write_file(list) then gsd.say('could not write data/gsd_alerts.lua') return true end
        gsd.alert_list(true)
        gsd.say('alert removed: ' .. name)
    elseif w == 'test' then
        gsd.alert_show('Test monster: Hurricane Wing')
    else
        local list, keys = gsd.alert_list(true), {}
        for k in pairs(list) do keys[#keys + 1] = k end
        table.sort(keys)
        gsd.say('alerts ' .. (on() and 'on' or 'off (gsd_settings.alerts = true)') .. ', ' .. #keys .. ' on your list')
        for _, k in ipairs(keys) do gsd.say('  ' .. say_entry(list[k])) end
    end
    return true
end

gsd.on('action', function(act) gsd.alert_action(act) end)
gsd.on('worn', function() gsd.alert_worn() end)
gsd.on('tick', function() gsd.alert_tick() end)
gsd.on('command', function(args) return gsd.alert_command(args) end)
gsd.on('zone', function() A.active = nil if A.box then A.box_until = nil pcall(A.box.hide, A.box) end end)
gsd.on('unload', function() if A.box then pcall(A.box.destroy, A.box) A.box = nil end end)

table.insert(gsd.help_lines, '//gs c alert add <move> [sets.x] [say <words>]: a big warning (and that set) when a monster starts the move at you')
table.insert(gsd.help_lines, '  //gs c alert remove <move> | list | test   (gsd_settings.alerts = true: on; alerts_all = false: listed moves only;')
table.insert(gsd.help_lines, '  alerts_sound = false: no sound; the sound is data/gsd/alert.wav if you add one)')
