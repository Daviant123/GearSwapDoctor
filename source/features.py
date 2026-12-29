"""
GearSwap Doctor: features to add to a GearSwap file (his request 2026-10-30: "add a suggestion, that will let the user add
relevant features or suggested features to the gearswap ... a full suite of options ... then this app should be able
to implement them within the gearswap").

How it goes into a file:
  - the shared code, gsd-features.lua (gsd_features.lua here), is copied to Windower\\addons\\GearSwap\\data
  - at the end of the job file goes one block: his choices (gsd_features = {...}) and include('gsd-features.lua')
The code runs after the file's own get_sets (and Mote's / Selindrile's include) and adds to GearSwap's events: the
file's own functions run first, the features add gear on top. Normal game commands only (no packets).

  FEATURES               the list: key, title, what it does, options
  suggest(...)           which ones fit this job, this file and the gear he owns (and why)
  read(path)             the features a file has now ({} when none)
  apply(path, conf)      write the block (backup first, the file checked before it's written); remove(path)
  simulate(path, conf)   the file + the features in a stand-in GearSwap: every event once, errors from the features
"""
import os
import re
import sys

import lupa
try:                                     # GearSwap runs on Lua 5.1 (setfenv, loadstring): test the features on it too
    from lupa import lua51 as LUA51
except ImportError:                      # pragma: no cover
    LUA51 = None

import fixer
import gs_loader
import paths
import rema

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE_NAME = 'gsd-features.lua'
START = '-- ==== GearSwap Doctor features (start) - made in GearSwap Doctor (Features tab); change them there ===='
END = '-- ==== GearSwap Doctor features (end) ===='
BLOCK_RE = re.compile(r'\n*-- ==== GearSwap Doctor features \(start\).*?-- ==== GearSwap Doctor features \(end\) ====[^\n]*\n?',
                      re.S)


def engine_source():
    base = getattr(sys, '_MEIPASS', HERE)
    for folder in (base, HERE):
        p = os.path.join(folder, 'gsd_features.lua')
        if os.path.exists(p):
            return open(p, encoding='utf-8').read()
    raise FileNotFoundError('gsd_features.lua')


def engine_version(src):
    m = re.search(r'version (\d+)', src[:300])
    return int(m.group(1)) if m else 0


IDLE_MP = r'idle.*(refresh|mp\b|latent|sublim)|(refresh|latent)\W*idle'
MELEE = {'WAR', 'MNK', 'THF', 'PLD', 'DRK', 'BST', 'SAM', 'NIN', 'DRG', 'BLU', 'DNC', 'RUN', 'COR', 'PUP', 'RNG', 'BRD', 'RDM'}
CASTERS = {'WHM', 'BLM', 'RDM', 'SCH', 'GEO', 'SMN', 'BRD', 'BLU', 'RUN', 'PLD', 'NIN', 'DRK'}
NUKERS = {'BLM', 'RDM', 'SCH', 'GEO', 'WHM', 'BLU', 'NIN', 'DRK', 'COR', 'RUN', 'PLD', 'SMN'}

MANEUVER_PICKS = ['By the puppet', 'Fire', 'Ice', 'Wind', 'Earth', 'Thunder', 'Water', 'Light', 'Dark', 'None']
BLU_HATE = 'Sheep Song, Soporific, Geist Wall, Stinking Gas, Jettatura, Blank Gaze'
KEYS = ['(none)'] + [m + 'F' + str(n) for m in ('', 'Ctrl+', 'Alt+') for n in range(1, 13)]


def bind_key(label):
    """'Ctrl+F9' -> '^f9' (Windower's bind keys)."""
    if not label or label == '(none)':
        return ''
    out = label.replace('Ctrl+', '^').replace('Alt+', '!').replace('Win+', '@')
    return out.lower()


def key_label(key):
    if not key:
        return '(none)'
    return key.replace('^', 'Ctrl+').replace('!', 'Alt+').replace('@', 'Win+').upper().replace('CTRL+', 'Ctrl+').replace('ALT+', 'Alt+')


