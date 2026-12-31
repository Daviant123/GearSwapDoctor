"""
A complete Mote-Include job file for every job (his request 2026-11-29: "explore mote, and make sure to always deliver a completely
all encompassing gearswap lua for each job").

What Mote gives (libs\\Mote-Include.lua, read 2026-11-29): sets are picked by name - precast.FC / JA / WS / RA / Waltz / Step ...,
then the spell's custom class, its name, its map (Mote-Mappings: Cure, Curaga, BarElement, Helix, Storm, Utsusemi, ElementalNinjutsu,
Minuet ...), its skill, its type; then CastingMode / WeaponskillMode / RangedMode. Idle: sets.idle[Town|Field][IdleMode][Pet[Engaged]]
[custom groups]; engaged: sets.engaged[CombatForm][CombatWeapon][OffenseMode][HybridMode][custom groups]; then DefenseMode and Kiting.
Hooks: job_setup, user_setup, user_unload, init_gear_sets, job_(post_)precast/midcast/aftercast, job_pet_midcast, job_buff_change,
job_status_change, job_state_change, job_get_spell_map, customize_idle_set, customize_melee_set, job_self_command,
display_current_job_state. Keys (Mote-Globals): F9 Offense, Ctrl+F9 Hybrid, Win+F9 WS mode, F10 / F11 physical / magic defense,
Ctrl+F11 Casting, F12 update, Ctrl+F12 Idle, Alt+F12 defense off, Alt+F10 Kiting.

This file adds, for every job: its modes, the buffs it tracks, its own rules (songs, rolls, steps, Utsusemi, pets, arts, runes ...),
and things every job wants: haste / dual wield tiers from the buffs you have (no GearInfo needed), elemental obi on the right day or
weather, magic burst, Treasure Hunter, Doom and sleep, low-MP refresh, weapon cycling, Moonshade-ready WS mode, kiting. Every set the
code names is either made by Create from his gear or falls back to the set above it (Mote's rule), so nothing is ever missing.
"""

# ---------------------------------------------------------------------------------------------------------------- per job
# modes: OffenseMode, HybridMode, WeaponskillMode, CastingMode, IdleMode (, RangedMode); buffs: tracked in state.Buff;
# states: extra M() lines; logic: Lua for the hooks (see COMMON's calls); ja: abilities with their own precast set when gear boosts them;
# sets: more set paths the logic names (made from gear by job_sets when he has gear for them).
MELEE = ('Normal', 'Acc')
HYBRID = ('Normal', 'PDT')        # (Create's sets: sets.engaged.PDT, sets.idle.PDT)

