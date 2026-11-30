-- Warrior (GSD-Include). Sets this uses, besides the usual ones:
--   sets.precast.JA['Berserk' / 'Warcry' / 'Aggressor' / 'Mighty Strikes' / 'Blood Rage' / 'Restraint' / 'Retaliation' / 'Tomahawk' ...]
--   sets.precast.WS.MightyStrikes   weapon skills under Mighty Strikes (every hit crits: crit damage instead of crit rate)
--   sets.buff.Restraint             fighting while Restraint builds weapon skill damage
gsd.job = {
    buffs = {'Berserk', 'Aggressor', 'Warcry', 'Mighty Strikes', 'Restraint', 'Retaliation', 'Blood Rage'},
    modes = {OffenseMode = {'Normal', 'Acc'}, HybridMode = {'Normal', 'DT'}, WeaponskillMode = {'Normal', 'Acc'}},
}

function gsd.job.post_precast(spell, map, ev)
    if spell.type == 'WeaponSkill' and gsd.buff('Mighty Strikes') and sets.precast.WS.MightyStrikes then
        equip(sets.precast.WS.MightyStrikes)
    end
end

function gsd.job.melee(s)
    if gsd.buff('Restraint') and sets.buff.Restraint then return set_combine(s, sets.buff.Restraint) end
    return s
end
