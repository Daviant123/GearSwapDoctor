-- Summoner (GSD-Include). Sets this uses, besides the usual ones:
--   sets.precast.BloodPactRage / .BloodPactWard   using a Blood Pact (Blood Pact delay: -15 each kind from gear)
--   sets.midcast.Pet.PhysicalBloodPact / .MagicalBloodPact / .BloodPactWard / .DebuffBloodPact   the avatar's Blood Pact
--     (the older names work too: PhysicalBloodPactRage / MagicalBloodPactRage / DebuffBloodPactWard, then BloodPactRage);
--     a pact's own set first: sets.midcast.Pet['Ruinous Omen']; a .Acc sub-set is laid over it when F9 is on Acc
--   one delay set is enough: a missing sets.precast.BloodPactRage uses .BloodPactWard (and the other way round)
--   sets.idle.Avatar                 idle with an avatar out (perpetuation, avatar refresh); sets.perp too, as older files name it
--   sets.idle.PDT.Avatar / .TPEat.Avatar ...   the same for that idle mode (the idle mode's own avatar set wins over sets.idle.Avatar)
--   sets.midcast['Summoning Magic']  summoning
--   sets.precast.JA['Astral Flow' / 'Elemental Siphon' / "Avatar's Favor" / 'Mana Cede' / 'Astral Conduit' / 'Apogee']
-- What it does for you (each can be turned off in gsd_settings):
--   Astral Conduit: while the avatar is in a pact, your own actions don't swap gear (the pact keeps its Blood Pact gear).
--     gsd_settings.conduit_hold = false: swap as usual.
--   Ward countdowns: a ward (Shining Ruby, Hastega, Crimson Howl ...) shows a Timers countdown; gsd_settings.timers = false: none.
--   //gs c pact <kind> [<target>]: the pact of that kind for whichever avatar is out (one macro for every avatar).
--   //gs c siphon: Release, (a storm with /SCH), the spirit of the day or weather, Elemental Siphon, Release, the avatar again.
--     Not in town. gsd_settings.siphon_storm = false: no storm first.
gsd.job = {
    buffs = {'Astral Flow', 'Astral Conduit', "Avatar's Favor", 'Apogee'},
    modes = {IdleMode = {'Normal', 'DT', 'Refresh'}},
    help = {
        '//gs c pact <kind> [<target>]: that pact for the avatar out now. Kinds: cure curaga buffoffense buffdefense buffspecial',
        '    debuff1 debuff2 sleep nuke2 nuke4 bp70 bp75 astralflow (wards on you, the rest on <t>; a target like <st> picks)',
        '//gs c siphon: Release, spirit of the day / weather (a storm first with /SCH), Elemental Siphon, the avatar back',
    },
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

------------------------------------------------------------------------------------------------ Astral Conduit
-- Under Astral Conduit you start pact after pact while the avatar is still doing the last one: a swap now would take its Blood Pact gear off
local function conduit_busy()
    return (gsd.settings or {}).conduit_hold ~= false and gsd.buff('Astral Conduit') and pet_midaction and pet_midaction() and true or false
end

function gsd.job.midcast(spell, map, ev)
    if conduit_busy() then ev.handled = true ev.hold = true end
end

function gsd.job.aftercast(spell, map, ev)
    if conduit_busy() then ev.handled = true ev.hold = true end
end

------------------------------------------------------------------------------------------------ ward countdowns
-- base seconds (Kinematics' SMN table); summoning skill over 300 adds a second each, up to +200 (not Reraise II)
local WARD_SECS = {['Crimson Howl'] = 60, ['Earthen Armor'] = 60, ['Inferno Howl'] = 60, ['Heavenward Howl'] = 60,
    ['Rolling Thunder'] = 120, ['Fleet Wind'] = 120,
    ['Shining Ruby'] = 180, ['Frost Armor'] = 180, ['Lightning Armor'] = 180, ['Ecliptic Growl'] = 180, ['Glittering Ruby'] = 180,
    ['Hastega'] = 180, ['Noctoshield'] = 180, ['Ecliptic Howl'] = 180, ['Dream Shroud'] = 180,
    ['Reraise II'] = 3600}

local function ward_timer(spell)
    local secs = WARD_SECS[spell.english]
    if not secs or spell.type ~= 'BloodPactWard' then return end
    if spell.target and spell.target.type == 'MONSTER' then return end
    if secs <= 180 then
        local skill = tonumber(type(player) == 'table' and type(player.skills) == 'table' and player.skills.summoning_magic) or 0
        secs = secs + math.min(math.max(skill - 300, 0), 200)
    end
    local name = spell.english                         -- (Reraise II on a party member: its own countdown, not yours)
    if spell.target and spell.target.type and spell.target.type ~= 'SELF' and spell.target.name then
        name = ('%s (%s)'):format(spell.english, spell.target.name)
    end
    gsd.timer_del(name)                                -- (the same ward again: a fresh countdown, not two)
    gsd.timer(name, secs)
end

function gsd.job.pet_midcast(spell, map, ev)
    gsd.call(ward_timer, spell)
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
    if conduit_busy() then ev.handled = true ev.hold = true return end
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
        -- (the idle mode's avatar set was already picked: sets.idle.PDT.Avatar. Only when none was - in town, say - is sets.idle.Avatar laid
        -- on top, as before. 2026-12-22: it used to be laid on top always, so PDT / TPEat with an avatar out wore the Normal avatar set.)
        local picked = false
        for _, k in ipairs(gsd.trail or {}) do if k == 'Avatar' then picked = true end end
        if not picked and type(sets.idle.Avatar) == 'table' then s = set_combine(s, sets.idle.Avatar) end
        if sets.perp then s = set_combine(s, sets.perp) end
    end
    return s
end

------------------------------------------------------------------------------------------------ //gs c pact <kind>
-- {kind = {avatar = pact}} (Kinematics' SMN list; names checked against res/job_abilities)
local PACTS = {
    cure = {Carbuncle = 'Healing Ruby'},
    curaga = {Carbuncle = 'Healing Ruby II', Garuda = 'Whispering Wind', Leviathan = 'Spring Water'},
    buffoffense = {Carbuncle = 'Glittering Ruby', Ifrit = 'Crimson Howl', Garuda = 'Hastega', Ramuh = 'Rolling Thunder',
        Fenrir = 'Ecliptic Growl'},
    buffdefense = {Carbuncle = 'Shining Ruby', Shiva = 'Frost Armor', Garuda = 'Aerial Armor', Titan = 'Earthen Ward',
        Ramuh = 'Lightning Armor', Fenrir = 'Ecliptic Howl', Diabolos = 'Noctoshield', ['Cait Sith'] = 'Reraise II'},
    buffspecial = {Ifrit = 'Inferno Howl', Garuda = 'Fleet Wind', Titan = 'Earthen Armor', Diabolos = 'Dream Shroud',
        Carbuncle = 'Soothing Ruby', Fenrir = 'Heavenward Howl', ['Cait Sith'] = 'Raise II'},
    debuff1 = {Shiva = 'Diamond Storm', Ramuh = 'Shock Squall', Leviathan = 'Tidal Roar', Fenrir = 'Lunar Cry',
        Diabolos = 'Pavor Nocturnus', ['Cait Sith'] = 'Eerie Eye'},
    debuff2 = {Shiva = 'Sleepga', Leviathan = 'Slowga', Fenrir = 'Lunar Roar', Diabolos = 'Somnolence'},
    sleep = {Shiva = 'Sleepga', Diabolos = 'Nightmare', ['Cait Sith'] = 'Mewing Lullaby'},
    nuke2 = {Ifrit = 'Fire II', Shiva = 'Blizzard II', Garuda = 'Aero II', Titan = 'Stone II', Ramuh = 'Thunder II', Leviathan = 'Water II'},
    nuke4 = {Ifrit = 'Fire IV', Shiva = 'Blizzard IV', Garuda = 'Aero IV', Titan = 'Stone IV', Ramuh = 'Thunder IV', Leviathan = 'Water IV'},
    bp70 = {Ifrit = 'Flaming Crush', Shiva = 'Rush', Garuda = 'Predator Claws', Titan = 'Mountain Buster', Ramuh = 'Chaotic Strike',
        Leviathan = 'Spinning Dive', Carbuncle = 'Meteorite', Fenrir = 'Eclipse Bite', Diabolos = 'Nether Blast', ['Cait Sith'] = 'Regal Scratch'},
    bp75 = {Ifrit = 'Meteor Strike', Shiva = 'Heavenly Strike', Garuda = 'Wind Blade', Titan = 'Geocrush', Ramuh = 'Thunderstorm',
        Leviathan = 'Grand Fall', Carbuncle = 'Holy Mist', Fenrir = 'Lunar Bay', Diabolos = 'Night Terror', ['Cait Sith'] = 'Level ? Holy'},
    astralflow = {Ifrit = 'Inferno', Shiva = 'Diamond Dust', Garuda = 'Aerial Blast', Titan = 'Earthen Fury', Ramuh = 'Judgment Bolt',
        Leviathan = 'Tidal Wave', Carbuncle = 'Searing Light', Fenrir = 'Howling Moon', Diabolos = 'Ruinous Omen', ['Cait Sith'] = "Altana's Favor"},
}
-- who each pact is used on (res targets): you, you or a party member (you pick), the monster
local SELF_PACTS = {['Healing Ruby II'] = true, ['Whispering Wind'] = true, ['Spring Water'] = true, ["Altana's Favor"] = true}
local PARTY_PACTS = {['Healing Ruby'] = true, ['Reraise II'] = true, ['Raise II'] = true}
local KINDS = {'cure', 'curaga', 'buffoffense', 'buffdefense', 'buffspecial', 'debuff1', 'debuff2', 'sleep', 'nuke2', 'nuke4', 'bp70',
    'bp75', 'astralflow'}

local function is_spirit(name) return type(name) == 'string' and name:find(' Spirit$') ~= nil end

local function pact_target(name, kind)
    if PARTY_PACTS[name] then return '<stpt>' end
    if SELF_PACTS[name] or kind:find('^buff') then return '<me>' end
    return '<t>'
end

function gsd.job.pact(kind, target)
    kind = (kind or ''):lower()
    local list = PACTS[kind]
    if not list then gsd.say('pact kinds: ' .. table.concat(KINDS, ' ')) return end
    if not (pet and pet.isvalid and pet.name) then gsd.say('no avatar out') return end
    if is_spirit(pet.name) then gsd.say(pet.name .. ' has no Blood Pacts') return end
    local name = list[pet.name]
    if not name then gsd.say(pet.name .. ' has no ' .. kind .. ' pact') return end
    if not (target and target:find('^<.+>$')) then target = pact_target(name, kind) end
    send_command(('input /pet "%s" %s'):format(name, target))
end

------------------------------------------------------------------------------------------------ //gs c siphon
local SPIRIT = {Fire = 'Fire Spirit', Ice = 'Ice Spirit', Wind = 'Air Spirit', Earth = 'Earth Spirit', Lightning = 'Thunder Spirit',
    Water = 'Water Spirit', Light = 'Light Spirit', Dark = 'Dark Spirit'}
local SPIRIT_ID = {['Fire Spirit'] = 288, ['Ice Spirit'] = 289, ['Air Spirit'] = 290, ['Earth Spirit'] = 291, ['Thunder Spirit'] = 292,
    ['Water Spirit'] = 293, ['Light Spirit'] = 294, ['Dark Spirit'] = 295}
-- Scholar storms: {name, spell id (= its recast id), Scholar level}
local STORM = {Fire = {'Firestorm', 115, 44}, Ice = {'Hailstorm', 116, 45}, Wind = {'Windstorm', 114, 43}, Earth = {'Sandstorm', 99, 41},
    Lightning = {'Thunderstorm', 117, 46}, Water = {'Rainstorm', 113, 42}, Light = {'Aurorastorm', 119, 48}, Dark = {'Voidstorm', 118, 47}}
local SIPHON_RECAST, RELEASE_RECAST = 175, 172

-- the element to siphon: double weather wins, else the day (single weather of the day's element counts for both)
local function siphon_element()
    local w = world and world.weather_element
    local d = world and world.day_element
    if w and SPIRIT[w] and (tonumber(world.weather_intensity) or 1) >= 2 then return w end
    return SPIRIT[d or ''] and d or (SPIRIT[w or ''] and w) or nil
end

function gsd.job.siphon()
    if gsd.in_town() then gsd.say('no siphon in town') return end
    local rc = windower.ffxi.get_ability_recasts and windower.ffxi.get_ability_recasts() or {}
    if (rc[SIPHON_RECAST] or 0) > 0 then gsd.say(('Elemental Siphon is not ready (%d s)'):format(math.ceil(rc[SIPHON_RECAST]))) return end
    local el = siphon_element()
    if not el then gsd.say('no day / weather element to siphon') return end
    local spirit = SPIRIT[el]
    local out = pet and pet.isvalid and pet.name or nil
    if out == spirit then send_command('input /ja "Elemental Siphon" <me>') return end   -- (the right spirit is out already)
    local avatar = out and not is_spirit(out) and out or nil
    local src = windower.ffxi.get_spell_recasts and windower.ffxi.get_spell_recasts() or {}
    if (src[SPIRIT_ID[spirit]] or 0) > 0 then gsd.say(spirit .. ' is not ready yet') return end
    if out and (rc[RELEASE_RECAST] or 0) > 0 then gsd.say('Release is not ready yet') return end

    local c = {}
    if out then c[#c + 1] = 'input /pet "Release" <me>; wait 1.1' end
    -- /SCH: a storm of that element first makes the spirit's MP larger (only when that weather isn't on already)
    local st = STORM[el]
    if (gsd.settings or {}).siphon_storm ~= false and player and player.sub_job == 'SCH' and world.weather_element ~= el
        and (tonumber(player.sub_job_level) or 49) >= st[3] and (src[st[2]] or 0) == 0 then
        c[#c + 1] = ('input /ma "%s" <me>; wait 5.5'):format(st[1])   -- (2 s to cast, then the ~3 s before the next spell)
    end
    -- (the library's own chain: the auto Release in front of a summon must not stop these casts)
    gsd.dismiss_skip(spirit)
    c[#c + 1] = ('input /ma "%s" <me>; wait 4'):format(spirit)
    c[#c + 1] = 'input /ja "Elemental Siphon" <me>; wait 1'
    c[#c + 1] = 'input /pet "Release" <me>'
    if avatar then
        gsd.dismiss_skip(avatar, 20)                   -- (summoned last, up to ~15 s after this: the spirit is released just before)
        c[#c + 1] = ('wait 2; input /ma "%s" <me>'):format(avatar)
    end
    gsd.say(('siphon: %s (%s)%s'):format(spirit, el, avatar and (', then ' .. avatar .. ' again') or ''))
    send_command(table.concat(c, '; '))
end

function gsd.job.command(args)
    local c = (args[1] or ''):lower()
    if c == 'pact' then gsd.job.pact(args[2], args[3]) return true end
    if c == 'siphon' then gsd.job.siphon() return true end
    return false
end
