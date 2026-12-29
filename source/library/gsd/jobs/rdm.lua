-- Red Mage (GSD-Include). Sets this uses, besides the usual ones:
--   sets.midcast.MndEnfeebles / .IntEnfeebles / .EnfeebleSkill (Distract III, Frazzle III, Poison II: skill-based)
--   sets.midcast.EnhancingDuration    enhancing spells that only need duration (Haste, Refresh on others, Protect ...)
--   sets.midcast.EnhancingSkill       skill-based ones (Temper, Gain-, En-spells, Phalanx)
--   sets.midcast.Enspell / .Gain / .Phalanx / .Refresh / .RefreshSelf (Refresh on yourself: Atrophy Tights etc.)
--   sets.buff.ComposureOther          enhancing on another player under Composure (Lethargy: duration)
--   sets.buff.Saboteur                enfeebling under Saboteur
--   sets.precast.JA['Chainspell' / 'Convert' / 'Composure' / 'Saboteur' / 'Spontaneity' / 'Stymie']
gsd.job = {
    buffs = {'Composure', 'Saboteur', 'Chainspell', 'Stymie'},
    modes = {CastingMode = {'Normal', 'Resistant'}, IdleMode = {'Normal', 'DT', 'Refresh'}},
}

local SKILL_ENF = {Distract = true, ['Distract II'] = true, ['Distract III'] = true, ['Frazzle III'] = true, ['Poison II'] = true}
local SKILL_ENH = {Temper = true, ['Temper II'] = true, Phalanx = true, ['Phalanx II'] = true}

function gsd.job.spell_map(spell, map)
    local n = spell.english
    if spell.skill == 'Enfeebling Magic' and SKILL_ENF[n] then return 'EnfeebleSkill' end
    if spell.skill == 'Enhancing Magic' then
        if map == 'Refresh' or map == 'Regen' or map == 'BarElement' or map == 'BarStatus' or map == 'Protect' or map == 'Shell' then return map end
        if n:find('^Gain%-') then return 'Gain' end
        if n:find('^En%a+') and not n:find('^Enl') and not n:find('^Endark') then return 'Enspell' end
        if SKILL_ENH[n] then return n:find('^Phalanx') and 'Phalanx' or 'EnhancingSkill' end
        return map or 'EnhancingDuration'
    end
    return map
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.skill == 'Enhancing Magic' then
        local me = spell.target and spell.target.type == 'SELF'
        if me and map == 'Refresh' and sets.midcast.RefreshSelf then equip(sets.midcast.RefreshSelf) end
        if not me and gsd.buff('Composure') and sets.buff.ComposureOther then equip(sets.buff.ComposureOther) end
    elseif spell.skill == 'Enfeebling Magic' and gsd.buff('Saboteur') and sets.buff.Saboteur then
        equip(sets.buff.Saboteur)
    end
end
