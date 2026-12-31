# GSD-Include: the keys and sets for every job

GearSwap Doctor's own GearSwap library. A job file is its sets and a few settings; the library does the rest. In game, `//gs c help` lists the keys and `//gs c show` says which set is on and why. (This page is made from the library's own files: GearSwap Doctor writes it.)

## Every job

| Key | Does |
|---|---|
| F9 | `//gs c cycle OffenseMode` |
| Ctrl+F9 | `//gs c cycle HybridMode` |
| Win+F9 | `//gs c cycle WeaponskillMode` |
| Alt+F9 | `//gs c cycle RangedMode` |
| F10 | `//gs c set DefenseMode Physical` |
| Ctrl+F10 | `//gs c cycle PhysicalDefenseMode` |
| Alt+F10 | `//gs c toggle Kiting` |
| F11 | `//gs c set DefenseMode Magical` |
| Ctrl+F11 | `//gs c cycle CastingMode` |
| Alt+F11 | `//gs c cycle MagicalDefenseMode` |
| F12 | `//gs c show` |
| Ctrl+F12 | `//gs c cycle IdleMode` |
| Alt+F12 | `//gs c reset DefenseMode` |
| Ctrl+F8 | `//gs c cycle Weapons` |
| Alt+F8 | `//gs c toggle MagicBurst` |
| Win+F8 | `//gs c toggle TH` |

Also: the on-screen box (click a mode to change it, right click back, drag it; `//gs c hud` hides it), your modes kept for next time, content sets (`sets.idle.Sortie`, `sets.engaged.Odyssey` ...) worn by themselves in that zone (`//gs c set Content None` stops it), `sets.Kiting` while running idle, Doom / charm / Reraise warnings.

A press that can't go off (on recast, no MP, under 1000 TP, silenced, amnesia, asleep) changes no gear and the chat says why.

While somebody casts on you: `sets.Cure_Received` (under 75% HP), `sets.Phalanx_Received` (Phalanx II), `sets.Refresh_Received`, `sets.Sheltered` (Protect / Shell); weapons never change. In a Reive: `sets.Reive`, or the Reive neck you own.

A nuke, -ga, helix or Ninjutsu nuke on recast or short of MP casts the next tier down that is ready (Stone V -> Stone IV). `//gs c nuke | ga | ja | helix | storm | ninjutsu [target]`: the best ready tier of your element (Win+F11 on BLM / SCH / RDM / GEO / NIN / DRK, `//gs c cycle Element`); after a skillchain on your target the element turns to one that bursts it. `sets.Obi` also on cures, Drain and Aspir on their day / in their weather. Scholar: `sets.precast.FC.Grimoire` for white magic under Light Arts, black magic under Dark Arts. A chat line when your food wears off; paralyzed with a Remedy in your inventory: it is used. A few seconds after loading, one chat line names the pieces your sets use that sit in a safe, storage or other bag GearSwap can't reach (`//gs c gearcheck`). `//gs c lock ranged` (Win+F12 on COR / RNG) keeps your gun or bow.

**Ideas from other games** (each can be turned off in `gsd_settings`): after every swap the gear you really wear is checked; a piece that did not go on gets one red line and a "Gear not on" line in the box (`//gs c fix`, `verify = false`). A slot can list stand-ins: `head = {"Nyame Helm", "Malignance Chapeau"}` wears the first you can reach (`stand_in = false`). "Buffs down" in the box while food, Reraise, Haste or a job buff you keep up is missing; `//gs c ready` lists them (`watch = false`). Recast row for your job's key abilities, with a sound if you put a `data/gsd/ready.wav` there (`recasts = false`, `chime = false`). `//gs c diff <set>` and `//gs c saveset <set>` + `confirm`: save what you wear into a set, kept in `<Name>_<JOB>_saved.lua` (your job file is never written; `saveset = false`). A warning when you engage with a slip-up (Kiting on, a slot locked, dual wield weapons on a sub job without it ...; `engage_check = false`). `//gs c alert add <move> [set]`: a big warning and that set while a monster readies the move (off until `alerts = true`). `//gs c preview <set>`: what a set would put on, nothing equipped. `//gs c hits`: the last hits on you and the set you wore; on death by itself (`recap = false`). `//gs c report`: weapon skill average by set, buff uptime, kill time (`report_auto = true`: after each fight). Low-stock line for ninja tools, Echo Drops, Remedy, Holy Water, Reraise items (`stock = false`, or your own amounts). Party line: your other characters' TP, HP and missing buffs in the box (off until `party_line = true` or `//gs c partyline`). `//gs c loadout <name>`: modes, macros, lockstyle and BLU spells at once (`loadouts = {...}`). Resist memory: the box says what the monster you target resisted (`resists = false`). GearSwap Doctor's haste and accuracy news goes in the box, not the chat, when the box is on.

