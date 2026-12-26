-- White Mage (GSD-Include). Sets this uses, besides the usual ones:
--   sets.midcast.Cure / .Curaga / .Cursna / .StatusRemoval / .BarElement / .BarStatus / .Regen / .Raise / ['Enhancing Magic'] ...
--   sets.midcast.CureSolace       Cure under Afflatus Solace (Stoneskin from the cure)
--   sets.midcast.CureWeather      a cure on a Light day / in Light weather (the obi / Hachirin-no-Obi adds potency)
--   sets.buff['Divine Caress']    a status removal under Divine Caress
--   sets.precast.JA['Benediction' / 'Devotion' / 'Martyr' / 'Divine Seal' / 'Afflatus Solace' / 'Afflatus Misery' ...]
-- Paralyna while you're paralyzed: no fast cast swap, so it goes off as quickly as it can (as Kinematics' WHM file does);
--   gsd_settings.paralyna_skip = false: the usual swap.
gsd.job = {
    buffs = {'Afflatus Solace', 'Afflatus Misery', 'Divine Caress', 'Sacrosanctity', 'Light Arts', 'Addendum: White'},
    modes = {CastingMode = {'Normal', 'Resistant'}, IdleMode = {'Normal', 'DT', 'Refresh'}},
}

function gsd.job.post_midcast(spell, map, ev)
    if map == 'Cure' or map == 'Curaga' then
        if map == 'Cure' and gsd.buff('Afflatus Solace') and sets.midcast.CureSolace then equip(sets.midcast.CureSolace) end
        if gsd.element_bonus(spell) and sets.midcast.CureWeather then equip(sets.midcast.CureWeather) end
    elseif map == 'StatusRemoval' and gsd.buff('Divine Caress') and sets.buff['Divine Caress'] then
        equip(sets.buff['Divine Caress'])
    end
end

function gsd.job.precast(spell, map, ev)
    if spell.english == 'Paralyna' and gsd.buff('Paralysis') and (gsd.settings or {}).paralyna_skip ~= false then ev.handled = true end
end