# the options: (key, type, label, default, extra)
#   gear: {slot: item} picked from his gear     set: one of the file's sets     item: one item for a slot
#   int / choice / bool / text / key (a keyboard key for the command) / items (a list of names, comma separated)
FEATURES = [
    {'key': 'doom', 'title': 'Doom / Curse gear', 'group': 'Safety',
     'what': 'When you get Doom, your Doom gear goes on at once (it makes Cursna and Holy Water work better) and stays on '
             'until Doom is gone - even while you cast or weapon skill, if you want. Can also tell the party and use a '
             'Holy Water by itself.',
     'catalog': {'neck': ["Nicander's Necklace"], 'ring': ['Purity Ring', 'Saida Ring', "Eshmun's Ring", "Blenmot's Ring +1",
                                                          "Blenmot's Ring", 'Ephedra Ring', "Haoma's Ring"],
                 'waist': ['Gishdubar Sash']},
     'opts': [('gear', 'gear', 'Doom gear', {}, {'slots': ['neck', 'ring1', 'ring2', 'waist']}),
              ('say', 'text', 'Party message when you get Doom (empty = none)', 'Doomed! Cursna please', {}),
              ('holy', 'bool', 'Use a Holy Water at once', False, {}),
              ('curse', 'bool', 'Also for Curse', False, {}),
              ('casting', 'bool', 'Keep it on while casting / weapon skills too', True, {})],
     'already': r'doom'},
    {'key': 'sleep', 'title': 'Sleep gear', 'group': 'Safety',
     'what': 'While you are asleep, gear that wakes you or helps (Frenzy Sallet, Berserker\'s / Vim Torque) goes on, and '
             'comes off when you wake up.',
     'catalog': {'head': ['Frenzy Sallet'], 'neck': ["Berserker's Torque", 'Vim Torque +1', 'Vim Torque']},
     'opts': [('gear', 'gear', 'Sleep gear', {}, {'slots': ['head', 'neck']})],
     'already': r'buffactive\W+sleep|Frenzy Sallet|Vim Torque'},
    {'key': 'silence', 'title': 'Echo Drops when silenced', 'group': 'Safety',
     'what': 'If you try to cast while silenced, the spell is stopped and an Echo Drops (or Remedy) is used instead - '
             'then cast again.',
     'opts': [('item', 'choice', 'Use', 'Echo Drops', {'values': ['Echo Drops', 'Remedy', 'Vicar\'s Drink']})],
     'jobs': CASTERS, 'already': r'Echo Drops'},
    {'key': 'cancel', 'title': 'Cancel buffs that block a recast', 'group': 'Casting',
     'what': 'Takes off the old buff just before the new one lands, so it isn\'t blocked: shadows before Utsusemi: Ichi, '
             'Sneak before Spectral Jig, Stoneskin before Stoneskin, Sneak / Invisible before recasting them on '
             'yourself. Needs the Cancel addon (//lua load cancel - add it to scripts\\init.txt to have it always).',
     'opts': [('utsusemi', 'bool', 'Shadows before Utsusemi: Ichi', True, {}),
              ('jig', 'bool', 'Sneak before Spectral Jig', True, {}),
              ('stoneskin', 'bool', 'Stoneskin before Stoneskin', True, {}),
              ('sneak', 'bool', 'Sneak before Sneak / Monomi on yourself', True, {}),
              ('invisible', 'bool', 'Invisible before Invisible / Tonko on yourself', True, {}),
              ('wait', 'choice', 'Seconds after the cast starts', '1.5', {'values': ['0.5', '1', '1.5', '2', '2.5', '3']})],
     'already': r'cancel\s+66|cancel\s+71|cancel\s+37|Copy Image'},
    {'key': 'kiting', 'title': 'Movement speed gear when you run', 'group': 'Comfort',
     'what': 'While you move (and are not fighting), your movement speed gear goes on; when you stop, your idle set '
             'comes back by itself.',
     'catalog': {'legs': ['Carmine Cuisses +1', 'Carmine Cuisses', 'Blood Cuisses'],
                 'feet': ["Herald's Gaiters", 'Hippo. Socks +1', 'Hippo. Socks', 'Danzo Sune-Ate', 'Ninja Kyahan +1',
                          'Ninja Kyahan', 'Fajin Boots', 'Tandava Crackows', "Crier's Gaiters", 'Skd. Jambeaux +1',
                          'Geo. Sandals +3', 'Geo. Sandals +2', 'Geo. Sandals +1', 'Geomancy Sandals', 'Desert Boots'],
                 'ring': ['Shneddick Ring +1', 'Shneddick Ring']},
     'opts': [('gear', 'gear', 'Movement gear', {}, {'slots': ['legs', 'feet', 'ring1', 'ring2']}),
              ('set', 'set', '...or a set of your file', '', {'like': r'kit|move|run|speed'}),
              ('engaged', 'bool', 'Also while fighting (not usually wanted)', False, {})],
     'already': r'Kiting|moving|sets\.Kiting|MoveSpeed'},
    {'key': 'refresh', 'title': 'Refresh gear when MP is low', 'group': 'Comfort',
     'what': 'Standing (not fighting) with low MP: your refresh set (or gear) goes on until MP is back up.',
     'opts': [('set', 'set', 'Refresh set', '', {'like': IDLE_MP}),
              ('gear', 'gear', '...or these items', {}, {'slots': ['head', 'body', 'legs', 'feet', 'waist', 'back']}),
              ('mpp', 'int', 'MP below (%)', 50, {'lo': 10, 'hi': 95, 'step': 5})],
     'jobs': CASTERS | {'COR', 'DNC'}, 'already': r'mpp\s*<|MP\s*<'},
    {'key': 'dt', 'title': 'DT on / off with a key', 'group': 'Modes',
     'what': 'A key (or //gs c gsd dt) puts your damage taken set on top of everything when standing or fighting, until '
             'you press it again. Your casting and weapon skill sets still go on for the action.',
     'opts': [('set', 'set', 'DT set', '', {'like': r'dt|pdt|mdt|defense|damage'}),
              ('key', 'key', 'Key', '(none)', {})],
     'already': r'DefenseMode|HybridMode|gs c .*dt\b|toggle.*DT'},
    {'key': 'lowhp', 'title': 'DT set when HP is low', 'group': 'Safety',
     'what': 'When your HP falls below a level, your DT set goes on by itself; it comes off when HP is 10 % above it again.',
     'opts': [('set', 'set', 'DT set', '', {'like': r'dt|pdt|defense|damage'}),
              ('hpp', 'int', 'HP below (%)', 40, {'lo': 10, 'hi': 80, 'step': 5}),
              ('engaged_only', 'bool', 'Only while fighting', False, {})],
     'jobs': MELEE, 'already': r'hpp\s*<'},
    {'key': 'reraise', 'title': 'Reraise gear (key)', 'group': 'Safety',
     'what': 'A key (or //gs c gsd reraise) keeps your reraise gear on while you have no Reraise - for dangerous fights.',
     'catalog': {'head': ['Twilight Helm', 'Crepuscular Helm', 'Reraise Hairpin'], 'body': ['Twilight Mail', 'Crepuscular Mail'],
                 'neck': ['Reraise Gorget'], 'ear1': ['Reraise Earring']},
     'opts': [('gear', 'gear', 'Reraise gear', {}, {'slots': ['head', 'body', 'neck', 'ear1']}),
              ('key', 'key', 'Key', '(none)', {})],
     'already': r'Twilight Helm|Twilight Mail|Crepuscular'},
    {'key': 'weapons', 'title': 'Weapon lock (keep your TP)', 'group': 'Modes',
     'what': 'A key (or //gs c gsd weapons) locks your weapons so no set changes them - you don\'t lose TP when a set '
             'has other weapons. Bard: only main and sub are locked, so your instruments still change for songs '
             '(one instrument for another keeps TP; a set with range="empty" loses it). Geomancer: the same, so the '
             'handbell still goes on for every Geo- / Indi- spell.',
     # (BRD: never range - a range lock stops Marsyas / Loughnashade / Gjallarhorn for songs; GEO: never range - it kept the
     #  handbell off Geo- / Indi- casts, his report 2026-12-01; the engine drops range / ammo for BRD and GEO too)
     'opts': [('slots', 'choice', 'Lock', 'main, sub, range', {'values': ['main, sub', 'main, sub, range', 'main, sub, range, ammo'],
                                                                'job_default': {'BRD': 'main, sub', 'GEO': 'main, sub'}}),
              ('start_locked', 'bool', 'Locked when the file loads', False, {}),
              ('key', 'key', 'Key', '(none)', {})],
     'jobs': MELEE, 'already': r"disable\(\s*['\"]main|WeaponLock|weapon_lock|lock_weapons"},
    {'key': 'th', 'title': 'Treasure Hunter', 'group': 'Farming',
     'what': 'Tag: your Treasure Hunter gear goes on for the first hit / spell on each new monster, then your normal '
             'set comes back. Always: TH gear stays on while fighting. A key (or //gs c gsd th) changes Off / Tag / Always.',
     'catalog': {'waist': ['Chaac Belt'], 'head': ['Volte Cap', 'Wh. Rarab Cap +1'], 'hands': ['Volte Bracers', 'Plun. Armlets +3',
                                                                                              'Plun. Armlets +2', 'Plun. Armlets +1'],
                 'feet': ['Volte Boots', 'Skulk. Poulaines +3'], 'legs': ['Volte Hose'], 'ammo': ['Per. Lucky Egg']},
     'opts': [('set', 'set', 'TH set', '', {'like': r'treasure|\bth\b|\.TH'}),
              ('gear', 'gear', '...or these items', {}, {'slots': ['ammo', 'head', 'hands', 'waist', 'legs', 'feet']}),
              ('mode', 'choice', 'Start in', 'Tag', {'values': ['Tag', 'Always', 'Off']}),
              ('tag_ws', 'bool', 'Also tag with weapon skills (costs WS damage)', False, {}),
              ('key', 'key', 'Key', '(none)', {})],
     'already': r'TreasureMode|TreasureHunter|th_gear|sets\.TH\b'},
    {'key': 'obi', 'title': 'Hachirin-no-Obi / Orpheus\'s Sash', 'group': 'Casting',
     'what': 'For nukes, cures, Drain / Aspir and magic weapon skills: the Hachirin-no-Obi when the weather or day '
             'matches the spell\'s element, or Orpheus\'s Sash when the monster is close and that is better.',
     'catalog': {'obi': ['Hachirin-no-Obi'], 'orpheus': ["Orpheus's Sash"]},
     'opts': [('obi', 'item', 'Obi', '', {'slot': 'waist', 'pick': 'obi'}),
              ('orpheus', 'item', "Orpheus's Sash", '', {'slot': 'waist', 'pick': 'orpheus'}),
              ('min', 'choice', 'Obi from a day / weather bonus of', '10', {'values': ['10', '20', '25', '35']}),
              ('orpheus_min', 'int', 'Orpheus from a bonus of (%)', 8, {'lo': 1, 'hi': 15, 'step': 1})],
     'already': r'Hachirin|Orpheus'},
    {'key': 'moonshade', 'title': 'Moonshade Earring swap at high TP', 'group': 'Weapon skills',
     'what': 'Moonshade Earring adds 250 TP to a weapon skill. Near 3000 TP that does nothing, so above the TP you pick '
             'another earring goes on instead.',
     'catalog': {'instead': ['Ishvara Earring', 'Thrud Earring', 'Lugra Earring +1', 'Sherida Earring', 'Brutal Earring',
                             'Regal Earring', 'Friomisi Earring', 'Malignance Earring', 'Odr Earring', 'Mache Earring +1',
                             'Telos Earring']},
     'opts': [('tp', 'int', 'From TP', 2750, {'lo': 2000, 'hi': 3000, 'step': 50}),
              ('instead', 'item', 'Wear instead', '', {'slot': 'ear1', 'pick': 'instead'})],
     'jobs': MELEE, 'already': r'Moonshade.*tp|tp.*Moonshade'},
    {'key': 'rings', 'title': 'Warp / Dim. / experience rings', 'group': 'Comfort',
     'what': 'Commands that put the ring on, lock it, wait for it and use it: //gs c gsd warp / dim / xp / cp. Also any '
             'of these rings you put on by hand is locked so GearSwap doesn\'t take it off before it\'s used.',
     'catalog': {'warp': ['Warp Ring'], 'dim': ['Dim. Ring (Holla)', 'Dim. Ring (Dem)', 'Dim. Ring (Mea)'],
                 'xp': ['Echad Ring', 'Caliber Ring', 'Emperor Band', 'Empress Band', 'Chariot Band', 'Resolution Ring',
                        "Kupofried's Ring"],
                 'cp': ['Trizek Ring', 'Capacity Ring', 'Facility Ring', 'Vocation Ring', 'Endorsement Ring']},
     'opts': [('warp', 'item', 'Warp ring', '', {'slot': 'ring1', 'pick': 'warp'}),
              ('dim', 'item', 'Dim. ring', '', {'slot': 'ring1', 'pick': 'dim'}),
              ('xp', 'item', 'Experience ring', '', {'slot': 'ring1', 'pick': 'xp'}),
              ('cp', 'item', 'Capacity ring', '', {'slot': 'ring1', 'pick': 'cp'}),
              ('slot', 'choice', 'Ring slot', 'ring2', {'values': ['ring1', 'ring2']}),
              ('wait', 'int', 'Seconds before using it', 11, {'lo': 5, 'hi': 20, 'step': 1}),
              ('lock', 'items', 'Lock these when worn', [], {'from': ['warp', 'dim', 'xp', 'cp'], 'extra': ['Nexus Cape']})],
     'already': r"Warp Ring.*disable|disable.*ring|Echad Ring|Trizek Ring"},
    {'key': 'cure_down', 'title': 'Lower cure when one can\'t go off', 'group': 'Healing',
     'what': 'You cast a cure that is on recast, or you have too little MP (or TP for a Waltz): the next lower one is cast '
             'on the same target instead - Cure V on recast becomes Cure IV, no lost time. Cures, Curagas and Waltzes.',
     'opts': [('say', 'bool', 'Say so in the chat', True, {})], 'jobs': CASTERS | {'DNC', 'WAR', 'SAM', 'THF'},
     'already': r'cure_down|refine_cure|get_spell_recasts|spell_recasts'},
    {'key': 'healsets', 'title': 'Healing sets go on for healing spells', 'group': 'Healing',
     'what': 'Which of your sets goes on for what: fast cast when a cure starts, your cure set when it lands, Curaga, Cursna, '
             'Regen, Waltz. For a file with no rules for them. (Mote and Selindrile files already do this: no need there.)',
     'opts': [('precast', 'set', 'Starting a cure (fast cast)', '', {'like': r'precast.*(fc|cure)|fastcast'}),
              ('cure', 'set', 'Cure', '', {'like': r'cure(?!_rec)|healing'}),
              ('curaga', 'set', 'Curaga', '', {'like': r'curaga'}),
              ('cursna', 'set', 'Cursna', '', {'like': r'cursna'}),
              ('regen', 'set', 'Regen', '', {'like': r'midcast.*regen'}),
              ('waltz', 'set', 'Waltz', '', {'like': r'waltz'})],
     'already': r'spell\.english.*Cure|name.*Cure|Cure.*spell\.|spellMap.*Cure'},
    {'key': 'keep_tp', 'title': 'Keep your weapons (and TP) when curing', 'group': 'Healing',
     'what': 'Changing your main weapon throws away your TP. With this much TP or more, a cure set\'s weapons are not put on: '
             'the rest of the set is. Good for anyone who fights and cures.',
     'opts': [('tp', 'int', 'From TP', 100, {'lo': 0, 'hi': 3000, 'step': 100})],
     'jobs': {'RDM', 'PLD', 'RUN', 'BLU', 'DRK', 'NIN', 'BRD', 'COR', 'SCH', 'WHM', 'GEO'}, 'already': r'player\.tp.*(Cure|cure)'},
    {'key': 'solace', 'title': 'Afflatus Solace reminder (WHM)', 'group': 'Healing',
     'what': 'A red line in the chat when a WHM casts a cure without Afflatus Solace on: its stoneskin and cure power are too '
             'good to forget. It only reminds you.',
     'opts': [('every', 'int', 'At most every (seconds)', 60, {'lo': 10, 'hi': 600, 'step': 10})],
     'jobs': {'WHM'}, 'already': r'buffactive\W+afflatus solace'},
    {'key': 'haste', 'title': 'Haste levels and delay cap', 'group': 'Fighting',
     'what': 'While you fight, a line in the chat when your haste changes level and whether your delay is capped with your gear and buffs: '
             'gear (cap 25 %), magic (cap 43.75 %: low, mid, high, capped), abilities like Last Resort and Hasso (cap 25 %), counting Dual Wield. '
             'It says how much is missing. //gs c gsd haste shows it any time, and the small window shows it too. '
             'Buff icons don\'t say how strong a buff is, so a Haste or March it doesn\'t see cast counts as set here: a good estimate.',
     'opts': [('tell', 'choice', 'Tell me in the chat', 'When it changes level', {'values': ['When it changes level', 'Only capped / not capped', 'Never']}),
              ('spell', 'choice', 'A Haste it did not see cast counts as', 'Haste II', {'values': ['Haste II', 'Haste']}),
              ('song', 'int', "Your singer's Songs+ gear", 7, {'lo': 0, 'hi': 9, 'step': 1}),
              ('geo', 'int', 'Indi / Geo-Haste counts as (%)', 40, {'lo': 3, 'hi': 41, 'step': 1}),
              ('blu_dw', 'int', 'A BLU\'s Dual Wield from its spells (%)', 25, {'lo': 0, 'hi': 35, 'step': 5})],
     'jobs': MELEE, 'already': r'delay.?cap|haste.*level'},
    # (his request 2026-11-13: "a feature that shows the double attack and current accuracy, including buffs")
    {'key': 'acc', 'title': 'Accuracy and Double Attack now (gear + buffs)', 'group': 'Fighting',
     'what': 'Shows your accuracy and Double Attack as they are right now, with your gear and buffs, in the small window (and a chat line when '
             'they change): //gs c gsd acc says what each comes from. The game doesn\'t send your accuracy, so it is worked out with BG Wiki\'s '
             'formula: weapon skill + DEX x 0.75 + Accuracy+ gear + traits + buffs (Madrigal, Hunter\'s Roll, Aggressor, Hasso, food). DEX comes from '
             'the game\'s own stats, with gear and buffs. Double Attack: gear + the Warrior trait + Fighter\'s Roll / Temper. A roll or Madrigal it '
             'sees land uses its real number; one it doesn\'t see counts as set here. Job points and merits aren\'t known: add yours below.',
     'opts': [('tell', 'choice', 'Tell me in the chat', 'When it changes', {'values': ['When it changes', 'Never']}),
              ('idle', 'bool', 'Also when not fighting', False, {}),
              ('roll', 'choice', 'A roll it did not see land counts as', 'Lucky number', {'values': ['Lucky number', '11', '10', '9', '7', '5', '3']}),
              ('roll_plus', 'int', "Your Corsair's Phantom Roll + gear", 7, {'lo': 0, 'hi': 8, 'step': 1}),
              ('song', 'int', "Your singer's Madrigal / Songs+ gear", 4, {'lo': 0, 'hi': 9, 'step': 1}),
              ('food', 'int', 'Your food gives accuracy', 0, {'lo': 0, 'hi': 100, 'step': 5}),
              ('geo', 'int', 'Indi / Geo-Precision counts as', 0, {'lo': 0, 'hi': 150, 'step': 5}),
              ('temper', 'int', 'Temper counts as (Double Attack %)', 10, {'lo': 0, 'hi': 30, 'step': 1}),
              ('extra', 'int', 'Accuracy your job points / merits add', 0, {'lo': 0, 'hi': 100, 'step': 1}),
              ('da_extra', 'int', 'Double Attack your job points / merits add (%)', 0, {'lo': 0, 'hi': 30, 'step': 1})],
     'jobs': MELEE, 'already': r'Double Attack.*accuracy|acc_display|show_acc'},
    # (his plan 2026-11-13, A4: live in-game warnings)
    {'key': 'warn', 'title': 'Warnings while you fight (hit rate, damage taken, max HP)', 'group': 'Fighting',
     'what': 'Says so in the chat when something the guides call a mistake happens: you are missing the monster in front of you (your real hit rate '
             'over the last 50 swings, and about how much accuracy is missing), you are fighting with less damage taken than you set, or a gear '
             'swap cut your max HP. The small window shows "Hit 91%  DT 42/38". //gs c gsd warn says it any time. The game doesn\'t send a '
             'monster\'s Evasion, so the hit rate is counted from your own hits and misses.',
     'opts': [('hit', 'bool', 'Warn when I miss more than the cap allows', True, {}),
              ('cap', 'choice', 'Hit rate cap of my weapon (%)', '95', {'values': ['95', '99']}),
              ('dt', 'int', 'Warn when fighting below this damage taken % (0 = never)', 0, {'lo': 0, 'hi': 50, 'step': 5}),
              ('hp', 'int', 'Warn when a swap cuts max HP by this much (0 = never)', 0, {'lo': 0, 'hi': 2000, 'step': 50}),
              ('again', 'int', 'Seconds before the same warning again', 60, {'lo': 10, 'hi': 600, 'step': 10})],
     'jobs': MELEE, 'already': r'hit rate|missing accuracy'},
    {'key': 'aftermath', 'title': 'Aftermath gear (AM1 / AM2 / AM3)', 'group': 'Fighting',
     'what': 'While you fight with Aftermath up, gear for that level goes on, and your normal set comes back when it wears off. It uses what you pick '
             'for that level; otherwise it looks for sets named for it: sets.engaged.Liberator.AM3, sets.engaged.Liberator.AM, sets.engaged.AM3, '
             'sets.engaged.AM (or sets.TP.AM3, if your file calls them that). In a damage taken or accuracy mode only that mode\'s own set goes on '
             '(sets.engaged.Liberator.PDT.AM3), else your mode\'s set stays, and a defense set (F10) always stays. A Relic\'s Aftermath has no level: the Relic line. The button below makes the missing sets from your gear with wsdist.',
     'opts': [('auto', 'bool', 'Look for sets named for it', True, {}),
              ('say', 'bool', 'Say in the chat when it goes up or wears off', True, {}),
              ('set3', 'set', 'Lv.3 set', '', {'like': r'\.am3\b', 'nodefault': True}),
              ('set2', 'set', 'Lv.2 set', '', {'like': r'\.am2\b', 'nodefault': True}),
              ('set1', 'set', 'Lv.1 set', '', {'like': r'\.am1\b', 'nodefault': True}),
              ('setrelic', 'set', 'Relic set', '', {'like': r'\.am\b', 'nodefault': True}),
              ('gear3', 'gear', 'Lv.3: or these items', {}, {'slots': ['ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet']}),
              ('gear2', 'gear', 'Lv.2: or these items', {}, {'slots': ['ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet']}),
              ('gear1', 'gear', 'Lv.1: or these items', {}, {'slots': ['ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet']}),
              ('gearrelic', 'gear', 'Relic: or these items', {}, {'slots': ['ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet']})],
     'jobs': MELEE, 'already': r'CustomMeleeGroups:append|Aftermath: ?Lv|aftermath_up'},
    {'key': 'fights', 'title': 'Record my real damage', 'group': 'Fighting',
     'what': 'Writes down your own hits, misses, crits and weapon skill damage while you play, by monster, weapon and Aftermath level. Build a set then shows your real numbers beside '
             "wsdist's, so you can see how close it is. It only reads what the game shows you and stays on your PC.",
     'opts': [], 'jobs': MELEE},
    {'key': 'ammo', 'title': 'Low ammo warning', 'group': 'Comfort',
     'what': 'After each shot, a red warning in the chat when the ammo you use is running low.',
     'opts': [('count', 'int', 'Warn at (or below)', 20, {'lo': 5, 'hi': 99, 'step': 5})],
     'jobs': {'COR', 'RNG'}, 'already': r'ammo.*count|count.*ammo'},
    {'key': 'tools', 'title': 'Open Toolbags / Card Cases when you run out', 'group': 'Casting',
     'what': 'Ninja (main or sub): a Ninjutsu spell with no tools left opens the right Toolbag from your inventory (as Ninja main, '
             'the universal one - Toolbag (Shika) / (Ino) / (Cho) - first), then cast it again. Corsair: a Quick Draw with no card '
             'opens a Trump Card Case (or that element\'s case). It also opens the next bag as soon as the last tool is used. '
             'No spam: one bag at a time, not again for 8 seconds, never mid-action, stops after 3 tries, and only with a free '
             'inventory slot.',
     'opts': [('nin', 'bool', 'Ninja tools from Toolbags', True, {}),
              ('universal', 'bool', 'Ninja main: universal Toolbags first (Shika / Ino / Cho)', True, {}),
              ('cor', 'bool', 'Corsair cards from Card Cases', True, {}),
              ('trump', 'bool', 'Corsair: Trump Card Case first', True, {}),
              ('ahead', 'bool', 'Open the next bag when the last tool is used (not only when you try)', True, {})],
     'jobs': MELEE, 'already': r'Toolbag|Card Case'},
    # (his request 2026-11-15: "a feature that lets me select a macro book for the gearswap")
    {'key': 'macro', 'title': 'Macro book for this job', 'group': 'Comfort',
     'what': 'When this GearSwap file loads (you change to the job) your macro book and page go on by themselves, and again when you change sub '
             'job. A sub job can have its own page: write them like NIN=2, DNC=3. //gs c gsd macro puts it on again.',
     'opts': [('book', 'int', 'Macro book', 1, {'lo': 1, 'hi': 40, 'step': 1}),
              ('page', 'int', 'Page (macro set)', 1, {'lo': 1, 'hi': 10, 'step': 1}),
              ('subs', 'text', 'Other page for a sub job (NIN=2, DNC=3)', '', {})],
     'already': r'set_macro_page|macro book|select_default_macro_book'},
    # (his request 2026-11-15: Accession on Sneak / Invisible / Deodorize for a SCH or /SCH, by command or when asked in party chat)
    {'key': 'accession', 'title': 'Accession on Sneak, Invisible, Deodorize (SCH or /SCH)', 'group': 'Casting',
     'what': 'With Scholar as main or sub job: when you cast Sneak, Invisible or Deodorize, Accession goes on first so the whole party in range '
             'gets it (it needs a stratagem charge; with none left the spell goes on one person and it says so). //gs c gsd sneak, invis, deo or '
             'si (Sneak then Invisible) cast them on you. It can also cast them when someone says "sneak", "invis" or "deo" in party chat. '
             'Normal game commands only.',
     'opts': [('sneak', 'bool', 'Sneak', True, {}), ('invisible', 'bool', 'Invisible', True, {}), ('deodorize', 'bool', 'Deodorize', True, {}),
              ('arts', 'bool', 'Put Light Arts up first when it is not', True, {}),
              ('chat', 'bool', 'Cast when someone asks in party chat ("sneak", "invis", "deo")', True, {})],
     'already': r'Accession'},
    # (his request 2026-11-28: "a feature ... similarly to the windower addon react. Where it can identify things happening and equip different
    #  gear sets", like the auto-defense in his BLU file)
    {'key': 'react', 'title': 'React to monster moves (auto-defense)', 'group': 'Safety',
     'what': 'When a monster starts a TP move or a spell at you, the set for that kind of move goes on - physical, magic, both (breath), an '
             'ailment (magic evasion), elemental - and comes off when the move lands or is stopped (or after the seconds you set). It knows '
             'about 1,400 monster moves and spells. Never while you cast: it waits for your cast to end. Add your own: Move name = set, '
             'comma separated (Tera Slash = sets.defense.MDT). Normal game commands only.',
     'opts': [('who', 'choice', 'Which moves', 'Aimed at me', {'values': ['Aimed at me', 'Any monster nearby']}),
              ('range', 'int', '"Nearby" means within (yalms)', 8, {'lo': 3, 'hi': 20, 'step': 1}),
              ('set', 'set', 'Set for any move (your DT set)', '', {'like': r'dt|pdt|defense|damage'}),
              ('physical', 'set', 'Physical moves', '', {'like': r'pdt|phys|defense'}),
              ('magic', 'set', 'Magic moves', '', {'like': r'mdt|magic|defense'}),
              ('hybrid', 'set', 'Both (breath, hybrid)', '', {'like': r'dt|hybrid|defense'}),
              ('status', 'set', 'Moves that give an ailment (magic evasion)', '', {'like': r'meva|evasion|status|resist'}),
              ('element', 'set', 'Elemental moves (resistance)', '', {'like': r'resist|element|mdt'}),
              ('own', 'text', 'Your own: Move name = set, comma separated', '', {}),
              ('seconds', 'int', 'Off again after at most (seconds)', 6, {'lo': 2, 'hi': 15, 'step': 1}),
              ('engaged', 'bool', 'Only while you are fighting', False, {}),
              ('say', 'bool', 'Say in the chat what it reacted to', False, {})],
     'already': r"sets_against_actions|register_event\(\s*'action'\s*,\s*action_event"},
    # (his request 2026-12-02: "look at the old pld lua, it had auto tank and auto buff features, i want those features added to the doctor"
    #  + "add in a healer one too". The old one was Selindrile's PLD.lua: AutoTankMode (Flash, then the sub job's enmity moves) and
    #  AutoBuffMode (Crusade, Reprisal, Phalanx kept up, Majesty in fights).)
    {'key': 'autotank', 'title': 'Auto tank: keep the monster on you (Flash, Provoke...)', 'group': 'Fighting',
     'what': 'While you fight a monster, it uses the first thing on your list that is ready - Flash, then your sub job\'s enmity moves '
             '(Provoke; with /BLU the area-of-effect blue magic in turn - Sheep Song, Soporific, Geist Wall, Stinking Gas - then Jettatura, Blank Gaze; '
             'Stun...) - so the monster stays on you. Blue magic counts only when it is set. Things your job / sub job can\'t use are skipped. One at a time, '
             'never mid-action or while you run. A key (or //gs c gsd tank) turns it on / off.',
     # (the blue magic in the old file's order: Sheep Song, Soporific, Geist Wall, Stinking Gas (area of effect), then Jettatura, Blank Gaze)
     'opts': [('list', 'text', 'Use, in this order (comma separated)', 'Flash, Provoke, ' + BLU_HATE + ', Stun, Animated Flourish, Swordplay',
               {'job_default': {'RUN': 'Flash, Foil, Provoke, ' + BLU_HATE + ', Stun, Animated Flourish, Swordplay',
                                'NIN': 'Provoke, ' + BLU_HATE + ', Stun, Animated Flourish',
                                'WAR': 'Provoke, ' + BLU_HATE + ', Stun, Animated Flourish',
                                'BLU': BLU_HATE + ', Provoke, Stun, Animated Flourish'}}),
              ('range', 'int', 'Monster within (yalms)', 18, {'lo': 3, 'hi': 21, 'step': 1}),
              ('start', 'bool', 'On as soon as the file loads', False, {}),
              ('key', 'key', 'Key to turn it on / off', '(none)', {})],
     'jobs': {'PLD', 'RUN', 'NIN', 'WAR', 'DRK', 'BLU'}, 'already': r'AutoTankMode|check_flash'},
    {'key': 'autobuff', 'title': 'Auto buff: keep your own buffs up', 'group': 'Casting',
     'what': 'Casts the buffs on your list on yourself whenever one is not up (Crusade, Reprisal, Phalanx...), and job abilities like Majesty. '
             'Not in town, not while you are Invisible / Sneaked (unless fighting), never mid-action or while you run. Ones you can\'t use yet '
             'are skipped. A key (or //gs c gsd buff) turns it on / off.',
     'opts': [('list', 'text', 'Keep up (comma separated)', 'Phalanx, Aquaveil, Stoneskin',
               {'job_default': {'PLD': 'Majesty, Crusade, Reprisal, Phalanx, Enlight II', 'RUN': 'Crusade, Phalanx, Temper, Refresh, Regen IV, Aquaveil',
                                'RDM': 'Composure, Haste II, Refresh III, Phalanx, Temper II, Aquaveil, Stoneskin', 'WHM': 'Reraise IV, Protectra V, Shellra V, Auspice, Aquaveil',
                                'SCH': 'Reraise III, Protect V, Shell V, Aquaveil, Stoneskin', 'BLU': 'Erratic Flutter, Barrier Tusk, Occultation, Nat. Meditation',
                                'WAR': 'Berserk, Aggressor, Warcry', 'SAM': 'Hasso', 'DRK': 'Last Resort', 'GEO': 'Aquaveil, Stoneskin', 'BLM': 'Aquaveil, Stoneskin'}}),
              ('when', 'choice', 'When', 'Always', {'values': ['Always', 'While fighting', 'While engaged']}),
              ('start', 'bool', 'On as soon as the file loads', False, {}),
              ('key', 'key', 'Key to turn it on / off', '(none)', {})],
     'already': r'AutoBuffMode|buff_spell_lists'},
    {'key': 'autoheal', 'title': 'Auto healer: cure the party', 'group': 'Healing',
     'what': 'When someone in your party (or only you) is below the HP you set and in range, it cures them: the smallest cure that covers '
             'what they are missing (no Cure VI on a scratch), and a Curaga when several hurt people stand together. It heals first, '
             'before Auto tank and Auto buff. Never mid-action or while you run. A key (or //gs c gsd heal) turns it on / off.',
     'opts': [('hpp', 'int', 'Cure when HP is below (%)', 75, {'lo': 20, 'hi': 95, 'step': 5}),
              ('who', 'choice', 'Who', 'Party', {'values': ['Party', 'Party and alliance', 'Only me']}),
              ('cures', 'text', 'Cures (comma separated)', 'Cure VI, Cure V, Cure IV, Cure III, Cure II, Cure',
               {'job_default': {'BLU': 'Plenilune Embrace, Magic Fruit, Wild Carrot, Pollen', 'DNC': 'Curing Waltz V, Curing Waltz IV, Curing Waltz III, Curing Waltz II, Curing Waltz'}}),
              ('curagas', 'text', 'Party cures (comma separated)', 'Curaga V, Curaga IV, Curaga III, Curaga II, Curaga',
               {'job_default': {'BLU': 'White Wind, Healing Breeze', 'DNC': 'Divine Waltz II, Divine Waltz', 'RDM': '', 'PLD': '', 'RUN': ''}}),
              ('aoe', 'int', 'Party cure when this many are hurt (0 = never)', 3, {'lo': 0, 'hi': 6, 'step': 1}),
              ('start', 'bool', 'On as soon as the file loads', False, {}),
              ('key', 'key', 'Key to turn it on / off', '(none)', {})],
     'jobs': {'WHM', 'RDM', 'SCH', 'PLD', 'BLU', 'RUN', 'DNC'}, 'already': r'AutoCureMode|auto_heal'},
    # (his ask 2026-12-02: "now do the same for pup and its manuevers" + "also auto using assault and summon/deux"; from the old Selindrile
    #  PUP files: check_maneuver (defaultManeuvers for each kind of puppet), check_auto_pet (Activate, Deus Ex Automata, Deploy), check_repair)
    {'key': 'automaneuver', 'title': 'Puppetmaster: auto maneuvers', 'group': 'Fighting',
     'what': 'Keeps your three maneuvers up. Leave the list empty and it picks them by your puppet\'s head and frame, as your old file did '
             '(melee: Fire, Light, Water; ranged: Wind, Fire, Light; tank: Water, Fire, Light; magic: Ice, Ice, Dark; healer: Light, Dark, '
             'Water; nuker: Ice, Dark, Light). Or pick your own: up to 3, the same one more than once if you like (Fire, Fire, Light); '
             '"None" leaves that one out. One at a time, never mid-action. A key (or //gs c gsd '
             'maneuvers) turns it on / off.',
     'opts': [('man1', 'choice', 'Maneuver 1', 'By the puppet', {'values': MANEUVER_PICKS}),
              ('man2', 'choice', 'Maneuver 2', 'By the puppet', {'values': MANEUVER_PICKS}),
              ('man3', 'choice', 'Maneuver 3', 'By the puppet', {'values': MANEUVER_PICKS}),
              ('when', 'choice', 'When', 'While the puppet fights', {'values': ['While the puppet fights', 'Always (not in town)']}),
              ('start', 'bool', 'On as soon as the file loads', False, {}),
              ('key', 'key', 'Key to turn it on / off', '(none)', {})],
     'jobs': {'PUP'}, 'already': r'check_maneuver|AutoMan'},
    {'key': 'autopet', 'title': 'Puppetmaster: auto Activate / Deploy / Repair', 'group': 'Fighting',
     'what': 'No puppet out: Activate (or Deus Ex Automata when Activate is not ready). You fight and your puppet stands: Deploy on '
             'your target. Puppet HP low: Repair (with an Automaton Oil in your inventory). Not in town, never mid-action. A key (or '
             '//gs c gsd puppet) turns it on / off.',
     'opts': [('activate', 'bool', 'Activate when there is no puppet', True, {}),
              ('deus', 'bool', '...or Deus Ex Automata', True, {}),
              ('deploy', 'bool', 'Deploy when you fight', True, {}),
              ('repair', 'bool', 'Repair', True, {}),
              ('repair_hpp', 'int', "Repair when the puppet's HP is below (%)", 45, {'lo': 10, 'hi': 90, 'step': 5}),
              ('start', 'bool', 'On as soon as the file loads', False, {}),
              ('key', 'key', 'Key to turn it on / off', '(none)', {})],
     'jobs': {'PUP'}, 'already': r'check_auto_pet|AutoDeploy'},
    # (his request 2026-11-27 with three Bard guides: BG Wiki "Obamiwannabuffya" - Honor March "must be sung with Marsyas"; Aria of Passion
    #  can't be sung without Loughnashade (his own report 2026-11-24); Carnwenhan's song duration +50 % only counts while it's in your hand)
    {'key': 'songs', 'title': 'Bard: the right instrument for Honor March / Aria', 'group': 'Casting',
     'what': 'Honor March can only be sung with Marsyas and Aria of Passion with Loughnashade, from the moment the song starts: they go on '
             'when you start the song and stay on to the end, whatever your sets say. You can also have Carnwenhan (Lv.99+: song '
             'duration +50 %) put in your hand for buff songs. It is left out while you fight, while a sword or melee dagger '
             '(Naegling, Twashtar...) is in your hand, while you hold the TP below, while your weapons are locked, and for '
             'dummy songs. This feature only adds that one weapon: your own song and fast cast sets can still change your '
             'weapons, and that costs your TP. If you melee, also turn on the weapon lock (main, sub) or your file\'s own.',
     'catalog': {'honor': ['Marsyas'], 'aria': ['Loughnashade'], 'weapon': ['Carnwenhan']},
     'opts': [('honor', 'item', 'Honor March instrument', 'Marsyas', {'slot': 'range', 'pick': 'honor'}),
              ('aria', 'item', 'Aria of Passion instrument', 'Loughnashade', {'slot': 'range', 'pick': 'aria'}),
              ('weapon', 'item', 'Weapon for buff songs when not fighting (empty = none)', '', {'slot': 'main', 'pick': 'weapon'}),
              ('tp', 'int', 'Keep my weapon from this much TP', 1000, {'lo': 100, 'hi': 3000, 'step': 100}),
              ('dummy', 'text', 'Dummy songs: keep my weapon (comma separated)', 'Paeon', {})],
     'jobs': {'BRD'}, 'already': r'Honor March.*Marsyas|Marsyas.*Honor March'},
    {'key': 'box', 'title': 'Small window with the modes', 'group': 'Modes',
     'what': 'A small window that shows DT / Treasure Hunter / weapon lock / reraise as they change. Drag it where you '
             'want it; //gs c gsd box hides / shows it.',
     'opts': [('x', 'int', 'From the left (pixels)', 400, {'lo': 0, 'hi': 3800, 'step': 10}),
              ('y', 'int', 'From the top (pixels)', 300, {'lo': 0, 'hi': 2100, 'step': 10}),
              ('size', 'int', 'Text size', 10, {'lo': 8, 'hi': 16, 'step': 1}),
              ('key', 'key', 'Key to hide / show', '(none)', {})],
     'already': r'texts\.new'},
]
BY_KEY = {f['key']: f for f in FEATURES}
GROUPS = ['Safety', 'Healing', 'Fighting', 'Modes', 'Farming', 'Casting', 'Weapon skills', 'Comfort']
KEY_CMD = {'dt': 'dt', 'th': 'th', 'weapons': 'weapons', 'reraise': 'reraise', 'box': 'box', 'autotank': 'tank', 'autobuff': 'buff', 'autoheal': 'heal', 'automaneuver': 'maneuvers', 'autopet': 'puppet'}


