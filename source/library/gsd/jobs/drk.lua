-- Dark Knight (GSD-Include). Sets this uses, besides the usual ones:
--   sets.midcast.Drain / .Aspir / .Absorb / ['Dread Spikes'] / .Endark / ['Dark Magic'] / ['Elemental Magic'] ...
--   sets.buff['Nether Void']     Drain / Aspir / Absorb under Nether Void (Dark Seal and Nether Void boost them)
--   sets.buff['Dark Seal']       Dark Magic under Dark Seal (Fallen's Burgeonet: duration / potency)
--   sets.buff.Souleater          fighting under Souleater (HP spent: a set that keeps your HP up)
--   sets.engaged.<weapon>.AM     with Aftermath (Weapons mode = the weapon set name; GearSwap Doctor's Aftermath feature also does this)
--   sets.precast.JA['Blood Weapon' / 'Arcane Circle' / 'Last Resort' / 'Souleater' / 'Diabolic Eye' / 'Nether Void' / 'Scarlet Delirium' ...]
gsd.job = {
    buffs = {'Souleater', 'Last Resort', 'Dark Seal', 'Nether Void', 'Blood Weapon', 'Consume Mana', 'Scarlet Delirium',
             'Aftermath: Lv.3', 'Aftermath'},
}

function gsd.job.post_midcast(spell, map, ev)
    if map == 'Drain' or map == 'Aspir' or map == 'Absorb' then
        if gsd.buff('Nether Void') and sets.buff['Nether Void'] then equip(sets.buff['Nether Void']) end
    end
    if spell.skill == 'Dark Magic' and gsd.buff('Dark Seal') and sets.buff['Dark Seal'] then equip(sets.buff['Dark Seal']) end
end

function gsd.job.melee(s)
    local am = gsd.buff('Aftermath: Lv.3') or gsd.buff('Aftermath')
    if am and type(s) == 'table' and s.AM then s = s.AM end
    if gsd.buff('Souleater') and sets.buff.Souleater then s = set_combine(s, sets.buff.Souleater) end
    return s
end