JOBS = {
    'WAR': dict(
        buffs=('Berserk', 'Aggressor', 'Warcry', 'Mighty Strikes', 'Restraint', 'Retaliation', 'Blood Rage'),
        ja=('Berserk', 'Aggressor', 'Warcry', 'Mighty Strikes', 'Blood Rage', 'Restraint', 'Retaliation', 'Tomahawk', 'Provoke',
            'Warrior\'s Charge', 'Brazen Rush'),
        sets=('sets.buff.Restraint', 'sets.precast.WS.MightyStrikes'),
        logic='''
function job_post_precast(spell, action, spellMap, eventArgs)
    gsd_common_post_precast(spell, spellMap)
    if spell.type == 'WeaponSkill' and buffactive['Mighty Strikes'] and sets.precast.WS.MightyStrikes then
        equip(sets.precast.WS.MightyStrikes)          -- (crits are certain: crit damage instead of crit rate)
    end
end
'''),
    'MNK': dict(
        buffs=('Impetus', 'Footwork', 'Boost', 'Focus', 'Hundred Fists', 'Counterstance'),
        ja=('Boost', 'Focus', 'Dodge', 'Chakra', 'Counterstance', 'Footwork', 'Impetus', 'Mantra', 'Formless Strikes', 'Hundred Fists',
            'Perfect Counter', 'Chi Blast', 'Inner Strength'),
        sets=('sets.buff.Impetus', 'sets.buff.Footwork', 'sets.buff.Boost'),
        logic='''
function job_post_precast(spell, action, spellMap, eventArgs)
    gsd_common_post_precast(spell, spellMap)
    if spell.type == 'WeaponSkill' then
        if buffactive.Impetus and sets.buff.Impetus then equip(sets.buff.Impetus) end
        if buffactive.Footwork and (spell.english == 'Dragon Kick' or spell.english == 'Tornado Kick') and sets.buff.Footwork then
            equip(sets.buff.Footwork)
        end
    end
end

function job_customize_melee(meleeSet)
    if buffactive.Impetus and sets.buff.Impetus then meleeSet = set_combine(meleeSet, sets.buff.Impetus) end
    if buffactive.Boost and sets.buff.Boost then meleeSet = set_combine(meleeSet, sets.buff.Boost) end
    return meleeSet
end
'''),
    'WHM': dict(
        modes=dict(casting=('Normal', 'Resistant')),
        buffs=('Afflatus Solace', 'Afflatus Misery', 'Divine Caress', 'Sacrosanctity', 'Light Arts', 'Addendum: White'),
        ja=('Benediction', 'Divine Seal', 'Afflatus Solace', 'Afflatus Misery', 'Devotion', 'Martyr', 'Divine Caress', 'Sacrosanctity',
            'Asylum'),
        sets=('sets.midcast.CureSolace', 'sets.midcast.CureWeather', 'sets.buff["Divine Caress"]', 'sets.midcast.BarElement',
              'sets.midcast.Raise', 'sets.midcast.Esuna', 'sets.midcast.Auspice', 'sets.midcast.Protectra', 'sets.midcast.Shellra'),
        logic='''
function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spellMap == 'Cure' or spellMap == 'Curaga' then
        if buffactive['Afflatus Solace'] and spellMap == 'Cure' and sets.midcast.CureSolace then equip(sets.midcast.CureSolace) end
        if gsd_element_bonus(spell) and sets.midcast.CureWeather then equip(sets.midcast.CureWeather) end
    end
    if spellMap == 'StatusRemoval' and buffactive['Divine Caress'] and sets.buff['Divine Caress'] then equip(sets.buff['Divine Caress']) end
end
'''),
    'BLM': dict(
        modes=dict(casting=('Normal', 'Resistant', 'Spaekona'), idle=('Normal', 'PDT', 'Refresh')),
        buffs=('Mana Wall', 'Manafont', 'Elemental Seal', 'Cascade'),
        ja=('Manafont', 'Elemental Seal', 'Mana Wall', 'Enmity Douse', 'Manawell', 'Subtle Sorcery', 'Cascade'),
        sets=('sets.buff["Mana Wall"]', 'sets.midcast.Death', 'sets.midcast.Impact', 'sets.midcast.Drain', 'sets.midcast.Aspir',
              'sets.midcast["Elemental Magic"].Resistant'),
        logic='''
function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spell.skill == 'Elemental Magic' and state.CastingMode.value == 'Spaekona' and sets.midcast.Spaekona then
        equip(sets.midcast.Spaekona)                 -- (MP back from Spaekona's Coat: Manafont-free nuking at low MP)
    end
end

function job_customize_idle(idleSet)
    if buffactive['Mana Wall'] and sets.buff['Mana Wall'] then idleSet = set_combine(idleSet, sets.buff['Mana Wall']) end
    return idleSet
end
'''),
    'RDM': dict(
        modes=dict(casting=('Normal', 'Resistant')),
        buffs=('Composure', 'Saboteur', 'Chainspell', 'Stymie'),
        ja=('Chainspell', 'Convert', 'Composure', 'Saboteur', 'Spontaneity', 'Stymie'),
        sets=('sets.midcast.MndEnfeebles', 'sets.midcast.IntEnfeebles', 'sets.midcast.EnfeebleSkill', 'sets.midcast.EnhancingDuration',
              'sets.midcast.EnhancingSkill', 'sets.buff.ComposureOther', 'sets.buff.Saboteur', 'sets.midcast.Refresh',
              'sets.midcast.RefreshSelf', 'sets.midcast.Phalanx', 'sets.midcast.Gain', 'sets.midcast.Enspell'),
        logic='''
-- Mote maps: MND and INT enfeebles, skill-based ones, and enhancing by what it scales with
local gsd_mnd = S{'Paralyze', 'Paralyze II', 'Slow', 'Slow II', 'Addle', 'Addle II', 'Silence', 'Frazzle', 'Frazzle II', 'Inundation'}
local gsd_int = S{'Blind', 'Blind II', 'Gravity', 'Gravity II', 'Sleep', 'Sleep II', 'Sleepga', 'Bind', 'Break', 'Dispel', 'Poison', 'Poison II'}
local gsd_skill_enf = S{'Distract', 'Distract II', 'Distract III', 'Frazzle III', 'Poison II'}
local gsd_skill_enh = S{'Temper', 'Temper II', 'Enfire', 'Enfire II', 'Enblizzard', 'Enblizzard II', 'Enaero', 'Enaero II', 'Enstone',
    'Enstone II', 'Enthunder', 'Enthunder II', 'Enwater', 'Enwater II', 'Gain-STR', 'Gain-DEX', 'Gain-VIT', 'Gain-AGI', 'Gain-INT',
    'Gain-MND', 'Gain-CHR', 'Phalanx', 'Phalanx II'}

function job_get_spell_map(spell, default_spell_map)
    if spell.skill == 'Enfeebling Magic' then
        if gsd_skill_enf:contains(spell.english) then return 'EnfeebleSkill' end
        if gsd_mnd:contains(spell.english) then return 'MndEnfeebles' end
        if gsd_int:contains(spell.english) then return 'IntEnfeebles' end
    elseif spell.skill == 'Enhancing Magic' and not default_spell_map then
        if spell.english:startswith('Gain') then return 'Gain' end
        if spell.english:startswith('En') and not spell.english:startswith('Enl') then return 'Enspell' end
        if gsd_skill_enh:contains(spell.english) then return 'EnhancingSkill' end
        return 'EnhancingDuration'
    end
    return default_spell_map
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spell.skill == 'Enhancing Magic' then
        if spell.target.type == 'SELF' and spellMap == 'Refresh' and sets.midcast.RefreshSelf then equip(sets.midcast.RefreshSelf) end
        if buffactive.Composure and spell.target.type ~= 'SELF' and sets.buff.ComposureOther then equip(sets.buff.ComposureOther) end
    elseif spell.skill == 'Enfeebling Magic' and buffactive.Saboteur and sets.buff.Saboteur then
        equip(sets.buff.Saboteur)
    end
end
'''),
    'THF': dict(
        modes=dict(offense=('Normal', 'Acc', 'Evasion')),
        th=True,
        buffs=('Sneak Attack', 'Trick Attack', 'Feint', 'Conspirator'),
        ja=('Sneak Attack', 'Trick Attack', 'Flee', 'Hide', 'Steal', 'Mug', 'Despoil', 'Feint', 'Collaborator', 'Accomplice',
            'Bully', 'Conspirator', 'Perfect Dodge', 'Larceny'),
        sets=('sets.buff["Sneak Attack"]', 'sets.buff["Trick Attack"]', 'sets.buff.SATA'),
        logic='''
function job_post_precast(spell, action, spellMap, eventArgs)
    gsd_common_post_precast(spell, spellMap)
    if spell.type == 'WeaponSkill' then
        if buffactive['Sneak Attack'] and buffactive['Trick Attack'] and sets.buff.SATA then equip(sets.buff.SATA)
        elseif buffactive['Sneak Attack'] and sets.buff['Sneak Attack'] then equip(sets.buff['Sneak Attack'])
        elseif buffactive['Trick Attack'] and sets.buff['Trick Attack'] then equip(sets.buff['Trick Attack']) end
    end
end
'''),
    'PLD': dict(
        modes=dict(offense=('Normal', 'Acc'), hybrid=('Normal', 'PDT', 'Tank'), casting=('Normal', 'SIRD'), idle=('Normal', 'PDT', 'Tank', 'Refresh')),
        buffs=('Cover', 'Majesty', 'Sentinel', 'Rampart', 'Palisade', 'Divine Emblem'),
        ja=('Invincible', 'Holy Circle', 'Shield Bash', 'Sentinel', 'Cover', 'Rampart', 'Fealty', 'Chivalry', 'Divine Emblem',
            'Sepulcher', 'Palisade', 'Intervene', 'Majesty', 'Provoke'),
        sets=('sets.precast.JA.Enmity', 'sets.midcast.Phalanx', 'sets.midcast.Enmity', 'sets.midcast.Flash', 'sets.buff.Cover',
              'sets.midcast.Cure.SIRD', 'sets.midcast.SIRD', 'sets.midcast.Reprisal', 'sets.midcast.Crusade'),
        logic='''
function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if state.CastingMode.value == 'SIRD' and sets.midcast.SIRD and spell.english ~= 'Phalanx' then equip(sets.midcast.SIRD) end
end

function job_customize_melee(meleeSet)
    if buffactive.Cover and sets.buff.Cover then meleeSet = set_combine(meleeSet, sets.buff.Cover) end
    return meleeSet
end
'''),
    'DRK': dict(
        buffs=('Souleater', 'Last Resort', 'Dark Seal', 'Nether Void', 'Blood Weapon', 'Consume Mana', 'Scarlet Delirium'),
        ja=('Blood Weapon', 'Arcane Circle', 'Last Resort', 'Weapon Bash', 'Souleater', 'Consume Mana', 'Dark Seal', 'Diabolic Eye',
            'Nether Void', 'Arcane Crest', 'Scarlet Delirium', 'Soul Enslavement'),
        sets=('sets.midcast.Drain', 'sets.midcast.Aspir', 'sets.midcast.Absorb', 'sets.midcast["Dread Spikes"]', 'sets.midcast.Endark',
              'sets.buff.Souleater', 'sets.midcast["Dark Magic"]'),
        logic='''
function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if (spellMap == 'Absorb' or spellMap == 'Drain' or spellMap == 'Aspir') and buffactive['Nether Void'] and sets.buff['Nether Void'] then
        equip(sets.buff['Nether Void'])
    end
end
'''),
    'BST': dict(
        modes=dict(idle=('Normal', 'PDT', 'PetDT')),
        buffs=('Killer Instinct', 'Unleash'),
        ja=('Familiar', 'Charm', 'Tame', 'Reward', 'Call Beast', 'Bestial Loyalty', 'Killer Instinct', 'Snarl', 'Spur', 'Run Wild',
            'Unleash', 'Feral Howl'),
        sets=('sets.midcast.Pet.Ready', 'sets.midcast.Pet.ReadyMagic', 'sets.precast.JA.Ready', 'sets.idle.Pet', 'sets.idle.Pet.Engaged',
              'sets.engaged.Pet'),
        logic='''
local gsd_magic_ready = S{'Fireball', 'Molting Plumage', 'Dust Cloud', 'Venom Shower', 'Charged Whisker', 'Purulent Ooze', 'Corrosive Ooze',
    'Aqua Breath', 'Stink Bomb', 'Nectarous Deluge', 'Nepenthic Plunge', 'Foul Waters', 'Scald Spritz', 'Sand Breath', 'Infected Leech',
    'Gloom Spray', 'Spiral Spin', 'Acid Mist', 'TP Drainkiss', 'Sheep Song', 'Bubble Shower', 'Silence Gas', 'Dark Spore', 'Lamb Chop'}

function job_pet_midcast(spell, action, spellMap, eventArgs)
    if gsd_magic_ready:contains(spell.english) and sets.midcast.Pet.ReadyMagic then
        equip(sets.midcast.Pet.ReadyMagic)
        eventArgs.handled = true
    elseif sets.midcast.Pet.Ready then
        equip(sets.midcast.Pet.Ready)
        eventArgs.handled = true
    end
end
'''),
    'BRD': dict(
        modes=dict(casting=('Normal', 'Resistant'), idle=('Normal', 'PDT', 'Refresh')),
        states='''    state.SongMode = M{['description']='Song Mode', 'None', 'Placeholder'}
    state.LullabyMode = M{['description']='Lullaby Instrument', 'Harp', 'Horn'}
    state.MeleeMode = M(false, 'Melee Mode')''',
        binds=(('^`', 'gs c cycle SongMode'), ('!`', 'gs c cycle LullabyMode'), ('!m', 'gs c toggle MeleeMode')),
        buffs=('Pianissimo', 'Troubadour', 'Nightingale', 'Soul Voice', 'Marcato', 'Clarion Call', 'Tenuto'),
        ja=('Soul Voice', 'Pianissimo', 'Troubadour', 'Nightingale', 'Tenuto', 'Marcato', 'Clarion Call'),
        sets=('sets.precast.FC.BardSong', 'sets.midcast.SongEnhancing', 'sets.midcast.SongEnfeeble', 'sets.midcast.SongPlaceholder',
              'sets.midcast.Lullaby', 'sets.midcast.March', 'sets.midcast.Minuet', 'sets.midcast.Madrigal', 'sets.midcast.Minne',
              'sets.midcast.Ballad', 'sets.midcast.Etude', 'sets.midcast.Carol', 'sets.midcast.Paeon', 'sets.midcast.Threnody',
              'sets.midcast.Mambo', 'sets.midcast.Prelude', 'sets.midcast["Honor March"]', 'sets.MeleeWeapons'),
        logic='''
-- Songs: buff songs get the duration set, enemy songs the accuracy set; Placeholder (dummy) songs the harp and no duration gear.
-- Honor March needs Marsyas, Aria of Passion Loughnashade. Melee mode keeps your weapons on (a weapon change costs all your TP).
function job_get_spell_map(spell, default_spell_map)
    if spell.type == 'BardSong' and not default_spell_map then
        if spell.english == 'Honor March' then return 'March' end
    end
    return default_spell_map
end

function job_precast(spell, action, spellMap, eventArgs)
    gsd_common_precast(spell, spellMap, eventArgs)
    if spell.type == 'BardSong' and not buffactive.Pianissimo and spell.target.type == 'PLAYER' and not spell.target.charmed
            and spell.target.name ~= player.name then
        local recasts = windower.ffxi.get_ability_recasts()
        if recasts[112] and recasts[112] < 2 then        -- (Pianissimo first, for a song on one other player)
            send_command('@input /ja "Pianissimo" <me>; wait 1.5; input /ma "' .. spell.english .. '" ' .. spell.target.name)
            eventArgs.cancel = true
        end
    end
end

function job_midcast(spell, action, spellMap, eventArgs)
    if spell.type == 'BardSong' then
        local cls = set.contains(spell.targets, 'Enemy') and 'SongEnfeeble'
            or (state.SongMode.value == 'Placeholder' and 'SongPlaceholder') or 'SongEnhancing'
        if sets.midcast[cls] then equip(sets.midcast[cls]) end
    end
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spell.type ~= 'BardSong' then return end
    if spell.english == 'Honor March' then equip({range = 'Marsyas'}) end
    if spell.english == 'Aria of Passion' then equip({range = 'Loughnashade'}) end
    if spellMap == 'Lullaby' then
        equip({range = (state.LullabyMode.value == 'Harp' and spell.english:contains('Horde')) and 'Daurdabla' or 'Gjallarhorn'})
    end
    if state.SongMode.value == 'Placeholder' and sets.midcast.SongPlaceholder then equip(sets.midcast.SongPlaceholder) end
end

function job_state_change(field, new, old)
    if field == 'Melee Mode' then
        if new and sets.MeleeWeapons then enable('main', 'sub') equip(sets.MeleeWeapons) disable('main', 'sub')
        else enable('main', 'sub') end
    end
end
'''),
    'RNG': dict(
        modes=dict(ranged=('Normal', 'Acc'), offense=('Normal', 'Acc')),
        buffs=('Barrage', 'Double Shot', 'Unlimited Shot', 'Velocity Shot', 'Camouflage', 'Decoy Shot', 'Hover Shot', 'Flurry'),
        ja=('Eagle Eye Shot', 'Sharpshot', 'Barrage', 'Shadowbind', 'Velocity Shot', 'Unlimited Shot', 'Flashy Shot', 'Stealth Shot',
            'Double Shot', 'Bounty Shot', 'Decoy Shot', 'Hover Shot', 'Camouflage', 'Scavenge'),
        sets=('sets.precast.RA', 'sets.midcast.RA', 'sets.midcast.RA.Acc', 'sets.buff.Barrage', 'sets.buff["Double Shot"]',
              'sets.precast.RA.Flurry1', 'sets.precast.RA.Flurry2'),
        logic='''
function job_post_precast(spell, action, spellMap, eventArgs)
    gsd_common_post_precast(spell, spellMap)
    if spell.action_type == 'Ranged Attack' then          -- (Flurry I / II cut the shot's delay: less Snapshot gear needed)
        local f = buffactive[581] and 'Flurry2' or buffactive[265] and 'Flurry1'
        if f and sets.precast.RA[f] then equip(sets.precast.RA[f]) end
    end
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spell.action_type == 'Ranged Attack' then
        if buffactive.Barrage and sets.buff.Barrage then equip(sets.buff.Barrage) end
        if buffactive['Double Shot'] and sets.buff['Double Shot'] then equip(sets.buff['Double Shot']) end
    end
end
'''),
    'SAM': dict(
        buffs=('Hasso', 'Seigan', 'Third Eye', 'Meikyo Shisui', 'Sekkanoki', 'Sengikori'),
        ja=('Meikyo Shisui', 'Warding Circle', 'Third Eye', 'Hasso', 'Meditate', 'Seigan', 'Sekkanoki', 'Konzen-ittai', 'Hamanoha',
            'Hagakure', 'Shikikoyo', 'Blade Bash', 'Sengikori', 'Yaegasumi'),
        sets=('sets.buff["Third Eye"]', 'sets.buff.Sekkanoki', 'sets.buff.Sengikori'),
        logic='''
function job_post_precast(spell, action, spellMap, eventArgs)
    gsd_common_post_precast(spell, spellMap)
    if spell.type == 'WeaponSkill' then
        if buffactive.Sekkanoki and sets.buff.Sekkanoki then equip(sets.buff.Sekkanoki) end
        if buffactive.Sengikori and sets.buff.Sengikori then equip(sets.buff.Sengikori) end
    end
end

function job_customize_melee(meleeSet)
    if buffactive.Seigan and buffactive['Third Eye'] and sets.buff['Third Eye'] then meleeSet = set_combine(meleeSet, sets.buff['Third Eye']) end
    return meleeSet
end
'''),
    'NIN': dict(
        modes=dict(casting=('Normal', 'Resistant')),
        buffs=('Innin', 'Yonin', 'Migawari', 'Futae', 'Sange'),
        ja=('Mijin Gakure', 'Yonin', 'Innin', 'Sange', 'Futae', 'Issekigan', 'Mikage', 'Provoke'),
        sets=('sets.midcast.Utsusemi', 'sets.midcast.ElementalNinjutsu', 'sets.midcast.EnfeeblingNinjutsu', 'sets.midcast.Migawari',
              'sets.buff.Futae', 'sets.buff.Innin', 'sets.buff.Yonin', 'sets.NightMovement', 'sets.DayMovement'),
        logic='''
local gsd_nin_enf = S{'Kurayami: Ni', 'Kurayami: Ichi', 'Hojo: Ni', 'Hojo: Ichi', 'Jubaku: Ichi', 'Aisha: Ichi', 'Yurin: Ichi', 'Dokumori: Ichi'}

function job_get_spell_map(spell, default_spell_map)
    if gsd_nin_enf:contains(spell.english) then return 'EnfeeblingNinjutsu' end
    if spell.english:startswith('Migawari') then return 'Migawari' end
    return default_spell_map
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spellMap == 'ElementalNinjutsu' and buffactive.Futae and sets.buff.Futae then equip(sets.buff.Futae) end
end

function job_customize_melee(meleeSet)
    if buffactive.Innin and sets.buff.Innin then meleeSet = set_combine(meleeSet, sets.buff.Innin) end
    return meleeSet
end

function job_customize_idle(idleSet)              -- (the movement feet that work at this time of day)
    local night = world.time >= 17 * 60 or world.time < 7 * 60
    local mv = night and sets.NightMovement or sets.DayMovement
    if mv then idleSet = set_combine(idleSet, mv) end
    return idleSet
end
'''),
    'DRG': dict(
        buffs=('Spirit Surge', 'Fly High'),
        ja=('Call Wyvern', 'Ancient Circle', 'Jump', 'Spirit Link', 'High Jump', 'Super Jump', 'Spirit Jump', 'Soul Jump', 'Angon',
            'Deep Breathing', 'Spirit Surge', 'Restoring Breath', 'Smiting Breath', 'Steady Wing', 'Spirit Bond', 'Dragon Breaker',
            'Fly High'),
        sets=('sets.precast.JA.Jump', 'sets.midcast.Pet.HealingBreath', 'sets.midcast.Pet.ElementalBreath', 'sets.idle.Pet'),
        logic='''
function job_pet_midcast(spell, action, spellMap, eventArgs)
    if spell.english:startswith('Healing Breath') and sets.midcast.Pet.HealingBreath then
        equip(sets.midcast.Pet.HealingBreath)
        eventArgs.handled = true
    elseif spell.english:endswith('Breath') and sets.midcast.Pet.ElementalBreath then
        equip(sets.midcast.Pet.ElementalBreath)
        eventArgs.handled = true
    end
end

function job_precast(spell, action, spellMap, eventArgs)
    gsd_common_precast(spell, spellMap, eventArgs)
    if spell.type == 'JobAbility' and spell.english:endswith('Jump') and not sets.precast.JA[spell.english] and sets.precast.JA.Jump then
        equip(sets.precast.JA.Jump)                       -- (every jump uses the Jump set when it has none of its own)
    end
end
'''),
    'SMN': dict(
        modes=dict(idle=('Normal', 'PDT', 'Refresh'), casting=('Normal',)),
        buffs=('Astral Flow', 'Astral Conduit', "Avatar's Favor", 'Apogee'),
        ja=('Astral Flow', 'Elemental Siphon', 'Avatar\'s Favor', 'Mana Cede', 'Astral Conduit', 'Apogee'),
        sets=('sets.precast.BloodPactRage', 'sets.precast.BloodPactWard', 'sets.midcast.Pet.BloodPactRage', 'sets.midcast.Pet.PhysicalBloodPact',
              'sets.midcast.Pet.MagicalBloodPact', 'sets.midcast.Pet.BloodPactWard', 'sets.midcast.Pet.DebuffBloodPact', 'sets.idle.Avatar',
              'sets.perp', 'sets.midcast["Summoning Magic"]'),
        logic='''
local gsd_magic_bp = S{'Inferno', 'Earthen Fury', 'Tidal Wave', 'Aerial Blast', 'Diamond Dust', 'Judgment Bolt', 'Searing Light',
    'Howling Moon', 'Ruinous Omen', 'Fire II', 'Stone II', 'Water II', 'Aero II', 'Blizzard II', 'Thunder II', 'Fire IV', 'Stone IV',
    'Water IV', 'Aero IV', 'Blizzard IV', 'Thunder IV', 'Thunderspark', 'Burning Strike', 'Meteorite', 'Nether Blast', 'Flaming Crush',
    'Meteor Strike', 'Heavenly Strike', 'Wind Blade', 'Geocrush', 'Grand Fall', 'Thunderstorm', 'Holy Mist', 'Lunar Bay', 'Night Terror',
    'Level ? Holy', 'Conflag Strike', 'Zantetsuken', 'Sonic Buffet', 'Tornado II', 'Impact', 'Searing Light'}
local gsd_debuff_bp = S{'Lunar Cry', 'Mewing Lullaby', 'Nightmare', 'Lunar Roar', 'Slowga', 'Ultimate Terror', 'Sleepga', 'Eerie Eye',
    'Tidal Roar', 'Diamond Storm', 'Shock Squall', 'Pavor Nocturnus'}

function job_pet_midcast(spell, action, spellMap, eventArgs)
    local s
    if spell.type == 'BloodPactWard' then s = gsd_debuff_bp:contains(spell.english) and sets.midcast.Pet.DebuffBloodPact or sets.midcast.Pet.BloodPactWard
    elseif gsd_magic_bp:contains(spell.english) then s = sets.midcast.Pet.MagicalBloodPact
    else s = sets.midcast.Pet.PhysicalBloodPact end
    s = s or sets.midcast.Pet.BloodPactRage
    if s then equip(s) eventArgs.handled = true end
end

function job_customize_idle(idleSet)
    if pet.isvalid and sets.idle.Avatar then idleSet = set_combine(idleSet, sets.idle.Avatar) end
    if pet.isvalid and sets.perp then idleSet = set_combine(idleSet, sets.perp) end
    return idleSet
end
'''),
    'BLU': dict(
        modes=dict(casting=('Normal', 'Resistant')),
        buffs=('Chain Affinity', 'Burst Affinity', 'Diffusion', 'Efflux', 'Unbridled Learning', 'Convergence'),
        ja=('Azure Lore', 'Chain Affinity', 'Burst Affinity', 'Convergence', 'Diffusion', 'Efflux', 'Unbridled Learning',
            'Unbridled Wisdom'),
        sets=('sets.midcast.BluePhysical', 'sets.midcast.BlueMagical', 'sets.midcast.BlueAccuracy', 'sets.midcast.BlueSkill',
              'sets.midcast.BlueHealing', 'sets.midcast.BlueBuff', 'sets.buff["Chain Affinity"]', 'sets.buff["Burst Affinity"]',
              'sets.buff.Efflux', 'sets.buff.Diffusion', 'sets.magic_burst'),
        logic='''
local gsd_blue_phys = S{'Sinker Drill', 'Heavy Strike', 'Saurian Slide', 'Paralyzing Triad', 'Sudden Lunge', 'Thrashing Assault',
    'Glutinous Dart', 'Bloodrake', 'Vertical Cleave', 'Delta Thrust', 'Quadrastrike', 'Uppercut', 'Disseverment', 'Hysteric Barrage',
    'Frenetic Rip', 'Seedspray', 'Cannonball', 'Benthic Typhoon', 'Empty Thrash', 'Final Sting', 'Goblin Rush', 'Body Slam', 'Vanity Dive',
    'Ram Charge', 'Smite of Rage', 'Asuran Claws', 'Sweeping Gouge', 'Tourbillion', 'Spinal Cleave', 'Whirl of Rage', 'Amorphic Spikes',
    'Barbed Crescent', 'Grand Slam', 'Wild Oats', 'Sickle Slash', 'Claw Cyclone', 'Battle Dance', 'Death Scissors', 'Dimensional Death',
    'Power Attack', 'Terror Touch', 'Mandibular Bite', 'Feather Storm', 'Head Butt', 'Jet Stream', 'Pinecone Bomb', 'Sprout Smack',
    'Bludgeon', 'Screwdriver', 'Helldive', 'Foot Kick', 'Queasyshroom', 'Bilgestorm', 'Embalming Earth', 'Searing Tempest'}
local gsd_blue_acc = S{'Sheep Song', 'Dream Flower', 'Yawn', 'Cruel Joke', 'Absolute Terror', 'Blank Gaze', 'Geist Wall', 'Frightful Roar',
    'Silent Storm', 'Tourbillion', 'Reaving Wind', 'Feather Tickle', 'Infrasonics', 'Sub-zero Smash', 'Blistering Roar', 'Mortal Ray',
    'Jettatura', 'Actinic Burst', 'Venom Shell', 'Light of Penance', 'Cimicine Discharge', 'Auroral Drape', 'Osmosis', 'Stun',
    'Sound Blast', 'Cold Wave', 'Filamented Hold', 'Chaotic Eye', 'Awful Eye', 'Mind Blast', 'Lowing', 'Bad Breath', 'Polar Roar'}
local gsd_blue_heal = S{'Magic Fruit', 'Wild Carrot', 'Healing Breeze', 'White Wind', 'Plenilune Embrace', 'Restoral', 'Pollen',
    'Exuviation', 'Regeneration'}
local gsd_blue_skill = S{'Diamondhide', 'Metallic Body', 'Occultation', 'Magic Barrier', 'Barrier Tusk', 'Atra. Libations', 'Erratic Flutter',
    'Cocoon', 'Refueling', 'Mighty Guard', 'Nat. Meditation', 'Battery Charge', 'Carcharian Verve', 'Harden Shell', 'Pyric Bulwark',
    'Amplification', 'Animating Wail', 'Memento Mori', 'Saline Coat', 'Reactor Cool', 'Plasma Charge', 'Orcish Counterstance'}

function job_get_spell_map(spell, default_spell_map)
    if spell.skill == 'Blue Magic' then
        if gsd_blue_heal:contains(spell.english) then return 'BlueHealing' end
        if gsd_blue_skill:contains(spell.english) then return 'BlueSkill' end
        if gsd_blue_acc:contains(spell.english) then return 'BlueAccuracy' end
        if gsd_blue_phys:contains(spell.english) then return 'BluePhysical' end
        return 'BlueMagical'
    end
    return default_spell_map
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spellMap == 'BluePhysical' then
        if buffactive['Chain Affinity'] and sets.buff['Chain Affinity'] then equip(sets.buff['Chain Affinity']) end
        if buffactive.Efflux and sets.buff.Efflux then equip(sets.buff.Efflux) end
    elseif spellMap == 'BlueMagical' and buffactive['Burst Affinity'] and sets.buff['Burst Affinity'] then
        equip(sets.buff['Burst Affinity'])
    end
    if buffactive.Diffusion and spellMap == 'BlueSkill' and sets.buff.Diffusion then equip(sets.buff.Diffusion) end
end
'''),
    'COR': dict(
        modes=dict(ranged=('Normal', 'Acc'), offense=('Normal', 'Acc')),
        states='''    state.LuzafRing = M(true, "Luzaf's Ring")''',
        binds=(('^`', 'gs c toggle LuzafRing'),),
        buffs=('Triple Shot', 'Snake Eye', 'Crooked Cards'),
        ja=('Wild Card', 'Phantom Roll', 'Quick Draw', 'Random Deal', 'Snake Eye', 'Fold', 'Triple Shot', 'Crooked Cards', 'Cutting Cards',
            'Double-Up'),
        sets=('sets.precast.CorsairRoll', 'sets.precast.CorsairShot', 'sets.precast.CorsairShot.Debuff', 'sets.precast.RA', 'sets.midcast.RA',
              'sets.midcast.RA.Acc', 'sets.buff["Triple Shot"]', 'sets.precast.LuzafRing', 'sets.precast.RA.Flurry1', 'sets.precast.RA.Flurry2'),
        logic='''
-- Rolls get Luzaf's Ring (double the area) unless it's toggled off (Ctrl+`). Quick Draw: damage shots, or the Light / Dark debuff set.
function job_precast(spell, action, spellMap, eventArgs)
    gsd_common_precast(spell, spellMap, eventArgs)
end

function job_post_precast(spell, action, spellMap, eventArgs)
    gsd_common_post_precast(spell, spellMap)
    if (spell.type == 'CorsairRoll' or spell.english == 'Double-Up') and state.LuzafRing.value and sets.precast.LuzafRing then
        equip(sets.precast.LuzafRing)
    elseif spell.type == 'CorsairShot' then
        if (spell.english == 'Light Shot' or spell.english == 'Dark Shot') and (sets.precast.CorsairShot or {}).Debuff then
            equip(sets.precast.CorsairShot.Debuff)
        elseif gsd_element_bonus(spell) and sets.Obi then
            equip(sets.Obi)
        end
    elseif spell.action_type == 'Ranged Attack' then
        local f = buffactive[581] and 'Flurry2' or buffactive[265] and 'Flurry1'
        if f and sets.precast.RA[f] then equip(sets.precast.RA[f]) end
    end
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spell.action_type == 'Ranged Attack' and buffactive['Triple Shot'] and sets.buff['Triple Shot'] then equip(sets.buff['Triple Shot']) end
end
'''),
    'PUP': dict(
        modes=dict(idle=('Normal', 'PDT', 'PetDT'), hybrid=('Normal', 'PDT', 'Pet')),
        states='''    state.PetMode = M{['description']='Automaton', 'Melee', 'Tank', 'Ranged', 'Nuke', 'Heal'}''',
        binds=(('^`', 'gs c cycle PetMode'),),
        buffs=('Overdrive',),
        ja=('Overdrive', 'Activate', 'Repair', 'Deploy', 'Deactivate', 'Retrieve', 'Deus Ex Automata', 'Role Reversal', 'Ventriloquy',
            'Tactical Switch', 'Cooldown', 'Heady Artifice', 'Maneuver'),
        sets=('sets.idle.Pet', 'sets.idle.Pet.Engaged', 'sets.engaged.Pet', 'sets.midcast.Pet.PetWSGear', 'sets.midcast.Pet.Magic',
              'sets.precast.JA.Maneuver', 'sets.precast.JA.Repair', 'sets.buff.Overdrive'),
        logic='''
-- The automaton's weapon skills and spells: Mote's pet_midcast. Its job decides the idle set: sets.idle.Pet[.Engaged][PetMode].
function job_pet_midcast(spell, action, spellMap, eventArgs)
    if spell.type == 'PetMagic' or spell.skill == 'Elemental Magic' then
        if sets.midcast.Pet.Magic then equip(sets.midcast.Pet.Magic) eventArgs.handled = true end
    elseif sets.midcast.Pet.PetWSGear then
        equip(sets.midcast.Pet.PetWSGear)
        eventArgs.handled = true
    end
end

function job_customize_idle(idleSet)
    if pet.isvalid and pet.status == 'Engaged' and sets.idle.Pet and sets.idle.Pet.Engaged and sets.idle.Pet.Engaged[state.PetMode.value] then
        idleSet = sets.idle.Pet.Engaged[state.PetMode.value]
    end
    if buffactive.Overdrive and sets.buff.Overdrive then idleSet = set_combine(idleSet, sets.buff.Overdrive) end
    return idleSet
end
'''),
    'DNC': dict(
        buffs=('Climactic Flourish', 'Building Flourish', 'Saber Dance', 'Fan Dance', 'Presto', 'Striking Flourish', 'Ternary Flourish'),
        ja=('Trance', 'Contradance', 'Saber Dance', 'Fan Dance', 'No Foot Rise', 'Presto', 'Grand Pas', 'Climactic Flourish',
            'Striking Flourish', 'Ternary Flourish', 'Reverse Flourish', 'Building Flourish', 'Violent Flourish', 'Animated Flourish',
            'Wild Flourish', 'Desperate Flourish'),
        sets=('sets.precast.Waltz', 'sets.precast.Samba', 'sets.precast.Jig', 'sets.precast.Step', 'sets.precast.Flourish1',
              'sets.precast.Flourish2', 'sets.precast.Flourish3', 'sets.buff["Climactic Flourish"]', 'sets.buff["Saber Dance"]',
              'sets.precast.Waltz["Healing Waltz"]'),
        logic='''
function job_post_precast(spell, action, spellMap, eventArgs)
    gsd_common_post_precast(spell, spellMap)
    if spell.type == 'WeaponSkill' and buffactive['Climactic Flourish'] and sets.buff['Climactic Flourish'] then
        equip(sets.buff['Climactic Flourish'])
    end
end

function job_customize_melee(meleeSet)
    if buffactive['Saber Dance'] and sets.buff['Saber Dance'] then meleeSet = set_combine(meleeSet, sets.buff['Saber Dance']) end
    return meleeSet
end
'''),
    'SCH': dict(
        modes=dict(casting=('Normal', 'Resistant'), idle=('Normal', 'PDT', 'Refresh')),
        buffs=('Ebullience', 'Rapture', 'Perpetuance', 'Immanence', 'Klimaform', 'Light Arts', 'Dark Arts', 'Addendum: White',
               'Addendum: Black', 'Sublimation: Activated', 'Celerity', 'Alacrity', 'Penury', 'Parsimony'),
        ja=('Tabula Rasa', 'Light Arts', 'Dark Arts', 'Sublimation', 'Enlightenment', 'Libra', 'Modus Veritas', 'Caper Emissarius',
            'Rapture', 'Ebullience', 'Perpetuance', 'Immanence', 'Celerity', 'Alacrity'),
        sets=('sets.midcast.Helix', 'sets.midcast.Kaustra', 'sets.midcast.Storm', 'sets.buff.Ebullience', 'sets.buff.Rapture',
              'sets.buff.Perpetuance', 'sets.buff.Immanence', 'sets.buff.Klimaform', 'sets.buff.Sublimation', 'sets.precast.FC.Grimoire',
              'sets.midcast.Regen', 'sets.midcast.Cursna', 'sets.magic_burst'),
        logic='''
function job_post_precast(spell, action, spellMap, eventArgs)
    gsd_common_post_precast(spell, spellMap)
    -- (Grimoire: Light Arts for white magic or Dark Arts for black cuts the cast time more with the Academic set)
    if spell.action_type == 'Magic' and ((buffactive['Light Arts'] or buffactive['Addendum: White']) and spell.type == 'WhiteMagic'
            or (buffactive['Dark Arts'] or buffactive['Addendum: Black']) and spell.type == 'BlackMagic') and sets.precast.FC.Grimoire then
        equip(sets.precast.FC.Grimoire)
    end
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spell.skill == 'Elemental Magic' then
        if buffactive.Ebullience and sets.buff.Ebullience then equip(sets.buff.Ebullience) end
        if buffactive.Klimaform and spell.element == world.weather_element and sets.buff.Klimaform then equip(sets.buff.Klimaform) end
    elseif spell.skill == 'Enhancing Magic' and buffactive.Perpetuance and sets.buff.Perpetuance then
        equip(sets.buff.Perpetuance)
    end
    if buffactive.Rapture and (spellMap == 'Cure' or spellMap == 'Curaga') and sets.buff.Rapture then equip(sets.buff.Rapture) end
    if buffactive.Immanence and spell.skill == 'Elemental Magic' and sets.buff.Immanence then equip(sets.buff.Immanence) end
end

function job_customize_idle(idleSet)
    if buffactive['Sublimation: Activated'] and sets.buff.Sublimation then idleSet = set_combine(idleSet, sets.buff.Sublimation) end
    return idleSet
end
'''),
    'GEO': dict(
        modes=dict(casting=('Normal', 'Resistant'), idle=('Normal', 'PDT', 'Refresh')),
        buffs=('Entrust', 'Bolster', 'Blaze of Glory', 'Ecliptic Attrition', 'Theurgic Focus', 'Collimated Fervor'),
        ja=('Bolster', 'Full Circle', 'Lasting Emanation', 'Ecliptic Attrition', 'Collimated Fervor', 'Life Cycle', 'Blaze of Glory',
            'Dematerialize', 'Theurgic Focus', 'Concentric Pulse', 'Mending Halation', 'Radial Arcana', 'Entrust', 'Widened Compass'),
        sets=('sets.midcast.Geomancy', 'sets.midcast.Geomancy.Indi', 'sets.midcast.Geomancy.Entrust', 'sets.idle.Pet', 'sets.idle.Luopan',
              'sets.magic_burst', 'sets.midcast.Drain', 'sets.midcast.Aspir'),
        logic='''
-- Indi- spells get the duration set (Entrust: the one for another player), Geo- spells the luopan set; with a luopan out, idle keeps it alive.
function job_get_spell_map(spell, default_spell_map)
    if spell.skill == 'Geomancy' then return spell.english:startswith('Indi') and 'Indi' or 'Geo' end
    return default_spell_map
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spell.skill == 'Geomancy' and spellMap == 'Indi' and sets.midcast.Geomancy then
        local s = buffactive.Entrust and sets.midcast.Geomancy.Entrust or sets.midcast.Geomancy.Indi
        if s then equip(s) end
    end
end

function job_customize_idle(idleSet)
    if pet.isvalid and (sets.idle.Luopan or (sets.idle.Pet ~= nil)) then
        idleSet = set_combine(idleSet, sets.idle.Luopan or sets.idle.Pet)
    end
    return idleSet
end
'''),
    'RUN': dict(
        modes=dict(offense=('Normal', 'Acc'), hybrid=('Normal', 'PDT', 'Tank'), casting=('Normal', 'SIRD'), idle=('Normal', 'PDT', 'Tank', 'Refresh')),
        states='''    state.Rune = M{['description']='Rune', 'Ignis', 'Gelus', 'Flabra', 'Tellus', 'Sulpor', 'Unda', 'Lux', 'Tenebrae'}''',
        binds=(('^`', 'gs c rune'), ('^-', 'gs c cycleback Rune'), ('^=', 'gs c cycle Rune')),
        buffs=('Battuta', 'Embolden', 'Vallation', 'Valiance', 'Liement', 'Pflug', 'Swordplay'),
        ja=('Elemental Sforzo', 'Rune Enchantment', 'Vallation', 'Swordplay', 'Swipe', 'Lunge', 'Pflug', 'Valiance', 'Embolden',
            'Vivacious Pulse', 'Gambit', 'Battuta', 'Rayke', 'Liement', 'One for All', 'Odyllic Subterfuge', 'Elemental Sforzo'),
        sets=('sets.precast.JA.Enmity', 'sets.precast.JA.Lunge', 'sets.midcast.Phalanx', 'sets.midcast.Enmity', 'sets.midcast.SIRD',
              'sets.midcast["Enhancing Magic"]', 'sets.midcast.Temper', 'sets.midcast.Regen', 'sets.midcast.Refresh', 'sets.buff.Embolden',
              'sets.buff.Battuta'),
        logic='''
-- Ctrl+` uses the rune picked with Ctrl+- / Ctrl+=. Lunge / Swipe use a magic attack set.
function job_self_command_more(cmd, eventArgs)
    if cmd[1] == 'rune' then
        send_command('input /ja "' .. state.Rune.value .. '" <me>')
        eventArgs.handled = true
    end
end

function job_precast(spell, action, spellMap, eventArgs)
    gsd_common_precast(spell, spellMap, eventArgs)
    if (spell.english == 'Lunge' or spell.english == 'Swipe') and sets.precast.JA.Lunge then
        equip(sets.precast.JA.Lunge)
        eventArgs.handled = true
    end
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
    if spell.skill == 'Enhancing Magic' and buffactive.Embolden and sets.buff.Embolden then equip(sets.buff.Embolden) end
    if state.CastingMode.value == 'SIRD' and sets.midcast.SIRD and spell.english ~= 'Phalanx' then equip(sets.midcast.SIRD) end
end

function job_state_change(field, new, old)
    if field == 'Rune' then add_to_chat(122, 'Rune: ' .. new) end
end

function job_customize_melee(meleeSet)
    if buffactive.Battuta and sets.buff.Battuta then meleeSet = set_combine(meleeSet, sets.buff.Battuta) end
    return meleeSet
end
'''),
}