def style_of(src):
    if re.search(r"include\(\s*['\"]Mote-Include", src, re.I):
        return 'Mote'
    if re.search(r"include\(\s*['\"]Sel-Include", src, re.I):
        return 'Selindrile'
    return 'plain'


# ------------------------------------------------------------------ his gear
def owned_items(items, bag_names, job=None):
    """[item dict] he owns that the job can wear (bag_names: {bag: {name: count}} from data/bags_<Name>.json)."""
    import checks
    seen, out = set(), []
    for bag, content in bag_names.items():
        if bag not in checks.EQUIP_BAGS:
            continue
        for name in content:
            for it in items.find(name)[:1]:
                if it['id'] in seen:
                    continue
                if job and job in checks.JOBS and it['jobs'] and not it['jobs'] & (1 << checks.JOBS[job]):
                    continue
                seen.add(it['id'])
                out.append(it)
    return out


def fits(it, slot):
    import checks
    return any(it['slots'] & (1 << b) for b in checks.SLOT_BITS.get(slot, []))


def choices(owned, slot, catalog=()):
    """Item names for a slot: the catalog's items he owns first (best first), then the rest A-Z."""
    names = [it['en'] for it in owned if fits(it, slot)]
    low = {n.lower(): n for n in names}
    first = [low[c.lower()] for c in catalog if c.lower() in low]
    return first + sorted(n for n in names if n not in first)


