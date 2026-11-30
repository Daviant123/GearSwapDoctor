-- Rune Fencer (GSD-Include). Ctrl+` uses the rune picked with Ctrl+- / Ctrl+= (//gs c rune). Sets this uses, besides the usual ones:
--   sets.precast.JA.Enmity                 full enmity: an enmity ability with no set of its own gets it (Vallation, Valiance, Pflug ...)
--   sets.precast.JA.Lunge                  Lunge and Swipe (magic attack)
--   sets.midcast.Phalanx / .Enmity / .Temper / .Regen / .Refresh / ['Enhancing Magic'] ...
--   sets.midcast.SIRD                      casting mode SIRD: any spell but Phalanx keeps interruption down
--   sets.buff.Embolden                     enhancing magic under Embolden;  sets.buff.Battuta: fighting under Battuta (parry)
--   sets.engaged.Tank, sets.idle.Tank      damage taken mode Tank / idle mode Tank
gsd.job = {
    buffs = {'Battuta', 'Embolden', 'Vallation', 'Valiance', 'Liement', 'Pflug', 'Swordplay'},
    modes = {OffenseMode = {'Normal', 'Acc'}, HybridMode = {'Normal', 'DT', 'Tank'}, CastingMode = {'Normal', 'SIRD'},
             IdleMode = {'Normal', 'DT', 'Tank', 'Refresh'}},
    keys = {{'^`', 'rune'}, {'^-', 'cycleback Rune'}, {'^=', 'cycle Rune'}},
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
