-- Dark Knight (GSD-Include). Sets this uses, besides the usual ones:
--   sets.midcast.Drain / .Aspir / .Absorb / ['Dread Spikes'] / .Endark / ['Dark Magic'] / ['Elemental Magic'] ...
--   sets.buff['Nether Void']     Drain / Aspir / Absorb under Nether Void (Dark Seal and Nether Void boost them)
--   sets.buff['Dark Seal']       Dark Magic under Dark Seal (Fallen's Burgeonet: duration / potency)
--   sets.buff.Souleater          fighting under Souleater (HP spent: a set that keeps your HP up)
--   sets.engaged.<weapon>.AM3 / .AM  with Aftermath (the weapon in your hand; .PDT.AM3, .Acc.AM3 ... for a mode; the Doctor's Aftermath feature also does this)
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
    local lv3 = gsd.buff('Aftermath: Lv.3')
    if type(s) == 'table' and (lv3 or gsd.buff('Aftermath')) then s = lv3 and s.AM3 or s.AM or s end
    if gsd.buff('Souleater') and sets.buff.Souleater then s = set_combine(s, sets.buff.Souleater) end
    return s
end