def _catalog(f, slot):
    cat = f.get('catalog', {})
    if slot in cat:
        return cat[slot]
    if slot in ('ring1', 'ring2'):
        return cat.get('ring', [])
    if slot in ('ear1', 'ear2'):
        return cat.get('ear', [])
    return []


def defaults(f, owned, set_paths, job=None):
    """The options a feature starts with: his best catalog items, the file's set that looks right. job: some options
    start differently for one job (extra 'job_default', e.g. a Bard's weapon lock is main, sub only)."""
    out = defaults_any(f, owned, set_paths)
    for k, typ, label, default, extra in f['opts']:
        if job and job in extra.get('job_default', {}):
            out[k] = extra['job_default'][job]
    return out


def defaults_any(f, owned, set_paths):
    out = {}
    for k, typ, label, default, extra in f['opts']:
        if typ == 'gear':
            g, used = {}, set()
            for slot in extra['slots']:
                for n in choices(owned, slot, _catalog(f, slot)):
                    if n.lower() in {c.lower() for c in _catalog(f, slot)} and n not in used:
                        g[slot] = n
                        used.add(n)
                        break
            out[k] = g
        elif typ == 'item':
            cat = f.get('catalog', {}).get(extra.get('pick'), [])
            c = [n for n in choices(owned, extra['slot'], cat) if n.lower() in {x.lower() for x in cat}]
            out[k] = c[0] if c else ''
        elif typ == 'set':
            out[k] = '' if extra.get('nodefault') else best_set([p for p in set_paths if f['key'] != 'react' or worn_when_hit(p)], extra.get('like', ''))
        elif typ == 'items':
            names = []
            for src in extra.get('from', []):
                if out.get(src):
                    names.append(out[src])
            for src in extra.get('from', []):
                names += [n for n in f.get('catalog', {}).get(src, []) if n not in names]
            out[k] = names + [n for n in extra.get('extra', []) if n not in names]
        else:
            out[k] = default
    return out


