-- Puppetmaster (GSD-Include). Automaton mode: Ctrl+` (Melee, Tank, Ranged, Nuke, Heal). Sets this uses, besides the usual ones:
--   sets.idle.Pet / sets.idle.Pet.Engaged [.Melee / .Tank / .Ranged / .Nuke / .Heal]   with the automaton out / fighting
--   sets.engaged.Pet                     you and the automaton both fighting
--   sets.midcast.Pet.PetWSGear           the automaton's weapon skills (it uses them on its own: pet midcast)
--   sets.midcast.Pet.Magic               the automaton's spells
--   sets.precast.JA.Maneuver / .Repair / ['Deus Ex Automata'] / .Overdrive ...;  sets.buff.Overdrive
gsd.job = {
    buffs = {'Overdrive'},
    modes = {IdleMode = {'Normal', 'DT', 'PetDT'}, HybridMode = {'Normal', 'DT', 'Pet'}},
    keys = {{'^`', 'cycle PetMode'}},
}

function gsd.job.setup()
    state.PetMode = gsd.mode({'Melee', 'Tank', 'Ranged', 'Nuke', 'Heal'}, 'Automaton')
end

function gsd.job.pet_midcast(spell, map, ev)
    local p = sets.midcast.Pet
    if p[spell.english] then equip(p[spell.english]) ev.handled = true return end
    if spell.type == 'PetMagic' or spell.action_type == 'Magic' or spell.skill == 'Elemental Magic' then
        if p.Magic then equip(p.Magic) ev.handled = true end
    elseif p.PetWSGear then
        equip(p.PetWSGear) ev.handled = true
    end
end

function gsd.job.idle(s)
    if pet and pet.isvalid and pet.status == 'Engaged' and type(sets.idle.Pet) == 'table' and type(sets.idle.Pet.Engaged) == 'table' then
        local m = sets.idle.Pet.Engaged[state.PetMode.value]
        if m then s = set_combine(s, m) end
    end
    if gsd.buff('Overdrive') and sets.buff.Overdrive then s = set_combine(s, sets.buff.Overdrive) end
    return s
end

function gsd.job.melee(s)
    if gsd.buff('Overdrive') and sets.buff.Overdrive then s = set_combine(s, sets.buff.Overdrive) end
    return s
end
