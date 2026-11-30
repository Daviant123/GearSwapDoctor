-- Samurai (GSD-Include). Sets this uses, besides the usual ones:
--   sets.buff['Third Eye']        fighting under Seigan + Third Eye (Sakonji / Kasuga: counters)
--   sets.buff.Sekkanoki / .Sengikori    weapon skills under them
--   sets.buff['Meikyo Shisui']    weapon skills under Meikyo Shisui
--   sets.precast.JA['Meikyo Shisui' / 'Warding Circle' / 'Third Eye' / 'Hasso' / 'Meditate' / 'Seigan' / 'Sekkanoki' / 'Konzen-ittai' ...]
--   sets.precast.WS['Tachi: Fudo' / 'Tachi: Shoha' / 'Tachi: Kasha' / 'Tachi: Jinpu' ...]
gsd.job = {
    buffs = {'Hasso', 'Seigan', 'Third Eye', 'Meikyo Shisui', 'Sekkanoki', 'Sengikori', 'Konzen-ittai'},
}

function gsd.job.post_precast(spell, map, ev)
    if spell.type ~= 'WeaponSkill' then return end
    if gsd.buff('Sekkanoki') and sets.buff.Sekkanoki then equip(sets.buff.Sekkanoki) end
    if gsd.buff('Sengikori') and sets.buff.Sengikori then equip(sets.buff.Sengikori) end
    if gsd.buff('Meikyo Shisui') and sets.buff['Meikyo Shisui'] then equip(sets.buff['Meikyo Shisui']) end
end

function gsd.job.melee(s)
    if gsd.buff('Seigan') and gsd.buff('Third Eye') and sets.buff['Third Eye'] then return set_combine(s, sets.buff['Third Eye']) end
    return s
end
