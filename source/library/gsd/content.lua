-- GSD-Include content sets: idle and fighting sets for the content you're in, picked by the zone (no key to press).
--   sets.idle.Sortie, sets.engaged.Sortie (and .Acc.Sortie ...), sets.idle.Odyssey, sets.engaged.Dynamis ...  - a content set is used
--   when it's there; when it isn't, the usual set is. GearSwap Doctor builds them with the content's damage taken and Magic Evasion
--   targets (content_targets.py: e.g. Sortie 50 % DT and 550+ Magic Evasion in gear).
-- The Content mode: Auto (by the zone, the default), None (never), or one content to use everywhere (//gs c set Content Sortie).

gsd.CONTENTS = {'Escha', 'Ambuscade', 'Odyssey', 'Dynamis', 'Omen', 'Sortie'}

gsd.content_zones = {
    ["Escha - Zi'Tah"] = 'Escha', ["Escha - Ru'Aun"] = 'Escha', ['Reisenjima'] = 'Escha', ['Reisenjima Sanctorium'] = 'Escha',
    ['Maquette Abdhaljs-LegionA'] = 'Ambuscade', ['Maquette Abdhaljs-LegionB'] = 'Ambuscade',
    ['Walk of Echoes [P1]'] = 'Odyssey', ['Walk of Echoes [P2]'] = 'Odyssey',
    ["Dynamis - San d'Oria [D]"] = 'Dynamis', ['Dynamis - Bastok [D]'] = 'Dynamis', ['Dynamis - Windurst [D]'] = 'Dynamis',
    ['Dynamis - Jeuno [D]'] = 'Dynamis',
    ['Reisenjima Henge'] = 'Omen',
    ["Outer Ra'Kaznar [U1]"] = 'Sortie', ["Outer Ra'Kaznar [U2]"] = 'Sortie', ["Outer Ra'Kaznar [U3]"] = 'Sortie',
}

function gsd.content_now()
    local m = state.Content
    if not m or m.value == 'None' then return 'None' end
    if m.value ~= 'Auto' then return m.value end
    return gsd.content_zones[world and world.area or ''] or 'None'
end

-- the set picker's last step: the content's own set under what was picked, when there is one
function gsd.content_step(s)
    local c = gsd.content_now()
    if c ~= 'None' and type(s) == 'table' and type(s[c]) == 'table' then
        gsd.trail[#gsd.trail + 1] = c
        return s[c]
    end
    return s
end

function gsd.content_start()
    local list = {'Auto', 'None'}
    for _, c in ipairs(gsd.CONTENTS) do list[#list + 1] = c end
    state.Content = gsd.mode(list, 'Content')
    local want = (gsd.settings or {}).content
    if want then state.Content:set(want) end
    if windower and windower.register_event and not gsd.content_event then
        -- (a few seconds after zoning, when GearSwap knows the new zone: //gs c update puts the right sets on and redraws the box)
        gsd.content_event = windower.register_event('zone change', function() send_command('wait 4; gs c update') end)
    end
end
