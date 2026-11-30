-- Corsair (GSD-Include). Ranged mode: Alt+F9; Luzaf's Ring on / off: Ctrl+`. Sets this uses, besides the usual ones:
--   sets.precast.CorsairRoll [['Chaos Roll'] ...]   rolls (Phantom Roll +, duration); Double-Up uses it too
--   sets.precast.LuzafRing         rolls with Luzaf's Ring (double the area) while LuzafRing is on
--   sets.precast.CorsairShot       Quick Draw damage shots (the obi goes on when the day / weather helps)
--   sets.precast.CorsairShot.Debuff    Light Shot / Dark Shot (magic accuracy)
--   sets.precast.RA [.Flurry1 / .Flurry2], sets.midcast.RA [.Acc], sets.buff['Triple Shot']
--   sets.precast.WS['Leaden Salute' / 'Last Stand' / 'Wildfire' / 'Savage Blade' ...]
gsd.job = {
    buffs = {'Triple Shot', 'Snake Eye', 'Crooked Cards', 'Flurry'},
    modes = {RangedMode = {'Normal', 'Acc'}, OffenseMode = {'Normal', 'Acc'}},
    keys = {{'^`', 'toggle LuzafRing'}},
}

function gsd.job.setup()
    state.LuzafRing = gsd.mode(true, "Luzaf's Ring")
end

function gsd.job.spell_map(spell, map)
    if spell.english == 'Double-Up' then return 'CorsairRoll' end
    return map
end

function gsd.job.precast(spell, map, ev)
    -- Double-Up is a job ability: give it the roll set
    if spell.english == 'Double-Up' and sets.precast.CorsairRoll then
        equip(sets.precast.CorsairRoll) ev.handled = true
    end
end

function gsd.job.post_precast(spell, map, ev)
    if (spell.type == 'CorsairRoll' or spell.english == 'Double-Up') then
        if state.LuzafRing.value and sets.precast.LuzafRing then equip(sets.precast.LuzafRing) end
    elseif spell.type == 'CorsairShot' then
        if (spell.english == 'Light Shot' or spell.english == 'Dark Shot') and type(sets.precast.CorsairShot) == 'table'
                and sets.precast.CorsairShot.Debuff then
            equip(sets.precast.CorsairShot.Debuff)
        elseif gsd.element_bonus(spell) and sets.Obi then
            equip(sets.Obi)
        end
    elseif spell.action_type == 'Ranged Attack' then
        local f = buffactive and (buffactive[581] and 'Flurry2' or buffactive[265] and 'Flurry1')
        if f and type(sets.precast.RA) == 'table' and sets.precast.RA[f] then equip(sets.precast.RA[f]) end
    end
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.action_type == 'Ranged Attack' and gsd.buff('Triple Shot') and sets.buff['Triple Shot'] then equip(sets.buff['Triple Shot']) end
end