# sets.midcast["Elemental Magic"], sets.magicburst, sets.precast.WS, sets.StatusRemoval: never what to wear while a monster's move lands
_NOT_WHEN_HIT = re.compile(r'^sets\.(?:midcast|precast|ja|ws|weapons?|bluemagic)\b|burst|nuk|removal|enfeebl|enhanc|\bcur(?:e|sna)|song|spell|\bfc\b|casting', re.I)


def worn_when_hit(path):
    """A set that can be the answer to a monster's move (react): idle, defense, DT, resist sets - never one for casting or a weapon skill."""
    return not _NOT_WHEN_HIT.search(path or '')


def best_set(set_paths, like):
    """The file's set that fits a pattern best (shortest name first: sets.defense.PDT before sets.defense.PDT.Acc)."""
    if not like:
        return ''
    rx = re.compile(like, re.I)
    hits = [p for p in set_paths if rx.search(p.replace('sets.', '', 1))]
    hits.sort(key=lambda p: (p.count('.') + p.count('['), len(p)))
    return hits[0] if hits else ''


def suggest(job, src, set_paths, owned):
    """{feature key: reason} for the features that fit this job, file and gear. Not suggested: what the file seems to
    do already (see already())."""
    names = {it['en'].lower() for it in owned}
    has = lambda *ns: [n for n in ns if n.lower() in names]  # noqa: E731
    sty = style_of(src)
    out = {}
    d = has(*(BY_KEY['doom']['catalog']['neck'] + BY_KEY['doom']['catalog']['ring'] + BY_KEY['doom']['catalog']['waist']))
    if d:
        out['doom'] = 'you own ' + ', '.join(d[:3])
    if job in MELEE and has(*(BY_KEY['sleep']['catalog']['head'] + BY_KEY['sleep']['catalog']['neck'])):
        out['sleep'] = 'you own ' + ', '.join(has(*(BY_KEY['sleep']['catalog']['head'] + BY_KEY['sleep']['catalog']['neck']))[:2])
    if job in CASTERS:
        out['silence'] = f'{job} casts spells'
    if job in ('NIN', 'DNC') or re.search(r'Utsusemi|Spectral Jig|Stoneskin', src):
        out['cancel'] = 'your file uses ' + ', '.join(n for n in ('Utsusemi', 'Spectral Jig', 'Stoneskin') if n in src) \
            if re.search(r'Utsusemi|Spectral Jig|Stoneskin', src) else f'{job} uses Utsusemi / Spectral Jig'
    k = has(*[n for v in BY_KEY['kiting']['catalog'].values() for n in v])
    if k and sty == 'plain':
        out['kiting'] = 'you own ' + ', '.join(k[:2])
    if job in CASTERS and best_set(set_paths, IDLE_MP):
        out['refresh'] = 'your file has ' + best_set(set_paths, IDLE_MP)
    dt = best_set(set_paths, r'dt|pdt|defense')
    if dt and sty == 'plain':
        out['dt'] = 'your file has ' + dt + ' but no key for it'
    if dt and job in MELEE:
        out['lowhp'] = 'a safety net with ' + dt
    r = has(*[n for v in BY_KEY['reraise']['catalog'].values() for n in v])
    if r:
        out['reraise'] = 'you own ' + ', '.join(r[:2])
    melee_brd = job == 'BRD' and melee_bard(src, set_paths)
    if job in MELEE and job not in ('BRD', 'RDM'):
        out['weapons'] = f'{job} builds TP - a lock keeps it'
    elif melee_brd:
        out['weapons'] = 'your file fights (Savage Blade / melee weapons): a lock on main, sub keeps your TP while you sing'
    th_set = best_set(set_paths, r'treasure|\bth\b|\.TH')
    t = has(*[n for v in BY_KEY['th']['catalog'].values() for n in v])
    if job == 'THF' or th_set or t:
        out['th'] = ('your file has ' + th_set) if th_set else ('you own ' + ', '.join(t[:2])) if t else 'THF'
    o = has('Hachirin-no-Obi', "Orpheus's Sash")
    if o and job in NUKERS:
        out['obi'] = 'you own ' + ' and '.join(o)
    if has('Moonshade Earring') and job in MELEE and re.search(r'Moonshade', src):
        out['moonshade'] = 'your weapon skill sets use Moonshade Earring'
    rg = has(*[n for v in BY_KEY['rings']['catalog'].values() for n in v])
    if rg:
        out['rings'] = 'you own ' + ', '.join(rg[:3])
    if job in ('COR', 'RNG'):
        out['ammo'] = f'{job} shoots'
    cures = re.search(r'\bCure\b|Curaga|Curing Waltz', src)
    if cures and job in BY_KEY['cure_down']['jobs']:
        out['cure_down'] = 'your file has cures'
    if job == 'WHM':
        out['solace'] = 'WHM: Afflatus Solace'
    if sty == 'plain' and best_set(set_paths, r'cure|curaga|cursna') and not re.search(r'spell\.english.*Cure|Cure.*spell\.', src):
        out['healsets'] = 'your file has healing sets, but no rule for them'
    if cures and job in ('RDM', 'PLD', 'RUN', 'BLU', 'DRK', 'NIN'):
        out['keep_tp'] = f'{job} fights and cures'
    if job in MELEE and (job != 'BRD' or melee_brd):
        named = [p for p in set_paths if re.search(r'haste', p, re.I)]
        out['haste'] = f'your file has {len(named)} Haste sets: this says when they apply' if named else f'{job} fights: know when delay is capped'
    if job in MELEE and (job != 'BRD' or melee_brd):
        out['fights'] = "see your real damage beside wsdist's numbers"
    ult = [it['en'] for it in owned if fits(it, 'main') and rema.family(it['en']) not in (None, 'Aeonic')]
    if am_sets(set_paths):
        out['aftermath'] = f'your file has {len(am_sets(set_paths))} Aftermath sets'
    elif ult and job in MELEE:
        out['aftermath'] = 'you own ' + ', '.join(sorted(set(ult))[:3])
    return out


