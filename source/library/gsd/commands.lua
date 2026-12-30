-- GSD-Include commands: //gs c <command>. The keys (rules.lua) send these too.
--   help                       every key and command
--   modes                      every mode and its value
--   show                       the set on now, and how it was picked
--   cycle <mode> / cycleback <mode> / set <mode> <value> / toggle <mode> / reset <mode>
--   lock / unlock              lock or free your weapons (main, sub) where they are
--   update                     put your gear back on for what you're doing now
--   naked                      free every slot the library locked (weapons, rings, Doom) and take all your gear off
--   stop precast|midcast|pet_midcast / stop off   gear stays as it is after that step, to look at it (Mote's EquipStop)
--   showtp                     put your engaged set on while standing, to look at it
-- The job adds its own (gsd.job.command), and so can you (user_command(args)); GearSwap Doctor's features answer //gs c gsd ...

local function mode_of(name)
    if not name then return nil end
    for k in pairs(gsd.TARGET_MODES or {}) do if k:lower() == name:lower() then gsd.target_modes() end end   -- (made when first changed)
    if state[name] and getmetatable(state[name]) then return state[name], name end
    for k, m in pairs(state) do
        if type(m) == 'table' and k:lower() == name:lower() and m.value ~= nil then return m, k end
    end
    return nil
end

local function after_change(name)
    if name == 'Weapons' then gsd.apply_weapons() end
    gsd.update_haste()
    gsd.call(gsd.job.state_change, name, state[name] and state[name].value)
    gsd.call(gsd.hud_update)
    gsd.call(gsd.save_modes)
    if type(user_state_change) == 'function' then gsd.call(user_state_change, name, state[name] and state[name].value) end
    gsd.equip_status()
end

local function say_mode(m, name)
    gsd.say((m.description ~= '' and m.description or name) .. ': ' .. m:text())
end

function gsd.show()
    local s = gsd.status_set()
    local slots = {}
    for _, k in ipairs({'main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet'}) do
        local v = s[k] or s[({ear1 = 'left_ear', ear2 = 'right_ear', ring1 = 'left_ring', ring2 = 'right_ring'})[k] or '']
        if v then slots[#slots + 1] = k .. '=' .. (type(v) == 'table' and v.name or tostring(v)) end
    end
    gsd.say('now: ' .. table.concat(gsd.trail, '.'))
    gsd.say(#slots > 0 and table.concat(slots, ', ') or '(nothing in that set)')
    local m = {'Fight ' .. state.OffenseMode:text() .. '/' .. state.HybridMode:text(), 'WS ' .. state.WeaponskillMode:text(),
               'Cast ' .. state.CastingMode:text(), 'Idle ' .. state.IdleMode:text(), 'Weapons ' .. state.Weapons:text()}
    if state.DefenseMode.value ~= 'None' then m[#m + 1] = 'Defense ' .. state.DefenseMode.value end
    if state.Kiting.value then m[#m + 1] = 'Kiting' end
    if state.MagicBurst.value then m[#m + 1] = 'Burst' end
    if state.TH.value then m[#m + 1] = 'TH' end
    if gsd.dual_wield then m[#m + 1] = 'DW ' .. (gsd.haste_tier or 'no haste') end
    gsd.say(table.concat(m, ' | '))
end

local HELP = {
    'Keys: F9 fight mode, Ctrl+F9 damage taken mode, Win+F9 weapon skill mode, Alt+F9 ranged mode',
    '  F10 physical defense (Ctrl+F10 its kind), F11 magic defense (Alt+F11 its kind), Alt+F12 defense off, Alt+F10 kiting',
    '  Ctrl+F11 casting mode, Ctrl+F12 idle mode, F12 what is on now',
    '  Ctrl+F8 weapons (locks them), Alt+F8 magic burst, Win+F8 Treasure Hunter',
    'Commands: //gs c modes | show | cycle <mode> | set <mode> <value> | toggle <mode> | lock | unlock | update | hud',
    '  The on-screen box: click a mode to change it (right click: back), drag it to move it; //gs c hud hides / shows it',
    '  Click its title line ([-] / [+]) or //gs c hud min to shrink it to one line and back; PUP: click Maneuver 1-3 to pick them',
    '  Your modes are kept for next time (gsd_settings.remember_modes = false: not); gsd_settings.lockstyle = <n>: that lockstyle set',
    '  //gs c sublimation (on/off) | refresh (on/off) | refresh add <name> / remove <name> / list / every <seconds>: Auto Sublimation, Auto Refresh',
    '  Running while idle puts sets.Kiting on by itself (gsd_settings.auto_move = false: not)',
    '  Auto: every mode starts on Auto and picks for you (misses -> Acc, hit -> DT, low HP -> defense, skillchain -> burst ...);',
    '    a key or click picks by hand, after the last value comes Auto again (gsd_settings.auto = false: start by hand)',
    '  Content sets (sets.idle.Sortie, sets.engaged.Odyssey ...) go on by themselves in that zone; //gs c set Content None stops it',
    '  //gs c naked: frees every slot and takes all gear off | showtp: your engaged set while standing',
    '  //gs c stop precast / midcast / pet_midcast: gear stays after that step, to look at it; //gs c stop off: back to normal',
    '  //gs c set PCTargetMode stpt / stal / stpc: party spells pick their target (<stpt> ...); toggle SelectNPCTargets: <t> -> <stnpc>',
    '  Shared rules, each with an off switch in gsd_settings: auto_cancel (Sneak / Stoneskin / shadows / Saber or Fan Dance cancelled',
    '    just before the new one, stopped if it is on recast), auto_waltz (Curing Waltz tier by HP missing and TP), fast_recast_base',
    '    (sets.midcast.FastRecast under spells), weak_idle (sets.idle.Weak), subjob_refresh (macro by_sub, keys, weapons on sub change),',
    '    interrupt_filter (ignore GearSwap\'s Unknown Interrupt), timers (Weakness / Aftermath countdowns: Timers plugin),',
    '    weapon_sets (sets.engaged.<the weapon in your hand>), ws_obi (sets.Obi / sets.Orpheus on magic weapon skills),',
    '    press_guard (a press on recast, without MP or TP, silenced, asleep ... changes no gear), received (sets.Cure_Received /',
    '    Phalanx_Received / Refresh_Received / Sheltered while somebody casts it on you), reive (your Reive neck in a Reive)',
    '    step_down (a nuke on recast / short of MP: the next tier down), burst_element, obi_heals (sets.Obi on cures, Drain, Aspir),',
    '    grimoire (SCH: sets.precast.FC.Grimoire), food_warn, remedy (Remedy when paralyzed), gear_check (pieces in a safe / storage)',
    '  //gs c nuke | ga | ja | helix | storm | ninjutsu [target]: the best ready tier of your element (//gs c cycle Element)',
    '  //gs c gearcheck: set pieces sitting in a safe / storage | lock ranged: keep your gun / bow / instrument (again: free)',
}

function self_command(command)
    local args = {}
    for w in tostring(command or ''):gmatch('%S+') do args[#args + 1] = w end
    local c = (args[1] or ''):lower()
    if c == 'help' then
        for _, l in ipairs(HELP) do gsd.say(l) end
        for _, k in ipairs(gsd.job.keys or {}) do gsd.say('  ' .. k[1] .. ': ' .. k[2]) end
        for _, l in ipairs(gsd.job.help or {}) do gsd.say('  ' .. l) end        -- (the job's own commands: gsd.job.help = {'//gs c pact ...'})
        for _, l in ipairs(gsd.help_lines or {}) do gsd.say('  ' .. l) end      -- (the extra modules' commands)
        return
    elseif c == 'modes' then
        local names = {}
        for k, m in pairs(state) do if type(m) == 'table' and m.value ~= nil and getmetatable(m) then names[#names + 1] = k end end
        table.sort(names)
        for _, k in ipairs(names) do say_mode(state[k], k) end
        return
    elseif c == 'show' then
        gsd.show()
        return
    elseif c == 'update' then
        if gsd.stop then gsd.say('gear swaps are stopped (//gs c stop ' .. gsd.stop .. '): //gs c stop off first') return end
        gsd.update_haste()
        gsd.equip_status()
        gsd.call(gsd.hud_update)
        return
    elseif c == 'zoned' then
        gsd.zoned()
        return
    elseif c == 'hud' then
        local w = (args[2] or ''):lower()
        if w == 'min' or w == 'small' or w == 'big' then gsd.hud_minimize(w == 'small' and 'on' or w == 'big' and 'off' or nil) else gsd.hud_toggle() end
        return
    elseif c == 'naked' then
        enable('main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet')
        gsd.held = nil
        if state.Weapons and state.Weapons.value ~= 'None' then state.Weapons:reset() gsd.call(gsd.save_modes) end   -- (None: weapons free)
        local e = empty or 'empty'
        local bare = {}
        for _, k in ipairs({'main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist',
                            'legs', 'feet'}) do bare[k] = e end
        equip(type(sets.naked) == 'table' and sets.naked or bare)
        gsd.call(gsd.hud_update)
        gsd.say('every slot free, gear off (//gs c update puts it back on)')
        return
    elseif c == 'stop' then
        local w = (args[2] or ''):lower()
        if w == 'precast' or w == 'midcast' or w == 'pet_midcast' then
            gsd.stop = w
            gsd.say('gear stays as it is after ' .. w .. ' (//gs c stop off: back to normal)')
        else
            gsd.stop = nil
            gsd.say('gear changes again')
            gsd.equip_status()
        end
        return
    elseif c == 'showtp' then
        equip(gsd.melee_set())
        gsd.now_set = gsd.trail_name()
        gsd.call(gsd.hud_update)
        gsd.say('engaged set on: ' .. gsd.trail_name())
        return
    elseif c == 'lock' and (args[2] or ''):lower():find('^range') then
        gsd.lock_ranged()
        return
    elseif c == 'lock' then
        disable('main', 'sub')
        gsd.say('weapons locked')
        return
    elseif c == 'unlock' then
        enable('main', 'sub', 'range')
        gsd.ranged_locked = nil
        gsd.say('weapons free')
        return
    elseif c == 'cycle' or c == 'cycleback' or c == 'toggle' or c == 'reset' or c == 'set' then
        local m, name = mode_of(args[2])
        if not m then gsd.say('no mode called ' .. tostring(args[2]) .. ' (//gs c modes lists them)') return end
        if c == 'cycle' then m:cycle()
        elseif c == 'cycleback' then m:cycleback()
        elseif c == 'toggle' then m:toggle()
        elseif c == 'reset' then m:reset()
        elseif m:set(table.concat(args, ' ', 3)) == nil then
            gsd.say(tostring(table.concat(args, ' ', 3)) .. ' is not one of ' .. name .. "'s values")
            return
        end
        say_mode(m, name)
        after_change(name)
        return
    end
    if gsd.care_command and gsd.care_command(args) then return end
    if gsd.qol_command and gsd.qol_command(args) then return end
    if gsd.fire('command', args) then return end
    if gsd.call(gsd.job.command, args) then return end
    if type(user_command) == 'function' and gsd.call(user_command, args) then return end
    if c ~= 'gsd' then gsd.say('unknown command: ' .. tostring(command) .. ' (//gs c help)') end
end
