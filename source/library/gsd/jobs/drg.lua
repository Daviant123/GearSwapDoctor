-- Dragoon (GSD-Include). Sets this uses, besides the usual ones:
--   sets.precast.JA.Jump            every jump with no set of its own (Jump, High Jump, Spirit Jump, Soul Jump, Super Jump)
--   sets.precast.JA['Spirit Link' / 'Call Wyvern' / 'Ancient Circle' / 'Angon' / 'Deep Breathing' / 'Spirit Surge' / 'Steady Wing' ...]
--   sets.midcast.Pet.HealingBreath  the wyvern's Healing Breath (wyvern HP, breath potency)
--   sets.midcast.Pet.ElementalBreath    its elemental breaths
--   sets.idle.Pet                   with the wyvern out
--   sets.buff['Spirit Surge']       fighting under Spirit Surge
gsd.job = {
    buffs = {'Spirit Surge', 'Fly High'},
}

function gsd.job.post_precast(spell, map, ev)
    if spell.type == 'JobAbility' and spell.english:find('Jump$') and not sets.precast.JA[spell.english] and sets.precast.JA.Jump then
        equip(sets.precast.JA.Jump)
    end
end

function gsd.job.pet_midcast(spell, map, ev)
    local n = spell.english or ''
    if n:find('^Healing Breath') and sets.midcast.Pet.HealingBreath then
        equip(sets.midcast.Pet.HealingBreath) ev.handled = true
    elseif n:find('Breath$') and sets.midcast.Pet.ElementalBreath then
        equip(sets.midcast.Pet.ElementalBreath) ev.handled = true
    end
end

function gsd.job.melee(s)
    if gsd.buff('Spirit Surge') and sets.buff['Spirit Surge'] then return set_combine(s, sets.buff['Spirit Surge']) end
    return s
end
