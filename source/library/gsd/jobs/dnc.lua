-- Dancer (GSD-Include). Sets this uses, besides the usual ones (Waltz, Samba, Jig, Step, Flourish1-3 are ability types: the library
-- finds sets.precast.Waltz, sets.precast.Step ... by themselves):
--   sets.precast.Waltz ['Healing Waltz'], sets.precast.Samba, sets.precast.Jig, sets.precast.Step, sets.precast.Flourish1/2/3
--   sets.buff['Climactic Flourish']   weapon skills under Climactic Flourish (crit damage)
--   sets.buff['Saber Dance']          fighting under Saber Dance;  sets.buff['Fan Dance'] too
--   sets.precast.JA.Trance / ['No Foot Rise'] / ['Grand Pas'] ...
gsd.job = {
    buffs = {'Climactic Flourish', 'Building Flourish', 'Saber Dance', 'Fan Dance', 'Presto', 'Striking Flourish', 'Ternary Flourish'},
}

function gsd.job.post_precast(spell, map, ev)
    if spell.type == 'WeaponSkill' and gsd.buff('Climactic Flourish') and sets.buff['Climactic Flourish'] then
        equip(sets.buff['Climactic Flourish'])
    end
end

function gsd.job.melee(s)
    if gsd.buff('Saber Dance') and sets.buff['Saber Dance'] then s = set_combine(s, sets.buff['Saber Dance']) end
    if gsd.buff('Fan Dance') and sets.buff['Fan Dance'] then s = set_combine(s, sets.buff['Fan Dance']) end
    return s
end
