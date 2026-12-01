-- GSD-Include extras: what the old libraries don't do for you.
--   Modes are remembered for each character and job (a reload or job change keeps Fight Acc, Idle DT, your weapons ...).
--     gsd_settings.remember_modes = false turns it off. Defense and Kiting always start off.
--   Lockstyle: gsd_settings.lockstyle = 3 puts on lockstyle set 3 at load and after zoning.
--   Movement gear while running: idle and moving, sets.Kiting goes on by itself (gsd_settings.auto_move = false turns it off).
--   Safety: a Reraise reminder when you zone into content without it; charmed: sets.buff.Charm (your weakest gear, so you hit your
--     party softly) and a warning; Doom: the Doom set and a warning (rules.lua).

local NOT_KEPT = {DefenseMode = true, Kiting = true, PhysicalDefenseMode = false}

local function modes_file()
    local who = player and player.name or 'unknown'
    local job = player and player.main_job or 'JOB'
    return (windower and windower.addon_path or '') .. 'data/gsd/modes_' .. who .. '_' .. job .. '.lua'
end

local function remember() return (gsd.settings or {}).remember_modes ~= false end

function gsd.save_modes()
    if not remember() or not io then return end
    local rows = {}
    local names = {}
    for k, m in pairs(state) do
        if type(m) == 'table' and getmetatable(m) and m.value ~= nil and not NOT_KEPT[k] then names[#names + 1] = k end
    end
    table.sort(names)
    for _, k in ipairs(names) do
        local v = state[k].auto and 'Auto' or state[k].value
        rows[#rows + 1] = string.format('    [%q] = %s,', k, type(v) == 'boolean' and tostring(v) or string.format('%q', tostring(v)))
    end
    local f = io.open(modes_file(), 'w')
    if not f then return end
    f:write('-- GSD-Include: the modes you picked last (made by the library: delete it to start fresh) v4\nreturn {\n' .. table.concat(rows, '\n') .. '\n}\n')
    f:close()
end

function gsd.load_modes()
    if not remember() or not io then return end
    local f = io.open(modes_file(), 'r')
    if not f then return end
    local src = f:read('*a')
    f:close()
    if not tostring(src):find('fresh%) v4') then return end   -- (a file from before Auto: Auto is the new start)
    local changed = false
    for k, v in tostring(src):gmatch('%[(%b"")%]%s*=%s*([^,\n]+),') do
        local name = k:sub(2, -2)
        local m = state[name]
        if type(m) == 'table' and getmetatable(m) and not NOT_KEPT[name] then
            if v == '"Auto"' and m.can_auto then
                m.auto = true
            elseif m.boolean then
                m.auto = false
                m.value = (v == 'true')
                m.current = m.value
            else
                local val = v:match('^"(.*)"$')
                if val and val ~= 'Auto' and m:contains(val) then m:set(val) end   -- (a value the file no longer has is skipped)
            end
            changed = true
        end
    end
    if changed and state.Weapons and state.Weapons.value ~= 'None' then gsd.apply_weapons() end
end

------------------------------------------------------------------------------------------------ lockstyle
function gsd.lockstyle()
    local n = tonumber((gsd.settings or {}).lockstyle)
    if n then send_command('wait 3; input /lockstyleset ' .. n) end
end

------------------------------------------------------------------------------------------------ movement gear while running
gsd.moving = false
local last, last_t = nil, 0

local function auto_move() return (gsd.settings or {}).auto_move ~= false and sets and sets.Kiting ~= nil end

function gsd.move_check(x, y, now)
    -- (every half second: moved more than a little since the last look = running)
    if not auto_move() then return end
    if now - last_t < 0.5 then return end
    last_t = now
    local moving = false
    if last and x then moving = ((x - last[1]) ^ 2 + (y - last[2]) ^ 2) > 0.25 end
    last = x and {x, y} or nil
    if moving ~= gsd.moving then
        gsd.moving = moving
        if player and player.status == 'Idle' then gsd.equip_status() end
    end
end

local function prerender()
    if not (windower and windower.ffxi and windower.ffxi.get_mob_by_target) then return end
    local me = windower.ffxi.get_mob_by_target('me')
    if me then gsd.move_check(me.x, me.y, os.clock()) end
end

------------------------------------------------------------------------------------------------ safety
function gsd.extras_buff_change(buff, gain)
    local b = (buff or ''):lower()
    if b == 'charm' then
        if gain then
            add_to_chat(167, 'CHARMED: stay away from your party')
            if sets.buff.Charm then equip(sets.buff.Charm) end
        else
            gsd.equip_status()
        end
    end
end

function gsd.zoned()
    gsd.call(gsd.auto_zoned)                       -- (Auto starts again: new zone, new monsters)
    gsd.update_haste()
    gsd.equip_status()
    gsd.call(gsd.hud_update)
    gsd.lockstyle()
    if gsd.content_now() ~= 'None' and not gsd.buff('Reraise') then
        add_to_chat(167, 'GSD: ' .. gsd.content_now() .. ' and no Reraise on you')
    end
end

function gsd.extras_start()
    gsd.load_modes()
    gsd.lockstyle()
    if windower and windower.register_event and not gsd.move_event then
        gsd.move_event = windower.register_event('prerender', prerender)
    end
end
