-- Summoner (GSD-Include). Sets this uses, besides the usual ones:
--   sets.precast.BloodPactRage / .BloodPactWard   using a Blood Pact (Blood Pact delay: -15 each kind from gear)
--   sets.midcast.Pet.PhysicalBloodPact / .MagicalBloodPact / .BloodPactWard / .DebuffBloodPact   the avatar's Blood Pact
--     (falls back to sets.midcast.Pet.BloodPactRage); a pact's own set first: sets.midcast.Pet['Ruinous Omen']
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

function gsd.job.pet_midcast(spell, map, ev)
    local p = sets.midcast.Pet
    local s = p[spell.english]
    if not s then
        if spell.type == 'BloodPactWard' then s = DEBUFF_BP[spell.english] and p.DebuffBloodPact or p.BloodPactWard
        elseif MAGIC_BP[spell.english] then s = p.MagicalBloodPact
        else s = p.PhysicalBloodPact end
        s = s or p.BloodPactRage
    end
    if s then equip(s) ev.handled = true end
end

function gsd.job.idle(s)
    if pet and pet.isvalid then
        if sets.idle.Avatar then s = set_combine(s, sets.idle.Avatar) end
        if sets.perp then s = set_combine(s, sets.perp) end
    end
    return s
end
