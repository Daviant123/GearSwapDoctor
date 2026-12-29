"""
GearSwap Doctor: what the guides say each job's sets are for (his request 2026-11-10: "do the gear optimization for rdm, cor, blu, drk with the ffxiah pages
and bgwiki and guides as resources"). Used by the Gear Optimization tab (gear_opt.py): the job's role and the order of its groups, the guide's words for
each kind of set, the sets the guides expect, and checks on the whole file. Sources and what was read: RESEARCH.md "Red Mage, Corsair, Blue Mage, Dark Knight".
Paladin's are in gear_opt.py / pld.py.
"""
import difflib
import os
import re

import checks


ROLE = {
    'RDM': {
        'title': 'Red Mage: enfeebles, enhancing magic for the party, and melee',
        'text': ("A Red Mage lands enfeebles and keeps the party buffed. Enfeebles: magic accuracy so they land; potency spells by MND / INT and "
                 "\"Enfeebling magic effect\"; Frazzle III and Distract III by Enfeebling skill up to 625 / 610, Poison to 500. Enhancing magic: duration "
                 "for Haste, Refresh, Protect ... (Composure with Lethargy pieces on others), skill for Temper, Enspells, Barspells (500). Fast Cast stops at "
                 "80 % and a Red Mage has 38 % of its own, so 42 % from gear is enough. Nukes, weapon skills and TP sets are judged by wsdist."),
        'order': ['Enfeebling', 'Enhancing', 'Casting fast', 'Cures', 'Staying alive', 'Job abilities', 'Dark magic', 'Nukes and blue magic damage',
                  'Weapon skills', 'Fighting (damage)', 'Standing (Refresh, town)', 'Holding hate', 'Spells', 'Healing tab', 'Weapons', 'Add-on sets'],
        'sources': 'BG Wiki Community Red Mage Guide and Finans Gearset Guides/Red Mage; BG Wiki Enfeeble; FFXIAH "Jack Of All Trades: A Guide To Red Mage".',
    },
    'COR': {
        'title': 'Corsair: Phantom Rolls for the party, Quick Draw, shooting',
        'text': ("A Corsair's first job is its rolls. Only your highest \"Phantom Roll +n\" piece counts (Rostam path C +8; Barataria +5, Merirosvo +3 "
                 "and Regal Necklace don't add up), then roll duration (Lanun Tricorne, Compensator, Camulus's Mantle, Chasseur's Gants, Regal Necklace) and "
                 "the roll's own piece (Chasseur's for Blitzer's, Tactician's, Allies', Caster's, Courser's). Then Quick Draw (damage; accuracy for Light / "
                 "Dark Shot), and shooting: Snapshot first to 70 % (60 % from gear with 5/5 merits), then Rapid Shot. Leaden Salute, Last Stand, Savage "
                 "Blade and TP sets are judged by wsdist."),
        'order': ['Rolls and Quick Draw', 'Shooting', 'Job abilities', 'Casting fast', 'Staying alive', 'Weapon skills', 'Fighting (damage)', 'Cures',
                  'Standing (Refresh, town)', 'Spells', 'Healing tab', 'Weapons', 'Add-on sets'],
        'sources': 'BG Wiki Community Corsair Guide and Finans Gearset Guides/Corsair; FFXIAH "The Pirates\' Lair: A Guide To Corsair".',
    },
    'BLU': {
        'title': 'Blue Mage: blue magic damage, blue magic buffs, and melee',
        'text': ("A Blue Mage deals damage with physical and magical blue magic and weapon skills (judged by wsdist: \"Open in Build a set\"). Judged here: "
                 "blue magic skill for the skill spells (Occultation gives skill / 50 shadows, 600 = 12; Diamondhide, Metallic Body, Magic Barrier), the "
                 "piece for each ability (Diffusion, Chain Affinity, Burst Affinity, Efflux: worn while it is up, in midcast), cures by MND and Cure "
                 "potency, White Wind by max HP, magic accuracy for debuffs, and Fast Cast with \"Blue magic casting time\"."),
        'order': ['Blue magic (buffs, cures, accuracy)', 'Nukes and blue magic damage', 'Job abilities', 'Casting fast', 'Cures', 'Staying alive',
                  'Weapon skills', 'Fighting (damage)', 'Holding hate', 'Enhancing', 'Spells', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
        'sources': 'BG Wiki Community Blue Mage Guide, Occultation and Finans Gearset Guides/Blue Mage; FFXIAH "The Beast Within -- A Guide To Blue Mage".',
    },
    'DRK': {
        'title': 'Dark Knight: damage first, dark magic to help',
        'text': ("A Dark Knight deals damage: weapon skills and TP sets come first (judged by wsdist: \"Open in Build a set\"). Its spells: Dread Spikes "
                 "absorbs up to your max HP when cast x 0.5 x (1 + potency) (Heathen's Cuirass +3 +55 %, Crepuscular Scythe +50 %: pick the Scythe under "
                 "\"Make the sets with\"); Drain / Aspir by \"Drain\" and \"Aspir\" potency and Dark magic skill; Absorb spells by magic accuracy, "
                 "\"Absorb\" effect and duration; Absorb-TP by Heathen's Gauntlets; Stun by magic accuracy and Fast Cast. Each ability set needs the "
                 "piece that boosts it."),
        'order': ['Weapon skills', 'Fighting (damage)', 'Dark magic', 'Job abilities', 'Casting fast', 'Staying alive', 'Nukes and blue magic damage',
                  'Enfeebling', 'Spells', 'Cures', 'Standing (Refresh, town)', 'Holding hate', 'Healing tab', 'Weapons', 'Add-on sets'],
        'sources': 'BG Wiki Dread Spikes, Absorb-TP, Drain III, Dark Knight Guide; FFXIAH "(Don\'t) Fear The Reaper: A Dark Knight Guide" (2021 posts).',
    },
}

# the other 17 jobs (PLAN.md A2, 2026-11-14): role, what matters and the order of the groups, from BG Wiki's community guides where they have content
ROLE.update({
    'WHM': {'title': 'White Mage: the healer',
          'text': "A White Mage keeps the party alive: Cure first. Cure potency to 50 % (gifts and Cure potency II - Theophany Bliaut / Mitts - go past it), Ebers Pantaloons in every cure set (up to 8 % of the MP back); then Conserve MP where MP is short (no Bard, HTBC, UNM), else MND / Healing skill. Afflatus Solace gear (Ebers Bliaut) only for single cures; Curaga sets drop it (Theophany Bliaut, Twilight Cape). Cursna: Healing skill and Cursna+ (Gambanteinn with Afterglow, Vanya, Ebers Earring, Haoma's / Menelaus's Rings, Bishop's Sash); Clr. Torque +2 makes Erase take one more. Regen: Piety Bliaut +52 % potency, Ebers Mitts, Bunzi's Sabots, Theophany Pantaloons for duration. Barspells: Enhancing skill (guide: 500, a 2014 test saw it rise past 500) plus Piety Pantaloons and the Ebers set. Enhancing duration multiplies (Telchine 10 % each, Gada, Ammurapi Shield, Embla Sash). Fast Cast to 80 % (merits give 20 % for cures). Idle: Ebers Bliaut +3 is the body; -50 % damage taken with Refresh. Enfeebling only matters without a Red Mage (magic accuracy: Theophany Cap, Regal Cuffs, Kaykaus). Melee (Black Halo, Flash Nova): Maxentius / Daybreak, Nyame.",
          'order': ['Cures', 'Enhancing', 'Casting fast', 'Staying alive', 'Job abilities', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Weapon skills', 'Fighting (damage)', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community White Mage Guide (2026-10-30) and Finans Gearset Guides/White Mage; FFXIAH "On Healing Hands" (V2) and "WhiteMage GearSets"'},
    'BRD': {'title': 'Bard: songs for the party, and melee (Savage Blade)',
          'text': "A Bard's songs are its job. Song sets: potency first - \"All Songs +\" (Gjallarhorn +4, Mnbw. Whistle +1 +3, Linos) and the song's own piece "
                  "(Fili Calot Madrigal, Fili Hongreline Minuet, Fili Manchettes March, Mousai pieces) - then song duration in every other slot (Carnwenhan "
                  "+50 % at level 99 and up, Marsyas +50 %, Inyanga Shalwar +2 17 %, Brioso Slippers 15 %, Fili Hongreline 14 %); each +1 of a song also adds "
                  "10 % duration, so a +1 piece beats a piece with 10 % or less. Singing / "
                  "instrument skill only matters up to each song's cap (about 900 together) and not at all for Ballad. A song-only Bard keeps Carnwenhan in "
                  "hand for songs (a fast cast staff takes its +50 % away), never put ammo on (it takes the instrument off), Honor March needs Marsyas and Aria of Passion "
                  "Loughnashade from the start of the song. Fast Cast with song casting time to 80 %. A dummy song set is kept short on purpose; Lullaby and "
                  "other debuffs need CHR, magic accuracy and skill (string skill sets Horde Lullaby's reach).\n"
                  # the melee (DD) Bard: facts from BG Wiki Community Bard Guide, Tactical Points, Savage Blade, Fencer, and FFXIAH Military Parade p.41-46
                  "A melee Bard (Savage Blade): Naegling in the main hand and the off hand weapon stay on while singing - changing main or sub sets TP to 0, "
                  "so her song and fast cast sets must not name main / sub, and songs lose Carnwenhan's +50 % (about 60 s each). Instruments can still swap "
                  "(Linos to Gjallarhorn and back keeps TP), but range=\"empty\" loses it. Sub job /NIN (Dual Wield; /WAR can't hold an off hand weapon, "
                  "/DNC only if Haste Samba stays up). Savage Blade gear: Nyame (path B), Bihu Justaucorps, Rep. Plat. Medal (Bard's Charm +2 once attack is "
                  "capped), Moonshade Earring, Intarabus's Cape STR / WS damage, Sailfi Belt +1, Epaminondas's and Cornelia's Rings. Off hand: Gleti's Knife "
                  "now, Centovente (TP Bonus +1000) later; Fencer's TP Bonus +300 only counts with no off hand weapon. Sing at low TP, right after a weapon skill.",
          'order': ['Songs', 'Weapon skills', 'Fighting (damage)', 'Casting fast', 'Staying alive', 'Job abilities', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Bard Guide (2026-11-11, read to the end) and Finans Gearset Guides/Bard; FFXIAH "You Spoony Guide" and "Military Parade" (DD Bard, forum to 2026-11)'},
    'GEO': {'title': 'Geomancer: bubbles, and nukes',
          'text': "A Geomancer's bubbles are its job: Geomancy and Handbell skill (900 together is the usual goal), Indi duration, and gear that keeps the luopan alive (pet damage taken, pet Regen) while you stand idle. Then nukes and magic bursts (wsdist), Fast Cast to 80 %.",
          'order': ['Geomancy', 'Casting fast', 'Staying alive', 'Nukes and blue magic damage', 'Job abilities', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Weapon skills', 'Fighting (damage)', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': "BG Wiki's community guide for this job is an empty page, so this uses the item text and the general rules; BG Wiki Geomancy pages"},
    'SCH': {'title': 'Scholar: support mage, nukes and skillchains',
          'text': "A Scholar heals with Regen V (Arbatel Bonnet for potency, long duration with Perpetuance and Arbatel Bracers), buffs with Enhancing duration, nukes and magic bursts off its own Immanence skillchains (wsdist). Fast Cast to 80 %, with Grimoire casting time on top (Pedagogy Mortarboard, Academic's Loafers). Sublimation has its own idle set.",
          'order': ['Enhancing', 'Cures', 'Nukes and blue magic damage', 'Casting fast', 'Enfeebling', 'Staying alive', 'Job abilities', 'Dark magic', 'Weapon skills', 'Fighting (damage)', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Scholar Guide'},
    'RUN': {'title': 'Rune Fencer: the magic tank',
          'text': 'A Rune Fencer tanks, best against magic: damage taken capped with high Magic Evasion, enmity for Flash and Foil, spells not interrupted (102 % with 5/5 merits), Phalanx by Enhancing skill and Phalanx+ gear, parrying gear (Turms, Futhark Torque). Fast Cast to 80 % (Inspiration adds more but can be dispelled, so gear should cap alone). Each rune ability has its own piece.',
          'order': ['Staying alive', 'Holding hate', 'Enhancing', 'Casting fast', 'Job abilities', 'Cures', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Weapon skills', 'Fighting (damage)', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Rune Fencer Guide'},
    'THF': {'title': 'Thief: damage, Treasure Hunter, hate control',
          'text': "A Thief deals damage with daggers (wsdist) and brings Treasure Hunter: +8 with the trait is all that counts from gear, more is wasted. Sneak Attack (DEX) and Trick Attack (AGI) sets go on for the weapon skill; Skulker's and Plunderer's pieces boost Sneak Attack, Trick Attack, Feint, Despoil, Steal, Hide.",
          'order': ['Job abilities', 'Weapon skills', 'Fighting (damage)', 'Staying alive', 'Casting fast', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Thief Guide'},
    'NIN': {'title': 'Ninja: damage, shadows, magic bursts',
          'text': 'A Ninja deals damage (wsdist), keeps shadows up (Utsusemi: Fast Cast and "Utsusemi" casting time, shadow pieces), lands ninjutsu debuffs (Ninjutsu skill, magic accuracy) and bursts elemental ninjutsu.',
          'order': ['Ninjutsu', 'Casting fast', 'Weapon skills', 'Fighting (damage)', 'Staying alive', 'Job abilities', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': "BG Wiki's community guide for this job is an empty page, so this uses the item text and the general rules"},
    'WAR': {'title': 'Warrior: damage',
          'text': "A Warrior deals damage: weapon skills and TP sets first (wsdist). Two-handed (Chango / Ukonvasara / Lycurgos, /SAM) or one-handed with a shield (Naegling, Fencer) or two axes (Dual Wield). TP: Double Attack (Boii Mask +3, Agoge Lorica, Pumm. Cuisses / Calligae, War. Beads +2, Schere / Boii Earrings, Sailfi Belt +1) to 25 % gear haste. Weapon skills: Upheaval is VIT, the rest STR; Moonshade Earring, Thrud Earring, Epaminondas's Ring, Knobkierrie, Agoge Mask, Sakpata's or Nyame. Each ability has its piece: Pummeler's Lorica and Agoge Calligae (Berserk), Agoge Mask (Warcry), Agoge Lorica and Pummeler's Mask (Aggressor), Boii Calligae (Mighty Strikes, Retaliation), Boii Lorica (Blood Rage), Warrior's Mufflers (Mighty Strikes 60 s), Ravager's Mufflers (Restraint). Enmity / Provoke: Pummeler's Mask, Souveran, Moonlight Necklace, Trux / Cryptic Earrings, Trance Belt. Standing still: damage taken to 50 %.",
          'order': ['Weapon skills', 'Fighting (damage)', 'Job abilities', 'Staying alive', 'Casting fast', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Warrior Guide (2026-10-27) and Finans Gearset Guides/Warrior; FFXIAH "The Parthenon: A Warrior\'s Kyklos" (to 2026-10) and "Warrior: DW/Fencer/Polearm/H2H/Ranged"'},
    'MNK': {'title': 'Monk: damage',
          'text': "A Monk deals damage (wsdist). Its ability pieces: Anchorite's Cyclas and Hesychast's Gloves (Chakra, with VIT), Anchorite's Crown (Focus), Anchorite's Gaiters (Dodge), Hesychast's Gaiters (Counterstance, Mantra), Bhikku Crown (Perfect Counter), Bhikku Gaiters (Footwork), Hesychast's Hose (Hundred Fists). Subtle Blow stops at 50 (+25 of Subtle Blow II).",
          'order': ['Weapon skills', 'Fighting (damage)', 'Job abilities', 'Staying alive', 'Casting fast', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Monk Guide'},
    'SAM': {'title': 'Samurai: weapon skills and skillchains',
          'text': 'A Samurai deals damage through weapon skills (wsdist): Store TP to reach the next weapon skill in fewer hits. Ability pieces: Wakido Kabuto (Meditate duration, Warding Circle), Sakonji Kote (Meditate duration, Blade Bash), Wakido Kote and Kasuga Haidate (Hasso), Sakonji Haidate (Third Eye counters, Shikikoyo).',
          'order': ['Weapon skills', 'Fighting (damage)', 'Job abilities', 'Staying alive', 'Casting fast', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Samurai Guide'},
    'DRG': {'title': 'Dragoon: damage, with a wyvern',
          'text': "A Dragoon deals damage (wsdist). Jumps give TP: Vishap Mail and Finger Gauntlets (TP for every jump), Peltast's Schynbalds (Spirit Jump). Wyvern pieces: Pteroslaver Armet (Healing Breath, Deep Breathing), Vishap Armet and Peltast's Vambraces (Spirit Link), Pteroslaver Mail (Spirit Surge), Pteroslaver Finger Gauntlets (Angon), Vishap Brais (Ancient Circle).",
          'order': ['Job abilities', 'Weapon skills', 'Fighting (damage)', 'Pets', 'Staying alive', 'Casting fast', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Dragoon Guide'},
    'DNC': {'title': 'Dancer: damage, healing, debuffs',
          'text': 'A Dancer deals damage (wsdist), heals with Waltzes (potency to 50 %, then CHR and VIT), and debuffs with Steps and Flourishes: Violent Flourish needs magic accuracy, Reverse Flourish Maculele Bangles and Toetapper Mantle, Climactic Flourish the Maculele Tiara. Step accuracy gear is rarely needed (Presto gives +50). Horos pieces boost Trance, No Foot Rise, Saber Dance, Fan Dance.',
          'order': ['Job abilities', 'Cures', 'Weapon skills', 'Fighting (damage)', 'Staying alive', 'Casting fast', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Dancer Guide'},
    'BST': {'title': 'Beastmaster: you and your pet',
          'text': "A Beastmaster's pet does much of the work. Ready: physical moves by pet attack / accuracy and pet TP bonus (Aymur +1000, Nukumi Manoplas +550 to +700), multi-hit moves by pet Double Attack, magic moves by pet magic attack and accuracy (Kumbhakarna, Valorous Armor); pet level + (Spalirisos, Telopanos, Gleti's Boots, Nukumi Earring) helps every move and only works while worn. Ready recast: Charmer's Merlin, Gleti's Breeches, Desultor Tassets (-5 s each). Pet damage taken stops at 87.5 % (Pangu, Kumbhakarna, Nyame path D, Artio's Mantle). Reward by MND and Reward potency; Charm by CHR and Charm + (duration only). Killer Effects cap at 50 %. Your own weapon skills and TP sets are judged by wsdist.",
          'order': ['Pets', 'Job abilities', 'Weapon skills', 'Fighting (damage)', 'Staying alive', 'Casting fast', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'FFXIAH "Killer Instinct: The Beastmaster Compendium" (Falkirk, 2026-06) and its forum (to 2026-11); BG Wiki Ready, Jug Pets and Community Beastmaster Guide (its gear section is empty)'},
    'SMN': {'title': 'Summoner: Blood Pacts',
          'text': "A Summoner's damage and support come from Blood Pacts. Blood Pact delay: 15 from delay I gear, 15 from delay II, -10 from the gift (-30 at most), and Avatar's Favor takes up to 10 more (20 s at Favor 20: about 670 Summoning skill). Physical pacts (Volt Strike, Predator Claws, Hysteric Assault): Blood Pact damage, pet attack / accuracy, pet Double Attack for multi-hit pacts; Summoner's Collar +2, Indomitable / Merlinic / Helios hands, Apogee and Beckoner's boots, Convoker's Doublet (Glyphic once accuracy isn't needed). Magic pacts (Meteor Strike, Thunderstorm ...): Blood Pact damage and pet magic attack (about 2.5 magic attack = 1 Blood Pact damage), Enticer's Pants for TP. Flaming Crush is both: pet magic attack helps more. Wards: Summoning skill (1-3 minute wards last 1 s longer a point over 300). Avatar level + (Epitaph, Beckoner's Earring, Nirvana, Opashoro) helps every pact. Standing: Refresh and Avatar perpetuation cost - (a favor idle needs skill), damage taken with Hoxne Torque / Baayami. Elemental Siphon: Summoning skill to 700 and siphon gear (Beckoner's Pigaches, Conveyance Cape).",
          'order': ['Pets', 'Casting fast', 'Staying alive', 'Job abilities', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Weapon skills', 'Fighting (damage)', 'Holding hate', 'Spells', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'FFXIAH "A Summoner\'s Gear Guide: Novice to Endgame" (2026-01) and "The 6th Ministry\'s Secret" (forum to 2026-12); BG Wiki Blood Pact, Avatar\'s Favor, Summoning Magic, Elemental Siphon (its community guide is an empty page)'},
    'PUP': {'title': 'Puppetmaster: you and your automaton',
          'text': "A Puppetmaster plays four ways, and your file wears a different set for each: you stand back while the automaton fights "
                  "(idle.Pet.Engaged by its mode: Tank, Melee, Ranged, Nuke, Heal ... from its head and frame), you both fight (engaged ... Pet, "
                  "Hybrid mode \"Pet\"), the automaton is out but waiting (idle.Pet), or you fight alone (engaged, judged by wsdist). Automaton "
                  "stats count only in the first two; its weapon skill gear goes on top at 1000 pet TP. Gear haste for the automaton first (25 % cap), "
                  "its damage taken stops at 87.5 %. The Animator is never changed: it makes the automaton.",
          'order': ['Automaton fighting, you standing', 'You and the automaton fighting', 'Automaton weapon skills and spells', 'Automaton out, not fighting', 'You fighting, no automaton', 'Pets', 'Weapon skills', 'Fighting (damage)', 'Job abilities', 'Staying alive', 'Casting fast', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Puppetmaster Guide, Automaton, Overdrive; FFXIAH "String Theory" (forum to 2026-11), "Toy Theater" (attachments), "So you wanna tank on PUP?"; your files (Selindrile PUP.lua)'},
    'RNG': {'title': 'Ranger: shooting',
          'text': 'A Ranger shoots: Snapshot first to 70 % (60 % from gear with merits; Flurry II adds 30 %), then Rapid Shot; then ranged accuracy to the cap on your monster, Store TP, critical hits. Ability pieces for Double Shot, Barrage, Camouflage, Scavenge, Bounty Shot. Weapon skills are judged by wsdist.',
          'order': ['Shooting', 'Job abilities', 'Weapon skills', 'Fighting (damage)', 'Staying alive', 'Casting fast', 'Cures', 'Enhancing', 'Enfeebling', 'Dark magic', 'Nukes and blue magic damage', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': "BG Wiki's community guide for this job is an empty page, so this uses the item text and the general rules"},
    'BLM': {'title': 'Black Mage: nukes and magic bursts',
          'text': "A Black Mage nukes (wsdist): Magic Atk. Bonus, magic damage, INT; magic burst bonus from gear stops at 40 % (Magic Burst Bonus II does not). Its other sets: Mana Wall (Wicce Sabots, Archmage's Staff, Taranus's Cape: up to 95 %), Death (max MP), Drain / Aspir (Spaekona's Tonban), Stun and Sleepga (magic accuracy), Fast Cast to 80 % with Elemental casting time.",
          'order': ['Nukes and blue magic damage', 'Casting fast', 'Dark magic', 'Enfeebling', 'Staying alive', 'Job abilities', 'Cures', 'Enhancing', 'Weapon skills', 'Fighting (damage)', 'Holding hate', 'Spells', 'Pets', 'Standing (Refresh, town)', 'Healing tab', 'Weapons', 'Add-on sets'],
          'sources': 'BG Wiki Community Black Mage Guide'},
})

# the guide's words for each kind of set, per job ((job, purpose) -> text); shown under "What it is for"
# (the in-depth read of 2026-12-03, his request "do an indepth on white mage, warrior, summoner, bard, puppetmaster, and beastmaster ... look at the
# ffxiah.com forums in addition to the bg pages": RESEARCH.md "Six jobs in depth")
ROLE['PUP']['text'] += (" Automaton tank: its damage taken stops at 87.5 % - a Valoredge frame has 12.5 % and Stout Servant 9 %, so about 66 % comes from "
                        "gear (Rao, Anwig Salade, Tali'ah, Midnights, Visucius's Mantle); pet enmity: Durgai Leggings, Domesticator's and Rimeice "
                        "Earrings. Ranged / melee: pet accuracy and Store TP (a 3-hit build for Arcuballista), its weapon skill set adds pet TP Bonus "
                        "(Dispersal Mantle +500 beat Visucius's for Arcuballista in testing) and Automaton skill (Karagoz). Nuke: Automaton magic "
                        "attack (Tinhaspa, Animator P II). Healer: automaton cure potency and fast cast. Overdrive lasts 3:20 with Pitre Tobe. "
                        "Master alone: Kenkonken / Godhands / Verethragna, Herculean pieces, Visucius's Mantle (the guide's sets).")
ROLE['BRD']['text'] += ("\nMore from the guides and forums (2026-12-03): CHR gives song magic accuracy, INT doesn't; Singing skill is worth about "
                        "1 magic accuracy a point, wind instrument skill about a third, string skill only reach. Null Belt is the debuff belt. Marcato goes "
                        "on Honor March. Song recast gear (Coalrake Sabots) isn't worth a slot. Absorb-TP every 12 s needs 62 % Fast Cast. Idle: Fili "
                        "Calot / Manchettes / Rhingrave +3 with Nyame Mail and Sollerets reach -51 % damage taken in five slots; Linos can keep Fast "
                        "Cast on in idle. Changing the instrument keeps TP; taking it off or putting on a ranged weapon loses it.")

# (the second in-depth read, 2026-12-03: his request "now do Ninja, Ranger, Scholar, Black Mage, Rune Fencer, Thief, Monk, Samurai, Dragoon and
# Dancer ... make sure all availble guides were checked not just 1 from the bg. additionally look into the mechanics of the game and look at the
# files under the hood to determine the validity": RESEARCH.md "Ten more jobs in depth". Every item number below was checked against the game's
# own item text (res\item_descriptions.lua); relic pieces' ability boosts are hidden there, so those come from the guides only.)
_MORE = "\nMore from the guides, forums and the game's item text (2026-12-03): "
ROLE['NIN']['text'] += (_MORE + "Utsusemi: Fast Cast to 80 % plus Mochizuki Chainmail (Utsusemi casting time -14 %) and Hattori Kyahan "
                        "(Utsusemi +1 shadow). Bursts: Hattori Tekko (Futae +28, Magic burst damage, elemental ninjutsu +18 %), Mochizuki Hatsuburi "
                        "(Ninjutsu damage +21), Kunimitsu off hand (magic burst +10), Hachirin-no-Obi when the weather fits, Orpheus's Sash otherwise. "
                        "Hattori Zukin: Double Attack +13 % under Innin. Off hand for weapon skills: Hitaki for its TP when accuracy is high (the forum "
                        "puts its limit near 77 % hit rate), Kunimitsu for hybrid weapon skills and magic accuracy. Dual Wield to cap delay: about 39 "
                        "with no haste, 32 at 15 % haste, 21 at 30 %, 1 at capped haste.")
ROLE['RNG']['text'] += (_MORE + "Preshot: Snapshot to 70 % then Rapid Shot (Arcadian Braccae / Bracers, Orion Braccae; Amini set bonus adds "
                        "Rapid Shot); midshot: ranged accuracy, Store TP (Amini Bragues), crits; Velocity Shot (Amini Caban: +11 %, physical damage "
                        "limit +10 %) is worth its slot. Double Shot: Arcadian Jerkin (Double Shot damage, sometimes Triple Shot). Barrage: Orion "
                        "Bracers (Barrage +1, Barrage accuracy). Camouflage: Orion Jerkin; Scavenge: Orion Socks; Unlimited Shot: Amini Bottillons. "
                        "Ranged weapon skills (Last Stand, Coronach, Jishnu's Radiance) are judged by wsdist; Trueflight / Wildfire want magic attack.")
ROLE['SCH']['text'] += (_MORE + "Regen: Arbatel Bonnet (Regen potency +25 %) and Arbatel Bracers (Perpetuance +65 %), Telchine for duration, "
                        "Musa / Lugh's Cape augments. Grimoire casting time stacks past the 80 % Fast Cast cap only in the matching Arts "
                        "(Pedagogy Mortarboard -13 %, Academic's Loafers -12 %). Magic burst: gear stops at +40 % (burst bonus II has no cap: "
                        "Pedagogy Mortarboard, Agwu, Arbatel). Helix: Argute Stole augment for duration, Pixie Hairpin +1 and Archon Ring for "
                        "Noctohelix and Kaustra (a Helix hit over time stops at 9,999 a tick). Sublimation charging has its own idle set "
                        "(Academic's Mortarboard, Pedagogy Gown, Savant's Earring).")
ROLE['BLM']['text'] += (_MORE + "Magic burst gear stops at +40 % (Ea, Wicce Coat and Arch. Tonban carry the uncapped burst bonus II). Free nukes: "
                        "Wicce +3 set, Spaekona's Coat (2 % of the damage back as MP) when MP matters. Mana Wall: Wicce Sabots (+25 %), "
                        "Archmage's Staff path C (+20 %); 95 % is the cap. Death: max MP (Amalric path A, Mephitas's Ring, Pixie Hairpin, "
                        "Archon Ring). Meteor: elemental skill and INT; Impact: Twilight / Crepuscular Cloak (no head). Spell interruption: 102 % "
                        "with merits counted.")
ROLE['RUN']['text'] += (_MORE + "Pieces from the item text: Runeist Coat (Valiance / Vallation +19 s, Refresh +3), Runeist Mitons (Gambit +16 s), "
                        "Futhark Coat (Liement), Futhark Bandeau (Phalanx received +7), Erilaz Surcoat (Fast Cast +13 %, enmity kept when hit), "
                        "Erilaz Galea (Vivacious Pulse, spell interruption -20 %), Turms Mittens (HP on parry). Enmity per ability (Dumo's guide): "
                        "Battuta and Rayke 450-640 cumulative, Gambit 640, Swordplay and One for All 160, Elemental Sforzo 1800. Embolden makes "
                        "the next enhancing spell 50 % stronger but half as long. Fast Cast cap 80 %; Inspiration (merits, while Vallation or "
                        "Valiance is up) can be dispelled, so gear should cap alone.")
ROLE['THF']['text'] += (_MORE + "Treasure Hunter pieces: Skulker's Poulaines (+5 at +3), Chaac Belt, Volte Bracers, Sandung (+1 each); gear plus "
                        "the trait start at most at +8, the rest comes from hits. Sneak Attack: Skulker's Armlets (+30); Trick Attack: Pillager's "
                        "Armlets (+20); Flee: Pillager's Poulaines (+18 s); Hide: Pillager's Vest (+100 s); Despoil: Skulker's Poulaines; "
                        "Accomplice / Collaborator: Skulker's Bonnet (+21 %); Conspirator: Skulker's Vest. Dual Wield: 6 at capped haste after "
                        "550 job points (Reiki Yotai +7), 11 before. Rudra's Storm / Mandalic Stab: DEX and weapon skill damage; Evisceration: "
                        "crits.")
ROLE['MNK']['text'] += (_MORE + "Martial Arts stops at 96 delay; Godhands needs about 12 more Martial Arts at capped haste (Mache Earring +1: "
                        "+13), Verethragna none. Kicks: Bhikku Hose (Kick Attacks +30, Store TP +10), Anchorite's Gaiters (Dodge +19, kick "
                        "attack), Bhikku Gaiters (Footwork +16 %). Counter: 53 % with mastered job points, Hesychast's Gaiters (Counterstance +21). "
                        "Impetus: Bhikku Cyclas. Weapon skills: Victory Smite crits, Howling Fist / Raging Fists / Tornado Kick multi-hit (DA), "
                        "Final Heaven VIT. Subtle Blow: 50 (+25 more from Subtle Blow II).")
ROLE['SAM']['text'] += (_MORE + "Wakido Kabuto gives Meditate duration (+8 s) and Warding Circle, not more Meditate ticks; Sakonji Haidate gives "
                        "Third Eye counters (Seigan); Kasuga Kote: Sekkanoki keeps 100 % of the TP; Kasuga Domaru: Zanshin +16; Moonlight Nodowa: "
                        "Zanshin +10, Store TP +10; Kasuga Earring: Store TP and Skillchain Bonus; Wakido Kote: Hasso +4, Kasuga Haidate: Hasso "
                        "haste +3 %. Store TP sets aim for the fewest hits to 1000 TP (Masamune 437 delay). Tachi: Fudo / Kasha / Shoha: "
                        "Mpaca's Cap, Sakonji Domaru, Kasuga Kote, Nyame, Moonshade and Kasuga Earrings, Epaminondas's Ring; Tachi: Jinpu and "
                        "Ageha: magic attack / magic accuracy (Ageha's defense down only lands with magic accuracy).")
ROLE['DRG']['text'] += (_MORE + "Jump TP: Vishap Mail +3 (+39 every jump), Vishap Finger Gauntlets +3 (+34), Peltast's Schynbalds +3 (Spirit "
                        "Jump +90 TP); Pteroslaver Mail adds wyvern HP to jump damage. Wyvern: Vishap Armet and Peltast's Vambraces (Spirit Link "
                        "+16), Vishap Brais (Ancient Circle), Glassblower's Belt (breath), Pteroslaver Armet (breath). Weapon skills: Stardiver "
                        "multi-hit (Double / Triple Attack), Camlann's Torment and Impulse Drive weapon skill damage, Drakesbane crits; Shining One "
                        "lets any of them crit. Wyvern buffs your Double Attack 15 %, weapon skill damage 10 %, ability haste 10 %.")
ROLE['DNC']['text'] += (_MORE + "Waltz potency: Maxixi Casaque +4 (+19 %, received +8 %), Horos Tiara +4 (+15 %), Etoile Gorget +2 (+10 %); 50 % "
                        "is the cap and Waltz received 30 %. Climactic Flourish: Maculele Tiara (crit damage +31 %); Reverse Flourish: Maculele "
                        "Bangles (+14); Violent Flourish: Horos Casaque (+41 accuracy). Dual Wield: 8 with Haste II and Haste Samba, 21 with Haste "
                        "II only, 32 with Haste I only. Rudra's Storm: DEX and weapon skill damage; Pyrrhic Kleos: multi-hit; Evisceration: crits; "
                        "Centovente (TP Bonus +1000) is the off hand for TP-scaling weapon skills.")
ROLE['NIN']['sources'] = ("BG Wiki The Silent Silhouette (2026-11), Finans Gearset Guides/Ninja and All Jobs Gear Sets/Ninja (2026), Ninja Guide by "
                          "Aptis (2024); FFXIAH \"The Sealed Dagger\" (forum to 2026-10) and Langly's node (2020); BG Wiki's Community Ninja Guide "
                          "is an empty page; item numbers from the game's item text")
ROLE['RNG']['sources'] = ("BG Wiki Finans Gearset Guides/Ranger, All Jobs Gear Sets/Ranger (2026), Snapshot, Rapid Shot, Favre's guide (2023); FFXIAH "
                          "\"You'll Shoot Your Eye Out\" (forum to 2026-10), \"Shoot! Aww Made You Look\", \"Power Rangers\"; item numbers from the "
                          "game's item text")
ROLE['SCH']['sources'] = ("BG Wiki Community Scholar Guide (2026-10), All Jobs Gear Sets/Scholar, Magic Burst, Helix; FFXIAH \"A Scholar's "
                          "Education\" (forum to 2026-09); item numbers from the game's item text")
ROLE['BLM']['sources'] = ("BG Wiki Community Black Mage Guide (2026-10), All Jobs Gear Sets, Kaius's guide, Magic Burst, Mana Wall; FFXIAH \"The "
                          "Black Sacrament\" (forum to 2026-02) and \"Kaboom!\"; item numbers from the game's item text")
ROLE['RUN']['sources'] = ("BG Wiki Community Rune Fencer Guide (2026-11), Dumo's RUN guide, Quiescence, End-Game Tank Guide; FFXIAH \"Destiny's "
                          "Device\" (forum to 2026-11), \"Endeavoring To Awaken\"; item numbers and ability durations from the game's files")
ROLE['THF']['sources'] = ("BG Wiki Community Thief Guide (2026-11), Kaius's guide, Finans, All Jobs Gear Sets, Treasure Hunter; FFXIAH \"For The "
                          "Shinies!\" (forum to 2026-10); item numbers from the game's item text")
ROLE['MNK']['sources'] = ("BG Wiki Community Monk Guide (2026-10), Finans, All Jobs Gear Sets, Martial Arts; FFXIAH \"IiPunch\" (forum to 2026-08); "
                          "item numbers from the game's item text")
ROLE['SAM']['sources'] = ("BG Wiki Community Samurai Guide (2026-12), Bippin's guide (2026-06), Finans, All Jobs Gear Sets, Zanshin; FFXIAH "
                          "\"Bushido V2.0\" (forum to 2026-11) and Ejin's node; item numbers from the game's item text")
ROLE['DRG']['sources'] = ("BG Wiki Community Dragoon Guide (2026-10), Kaius's guide (2026-03), Finans, All Jobs Gear Sets, Malicat's sets; FFXIAH "
                          "\"A Collection of Sets\"; item numbers from the game's item text")
ROLE['DNC']['sources'] = ("BG Wiki Community Dancer Guide (2026-11), Dumo's DNC sets, Kaius's guide, Myceliyon's guide, All Jobs Gear Sets; FFXIAH "
                          "\"The Last Dance III\" (forum to 2026-10), \"DNC New BiS's?\"; item numbers from the game's item text")

# (the same day, his rule "I never want you to skip reading on the bg pages. Reread all of them": every BG Wiki page of these ten jobs read again
# whole, as the page's own text (wikitext), every line to the end - RESEARCH.md "Ten more jobs in depth", "Read again in full". What that added:)
_FULL = "\nRead again in full (every BG Wiki page, every line): "
ROLE['NIN']['text'] += (_FULL + "The Silent Silhouette: 60 % Fast Cast is enough for ninjutsu, job points already take 20 % off its casting time; "
                        "Magoraga Beads (Utsusemi -10 %) in precast. Debuff ninjutsu: the five Hachiya +4 pieces, Null Loop / Belt / Shawl, two "
                        "Stikini Rings. Hattori Kyahan +3 is also the best weapon skill feet. Hitaki off hand falls off below about 75 % accuracy. "
                        "Tanking is situational (Fudo Masamune + Yagyu Darkblade enmity set). Only All Jobs, Finans and The Silent Silhouette "
                        "carry real Ninja sets; the Community guide is a stub and Favre's page lists only upgrade materials.")
ROLE['RNG']['text'] += (_FULL + "Snapshot from gear: 60 % with no Flurry, 45 % with Flurry, 30 % with Flurry II (Gastraphetes' own 10 % takes 10 "
                        "more off each); merits give 10 %. Rapid Shot is worked out apart and multiplies with it. Finans' preshot sets reach 70 "
                        "Snapshot with Taeon Chapeau, Scout's Gorget +2, Amini Caban +3, Carmine Fin. Ga. +1, Crepuscular Ring, Belenus's Cape, "
                        "Yemaya Belt, Orion Braccae. Barrage: Orion Bracers on every page. True Shot: Nisroch Jerkin, Tellen Belt, Amini Bragues, "
                        "Ikenga's Clogs. No page has an idle set; the Community guide is empty.")
ROLE['SCH']['text'] += (_FULL + "The newest sets (All Jobs 2026-05) nuke with Indomitable pieces as well as Agwu / Arbatel. Helix: Culminus over "
                        "Ammurapi Shield, Arbatel Bonnet with Ebullience; the head for Kaustra differs (Arbatel Bonnet in All Jobs, Pixie Hairpin +1 "
                        "in the Community guide). Grimoire casting time doesn't stack with Celerity / Alacrity. Peda. Gown has the best body "
                        "enhancing duration (12 %), Peda. Pants Tabula Rasa +30 s and Drain / Aspir. The Finans \"Scholar\" page shows Warrior "
                        "sets (a copy never filled in): ignored.")
ROLE['BLM']['text'] += (_FULL + "The newest free-nuke sets (All Jobs 2026-05) use Indomitable pieces; Bunzi's Rod + Ammurapi Shield is about equal "
                        "to Laevateinn with Aftermath 2. Elemental Celerity takes 38 % off elemental casting when mastered, so that set needs only "
                        "42 % Fast Cast. Death: Hvergelmir, Pixie Hairpin +1 (dark +28 %), Archon Ring; Magic Damage counts only to 32. Mana Wall: "
                        "Kaumodaki path C +25 % too. Occult Acumen (Merlinic, Seraphic Ampulla, Perdition Slops, Oneiros Rope) for Myrkr TP.")
ROLE['THF']['text'] += (_FULL + "The 8 already counts the Thief's own Treasure Hunter 3, so gear needs only +5: Skulker's Poulaines +3 alone, "
                        "or Plunderer's Armlets (+4) and one +1. Raising it in a fight only works on the first hit of a round; keep the TH gear on. "
                        "Gear haste cap 26 %. Weapon skill core: Skulker's Vest +3, Plunderer's Culottes +4, Assassin's Gorget +2, Moonshade, "
                        "Nyame, Kentarch Belt +1, Toutatis's Cape (DEX / WSD). Mandalic Stab beats Rudra's Storm when attack is short. "
                        "(\"Plun. Poulaines +5\" on two pages isn't an item in the game.)")
ROLE['MNK']['text'] += (_FULL + "Martial Arts needed with mastered job points at capped haste: Godhands 12.48, Glanzfaust 8.16, Sagitta 6.36, "
                        "Spharai / Varga 4.56, Verethragna none; Hizamaru Somen +2 is the other +13 piece. The computed TP sets (All Jobs, Finans) "
                        "use Schere / Sherida / Dedition earrings instead of Mache. Final Heaven takes weapon skill damage (Hesychast's Crown); the "
                        "others multi-attack. Victory Smite's cape: crit without Impetus, Double Attack with it.")
ROLE['SAM']['text'] += (_FULL + "More ability pieces: Sengikori - Kasuga Sune-Ate +3, Meikyo Shisui - Sakonji Sune-Ate (weapon skills cost "
                        "750 TP), Ikishoten - Sakonji Kabuto, Overwhelm - Sakonji Domaru; Hagakure and Konzen-ittai have none. Main TP set: "
                        "Utu Grip, Aurgelmir Orb +1, Kasuga +3 head / body / legs, Ryuo Sune-Ate +1 path C, Niqmaddu and Chirich Rings, "
                        "Moonlight Nodowa. The Community guide's own changelog says its gear sections are out of date; All Jobs (2026-05) is newest. "
                        "No page gives exact Store TP numbers per hit count.")
ROLE['DRG']['text'] += (_FULL + "With /SAM and capped magic haste about 17 % gear haste is enough (wyvern and Hasso give ability haste). Hoxne "
                        "Ampulla makes the TP sets much faster. Elemental breath damage hardly matters. Steady Wing: Clemency Somen, Vishap "
                        "Brais, Pteroslaver Greaves. Wyvern damage taken: Dragoon Collar +2, Gleti's Gauntlets, Dreki Ring. No page has a "
                        "Restoring Breath or Deep Breathing set.")
ROLE['DNC']['text'] += (_FULL + "Fewest pieces to cap Waltz potency: Horos Tiara +4, Maxixi Casaque +4, Dashing Subligar (+10 %), Etoile Gorget "
                        "+2. Dual Wield 0 at full haste, 25 with Haste I and Samba. Horos Casaque: No Foot Rise +50 TP a merit (worn when used). "
                        "The Community guide's \"Mid Tier\" and \"High-End\" TP sets are Thief placeholders a Dancer can't wear: ignored. The "
                        "Iminiillusions page ends in its first weapon skill set (cut off on the wiki itself).")
ROLE['RUN']['text'] += (_FULL + "Each kind of damage taken stops at -50 %; Shell V gives -29 % magic, so -21 % magic in gear is enough; the extra "
                        "weapon-only reduction comes only from Epeolatry (-25 %) and Aettir (-5 %); Vallation / Valiance runes cut magic damage "
                        "past the cap. Fast Cast: 5/5 Inspiration and Futhark Trousers give 60 % (75 % for enhancing); add 12 % in gear for each "
                        "merit you don't have. Phalanx: skill 300 = -28 up to 500 = -35. Temper: 1 % Double Attack per 10 skill. Aquaveil: 3 "
                        "interruptions at 501 skill. Runeist Bottes for Pflug aren't worth it. Dumo's guide is the newest; the Finans "
                        "\"Rune Fencer\" page shows Warrior sets (never filled in), Quiescence and the End-Game Tank Guide are old.")
for _j in ('NIN', 'RNG', 'SCH', 'BLM', 'THF', 'MNK', 'SAM', 'DRG', 'DNC', 'RUN'):
    ROLE[_j]['sources'] += '; every BG Wiki page read again whole (its own text, to the last line)'
ROLE['NIN']['sources'] += ", plus Favre's Ninja sandbox"
ROLE['BLM']['sources'] += ", plus Favre's Black Mage sandbox"
ROLE['RUN']['sources'] += ", plus Favre's Rune Fencer sandbox"

WHY = {
    ('RDM', 'Enfeebling (MND)'): ("Potency spells (Slow II, Paralyze II, Addle II, Frazzle II): MND against the target's (Frazzle II: dMND to 50, skill to 350), "
                                  "\"Enfeebling magic effect\" and duration, and magic accuracy so it lands. The Community RDM Guide: Viti. Boots +4 in every "
                                  "enfeebling set; under Saboteur, Lethargy Gantherots."),
    ('RDM', 'Enfeebling (INT)'): 'INT-based enfeebles (Blind, Poisonga ...): INT against the target\'s, "Enfeebling magic effect", magic accuracy.',
    ('RDM', 'Enfeebling (skill)'): ("Frazzle III and Distract III get stronger with Enfeebling skill up to 625 / 610 (dMND to 50); Poison to 500, Poison II has "
                                    "no known cap. Skill first until the cap, then magic accuracy (Finans / Community RDM Guide)."),
    ('RDM', 'Enfeebling (accuracy)'): ("Sleep, Bind, Break, Silence, Dispel, Gravity: the effect is fixed, so it is all magic accuracy (then duration). "
                                       "Inundation can't be resisted."),
    ('RDM', 'Enhancing duration'): ("Haste II, Flurry II, Refresh, Regen, Protect, Shell scale with duration, not skill: \"Enhancing magic duration\" pieces "
                                    "(Telchine augments, Sucellos's Cape, Colada). Augmented % multiply: +25 % and an augmented +25 % = +56 %. On others: "
                                    "Composure with Lethargy pieces."),
    ('RDM', 'Enhancing skill'): 'Temper II grows to 700 Enhancing skill (Triple Attack 40 %), Enspells keep growing. Gain spells, Barspells and Phalanx stop at 500.',
    ('RDM', 'Refresh (cast)'): '"Refresh" potency (Atrophy Tabard +4: +2) first, then duration.',
    ('RDM', 'Stoneskin'): ("Stoneskin = Enhancing skill + 3 x MND - 190, up to 350 (475 with Stoneskin+ gear). A Red Mage caps skill and MND by itself, "
                           "so Stoneskin+ gear is what's left."),
    ('RDM', 'Aquaveil'): 'Aquaveil blocks interruptions: 1 hit, 2 from 301 Enhancing skill, 3 from 501; Aquaveil+ gear adds more.',
    ('RDM', 'Fast cast'): "Fast Cast stops at 80 %; a Red Mage has 38 % of its own, so 42 % from gear is enough (Atrophy Chapeau +4 is the strongest piece).",
    ('COR', 'Phantom Roll'): ("Only your highest \"Phantom Roll +n\" piece counts (Rostam path C +8; Barataria, Merirosvo, Regal Necklace don't add up). Then "
                              "roll duration (Lanun Tricorne, Compensator, Camulus's Mantle, Chasseur's Gants, Regal Necklace) and the roll's own piece. "
                              "Luzaf's Ring doubles the range (8 to 16 yalms)."),
    ('COR', 'Quick Draw: damage'): ("Quick Draw damage: Magic Atk. Bonus, magic damage, AGI, Quick Draw damage+; Chass. Bottes +3 add 31 % to the next hit of "
                                    "the element after a Quick Draw that lands."),
    ('COR', 'Quick Draw: accuracy'): "Light Shot and Dark Shot must land (sleep, dispel): magic accuracy first (Laksamana's Tricorne +4 is the best piece).",
    ('COR', 'Snapshot'): ("Snapshot first, to 70 % (60 % from gear with 5/5 merits; Flurry II adds 30 %), then Rapid Shot. Snapshot always works, "
                          "Rapid Shot is a chance."),
    ('COR', 'Ability'): ("The piece that boosts it: Lanun Bottes (Wild Card), Lanun Trews (Snake Eye), Lanun Gants (Fold; Triple Shot becomes Quad Shot "
                         "half the time), Lanun Frac (Random Deal), Chasseur's Frac (Triple Shot more often)."),
    ('BLU', 'Blue magic: skill'): ("Blue magic skill: Occultation gives skill / 50 shadows (600 = 12); Diamondhide, Metallic Body, Magic Barrier and "
                                   "Carcharian Verve also grow with it."),
    ('BLU', 'Blue magic: cures'): ('Magic Fruit, Wild Carrot, Plenilune Embrace: Cure potency to 50 % (potency II past it), then MND (1 MND = 3 VIT = '
                                   '5 Healing skill). Healing skill, not Blue magic skill, makes them stronger: a /WHM, /RDM, /SCH or /PLD sub adds it.'),
    ('BLU', 'Blue magic: cures (yourself)'): ('Magic Fruit on yourself: as the cure set, and Cure potency received to 30 % counts too '
                                             '(Kunaji Ring).'),
    ('BLU', 'Blue magic: Restoral'): ('Restoral (yourself only): Cure potency and Cure received, then MND; the one blue cure that Blue magic '
                                      'skill makes stronger (2 skill = 1 HP).'),
    ('BLU', 'Blue magic: White Wind'): 'White Wind heals the party by your max HP: HP first, then Cure potency.',
    ('BLU', 'Blue magic: accuracy'): 'Debuffs (Sheep Song, Dream Flower, Silent Storm, Entomb ...): magic accuracy and blue magic skill.',
    ('BLU', 'Ability'): ("The piece that boosts it: Luhlaza Charuqs (Diffusion duration), Hashishin Kavuk / Assim. Keffiyeh / Mavi Kavuk (Chain Affinity), "
                         "Hashi. Basmak (Burst Affinity), Hashishin Tayt + Rosmerta's Cape (Efflux TP). Chain and Burst Affinity gear works in midcast "
                         "(FFXIAH BLU thread)."),
    ('BLU', 'Fast cast: blue magic'): ("\"Blue magic casting time -\" counts with Fast Cast (Hashishin Mintan, Iris -7 %). BG Wiki: a Blue Mage needs 40 % "
                                       "from traits and gear to cap recast, with capped haste and Hashishin Bazubands +3."),
    ('DRK', 'Dread Spikes'): ("Dread Spikes absorbs up to your max HP when cast x 0.5 x (1 + potency): Heathen's Cuirass +3 +55 %, Crepuscular Scythe "
                              "+50 % (together over 100 % of your HP). Max HP and potency first; pick the Scythe under \"Make the sets with\"."),
    ('DRK', 'Drain and Aspir'): ('"Drain" and "Aspir" potency (Erra Pendant ...) and Dark magic skill; Nether Void before it. Drain III can push your max HP '
                                 'past its normal top for 3 minutes.'),
    ('DRK', 'Absorb'): 'Absorb-STR / DEX / ...: magic accuracy so it lands, "Absorb" effect (Erra Pendant), Absorb duration (Ignominy Burgeonet), Dark skill.',
    ('DRK', 'Absorb-TP'): '"Absorb-TP" effect: Heathen\'s Gauntlets +3 +30 %; then magic accuracy and Dark magic skill.',
    ('DRK', 'Stun'): 'Stun must land, and in time: magic accuracy and Fast Cast.',
    ('DRK', 'Dark magic'): 'Endark II, Bio and the rest: Dark magic skill.',
    ('DRK', 'Ability'): ("The piece that boosts it (from the item text): Fall. Sollerets (Last Resort), Ignominy Burgeonet (Souleater), Ignominy "
                         "Gauntlets (Weapon Bash), Ignominy Sollerets (Arcane Circle), Heath. Flanchard (Nether Void)."),
}
WHY.update({
    ('WHM', 'Cure'): "Cure potency to 50 %, then Cure potency II; Ebers Pantaloons in every cure set (up to 8 % of the MP back); Afflatus Solace gear (Ebers Bliaut) for single cures.",
    ('WHM', 'Curaga'): 'Curaga: potency and MND, without the Afflatus Solace pieces (Theophany Bliaut, Twilight Cape).',
    ('WHM', 'Cursna'): "Cursna: Healing magic skill and Cursna+ gear (Theophany Pantaloons) raise the chance it removes Doom.",
    ('WHM', 'Regen'): 'Regen: Piety Bliaut for potency (+52 %), Ebers Mitts for duration.',
    ('WHM', 'Barspells'): 'Barspells stop at 500 Enhancing skill; Piety Pantaloons and the Ebers set make them stronger.',
    ('WHM', 'Fast cast'): 'Fast Cast to 80 %; for cures the merits give 20 % and "Cure spellcasting time" gear counts too.',
    ('SCH', 'Regen'): 'Regen V is a Scholar\'s best heal: Arbatel Bonnet for potency, Arbatel Bracers with Perpetuance for duration, Musa +25 potency.',
    ('SCH', 'Fast cast'): 'Fast Cast to 80 %; "Grimoire: spellcasting time" pieces (Pedagogy Mortarboard, Academic\'s Loafers) count on top in the right Arts.',
    ('RUN', 'Phalanx'): 'Phalanx: Enhancing skill steps (500 = 35) plus Phalanx+ gear, as for a Paladin.',
    ('RUN', 'Lunge'): 'Lunge / Swipe: Magic Atk. Bonus and magic accuracy (they can be magic burst); your weapon skill and the runes do the rest. Magic Damage '
                      'gear does nothing for them.',
    ('RUN', 'Vivacious Pulse'): "Vivacious Pulse heals half your Divine magic skill plus half of each rune's own stat (Ignis STR, Gelus DEX, Flabra VIT, Tellus AGI, "
                                "Sulpor INT, Unda MND, Lux CHR); Erilaz Galea makes it take off ailments too.",
    ('RUN', 'Enmity'): 'Flash, Foil and rune abilities: enmity, with damage taken kept.',
    ('THF', 'Treasure Hunter'): 'Treasure Hunter +8 with the trait is all that counts when you tag (gear above that is wasted); it grows by itself in the fight.',
    ('THF', 'Sneak Attack'): 'Sneak Attack: DEX (Skulker\'s Armlets add to it).',
    ('THF', 'Trick Attack'): 'Trick Attack: AGI (Pillager\'s Armlets add to it).',
    ('DNC', 'Waltz'): 'Waltz potency to 50 % (Horos Tiara, Maxixi Casaque, Dashing Subligar, Etoile Gorget), then CHR and VIT.',
    ('DNC', 'Steps'): 'Steps land on accuracy; Step accuracy gear is rarely needed, Presto gives +50.',
    ('DNC', 'Violent Flourish'): 'Violent Flourish is a stun that lands on magic accuracy: Maculele pieces, Horos Casaque.',
    ('BLM', 'Drain and Aspir'): '"Drain" and "Aspir" potency (Spaekona\'s Tonban) and Dark magic skill.',
    ('RNG', 'Snapshot'): 'Snapshot first, to 70 % (60 % from gear with merits; Flurry II adds 30 %), then Rapid Shot.',
    ('BRD', 'Songs: buff'): '"All Songs +" and the song\'s own piece first (each +1 also adds 10 % duration), then song duration in every other slot; '
                            'skill only up to the song\'s cap. The instrument, the weapons and the ammo slot stay (a melee Bard keeps Naegling: a weapon change zeroes TP).',
    ('BRD', 'Songs: dummy'): 'A dummy song is sung to be replaced: kept weak and short on purpose.',
    ('BRD', 'Songs: enfeeble'): 'Lullaby and the other debuffs: magic accuracy, Singing and instrument skill, CHR.',
    ('SMN', 'Blood Pact delay'): 'Blood Pact delay: 15 from "delay" gear and 15 from "delay II" gear are the caps.',
})


# (the in-depth read of 2026-12-03: RESEARCH.md "Six jobs in depth")
WHY.update({
    ('WHM', 'Curaga'): 'Curaga: potency and MND, without the Afflatus Solace pieces (Solace does nothing for Curaga): Theophany Bliaut, Twilight Cape.',
    ('WHM', 'Cursna'): "Cursna: Healing magic skill and Cursna+ gear (Gambanteinn with Afterglow, Vanya Hood / Clogs, Ebers Earring, Haoma's and "
                       "Menelaus's Rings, Bishop's Sash, Debilis Medallion) raise the chance it removes Doom; nothing makes it certain.",
    ('WHM', 'Regen'): "Regen: Piety Bliaut for potency (+52 %), Ebers Mitts and Bunzi's Sabots, Theophany Pantaloons for duration.",
    ('WHM', 'Stoneskin'): ('Stoneskin: your skill and MND already reach the 350 cap with no gear, so Stoneskin+ is what adds (Nodens Gorget, '
                           'Earthcry Earring, Siegel Sash, Shedir Seraweels: up to 475), then not interrupted and damage taken.'),
    ('WHM', 'Aquaveil'): 'Aquaveil: Aquaveil+ pieces (Vadose Rod, Chironic Hat, Regal Cuffs, Emphatikos Rope, Shedir Seraweels), then duration.',
    ('WHM', 'Enhancing duration'): 'Enhancing duration multiplies: Telchine pieces (10 % each), Gada, Ammurapi Shield, Embla Sash, Theophany Duckbills.',
    ('WAR', 'Enmity'): "Enmity / Provoke: Pummeler's Mask and Mufflers, Souveran pieces, Moonlight Necklace, Trux and Cryptic Earrings, Trance Belt, "
                       "Apeile / Eihwaz Rings, Cichol's Mantle with Enmity +10.",
    ('SMN', 'Blood Pact delay'): 'Blood Pact delay: 15 from "delay" gear, 15 from "delay II" gear, 10 from the gift (30 at most); Avatar\'s Favor '
                                 "takes up to 10 more - Summoning skill (about 670) and Beckoner's Horn for the favor tier.",
    ('SMN', 'Blood Pact: physical'): "Physical pacts (Volt Strike, Predator Claws): Blood Pact damage, pet attack and accuracy, pet Double Attack for "
                                     "multi-hit pacts; Summoner's Collar +2, Indomitable / Merlinic / Helios hands, Apogee or Beckoner's boots, "
                                     "Convoker's Doublet (Glyphic once accuracy isn't needed); avatar level + everywhere it fits.",
    ('SMN', 'Blood Pact: magic'): "Magic pacts (Meteor Strike, Thunderstorm): Blood Pact damage and pet magic attack (about 2.5 "
                                  "magic attack is worth 1 Blood Pact damage), pet TP Bonus (Enticer's Pants), Summoner's Collar +2.",
    ('SMN', 'Blood Pact: hybrid'): "Flaming Crush is half physical, half fire: Blood Pact damage first, then the avatar's magic attack and attack together; "
                                   "the .Acc set for its accuracy.",
    ('SMN', 'Avatar out'): 'With an avatar out: it costs 15 MP a tick at 99, so perpetuation cost down (14 from gear is all that counts; it never goes under 1 MP), '
                           'Refresh, the ammo that gives its level, and Avatar\'s Favor gear; then your own damage taken.',
    ('SMN', 'Avatar out: damage taken'): 'Staying alive with an avatar out: your damage taken to 50 %, then perpetuation cost down and Refresh.',
    ('SMN', 'Blood Pact: accuracy'): 'Pact accuracy: pet accuracy / magic accuracy, and Summoning skill above the level cap.',
    ('SMN', 'Blood Pact: skill'): 'Wards: Summoning skill - 1 to 3 minute wards last 1 s longer for every point over 300.',
    ('BST', 'Ready: physical'): "Physical Ready: pet attack and accuracy, pet TP Bonus (Aymur +1000, Nukumi Manoplas +550 to +700), pet Double "
                                "Attack for multi-hit moves, pet level + (Spalirisos, Telopanos, Gleti's Boots, Nukumi Earring).",
    ('BST', 'Ready: magic'): 'Magic Ready: pet magic attack and magic accuracy (Kumbhakarna, Valorous Armor with pet INT / magic attack), pet level +.',
    ('BST', 'Ready recast'): "Ready recast: Charmer's Merlin, Gleti's Breeches and Desultor Tassets take 5 s each; 10 s a charge is the floor.",
    ('BST', 'Charm'): 'Charm: CHR and magic accuracy; "Charm +" only makes it last longer.',
})

# (the second in-depth read, 2026-12-03: RESEARCH.md "Ten more jobs in depth"; item numbers checked against the game's item text)
WHY.update({
    ('NIN', 'Utsusemi'): "Utsusemi: Hattori Kyahan (+1 shadow) on while it lands, then damage taken; Utsusemi: Ichi takes 4 s before Fast Cast.",
    ('NIN', 'Fast cast: Utsusemi'): "Fast Cast to 80 %, plus \"Utsusemi\" casting time (Mochizuki Chainmail -14 %).",
    ('NIN', 'Ninjutsu burst'): "Burst: magic burst damage (Hattori Tekko, Kunimitsu), magic attack, Ninjutsu damage (Mochizuki Hatsuburi), "
                               "Futae (Hattori Tekko +28); Hachirin-no-Obi in matching weather, else Orpheus's Sash.",
    ('NIN', 'Ninjutsu damage'): "Free nukes: magic attack, Ninjutsu damage (Mochizuki Hatsuburi +21), elemental ninjutsu damage (Hattori Tekko), INT.",
    ('NIN', 'Ninjutsu enfeeble'): "Kurayami / Hojo / Jubaku / Aisha: magic accuracy and Ninjutsu skill.",
    ('NIN', 'Ninjutsu skill'): "Ninjutsu skill (Mochizuki Kyahan +24 at +4): stronger debuffs, and Migawari's threshold.",
    ('NIN', 'Enmity'): "Tanking with shadows: enmity (Emet Harness, Kurys Gloves, Andartia's Mantle with Enmity +10); enmity stops at 30,000.",
    ('RNG', 'Ranged shots'): "Midshot: ranged accuracy to your monster's cap, then Store TP (Amini Bragues +12), crits, Double Shot damage "
                             "(Arcadian Jerkin); Amini Caban's Velocity Shot +11 % and physical damage limit +10 % are worth its slot.",
    ('RNG', 'Ranged shots: accuracy'): "When shots miss: ranged accuracy first (Null pieces, Iskur Gorget, Crepuscular Earring) before Store TP.",
    ('RNG', 'Ranged shots: critical'): "Crit builds: AGI and crit rate (Amini Bragues +6 %, Mummu, Oshosi pieces, Begrudging Ring).",
    ('SCH', 'Cure'): "Cures: potency to 50 %, potency II to 30 %; Chatoyant Staff or Daybreak; Hachirin-no-Obi in light weather.",
    ('SCH', 'Cursna'): "Cursna: Healing skill and Cursna+ (Gada, Vanya, Haoma's / Menelaus's Rings, Bishop's Sash) - only ever a chance.",
    ('SCH', 'Drain and Aspir'): "Drain / Aspir: Dark magic skill and potency (Merlinic augments, Pixie Hairpin +1, Archon Ring, Fucho-no-Obi); not on undead.",
    ('SCH', 'Impact'): "Impact: Twilight or Crepuscular Cloak (no head), magic accuracy, Academic's Bracers.",
    ('SCH', 'Stoneskin'): ("Stoneskin: your skill and MND already reach the 350 cap with no gear, so Stoneskin+ is what adds (Siegel Sash, "
                           "Earthcry Earring, Nodens Gorget, Shedir Seraweels: up to 475), then not interrupted and damage taken."),
    ('SCH', 'Enhancing duration'): "Embrava, Storms and buffs: Telchine pieces, Musa, Embla Sash; Perpetuance with Arbatel Bracers (+65 %).",
    ('BLM', 'Impact'): "Impact: Twilight or Crepuscular Cloak (no head), then magic accuracy and Elemental skill.",
    ('BLM', 'Fast cast: elemental'): "Fast Cast to 80 %, plus elemental casting time; Wicce Coat cuts elemental recast 16 %.",
    ('BLM', 'Stun'): "Stun: magic accuracy and Dark skill; with Mana Wall up an enmity Stun set holds the monster.",
    ('BLM', 'Spell, not interrupted'): "102 % spell interruption down with merits counted (Staunch Tathlum, Agwu's, Emphatikos Rope).",
    ('BLM', 'Enfeebling (accuracy)'): "Break, Sleepga II: magic accuracy (Wicce +3, Null Loop, Stikini Rings, Kishar Ring for duration).",
    ('RUN', 'Spell, not interrupted'): "102 %: merits give 10, gear the rest (Erilaz Galea -20 %, Staunch Tathlum +1 -11 %, Audumbla Sash -10 %, Halasz Earring -5 %).",
    ('RUN', 'Fast cast'): "Fast Cast to 80 % (Erilaz Surcoat +13 %, Runeist Bandeau +14 %); Inspiration adds more but gear should cap alone.",
    ('RUN', 'Regen'): "Regen: Regen potency (Turms, Futhark Coat), Runeist Bandeau for duration, Enhancing duration.",
    ('THF', 'Enmity'): "Hate control: Accomplice / Collaborator (Skulker's Bonnet +21 %), or an enmity set to tank with evasion.",
    ('THF', 'Ability'): "The piece that boosts it (from the item text): Pillager's Poulaines (Flee +18 s, Steal +15), Pillager's Vest "
                        "(Hide +100 s), Skulker's Poulaines (Despoil, Treasure Hunter +5), Skulker's Vest (Conspirator); relic Plunderer's "
                        "pieces (Feint, Perfect Dodge, Assassin's Charge) per the guides.",
    ('MNK', 'Ability'): "The piece that boosts it (from the item text): Anchorite's Cyclas (Chakra +66), Hesychast's Gloves (Chakra), "
                        "Anchorite's Crown (Focus +21), Anchorite's Gaiters (Dodge +19), Hesychast's Gaiters (Counterstance +21), Bhikku "
                        "Gaiters (Footwork +16 %), Bhikku Crown (Perfect Counter); relic Hesychast's Hose for Hundred Fists.",
    ('SAM', 'Ability'): "The piece that boosts it (from the item text): Wakido Kabuto (Meditate +8 s, Warding Circle), Sakonji Kote "
                        "(Meditate +12 s), Kasuga Kote (Sekkanoki 100 %), Wakido Kote (Hasso +4), Sakonji Haidate (Third Eye counters).",
    ('DRG', 'Jump'): "Jumps: TP from Vishap Mail (+39) and Vishap Finger Gauntlets (+34), Peltast's Schynbalds for Spirit Jump (+90); then "
                     "Store TP and Double Attack.",
    ('DRG', 'Wyvern breath'): "Healing Breath: wyvern HP and breath + (Pteroslaver Armet, Glassblower's Belt, Vishap Armet for breath accuracy).",
    ('DRG', 'Ability'): "The piece that boosts it: Vishap Armet / Peltast's Vambraces (Spirit Link +16), Vishap Brais (Ancient Circle), "
                        "Pteroslaver Finger Gauntlets (Angon), Pteroslaver Mail (Spirit Surge).",
    ('DNC', 'Waltz'): "Waltz potency to 50 % (Maxixi Casaque +4 19 %, Horos Tiara +4 15 %, Etoile Gorget +2 10 %), then CHR and VIT; "
                      "Waltz received stops at 30 %.",
    ('DNC', 'Steps'): "Steps land on accuracy; Step accuracy gear is rarely needed, Presto gives +50 (Maxixi Bangles +40 if it isn't enough).",
    ('DNC', 'Violent Flourish'): "Violent Flourish is a stun that lands on magic accuracy: Horos Casaque (+41 accuracy for it), Maculele pieces.",
    # (from reading every page again whole)
    ('NIN', 'Fast cast: Utsusemi'): "60 % Fast Cast is enough (job points take 20 % off ninjutsu casting), plus \"Utsusemi\" casting time: "
                                    "Mochizuki Chainmail -14 %, Magoraga Beads -10 %.",
    ('NIN', 'Ninjutsu enfeeble'): "Kurayami / Hojo / Jubaku / Aisha: magic accuracy and Ninjutsu skill - the five Hachiya +4 pieces, Null Loop, "
                                  "Null Belt, Null Shawl, Stikini Rings.",
    ('RNG', 'Snapshot'): "Snapshot to 70 % in all: gear needs 60 % with no Flurry, 45 % with Flurry, 30 % with Flurry II (10 less each with "
                         "Gastraphetes); then Rapid Shot.",
    ('BLM', 'Fast cast: elemental'): "Fast Cast to 80 %; mastered Elemental Celerity takes 38 % off elemental casting, so 42 % Fast Cast is "
                                     "enough there. Wicce Coat cuts elemental recast 16 %.",
    ('THF', 'Treasure Hunter'): "Treasure Hunter +8 with the trait is all that counts when you tag (gear above that is wasted) - the 8 counts the "
                                "Thief's own 3, so gear needs +5; it grows by itself in the fight (first hit of a round).",
    ('DNC', 'Waltz'): "Waltz potency to 50 % (Horos Tiara +4 15 %, Maxixi Casaque +4 19 %, Dashing Subligar 10 %, Etoile Gorget +2 10 %), "
                      "then CHR and VIT; Waltz received stops at 30 %.",
})


def why(job, focus):
    return WHY.get(((job or '').upper(), focus or ''))


GROUPS = {
    'enfeebling': 'Enfeebling', 'elemental enfeeble': 'Enfeebling', 'impact': 'Nukes and blue magic damage',
    'enhancing': 'Enhancing', 'refresh (cast)': 'Enhancing', 'stoneskin': 'Enhancing', 'aquaveil': 'Enhancing', 'phalanx': 'Enhancing', 'barspells': 'Enhancing',
    'drain': 'Dark magic', 'absorb': 'Dark magic', 'dread spikes': 'Dark magic', 'dark magic': 'Dark magic',
    'blue magic': 'Blue magic (buffs, cures, accuracy)',
    'phantom roll': 'Rolls and Quick Draw', 'quick draw': 'Rolls and Quick Draw',
    'snapshot': 'Shooting', 'ranged shots': 'Shooting',
    'songs': 'Songs', 'geocolure': 'Geomancy', 'indicolure': 'Geomancy', 'entrust': 'Geomancy', 'blood pact': 'Pets', 'ready': 'Pets', 'avatar out': 'Pets', 'myrkr': 'Weapon skills', 'death': 'Nukes and blue magic damage', 'occult acumen': 'Nukes and blue magic damage',
    'utsusemi': 'Ninjutsu', 'ninjutsu': 'Ninjutsu',
}


def group_of(focus, job, path=''):
    """The job's own group for a purpose ('Enfeebling', 'Rolls and Quick Draw' ...), or None for the general one."""
    f = (focus or '').lower()
    job = (job or '').upper()
    if f == 'stun':
        return 'Dark magic' if job == 'DRK' else 'Enfeebling'
    if f == 'ability' and job == 'COR':
        return 'Rolls and Quick Draw'
    for k, g in GROUPS.items():
        if f.startswith(k):
            return g
    return None


# ------------------------------------------------------------------ sets the guides expect (only for files whose rules pick sets by the spell or ability name)
WANTED = {
    'RDM': [('sets.precast.FC', 'Fast cast', 'every spell starts faster'),
            ('sets.midcast["Enfeebling Magic"]', 'Enfeebling (accuracy)', 'any enfeeble without its own set'),
            ('sets.midcast["Enhancing Magic"]', 'Enhancing duration', 'any enhancing spell without its own set'),
            ('sets.midcast["Frazzle III"]', 'Enfeebling (skill)', 'Frazzle III: Enfeebling skill to 625'),
            ('sets.midcast["Distract III"]', 'Enfeebling (skill)', 'Distract III: Enfeebling skill to 610'),
            ('sets.midcast["Temper II"]', 'Enhancing skill', 'Temper II: Enhancing skill to 700'),
            ('sets.midcast.Stoneskin', 'Stoneskin', 'Stoneskin+ gear'),
            ('sets.midcast.Aquaveil', 'Aquaveil', 'Aquaveil+ gear'),
            ('sets.midcast.Phalanx', 'Phalanx', 'Phalanx+ gear'),
            ('sets.midcast.Cure', 'Cure', 'cures')],
    'COR': [('sets.precast.CorsairRoll', 'Phantom Roll', 'every roll'),
            ('sets.precast.CorsairShot', 'Quick Draw: damage', 'Quick Draw'),
            ('sets.precast.RA', 'Snapshot', 'shooting starts faster (Snapshot)'),
            ('sets.precast.JA["Wild Card"]', 'Ability', 'Wild Card: Lanun Bottes'),
            ('sets.precast.JA["Snake Eye"]', 'Ability', 'Snake Eye: Lanun Trews'),
            ('sets.precast.JA["Random Deal"]', 'Ability', 'Random Deal: Lanun Frac'),
            ('sets.precast.JA.Fold', 'Ability', 'Fold: Lanun Gants'),
            ('sets.precast.FC', 'Fast cast', 'Utsusemi and other spells')],
    'BLU': [('sets.precast.FC["Blue Magic"]', 'Fast cast: blue magic', 'blue magic starts faster'),
            ('sets.precast.JA["Chain Affinity"]', 'Ability', 'Chain Affinity'),
            ('sets.precast.JA["Burst Affinity"]', 'Ability', 'Burst Affinity'),
            ('sets.precast.JA.Diffusion', 'Ability', 'Diffusion: Luhlaza Charuqs'),
            ('sets.precast.JA.Efflux', 'Ability', 'Efflux'),
            ('sets.precast.JA["Azure Lore"]', 'Ability', 'Azure Lore: Luhlaza Bazubands')],
    'PUP': [('sets.idle.Pet.Engaged.Ranged', 'Ranged (Sharpshot)', 'a Sharpshot automaton fighting while you stand back'),
            ('sets.idle.Pet.Engaged.HybridRanged', 'Ranged (Sharpshot)', 'a Sharpshot frame with a Valoredge / Harlequin head'),
            ('sets.idle.Pet.Engaged.Magic', 'Magic support', 'a Stormwaker / Sharpshot head caster'),
            ('sets.idle.Pet.Engaged.Heal', 'Heal', 'a Soulsoother healer')],
    'DRK': [('sets.precast.FC', 'Fast cast', 'every spell starts faster'),
            ('sets.midcast["Dread Spikes"]', 'Dread Spikes', 'Dread Spikes: max HP and potency'),
            ('sets.midcast.Drain', 'Drain and Aspir', 'Drain: potency and Dark skill'),
            ('sets.midcast.Aspir', 'Drain and Aspir', 'Aspir: potency and Dark skill'),
            ('sets.midcast["Absorb-TP"]', 'Absorb-TP', 'Absorb-TP: Heathen\'s Gauntlets'),
            ('sets.midcast.Stun', 'Stun', 'Stun: magic accuracy and Fast Cast'),
            ('sets.precast.JA["Last Resort"]', 'Ability', 'Last Resort: Fallen\'s Sollerets'),
            ('sets.precast.JA.Souleater', 'Ability', 'Souleater: Ignominy Burgeonet'),
            ('sets.precast.JA["Arcane Circle"]', 'Ability', 'Arcane Circle: Ignominy Sollerets'),
            ('sets.precast.JA["Weapon Bash"]', 'Ability', 'Weapon Bash: Ignominy Gauntlets'),
            ('sets.precast.JA["Nether Void"]', 'Ability', 'Nether Void: Heathen\'s Flanchard')],
}


def picks_by_name(loaded):
    """True when the file looks like it picks sets by the spell / ability name (Mote, Selindrile, plain files with sets.precast.JA / sets.midcast)."""
    paths = [s['path'] for s in loaded.sets]
    return any(p.startswith('sets.midcast') for p in paths) and any(p.startswith('sets.precast') for p in paths)


# ------------------------------------------------------------------ set names GearSwap can never use (a typo in a spell or ability name)
_NAMES = None


def known_names():
    """{lower name: name} of every spell, job ability, weapon skill, magic skill and trust (Windower's res files)."""
    global _NAMES
    if _NAMES is None:
        _NAMES = {}
        for f in ('spells.lua', 'job_abilities.lua', 'weapon_skills.lua'):
            try:
                for n in re.findall(r'\ben="([^"]+)"', open(os.path.join(checks.WINDOWER, 'res', f), encoding='utf-8').read()):
                    _NAMES[n.lower()] = n
            except OSError:
                pass
        for n in ('Enhancing Magic', 'Enfeebling Magic', 'Elemental Magic', 'Dark Magic', 'Divine Magic', 'Healing Magic', 'Blue Magic', 'Ninjutsu',
                  'Singing', 'Geomancy', 'Summoning Magic', 'Trust'):
            _NAMES[n.lower()] = n
    return _NAMES


def name_fixes(loaded):
    """[(set path, fixed path, wrong name, real name)]: sets named in brackets for a spell / ability / weapon skill that doesn't exist, when one name is
    very close (his DRK file's precast.JA["Weapn Bash"], an RDM file's midcast["[Regen II"]). GearSwap only uses a set whose name matches exactly."""
    names = known_names()
    have = {s['path'] for s in loaded.sets}
    out = []
    for s in loaded.sets:
        p = s['path']
        if not p.startswith(('sets.precast', 'sets.midcast')):
            continue
        for part in re.findall(r'\["([^"]+)"\]', p):
            if part.lower() in names:
                continue
            clean = part.strip('[] ')
            hit = names.get(clean.lower())
            if not hit:
                close = difflib.get_close_matches(clean.lower(), list(names), n=1, cutoff=0.88)
                hit = names[close[0]] if close else None
            if hit and hit != part:
                new = p.replace(f'["{part}"]', f'["{hit}"]', 1)
                if new not in have:
                    out.append((p, new, part, hit))
        # a name run together (his DRK file's sets.precast.WS.SavageBlade, 2026-11-21): GearSwap looks for sets.precast.WS["Savage Blade"]
        # (only right after WS / JA: there GearSwap always looks for the exact name; a midcast "BloodPactWard" is a file's own group name)
        for part in re.findall(r'\.(?:WS|JA)\.([A-Za-z][A-Za-z0-9]*)', p):
            if part.lower() in names:
                continue
            hit = _squashed().get(_squash(part))
            if hit:
                new = re.sub(r'\.' + part + r'(?=$|[.\[])', f'["{hit}"]', p, count=1)
                if new not in have and (p, new, part, hit) not in out:
                    out.append((p, new, part, hit))
    return out


def _squash(s):
    return re.sub(r"[\s'\-:.]", '', s.lower())


_SQ = None


def _squashed():
    """{name with no spaces / quotes / dashes: real name}, for names of more than one word only."""
    global _SQ
    if _SQ is None:
        _SQ = {_squash(n): n for n in known_names().values() if re.search(r"[\s'\-:]", n)}
    return _SQ


def rename_edits(fixes):
    """fixer's 'rename' edits: the wrong name -> the real one, everywhere it is quoted in the file (so the file's own rules that name it change too)."""
    out, seen = [], set()
    for path, _, wrong, real in fixes:
        if wrong not in seen:
            seen.add(wrong)
            out.append(('rename', wrong, real) if f'["{wrong}"]' in path else ('rename_key', wrong, real))
    return out


# ------------------------------------------------------------------ the guides' checks on a whole file (RDM, COR, BLU, DRK)
def file_checks(rows, ctx, loaded=None):
    """[(level, text)] for the job's own rules (gear_opt.file_checks adds the ones every file gets)."""
    job = ctx.job
    out = []
    judged = [r for r in rows if r.get('r') and r['judge'] == 'job']
    by_focus = {}
    for r in judged:
        by_focus.setdefault(r['r']['focus'], []).append(r)
    fc = [r for r in judged if r['r']['focus'].startswith('Fast cast') and r['path'].lower().rstrip('.') in ('sets.precast.fc', 'sets.precast.fc.standard')]
    for r in (fc[:1] if job not in ('COR', 'WAR', 'MNK', 'THF', 'SAM', 'DRG', 'DNC', 'RNG', 'PUP', 'BST') else []):
        n = r['r']['n_now']
        need = n.get('fast_cap', 80)
        if n.get('fast', 0) < need - 5:
            out.append(('warn', f"{r['path'][5:]}: Fast Cast {n.get('fast', 0)} % from gear; with {job}'s own {n.get('fast_job', 0)} % you can use "
                                f"{need} % (it stops at 80 %)."))
        elif n.get('fast', 0) > need:
            out.append(('warn', f"{r['path'][5:]}: Fast Cast {n.get('fast', 0)} % from gear, but {need} % is all that counts with {job}'s own "
                                f"{n.get('fast_job', 0)} %: the rest could be HP or damage taken."))
        else:
            out.append(('ok', f"{r['path'][5:]}: Fast Cast {n.get('fast', 0)} % from gear + {n.get('fast_job', 0)} % of your own: at the cap."))
    owned = set((ctx.counts or {}).keys())
    if job == 'RDM':
        boots = sorted(n for n in owned if n.lower().startswith(('viti. boots', 'vitiation boots')))
        enf = [r for g in ('Enfeebling (MND)', 'Enfeebling (INT)', 'Enfeebling (skill)', 'Enfeebling (accuracy)') for r in by_focus.get(g, [])]
        if boots and enf:
            without = [r for r in enf if not any(c and c['name'].lower().startswith(('viti. boots', 'vitiation boots')) for c in r['r']['cur'].values())]
            if without:
                out.append(('warn', f"{len(without)} enfeebling sets don't have your {boots[-1]} ({', '.join(r['path'][5:] for r in without[:4])}"
                                    f"{' ...' if len(without) > 4 else ''}): the Community RDM Guide puts them in every enfeebling set."))
        for r in by_focus.get('Enfeebling (skill)', []):
            n = r['r']['n_best']
            if n.get('enf_skill', 0):
                out.append(('ok', f"{r['path'][5:]}: Enfeebling skill +{n.get('enf_skill', 0)} from gear in the best set (Frazzle III stops at 625 skill, "
                                  "Distract III at 610, Poison at 500)."))
    if job == 'COR':
        rolls = by_focus.get('Phantom Roll', [])
        if rolls:
            best = max(r['r']['n_best'].get('pr', 0) for r in rolls)
            low = [r for r in rolls if r['r']['n_now'].get('pr', 0) < best]
            if low:
                out.append(('bad', f"{len(low)} roll sets don't have your best Phantom Roll +{best} piece ({', '.join(r['path'][5:] for r in low[:4])}"
                                   f"{' ...' if len(low) > 4 else ''}): it is the biggest part of every roll."))
            else:
                out.append(('ok', f"Every roll set has your best Phantom Roll +{best} piece."))
        for r in by_focus.get('Snapshot', [])[:1]:
            n = r['r']['n_now']
            out.append(('ok' if n.get('snap', 0) >= 60 else 'warn',
                        f"{r['path'][5:]}: Snapshot {n.get('snap', 0)} % from gear (60 % with 5/5 merits makes 70 %, Flurry II adds 30 %), "
                        f"Rapid Shot {n.get('rapid', 0)} %."))
        if 'Luzaf\'s Ring' in owned and not any('luzaf' in r['path'].lower() for r in rows):
            out.append(('warn', "You have Luzaf's Ring but no set for it: it doubles your rolls' range (8 to 16 yalms)."))
    if job not in ('BLU', 'DRK'):
        for r in by_focus.get('Ability', []):
            if r['r']['n_now'].get('ja', 0) == 0 and r['r']['n_best'].get('ja', 0) > 0:
                out.append(('warn', f"{r['path'][5:]}: none of its gear boosts {r['r']['n_now'].get('ability') or 'the ability'}, and you own a piece that does."))
    if job in ('THF',):
        for r in by_focus.get('Treasure Hunter', [])[:1]:
            n = r['r']['n_now']
            out.append(('ok' if n.get('th', 0) >= n.get('th_cap', 4) else 'warn',
                        f"{r['path'][5:]}: Treasure Hunter +{n.get('th', 0)} from gear; +{n.get('th_cap', 4)} is all that counts with the trait (+8 in all)."))
    if job in ('RNG',):
        for r in by_focus.get('Snapshot', [])[:1]:
            n = r['r']['n_now']
            out.append(('ok' if n.get('snap', 0) >= 60 else 'warn',
                        f"{r['path'][5:]}: Snapshot {n.get('snap', 0)} % from gear (60 % with merits makes 70 %, Flurry II adds 30 %), Rapid Shot {n.get('rapid', 0)} %."))
    if job in ('WHM', 'SCH', 'DNC'):
        for g in ('Cure', 'Waltz'):
            for r in by_focus.get(g, [])[:1]:
                out.append(('ok', f"{r['path'][5:]}: {gear_words(r)}"))
    if job == 'PUP':
        out += pup_checks(rows, getattr(ctx.loaded, 'aliases', {}) if ctx.loaded is not None else {})
    if job == 'BLU':
        for r in by_focus.get('Blue magic: skill', [])[:1]:
            n = r['r']['n_best']
            out.append(('ok', f"{r['path'][5:]}: blue magic skill +{n.get('blue_skill', 0)} from gear in the best set; Occultation gives one shadow "
                              "for every 50 skill (600 = 12)."))
        for r in by_focus.get('Ability', []):
            if r['r']['n_now'].get('ja', 0) == 0 and r['r']['n_best'].get('ja', 0) > 0:
                out.append(('warn', f"{r['path'][5:]}: none of its gear boosts {r['r']['n_now'].get('ability') or 'the ability'}, and you own a piece that does."))
    if job == 'DRK':
        for r in by_focus.get('Dread Spikes', [])[:1]:
            n = r['r']['n_now']
            scythe = 'Crepuscular Scythe' in owned
            picked = ctx.weapons and any(c and c['name'] == 'Crepuscular Scythe' for c in ctx.weapons.values())
            out.append(('ok', f"{r['path'][5:]}: absorbs about {n.get('ds_absorb', 0)} HP (HP +{n.get('hp', 0)} from gear, potency +{n.get('ds_pot', 0)} %)."
                        + (" You have Crepuscular Scythe (+50 %): pick it under \"Make the sets with\" to make the set with it." if scythe and not picked else '')))
        for r in by_focus.get('Ability', []):
            if r['r']['n_now'].get('ja', 0) == 0 and r['r']['n_best'].get('ja', 0) > 0:
                out.append(('warn', f"{r['path'][5:]}: none of its gear boosts {r['r']['n_now'].get('ability') or 'the ability'}, and you own a piece that does."))
    return out


def gear_words(r):
    """The first number of a judged set, in its own words (cures and Waltzes say HP healed and the potency cap)."""
    import gear_opt
    w = gear_opt.words(r, r['r'], 'now')
    return w if len(w) <= 150 else w[:148] + '...'


PUP_MODES = ('Melee', 'Ranged', 'HybridRanged', 'Tank', 'LightTank', 'Magic', 'Heal', 'Nuke')   # (state.PetMode in Selindrile's PUP.lua)


def pup_checks(rows, aliases=None):
    """A Puppetmaster file: does each pet mode have its own set while the automaton fights (you standing) and for its weapon skill, and is there a set for
    you and the automaton fighting together (Hybrid mode "Pet")? A mode without its own set wears the plain one."""
    paths = {r['path'].lower() for r in rows if not r.get('new')} | {a.lower() for a in (aliases or {})}
    out = []
    if 'sets.idle.pet.engaged' in paths:
        lack = [m for m in PUP_MODES if f'sets.idle.pet.engaged.{m.lower()}' not in paths]
        if lack:
            out.append(('warn', f"Automaton fighting, you standing: {', '.join(lack)} {'has' if len(lack) == 1 else 'have'} no set of its own, so they wear idle.Pet.Engaged "
                                "(a Melee set). A ranged or caster automaton wants other stats: make them with Gear Optimization (it adds the set)."))
        else:
            out.append(('ok', 'Every pet mode has its own set for when the automaton fights and you stand back.'))
    shared = sorted((a_.split('.')[-1], t.split('.')[-1]) for a_, t in (aliases or {}).items() if a_.lower().startswith('sets.idle.pet.engaged.'))
    if shared:
        out.append(('ok', 'Your file gives some modes the same set: ' + ', '.join(f'{a_} wears your {t} set' for a_, t in shared)
                    + '. A change to that set changes them all.'))
    if 'sets.midcast.pet.petwsgear' in paths:
        lack = [m for m in PUP_MODES if f'sets.midcast.pet.petwsgear.{m.lower()}' not in paths]
        if lack:
            out.append(('warn', f"Automaton weapon skill: {', '.join(lack)} use the plain PetWSGear set (it goes on at 1000 pet TP)."))
    if any(p.startswith('sets.engaged') and p.endswith('.pet') for p in paths):
        out.append(('ok', 'You and the automaton fighting together: your file has the "Pet" sets (Hybrid mode Pet). In the other Hybrid modes '
                          '(Normal, DT) you fight as if alone, and automaton stats on gear count for nothing.'))
    elif any(p.startswith('sets.idle.pet') for p in paths):
        out.append(('warn', 'No engaged "Pet" set: when you fight next to the automaton you wear a set built for you alone.'))
    return out


def rename_text(fixes):
    if not fixes:
        return ''
    return (f"{len(fixes)} set name(s) are not a spell or ability, so GearSwap never uses them: "
            + ', '.join(f'"{w}" (did you mean "{h}"?)' for _, _, w, h in fixes[:4]) + ('...' if len(fixes) > 4 else '') + ' "Fix the set names" renames them.')