# who can dual wield: the job itself, or with this sub
DW_JOBS = ('NIN', 'DNC', 'THF', 'BLU')
DW_SUBS = ('NIN', 'DNC')
CASTERS = ('WHM', 'BLM', 'RDM', 'SCH', 'GEO', 'SMN', 'BRD', 'BLU', 'PLD', 'RUN', 'DRK', 'NIN')


def spec(job):
    """The job's settings with every key filled in."""
    j = dict(JOBS.get((job or '').upper(), {}))
    m = dict(offense=MELEE, hybrid=HYBRID, ws=('Normal', 'Acc'), casting=('Normal',), idle=('Normal', 'PDT', 'Refresh'), ranged=None)
    m.update(j.get('modes') or {})
    j['modes'] = m
    for k in ('buffs', 'ja', 'sets', 'binds'):
        j.setdefault(k, ())
    j.setdefault('states', '')
    j.setdefault('logic', '')
    j.setdefault('th', False)
    return j


def catalogue(job, sub=None):
    """Every set path a complete file for this job names (so Create can make each from his gear): the common ones and the job's own,
    plus a precast.JA set for each of the job's abilities. [(path, what it's for)]."""
    job, sub = (job or '').upper(), (sub or '').upper()
    j = spec(job)
    out = [('sets.buff.Doom', 'Doom: Cursna received, Holy Water'), ('sets.buff.Sleep', 'Asleep: wakes you (Frenzy Sallet, Vim Torque...)'),
           ('sets.TreasureHunter', 'Treasure Hunter (//gs c toggle TH)'), ('sets.Obi', 'Elemental obi: day / weather matches the spell'),
           ('sets.latent_refresh', 'Refresh when MP is under 51 %'), ('sets.defense.MEVA', 'Magic evasion key (F11, cycle MagicalDefenseMode)'),
           ('sets.idle.PDT', 'Idle: damage taken'), ('sets.idle.Refresh', 'Idle: Refresh'), ('sets.precast.WS.Acc', 'Weapon skills: accuracy')]
    if job in CASTERS or sub in ('WHM', 'RDM', 'SCH', 'BLM'):
        out += [('sets.midcast.FastRecast', 'Spells with no set: recast and damage taken'), ('sets.midcast.Utsusemi', 'Utsusemi')]
    if job in DW_JOBS or sub in DW_SUBS:
        out += [('sets.engaged.DW', 'Dual wield, no haste'), ('sets.engaged.DW.LowHaste', 'Dual wield, ~15 % magic haste'),
                ('sets.engaged.DW.MidHaste', 'Dual wield, ~30 % magic haste'), ('sets.engaged.DW.HighHaste', 'Dual wield, ~35 % magic haste'),
                ('sets.engaged.DW.MaxHaste', 'Dual wield, capped magic haste')]
    if 'Tank' in j['modes']['hybrid']:
        out += [('sets.engaged.Tank', 'Fighting while tanking: damage taken, enmity kept'), ('sets.idle.Tank', 'Standing while tanking')]
    if sub == 'DNC' and job != 'DNC':
        out += [('sets.precast.Waltz', 'Curing Waltz'), ('sets.precast.Step', 'Steps: accuracy')]
    out += [(p, '') for p in j['sets']]
    out += [(f'sets.precast.JA["{a}"]', f'{a}: the gear that boosts it') for a in j['ja']]
    seen, res = set(), []
    for p, w in out:
        if p not in seen:
            seen.add(p)
            res.append((p, w))
    return res


