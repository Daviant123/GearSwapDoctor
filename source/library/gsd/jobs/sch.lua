-- Scholar (GSD-Include). Sets this uses, besides the usual ones (the usual Selindrile / Mote names):
--   sets.midcast.Helix, .Kaustra, .Storm, .Impact, ['Elemental Magic'][.HighTierNuke / .LowTierNuke][.<CastingMode>]
--   sets.midcast.MndEnfeebles / .IntEnfeebles / .ElementalEnfeeble, .Cure, .LightWeatherCure / .LightDayCure, .Regen ...
--   sets.buff.Ebullience / .Klimaform / .Immanence   on nukes (Klimaform only when the weather matches the spell)
--   sets.buff.Perpetuance                             on enhancing magic       sets.buff.Rapture   on cures
--   sets.buff.Celerity / .Alacrity                    casting white / black magic under them (cast time)
--   sets.buff.Penury / .Parsimony                     casting under them (MP)
--   sets.buff.Sublimation                             idle while Sublimation charges
gsd.job = {
    buffs = {'Ebullience', 'Rapture', 'Perpetuance', 'Immanence', 'Klimaform', 'Light Arts', 'Dark Arts', 'Addendum: White',
             'Addendum: Black', 'Sublimation: Activated', 'Celerity', 'Alacrity', 'Penury', 'Parsimony'},
    modes = {CastingMode = {'Normal', 'Resistant'}, IdleMode = {'Normal', 'DT', 'Refresh'}},
}

local LOW_TIER = {Stone = true, Water = true, Aero = true, Fire = true, Blizzard = true, Thunder = true}

function gsd.job.spell_map(spell, map)
    if spell.skill == 'Elemental Magic' and map ~= 'Helix' then
        if spell.english:find('^Kaustra') then return 'Kaustra' end
        local base, tier = spell.english:match('^(%a+) ?([IVX]*)$')
        if base and LOW_TIER[base] and (tier == '' or tier == 'I' or tier == 'II') then return 'LowTierNuke' end
        if base and LOW_TIER[base] then return 'HighTierNuke' end
    end
    return map
end

function gsd.job.post_precast(spell, map, ev)
    if spell.action_type ~= 'Magic' then return end
    if spell.type == 'WhiteMagic' and gsd.buff('Celerity') and sets.buff.Celerity then equip(sets.buff.Celerity) end
    if spell.type == 'BlackMagic' and gsd.buff('Alacrity') and sets.buff.Alacrity then equip(sets.buff.Alacrity) end
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.action_type ~= 'Magic' then return end
    if spell.skill == 'Elemental Magic' then
        if gsd.buff('Ebullience') and sets.buff.Ebullience then equip(sets.buff.Ebullience) end
        if gsd.buff('Klimaform') and world and spell.element == world.weather_element and sets.buff.Klimaform then equip(sets.buff.Klimaform) end
        if gsd.buff('Immanence') and sets.buff.Immanence then equip(sets.buff.Immanence) end
    elseif spell.skill == 'Enhancing Magic' and gsd.buff('Perpetuance') and sets.buff.Perpetuance then
        equip(sets.buff.Perpetuance)
    end
    if (map == 'Cure' or map == 'Curaga') then
        if world and world.weather_element == 'Light' and sets.midcast.LightWeatherCure then equip(sets.midcast.LightWeatherCure)
        elseif world and world.day_element == 'Light' and sets.midcast.LightDayCure then equip(sets.midcast.LightDayCure) end
        if gsd.buff('Rapture') and sets.buff.Rapture then equip(sets.buff.Rapture) end
    end
    if spell.type == 'WhiteMagic' and gsd.buff('Penury') and sets.buff.Penury then equip(sets.buff.Penury) end
    if spell.type == 'BlackMagic' and gsd.buff('Parsimony') and sets.buff.Parsimony then equip(sets.buff.Parsimony) end
end

function gsd.job.idle(s)
    if gsd.buff('Sublimation: Activated') and sets.buff.Sublimation then return set_combine(s, sets.buff.Sublimation) end
    return s
end