MELEE_BARD = r"Savage Blade|Naegling|Kaja Sword|Twashtar|Tauret|Rudra's Storm|Evisceration|Exenterator"


def melee_bard(src, set_paths):
    """A Bard file that fights: Savage Blade / dagger weapon skill sets, melee weapons, or dual wield engaged sets.
    (A pure singer's file gets no melee helpers.)"""
    if any(re.search(MELEE_BARD, p, re.I) for p in set_paths):
        return True
    if any(re.match(r'sets\.engaged\b', p, re.I) and re.search(r'\bDW\b|dual|DualWield', p, re.I) for p in set_paths):
        return True
    return bool(re.search(MELEE_BARD, src or ''))


def am_sets(set_paths):
    """The file's sets named for Aftermath (sets.engaged.Liberator.AM3, sets.engaged.AM)."""
    return [p for p in set_paths if re.match(r'sets\.(engaged|tp)\b', p, re.I) and re.search(r'\.AM\d?(\.|$)', p, re.I)]


def am_words(set_paths):
    """For the job page and the Aftermath feature."""
    found = am_sets(set_paths)
    if not found:
        return 'No sets named for Aftermath in this file yet.'
    modes = {'engaged', 'tp', 'sets', 'haste', 'acc', 'mid', 'pdt', 'dt', 'dw', 'sw'}
    weapons = sorted({w for p in found for w in fixer._path_parts(p) if w.lower() not in modes and not re.match(r'^AM\d?$', w, re.I)})
    return f"{len(found)} set{'s' if len(found) != 1 else ''} named for Aftermath in this file" + (f" ({', '.join(weapons)})" if weapons else '') + '.'


LOGIC = re.compile(r'\bif\b|equip\s*\(|==|~=|buffactive|send_command|windower\.|disable\s*\(|state\.|cancel', re.I)


def already(f, src):
    """A note when the file seems to do this already (then adding it may double up)."""
    rx = f.get('already')
    if not rx:
        return ''
    rxc = re.compile(rx, re.I)
    for n, l in enumerate(BLOCK_RE.sub('', src).splitlines(), 1):
        t = l.strip()
        # only the rules (if / equip / buffactive / commands), not an item named in a set
        if t.startswith('--') or not LOGIC.search(t):
            continue
        if rxc.search(t):
            return f'Your file may do this already (line {n}: "{t[:70]}")'
    return ''


# ------------------------------------------------------------------ the block in the file
def _lua(v, indent=1):
    pad = '    ' * indent
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return '"' + v.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    if isinstance(v, (list, tuple)):
        return '{' + ', '.join(_lua(x, indent + 1) for x in v) + '}'
    if isinstance(v, dict):
        if not v:
            return '{}'
        parts = []
        for k, x in v.items():
            key = k if re.match(r'^[A-Za-z_]\w*$', str(k)) else '[' + _lua(str(k)) + ']'
            parts.append(f'{key} = {_lua(x, indent + 1)}')
        one = '{' + ', '.join(parts) + '}'
        if len(one) < 100 or indent > 1:
            return one
        return '{\n' + ''.join(f'{pad}    {p},\n' for p in parts) + pad + '}'
    raise TypeError(type(v))


_LOCK_SLOTS = ('main', 'sub', 'range', 'ammo')


def slot_names(v):
    """['main', 'sub', 'range'] from "main, sub, range", from such a list, or from a list a save before 2.73 spoiled ("['main'", "'sub'", "'range']":
    GearSwap stops with an error on a slot name it doesn't know, so the lock did nothing)."""
    words = re.findall(r'[a-z]+', ' '.join(map(str, v)) if isinstance(v, (list, tuple)) else str(v or ''))
    return [s for s in _LOCK_SLOTS if s in words or (s == 'range' and 'ranged' in words)]


def clean(conf):
    """Only what the file needs: the ticked features with their options (numbers as numbers, keys -> binds)."""
    out, binds = {}, {}
    for key, opts in conf.items():
        f = BY_KEY.get(key)
        if not f or not opts.get('on'):
            continue
        c = {'on': True}
        for k, typ, label, default, extra in f['opts']:
            v = opts.get(k, default)
            if typ == 'key':
                b = bind_key(v) if v and not re.match(r'^[\^!@]?f\d+$', str(v)) else (v or '')
                if b and key in KEY_CMD:
                    binds[KEY_CMD[key]] = b
                continue
            if typ == 'gear':
                v = {s: n for s, n in (v or {}).items() if n and n != '(none)'}
            elif typ == 'int':
                v = int(v)
            elif typ == 'choice' and k in ('wait', 'min'):
                v = float(v) if '.' in str(v) else int(v)
            elif typ == 'choice' and k == 'slots':
                v = slot_names(v) or slot_names(default)
            elif typ == 'items':
                v = [n.strip() for n in (v.split(',') if isinstance(v, str) else v) if n and n.strip()]
            elif typ in ('item', 'set', 'text'):
                v = '' if v in (None, '(none)') else str(v)
            c[k] = v
        out[key] = c
    if binds:
        out['binds'] = binds
    return out