def _opts(t):
    return ', '.join(f"'{x}'" for x in t)


COMMON = r'''{head}
-- Made by GearSwap Doctor's Create GearSwap (a complete Mote-Include file). Your sets are in init_gear_sets below; the rules after it.
--
-- KEYS (Mote's):  F9 fight mode ({offense})   Ctrl+F9 damage taken mode ({hybrid})   Win+F9 weapon skill mode ({wsmode})
--   F10 physical defense   F11 magic defense (Ctrl+F10 / cycle: PDT; MDT / MEVA)   Alt+F12 defense off   Alt+F10 kiting
--   Ctrl+F11 casting mode ({casting})   Ctrl+F12 idle mode ({idle})   F12 what's on now{ranged_key}
-- KEYS (this file):  Ctrl+F8 next weapon   Alt+F8 magic burst on / off   Win+F8 Treasure Hunter on / off{job_keys}
-- COMMANDS:  //gs c weapon   //gs c burst   //gs c toggle TH   //gs c cycle <mode>   //gs c update
-- AUTOMATIC:  haste / dual wield tier from your buffs (no GearInfo); elemental obi on the right day or weather; Doom and sleep sets;
--   Refresh set under 51 % MP; Utsusemi: Ichi cancels the shadows it can't overwrite; magic burst set while burst is on.

function get_sets()
    mote_include_version = 2
    include('Mote-Include.lua')
end

function job_setup()
{buffs}
    gsd = {{weapon = 1}}
end

function user_setup()
    state.OffenseMode:options({offense})
    state.HybridMode:options({hybrid})
    state.WeaponskillMode:options({wsmode})
    state.CastingMode:options({casting})
    state.IdleMode:options({idle}){ranged_mode}
    state.PhysicalDefenseMode:options('PDT')
    state.MagicalDefenseMode:options('MDT', 'MEVA')
    state.MagicBurst = M(false, 'Magic Burst')
    state.TH = M({th_default}, 'Treasure Hunter')
{states}
    send_command('bind ^f8 gs c weapon')
    send_command('bind !f8 gs c burst')
    send_command('bind @f8 gs c toggle TH')
{binds}
    gsd_update_haste()
    select_default_macro_book()
end

function user_unload()
    send_command('unbind ^f8')
    send_command('unbind !f8')
    send_command('unbind @f8')
{unbinds}
end

function init_gear_sets()
{sets}
end

---------------------------------------------------------------------------------------------------- shared rules (every job)

-- Magic haste from the buffs you have now (BG Wiki): Haste 15 / Haste II 30 (the buff can't tell them apart: 30, the usual one),
-- March ~15 each, Geo / Indi-Haste 30, Embrava 25, Mighty Guard 15; capped at 43.75 %. It picks the dual wield tier.
function gsd_magic_haste()
    local h = 0
    if buffactive.Haste or buffactive[33] then h = h + 30 end
    if buffactive[580] then h = h + 30 end                         -- (Geo- / Indi-Haste)
    if buffactive.March then h = h + 15 * (buffactive.March == 2 and 2 or 1) end
    if buffactive.Embrava then h = h + 25 end
    if buffactive['Mighty Guard'] then h = h + 15 end
    return math.min(h, 43.75)
end

function gsd_update_haste()
    classes.CustomMeleeGroups:clear()
    local dw = gsd_can_dual_wield()
    state.CombatForm:reset()
    if not dw then return end
    state.CombatForm:set('DW')
    local h = gsd_magic_haste()
    if h >= 43 then classes.CustomMeleeGroups:append('MaxHaste')
    elseif h >= 35 then classes.CustomMeleeGroups:append('HighHaste')
    elseif h >= 30 then classes.CustomMeleeGroups:append('MidHaste')
    elseif h >= 15 then classes.CustomMeleeGroups:append('LowHaste') end
end

function gsd_can_dual_wield()
    if not sets.engaged or not sets.engaged.DW then return false end
    if S{{{dw_jobs}}}:contains(player.main_job) or S{{{dw_subs}}}:contains(player.sub_job) then
        local sub = player.equipment.sub
        return sub ~= nil and sub ~= 'empty' and sub ~= ''
    end
    return false
end

-- The day or weather matches the spell's element: the obi (or Hachirin-no-Obi) adds damage / potency.
function gsd_element_bonus(spell)
    return spell.element and (spell.element == world.weather_element or spell.element == world.day_element)
end

function gsd_common_precast(spell, spellMap, eventArgs)
    -- Utsusemi: Ichi can't overwrite Ni's shadows: they go first (BG Wiki Utsusemi)
    if spell.english == 'Utsusemi: Ichi' and (buffactive['Copy Image'] or buffactive['Copy Image (2)'] or buffactive['Copy Image (3)']) then
        send_command('@wait 1.7; cancel 66; cancel 444; cancel Copy Image; cancel Copy Image (2); cancel Copy Image (3)')
    end
end

function gsd_common_post_precast(spell, spellMap)
    if state.TH.value and sets.TreasureHunter and (spell.target.type == 'MONSTER') and spell.type ~= 'WeaponSkill' then
        equip(sets.TreasureHunter)                          -- (tags the monster with your Treasure Hunter)
    end
end

function gsd_common_post_midcast(spell, spellMap)
    if spell.skill == 'Elemental Magic' or spell.type == 'CorsairShot' or spellMap == 'Helix' or spellMap == 'ElementalNinjutsu' then
        if state.MagicBurst.value and sets.magic_burst then equip(sets.magic_burst) end
        if gsd_element_bonus(spell) and sets.Obi then equip(sets.Obi) end
    end
    if state.TH.value and sets.TreasureHunter and spell.target.type == 'MONSTER' and spell.skill == 'Enfeebling Magic' then
        equip(sets.TreasureHunter)
    end
end

function job_buff_change(buff, gain)
    if buff == 'doom' or buff == 'Doom' then
        if gain then
            if sets.buff.Doom then equip(sets.buff.Doom) disable('neck', 'ring1', 'ring2', 'waist') end
            add_to_chat(167, 'DOOM: Cursna / Holy Water now')
        else
            enable('neck', 'ring1', 'ring2', 'waist')
            handle_equipping_gear(player.status)
        end
    elseif (buff == 'sleep' or buff == 'Sleep') and gain and sets.buff.Sleep and player.status == 'Engaged' then
        equip(sets.buff.Sleep)
    end
    local b = (buff or ''):lower()
    if b == 'haste' or b == 'march' or b == 'embrava' or b == 'mighty guard' or b == 'geo-haste' or b == 'indi-haste' then
        gsd_update_haste()
        if not midaction() then handle_equipping_gear(player.status) end
    end
    if job_buff_change_more then job_buff_change_more(buff, gain) end
end

function job_status_change(new, old)
    gsd_update_haste()
end

function job_sub_job_change(new, old)
    gsd_update_haste()
end

function customize_idle_set(idleSet)
    if player.mpp < 51 and sets.latent_refresh and state.IdleMode.value ~= 'PDT' then idleSet = set_combine(idleSet, sets.latent_refresh) end
    if state.MagicalDefenseMode.value == 'MEVA' and state.DefenseMode.value == 'Magical' and sets.defense.MEVA then
        idleSet = set_combine(idleSet, sets.defense.MEVA)
    end
    if player.main_job ~= 'SCH' and buffactive['Sublimation: Activated'] and sets.buff.Sublimation then   -- (/SCH: Embla Sash)
        idleSet = set_combine(idleSet, sets.buff.Sublimation)
    end
    if job_customize_idle then idleSet = job_customize_idle(idleSet) end
    if buffactive.doom and sets.buff.Doom then idleSet = set_combine(idleSet, sets.buff.Doom) end
    return idleSet
end

function customize_melee_set(meleeSet)
    if state.TH.value and sets.TreasureHunter then meleeSet = set_combine(meleeSet, sets.TreasureHunter) end
    if job_customize_melee then meleeSet = job_customize_melee(meleeSet) end
    if buffactive.doom and sets.buff.Doom then meleeSet = set_combine(meleeSet, sets.buff.Doom) end
    return meleeSet
end

function job_self_command(cmd, eventArgs)
    if cmd[1] == 'weapon' and GSD_WEAPONS and #GSD_WEAPONS > 0 then
        gsd.weapon = gsd.weapon % #GSD_WEAPONS + 1
        equip(sets.weapons[GSD_WEAPONS[gsd.weapon]])
        add_to_chat(122, 'Weapon: ' .. GSD_WEAPONS[gsd.weapon])
        eventArgs.handled = true
    elseif cmd[1] == 'burst' then
        state.MagicBurst:toggle()
        add_to_chat(122, 'Magic burst: ' .. (state.MagicBurst.value and 'ON' or 'off'))
        eventArgs.handled = true
    elseif job_self_command_more then
        job_self_command_more(cmd, eventArgs)
    end
end

function display_current_job_state(eventArgs)
    local msg = 'Fight: ' .. state.OffenseMode.value .. '/' .. state.HybridMode.value .. ' | WS: ' .. state.WeaponskillMode.value
        .. ' | Cast: ' .. state.CastingMode.value .. ' | Idle: ' .. state.IdleMode.value
    if state.DefenseMode.value ~= 'None' then msg = msg .. ' | Defense: ' .. state.DefenseMode.value end
    if state.Kiting.value then msg = msg .. ' | Kiting' end
    if state.MagicBurst.value then msg = msg .. ' | Burst' end
    if state.TH.value then msg = msg .. ' | TH' end
    if state.CombatForm.has_value then msg = msg .. ' | ' .. state.CombatForm.value .. ' ' .. (classes.CustomMeleeGroups[1] or 'no haste') end
    add_to_chat(122, msg)
    eventArgs.handled = true
end

-- (macro book / page for this job: change the numbers to yours)
function select_default_macro_book()
    set_macro_page(1, 1)
end

---------------------------------------------------------------------------------------------------- {job}'s own rules
{logic}
{defaults}'''


