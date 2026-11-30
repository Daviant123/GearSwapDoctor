-- Ranger (GSD-Include). Ranged mode: Alt+F9. Sets this uses, besides the usual ones:
--   sets.precast.RA                     starting a shot: Snapshot / Rapid Shot (Snapshot caps at 70 % with 5/5 merits, 60 from gear)
--   sets.precast.RA.Flurry1 / .Flurry2  the same under Flurry / Flurry II (they cut the delay: less Snapshot needed)
--   sets.midcast.RA [.Acc]              the shot (Ranged mode Acc)
--   sets.buff.Barrage / sets.buff['Double Shot']   the shot under Barrage / Double Shot
--   sets.precast.WS['Last Stand' / 'Trueflight' / 'Wildfire' / 'Jishnu's Radiance' / 'Coronach' / 'Apex Arrow' ...]
--   sets.precast.JA['Eagle Eye Shot' / 'Sharpshot' / 'Barrage' / 'Velocity Shot' / 'Unlimited Shot' / 'Double Shot' / 'Decoy Shot' ...]
gsd.job = {
    buffs = {'Barrage', 'Double Shot', 'Unlimited Shot', 'Velocity Shot', 'Camouflage', 'Decoy Shot', 'Hover Shot', 'Flurry'},
    modes = {RangedMode = {'Normal', 'Acc'}, OffenseMode = {'Normal', 'Acc'}},
}

function gsd.job.post_precast(spell, map, ev)
    if spell.action_type ~= 'Ranged Attack' then return end
    local f = buffactive and (buffactive[581] and 'Flurry2' or buffactive[265] and 'Flurry1')
    if f and type(sets.precast.RA) == 'table' and sets.precast.RA[f] then equip(sets.precast.RA[f]) end
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.action_type ~= 'Ranged Attack' then return end
    if gsd.buff('Barrage') and sets.buff.Barrage then equip(sets.buff.Barrage) end
    if gsd.buff('Double Shot') and sets.buff['Double Shot'] then equip(sets.buff['Double Shot']) end
end