def render(conf):
    c = clean(conf)
    order = [f['key'] for f in FEATURES if f['key'] in c] + (['binds'] if 'binds' in c else [])
    lines = [START, '-- What they do, and the commands: //gs c gsd help', 'gsd_features = {']
    for k in order:
        lines.append(f'    {k} = {_lua(c[k], 2)},')
    lines += ['}', "include('" + ENGINE_NAME + "')", END]
    return '\n'.join(lines) + '\n'


def strip(src):
    return BLOCK_RE.sub('\n', src).rstrip() + '\n'


def _to_py(t):
    if lupa.lua_type(t) != 'table' and (LUA51 is None or LUA51.lua_type(t) != 'table'):
        return t
    keys = list(t.keys())
    if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
        return [_to_py(t[i]) for i in range(1, len(keys) + 1)]
    return {str(k): _to_py(v) for k, v in t.items()}


def read(path):
    """{feature key: options (with on=True), 'binds': {...}} from the file's block; {} when it has none."""
    try:
        src = open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return {}
    conf = _read_raw(src)
    if isinstance(conf.get('weapons'), dict) and 'slots' in conf['weapons']:
        conf['weapons']['slots'] = slot_names(conf['weapons']['slots'])
    if isinstance(conf.get('react'), dict):                 # (a save before 2.73 could put sets.magicburst or sets.midcast[...] there by itself)
        for k in REACT_SETS:
            if conf['react'].get(k) and not worn_when_hit(conf['react'][k]):
                conf['react'][k] = ''
    return conf


REACT_SETS = ('set', 'physical', 'magic', 'hybrid', 'status', 'element')


def saved_faults(src, set_paths):
    """What an older save left wrong in the file's features block, for the check-up (he asked 2026-12-29: "wont the gearswap doctor do that? when i
    open it?"): [{'item', 'fix', 'detail', 'edit': ('feature', feature, option, what to write)}]."""
    conf, out = _read_raw(src), []
    react = conf.get('react')
    if isinstance(react, dict) and react.get('on'):
        main = react.get('set') or ''
        labels = {o[0]: o[2] for o in BY_KEY['react']['opts']}
        ok = [p for p in set_paths if worn_when_hit(p)]
        if not main or not worn_when_hit(main):
            main = best_set(ok, r'dt|pdt|defense|damage')
        for k in REACT_SETS:
            bad = react.get(k)
            if bad and not worn_when_hit(bad):
                put = main if k == 'set' else ''            # (a kind of move with no set of its own wears the "any move" set)
                out.append({'item': 'React: ' + labels[k], 'fix': main or 'nothing',
                            'detail': f'puts on {bad}, a set for casting or a weapon skill, while the monster\'s move lands', 'edit': ('feature', 'react', k, put)})
    lock = conf.get('weapons')
    if isinstance(lock, dict) and lock.get('on') and 'slots' in lock:
        had = lock['slots'] if isinstance(lock['slots'], list) else [lock['slots']]
        good = slot_names(had) or ['main', 'sub', 'range']
        if any(str(s) not in _LOCK_SLOTS and str(s) != 'ranged' for s in had):
            out.append({'item': 'Weapon lock', 'fix': ', '.join(good), 'detail': 'its slot names are written wrong, so GearSwap stops with an error and nothing is locked',
                        'edit': ('feature', 'weapons', 'slots', good)})
    return out


def option_title(feature, option):
    return next((o[2] for o in BY_KEY[feature]['opts'] if o[0] == option), option)


def value_text(v):
    return ', '.join(v) if isinstance(v, (list, tuple)) else v or 'your set for any move'


def edit_text(e):
    """A ('feature', feature, option, value) change as words, for the lists he sees."""
    return f"{BY_KEY[e[1]]['title']}: {option_title(e[1], e[2])} -> {value_text(e[3])}"


def set_option(src, feature, option, value):
    """The file's text with one option of one feature changed inside the block; nothing else is touched. fixer.EditError when it isn't there."""
    m = BLOCK_RE.search(src)
    line = re.search(r'^[ \t]*' + re.escape(feature) + r' = \{.*$', m.group(0), re.M) if m else None
    hit = re.search(r'(?<![A-Za-z0-9_])' + re.escape(option) + r' = ("(?:[^"\\]|\\.)*"|\{[^{}]*\})', line.group(0)) if line else None
    if not hit:
        raise fixer.EditError(f'{feature}: {option} is not in this file\'s features any more')
    at = m.start() + line.start()
    return src[:at + hit.start(1)] + _lua(value) + src[at + hit.end(1):]


def _read_raw(src):
    """The block's options as they are written."""
    m = BLOCK_RE.search(src)
    if not m:
        return {}
    body = m.group(0)
    body = re.sub(r"include\(\s*['\"]gsd-features(\.lua)?['\"]\s*\)", '', body)
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    try:
        t = L.execute('local gsd_features\n' + body.replace('gsd_features = {', 'gsd_features = {', 1) + '\nreturn gsd_features')
    except lupa.LuaError:
        return {}
    conf = _to_py(t) if t is not None else {}
    binds = conf.get('binds', {}) or {}
    for key, cmd in KEY_CMD.items():
        if key in conf and isinstance(conf[key], dict):
            conf[key]['key'] = key_label(binds.get(cmd, ''))
    return conf


def install_engine(gs_data=None):
    """Copy the shared code into GearSwap's data folder (only when it's missing or older)."""
    gs_data = gs_data or paths.gs_data()
    dst = os.path.join(gs_data, ENGINE_NAME)
    src = engine_source()
    try:
        cur = open(dst, encoding='utf-8').read()
    except OSError:
        cur = None
    if cur != src and (cur is None or engine_version(cur) <= engine_version(src)):
        open(dst, 'w', encoding='utf-8', newline='\n').write(src)
    return dst


def uses_engine(gs_data):
    """GearSwap files in that folder that include gsd-features.lua."""
    out = []
    try:
        names = os.listdir(gs_data)
    except OSError:
        return out
    for n in names:
        if n.lower().endswith('.lua') and n.lower() != ENGINE_NAME:
            try:
                with open(os.path.join(gs_data, n), encoding='utf-8', errors='replace') as f:
                    if re.search(r"include\(\s*['\"]gsd-features", f.read()):
                        out.append(n)
            except OSError:
                pass
    return sorted(out)


def ensure_engine(gs_data=None):
    """After an update of the Doctor (his request 2026-12-03): when files use the features, the shared code in GearSwap's data folder is
    brought up to the Doctor's own (never over a newer one). Returns (files using it, updated?)."""
    gs_data = gs_data or paths.gs_data()
    users = uses_engine(gs_data)
    if not users:
        return users, False
    dst = os.path.join(gs_data, ENGINE_NAME)
    try:
        before = open(dst, encoding='utf-8').read()
    except OSError:
        before = None
    install_engine(gs_data)
    try:
        after = open(dst, encoding='utf-8').read()
    except OSError:
        after = None
    return users, after != before


def apply(path, conf, gs_data=None):
    """Write the features block into the file (an empty conf takes it out). Backup first; the result must still load
    and the features must run in the stand-in GearSwap, or nothing is written. Returns (backup, what changed)."""
    raw = open(path, 'rb').read()
    crlf = bytes([13, 10]) in raw
    src = open(path, encoding='utf-8', errors='replace').read().replace('\r\n', '\n')
    c = clean(conf)
    new = strip(src)
    if any(k != 'binds' for k in c):
        new = new + '\n' + render(conf)
    if new == src:
        return None, []
    before = gs_loader.load(path)
    tmp = path + '.doctor-check.lua'
    open(tmp, 'w', encoding='utf-8').write(new)
    try:
        after = gs_loader.load(tmp)
    finally:
        os.remove(tmp)
    if after.error and not before.error:
        raise fixer.EditError("the changed file wouldn't load (" + after.error + ') - nothing was changed')
    if len(after.broken) > len(before.broken):
        raise fixer.EditError('the change would break a set - nothing was changed')
    if any(k != 'binds' for k in c):
        errs = simulate_src(new, os.path.basename(path), engine_source())
        if errs:
            raise fixer.EditError('the features failed a test run (' + errs[0] + ') - nothing was changed')
        install_engine(gs_data or os.path.dirname(path))     # (GearSwap looks for includes next to the job file too)
    names = [BY_KEY[k]['title'] for k in c if k in BY_KEY]
    bk = fixer.backup(path, 'Features: ' + (', '.join(names) if names else 'removed'))
    fixer.write_safely(path, new, '\r\n' if crlf else '\n')
    return bk, names


def remove(path):
    return apply(path, {})