# hooks every file must have: the job's own if it has one, else these (so the shared rules always run)
DEFAULT_HOOKS = {
    'job_precast': '''function job_precast(spell, action, spellMap, eventArgs)
    gsd_common_precast(spell, spellMap, eventArgs)
end''',
    'job_post_precast': '''function job_post_precast(spell, action, spellMap, eventArgs)
    gsd_common_post_precast(spell, spellMap)
end''',
    'job_post_midcast': '''function job_post_midcast(spell, action, spellMap, eventArgs)
    gsd_common_post_midcast(spell, spellMap)
end''',
}


def render(head, job, sub, sets_body):
    """The whole Mote file for this job. sets_body: init_gear_sets' lines (gs_create builds them)."""
    job = (job or '').upper()
    j = spec(job)
    m = j['modes']
    buffs = '\n'.join(f'    state.Buff["{b}"] = buffactive["{b}"] or false' for b in j['buffs']) or '    -- (no buffs tracked)'
    binds = '\n'.join(f"    send_command('bind {k} {v}')" for k, v in j['binds'])
    unbinds = '\n'.join(f"    send_command('unbind {k}')" for k, _v in j['binds'])
    job_keys = ''.join(f"   {k.replace('^', 'Ctrl+').replace('!', 'Alt+').replace('@', 'Win+')} {v.replace('gs c ', '')}" for k, v in j['binds'])
    logic = j['logic'].strip('\n')
    defaults = '\n\n'.join(v for k, v in DEFAULT_HOOKS.items() if f'function {k}(' not in logic)
    return COMMON.format(
        head=head, job=job, offense=_opts(m['offense']), hybrid=_opts(m['hybrid']), wsmode=_opts(m['ws']), casting=_opts(m['casting']),
        idle=_opts(m['idle']), ranged_mode=f"\n    state.RangedMode:options({_opts(m['ranged'])})" if m.get('ranged') else '',
        ranged_key='   Alt+F9 ranged mode (' + _opts(m['ranged']) + ')' if m.get('ranged') else '',
        buffs=buffs, states=j['states'], binds=binds, unbinds=unbinds, job_keys=job_keys, sets=sets_body,
        th_default='true' if j['th'] else 'false', dw_jobs=_opts(DW_JOBS), dw_subs=_opts(DW_SUBS), logic=logic,
        defaults=defaults).replace('\r\n', '\n')
