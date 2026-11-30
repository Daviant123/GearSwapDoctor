-- Paladin (GSD-Include). Sets this uses, besides the usual ones (the FFXIAH PLD guide's sets, as GearSwap Doctor builds them):
--   sets.precast.JA.Enmity                 full enmity: Provoke, Flash, Sentinel, Palisade ... (an ability with no set of its own gets it)
--   sets.midcast.Phalanx / .Enmity / .Flash / .Reprisal / .Crusade / .Cure ['Enhancing Magic'] ...
--   sets.midcast.SIRD                      casting mode SIRD: any spell but Phalanx keeps interruption down (being hit while casting)
--   sets.buff.Cover / sets.buff.Majesty    fighting while Cover is up / cures under Majesty
--   sets.engaged.Tank, sets.idle.Tank      damage taken mode Tank / idle mode Tank
gsd.job = {
    buffs = {'Cover', 'Majesty', 'Sentinel', 'Rampart', 'Palisade', 'Divine Emblem', 'Enlight'},
    modes = {OffenseMode = {'Normal', 'Acc'}, HybridMode = {'Normal', 'DT', 'Tank'}, CastingMode = {'Normal', 'SIRD'},
             IdleMode = {'Normal', 'DT', 'Tank', 'Refresh'}},
}

local ENMITY_JA = {Provoke = true, Sentinel = true, Palisade = true, ['Shield Bash'] = true, ['Holy Circle'] = true, Rampart = true,
                   ['Divine Emblem'] = true, Fealty = true, Chivalry = true, Invincible = true, Intervene = true}

function gsd.job.post_precast(spell, map, ev)
    -- an enmity ability with no set of its own: the full enmity set
    if spell.type == 'JobAbility' and ENMITY_JA[spell.english] and not sets.precast.JA[spell.english] and sets.precast.JA.Enmity then
        equip(sets.precast.JA.Enmity)
    end
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.english == 'Flash' and not sets.midcast.Flash and sets.midcast.Enmity then equip(sets.midcast.Enmity) end
    if state.CastingMode.value == 'SIRD' and sets.midcast.SIRD and spell.english ~= 'Phalanx' then equip(sets.midcast.SIRD) end
    if (map == 'Cure' or map == 'Curaga') and gsd.buff('Majesty') and sets.buff.Majesty then equip(sets.buff.Majesty) end
end

function gsd.job.melee(s)
    if gsd.buff('Cover') and sets.buff.Cover then return set_combine(s, sets.buff.Cover) end
    return s
end
