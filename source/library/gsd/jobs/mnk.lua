-- Monk (GSD-Include). Sets this uses, besides the usual ones:
--   sets.buff.Impetus     fighting and weapon skills under Impetus (Bhikku Cyclas: the attack / crit it builds)
--   sets.buff.Footwork    Dragon Kick / Tornado Kick under Footwork (kick damage)
--   sets.buff.Boost       fighting while Boost is up
--   sets.precast.JA['Boost' / 'Focus' / 'Dodge' / 'Chakra' / 'Counterstance' / 'Footwork' / 'Impetus' / 'Mantra' / 'Formless Strikes' ...]
gsd.job = {
    buffs = {'Impetus', 'Footwork', 'Boost', 'Focus', 'Hundred Fists', 'Counterstance', 'Formless Strikes'},
    modes = {OffenseMode = {'Normal', 'Acc'}, HybridMode = {'Normal', 'DT', 'Counter'}},
}

function gsd.job.post_precast(spell, map, ev)
    if spell.type ~= 'WeaponSkill' then return end
    if gsd.buff('Impetus') and sets.buff.Impetus then equip(sets.buff.Impetus) end
    if gsd.buff('Footwork') and (spell.english == 'Dragon Kick' or spell.english == 'Tornado Kick') and sets.buff.Footwork then
        equip(sets.buff.Footwork)
    end
end

function gsd.job.melee(s)
    if gsd.buff('Impetus') and sets.buff.Impetus then s = set_combine(s, sets.buff.Impetus) end
    if gsd.buff('Boost') and sets.buff.Boost then s = set_combine(s, sets.buff.Boost) end
    return s
end
