-- Blue Mage (GSD-Include). Spells go to a set by group:
--   your own groups when the file has gsd_settings.blue_groups = { {set = 'STR', kind = 'physical', 'Vertical Cleave', ...}, ... }
--     (each group's set: sets.midcast.<set>; kind: physical / magical / cure / buff / other)
--   otherwise: sets.midcast.BluePhysical / BlueMagical / BlueAccuracy / BlueSkill / BlueHealing / BlueBuff
-- On top: sets.buff['Chain Affinity'] / sets.buff.Efflux (physical), sets.buff['Burst Affinity'] (magical; the burst set while magic burst
-- is on), sets.buff.Diffusion (buffs), sets.midcast.SelfCures (a cure on yourself), sets.precast.FC['Blue Magic'] (casting blue magic).
-- Unbridled spells (Mighty Guard, Carcharian Verve, Harden Shell ...) cast without Unbridled Learning up: Unbridled Learning goes off first,
-- then the spell again (as Kinematics' BLU file does). gsd_settings.auto_unbridled = false turns it off.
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

------------------------------------------------------------------------------------------------ Unbridled Learning first
-- The spells that need Unbridled Learning (or Unbridled Wisdom): every blue spell in res/spells.lua that can't be set (blu_points 0).
local UNBRIDLED = {}
for _, n in ipairs({'Thunderbolt', 'Harden Shell', 'Absolute Terror', 'Gates of Hades', 'Tourbillion', 'Pyric Bulwark', 'Bilgestorm',
    'Bloodrake', 'Droning Whirlwind', 'Carcharian Verve', 'Blistering Roar', 'Uproot', 'Crashing Thunder', 'Polar Roar', 'Mighty Guard',
    'Cruel Joke', 'Cesspool', 'Tearing Gust'}) do UNBRIDLED[n] = true end
gsd.job.unbridled = UNBRIDLED
local UL_RECAST = 81                                   -- (Unbridled Learning's recast id, res/job_abilities.lua)
local asked = {}                                       -- {spell: time}: the cast sent after Unbridled Learning goes through, even with lag

function gsd.job.precast(spell, map, ev)
    if (gsd.settings or {}).auto_unbridled == false or not UNBRIDLED[spell.english or ''] then return end
    if gsd.buff('Unbridled Learning') or gsd.buff('Unbridled Wisdom') then return end
    local t = os.time()
    if asked[spell.english] and t - asked[spell.english] < 8 then asked[spell.english] = nil return end
    local rc = windower.ffxi.get_ability_recasts and windower.ffxi.get_ability_recasts() or {}
    ev.cancel = true                                   -- (without the buff the game refuses the spell anyway)
    if (rc[UL_RECAST] or 0) > 0 then
        gsd.say(('Unbridled Learning is not ready (%d s), so %s can\'t be cast yet'):format(math.ceil(rc[UL_RECAST]), spell.english))
        return
    end
    asked[spell.english] = t
    local tg = spell.target and spell.target.raw or (spell.target and spell.target.type == 'MONSTER' and '<t>') or '<me>'
    gsd.say('Unbridled Learning first, then ' .. spell.english)
    send_command(('input /ja "Unbridled Learning" <me>; wait 1.5; input /ma "%s" %s'):format(spell.english, tg))
end
