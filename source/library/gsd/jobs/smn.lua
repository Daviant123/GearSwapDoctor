-- Summoner (GSD-Include). Sets this uses, besides the usual ones:
--   sets.precast.BloodPactRage / .BloodPactWard   using a Blood Pact (Blood Pact delay: -15 each kind from gear)
--   sets.midcast.Pet.PhysicalBloodPact / .MagicalBloodPact / .BloodPactWard / .DebuffBloodPact   the avatar's Blood Pact
--     (the older names work too: PhysicalBloodPactRage / MagicalBloodPactRage / DebuffBloodPactWard, then BloodPactRage);
--     a pact's own set first: sets.midcast.Pet['Ruinous Omen']; a .Acc sub-set is laid over it when F9 is on Acc
--   one delay set is enough: a missing sets.precast.BloodPactRage uses .BloodPactWard (and the other way round)
--   sets.idle.Avatar                 idle with an avatar out (perpetuation, avatar refresh); sets.perp too, as older files name it
--   sets.midcast['Summoning Magic']  summoning
--   sets.precast.JA['Astral Flow' / 'Elemental Siphon' / "Avatar's Favor" / 'Mana Cede' / 'Astral Conduit' / 'Apogee']
gsd.job = {
    buffs = {'Astral Flow', 'Astral Conduit', "Avatar's Favor", 'Apogee'},
    modes = {IdleMode = {'Normal', 'DT', 'Refresh'}},
}

local MAGIC_BP = {}
for _, n in ipairs({'Inferno', 'Earthen Fury', 'Tidal Wave', 'Aerial Blast', 'Diamond Dust', 'Judgment Bolt', 'Searing Light', 'Howling Moon',
    'Ruinous Omen', 'Fire II', 'Stone II', 'Water II', 'Aero II', 'Blizzard II', 'Thunder II', 'Fire IV', 'Stone IV', 'Water IV', 'Aero IV',
    'Blizzard IV', 'Thunder IV', 'Thunderspark', 'Burning Strike', 'Meteorite', 'Nether Blast', 'Flaming Crush', 'Meteor Strike',
    'Heavenly Strike', 'Wind Blade', 'Geocrush', 'Grand Fall', 'Thunderstorm', 'Holy Mist', 'Lunar Bay', 'Night Terror', 'Level ? Holy',
    'Conflag Strike', 'Zantetsuken', 'Sonic Buffet', 'Tornado II', 'Impact'}) do MAGIC_BP[n] = true end
local DEBUFF_BP = {}
for _, n in ipairs({'Lunar Cry', 'Mewing Lullaby', 'Nightmare', 'Lunar Roar', 'Slowga', 'Ultimate Terror', 'Sleepga', 'Eerie Eye',
    'Tidal Roar', 'Diamond Storm', 'Shock Squall', 'Pavor Nocturnus', 'Somnolence', 'Bitter Elegy'}) do DEBUFF_BP[n] = true end

-- the first of these set names his file has (the library's names, then the older Selindrile / Mote ones)
local NAMES = {
    phys = {'PhysicalBloodPact', 'PhysicalBloodPactRage', 'BloodPactRage'},
    magic = {'MagicalBloodPact', 'MagicalBloodPactRage', 'BloodPactRage'},
    debuff = {'DebuffBloodPact', 'DebuffBloodPactWard', 'BloodPactWard'},
    ward = {'BloodPactWard', 'BuffBloodPactWard'},
}
local function first(p, kind)
    for _, n in ipairs(NAMES[kind]) do
        if type(p[n]) == 'table' then return p[n], n end
    end
end

function gsd.job.pet_midcast(spell, map, ev)
    local p = sets.midcast and sets.midcast.Pet
    if type(p) ~= 'table' then return end
    local s, name = p[spell.english], spell.english
    if type(s) ~= 'table' then
        local kind = (spell.type == 'BloodPactWard') and (DEBUFF_BP[spell.english] and 'debuff' or 'ward')
            or (MAGIC_BP[spell.english] and 'magic' or 'phys')
        s, name = first(p, kind)
        if not s and kind == 'debuff' then s, name = first(p, 'ward') end
    end
    if not s then return end
    gsd.trail = {'sets', 'midcast', 'Pet', name}
    -- F9's fight mode picks a sub-set laid over it: sets.midcast.Pet['Flaming Crush'].Acc (as the older files had it)
    local m = state and state.OffenseMode and state.OffenseMode.value
    if m and m ~= 'Normal' and type(s[m]) == 'table' then
        s = set_combine(s, s[m])
        gsd.trail[#gsd.trail + 1] = m
    end
    equip(s) gsd.worn() ev.handled = true
end

-- starting a pact: a Rage pact with no sets.precast.BloodPactRage uses the Ward one (and the other way round): one delay set covers both
function gsd.job.precast(spell, map, ev)
    if spell.type ~= 'BloodPactRage' and spell.type ~= 'BloodPactWard' then return end
    local p = sets.precast or {}
    local other = spell.type == 'BloodPactRage' and 'BloodPactWard' or 'BloodPactRage'
    if type(p[spell.type]) ~= 'table' and type(p[other]) == 'table' then
        local s = p[other]
        if type(s[spell.english]) == 'table' then s = s[spell.english] end
        gsd.trail = {'sets', 'precast', other}
        equip(s) gsd.worn() ev.handled = true
    end
end

function gsd.job.idle(s)
    if pet and pet.isvalid then
        if sets.idle.Avatar then s = set_combine(s, sets.idle.Avatar) end
        if sets.perp then s = set_combine(s, sets.perp) end
    end
    return s
end
