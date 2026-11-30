-- Blue Mage (GSD-Include). Spells go to a set by group:
--   your own groups when the file has gsd_settings.blue_groups = { {set = 'STR', kind = 'physical', 'Vertical Cleave', ...}, ... }
--     (each group's set: sets.midcast.<set>; kind: physical / magical / cure / buff / other)
--   otherwise: sets.midcast.BluePhysical / BlueMagical / BlueAccuracy / BlueSkill / BlueHealing / BlueBuff
-- On top: sets.buff['Chain Affinity'] / sets.buff.Efflux (physical), sets.buff['Burst Affinity'] (magical; the burst set while magic burst
-- is on), sets.buff.Diffusion (buffs), sets.midcast.SelfCures (a cure on yourself), sets.precast.FC['Blue Magic'] (casting blue magic).
gsd.job = {
    buffs = {'Chain Affinity', 'Burst Affinity', 'Diffusion', 'Efflux', 'Unbridled Learning', 'Convergence'},
    modes = {CastingMode = {'Normal', 'Resistant'}},
}

local PHYS = {}
for _, n in ipairs({'Sinker Drill', 'Heavy Strike', 'Saurian Slide', 'Paralyzing Triad', 'Sudden Lunge', 'Thrashing Assault', 'Glutinous Dart',
    'Bloodrake', 'Vertical Cleave', 'Delta Thrust', 'Quadrastrike', 'Uppercut', 'Disseverment', 'Hysteric Barrage', 'Frenetic Rip',
    'Seedspray', 'Cannonball', 'Benthic Typhoon', 'Empty Thrash', 'Final Sting', 'Goblin Rush', 'Body Slam', 'Vanity Dive', 'Ram Charge',
    'Smite of Rage', 'Asuran Claws', 'Sweeping Gouge', 'Tourbillion', 'Spinal Cleave', 'Whirl of Rage', 'Amorphic Spikes', 'Barbed Crescent',
    'Grand Slam', 'Wild Oats', 'Sickle Slash', 'Claw Cyclone', 'Battle Dance', 'Death Scissors', 'Dimensional Death', 'Power Attack',
    'Terror Touch', 'Mandibular Bite', 'Feather Storm', 'Head Butt', 'Jet Stream', 'Pinecone Bomb', 'Sprout Smack', 'Bludgeon',
    'Screwdriver', 'Helldive', 'Foot Kick', 'Queasyshroom', 'Quad. Continuum', 'Spiral Spin'}) do PHYS[n] = true end
local ACC = {}
for _, n in ipairs({'Sheep Song', 'Dream Flower', 'Yawn', 'Cruel Joke', 'Absolute Terror', 'Blank Gaze', 'Geist Wall', 'Frightful Roar',
    'Silent Storm', 'Reaving Wind', 'Feather Tickle', 'Infrasonics', 'Sub-zero Smash', 'Blistering Roar', 'Mortal Ray', 'Jettatura',
    'Actinic Burst', 'Venom Shell', 'Light of Penance', 'Cimicine Discharge', 'Auroral Drape', 'Osmosis', 'Stun', 'Sound Blast',
    'Cold Wave', 'Filamented Hold', 'Chaotic Eye', 'Awful Eye', 'Mind Blast', 'Lowing', 'Bad Breath', 'Polar Roar', 'Sandspin',
    'Hecatomb Wave', 'Voracious Trunk', 'Fantod'}) do ACC[n] = true end
local HEAL = {}
for _, n in ipairs({'Magic Fruit', 'Wild Carrot', 'Healing Breeze', 'White Wind', 'Plenilune Embrace', 'Restoral', 'Pollen', 'Exuviation',
    'Regeneration'}) do HEAL[n] = true end
local SKILL = {}
for _, n in ipairs({'Diamondhide', 'Metallic Body', 'Occultation', 'Magic Barrier', 'Barrier Tusk', 'Atra. Libations', 'Erratic Flutter',
    'Cocoon', 'Refueling', 'Mighty Guard', 'Nat. Meditation', 'Battery Charge', 'Carcharian Verve', 'Harden Shell', 'Pyric Bulwark',
    'Amplification', 'Animating Wail', 'Memento Mori', 'Saline Coat', 'Reactor Cool', 'Plasma Charge', 'O. Counterstance', 'Uproot'}) do
    SKILL[n] = true
end

-- his own groups (gsd_settings.blue_groups), read once
local groups
local function group_of(name)
    if groups == nil then
        groups = {}
        for _, g in ipairs((gsd.settings or {}).blue_groups or {}) do
            for _, n in ipairs(g) do groups[n:lower()] = {set = g.set, kind = g.kind} end
        end
    end
    return groups[(name or ''):lower()]
end

local function kind_of(spell, map)
    local g = group_of(spell.english)
    if g then return g.kind end
    if map == 'BluePhysical' then return 'physical' end
    if map == 'BlueMagical' then return 'magical' end
    if map == 'BlueHealing' then return 'cure' end
    if map == 'BlueSkill' or map == 'BlueBuff' then return 'buff' end
    return 'other'
end

function gsd.job.spell_map(spell, map)
    if spell.skill ~= 'Blue Magic' then return map end
    local g = group_of(spell.english)
    if g and g.set then return g.set end
    if g then return nil end                        -- (his group with no set of its own: the cast set stays)
    local n = spell.english
    if HEAL[n] then return 'BlueHealing' end
    if SKILL[n] then return 'BlueSkill' end
    if ACC[n] then return 'BlueAccuracy' end
    if PHYS[n] then return 'BluePhysical' end
    return 'BlueMagical'
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.skill ~= 'Blue Magic' then return end
    local k = kind_of(spell, map)
    if k == 'physical' then
        if gsd.buff('Chain Affinity') and sets.buff['Chain Affinity'] then equip(sets.buff['Chain Affinity']) end
        if gsd.buff('Efflux') and sets.buff.Efflux then equip(sets.buff.Efflux) end
    elseif k == 'magical' then
        if gsd.element_bonus(spell) and sets.Obi then equip(sets.Obi) end
        if gsd.buff('Burst Affinity') then
            if state.MagicBurst.value and sets.MagicBurst then equip(sets.MagicBurst)
            elseif sets.buff['Burst Affinity'] then equip(sets.buff['Burst Affinity']) end
        end
    elseif k == 'cure' then
        if spell.target and player and spell.target.name == player.name and sets.midcast.SelfCures then equip(sets.midcast.SelfCures) end
    elseif k == 'buff' then
        if gsd.buff('Diffusion') and sets.buff.Diffusion then equip(sets.buff.Diffusion) end
    end
end
