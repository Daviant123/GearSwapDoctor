-- Ninja (GSD-Include). Sets this uses, besides the usual ones (spell kinds from the library: Utsusemi, ElementalNinjutsu,
-- EnfeeblingNinjutsu):
--   sets.midcast.Utsusemi / .ElementalNinjutsu / .EnfeeblingNinjutsu / .Migawari / ['Yain: Ichi'] ...
--   sets.buff.Futae                 a nuke under Futae
--   sets.buff.Innin / sets.buff.Yonin    fighting under them
--   sets.NightMovement / sets.DayMovement   idle movement gear that works at this time of day (Hachiya Kyahan: night)
--   sets.precast.JA['Mijin Gakure' / 'Yonin' / 'Innin' / 'Sange' / 'Futae' / 'Issekigan' / 'Mikage' / 'Provoke']
gsd.job = {
    buffs = {'Innin', 'Yonin', 'Migawari', 'Futae', 'Sange', 'Issekigan'},
    modes = {CastingMode = {'Normal', 'Resistant'}},
}

function gsd.job.spell_map(spell, map)
    if spell.english:find('^Migawari') then return 'Migawari' end
    return map
end

function gsd.job.post_midcast(spell, map, ev)
    if map == 'ElementalNinjutsu' and gsd.buff('Futae') and sets.buff.Futae then equip(sets.buff.Futae) end
end

function gsd.job.melee(s)
    if gsd.buff('Innin') and sets.buff.Innin then s = set_combine(s, sets.buff.Innin) end
    if gsd.buff('Yonin') and sets.buff.Yonin then s = set_combine(s, sets.buff.Yonin) end
    return s
end

function gsd.job.idle(s)
    local t = world and world.time or 12 * 60
    local night = t >= 17 * 60 or t < 7 * 60
    local mv = night and sets.NightMovement or sets.DayMovement
    if mv then s = set_combine(s, mv) end
    return s
end
