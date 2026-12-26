-- Rune Fencer (GSD-Include). Ctrl+` uses the rune picked with Ctrl+- / Ctrl+= (//gs c rune). Sets this uses, besides the usual ones:
--   sets.precast.JA.Enmity                 full enmity: an enmity ability with no set of its own gets it (Vallation, Valiance, Pflug ...)
--   sets.precast.JA.Lunge                  Lunge and Swipe (magic attack)
--   sets.midcast.Phalanx / .Enmity / .Temper / .Regen / .Refresh / ['Enhancing Magic'] ...
--   sets.midcast.SIRD                      casting mode SIRD: any spell but Phalanx keeps interruption down
--   sets.buff.Embolden                     enhancing magic under Embolden;  sets.buff.Battuta: fighting under Battuta (parry)
--   sets.engaged.Tank, sets.idle.Tank      damage taken mode Tank / idle mode Tank
-- Rune countdowns (Windower's Timers plugin; gsd_settings.timers = false: none): each rune gets 5 minutes; a fourth rune pushes the
--   oldest off (gsd_settings.rune_slots changes the 3), Lunge clears them all and Swipe the oldest.
gsd.job = {
    buffs = {'Battuta', 'Embolden', 'Vallation', 'Valiance', 'Liement', 'Pflug', 'Swordplay'},
    modes = {OffenseMode = {'Normal', 'Acc'}, HybridMode = {'Normal', 'DT', 'Tank'}, CastingMode = {'Normal', 'SIRD'},
             IdleMode = {'Normal', 'DT', 'Tank', 'Refresh'}},
    keys = {{'^`', 'rune'}, {'^-', 'cycleback Rune'}, {'^=', 'cycle Rune'}},
    help = {'//gs c rune: the rune picked (Ctrl+- / Ctrl+=); each rune gets a 5 minute countdown (gsd_settings.timers = false: none)'},
}

local ENMITY_JA = {Vallation = true, Valiance = true, Pflug = true, Gambit = true, Rayke = true, Liement = true, Battuta = true,
                   ['One for All'] = true, ['Elemental Sforzo'] = true, Swordplay = true, ['Vivacious Pulse'] = true, Provoke = true,
                   Embolden = true, ['Odyllic Subterfuge'] = true}

function gsd.job.setup()
    state.Rune = gsd.mode({'Ignis', 'Gelus', 'Flabra', 'Tellus', 'Sulpor', 'Unda', 'Lux', 'Tenebrae'}, 'Rune')
end

function gsd.job.spell_map(spell, map)
    if spell.english == 'Swipe' then return 'Lunge' end
    return map
end

function gsd.job.command(args)
    if args[1] == 'rune' then
        send_command('input /ja "' .. state.Rune.value .. '" <me>')
        return true
    end
end

function gsd.job.state_change(name, value)
    if name == 'Rune' then gsd.say('Rune: ' .. tostring(value)) end
end

function gsd.job.post_precast(spell, map, ev)
    if spell.type == 'JobAbility' and ENMITY_JA[spell.english] and not sets.precast.JA[spell.english] and sets.precast.JA.Enmity then
        equip(sets.precast.JA.Enmity)
    end
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.skill == 'Enhancing Magic' and gsd.buff('Embolden') and sets.buff.Embolden then equip(sets.buff.Embolden) end
    if state.CastingMode.value == 'SIRD' and sets.midcast.SIRD and spell.english ~= 'Phalanx' then equip(sets.midcast.SIRD) end
end

function gsd.job.melee(s)
    if gsd.buff('Battuta') and sets.buff.Battuta then s = set_combine(s, sets.buff.Battuta) end
    return s
end

------------------------------------------------------------------------------------------------ rune countdowns
local runes = {}                                       -- {{label, ends}, ...} oldest first
gsd.job.runes = runes

local function drop_rune(i)
    gsd.timer_del(runes[i].label)
    table.remove(runes, i)
end

function gsd.job.aftercast(spell, map, ev)
    if spell.interrupted or (gsd.settings or {}).timers == false then return end
    local now = os.time()
    for i = #runes, 1, -1 do if runes[i].ends <= now then table.remove(runes, i) end end
    if spell.type == 'Rune' then
        local slots = tonumber((gsd.settings or {}).rune_slots) or 3
        while #runes >= slots and #runes > 0 do drop_rune(1) end
        local used = {}
        for _, r in ipairs(runes) do used[r.n] = true end
        local n = 1
        while used[n] do n = n + 1 end                 -- (three Ignis at once need three names: Ignis (1), Ignis (2) ...)
        local label = ('%s (%d)'):format(spell.english, n)
        runes[#runes + 1] = {label = label, n = n, ends = now + 300}   -- (300 s: res/job_abilities.lua)
        gsd.timer(label, 300)
    elseif spell.english == 'Lunge' then
        for i = #runes, 1, -1 do drop_rune(i) end
    elseif spell.english == 'Swipe' and #runes > 0 then
        drop_rune(1)
    end
end