Settings (`gsd_settings = {...}` in the job file): `modes = {OffenseMode = {...}}`, `macro = {book = 1, page = 1}`, `lockstyle = 3`, `hud = false`, `remember_modes = false`, `auto_move = false`, `press_guard = false`, `received = false`, `received_hp = 75`, `reive = false`, `auto_dismiss = false` (no Full Circle / Release before a new Geo- bubble or avatar), `step_down = false`, `burst_element = false`, `obi_heals = false`, `grimoire = false`, `food_warn = false`, `remedy = false`, `gear_check = false`, `content = 'None'`, `keys = {{'^`', 'cycle X'}}`, `auto = false` (or `auto = {DefenseMode = false}`).

**Auto** (every mode starts on it): Fight steps up to Acc when you miss (under 85%) and back down when you hit everything; Weapon skill follows it; Damage taken and Idle go DT while a monster hits you, under 60% / 75% HP or in content; Idle goes Refresh under 70% MP; Casting goes Resistant after your target resists you (SIRD while hit); Defense goes on under 35% HP while hit and off over 70%; Magic burst is on 9 s after a skillchain on your target; Treasure Hunter is on until you have hit your target once; Kiting is on while you run. A key or click picks by hand; after the last value comes Auto again.

Your own extra rules can go in `<Name>_<JOB>_rules.lua`: `user_precast(spell, map, ev)`, `user_midcast`, `user_aftercast`, `user_idle(set)`, `user_melee(set)`, `user_buff_change(buff, gain)`, `user_command(args)`.

## Black Mage (BLM)

Sets this uses, besides the usual ones:

