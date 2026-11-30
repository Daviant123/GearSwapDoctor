-- Thief (GSD-Include). Treasure Hunter is on from the start (Win+F8 turns it off). Sets this uses, besides the usual ones:
--   sets.buff['Sneak Attack'] / sets.buff['Trick Attack'] / sets.buff.SATA   weapon skills under them (DEX / AGI, crit damage)
--   sets.buff.Feint                                                           fighting while Feint is up
--   sets.TreasureHunter                                                       tagging and fighting with TH on
--   sets.precast.JA['Sneak Attack' / 'Trick Attack' / 'Steal' / 'Mug' / 'Despoil' / 'Feint' / 'Collaborator' / 'Accomplice' ...]
gsd.job = {
    th = true,
    buffs = {'Sneak Attack', 'Trick Attack', 'Feint', 'Conspirator'},
    modes = {OffenseMode = {'Normal', 'Acc', 'Evasion'}},
}

function gsd.job.post_precast(spell, map, ev)
    if spell.type ~= 'WeaponSkill' then return end
    local sa, ta = gsd.buff('Sneak Attack'), gsd.buff('Trick Attack')
    if sa and ta and sets.buff.SATA then equip(sets.buff.SATA)
    elseif sa and sets.buff['Sneak Attack'] then equip(sets.buff['Sneak Attack'])
    elseif ta and sets.buff['Trick Attack'] then equip(sets.buff['Trick Attack']) end
end

function gsd.job.melee(s)
    if gsd.buff('Feint') and sets.buff.Feint then return set_combine(s, sets.buff.Feint) end
    return s
end
