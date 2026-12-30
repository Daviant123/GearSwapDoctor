-- GSD-Include loadout: one command switches your modes, macro book and page, lockstyle (and BLU spells) together.
--   In your file:
--     gsd_settings.loadouts = {
--         tank = {modes = {OffenseMode = 'Acc', IdleMode = 'DT', Weapons = 'Naegling'}, macro = {book = 2, page = 1}, lockstyle = 5,
--                 blu = 'tankset'},
--         dd   = {modes = {OffenseMode = 'Normal', HybridMode = 'Normal'}, macro = {book = 2, page = 2}},
--     }
--   //gs c loadout          lists them
--   //gs c loadout tank     sets each mode as //gs c set <mode> <value> would, then the macro book / page (/macro book, /macro set),
--                           then the lockstyle set (/lockstyleset; it's kept for zoning too, until the next load).
--   BLU spells: blu = '<name>' loads that saved spell set through the AzureSets addon (it sends 'aset spellset <name>'; AzureSets must
--     be loaded, GSD can't see whether it is). It changes the spells you have set, so it asks first: //gs c loadout tank does the rest
--     and tells you; //gs c loadout tank confirm does it all, spells too.
--   Never while you're engaged or in combat (it says so and changes nothing).
--   Switches in gsd_settings: loadouts = false (or none written): no loadouts; loadout_ask = false: BLU spells without the confirm.

local S = function() return gsd.settings or {} end

local function loadouts()
    local l = S().loadouts
    if type(l) ~= 'table' then return nil end
    return l
end

local function find(name)
    local l = loadouts()
    if not l or not name then return nil end
    if l[name] then return l[name], name end
    for k, v in pairs(l) do if tostring(k):lower() == name:lower() then return v, k end end
    return nil
end

local function busy()
    if not player then return nil end
    if player.status == 'Engaged' then return 'you are engaged' end
    if player.in_combat then return 'you are in combat' end
    if type(midaction) == 'function' and midaction() then return 'you are in the middle of an action' end
    return nil
end

local function summary(lo)
    local p = {}
    if type(lo.modes) == 'table' then
        local m = {}
        for k, v in pairs(lo.modes) do m[#m + 1] = k .. ' ' .. tostring(v) end
        table.sort(m)
        if #m > 0 then p[#p + 1] = table.concat(m, ', ') end
    end
    if type(lo.macro) == 'table' and (lo.macro.book or lo.macro[1]) then
        p[#p + 1] = 'macro ' .. tostring(lo.macro.book or lo.macro[1]) .. '/' .. tostring(lo.macro.page or lo.macro[2] or 1)
    end
    if tonumber(lo.lockstyle) then p[#p + 1] = 'lockstyle ' .. lo.lockstyle end
    if type(lo.blu) == 'string' and lo.blu ~= '' then p[#p + 1] = 'BLU spells ' .. lo.blu end
    return #p > 0 and table.concat(p, ' | ') or '(empty)'
end

function gsd.loadout_list()
    local l = loadouts()
    if not l or next(l) == nil then
        gsd.say('no loadouts yet: gsd_settings.loadouts = {tank = {modes = {IdleMode = \'DT\'}, macro = {book = 2, page = 1}}}')
        return
    end
    local names = {}
    for k in pairs(l) do names[#names + 1] = tostring(k) end
    table.sort(names)
    for _, k in ipairs(names) do
        local lo = l[k]
        gsd.say(k .. ': ' .. (type(lo) == 'table' and summary(lo) or '(not a table)'))
    end
    gsd.say('//gs c loadout <name> puts one on')
end

function gsd.loadout(name, confirm)
    local lo, key = find(name)
    if type(lo) ~= 'table' then gsd.say('no loadout called ' .. tostring(name) .. ' (//gs c loadout lists them)') return false end
    local why = busy()
    if why then gsd.say('loadout ' .. key .. ' not changed: ' .. why .. ' (try again out of combat)') return false end
    -- modes: the same way //gs c set does it (it checks the value, says it, saves it and changes your gear)
    if type(lo.modes) == 'table' then
        local names = {}
        for k in pairs(lo.modes) do names[#names + 1] = k end
        table.sort(names, function(a, b)                  -- (Weapons last: its gear goes on after the others)
            if a == 'Weapons' or b == 'Weapons' then return b == 'Weapons' and a ~= 'Weapons' end
            return a < b
        end)
        for _, k in ipairs(names) do
            local v = lo.modes[k]
            if type(v) == 'boolean' then v = v and 'on' or 'off' end
            self_command('set ' .. k .. ' ' .. tostring(v))
        end
    end
    local cmds = {}
    if type(lo.macro) == 'table' then
        local book, page = tonumber(lo.macro.book or lo.macro[1]), tonumber(lo.macro.page or lo.macro[2])
        if book then cmds[#cmds + 1] = 'input /macro book ' .. book end
        if page then cmds[#cmds + 1] = 'wait 1' cmds[#cmds + 1] = 'input /macro set ' .. page end
    end
    local ls = tonumber(lo.lockstyle)
    if ls then
        cmds[#cmds + 1] = 'wait 1'
        cmds[#cmds + 1] = 'input /lockstyleset ' .. ls
        if type(gsd.settings) == 'table' then gsd.settings.lockstyle = ls end   -- (after zoning too, until the next load)
    end
    if #cmds > 0 then
        if cmds[1] == 'wait 1' then table.remove(cmds, 1) end
        send_command(table.concat(cmds, '; '))
    end
    local blu = type(lo.blu) == 'string' and lo.blu ~= '' and lo.blu or nil
    if blu and player and player.main_job ~= 'BLU' then blu = nil end
    if blu then
        if confirm or S().loadout_ask == false then
            send_command('wait 3; aset spellset ' .. blu)
            gsd.say('loadout ' .. key .. ' on, and BLU spell set ' .. blu .. ' asked of AzureSets (it must be loaded: //lua l azuresets)')
        else
            gsd.say('loadout ' .. key .. ' on. Your spells were not changed: //gs c loadout ' .. key .. ' confirm also loads spell set '
                .. blu .. ' (AzureSets)')
        end
        return true
    end
    gsd.say('loadout ' .. key .. ' on')
    return true
end

gsd.on('command', function(args)
    local c = (args[1] or ''):lower()
    if c ~= 'loadout' and c ~= 'loadouts' then return nil end
    if S().loadouts == false then gsd.say('loadouts are off (gsd_settings.loadouts = false)') return true end
    if not args[2] or c == 'loadouts' then gsd.loadout_list() return true end
    gsd.loadout(args[2], (args[3] or ''):lower() == 'confirm')
    return true
end)

table.insert(gsd.help_lines, '//gs c loadout: your loadouts | loadout <name>: its modes, macro book/page, lockstyle at once (not in combat)')
table.insert(gsd.help_lines, '  BLU: loadout <name> confirm also loads its AzureSets spell set; gsd_settings.loadouts = {tank = {modes = {...},')
table.insert(gsd.help_lines, '  macro = {book = 2, page = 1}, lockstyle = 5, blu = \'tankset\'}}; loadout_ask = false: no confirm for spells')
