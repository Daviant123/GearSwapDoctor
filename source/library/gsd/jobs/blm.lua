-- Black Mage (GSD-Include). Sets this uses, besides the usual ones:
--   sets.midcast['Elemental Magic'][.HighTierNuke / .LowTierNuke][.Resistant]   nukes (Selindrile's names work too)
--   sets.midcast.Spaekona       nukes in casting mode Spaekona (Spaekona's Coat: MP back, for nuking at low MP)
--   sets.midcast.Death / .Impact / .Drain / .Aspir / .ElementalEnfeeble / .IntEnfeebles / .MndEnfeebles
--   sets.buff['Mana Wall']      idle while Mana Wall is up (its damage taken is MP: the MP / damage taken set)
--   sets.precast.JA['Manafont' / 'Elemental Seal' / 'Mana Wall' / 'Enmity Douse' / 'Manawell' / 'Subtle Sorcery' / 'Cascade']
gsd.job = {
    buffs = {'Mana Wall', 'Manafont', 'Elemental Seal', 'Cascade', 'Subtle Sorcery'},
    modes = {CastingMode = {'Normal', 'Resistant', 'Spaekona'}, IdleMode = {'Normal', 'DT', 'Refresh'}},
}

local LOW_TIER = {Stone = true, Water = true, Aero = true, Fire = true, Blizzard = true, Thunder = true}

function gsd.job.spell_map(spell, map)
    if spell.skill == 'Elemental Magic' and map ~= 'ElementalEnfeeble' then
        local base, tier = spell.english:match('^(%a+) ?([IVX]*)$')
        if base and LOW_TIER[base] and (tier == '' or tier == 'I' or tier == 'II') then return 'LowTierNuke' end
        if base and (LOW_TIER[base] or base:find('ga$') or base:find('ja$')) then return 'HighTierNuke' end
    end
    return map
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.skill == 'Elemental Magic' and state.CastingMode.value == 'Spaekona' and sets.midcast.Spaekona then
        equip(sets.midcast.Spaekona)
    end
end

function gsd.job.idle(s)
    if gsd.buff('Mana Wall') and sets.buff['Mana Wall'] then return set_combine(s, sets.buff['Mana Wall']) end
    return s
end