# ------------------------------------------------------------------ a stand-in GearSwap, to test the features
SIM = r'''
local ANY
local anymt = {}
anymt.__index = function(t, k) return ANY end
anymt.__newindex = function(t, k, v) end
anymt.__call = function(...) return ANY end
anymt.__concat = function(a, b) return '' end
anymt.__add = function() return 0 end anymt.__sub = anymt.__add anymt.__mul = anymt.__add anymt.__div = anymt.__add
anymt.__unm = function() return 0 end anymt.__len = function() return 0 end
anymt.__lt = function() return false end anymt.__le = anymt.__lt
anymt.__eq = function() return false end
anymt.__tostring = function() return '' end
ANY = setmetatable({}, anymt)

local SLOT = { main='main', sub='sub', range='range', ranged='range', ammo='ammo', head='head', neck='neck', ear1='left_ear',
  left_ear='left_ear', lear='left_ear', ear2='right_ear', right_ear='right_ear', rear='right_ear', body='body', hands='hands',
  ring1='left_ring', left_ring='left_ring', lring='left_ring', ring2='right_ring', right_ring='right_ring', rring='right_ring',
  back='back', waist='waist', legs='legs', feet='feet' }

local function ci(t)   -- GearSwap's tables ignore upper / lower case
  local d = {}
  for k, v in pairs(t or {}) do d[tostring(k):lower()] = v end
  return setmetatable({}, { __index = function(_, k) return d[tostring(k):lower()] end,
                            __newindex = function(_, k, v) d[tostring(k):lower()] = v end })
end

function SIM_NEW(src, name, engine)
  local S = { equip = {}, disabled = {}, cmds = {}, chat = {}, events = {}, cancel = false, errors = {} }
  local e = {}
  for _, k in ipairs({ 'string', 'table', 'math', 'pairs', 'ipairs', 'type', 'tostring', 'tonumber', 'select', 'next',
                       'pcall', 'error', 'assert', 'unpack', 'rawget', 'rawset', 'setmetatable', 'getmetatable', 'os' }) do
    e[k] = _G[k]
  end
  e.unpack = e.unpack or table.unpack
  e.sets = {}
  local function merge(out, t)
    for k, v in pairs(t) do
      local s = type(k) == 'string' and SLOT[k:lower()]
      if s then
        if S.disabled[s] then else out[s] = v end
      end
    end
  end
  e.equip = function(...) for i = 1, select('#', ...) do local t = select(i, ...) if type(t) == 'table' then merge(S.equip, t) end end end
  e.set_combine = function(...) local o = {} for i = 1, select('#', ...) do local t = select(i, ...)
      if type(t) == 'table' then for k, v in pairs(t) do o[(type(k) == 'string' and SLOT[k:lower()]) or k] = v end end end return o end
  e.disable = function(...) for _, s in ipairs({...}) do S.disabled[SLOT[s] or s] = true end end
  e.enable = function(...) for _, s in ipairs({...}) do S.disabled[SLOT[s] or s] = nil end end
  e.send_command = function(c) S.cmds[#S.cmds + 1] = c end
  e.add_to_chat = function(_, m) S.chat[#S.chat + 1] = m end
  e.cancel_spell = function() S.cancel = true end
  e.midaction = function() return false end
  e.S = function(t) local s = {} for _, v in ipairs(t or {}) do s[v] = true end return s end
  e.T = function(t) return t or {} end
  e.L = e.T
  e.texts = { new = function(txt, settings)
      local b = { shown = false, txt = txt or '' }
      function b:text(t) self.txt = t end
      function b:show() self.shown = true end
      function b:hide() self.shown = false end
      function b:destroy() self.gone = true end
      S.box = b
      return b
    end }
  e.player = { status = 'Idle', tp = 1000, name = 'Tester', main_job = 'WAR', sub_job = 'NIN', equipment = ci({}) }
  e.buffactive = ci({})
  e.world = { weather_element = 'None', day_element = 'Light', weather_intensity = 1 }
  S.me = { id = 1, x = 0, y = 0, status = 0, vitals = { hpp = 100, mpp = 100 }, buffs = {} }
  S.eq, S.bag, S.desc, S.ritems, S.augs = {}, {}, {}, {}, {}
  S.recasts = {}
  S.mobs = {}
  e.windower = setmetatable({
    ffxi = { get_player = function() return { id = S.me.id, status = S.me.status, vitals = S.me.vitals, buffs = S.me.buffs } end,
             get_items = function(a, b) if a == 'equipment' then return S.eq end return S.bag[b] end,
             get_mob_by_target = function(t) if t == 'me' then return S.me end return S.mobs[t] end,
             get_mob_by_id = function(id) return S.mobs[id] end,
             get_spell_recasts = function() return S.recasts end, get_ability_recasts = function() return S.recasts end },
    raw_register_event = function(n, f) S.events[n] = f return 1 end,
    register_event = function(n, f) S.events[n] = f return 1 end,
  }, anymt)
  e.include = function(n)
    if tostring(n):lower():gsub('%.lua$', '') == 'gsd-features' then
      local f, err = loadstring(engine, '=gsd-features.lua')
      if not f then error(err) end
      setfenv(f, e)
      return f()
    end
    return true
  end
  e.require = function() return ANY end
  S.written = {}
  e.lua_base_path = 'sim/'
  e.gearswap = { equip_list = S.equip, res = { item_descriptions = S.desc, items = S.ritems, weapon_skills = { [1] = { en = 'Savage Blade' } } },
                 io = { open = function(p, mode) S.written_path = p return { write = function(_, ...) for _, x in ipairs({...}) do S.written[#S.written + 1] = tostring(x) end end, close = function() end } end },
                 extdata = { decode = function(it) return { augments = S.augs[it.id] } end } }
  setmetatable(e, { __index = function(t, k) return ANY end })
  e._G = e
  S.env = e
  local f, err = loadstring(src, '=' .. name)
  if not f then return nil, err end
  setfenv(f, e)
  local ok, err2 = pcall(f)
  if not ok then return nil, err2 end
  return S, false
end

function SIM_CALL(S, fn, ...)
  for k in pairs(S.equip) do S.equip[k] = nil end
  S.cancel = false
  local f = rawget(S.env, fn)
  if type(f) ~= 'function' then return false, 'no ' .. fn end
  local ok, e = pcall(f, ...)
  return ok, e or false
end

function SIM_TICK(S)
  local f = S.events.prerender
  if f then
    S.env.gsd.t = -1
    local ok, e = pcall(f)
    return ok, e or false
  end
  return true, false
end
'''


def sim_runtime():
    L = (LUA51 or lupa).LuaRuntime(unpack_returned_tuples=True)
    L.execute(SIM)
    return L


def simulate_src(src, name, engine):
    """Run the file with its features in the stand-in GearSwap: get_sets, then every event once. Errors that come from
    the features' code (gsd-features.lua) are returned - the file's own code isn't judged here (the stand-in can't
    play the game)."""
    L = sim_runtime()
    S, err = L.globals().SIM_NEW(src, name, engine)
    if S is None:
        return [f'the file: {err}'] if 'gsd-features' in str(err) else []
    out = []

    def run(fn, *args):
        ok, e = L.globals().SIM_CALL(S, fn, *args)
        if not ok and 'gsd-features' in str(e):
            out.append(f'{fn}: {e}')

    run('get_sets')
    spell = lambda **kw: L.table_from(kw)  # noqa: E731
    tgt = L.table_from({'type': 'MONSTER', 'id': 5, 'distance': 3, 'spawn_type': 16, 'name': 'Mob'})
    ws = spell(english='Savage Blade', type='WeaponSkill', action_type='Ability', element='Light', target=tgt)
    nuke = spell(english='Fire VI', type='BlackMagic', action_type='Magic', skill='Elemental Magic', element='Fire', target=tgt)
    cure = spell(english='Cure V', type='WhiteMagic', action_type='Magic', skill='Healing Magic', element='Light', mp_cost=135, recast_id=5,
                 target=L.table_from({'type': 'SELF', 'raw': '<me>', 'name': 'Tester', 'id': 1}))
    wz = spell(english='Curing Waltz III', type='Waltz', action_type='Ability', tp_cost=500, recast_id=217, target=tgt)
    for sp in (ws, nuke, cure, wz):
        run('precast', sp)
        run('midcast', sp)
        run('aftercast', sp)
    run('status_change', 'Engaged', 'Idle')
    run('buff_change', 'Doom', True)
    run('buff_change', 'Doom', False)
    run('buff_change', 'Aftermath: Lv.3', True)
    run('buff_change', 'Aftermath: Lv.3', False)
    for c in ('gsd help', 'gsd dt', 'gsd th', 'gsd weapons', 'gsd reraise', 'gsd refresh', 'gsd box', 'gsd warp', 'gsd unlock', 'gsd haste', 'gsd acc', 'gsd warn', 'gsd macro', 'gsd si'):
        run('self_command', c)
    ok, e = L.globals().SIM_TICK(S)
    if not ok and 'gsd-features' in str(e):
        out.append(f'prerender: {e}')
    run('file_unload')
    return out


def simulate(path, conf):
    src = strip(open(path, encoding='utf-8', errors='replace').read().replace('\r\n', '\n')) + '\n' + render(conf)
    return simulate_src(src, os.path.basename(path), engine_source())


# what a ticked feature must have to do anything
NEEDS = {'doom': ('gear',), 'sleep': ('gear',), 'kiting': ('gear', 'set'), 'refresh': ('set', 'gear'), 'dt': ('set',),
         'lowhp': ('set',), 'reraise': ('gear',), 'th': ('set', 'gear'), 'obi': ('obi', 'orpheus'),
         'moonshade': ('instead',), 'rings': ('warp', 'dim', 'xp', 'cp', 'lock')}
COMMANDS = {'dt': ['//gs c gsd dt'], 'th': ['//gs c gsd th', '//gs c gsd th off / tag / always'],
            'weapons': ['//gs c gsd weapons'], 'reraise': ['//gs c gsd reraise'],
            'rings': ['//gs c gsd warp', '//gs c gsd dim', '//gs c gsd xp', '//gs c gsd cp', '//gs c gsd unlock'],
            'box': ['//gs c gsd box'], 'haste': ['//gs c gsd haste'], 'acc': ['//gs c gsd acc'], 'warn': ['//gs c gsd warn'], 'macro': ['//gs c gsd macro'], 'accession': ['//gs c gsd sneak', '//gs c gsd invis', '//gs c gsd deo', '//gs c gsd si']}


def missing(conf):
    """Titles of ticked features that have nothing picked yet (no gear / set / item), so they would do nothing."""
    out = []
    for key, need in NEEDS.items():
        o = conf.get(key) or {}
        if not o.get('on'):
            continue
        ok = False
        for k in need:
            v = o.get(k)
            if isinstance(v, dict):
                ok = ok or any(x and x != '(none)' for x in v.values())
            elif isinstance(v, (list, tuple)):
                ok = ok or any(v)
            else:
                ok = ok or bool(v and v != '(none)' and str(v).strip())
        if not ok:
            out.append(BY_KEY[key]['title'])
    return out