- sets.midcast['Elemental Magic'][.HighTierNuke / .LowTierNuke][.Resistant]   nukes (Selindrile's names work too)
- sets.midcast.Spaekona       nukes in casting mode Spaekona (Spaekona's Coat: MP back, for nuking at low MP)
- sets.midcast.Death / .Impact / .Drain / .Aspir / .ElementalEnfeeble / .IntEnfeebles / .MndEnfeebles
- sets.buff['Mana Wall']      idle while Mana Wall is up (its damage taken is MP: the MP / damage taken set)
- sets.precast.JA['Manafont' / 'Elemental Seal' / 'Mana Wall' / 'Enmity Douse' / 'Manawell' / 'Subtle Sorcery' / 'Cascade']

## Blue Mage (BLU)

Spells go to a set by group:

- your own groups when the file has gsd_settings.blue_groups = { {set = 'STR', kind = 'physical', 'Vertical Cleave', ...}, ... }
- (each group's set: sets.midcast.<set>; kind: physical / magical / cure / buff / other) otherwise: sets.midcast.BluePhysical / BlueMagical / BlueAccuracy / BlueSkill / BlueHealing / BlueBuff On top: sets.buff['Chain Affinity'] / sets.buff.Efflux (physical), sets.buff['Burst Affinity'] (magical; the burst set while magic burst is on), sets.buff.Diffusion (buffs), sets.midcast.SelfCures (a cure on yourself), sets.precast.FC['Blue Magic'] (casting blue magic). Unbridled spells (Mighty Guard, Carcharian Verve, Harden Shell ...) cast without Unbridled Learning up: Unbridled Learning goes off first, then the spell again (as Kinematics' BLU file does). gsd_settings.auto_unbridled = false turns it off.

## Bard (BRD)

Sets this uses, besides the usual ones:

- Ctrl+`: `//gs c cycle SongMode`
- Alt+`: `//gs c cycle LullabyMode`
- Alt+M: `//gs c toggle MeleeMode`

- sets.precast.FC.BardSong            casting songs (Song spellcasting time + Fast Cast, one 80 % cap)
- sets.midcast.SongEnhancing          buff songs: duration and All songs + (Minuet, March, Madrigal ... their own sets go on top:
- sets.midcast.March, .Minuet, .Ballad, .Paeon ...)
- sets.midcast.SongEnfeeble           enemy songs: magic accuracy, CHR, skill (Lullaby, Elegy, Threnody ...)
- sets.midcast.SongPlaceholder        dummy songs (Song mode Placeholder, Ctrl+`): the harp, no duration gear, so they're overwritten
- sets.MeleeWeapons                   Melee mode (Alt+M): these weapons go on and stay locked (buff songs still swap, below) Rules (BG Wiki / the Bard guides): Honor March only with Marsyas, Aria of Passion only with Loughnashade; Horde Lullaby with the harp
- (Lullaby mode Harp) for range, else Gjallarhorn; a song on one other player gets Pianissimo first. Song weapon (his ask 2026-12-25: "use carnwhen whenever a buff song is cast, regardless of if the lock is on"): every buff song puts Carnwenhan in hand (+50 % duration), even with your weapons locked (Weapons mode, Melee mode, //gs c lock, the Doctor's weapon lock) and even while fighting. Changing the main weapon costs your TP. Enemy songs and dummies (Paeon, Song mode Placeholder) keep what's in hand. After the song a locked weapon goes back on and stays locked; in Melee mode under Nightingale / Troubadour Carnwenhan stays until both wear off (a chain of songs). gsd_settings.song_weapon = 'Name': another weapon; false: never swap. Only if you own it. Song mode (Ctrl+`): Placeholder = a dummy song in the harp, no duration gear; FullLength = your full buff song set, but in the extra-song harp (gsd_settings.extra_harp, Daurdabla by default) for the extra song. FullLength goes back to None after one song (as Kinematics' ExtraSongsMode does); Placeholder stays for the next dummy. gsd_settings.song_reset = 'all': both reset, false: neither. Song countdowns (Windower's Timers plugin; gsd_settings.timers = false: none): each buff song you sing gets one, by target. When a new song would make more than you can hold (gsd_settings.song_slots, 2; +1 under Clarion Call, + gsd_settings.harp_slots (Daurdabla 2, Terpander 1) with the extra harp in hand), the oldest countdown goes. Length: gsd_settings.song_duration (your song length with your gear, 120 s if not set), doubled under Troubadour.

## Beastmaster (BST)

Sets this uses, besides the usual ones:

- sets.precast.JA.Ready / sets.precast.JA['Ready']   using a Ready move (Ready recast gear)
- sets.midcast.Pet.Ready          the pet's physical Ready moves (pet attack, accuracy, TP)
- sets.midcast.Pet.ReadyMagic     the pet's magic Ready moves (pet magic attack / accuracy)
- sets.precast.JA.Reward / .Charm / .Familiar / ['Call Beast'] / ['Bestial Loyalty'] / ['Killer Instinct'] / .Spur / ['Feral Howl'] ...
- sets.idle.Pet / sets.idle.Pet.Engaged / sets.engaged.Pet    with a pet out (idle mode PetDT: the pet's damage taken)

## Corsair (COR)

Ranged mode: Alt+F9; Luzaf's Ring on / off: Ctrl+`. Sets this uses, besides the usual ones:

- Ctrl+`: `//gs c toggle LuzafRing`

- sets.precast.CorsairRoll [['Chaos Roll'] ...]   rolls (Phantom Roll +, duration); Double-Up uses it too
- sets.precast.LuzafRing         rolls with Luzaf's Ring (double the area) while LuzafRing is on
- sets.precast.CorsairShot       Quick Draw damage shots (the obi goes on when the day / weather helps)
- sets.precast.CorsairShot.Debuff    Light Shot / Dark Shot (magic accuracy)
- sets.precast.RA [.Flurry1 / .Flurry2], sets.midcast.RA [.Acc], sets.buff['Triple Shot'] [.Crit]
- (Mote names work too: sets.buff.Tripleshot / TripleShot, and TripleshotCrit in Crit mode)
- sets.precast.WS['Leaden Salute' / 'Last Stand' / 'Wildfire' / 'Savage Blade' ...]
- sets.Obi                       Leaden Salute, Wildfire, Aeolian Edge, Quick Draw on their element's day / in its weather (Hot Shot: both, or double weather)
- sets.Orpheus                   the same when the monster is close (Orpheus's Sash; optional): whichever adds more After each roll: what it boosts and its lucky / unlucky numbers (gsd_settings.roll_info = false: not). Bullets (gsd_settings.ammo_check = false turns these off):
- gsd_settings.ammo = {ra = 'Chrono Bullet', ws = 'Chrono Bullet', mws = 'Living Bullet', qd = 'Hauksbok Bullet', warn = 15, keep = {'Animikii Bullet'}}   (all optional) ra / ws / mws / qd: the bullet put on for shots, ranged weapon skills, magic weapon skills (Leaden Salute, Wildfire, Hot Shot) and Quick Draw. A shot or Quick Draw is stopped when you have none of its bullet left, with a warning once at <warn> or fewer (15). The Quick Draw bullet, Hauksbok and Animikii Bullets and the keep list are never fired by a shot or weapon skill (they cost a lot).

## Dancer (DNC)

Sets this uses, besides the usual ones (Waltz, Samba, Jig, Step, Flourish1-3 are ability types: the library finds sets.precast.Waltz, sets.precast.Step ... by themselves):

- sets.precast.Waltz ['Healing Waltz'], sets.precast.Samba, sets.precast.Jig, sets.precast.Step, sets.precast.Flourish1/2/3
- sets.buff['Climactic Flourish']   weapon skills under Climactic Flourish (crit damage)
- sets.buff['Saber Dance']          fighting under Saber Dance;  sets.buff['Fan Dance'] too
- sets.precast.JA.Trance / ['No Foot Rise'] / ['Grand Pas'] ... //gs c step: your main step on <t> (mode MainStep); with AltStep mode on (UseAltStep), main and alt steps take turns (as Kinematics' DNC file does).

## Dragoon (DRG)

Sets this uses, besides the usual ones:

- sets.precast.JA.Jump            every jump with no set of its own (Jump, High Jump, Spirit Jump, Soul Jump, Super Jump)
- sets.precast.JA['Spirit Link' / 'Call Wyvern' / 'Ancient Circle' / 'Angon' / 'Deep Breathing' / 'Spirit Surge' / 'Steady Wing' ...]
- sets.midcast.Pet.HealingBreath  the wyvern's Healing Breath (wyvern HP, breath potency)
- sets.midcast.Pet.ElementalBreath    its elemental breaths
- sets.idle.Pet                   with the wyvern out
- sets.buff['Spirit Surge']       fighting under Spirit Surge

## Dark Knight (DRK)

Sets this uses, besides the usual ones:

- sets.midcast.Drain / .Aspir / .Absorb / ['Dread Spikes'] / .Endark / ['Dark Magic'] / ['Elemental Magic'] ...
- sets.buff['Nether Void']     Drain / Aspir / Absorb under Nether Void (Dark Seal and Nether Void boost them)
- sets.buff['Dark Seal']       Dark Magic under Dark Seal (Fallen's Burgeonet: duration / potency)
- sets.buff.Souleater          fighting under Souleater (HP spent: a set that keeps your HP up)
- sets.engaged.<weapon>.AM3 / .AM  with Aftermath (the weapon in your hand; .PDT.AM3, .Acc.AM3 ... for a mode; the Doctor's Aftermath feature also does this)
- sets.precast.JA['Blood Weapon' / 'Arcane Circle' / 'Last Resort' / 'Souleater' / 'Diabolic Eye' / 'Nether Void' / 'Scarlet Delirium' ...]

## Geomancer (GEO)

Sets this uses, besides the usual ones (BG Wiki Category:Geomancy, FFXIAH Bubble Trouble):

- sets.precast.FC.Geomancy                    casting geomancy (the handbell stays in)
- sets.midcast.Geomancy                       Geo- spells: Geomancy + Handbell skill to 900, Geomancy + (Idris, Bagua Charm)
- sets.midcast.Geomancy.Indi                  Indi- spells: the same skill plus Indi duration
- sets.midcast.Geomancy.DW / .Indi.DW         the same while fighting with your weapons locked (no main / sub in them)
- sets.buff.Entrust (.DW)                     an Indi- spell under Entrust (skill and duration; Geomancy + does nothing for it)
- sets.buff['Blaze of Glory']                 a Geo- spell under Blaze of Glory
- sets.idle.Pet                               a luopan out: its damage taken and Pet: Regen (your damage taken too) A set with a handbell in it always gets an empty ammo slot (the two can't be worn together); gsd_settings.keep_handbell = true keeps the bell in all the time, luopan or not, through other spells and weapon skills too (their ammo would take it off).
- sets.midcast['Elemental Magic'].HighTierNuke / .LowTierNuke   (as Selindrile names them) Every Geo- / Indi- cast wears a handbell (its Geomancy + and Handbell skill make the bubble stronger): the one the set names when you have it, else the best one you have (Dunna, Nepote Bell, Filiae Bell, Eminent Bell, Matre Bell); the ammo slot is emptied for it. Indi- countdown: a finished Indi- spell shows a Timers countdown (the old one goes); an Entrusted one gets its own, with the target's name. gsd_settings.indi_duration = <seconds> when your gear makes it last longer than 180; gsd_settings.timers = false: none.

## Monk (MNK)

Sets this uses, besides the usual ones:

- sets.buff.Impetus     fighting and weapon skills under Impetus (Bhikku Cyclas: the attack / crit it builds)
- sets.buff.Footwork    Dragon Kick / Tornado Kick under Footwork (kick damage)
- sets.buff.Boost       fighting while Boost is up
- sets.precast.JA['Boost' / 'Focus' / 'Dodge' / 'Chakra' / 'Counterstance' / 'Footwork' / 'Impetus' / 'Mantra' / 'Formless Strikes' ...]

## Ninja (NIN)

Sets this uses, besides the usual ones (spell kinds from the library: Utsusemi, ElementalNinjutsu, EnfeeblingNinjutsu):

- sets.midcast.Utsusemi / .ElementalNinjutsu / .EnfeeblingNinjutsu / .Migawari / ['Yain: Ichi'] ...
- sets.buff.Futae                 a nuke under Futae
- sets.buff.Innin / sets.buff.Yonin    fighting under them
- sets.NightMovement / sets.DayMovement   idle movement gear that works at this time of day (Hachiya Kyahan: night)
- sets.precast.JA['Mijin Gakure' / 'Yonin' / 'Innin' / 'Sange' / 'Futae' / 'Issekigan' / 'Mikage' / 'Provoke']

## Paladin (PLD)

Sets this uses, besides the usual ones (the FFXIAH PLD guide's sets, as GearSwap Doctor builds them):

- sets.precast.JA.Enmity                 full enmity: Provoke, Flash, Sentinel, Palisade ... (an ability with no set of its own gets it)
- sets.midcast.Phalanx / .Enmity / .Flash / .Reprisal / .Crusade / .Cure ['Enhancing Magic'] ...
- sets.midcast.SIRD                      casting mode SIRD: any spell but Phalanx keeps interruption down (being hit while casting)
- sets.buff.Cover / sets.buff.Majesty    fighting while Cover is up / cures under Majesty
- sets.engaged.Tank, sets.idle.Tank      damage taken mode Tank / idle mode Tank

## Puppetmaster (PUP)

Automaton mode: Ctrl+` (Melee, Tank, Ranged, Nuke, Heal). Sets this uses, besides the usual ones:

- Ctrl+`: `//gs c cycle PetMode`

- sets.idle.Pet / sets.idle.Pet.Engaged [.Melee / .Tank / .Ranged / .Nuke / .Heal]   with the automaton out / fighting
- sets.engaged.Pet                     you and the automaton both fighting (not with a healer automaton: then sets.engaged)
- sets.midcast.Pet.PetWSGear           the automaton's weapon skills (it uses them on its own: pet midcast)
- sets.midcast.Pet.Magic               the automaton's spells
- sets.precast.JA.Maneuver / .Repair / ['Deus Ex Automata'] / .Overdrive ...;  sets.buff.Overdrive The automaton mode follows the head you put on it (Harlequin: Melee, Valoredge: Tank, Sharpshot: Ranged, Stormwaker / Spiritreaver:
- Nuke, Soulsoother: Heal; as Kinematics' PUP file does) when it's called; gsd_settings.pup_head_mode = false: you pick it by hand. //gs c maneuver 1-4: that maneuver for the automaton mode (Melee: Fire, Thunder, Wind, Light ...). Your own lists:
- gsd_settings.maneuvers = {Melee = {'Fire', 'Thunder', 'Wind', 'Light'}, Tank = {...}, ...}

## Red Mage (RDM)

Sets this uses, besides the usual ones:

- sets.midcast.MndEnfeebles / .IntEnfeebles / .EnfeebleSkill (Distract III, Frazzle III, Poison II: skill-based)
- sets.midcast.EnhancingDuration    enhancing spells that only need duration (Haste, Refresh on others, Protect ...)
- sets.midcast.EnhancingSkill       skill-based ones (Temper, Gain-, En-spells, Phalanx)
- sets.midcast.Enspell / .Gain / .Phalanx / .Refresh / .RefreshSelf (Refresh on yourself: Atrophy Tights etc.)
- sets.buff.ComposureOther          enhancing on another player under Composure (Lethargy: duration)
- sets.buff.Saboteur                enfeebling under Saboteur
- sets.precast.JA['Chainspell' / 'Convert' / 'Composure' / 'Saboteur' / 'Spontaneity' / 'Stymie']

## Ranger (RNG)

Ranged mode: Alt+F9. Sets this uses, besides the usual ones:

- sets.precast.RA                     starting a shot: Snapshot / Rapid Shot (Snapshot caps at 70 % with 5/5 merits, 60 from gear)
- sets.precast.RA.Flurry1 / .Flurry2  the same under Flurry / Flurry II (they cut the delay: less Snapshot needed)
- sets.midcast.RA [.Acc]              the shot (Ranged mode Acc)
- sets.buff.Barrage / sets.buff['Double Shot']   the shot under Barrage / Double Shot
- sets.precast.WS['Last Stand' / 'Trueflight' / 'Wildfire' / 'Jishnu's Radiance' / 'Coronach' / 'Apex Arrow' ...]
- sets.precast.JA['Eagle Eye Shot' / 'Sharpshot' / 'Barrage' / 'Velocity Shot' / 'Unlimited Shot' / 'Double Shot' / 'Decoy Shot' ...] Ammo (gsd_settings.ammo_check = false turns these off):
- gsd_settings.ammo = {ra = 'Chrono Arrow', ws = 'Chrono Arrow', mws = 'Chrono Arrow', us = 'Hauksbok Arrow', warn = 15, keep = {"Yoichi's Arrow"}}   (all optional) ra / ws / mws: the ammo put on for shots, ranged weapon skills and magic ones (Trueflight, Wildfire). us: your Unlimited Shot ammo, put on while Unlimited Shot is up (it isn't used up then) and never fired without it. A shot is stopped when you have none of its ammo left, with a warning once at <warn> or fewer (15). Hauksbok Arrows / Bullets, Animikii Bullets and the keep list are never fired without Unlimited Shot.

## Rune Fencer (RUN)

Ctrl+` uses the rune picked with Ctrl+- / Ctrl+= (//gs c rune). Sets this uses, besides the usual ones:

- Ctrl+`: `//gs c rune`
- Ctrl+-: `//gs c cycleback Rune`
- Ctrl+=: `//gs c cycle Rune`

- sets.precast.JA.Enmity                 full enmity: an enmity ability with no set of its own gets it (Vallation, Valiance, Pflug ...)
- sets.precast.JA.Lunge                  Lunge and Swipe (magic attack)
- sets.midcast.Phalanx / .Enmity / .Temper / .Regen / .Refresh / ['Enhancing Magic'] ...
- sets.midcast.SIRD                      casting mode SIRD: any spell but Phalanx keeps interruption down
- sets.buff.Embolden                     enhancing magic under Embolden;  sets.buff.Battuta: fighting under Battuta (parry)
- sets.engaged.Tank, sets.idle.Tank      damage taken mode Tank / idle mode Tank Rune countdowns (Windower's Timers plugin; gsd_settings.timers = false: none): each rune gets 5 minutes; a fourth rune pushes the oldest off (gsd_settings.rune_slots changes the 3); Lunge, Gambit and Rayke spend them all, Swipe the newest one (BG Wiki). A ward (Vallation / Valiance) or Rayke / Gambit with fewer runes than you can hold gets a chat line: each rune adds to them.

## Samurai (SAM)

Sets this uses, besides the usual ones:

- sets.buff['Third Eye']        fighting under Seigan + Third Eye (Sakonji / Kasuga: counters)
- sets.buff.Sekkanoki / .Sengikori    weapon skills under them
- sets.buff['Meikyo Shisui']    weapon skills under Meikyo Shisui
- sets.precast.JA['Meikyo Shisui' / 'Warding Circle' / 'Third Eye' / 'Hasso' / 'Meditate' / 'Seigan' / 'Sekkanoki' / 'Konzen-ittai' ...]
- sets.precast.WS['Tachi: Fudo' / 'Tachi: Shoha' / 'Tachi: Kasha' / 'Tachi: Jinpu' ...] A Tachi: weapon skill with a Quint Spear in hand becomes Penta Thrust (a polearm can't use great katana weapon skills; as Kinematics' SAM file does); gsd_settings.quint_remap = false: left alone.

## Scholar (SCH)

Sets this uses, besides the usual ones (the usual Selindrile / Mote names):

- sets.midcast.Helix, .Kaustra, .Storm, .Impact, ['Elemental Magic'][.HighTierNuke / .LowTierNuke][.<CastingMode>]
- sets.midcast.MndEnfeebles / .IntEnfeebles / .ElementalEnfeeble, .Cure, .LightWeatherCure / .LightDayCure, .Regen ...
- sets.buff.Ebullience / .Klimaform / .Immanence   on nukes (Klimaform only when the weather matches the spell)
- sets.buff.Perpetuance                             on enhancing magic       sets.buff.Rapture   on cures
- sets.buff.Celerity / .Alacrity                    casting white / black magic under them (cast time)
- sets.buff.Penury / .Parsimony                     casting under them (MP)
- sets.buff.Sublimation                             idle while Sublimation charges //gs c scholar <kind>: the stratagem of that kind for the Arts you're in (Light Arts / Addendum: White, or Dark Arts / Addendum: Black), as Kinematics' SCH file does. Kinds: cost, speed, aoe, power, duration, accuracy, enmity, skillchain, addendum; light / dark use Light Arts / Dark Arts. One macro each works in both Arts.

## Summoner (SMN)

Sets this uses, besides the usual ones:

- sets.precast.BloodPactRage / .BloodPactWard   using a Blood Pact (Blood Pact delay: -15 each kind from gear)
- sets.midcast.Pet.PhysicalBloodPact / .MagicalBloodPact / .BloodPactWard / .DebuffBloodPact   the avatar's Blood Pact
- (the older names work too: PhysicalBloodPactRage / MagicalBloodPactRage / DebuffBloodPactWard, then BloodPactRage); a pact's own set first: sets.midcast.Pet['Ruinous Omen']; a .Acc sub-set is laid over it when F9 is on Acc one delay set is enough: a missing sets.precast.BloodPactRage uses .BloodPactWard (and the other way round)
- sets.idle.Avatar                 idle with an avatar out (perpetuation, avatar refresh); sets.perp too, as older files name it
- sets.idle.PDT.Avatar / .TPEat.Avatar ...   the same for that idle mode (the idle mode's own avatar set wins over sets.idle.Avatar)
- sets.midcast['Summoning Magic']  summoning
- sets.precast.JA['Astral Flow' / 'Elemental Siphon' / "Avatar's Favor" / 'Mana Cede' / 'Astral Conduit' / 'Apogee'] What it does for you (each can be turned off in gsd_settings):
- Astral Conduit: while the avatar is in a pact, your own actions don't swap gear (the pact keeps its Blood Pact gear). gsd_settings.conduit_hold = false: swap as usual. Ward countdowns: a ward (Shining Ruby, Hastega, Crimson Howl ...) shows a Timers countdown; gsd_settings.timers = false: none. //gs c pact <kind> [<target>]: the pact of that kind for whichever avatar is out (one macro for every avatar). //gs c siphon: Release, (a storm with /SCH), the spirit of the day or weather, Elemental Siphon, Release, the avatar again. Not in town. gsd_settings.siphon_storm = false: no storm first.

## Thief (THF)

Treasure Hunter is on from the start (Win+F8 turns it off). Sets this uses, besides the usual ones:

- sets.buff['Sneak Attack'] / sets.buff['Trick Attack'] / sets.buff.SATA   weapon skills under them (DEX / AGI, crit damage)
- sets.buff.Feint                                                           fighting while Feint is up
- sets.TreasureHunter                                                       tagging and fighting with TH on
- sets.precast.JA['Sneak Attack' / 'Trick Attack' / 'Steal' / 'Mug' / 'Despoil' / 'Feint' / 'Collaborator' / 'Accomplice' ...]

## Warrior (WAR)

Sets this uses, besides the usual ones:

- sets.precast.JA['Berserk' / 'Warcry' / 'Aggressor' / 'Mighty Strikes' / 'Blood Rage' / 'Restraint' / 'Retaliation' / 'Tomahawk' ...]
- sets.precast.WS.MightyStrikes   weapon skills under Mighty Strikes (every hit crits: crit damage instead of crit rate)
- sets.buff.Restraint             fighting while Restraint builds weapon skill damage

## White Mage (WHM)

Sets this uses, besides the usual ones:

- sets.midcast.Cure / .Curaga / .Cursna / .StatusRemoval / .BarElement / .BarStatus / .Regen / .Raise / ['Enhancing Magic'] ...
- sets.midcast.CureSolace       Cure under Afflatus Solace (Stoneskin from the cure)
- sets.midcast.CureWeather      a cure on a Light day / in Light weather (the obi / Hachirin-no-Obi adds potency)
- sets.buff['Divine Caress']    a status removal under Divine Caress
- sets.precast.JA['Benediction' / 'Devotion' / 'Martyr' / 'Divine Seal' / 'Afflatus Solace' / 'Afflatus Misery' ...] Paralyna while you're paralyzed: no fast cast swap, so it goes off as quickly as it can (as Kinematics' WHM file does); gsd_settings.paralyna_skip = false: the usual swap.
