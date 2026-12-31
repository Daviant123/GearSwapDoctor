"""
GearSwap Doctor - its own application (his request 2026-10-23: "make gearswap doctor its own application with a full gui
similiar to wsdist"). Laid out like wsdist (Kastra's damage simulator): the Windows look, tabs across the top, gear shown
in the game's equipment grid (main / sub / range / ammo, head / neck / ears, body / hands / rings, back / waist / legs /
feet), numbers in a fixed-width font.

Tabs
  Add features GearSwap features to add to a file (Doom gear, Obi, Treasure Hunter, DT key, movement speed ...), with
               their options; suggested ones for the job and the gear owned; written into the file with a click
  Healing      every healing set of a file (cure, Curaga, fast cast, Cursna, Regen, Waltz, being cured): what it heals now, what
               is wasted over a cap, and the best set from your gear with the enmity / damage taken it must have
  Nuking       every nuke set of a file (Elemental Magic, magic burst, helix, BLU magical spells): the damage of a cast now,
               magic burst damage over / under its 40 % cap, the whole helix; the best set from your gear
  Overview     each GearSwap file of the character: loads?, sets, problems, wsdist upgrades; Check now; wsdist version
  Problems     what's wrong (broken / misspelled / wrong slot / wrong job / not owned / in storage), filter by kind
  Upgrades     wsdist's better weapon skill sets, your set and the better one side by side in the equipment grid
  Sets         every set in every file, in the equipment grid, its problems marked
  Build a set  one weapon skill or TP set: the weapon (main / sub) and the damage taken, physical and magic damage
               taken it must have; wsdist builds the best set from your gear that has them - put it in the set or
               save it as a new set. The numbers are remembered per set and the check-ups use them
  My gear      what the character owns (Steward's saved copy), by bag, with a search
  Backups      every backup GearSwap Doctor made; put one back
  Settings     characters, sub job per job, TP and enemy for the check-ups, the daily check
Nothing in a GearSwap file changes without a click; each change is backed up first and refused if the file would break.
"""
import glob
import json
import re
import os
import shutil
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths    # noqa: E402
import pld      # noqa: E402
import job_sets  # noqa: E402
import gear_opt  # noqa: E402
import shop  # noqa: E402
import cleanup  # noqa: E402
import gsd_enemies  # noqa: E402
import job_guides  # noqa: E402
import ws_all   # noqa: E402
import next_up  # noqa: E402
import pup      # noqa: E402
import real     # noqa: E402
import real_fights  # noqa: E402
import rema     # noqa: E402
import checks   # noqa: E402
import doctor   # noqa: E402
import features  # noqa: E402
import fixer    # noqa: E402
import gs_loader  # noqa: E402
import gs_create  # noqa: E402
import healing  # noqa: E402
import nuke  # noqa: E402
import magic  # noqa: E402
import progression  # noqa: E402
import idle     # noqa: E402
import job_rules  # noqa: E402
import twice      # noqa: E402
import run_checks  # noqa: E402,F401  (a Rune Fencer's sets; doctor.py uses it - imported here so the exe build takes it)
import set_name  # noqa: E402
import set_paste  # noqa: E402
import weapons_add  # noqa: E402
import subjobs  # noqa: E402
import sets_add  # noqa: E402
import sets_all  # noqa: E402
import updater  # noqa: E402
import app_update  # noqa: E402
import gsd_convert  # noqa: E402
import gsd_library  # noqa: E402
import content_targets  # noqa: E402
import wsdist_runner as W  # noqa: E402

MEVA_TIP = ('Magic Evasion from your gear (your job\'s own base comes on top in game). It resists status effects - petrify, terror, '
            'charm, sleep, amnesia - and lowers magic damage landing; damage taken does neither. No agreed cap. Pick the content below for a suggestion.')
TARGET_TOP = {'dt': 50, 'pdt': 50, 'mdt': 50, 'sird': 102, 'meva': 1500, 'subtle': 75, 'acc': 2500, 'th': 8, 'macc': 2000}
NO_PCT = ('meva', 'acc', 'th', 'macc')
VERSION = '2.80.1'
SETTINGS = paths.SETTINGS
ICONS = os.path.join(paths.WSDIST, 'icons32')
HOME = 'https://github.com/Daviant123/GearSwapDoctor'
KIND_TEXT = {'broken': 'Broken', 'unknown': 'Misspelled', 'slot': 'Wrong slot', 'job': 'Wrong job',
             'missing': 'Not owned', 'stored': 'In storage', 'ammo': 'Takes your gun / instrument off', 'setname': 'Set never used', 'noset': 'Set missing',
             'filename': 'File never loads', 'bellammo': 'Ammo takes the handbell off', 'nomodeset': 'Mode has no set', 'twice': 'Worn twice', 'runset': 'Rune Fencer set',
             'augment': 'Augments differ', 'feature': 'Feature set wrong'}
KIND_COLOR = {'broken': '#f4b4b4', 'unknown': '#f4b4b4', 'slot': '#f7d79a', 'job': '#f7d79a', 'missing': '#d9d9f7',
              'stored': '#d9e9f7', 'ammo': '#f4b4b4', 'setname': '#f4b4b4', 'noset': '#f7d79a', 'filename': '#f7d79a',
              'bellammo': '#f4b4b4', 'nomodeset': '#f7d79a', 'twice': '#f7d79a', 'runset': '#f7d79a', 'augment': '#f7d79a', 'feature': '#f4b4b4'}
GRID = [['main', 'sub', 'range', 'ammo'], ['head', 'neck', 'ear1', 'ear2'], ['body', 'hands', 'ring1', 'ring2'],
        ['back', 'waist', 'legs', 'feet']]
SLOT_TEXT = {'main': 'Main', 'sub': 'Sub', 'range': 'Range', 'ammo': 'Ammo', 'head': 'Head', 'neck': 'Neck', 'ear1': 'Ear 1',
             'ear2': 'Ear 2', 'body': 'Body', 'hands': 'Hands', 'ring1': 'Ring 1', 'ring2': 'Ring 2', 'back': 'Back',
             'waist': 'Waist', 'legs': 'Legs', 'feet': 'Feet'}
JOBS = ['WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG', 'SMN', 'BLU',
        'COR', 'PUP', 'DNC', 'SCH', 'GEO', 'RUN']
# The sub job used when none is saved for a job (WAR for the others). A melee Bard dual wields on /NIN (BG Wiki Community Bard Guide:
# /WAR "Don't bother"), so her DW TP sets are checked and Savage Blade isn't judged single-wield.
DEFAULT_SUB = {'BRD': 'NIN'}
BRD_SUB_HINT = ("Bard: /NIN is the melee (Savage Blade) sub job - it dual wields, so the DW TP sets are checked. "
                "With /WAR the DW sets are skipped and Savage Blade is judged with no off hand weapon.")
_BIND_RX = re.compile(r"""bind\s+([\^!@#~]*)([^\s'"]+)\s+gs\s+c\s+toggle\s+(MeleeMode|WeaponLock)\b""", re.I)
_BIND_MOD = {'^': 'Ctrl+', '!': 'Alt+', '@': 'Win+', '#': 'Apps+', '~': 'Shift+'}


def lock_toggles(path):
    """The keys a GearSwap file binds to its own melee mode / weapon lock: ['Alt+M (//gs c toggle MeleeMode)', ...]."""
    try:
        src = open(path, encoding='utf-8', errors='replace').read()
    except (OSError, TypeError):
        return []
    out = []
    for mods, key, mode in _BIND_RX.findall(src):
        t = ''.join(_BIND_MOD.get(c, '') for c in mods) + key.upper() + f' (//gs c toggle {mode})'
        if t not in out:
            out.append(t)
    # MeleeMode first: it is the Bard's fight switch (it locks main and sub)
    return sorted(out, key=lambda t: 'MeleeMode' not in t)


def melee_notes(f):
    """A checked Bard file's melee warnings (doctor's entry['melee']) as rows for the window: [(set, level, what, todo)].
    An empty engaged set the file's own code picks is a problem already (kind 'broken'), so it isn't listed twice."""
    rows = []
    keys = None
    for w in f.get('melee') or ():
        if w.get('picked'):
            continue
        todo = w.get('detail', '')
        if 'weapon lock' in todo or 'melee mode' in todo:
            keys = lock_toggles(f.get('path')) if keys is None else keys
            if keys:
                todo += ' In this file: ' + ', '.join(keys) + '.'
        sets = w.get('sets') or []
        rows.append((w.get('title', ''), 'should', 'Costs TP' if 'TP' in todo else 'Melee Bard', todo, sets))
    return rows


OFF, ON = '☐', '☑'
PICK_ONE = '(pick one)'
TP_HELP = ('The TP your weapon skill sets are judged at. Used at 1000 TP, a weapon skill really goes off at about 1,250 on average: the '
           'last attack round before it brings more TP than needed. New settings start at "Weapon skill at" + 250. Press Save to keep it.')
# New settings judge TP sets by damage a second with the weapon skills in it (math audit #5, 2026-12-19): with the whole cycle counted
# (#11), his BLU sets built that way beat the ones built for time to a weapon skill in wsdist's own fight simulation (Naegling / Almace,
# Savage Blade: +2.9 % with party buffs, +6.2 % with none). What he saved stays as he saved it.
TP_METRIC_DEFAULT = 'dps'
TP_METRIC_TEXT = {'time': 'time to a weapon skill', 'damage': 'damage per attack round', 'dps': 'damage a second, with weapon skills'}
WPN_AUTO = '(as in the file)'

# How much each kind matters, and what it means / what to do, in plain words (his request 2026-10-30: "gearswap doctor
# gui is not very user friendly and hard to understand. add in more things to help the user make decisions")
KIND_LEVEL = {'broken': 'must', 'unknown': 'must', 'slot': 'should', 'job': 'should', 'stored': 'should', 'missing': 'info', 'ammo': 'must', 'setname': 'must', 'noset': 'should', 'filename': 'should',
              'bellammo': 'must', 'nomodeset': 'should', 'twice': 'should', 'augment': 'should', 'feature': 'must', 'runset': 'should'}
LEVEL_TEXT = {'must': 'Must fix', 'should': 'Should fix', 'info': 'Just so you know'}
LEVEL_COLOR = {'must': '#d9534f', 'should': '#e0a030', 'info': '#9a9a9a', 'good': '#4caf50'}
LEVEL_RANK = {'must': 0, 'should': 1, 'info': 2}
KIND_HELP = {
    # (2026-12-31, from run_checks.py: a Rune Fencer's sets, from the guides in reports\Rune Fencer play for Vanguard.md)
    'runset': ("A Rune Fencer set that falls short of what the guides ask: the ward set's damage taken, interruption, Fast Cast, enmity, "
               "HP that drops when a set goes on, the piece that boosts an ability, or a piece that does nothing where it is.",
               'Build a set can fill the set from your gear; nothing is changed until you click.'),
    'twice': ("The set names the same ring, earring or weapon in both slots, but you have one to wear. The game puts it in one slot, and the "
              "other keeps whatever was there before, so the set is a piece short.",
              "The fix puts in what your closest set wears there (a backup is made first). No fix shown: pick another piece with Build a set."),
    # (2026-12-24, from mode_checks.py: a GEO handbell set that names ammo, and a mode the file offers with no set behind it)
    'bellammo': ("A handbell (Dunna, Nepote Bell ...) sits in the range slot, and the game can't wear it with ammo. A bell set that names "
                 "ammo, or names none while your idle set wears some, loses the bell, so your luopan and Geo- spells miss its Geomancy +.",
                 'Fix puts ammo="empty" in that set (a backup is made first).'),
    'nomodeset': ("Your file offers this mode, but no set is behind it, so pressing it (or Auto picking it, e.g. DT when you're hit) "
                  "changes nothing. Pet jobs also need the pet-out set (sets.idle.DT.Pet, or .Avatar for a Summoner).",
                  'Make the set the problem names; Build a set can fill it from your gear.'),
    'filename': ("GearSwap only loads a file named <Name>_<JOB>.lua (like MyAlt_COR.lua). A file with any other name (a \"- Copy\", "
                 "extra letters) is never loaded, so nothing in it reaches the game.",
                 "Rename the file in the GearSwap data folder (or delete the spare copy). The Doctor doesn't rename files for you."),
    'setname': ("GearSwap finds a weapon skill, ability or spell set only by its exact name (sets.precast.WS[\"Savage Blade\"]). A name run "
                "together or misspelled (SavageBlade, Weapn Bash) is never used: the general set goes on instead.",
                'Tick it and click Apply ticked: the set gets its real name, everywhere the file names it (a backup is made first).'),
    'ammo': ("A COR or RNG with ammo that isn't a bullet or arrow loses the gun or bow every time that set goes on.",
             'Ammo that is not a bullet or arrow: your gun comes off when this set goes on. Tick it to put a bullet back.'),
    'ammo_brd': ("A Bard's instrument is in the range slot: any ammo takes it off when that set goes on, so songs lose it (Honor March and "
                 "Aria of Passion can't even be sung). The Doctor never puts ammo in a Bard's set.",
                 'Ammo in a Bard set: your instrument comes off. Tick it to take the ammo off (ammo="empty").'),
    'noset': ("A job that nukes (BLM, GEO, SCH, RDM) has no Elemental Magic set, so its nukes go off in the Fast Cast gear that "
              "starts the cast - far weaker.",
              "Make a nuke set (INT, Magic Attack Bonus, Magic Accuracy). Build a set can fill one from your own gear."),
    'broken': ("This set or file doesn't work. GearSwap stops reading the file there, or the set is used before it's made, "
               "so the gear in it is never worn.",
               "Open the file at the line shown in Details (or ask for help with it). This one can't be fixed with a click."),
    'unknown': ("The item name isn't a real item - a typo or an old name. GearSwap skips it, so that slot stays empty when "
                "the set is used.",
                "Tick it and click Apply ticked: the name is changed to the closest real item shown as the fix."),
    'slot': ("The item can't go in that slot (for example a ring in an earring slot). GearSwap can't equip it there.",
             "Move it to the right slot in the file, or take it out of the set."),
    'job': ("This job can't wear the item, so GearSwap can't equip it in this job's sets.",
            "Take it out of this job's file, or use an item this job can wear."),
    'stored': ("You own it, but it's in storage (Mog Safe, Locker, Satchel, Sack, Case...). GearSwap only equips gear from "
               "the inventory and the Mog Wardrobes.",
               "Move it into a Mog Wardrobe (Steward's Store does it for you, or by hand at the Mog House)."),
    'augment': ("The set asks for this item with augments your copy doesn't have (you changed them, or the set came from someone else). GearSwap then "
                "doesn't wear it at all, even though you own one.",
                "Tick it and click Apply ticked: the set names your own copy."),
    'feature': ("A feature the Doctor added (auto-defense, weapon lock) was saved with something wrong in it by an older version: a casting set to wear while "
                "a monster hits you, or slot names GearSwap doesn't know.",
                'Tick it and click Apply ticked: only that word in the features block changes (a backup is made first).'),
    'missing': ("This character doesn't have the item anywhere.",
                "Usually nothing to do: sets copied from a guide often name gear you don't have. Only matters if you "
                "plan to get it - until then GearSwap just skips that slot."),
}

def prob_level(p):
    """How much a problem matters: its kind's level, except a handbell-ammo problem in a GSD-library file ('covered'): the library
    already empties the ammo in game there, so the file only needs to say it too - just so you know, not a must fix."""
    if p.get('kind') == 'bellammo' and p.get('covered'):
        return 'info'
    if p.get('kind') == 'runset':            # (run_checks.py: a Rune Fencer problem says its own level)
        return p.get('level') or 'should'
    return KIND_LEVEL.get(p.get('kind'), 'info')


def make_text(p):
    """The sets a "mode has no set" problem asks for, in words. Read from 'make' (its own sentence), else from the list in 'to_make';
    never from 'sets', which on every other problem means sets that already exist (and is empty here)."""
    if p.get('make'):
        return p['make']
    names = p.get('to_make') or []
    return ('Make ' + ' and '.join(names)) if names else ''


# ---- the GSD library's switches (gsd_settings in a job file on GSD-Include), for the job page's "Library switches..." window ----
# (2026-12-24: so he can turn the library's own helpers on and off with a tick, without editing Lua.) Taken from the headers of
# library\gsd\*.lua and library\gsd\jobs\*.lua: the name, the jobs it is for (None: every job), what it does in plain words, and the
# choices as (label, Lua value written; None = the key is taken out and the library's default is used). The first choice is the default.
_ON_OFF = (('On (the default)', None), ('Off', 'false'))
LIB_SWITCHES = [
    {'key': 'auto', 'jobs': None, 'title': 'Modes start on Auto',
     'means': 'Every mode starts on Auto and picks for you (misses: Acc, hit or in content: DT, low HP: defense ...). Off: you pick by hand.',
     'choices': _ON_OFF},
    {'key': 'remember_modes', 'jobs': None, 'title': 'Remember my modes',
     'means': 'Your modes are kept for next time (a reload or job change keeps Fight Acc, Idle DT, your weapons ...).', 'choices': _ON_OFF},
    {'key': 'auto_move', 'jobs': None, 'title': 'Movement gear while running',
     'means': 'Running while idle puts sets.Kiting on by itself.', 'choices': _ON_OFF},
    {'key': 'hud', 'jobs': None, 'title': 'Show the on-screen box',
     'means': 'The box with your modes shows when GearSwap loads (//gs c hud shows / hides it any time).', 'choices': _ON_OFF},
    {'key': 'timers', 'jobs': None, 'title': 'Countdowns',
     'means': "Countdowns in Windower's Timers plugin: Weakness, Aftermath, and the job's own (songs, runes, Indi- spells, wards).",
     'choices': _ON_OFF},
    {'key': 'weapon_sets', 'jobs': None, 'title': 'Fighting sets by the weapon in your hand',
     'means': 'sets.engaged.Liberator goes on when Liberator is in your hand (sets.engaged.Scythe: any scythe), for the mode you picked. '
              'Off: only the Weapons mode picks them.', 'choices': _ON_OFF},
    {'key': 'ws_obi', 'jobs': None, 'title': 'Elemental belt on magic weapon skills',
     'means': "Leaden Salute, Wildfire, Sanguine Blade, Aeolian Edge ...: sets.Obi goes on when the day or weather matches, sets.Orpheus "
              "(Orpheus's Sash, if your file has that set) when the monster is close, whichever adds more.", 'choices': _ON_OFF},
    {'key': 'press_guard', 'jobs': None, 'title': "A press that can't go off changes no gear",
     'means': 'On recast, not enough MP, under 1000 TP, silenced, amnesia, asleep or stunned: the press is stopped before any gear changes '
              'and the chat says why.', 'choices': _ON_OFF},
    {'key': 'received', 'jobs': None, 'title': 'Gear for spells cast on you',
     'means': 'While somebody casts on you: sets.Cure_Received (under 75% HP), sets.Phalanx_Received, sets.Refresh_Received, sets.Sheltered '
              '(Protect / Shell), if your file has them. Your own gear comes back when it lands. Weapons never change.', 'choices': _ON_OFF},
    {'key': 'reive', 'jobs': None, 'title': 'Reive neck in a Reive',
     'means': "In a Reive, the Reive neck you own goes on by itself (Ygnas's Resolve, Adoulin's Refuge, Arciela's Grace; or your own "
              'sets.Reive).', 'choices': _ON_OFF},
    {'key': 'auto_cancel', 'jobs': None, 'title': 'Cancel a buff the new one cannot overwrite',
     'means': "Sneak, Stoneskin, Utsusemi shadows, Saber / Fan Dance are cancelled just before the new one lands (stopped if it's on "
              "recast). Needs Windower's Cancel addon loaded (//lua load cancel), else nothing is cancelled.", 'choices': _ON_OFF},
    {'key': 'auto_waltz', 'jobs': None, 'title': 'Curing Waltz picks its tier',
     'means': 'One Curing Waltz macro picks the tier by the HP missing and your TP (main or sub Dancer); a waltz on yourself at full HP is stopped.',
     'choices': _ON_OFF},
    {'key': 'fast_recast_base', 'jobs': None, 'title': 'Fast recast gear under spells',
     'means': 'sets.midcast.FastRecast (when you have one) goes on under each spell set, so a slot that set leaves empty gets recast gear.',
     'choices': _ON_OFF},
    {'key': 'weak_idle', 'jobs': None, 'title': 'Weakened idle set',
     'means': 'After a raise (Weakened), sets.idle.Weak is your idle set.', 'choices': _ON_OFF},
    {'key': 'subjob_refresh', 'jobs': None, 'title': 'Refresh on sub job change',
     'means': 'Changing your sub job also switches the macro book for it, checks the weapons lock and binds the keys again.', 'choices': _ON_OFF},
    {'key': 'interrupt_filter', 'jobs': None, 'title': 'Ignore false interrupts',
     'means': "GearSwap's \"Unknown Interrupt\" is a false one: off, your gear is changed again after it.", 'choices': _ON_OFF},
    {'key': 'keep_handbell', 'jobs': ('GEO',), 'title': 'Keep the handbell in',
     'means': 'Your handbell stays in all the time, luopan out or not, through other spells and weapon skills too (the ammo slot stays '
              'empty for it). Off: the bell goes on for Geo- / Indi- casts.',
     'choices': (('Off (the default)', None), ('On', 'true'))},
    {'key': 'auto_dismiss', 'jobs': ('GEO', 'SMN'), 'title': 'Full Circle / Release first',
     'means': 'Casting a Geo- spell with a luopan out (or calling another avatar) first uses Full Circle / Release, then casts it again.',
     'choices': _ON_OFF},
    {'key': 'conduit_hold', 'jobs': ('SMN',), 'title': 'Astral Conduit holds the pact gear',
     'means': "Under Astral Conduit, while the avatar is in a pact, your own actions don't swap gear.", 'choices': _ON_OFF},
    {'key': 'siphon_storm', 'jobs': ('SMN',), 'title': 'Storm before Elemental Siphon',
     'means': '//gs c siphon casts a storm first when you are /SCH (for the weather).', 'choices': _ON_OFF},
    {'key': 'auto_unbridled', 'jobs': ('BLU',), 'title': 'Unbridled Learning first',
     'means': 'An Unbridled spell (Mighty Guard ...) uses Unbridled Learning first, then the spell again.', 'choices': _ON_OFF},
    {'key': 'roll_info', 'jobs': ('COR',), 'title': 'Roll info',
     'means': 'After each roll: what it boosts and its lucky / unlucky numbers.', 'choices': _ON_OFF},
    {'key': 'ammo_check', 'jobs': ('COR', 'RNG'), 'title': 'Ammo checks',
     'means': 'The right bullet / arrow for shots, weapon skills and Quick Draw goes on, and a warning when you run low.', 'choices': _ON_OFF},
    {'key': 'song_reset', 'jobs': ('BRD',), 'title': 'Song modes go back after one song',
     'means': 'FullLength (the extra harp song) goes back to None after one song. Both: Placeholder too. Never: they stay.',
     'choices': (('FullLength only (the default)', None), ('Both reset', "'all'"), ('Never', 'false'))},
    {'key': 'pup_head_mode', 'jobs': ('PUP',), 'title': 'Automaton mode follows its head',
     'means': 'When the automaton is called, its mode follows the head (Valoredge: Tank, Sharpshot: Ranged ...). Off: you pick it by hand.',
     'choices': _ON_OFF},
    {'key': 'paralyna_skip', 'jobs': ('WHM',), 'title': 'Fast Paralyna while paralyzed',
     'means': "Paralyna while you're paralyzed skips the fast cast swap, so it goes off as quickly as it can.", 'choices': _ON_OFF},
    {'key': 'quint_remap', 'jobs': ('SAM',), 'title': 'Tachi: becomes Penta Thrust with a Quint Spear',
     'means': "A Tachi: weapon skill with a Quint Spear in hand becomes Penta Thrust (a polearm can't use great katana weapon skills).",
     'choices': _ON_OFF},
]


def switches_for(job):
    """The library switches that do something on this job (every job's first, then the job's own)."""
    job = (job or '').upper()
    return [sw for sw in LIB_SWITCHES if sw['jobs'] is None or job in sw['jobs']]


def _lua_norm(v):
    """A Lua value as written, compared loosely: "all" and 'all' are the same."""
    v = (v or '').strip()
    return "'" + v[1:-1] + "'" if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'' else v


def switch_choice(sw, written):
    """Which of the switch's choices the file is on now (its index), from the value written in gsd_settings (None: not written).
    None when the file has something the window can't show (a table, a variable): that one is left exactly as it is."""
    if written is None:
        return 0
    w = _lua_norm(written)
    for i, (_label, lua) in enumerate(sw['choices']):
        if lua is not None and _lua_norm(lua) == w:
            return i
    if w == 'true' and sw['choices'][0][1] is None and 'Off' not in sw['choices'][0][0]:      # (true on a switch that is on anyway)
        return 0
    if w in ('false', 'nil') and sw['choices'][0][1] is None and sw['choices'][0][0].startswith('Off'):      # (false on one that is off anyway)
        return 0
    return None


def switch_edits(job, written, picked):
    """The fixer edits that make the file's gsd_settings match what he picked: written {key: Lua text} (fixer.read_settings), picked
    {key: choice index}. A switch put back on its default is taken out of the table (the library's default then applies)."""
    out = []
    for sw in switches_for(job):
        k = sw['key']
        if k not in picked:
            continue
        now = switch_choice(sw, (written or {}).get(k))
        if now is None or picked[k] == now:
            continue
        lua = sw['choices'][picked[k]][1]
        if lua is None and k not in (written or {}):
            continue
        out.append(('setting', k, lua))
    return out


def _squash(s):
    """For searching: no case, spaces, quotes, brackets or dots ('savage' and 'SavageBlade' both find sets.precast.WS["Savage Blade"])."""
    return re.sub(r'[\s"\'\[\]._:-]', '', (s or '').lower())


LIB_MARK = '  (on the library)'


class SearchCombo(ttk.Combobox):
    """A drop-down you can type in (his request 2026-11-21: "i want a search feature there, can type and it search what im looking for"):
    the list shows only what has the typed letters; Enter (or leaving the box) picks the first one that matches."""

    def __init__(self, master=None, **kw):
        self._all = list(kw.get('values') or [])
        kw['state'] = 'normal'
        super().__init__(master, **kw)
        self._good = ''
        self.bind('<KeyRelease>', self._typed, add='+')
        self.bind('<Return>', self._enter, add='+')
        self.bind('<FocusIn>', self._remember, add='+')
        self.bind('<FocusOut>', self._leave, add='+')

    def configure(self, cnf=None, **kw):
        if 'values' in kw:
            self._all = list(kw['values'] or [])
        if kw.get('state') == 'readonly':
            kw['state'] = 'normal'
        return super().configure(cnf, **kw)
    config = configure

    def __setitem__(self, key, value):
        if key == 'values':
            self._all = list(value or [])
        if key == 'state' and value == 'readonly':
            value = 'normal'
        super().__setitem__(key, value)

    def set(self, value):
        super().set(value)
        if value in self._all:
            self._good = value

    def matches(self, text):
        t = _squash(text)
        return [v for v in self._all if t in _squash(v)] if t else list(self._all)

    def _remember(self, _e=None):
        if self.get() in self._all:
            self._good = self.get()

    def _typed(self, e):
        if e.keysym in ('Return', 'KP_Enter', 'Up', 'Down', 'Escape', 'Tab', 'ISO_Left_Tab'):
            return
        super().configure(values=self.matches(self.get()))

    def _pick(self, value):
        super().configure(values=self._all)
        self.set(value)
        self.icursor('end')
        self.event_generate('<<ComboboxSelected>>')

    def _enter(self, _e=None):
        text = self.get()
        if text in self._all:
            self._pick(text)
            return 'break'
        found = self.matches(text)
        if found:
            self._pick(found[0])
        return 'break'

    def _leave(self, _e=None):
        text = self.get()
        if text in self._all:
            super().configure(values=self._all)
            return
        found = self.matches(text)
        if found and text.strip():
            self._pick(found[0])
        else:
            super().configure(values=self._all)
            super().set(self._good)


class ToolTip:
    """A small yellow tip when the mouse rests on a widget."""
    def __init__(self, widget, text):
        self.widget, self.text, self.tip = widget, text, None
        widget.bind('<Enter>', self.show)
        widget.bind('<Leave>', self.hide)

    def show(self, _=None):
        if self.tip:
            return
        x, y = self.widget.winfo_rootx() + 10, self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f'+{x}+{y}')
        tk.Label(self.tip, text=self.text, background='#ffffe0', relief='solid', borderwidth=1, wraplength=380,
                 justify='left', font=('Segoe UI', 9)).pack(ipadx=4, ipady=2)

    def hide(self, _=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


HP_ORDER_HELP = ("When a set comes on, GearSwap changes the pieces one after another. If an HP piece comes off before the new HP pieces are on, your max HP dips "
                 "and your HP is cut to it - and it doesn't come back when the max goes up again (the FFXIAH PLD guide). GearSwap puts on the pieces with the highest "
                 "\"priority\" first: this gives each piece its own HP as its priority, so HP pieces go on first. Only the order changes, not the gear.")
BIG_GAIN_NOTE = "Gains this big usually mean the set you have now names gear you don't own, so wsdist counts those slots as empty - check the swaps before applying."


def item_name(v):
    """A change's item name: its own words, or the name of {name, augments} (one of his two different copies)."""
    return v['name'] if isinstance(v, dict) else v


def nowbest(u):
    """'928 -> 1219', or for a TP set '15.99 s -> 13.36 s to a WS'."""
    if u.get('kind') == 'tp' and u.get('unit') == 's':
        return f"{u['now']} s -> {u['best']} s to a WS"
    if u.get('unit') == 'dps':
        return f"{u['now']:.0f} -> {u['best']:.0f} damage a second"
    if u.get('kind') in ('idle', 'pet', 'pld', 'jobset'):
        return f"{u['now_text']}  ->  {u['best_text']}"
    return f"{u['now']} -> {u['best']}"


def gain_words(u):
    """What the gain is: 'average damage for Savage Blade' / 'faster to a weapon skill (TP set engaged.Acc)'."""
    if u.get('kind') == 'tp':
        return {'s': 'faster to a weapon skill', 'dps': 'more damage a second, weapon skills included'}.get(u.get('unit'), 'more damage per attack round') + f" with {u['ws'][4:]}"
    if u.get('kind') in ('idle', 'pet', 'pld', 'jobset'):
        return f"better for what it's for ({u['ws']})"
    if u.get('kind') == 'magic':
        return f"more damage a cast ({u['ws'][len('Magic: '):]})"
    return f"average damage for {u['ws']}"


def verdict_u(u):
    """verdict() of an upgrade - or "Gets your DT" when it is there for the damage taken he asked for."""
    if u.get('dt_fix') and u.get('gain', 0) < 1:
        return 'Gets your DT'
    return verdict(u.get('gain', 0))


def gain_text(u):
    return f"{u.get('gain', 0):+.1f}%"


def dt_words(u):
    """'Damage taken: physical -12% -> -50%, magic -5% -> -31% (you asked -50 / -30)' for an upgrade."""
    if 'dt_now' not in u:
        return ''
    (pn, mn), (pb, mb) = u['dt_now'], u['dt_best']
    out = f"Damage taken: physical {pn:.0f}% -> {pb:.0f}%, magic {mn:.0f}% -> {mb:.0f}%"
    if u.get('dt_asked'):
        pa, ma = u['dt_asked']
        out += f"  (you asked {pa:.0f}% / {ma:.0f}%" + (')' if u.get('dt_met') else " - the most your gear reaches)")
        if u.get('dt_fix') and u.get('gain', 0) < 0:
            out += f"\nIt reaches your damage taken; that costs {-u['gain']:.1f}% {'speed' if u.get('kind') == 'tp' else 'damage'}."
    return out


def verdict(gain):
    """How worth it an upgrade is, in words."""
    if gain >= 15:
        return 'Big gain'
    if gain >= 5:
        return 'Good gain'
    return 'Small gain'

GUIDE = """How to use GearSwap Doctor

1. Pick the character at the top and click Check now. It reads every GearSwap file of that character, checks every
   set, and asks wsdist (Kastra's damage simulator) for better weapon skill sets made from gear you already own.

2. Open "Start here". It lists what to do, most important first:
     red     Must fix - something doesn't work in game (a file that doesn't load, a misspelled item name)
     orange  Should fix - gear GearSwap can't equip (wrong slot, wrong job, left in storage)
     green   An upgrade - more damage from gear you already have
     grey    Just so you know - nothing to do unless you want to
   Each line has a button for the next step.

3. Nothing in your files changes until you click Apply (or "Fix all" / "Apply this"). You see a list of exactly what
   will change first. Every file is backed up before it's changed; "Undo last change" puts it back.

4. In game, type //gs reload (or change job) to use the new sets.

5. "Build a set" makes a set the way you want it: pick a weapon skill or TP set, the weapon to use (main and sub),
   and how much damage taken (DT), physical (PDT) and magic damage taken (MDT) it must have. wsdist builds the best
   set from your own gear that has them. "Put it in this set" or "Save it as a new set". Tick "Remember" and the
   check-ups keep to those numbers for that set from then on. "Paste a set..." fills the best set's dropdowns from a set
   you paste (copied from a GearSwap file) or from your last //gs export in game, and scores it against wsdist's best.

6. "Healing" shows every healing set of a file: what it heals now, what is wasted over a cap, and what's missing. Pick a set, the
   spell, and what it must also have (enmity, damage taken ...), then "Build the best set from my gear".

6b. "Nuking" does the same for nuke sets (BLM, SCH, GEO, RDM, BLU magical spells, DRK): the damage of one cast, magic burst
   damage (gear stops at 40 %; Burst II and the trait go past it), and for a Scholar the whole helix (the first hit, then
   every 10 s). Storm, Klimaform, Ebullience and Dark Arts can be ticked. Missing sets (a burst set, a helix set) show ＋.

7. "Add features" adds things to a GearSwap file that it may not do yet: Doom gear that goes on by itself, the
   Hachirin-no-Obi on the right day / weather, Treasure Hunter tagging, a DT key, movement speed gear when you run,
   a Moonshade swap at high TP, Warp / experience ring commands, and more. ★ marks the ones suggested for that job
   and your gear. Tick them, pick the options (your gear is in the lists), then "Add ticked features to this file".
   Your own rules stay as they are: the features run after them. In game: //gs c gsd help.

Nuke sets (black, scholar, blue magic): judged by the damage of one cast of their spell, from wsdist's spell maths. A burst set is
   judged as a magic burst, a Scholar's with its storm and Klimaform. In Build a set, pick the spell and tick Magic burst.

Progression: pick a job - every gear goal (Artifact, Relic, Empyrean armor, JSE neck, Sortie earring, Ambuscade cape, Odyssey
   sets, Ultimate weapons) with what you have, the next step and how to do it. "What to do next" puts the pieces your sets use
   most first. Make any goal yours to see all of them together.

Words
  Set        a group of gear GearSwap puts on for something, e.g. sets.precast.WS["Savage Blade"]
  Slot       where an item goes: main, sub, range, ammo, head, neck, ears, body, hands, rings, back, waist, legs, feet
  Wardrobe   the Mog Wardrobes 1-8: GearSwap equips from them and the inventory, nothing else
  Upgrade    a set wsdist found that does more damage, using only gear this character owns
  wsdist     Kastra's FFXI damage simulator - its numbers are estimates for comparing sets (weapon skill sets at the
             TP in Settings, 1250 for new settings; an Apex Toad, typical party buffs, unless changed in Settings),
             not exact in-game damage
  Healing    the Healing tab has the game's cure formulas: a cure set is judged by the HP it heals. Cure potency stops at 50 %,
             potency II at 30 %: gear past that is wasted. Those numbers aren't from wsdist (it has no healing)
  Nuking     the Nuking tab uses wsdist's spell maths: Magic Attack, Magic Damage, INT and burst gear. Elemental Magic skill
             only helps landing the spell. A helix tock counts at most 9,999
  Buffs      what's up while a set is judged (Settings, or the Buffs list in Build a set). Haste changes a TP set the most:
             the more haste you have, the less Dual Wield it needs
"""
MONO = ('Courier New', 10)


def ago(t):
    if not t:
        return 'never'
    s = time.time() - t
    if s < 3600:
        return f'{int(s // 60)} min ago'
    if s < 86400:
        return f'{int(s // 3600)} h ago'
    return f'{int(s // 86400)} days ago'


def characters():
    """Characters with GearSwap files (<Name>_<JOB>.lua) - the ones with Steward's saved bags first."""
    names = set()
    for p in glob.glob(os.path.join(doctor.GS_DATA, '*_*.lua')):
        base = os.path.basename(p)
        who = base.split('_')[0]
        if who and who[0].isupper() and checks.job_of(base):
            names.add(who)
    have = set()
    for sub in (('Steward', 'data', 'chars'), ('findAll', 'data')):
        folder = os.path.join(checks.WINDOWER, 'addons', *sub)
        if os.path.isdir(folder):
            have |= {os.path.splitext(f)[0] for f in os.listdir(folder)}
    reports = {os.path.basename(p)[7:-5] for p in glob.glob(os.path.join(doctor.DATA, 'report_*.json'))}
    return sorted(names, key=lambda n: (n not in reports, n not in have, n))


AM_HELP = ('Your Ultimate Weapon\'s Aftermath while a set is judged. Automatic: Mythic, Ergon, Empyrean and Prime at Lv.3, a Relic\'s '
           'own effect, Aeonic none (it only adds skillchain damage). Only the main hand counts. With Automatic, an Ultimate Weapon\'s TP '
           'sets are judged by damage per second with the weapon skills in it, because time to a weapon skill can\'t see most Aftermath.')
BUFF_HELP = ('What is up while wsdist judges a set. Haste changes a TP set the most: the more haste, the less Dual Wield it needs.\n'
             'None: nothing.\n'
             'Solo: food, Haste II and two Marches from trusts.\n'
             'Typical party: food, Haste II, Dia II on the enemy, Honor and Victory March, Minuet V, Blade Madrigal, '
             'Chaos and Samurai rolls.\n'
             'My Bard + Geomancer: food, Honor and Victory March, Minuet V and IV, Indi-Fury, Geo-Frailty and Dia II.\n'
             'My Bard + White Mage: food, the same songs, Haste and Dia II.\n'
             'My Bard + Scholar (Sortie): food, the same songs and Haste.\n'
             'The "My" ones use the Songs + and Geomancy + of your own characters\' gear (saved by Steward); without it, '
             'wsdist\'s usual +7 and +10.\n'
             'Custom: tick your own.')


def am_key(label):
    """'Lv.3' -> '3'."""
    return next((k for k, v in W.AM_CHOICES.items() if v == label), 'auto')


CLEAN_SPARE = 'cleanup: gear no set uses (inventory + wardrobes)'
CLEAN_STORED = 'cleanup: gear your sets name that is in storage'


def buff_key(label):
    """'Typical party' -> 'party'."""
    return next((k for k, v in W.BUFF_CHOICES.items() if v == label), 'none')


def gs_slot(key):
    return gs_loader.SLOTS.get(str(key).lower())


MR_UNSET = 'not set (as 10)'
MR_HELP = ("Hoxne Earring's stats follow your Mastery Rank: all stats -30 at rank 1, +0 at rank 4, +5 at rank 5, up to +30 at rank 10. "
           "Set each character's rank so the earring is judged at what it really gives. Press Save settings to keep it.")


# A weapon skill used at N TP really goes off at about N + 250 (math audit #21, TP7, 2026-12-19): the attack round that crosses N brings half a
# round's TP more on average - wsdist's fight simulation with his BLU sets: 1,170-1,290 for 1000. New settings judge weapon skill sets there.
WS_OVERSHOOT = 250


def load_settings():
    d = {'tp': 1000 + WS_OVERSHOOT, 'enemy': 'Apex Toad', 'subs': {}, 'daily': True, 'character': None, 'tp_sets': True, 'ws_tp': 1000,
         'tp_metric': TP_METRIC_DEFAULT, 'buffs': 'party', 'buffs_custom': W.buff_spec('party'), 'aftermath': 'auto', 'stored_gear': False}
    saved = {}
    try:
        saved = json.load(open(SETTINGS, encoding='utf-8'))
        d.update(saved)
    except (OSError, ValueError):
        pass
    if not isinstance(saved, dict) or 'tp' not in saved:       # (what he saved stays as he saved it)
        try:
            d['tp'] = min(3000, int(d.get('ws_tp') or 1000) + WS_OVERSHOOT)
        except (TypeError, ValueError):
            d['tp'] = 1000 + WS_OVERSHOOT
    return default_subs_once(d)


def settings_tips(cfg):
    """Settings saved before the math audit (2026-12-18/20) that keep its fixes from showing (completeness check, #21 / #5 / #8 / #9):
    [(id, title, text)] for Start here. What he saved stays as he saved it: these only say what to change, until he changes it or
    clicks Got it (cfg['tips_hidden'])."""
    cfg = cfg or {}
    hidden = set(cfg.get('tips_hidden') or ())
    out = []
    try:
        ws_tp = int(cfg.get('ws_tp') or 1000)
        tp = int(cfg.get('tp') or 0)
    except (TypeError, ValueError):
        ws_tp, tp = 1000, 0
    best = min(3000, ws_tp + WS_OVERSHOOT)
    if tp and abs(tp - best) >= 200:                       # (#21: 1500 with weapon skills at 1000 -> about 10-15 % too high)
        out.append(('ws_tp', f'Weapon skill sets are judged at {tp:,} TP',
                    f'You weapon skill at {ws_tp:,} TP, and the last attack round takes you to about {best:,} on average. '
                    + ('So the damage shown is higher than you really get (about 10-15 % at 1,500). ' if tp > best else
                       'So the damage shown is lower than you really get. ')
                    + f'Settings: set TP to {best:,} and press Save.'))
    if cfg.get('tp_sets', True) and cfg.get('tp_metric', TP_METRIC_DEFAULT) != 'dps':   # (#5 / #11)
        out.append(('tp_metric', f"TP sets are judged by {TP_METRIC_TEXT.get(cfg.get('tp_metric'), cfg.get('tp_metric'))}",
                    f"'{TP_METRIC_TEXT['dps']}' also counts the weapon skills your TP set leads to, so it picks the set that does "
                    "the most damage over a fight. Settings: pick it under 'Judge them by' and press Save."))
    if cfg.get('buffs', 'party') == 'party':                                            # (#8)
        out.append(('buffs', "Sets are judged with a typical party's buffs (a Corsair, Haste II)",
                    "Playing with your own Bard and a Geomancer, White Mage or Scholar? Settings: pick 'My Bard + Geomancer' (or "
                    "White Mage / Scholar) under Buffs, or a place under 'Where are you going?', and press Save. Those use your "
                    "characters' own songs and bubbles."))
    enemy = cfg.get('enemy') or 'Apex Toad'
    try:
        typed = (cfg.get('enemy_meva') or {}).get(enemy)
        meva0 = not int(typed) if typed not in (None, '') else not gsd_enemies.meva_default(enemy, every=not cfg.get('spells_land'))[0]
    except Exception:
        meva0 = False
    if meva0:                                                                           # (#9)
        out.append(('meva', f"Magic accuracy doesn't count against {enemy}",
                    "Every spell is taken to land, so nuke sets can lose the magic accuracy they need. "
                    "Settings: untick 'Every spell lands', leave its Magic Evasion blank for the estimate, and press Save."))
    return [t for t in out if t[0] not in hidden]


def apply_monster_settings(d):
    """His monster / distance choices (math audit #9, #19, #23): Magic Evasion per monster, the BG Wiki estimate for every monster, the
    high-Vengeance accuracy floor (gsd_enemies.configure), and Orpheus's Sash distances (wsdist_runner.ORPHEUS_YALMS)."""
    gsd_enemies.configure(d)
    oy = d.get('orpheus_yalms') or {}
    for k, v in W.ORPHEUS_YALMS_DEFAULT.items():
        try:
            W.ORPHEUS_YALMS[k] = max(0, min(20, int(oy.get(k, v))))
        except (TypeError, ValueError):
            W.ORPHEUS_YALMS[k] = v


MEVA_MON_HELP = ("How well the monster resists spells and magic weapon skills. Nobody has published the real numbers: each monster gets the "
                 "low end of BG Wiki's estimate for its level (its Magic Hit Rate table). Type your own number, or leave it blank for that.")
ORPHEUS_HELP = ("Orpheus's Sash gives +15 % when you stand right next to the monster and +1 % at 13 yalms or more (BG Wiki). Sets are judged "
                "at these distances: melee weapon skills and blue magic, a mage's nukes, and ranged weapon skills.")


def default_subs_once(d):
    """Once: a job whose saved sub job is still the old WAR default gets its new default (DEFAULT_SUB: a Bard is checked on /NIN).
    Settings used to save every job's box, so 'BRD': 'WAR' was saved without anyone picking it. After this runs, the
    'subs_defaults' mark says so, and a WAR he picks later stays WAR. Only in memory: the next Save keeps it (and the mark)."""
    done = set(d.get('subs_defaults') or ())
    subs = d.get('subs')
    if not isinstance(subs, dict):
        return d
    todo = [j for j in DEFAULT_SUB if j not in done]
    if not todo:
        return d
    subs = dict(subs)
    for j in todo:
        if subs.get(j) == 'WAR':
            subs[j] = DEFAULT_SUB[j]
    d['subs'] = subs
    d['subs_defaults'] = sorted(done | set(todo))
    return d


def save_settings(d):
    os.makedirs(doctor.DATA, exist_ok=True)
    try:                                              # (keep what paths.py saved there: the Windower folder)
        old = json.load(open(SETTINGS, encoding='utf-8'))
    except (OSError, ValueError):
        old = {}
    old.update(d)
    if paths.WINDOWER:
        old['windower'] = paths.WINDOWER
    json.dump(old, open(SETTINGS, 'w', encoding='utf-8'), indent=1)


def use_windower(folder):
    """Point every part at this Windower folder."""
    paths.set_windower(folder)
    checks.WINDOWER = paths.WINDOWER
    doctor.GS_DATA = paths.gs_data()


def ask_windower(parent=None):
    """First start of the stand-alone app on a PC where the Windower folder isn't found: pick it once."""
    while True:
        messagebox.showinfo('GearSwap Doctor', 'Where is your Windower 4 folder? (the folder with Windower.exe, addons '
                                               'and res in it)', parent=parent)
        folder = filedialog.askdirectory(title='Your Windower 4 folder', parent=parent)
        if not folder:
            return False
        if paths.is_windower(folder):
            use_windower(folder)
            return True
        messagebox.showerror('GearSwap Doctor', f"{folder} doesn't look like a Windower 4 folder (no addons\\GearSwap "
                                                "and res folders in it).", parent=parent)


class GearGrid(ttk.LabelFrame):
    """The game's equipment window: 4 x 4 slots, each with its item (and icon when wsdist's icons are there)."""
    def __init__(self, master, title, items_ref):
        super().__init__(master, text=title, padding=4)
        self.items_ref = items_ref
        self.cells, self.images = {}, {}
        for r, row in enumerate(GRID):
            for c, slot in enumerate(row):
                f = tk.Frame(self, bd=1, relief='ridge', bg='#ffffff', width=150, height=58)
                f.grid(row=r, column=c, padx=2, pady=2, sticky='nsew')
                f.grid_propagate(False)
                cap = tk.Label(f, text=SLOT_TEXT[slot], font=('Segoe UI', 7), fg='#777', bg='#ffffff', anchor='w')
                cap.pack(fill='x')
                body = tk.Label(f, text='', font=('Segoe UI', 8), bg='#ffffff', anchor='nw', justify='left', wraplength=142,
                                compound='left')
                body.pack(fill='both', expand=True)
                self.cells[slot] = (f, cap, body)
        for c in range(4):
            self.columnconfigure(c, weight=1, uniform='slot')
        for r in range(4):
            self.rowconfigure(r, uniform='row')
        self.picks = {}

    def clear_picks(self):
        for cb in self.picks.values():
            cb.destroy()
        self.picks = {}

    def pick(self, slot, choices, current, on_pick):
        """A dropdown in a slot (his request 2026-11-07: every slot filled - where wsdist has nothing, suggestions to pick
        from). on_pick(slot, name) when he picks one."""
        f, cap, body = self.cells[slot]
        cb = SearchCombo(f, values=choices, state='readonly', font=('Segoe UI', 8))
        cb.set(current)
        cb.bind('<<ComboboxSelected>>', lambda e: on_pick(slot, cb.get()))
        cb.place(x=2, y=16, relwidth=1, width=-6)
        self.picks[slot] = cb
        body.configure(text='', image='')

    def _icon(self, name):
        if not name or not os.path.isdir(ICONS):
            return None
        items = self.items_ref()
        found = items.find(name) if items else []
        if not found:
            return None
        iid = found[0]['id']
        if iid not in self.images:
            path = os.path.join(ICONS, f'{iid}.png')
            self.images[iid] = tk.PhotoImage(file=path) if os.path.exists(path) else None
        return self.images[iid]

    def show(self, gear, marks=None, tips=None, keep_picks=False):
        """gear: {gs slot: item name}; marks: {gs slot: background colour}. A new result takes the dropdowns away."""
        marks, tips = marks or {}, tips or {}
        if not keep_picks:
            self.clear_picks()
        for slot, (f, cap, body) in self.cells.items():
            name = gear.get(slot) or ''
            if slot in self.picks:                          # (the dropdown shows the item)
                name = ''
            bg = marks.get(slot, '#ffffff')
            for w in (f, cap, body):
                w.configure(bg=bg)
            img = self._icon(name)
            body.configure(text=name + (('\n' + tips[slot]) if slot in tips else ''), image=img or '')


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        style = ttk.Style()
        try:
            style.theme_use('vista' if os.name == 'nt' else 'clam')      # wsdist's look (Linux: Tk's plain one is much older)
        except tk.TclError:
            pass
        style.configure('Treeview', rowheight=22)
        style.configure('Big.TButton', font=('Segoe UI', 10, 'bold'), padding=6)
        self.title(f'GearSwap Doctor  ({VERSION})   -   uses wsdist by Kastra')
        self.geometry('1180x820')
        self.minsize(980, 640)
        self._set_icon()
        self.cfg = load_settings()
        checks.USE_STORED = bool(self.cfg.get('stored_gear'))
        try:                                      # (#9 / #19 / #23: monsters' Magic Evasion, accuracy floor, Orpheus distances)
            apply_monster_settings(self.cfg)
        except Exception:
            pass
        try:                                      # (his wyvern bonuses for DRG - fight_extras.py)
            import fight_extras
            fight_extras.WYVERN = max(0, min(5, int(self.cfg.get('wyvern', 5))))
        except Exception:
            pass
        self.chars = characters() or ['(none found)']
        self.items = None                                # checks.Items (loaded in the background)
        self.report = None
        self.loaded = {}                                 # file path -> gs_loader.Loaded
        self.busy = False
        self.ticked, self.rows, self.info = set(), {}, {}
        self.ws_ready = False
        self.enemy_list = [self.cfg['enemy']]

        top = ttk.Frame(self, padding=(8, 8, 8, 0))
        top.pack(fill='x')
        ttk.Label(top, text='Character').pack(side='left')
        self.who = tk.StringVar(value=self.cfg.get('character') if self.cfg.get('character') in self.chars else self.chars[0])
        self.use_mastery()
        cb = SearchCombo(top, textvariable=self.who, values=self.chars, state='readonly', width=16)
        cb.pack(side='left', padx=6)
        cb.bind('<<ComboboxSelected>>', lambda e: self.change_character())
        self.who_box = cb
        self.check_btn = ttk.Button(top, text='Check now', style='Big.TButton', command=self.run_check)
        self.check_btn.pack(side='left', padx=6)
        self.refresh_btn = ttk.Button(top, text='⟳ Refresh files', command=self.refresh_files)
        self.refresh_btn.pack(side='left', padx=(0, 6))
        ToolTip(self.refresh_btn, 'Looks in the GearSwap folder again: new .lua files (and new characters) show up, and '
                                  'files changed outside the program are read again. Changes nothing.')
        self.progress = ttk.Progressbar(top, mode='indeterminate', length=160)
        self.progress.pack(side='left', padx=6)

        help_btn = ttk.Button(top, text='?  How to use', command=self.show_guide)
        help_btn.pack(side='right')
        # (his ask 2026-12-31: does the Doctor look in slips and Mog House storage for a better fit?)
        # (a row of its own: beside the status text both were pushed off the window, as How to use was)
        row2 = ttk.Frame(self, padding=(8, 4, 8, 0))
        row2.pack(fill='x')
        out_btn = ttk.Button(row2, text='What to take out...', command=self.show_take_out)
        ToolTip(out_btn, "Every piece this character's sets name that is put away (Mog House, Satchel, Sack, Case, Porter slips), by place, with the "
                         'jobs that use it. GearSwap can only put on gear from the inventory and the Mog Wardrobes.')
        self.stored_var = tk.BooleanVar(value=checks.USE_STORED)
        sbox = ttk.Checkbutton(row2, text='Use my stored gear too', variable=self.stored_var, command=self.stored_changed)
        sbox.pack(side='left')
        out_btn.pack(side='left', padx=(8, 12))
        self.status = ttk.Label(row2, text='')
        self.status.pack(side='left')
        ToolTip(sbox, 'Off: sets are built from your inventory and wardrobes. On: also from your Mog House, Satchel, Sack and Case and your Porter slips, '
                      'everywhere the Doctor builds or improves a set. A set can only use those pieces once you have taken them out: '
                      '"What to take out" lists them.')
        ToolTip(self.check_btn, 'Reads all of this character\'s GearSwap files again, checks every set and looks for '
                                'better weapon skill sets with wsdist. Changes nothing.')

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill='both', expand=True, padx=8, pady=8)
        self._start_tab()
        self._optimize_tab()
        self._next_tab()
        self._features_tab()
        self._create_tab()
        self._healing_tab()
        self._nuke_tab()
        self._progress_tab()
        self._overview_tab()
        self._problems_tab()
        self._upgrades_tab()
        self._sets_tab()
        self._simulate_tab()
        self._gear_tab()
        self._backups_tab()
        self._settings_tab()

        bottom = ttk.Frame(self, padding=(8, 0, 8, 8))
        bottom.pack(fill='x')
        b_apply = ttk.Button(bottom, text='Apply ticked', style='Big.TButton', command=self.apply)
        b_apply.pack(side='left')
        ToolTip(b_apply, 'Changes the GearSwap files for every ticked row (misspelled names, upgrades). You see the full '
                         'list first; each file is backed up.')
        b_undo = ttk.Button(bottom, text='Undo last change', command=self.undo)
        b_undo.pack(side='left', padx=8)
        ToolTip(b_undo, 'Puts back the files from the last change (from the backup made then).')
        self.tick_label = ttk.Label(bottom, text='')
        self.tick_label.pack(side='left', padx=8)
        ttk.Label(bottom, text='Damage = wsdist estimates (good for comparing sets, not exact in-game numbers).',
                  foreground='#666').pack(side='right')

        if updater.installed():
            threading.Thread(target=self._load_background, daemon=True).start()
        else:
            self.sim_status.config(text='wsdist not downloaded yet (Settings > Download wsdist now).')
            threading.Thread(target=self._load_items, daemon=True).start()
        self.show_last()
        self.show_ws()
        self.after(300, self._first_start)
        self.after(2000, lambda: self.daily(opening=True))
        app_update.clean_old()
        if self.cfg.get('app_updates', True) and app_update.FROZEN:   # (the exe only: his source copy is kept by git)
            self.after(3000, lambda: self.app_update_check(quiet=True))

    # ------------------------------------------------------------------ updating the app itself (app_update.py)
    def app_update_check(self, quiet=False):
        """Ask GitHub for a newer GearSwap Doctor in the background; offer it if there is one."""
        def work():
            rel = app_update.check(VERSION)
            self.after(0, lambda: self._app_update_found(rel, quiet))
        threading.Thread(target=work, daemon=True).start()

    def _app_update_found(self, rel, quiet):
        if not rel:
            if not quiet:
                messagebox.showinfo('GearSwap Doctor', f'You have the newest GearSwap Doctor ({VERSION}).\n'
                                    "(Or GitHub couldn't be reached.)", parent=self)
            return
        notes = app_update.short_notes(rel['notes'])
        auto = rel.get('url') and app_update.can_replace()
        ask = (f"GearSwap Doctor {rel['version'].lstrip('v')} is out (you have {VERSION}).\n\n{notes}\n\n"
               + ('Update now? It downloads the new version from GitHub, checks it, and restarts. Your settings, sets and '
                  'backups stay as they are.' if auto else 'Open the download page?'))
        if not messagebox.askyesno('Update GearSwap Doctor', ask, parent=self):
            return
        if not auto:
            import webbrowser
            webbrowser.open(rel['page'])
            return
        self.status.config(text='Downloading the new GearSwap Doctor...')

        def work():
            try:
                res = app_update.apply(rel, log=lambda m: None)
                self.after(0, lambda: self._app_update_done(res, rel, None))
            except Exception as e:
                self.after(0, lambda e=e: self._app_update_done('error', rel, e))
        threading.Thread(target=work, daemon=True).start()

    def _app_update_done(self, res, rel, err):
        if res == 'restart':
            self.destroy()
            return
        import webbrowser
        msg = f"The update didn't go through ({err}).\n\n" if err else ''
        messagebox.showinfo('Update GearSwap Doctor', msg + 'Opening the download page instead: download '
                            'GearSwap.Doctor.exe and put it in place of this one.', parent=self)
        self.status.config(text='Update: see the download page.')
        webbrowser.open(rel['page'])

    def _first_start(self):
        if not paths.WINDOWER and not ask_windower(self):
            self.status.config(text='No Windower folder picked - Settings > Folders > Change...')
            return
        if not updater.installed():
            self.install_wsdist(ask=True)
        self._library_check()

    def _library_check(self):
        """A new player (or a new version of the Doctor): when GearSwap files are on GSD-Include, the library must be in GearSwap's data folder
        and whole - put it there / bring it up to date. It's the Doctor's own files (never a player's), so no question is asked."""
        said = []
        try:
            users, copied = gsd_library.ensure(doctor.GS_DATA)
            if copied:
                said.append(f"GSD library updated in GearSwap's data folder ({len(copied)} files) for your {len(users)} file(s) on it")
        except Exception as e:
            said.append(f'GSD library: could not check it ({e})')
        try:                                    # (the features' shared code too, after an update of the Doctor - his request 2026-12-03)
            fusers, updated = features.ensure_engine(doctor.GS_DATA)
            if updated:
                said.append(f'features code (gsd-features.lua) updated for your {len(fusers)} file(s) with features')
        except Exception as e:
            said.append(f'features code: could not check it ({e})')
        if said:
            self.status.config(text='; '.join(said) + ('. Type //gs reload in game.' if any('updated' in x for x in said) else '.'))

    def _load_items(self):
        try:
            items = checks.Items()
            self.after(0, lambda: setattr(self, 'items', items))
        except Exception:
            pass

    # ------------------------------------------------------------------ setup
    def _set_icon(self):
        folder = getattr(sys, '_MEIPASS', HERE)
        try:
            if os.name == 'nt':
                if os.path.exists(os.path.join(folder, 'gsd.ico')):
                    self.iconbitmap(os.path.join(folder, 'gsd.ico'))
            elif os.path.exists(os.path.join(folder, 'gsd.png')):       # (Linux has no .ico)
                self._icon = tk.PhotoImage(file=os.path.join(folder, 'gsd.png'))
                self.iconphoto(True, self._icon)
        except tk.TclError:
            pass

    def _load_background(self):
        try:
            items = checks.Items()
            self.after(0, lambda: setattr(self, 'items', items))
        except Exception:
            pass
        try:
            import wsdist_runner as W
            names = W.enemies()
            self.after(0, lambda: self._ws_loaded(names))
        except Exception as e:
            self.after(0, lambda e=e: self.sim_status.config(text=f'wsdist could not load: {e}'))

    def _ws_loaded(self, names):
        self.ws_ready = True
        self.enemy_list = names
        for cbx in (self.sim_enemy, self.set_enemy):
            cbx.configure(values=names)
        self.sim_status.config(text='wsdist ready.')
        self._sim_refresh_weapons()

    def _sim_refresh_weapons(self):
        """Build a set's weapon lists again (wsdist has loaded: only now are they filtered to the set's weapon skill), keeping his picks."""
        try:
            sp = self.sim_set.get()
            if not sp:
                return
            mains, subs = self._weapon_choices(self.sim_file.get(), sp, doctor.is_tp_set(sp))
            self.sim_main.configure(values=[WPN_AUTO] + mains)
            self.sim_subw.configure(values=[WPN_AUTO, doctor.NO_SUB] + subs)
        except Exception:
            pass

    def _tree(self, parent, cols, heads, widths, tree_width=240):
        frame = ttk.Frame(parent)
        t = ttk.Treeview(frame, columns=cols, show='tree headings')
        t.heading('#0', text='')
        t.column('#0', width=tree_width, stretch=False)
        for c, h, w in zip(cols, heads, widths):
            t.heading(c, text=h)
            t.column(c, width=w, anchor='w')
        sb = ttk.Scrollbar(frame, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        return frame, t

    def _textbox(self, parent, height=5):
        t = tk.Text(parent, height=height, wrap='word', relief='flat', background='#fafafa', font=('Segoe UI', 9))
        t.config(state='disabled')
        return t

    def _say(self, box, text):
        box.config(state='normal')
        box.delete('1.0', 'end')
        box.insert('1.0', text)
        box.config(state='disabled')

    # ------------------------------------------------------------------ Jobs (the main page)
    # His request 2026-10-30: "i should be able to click a job, and be able to either do everything at once or
    # individually. the gui to interface with this isnt well done and hard to navigate". Left: the jobs, with what each
    # needs; right: "All jobs" (the to-do list) or one job's page - misspelled names, upgrades, things to look at - each
    # with ticks, and "Do everything for <job>" / "Fix misspelled" / "Apply ticked upgrades".
    def _start_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_start = tab
        self.nb.add(tab, text='★ Jobs')
        pw = ttk.PanedWindow(tab, orient='horizontal')
        pw.pack(fill='both', expand=True)
        left = ttk.Frame(pw)
        ttk.Label(left, text='Click a job', font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        self.job_list = ttk.Treeview(left, columns=('must', 'should', 'up'), show='tree headings', selectmode='browse', height=20)
        self.job_list.heading('#0', text='Job')
        self.job_list.column('#0', width=150)
        for c, h, tip in (('must', '✖', 'must fix'), ('should', '⚠', 'should fix'), ('up', '↑', 'upgrades')):
            self.job_list.heading(c, text=h)
            self.job_list.column(c, width=36, anchor='center')
        self.job_list.tag_configure('must', foreground='#c0392b')
        self.job_list.tag_configure('ok', foreground='#2e7d32')
        self.job_list.tag_configure('new', foreground='#1f5fbf')
        self.job_list.pack(fill='both', expand=True, pady=(4, 0))
        self.job_list.bind('<<TreeviewSelect>>', lambda e: self.show_job())
        ttk.Label(left, text='✖ must fix   ⚠ should fix   ↑ upgrades', foreground='#666').pack(anchor='w', pady=(4, 0))
        pw.add(left, weight=1)
        self.job_right = ttk.Frame(pw, padding=(10, 0, 0, 0))
        pw.add(self.job_right, weight=5)

        # "All jobs": the to-do list (cards)
        self.all_frame = ttk.Frame(self.job_right)
        head = ttk.Frame(self.all_frame)
        head.pack(fill='x')
        self.start_head = ttk.Label(head, text='', font=('Segoe UI', 12, 'bold'))
        self.start_head.pack(side='left')
        self.all_btn = ttk.Button(head, text='✔ Do everything for all jobs', style='Big.TButton', command=lambda: self.do_everything(None))
        self.all_btn.pack(side='right')
        ToolTip(self.all_btn, 'Fixes every misspelled name and applies every ticked upgrade in all jobs. You see the full list of '
                              'changes first; every file is backed up.')
        self.start_job = SearchCombo(head, values=['All jobs'], state='readonly', width=12)   # (set by the job list)
        self.start_job.set('All jobs')
        self.start_sub = ttk.Label(self.all_frame, text='', foreground='#555', wraplength=900, justify='left')
        self.start_sub.pack(anchor='w', pady=(2, 8))
        outer = ttk.Frame(self.all_frame)
        outer.pack(fill='both', expand=True)
        canvas = tk.Canvas(outer, highlightthickness=0, background='#f4f4f4')
        sb = ttk.Scrollbar(outer, orient='vertical', command=canvas.yview)
        self.start_cards = tk.Frame(canvas, background='#f4f4f4')
        self.start_cards.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        win = canvas.create_window((0, 0), window=self.start_cards, anchor='nw')
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(win, width=e.width))
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        canvas.bind_all('<MouseWheel>', lambda e: canvas.yview_scroll(int(-e.delta / 120), 'units')
                        if str(self.nb.select()) == str(self.tab_start) and self.all_frame.winfo_ismapped() else None)
        for button, step in (('<Button-4>', -1), ('<Button-5>', 1)):   # (Linux's mouse wheel)
            canvas.bind_all(button, lambda e, n=step: canvas.yview_scroll(n, 'units')
                            if str(self.nb.select()) == str(self.tab_start) and self.all_frame.winfo_ismapped() else None)

        # one job's page
        self.job_frame = ttk.Frame(self.job_right)
        jh = ttk.Frame(self.job_frame)
        jh.pack(fill='x')
        self.job_title = ttk.Label(jh, text='', font=('Segoe UI', 13, 'bold'))
        self.job_title.pack(side='left')
        self.job_do = ttk.Button(jh, text='', style='Big.TButton', command=lambda: self.do_everything(self.cur_job))
        self.job_do.pack(side='right')
        self.job_files = ttk.Label(self.job_frame, text='', foreground='#555')
        self.job_files.pack(anchor='w', pady=(0, 6))
        ttk.Label(self.job_frame, text='Ticked = will be done. Click a box to tick / untick. "Do everything" does all the ticked '
                  'rows below at once; or use the button of one part. You always see the list of changes first.',
                  foreground='#555', wraplength=780).pack(anchor='w', pady=(0, 6))

        def section(title):
            lf = ttk.LabelFrame(self.job_frame, text=title, padding=6)
            lf.pack(fill='x', pady=4)
            return lf

        s1 = section('1. Misspelled names - GearSwap skips them, so those slots stay empty')
        self.jt_fix = ttk.Treeview(s1, columns=('fix', 'sets'), show='tree headings', height=4)
        self.jt_fix.heading('#0', text='Name in the file')
        self.jt_fix.column('#0', width=300)
        self.jt_fix.heading('fix', text='Becomes')
        self.jt_fix.column('fix', width=300)
        self.jt_fix.heading('sets', text='Sets')
        self.jt_fix.column('sets', width=50, anchor='center')
        self.jt_fix.pack(side='left', fill='x', expand=True)
        self.jt_fix.bind('<Button-1>', self._job_tick)
        b1 = ttk.Frame(s1)
        b1.pack(side='right', padx=6)
        ttk.Button(b1, text='Fix ticked names', command=lambda: self.do_job_part(self.cur_job, 'fix')).pack()

        s2 = section('2. Upgrades - better sets from gear you already own (wsdist for damage; a PLD\'s tank sets: the FFXIAH PLD guide)')
        self.jt_up = ttk.Treeview(s2, columns=('gain', 'worth', 'items', 'dmg'), show='tree headings', height=6)
        self.jt_up.heading('#0', text='Weapon skill / TP set')
        self.jt_up.column('#0', width=220)
        for c, h, w in (('gain', 'Gain', 70), ('worth', 'Worth it?', 90), ('items', 'Items', 50), ('dmg', 'Now -> best', 170)):
            self.jt_up.heading(c, text=h)
            self.jt_up.column(c, width=w, anchor='w')
        self.jt_up.tag_configure('big', foreground='#2e7d32')
        self.jt_up.tag_configure('small', foreground='#777')
        self.jt_up.pack(side='left', fill='x', expand=True)
        self.jt_up.bind('<Button-1>', self._job_tick)
        self.jt_up.bind('<<TreeviewSelect>>', lambda e: self._job_up_detail())
        b2 = ttk.Frame(s2)
        b2.pack(side='right', padx=6)
        ttk.Button(b2, text='Apply ticked upgrades', command=lambda: self.do_job_part(self.cur_job, 'up')).pack(fill='x')
        ttk.Button(b2, text='See in the gear grid', command=self._job_up_grid).pack(fill='x', pady=(4, 0))
        bdt = ttk.Button(b2, text='Open in Build a set...', command=self._job_up_dt)
        bdt.pack(fill='x', pady=(4, 0))
        ToolTip(bdt, 'Opens Build a set with this set picked, to look at it in the gear grid and try other numbers.')
        # his request 2026-11-06: the numbers a set must have, right here
        prm = ttk.Frame(self.job_frame)
        prm.pack(fill='x', pady=(2, 2))
        ttk.Label(prm, text='A set must have:').pack(side='left')
        self.jp_set = SearchCombo(prm, values=[], width=28)
        self.jp_set.pack(side='left', padx=(4, 8))
        self.jp_set.bind('<<ComboboxSelected>>', lambda e: self._jp_load())
        self.jp_vals = {}
        for k, label, top, tip in (('dt', 'DT', 50, 'Damage taken: counts for physical and magic.'), ('pdt', 'Physical', 50, 'Physical damage taken.'),
                                   ('mdt', 'Magic', 50, 'Magic damage taken.'),
                                   ('meva', 'Magic Evasion', 1500, MEVA_TIP),
                                   ('sird', 'Interruption down', 102, 'Spell interruption rate down, with 5/5 merits (10 %): 102 = a spell is never cut off. For a PLD\'s sets.')):
            lb = ttk.Label(prm, text=label)
            lb.pack(side='left')
            ToolTip(lb, tip)
            v = tk.IntVar(value=0)
            ttk.Spinbox(prm, from_=0, to=top, increment=10 if k == 'meva' else 1, textvariable=v, width=5 if k == 'meva' else 3).pack(side='left', padx=(2, 0))
            ttk.Label(prm, text='' if k == 'meva' else '%').pack(side='left', padx=(1, 6))
            self.jp_vals[k] = v
        ttk.Button(prm, text='Save, re-plan', command=self._jp_save).pack(side='left')
        ttk.Button(prm, text='Clear', command=lambda: self._jp_save(clear=True)).pack(side='left', padx=(4, 0))
        self.content_picker(self.job_frame, self.jp_vals).pack(fill='x', pady=(0, 2))
        self.jp_status = ttk.Label(self.job_frame, text='', foreground='#555', wraplength=900, justify='left')
        self.jp_status.pack(fill='x')
        self.jt_up_text = self._textbox(self.job_frame, 6)
        self.jt_up_text.pack(fill='x')

        s3 = section('3. For you to look at - these need you (or another tool) to fix')
        self.jt_look = ttk.Treeview(s3, columns=('imp', 'what', 'todo'), show='tree headings', height=5)
        self.jt_look.heading('#0', text='Item / set')
        self.jt_look.column('#0', width=220)
        for c, h, w in (('imp', 'Importance', 90), ('what', 'What', 90), ('todo', 'What to do', 460)):
            self.jt_look.heading(c, text=h)
            self.jt_look.column(c, width=w, anchor='w')
        for lv, col in LEVEL_COLOR.items():
            self.jt_look.tag_configure(lv, foreground=col if lv != 'info' else '#666')
        self.jt_look.pack(fill='x', expand=True)
        nb_ = ttk.Frame(self.job_frame)
        nb_.pack(fill='x', pady=(4, 0))
        self.job_missing = ttk.Label(nb_, text='', foreground='#666')
        self.job_missing.pack(side='left')
        ttk.Button(nb_, text='Show the list', command=lambda: self.show_problems('missing')).pack(side='left', padx=6)
        s4 = section('4. Add features - Doom gear, Obi, Treasure Hunter, a DT key, movement speed and more')
        self.job_feat = ttk.Label(s4, text='', wraplength=720, justify='left')
        self.job_feat.pack(side='left', fill='x', expand=True)
        ttk.Button(s4, text='Healing sets...', command=lambda: self.open_healing(self.cur_job)).pack(side='right', padx=(0, 6))
        ttk.Button(s4, text='Nuking sets...', command=lambda: self.open_nuking(self.cur_job)).pack(side='right', padx=(0, 6))
        ttk.Button(s4, text='Choose features...', command=lambda: self.open_features(self.cur_job)).pack(side='right', padx=6)
        lib_btn = ttk.Button(s4, text='Library switches...', command=lambda: self.open_switches(self.cur_job))
        lib_btn.pack(side='right', padx=(0, 6))
        ToolTip(lib_btn, "For a file on the GSD library (GSD-Include): turn the library's own helpers on or off with a tick - Auto modes, "
                         "countdowns, keep the handbell in, Full Circle first ... Saved into the file's gsd_settings (a backup first).")
        self.cur_job = None
        self.job_ticks = set()          # keys of the ticked rows: ('r', path, old) / ('u', path, set)
        self.job_rowkey = {}            # tree row -> (key, edit)

    def _files_of(self, job):
        r = self.report or {}
        return [f for f in r.get('files', []) if job is None or (f.get('job') or '?') == job]

    def fill_jobs(self):
        """The job list (left) and the default ticks: names with a fix, upgrades from +5 % to +100 % (bigger ones are
        usually missing gear, smaller ones barely matter: untick / tick as you like)."""
        t = self.job_list
        keep = self.cur_job
        t.delete(*t.get_children())
        t.insert('', 'end', iid='__all__', text='★ All jobs')
        r = self.report
        self.job_ticks = set()
        if not r:
            self.show_job()
            return
        jobs = {}
        for f in r['files']:
            jobs.setdefault(f.get('job') or '?', []).append(f)
        for job in sorted(jobs):
            must = sum(1 for f in jobs[job] for p in f['problems'] if prob_level(p) == 'must')
            should = (sum(1 for f in jobs[job] for p in f['problems'] if prob_level(p) == 'should')
                      + sum(len(melee_notes(f)) for f in jobs[job]))
            up = sum(1 for f in jobs[job] for u in f['upgrades'] if 'error' not in u)
            t.insert('', 'end', iid='job:' + job, text=job, values=(must or '', should or '', up or ''),
                     tags=('must',) if must else ('ok',) if not should and not up else ())
            for f in jobs[job]:
                for p in f['problems']:
                    if p['kind'] == 'unknown' and p.get('fix'):
                        self.job_ticks.add(('r', f['path'], p['item']))
                    if p['kind'] == 'setname' and p.get('edit'):
                        self.job_ticks.add(('n', f['path'], p['item']))
                    if p['kind'] == 'feature' and p.get('edit'):
                        self.job_ticks.add(('f', f['path'], p['item']))
                for u in f['upgrades']:
                    if 'error' not in u and (5 <= u['gain'] <= 100 or u.get('dt_fix')):
                        self.job_ticks.add(('u', f['path'], u['set']))
        # files in the folder that the last check-up didn't have (added since): listed too, "new" until Check now
        for job in sorted({checks.job_of(p) or '?' for p in self._unchecked()} - set(jobs)):
            t.insert('', 'end', iid='job:' + job, text=job + '  (new)', values=('', '', 'new'), tags=('new',))
        sel = 'job:' + keep if keep and t.exists('job:' + keep) else '__all__'
        t.selection_set(sel)
        self.show_job()

    def _unchecked(self, job=None):
        """GearSwap files in the folder now that the last check-up didn't read (added since it ran)."""
        done = {os.path.normcase(f['path']) for f in (self.report or {}).get('files', [])}
        files = getattr(self, '_known_files', None) or set(doctor.files_for(self.who.get()))
        return sorted(p for p in files if os.path.normcase(p) not in done
                      and (job is None or (checks.job_of(p) or '?') == job))

    def show_job(self):
        sel = self.job_list.selection()
        key = sel[0] if sel else '__all__'
        if key == '__all__':
            self.cur_job = None
            self.job_frame.pack_forget()
            self.all_frame.pack(fill='both', expand=True)
            self.start_job.set('All jobs')
            self.fill_start()
            return
        self.cur_job = key[4:]
        self.all_frame.pack_forget()
        self.job_frame.pack(fill='both', expand=True)
        self.fill_job_page()

    def _show_job_named(self, job):
        """Open one job's page in the job list (a Start here card's "Show me")."""
        if job and self.job_list.exists('job:' + job):
            self.job_list.selection_set('job:' + job)
            self.show_job()

    def _box(self, key):
        return ON if key in self.job_ticks else OFF

    def fill_job_page(self):
        job = self.cur_job
        files = self._files_of(job)
        self.job_title.config(text=f'{self.who.get()}  -  {job}')
        self.job_do.config(text=f'✔ Do everything for {job}')
        new = [os.path.basename(p) for p in self._unchecked(job)]
        self.job_files.config(text='Files: ' + ', '.join(f"{f['file']} ({f['sets']} sets)" for f in files)
                              + (('  -  ' if files else '') + 'not checked yet: ' + ', '.join(new) + ' (click Check now)'
                                 if new else ''))
        self.job_rowkey = {}
        for t in (self.jt_fix, self.jt_up, self.jt_look):
            t.delete(*t.get_children())
        n_fix = n_up = n_look = n_missing = 0
        for f in files:
            for p in f['problems']:
                if p['kind'] == 'unknown' and p.get('fix'):
                    key = ('r', f['path'], p['item'])
                    row = self.jt_fix.insert('', 'end', text=f"{self._box(key)} {p['item']}", values=(p['fix'], len(p['sets'])))
                    self.job_rowkey[('fix', row)] = (key, (f['path'], ('rename', p['item'], p['fix'])))
                    n_fix += 1
                elif p['kind'] == 'setname' and p.get('edit'):
                    key = ('n', f['path'], p['item'])
                    row = self.jt_fix.insert('', 'end', text=f"{self._box(key)} set {p['item']}: never used", values=(p['fix'], len(p['sets'])))
                    self.job_rowkey[('fix', row)] = (key, (f['path'], tuple(p['edit'])))
                    n_fix += 1
                elif p['kind'] == 'feature' and p.get('edit'):
                    key = ('f', f['path'], p['item'])
                    row = self.jt_fix.insert('', 'end', text=f"{self._box(key)} {p['item']}", values=(p['fix'], ''))
                    self.job_rowkey[('fix', row)] = (key, (f['path'], tuple(p['edit'])))
                    n_fix += 1
                elif p['kind'] == 'ammo' and p.get('fix'):
                    key = ('a', f['path'], p['item'])
                    row = self.jt_fix.insert('', 'end', text=f"{self._box(key)} {p['item']}: takes your {p.get('what', 'gun')} off",
                                             values=('no ammo' if p['fix'] == 'empty' else p['fix'], len(p['sets'])))
                    self.job_rowkey[('fix', row)] = (key, (f['path'], ('slots', p['sets'][0], {'ammo': p['fix']}, job_rules.AMMO_FIX)))
                    n_fix += 1
                elif p['kind'] == 'twice' and p.get('edit'):
                    key = ('t', f['path'], p['sets'][0], p['slot'])
                    row = self.jt_fix.insert('', 'end', text=f"{self._box(key)} {p['item']} twice: {p['sets'][0][5:]}", values=(p['fix'], 1))
                    self.job_rowkey[('fix', row)] = (key, (f['path'], tuple(p['edit'])))
                    n_fix += 1
                elif p['kind'] == 'missing':
                    n_missing += 1
                else:
                    lv = prob_level(p)
                    todo = (make_text(p) or KIND_HELP['nomodeset'][1]) if p['kind'] == 'nomodeset' else KIND_HELP.get(p['kind'], ('', ''))[1]
                    self.jt_look.insert('', 'end', text=p['item'], values=(LEVEL_TEXT[lv], KIND_TEXT.get(p['kind'], p['kind']),
                                        todo + (f"  ({p['detail']})" if p['kind'] == 'broken' else '')),
                                        tags=(lv,))
                    n_look += 1
            for title, lv, what, todo, _sets in melee_notes(f):       # (a melee Bard: sets that cost her TP, DW sets her sub can't use)
                self.jt_look.insert('', 'end', text=title, values=(LEVEL_TEXT[lv], what, todo), tags=(lv,))
                n_look += 1
            for u in sorted(f['upgrades'], key=lambda u: -(u.get('gain') or -1)):
                if 'error' in u:
                    continue
                key = ('u', f['path'], u['set'])
                row = self.jt_up.insert('', 'end', text=f"{self._box(key)} {u['ws']}",
                                        values=(gain_text(u), verdict_u(u) + (' ⚑' if u['gain'] > 100 else ''),
                                                len(u['changes']), nowbest(u)),
                                        tags=('big' if u['gain'] >= 15 else 'small' if u['gain'] < 5 else '',))
                self.job_rowkey[('up', row)] = (key, (f['path'], ('slots', u['set'], u['changes'])), u)
                n_up += 1
        if not n_fix:
            self.jt_fix.insert('', 'end', text='   (none - every name is a real item)')
        if not n_up:
            self.jt_up.insert('', 'end', text='   (none - wsdist found nothing better among your gear)')
        if not n_look:
            self.jt_look.insert('', 'end', text='(nothing)', values=('', '', ''))
        self.job_missing.config(text=f"Not owned: {n_missing} item(s) named in these sets that you don't have - usually "
                                     "nothing to do." if n_missing else "Every item in these sets is one you own.")
        checked = '  '.join(t for t in (doctor.tp_checked_text(f) for f in files) if t)
        self._say(self.jt_up_text, ('Click an upgrade to see exactly what it swaps.  ' if n_up else '') + checked)
        self._jp_fill(files)
        self.job_feat.config(text=self._job_feature_text(job, files))

    def _job_feature_text(self, job, files):
        if not files:
            return ''
        path = files[0]['path']
        try:
            src = open(path, encoding='utf-8', errors='replace').read()
            have = features.read(path)
            sug = features.suggest(job, src, [x['path'] for x in self.loaded_file(path).sets], self.feat_owned(job))
        except Exception:
            return 'Click "Choose features..." to see them.'
        sug = {k: v for k, v in sug.items() if k not in have}
        out = []
        if have:
            out.append('In ' + os.path.basename(path) + ': ' + ', '.join(features.BY_KEY[k]['title'] for k in have if k in features.BY_KEY) + '.')
        if sug:
            out.append('★ Suggested: ' + ', '.join(f"{features.BY_KEY[k]['title']} ({v})" for k, v in list(sug.items())[:4])
                       + (f' and {len(sug) - 4} more' if len(sug) > 4 else '') + '.')
        real = real_fights.summary(self.who.get(), os.path.dirname(path), job)
        if real:
            out.append(real)
        am = features.am_sets([x['path'] for x in self.loaded_file(path).sets])
        if am:
            out.append(features.am_words([x['path'] for x in self.loaded_file(path).sets]))
        return '  '.join(out) or 'Nothing suggested - "Choose features..." shows them all.'

    def _job_tick(self, e):
        t = e.widget
        row = t.identify_row(e.y)
        part = 'fix' if t is self.jt_fix else 'up'
        rec = self.job_rowkey.get((part, row))
        if not rec or t.identify_column(e.x) != '#0':
            return
        key = rec[0]
        if key in self.job_ticks:
            self.job_ticks.discard(key)
        else:
            self.job_ticks.add(key)
        txt = t.item(row, 'text')
        t.item(row, text=self._box(key) + txt[1:])

    # ---- the numbers a set must have, on the job page ----
    def _jp_fill(self, files):
        """Every set of this job's files the Doctor judges, plainest first: 'MyChar_Pld_Gear.lua: sets.Enmity'."""
        self.jp_map = {}
        for f in files:
            try:
                ld = self.loaded_file(f['path'])
                names = self._sim_sets(ld)
            except Exception:
                continue
            for p in names:
                label = (f"{f['file']}: " if len(files) > 1 else '') + p
                self.jp_map[label] = (f['path'], p)
        self.jp_set.configure(values=list(self.jp_map))
        if self.jp_set.get() not in self.jp_map:
            self.jp_set.set('')
            for v in self.jp_vals.values():
                v.set(0)
        self.jp_status.config(text='Pick a set (or click an upgrade above), type what it must have, then Save: a PLD\'s tank sets and idle sets are planned again '
                                   'at once; weapon skill and TP sets at the next Check now. 0 = no limit.')

    def _jp_pick(self, path, set_path):
        for label, (p, sp) in self.jp_map.items():
            if p == path and sp == set_path:
                self.jp_set.set(label)
                self._jp_load()
                return

    def _jp_load(self):
        pick = self.jp_map.get(self.jp_set.get())
        if not pick:
            return
        t = self.dt_target(*pick) or {}
        for k, v in self.jp_vals.items():
            v.set(int(t.get(k) or 0))
        if not t.get('meva'):                      # (nothing saved: suggested from the check-up's enemy, Settings)
            m = content_targets.meva_for(self.cfg.get('enemy'), pick[1])
            if m:
                self.jp_vals['meva'].set(m)

    def _jp_save(self, clear=False):
        pick = self.jp_map.get(self.jp_set.get())
        if not pick:
            self.jp_status.config(text='Pick a set first.')
            return
        path, set_path = pick
        t = {}
        if not clear:
            for k, v in self.jp_vals.items():
                try:
                    t[k] = max(0, min(TARGET_TOP.get(k, 50), int(v.get())))
                except (tk.TclError, ValueError):
                    t[k] = 0
            old = self.dt_target(path, set_path) or {}
            t.update({k: old[k] for k in ('main', 'sub') if old.get(k)})
        else:
            for v in self.jp_vals.values():
                v.set(0)
        self.set_dt_target(path, set_path, t or None)
        target = self.dt_target(path, set_path) or {}
        job = checks.job_of(path)
        sub = self.cfg['subs'].get(job, DEFAULT_SUB.get(job, 'WAR'))
        self.jp_status.config(text=f'Planning {set_path} again ...')

        def work():
            try:
                ups = doctor.replan(self.who.get(), path, set_path, sub, target)
                self.after(0, lambda: self._jp_done(path, set_path, ups))
            except Exception as e:
                self.after(0, lambda e=e: self.jp_status.config(text=f'Could not plan it: {e}'))
        threading.Thread(target=work, daemon=True).start()

    def _jp_done(self, path, set_path, ups):
        if ups is None:
            self.jp_status.config(text=f'Saved for {set_path}. It\'s a set wsdist judges: the next Check now uses your numbers (or open it in Build a set now).')
            return
        r = self.report or {}
        for f in r.get('files', []):
            if f['path'] == path:
                f['upgrades'] = [u for u in f['upgrades'] if u.get('set') != set_path] + ups
        try:
            json.dump(r, open(os.path.join(doctor.DATA, f"report_{self.who.get()}.json"), 'w', encoding='utf-8'), indent=1)
        except OSError:
            pass
        keep = self.jp_set.get()
        self.fill_job_page()
        self.jp_set.set(keep)
        self._jp_load()
        if ups:
            u = ups[0]
            self.jp_status.config(text=f"{set_path}: {u['best_text']}" + (f"  ({u['notes'][-1]})" if u['notes'] and 'short of' in u['notes'][-1] else '')
                                  + '. It is in the list above, ticked when you tick it.')
        else:
            self.jp_status.config(text=f'{set_path}: your set already has the best your gear can do with these numbers.')

    def _job_up_detail(self):
        sel = self.jt_up.selection()
        rec = self.job_rowkey.get(('up', sel[0])) if sel else None
        if not rec:
            return
        key, (path, edit), u = rec
        self._jp_pick(path, u['set'])
        now = self.set_gear(path, u['set'])
        where = self.item_bags()
        lines = [f"{verdict_u(u)}: {gain_text(u)} {gain_words(u)} ({nowbest(u)})  -  "
                 f"{os.path.basename(path)}, {u['set']}"]
        if dt_words(u):
            lines.append(dt_words(u))
        for slot, new in u['changes'].items():
            bag, new = where.get(item_name(new).lower()), fixer.item_text(new)      # (one of his two copies: with its augments)
            lines.append(f"  {SLOT_TEXT.get(slot, slot):<7} {now.get(slot) or '(empty)'}  ->  {new}" + (f"   (in your {bag})" if bag else ''))
        if u['gain'] > 100:
            lines.append(BIG_GAIN_NOTE)
        self._say(self.jt_up_text, '\n'.join(lines))

    def _job_up_dt(self):
        sel = self.jt_up.selection()
        rec = self.job_rowkey.get(('up', sel[0])) if sel else None
        if rec:
            self.open_build(rec[1][0], rec[2]['set'])
        else:
            self.open_build(None, None)

    def _upg_dt(self):
        sel = self.upg.selection()
        u = self.info.get(('u', sel[0])) if sel else None
        if u and sel[0] in self.rows:
            self.open_build(self.rows[sel[0]][0], u['set'])
        else:
            self.open_build(None, None)

    def _job_up_grid(self):
        sel = self.jt_up.selection()
        rec = self.job_rowkey.get(('up', sel[0])) if sel else None
        if rec:
            self.show_upgrade_for(rec[1][0], rec[2]['set'])

    def _ticked_edits(self, job, part=None):
        """{path: [edits]} for the ticked rows of one job (None = all jobs); part 'fix' / 'up' / None = both."""
        by_file = {}
        for f in self._files_of(job):
            if part in (None, 'fix'):
                for p in f['problems']:
                    if p['kind'] == 'unknown' and p.get('fix') and ('r', f['path'], p['item']) in self.job_ticks:
                        by_file.setdefault(f['path'], []).append(('rename', p['item'], p['fix']))
                    if p['kind'] == 'setname' and p.get('edit') and ('n', f['path'], p['item']) in self.job_ticks:
                        by_file.setdefault(f['path'], []).append(tuple(p['edit']))
                    if p['kind'] == 'feature' and p.get('edit') and ('f', f['path'], p['item']) in self.job_ticks:
                        by_file.setdefault(f['path'], []).append(tuple(p['edit']))
                    if p['kind'] == 'twice' and p.get('edit') and ('t', f['path'], p['sets'][0], p['slot']) in self.job_ticks:
                        by_file.setdefault(f['path'], []).append(tuple(p['edit']))
                    if p['kind'] == 'ammo' and p.get('fix') and ('a', f['path'], p['item']) in self.job_ticks:
                        by_file.setdefault(f['path'], []).extend(('slots', s, {'ammo': p['fix']}, job_rules.AMMO_FIX) for s in p['sets'])
            if part in (None, 'up'):
                for u in f['upgrades']:
                    if 'error' not in u and ('u', f['path'], u['set']) in self.job_ticks:
                        by_file.setdefault(f['path'], []).append(('slots', u['set'], u['changes']))
        return by_file

    def do_job_part(self, job, part):
        by_file = self._ticked_edits(job, part)
        if not by_file:
            messagebox.showinfo('GearSwap Doctor', 'Nothing ticked there. Click the boxes of the rows you want first.')
            return
        self._apply(by_file)

    def do_everything(self, job):
        """Every ticked misspelled name and upgrade of this job (None = all jobs), in one go - after the list of changes."""
        by_file = self._ticked_edits(job, None)
        if not by_file:
            messagebox.showinfo('GearSwap Doctor', 'Nothing to do' + (f' for {job}' if job else '') + ': no misspelled names to '
                                'fix and no ticked upgrades.')
            return
        self._apply(by_file)

    def _card(self, level, title, text, buttons=()):
        """One line of the to-do list: a coloured bar, what it is, why, and buttons for the next step."""
        row = tk.Frame(self.start_cards, background='#ffffff', bd=1, relief='solid', highlightthickness=0)
        row.pack(fill='x', padx=2, pady=4)
        tk.Frame(row, background=LEVEL_COLOR.get(level, '#999'), width=8).pack(side='left', fill='y')
        bar = tk.Frame(row, background='#ffffff')           # (before the text: the buttons keep their room, the text wraps to what is left)
        bar.pack(side='right', padx=10)
        for label, cmd in buttons:
            ttk.Button(bar, text=label, command=cmd).pack(side='left', padx=3)
        body = tk.Frame(row, background='#ffffff')
        body.pack(side='left', fill='both', expand=True, padx=10, pady=8)
        tag = {'must': 'MUST FIX', 'should': 'SHOULD FIX', 'info': 'JUST SO YOU KNOW', 'good': 'UPGRADE'}.get(level, '')
        tk.Label(body, text=tag, background='#ffffff', foreground=LEVEL_COLOR.get(level, '#999'),
                 font=('Segoe UI', 8, 'bold')).pack(anchor='w')
        wrap = [tk.Label(body, text=title, background='#ffffff', font=('Segoe UI', 11, 'bold'), anchor='w', justify='left', wraplength=600)]
        wrap[0].pack(anchor='w')
        if text:
            wrap.append(tk.Label(body, text=text, background='#ffffff', foreground='#444', anchor='w', justify='left', wraplength=600))
            wrap[1].pack(anchor='w', pady=(2, 0))
        body.bind('<Configure>', lambda e: [w.config(wraplength=max(200, e.width - 6)) for w in wrap if w.winfo_exists()])

    def fill_start(self):
        for w in self.start_cards.winfo_children():
            w.destroy()
        r, who = self.report, self.who.get()
        if not r:
            self.start_head.config(text=f'{who}: not checked yet')
            self.start_sub.config(text='Click Check now (top left). It takes a minute or two and changes nothing - then this page '
                                       'tells you what to do, most important first.')
            self._card('info', 'Step 1: click Check now', 'GearSwap Doctor reads every GearSwap file of this character, '
                       'checks every set against the gear you own, and asks wsdist for better weapon skill sets.',
                       [('Check now', self.run_check)])
            return
        jobs = sorted({f.get('job') for f in r['files'] if f.get('job')})
        self.start_job.configure(values=['All jobs'] + jobs)
        pick = self.start_job.get()
        files = [f for f in r['files'] if pick == 'All jobs' or f.get('job') == pick]
        r = dict(r, files=files)
        probs = [(f, p) for f in r['files'] for p in f['problems']]
        by = {}
        for f, p in probs:
            by.setdefault(p['kind'], []).append((f, p))
        ups = sorted(((f, u) for f in r['files'] for u in f['upgrades'] if 'error' not in u), key=lambda x: -x[1]['gain'])
        bell_must = [(f, p) for f, p in by.get('bellammo', []) if prob_level(p) == 'must']      # (covered ones: info, not counted)
        must = len(by.get('broken', [])) + len(by.get('unknown', [])) + len(bell_must) + len(by.get('feature', []))
        self.start_head.config(text=f'{who}: ' + ('everything works' if not must else f'{must} thing(s) to fix first'))
        self.start_sub.config(text=f"Checked {ago(r['time'])}. {len(r['files'])} GearSwap files. Most important first; each line "
                                   "has a button for the next step. Nothing is changed until you click Apply / Fix.")
        # bags out of date
        bt = r.get('bags_time')
        if not bt:
            self._card('should', "Your bags aren't known", "GearSwap Doctor reads what you own from the findAll addon (or "
                       "Steward). Without it, it can't tell what you own or find upgrades. In game: //lua load findall, then "
                       "log in on this character.", [])
        elif time.time() - bt > 3 * 86400:
            self._card('info', f'Your bags were saved {ago(bt)}', 'Log in on this character (findAll / Steward save the '
                       'bags) and click Check now, so the list matches what you have today.', [('Check now', self.run_check)])
        # 1. broken
        if by.get('broken'):
            files = sorted({f['file'] for f, p in by['broken']})
            self._card('must', f"{len(by['broken'])} set(s) or file(s) don't work in game", KIND_HELP['broken'][0] + ' In: '
                       + ', '.join(files[:6]) + (' ...' if len(files) > 6 else ''), [('Show me', lambda: self.show_problems('broken'))])
        # 2. misspelled
        if by.get('ammo'):
            def fix_ammo(found=by['ammo']):
                edits = {}
                for f, p in found:
                    if p.get('fix'):
                        edits.setdefault(f['path'], []).extend(('slots', s, {'ammo': p['fix']}, job_rules.AMMO_FIX) for s in p['sets'])
                self._apply(edits)
            n_sets = sum(len(p['sets']) for f, p in by['ammo'])
            if all(p.get('what') == 'instrument' for f, p in by['ammo']):
                self._card('must', f"{n_sets} set(s) take your instrument off", KIND_HELP['ammo_brd'][0], [('Take the ammo off', fix_ammo)])
            else:
                self._card('must', f"{n_sets} set(s) take your gun off", KIND_HELP['ammo'][0], [('Put bullets back', fix_ammo)])
        # a GEO handbell set that loses the bell to ammo: a must only where nothing else empties the ammo; in a GSD-library file
        # ('covered') the library already does it in game, so that card is just so you know
        bell_info = [(f, p) for f, p in by.get('bellammo', []) if prob_level(p) != 'must']
        for found, lv, title in ((bell_must, 'must', f"{len(bell_must)} handbell set(s) lose the bell to ammo"),
                                 (bell_info, 'info', f"{len(bell_info)} handbell set(s) name ammo (the library empties it in game)")):
            if not found:
                continue
            def fix_bell(found=found):
                by_f = {}
                for f, p in found:
                    if p.get('edit'):
                        by_f.setdefault(f['path'], []).append(tuple(p['edit']))
                if by_f:
                    self._apply(by_f)
            text = KIND_HELP['bellammo'][0] + (' Your GSD library already empties the ammo in game, so the fix only makes the file '
                                               'say it too.' if lv == 'info' else '')
            self._card(lv, title, text, [('Fix the ammo', fix_bell), ('Show me', lambda: self.show_problems('bellammo'))])
        order = [(f, f['hp_order']) for f in r['files'] if f.get('hp_order')]
        if order:
            def fix_order(found=order):
                self._apply({f['path']: [('priority', sp, pr) for sp, pr in o.items()] for f, o in found})
            n_sets = sum(len(o) for f, o in order)
            self._card('should', f"{n_sets} Paladin set(s) can lose HP as they go on", HP_ORDER_HELP, [('Put HP gear on first', fix_order)])
        names_ = [(f, p) for f, p in by.get('setname', []) if p.get('edit')]
        if names_:
            def fix_names(found=names_):
                by_f = {}
                for f, p in found:
                    by_f.setdefault(f['path'], []).append(tuple(p['edit']))
                self._apply(by_f)
            ex = ', '.join(f"{p['item']} -> {p['fix']}" for f, p in names_[:3])
            self._card('must', f"{len(names_)} set name(s) GearSwap never uses", KIND_HELP['setname'][0] + f' For example: {ex}.',
                       [('Fix the set names', fix_names), ('Show me', lambda: self.show_problems('setname'))])
        feats = [(f, p) for f, p in by.get('feature', []) if p.get('edit')]
        if feats:
            def fix_feats(found=feats):
                by_f = {}
                for f, p in found:
                    by_f.setdefault(f['path'], []).append(tuple(p['edit']))
                self._apply(by_f)
            ex = '; '.join(f"{f['file']}: {p['item']} {p['detail']}" for f, p in feats[:2])
            self._card('must', f"{len(feats)} feature(s) saved wrong", KIND_HELP['feature'][0] + f' {ex}.',
                       [('Fix', fix_feats), ('Show me', lambda: self.show_problems('feature'))])
        fixable = [(f, p) for f, p in by.get('unknown', []) if p.get('fix')]
        if by.get('unknown'):
            ex = ', '.join(f"{p['item']} -> {p['fix']}" for f, p in fixable[:3])
            self._card('must', f"{len(by['unknown'])} item name(s) are misspelled", KIND_HELP['unknown'][0]
                       + (f' For example: {ex}.' if ex else ''),
                       ([(f'Fix all {len(fixable)}', self.fix_all_misspelled)] if fixable else []) + [('Show me', lambda: self.show_problems('unknown'))])
        # 3. upgrades
        for f, u in ups[:3]:
            n = len(u['changes'])
            by_need = u.get('kind') in ('idle', 'pet', 'pld', 'jobset')       # (judged by what the set is for, not by wsdist's damage)
            self._card('good', f"{u['ws']}: {verdict_u(u).lower()} ({gain_text(u)} {'faster to a weapon skill' if u.get('kind') == 'tp' else 'better for its job' if by_need else 'damage'}) in {f['file']}",
                       (f"A better set for what it is for, from gear you already own: {n} item(s) change " if by_need else
                        f"wsdist found a better set from gear you already own: {n} item(s) change ")
                       + f"({', '.join(item_name(v) for v in list(u['changes'].values())[:4])}{' ...' if n > 4 else ''}). "
                       + (f"{nowbest(u)}." if by_need else f"{'Time to a weapon skill' if u.get('kind') == 'tp' else 'Average damage'}: {nowbest(u)}.")
                       + (' ' + BIG_GAIN_NOTE if u['gain'] > 100 and not by_need else ''),
                       [('Look', lambda f=f, u=u: self.show_upgrade_for(f['path'], u['set'])),
                        ('Apply this', lambda f=f, u=u: self._apply({f['path']: [('slots', u['set'], u['changes'])]}))])
        if len(ups) > 3:
            self._card('good', f'{len(ups) - 3} more upgrade(s)', 'Smaller ones, or for weapon skills you may use less. '
                       'The Upgrades tab lists them all with how big each gain is.', [('Open Upgrades', lambda: self.nb.select(self.tab_upgrades))])
        # 4. should fix
        for kind, title in (('stored', "item(s) are in storage, so GearSwap can't use them"), ('slot', 'item(s) are in the wrong slot'),
                            ('job', "item(s) can't be worn by this job"), ('augment', "item(s) stay off: the set names augments you don't have"), ('noset', 'nuking job(s) with no nuke set'),
                            ('filename', 'file(s) GearSwap never loads (wrong file name)')):
            if by.get(kind):
                names = sorted({p['item'] for f, p in by[kind]})
                means, todo = KIND_HELP.get(kind, ('', ''))
                self._card('should', f"{len(by[kind])} {title}", means + ' ' + todo
                           + ' Items: ' + ', '.join(names[:6]) + (' ...' if len(names) > 6 else ''),
                           [('Show me', lambda k=kind: self.show_problems(k))])
        if by.get('twice'):                        # one ring / earring owned, named in both slots
            twins = by['twice']
            can = [(f, p) for f, p in twins if p.get('edit')]

            def fix_twice(found=can):
                by_f = {}
                for f, p in found:
                    by_f.setdefault(f['path'], []).append(tuple(p['edit']))
                self._apply(by_f)
            names = sorted({p['item'] for f, p in twins})
            self._card('should', f"{len(twins)} set(s) wear one ring or earring twice", KIND_HELP['twice'][0] + ' Items: ' + ', '.join(names[:6])
                       + (' ...' if len(names) > 6 else '') + '.',
                       ([(f'Fix {len(can)}', fix_twice)] if can else []) + [('Show me', lambda: self.show_problems('twice'))])
        if by.get('nomodeset'):                    # modes the file offers with no set behind them
            ex = next((p for f, p in by['nomodeset'] if make_text(p)), by['nomodeset'][0][1])
            n = len(by['nomodeset'])
            self._card('should', f"{n} mode(s) have no set behind them", f"{n} mode(s) have no set, so pressing them (or Auto picking "
                       f"them) changes nothing. For example: {ex['item']}" + (f": {make_text(ex)}." if make_text(ex) else '.'),
                       [('Show me', lambda: self.show_problems('nomodeset'))])
        for f in r['files']:                       # (#25) a BLU file judged with wsdist's assumed blue spells
            if f.get('blu_note'):
                self._card('info', f"{f['file']}: your BLU spells aren't saved", f['blu_note'], [])
        for f in r['files']:                       # a melee Bard's file: what costs her TP while she fights
            for title, lv, what, todo, _sets in melee_notes(f):
                self._card(lv, f"{f['file']}: {title}", todo,
                           [('Show me', lambda j=f.get('job'): self._show_job_named(j))] if f.get('job') else [])
        # 5. just so you know
        if by.get('missing'):
            self._card('info', f"{len(by['missing'])} item(s) named in your sets that you don't own", KIND_HELP['missing'][1],
                       [('Show the list', lambda: self.show_problems('missing'))])
        for tid, title, text in settings_tips(self.cfg):     # (settings saved before the math fixes: what to change)
            self._card('info', title, text, [('Open Settings', lambda: self.nb.select(self.tab_cfg)),
                                             ('Got it', lambda t=tid: self.hide_tip(t))])
        if pick == 'All jobs' and r['files']:
            self._card('info', 'Or work one job at a time', 'Click a job on the left: its misspelled names, upgrades and the '
                       'things to look at, each with ticks, and "Do everything for" that job.', [])
        if not probs and not ups:
            self._card('good', 'All good', 'Every set loads, every item is real and wearable, and wsdist found nothing better '
                       'among the gear you own.', [])

    def hide_tip(self, tid):
        """Got it on a Settings tip: it stays hidden (saved), even if that setting is left as it is."""
        self.cfg['tips_hidden'] = sorted(set(self.cfg.get('tips_hidden') or ()) | {tid})
        save_settings({'tips_hidden': self.cfg['tips_hidden']})
        self.fill_start()

    def show_problems(self, kind=None):
        """Problems tab showing only that kind (Start here's "Show me")."""
        for k, v in self.kind_on.items():
            v.set(kind is None or k == kind)
        self.only_fix.set(False)
        self.fill_problems()
        for fid in self.prob.get_children():
            self.prob.item(fid, open=True)
        self.nb.select(self.tab_problems)

    def fix_all_misspelled(self):
        """Tick every misspelled name that has a fix, then the usual confirm list."""
        self.show_problems('unknown')
        by_file = {}
        for row, (path, edit) in self.rows.items():
            if edit[0] == 'rename':
                by_file.setdefault(path, []).append(edit)
        if by_file:
            self._apply(by_file)

    def show_upgrade_for(self, path, set_path):
        self.nb.select(self.tab_upgrades)
        for row, (pth, edit) in self.rows.items():
            if edit[0] == 'slots' and pth == path and edit[1] == set_path:
                self.upg.see(row)
                self.upg.selection_set(row)
                self.show_upgrade()
                break

    def show_guide(self):
        w = tk.Toplevel(self)
        w.title('How to use GearSwap Doctor')
        w.geometry('820x560')
        t = tk.Text(w, wrap='word', font=('Segoe UI', 10), padx=12, pady=10)
        t.insert('1.0', GUIDE)
        t.config(state='disabled')
        t.pack(fill='both', expand=True)
        ttk.Button(w, text='Close', command=w.destroy).pack(pady=6)

    # ------------------------------------------------------------------ Add features
    # His request 2026-10-30: "add a suggestion, that will let the user add relevant features or suggested features to
    # the gearswap. make sure that it has a full suite of options. then this app should be able to implement them
    # within the gearswap". Left: the features (★ suggested, with why); right: what it does and its options (his own
    # gear in the lists); then "Add ticked features to this file" (features.py writes one block at the end of the file).
    def _features_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_feat = tab
        self.nb.add(tab, text='★ Add features')
        top = ttk.Frame(tab)
        top.pack(fill='x')
        ttk.Label(top, text='GearSwap file').pack(side='left')
        self.feat_file = SearchCombo(top, state='readonly', width=34)
        self.feat_file.pack(side='left', padx=6)
        self.feat_file.bind('<<ComboboxSelected>>', lambda e: self.feat_load())
        self.feat_style = ttk.Label(top, text='', foreground='#555')
        self.feat_style.pack(side='left', padx=6)
        b = ttk.Button(top, text='☑ Tick the suggested ones', command=self.feat_tick_suggested)
        b.pack(side='right')
        ToolTip(b, 'Ticks every feature marked ★ (suggested for this job and your gear). Nothing changes in the file yet.')
        ttk.Label(tab, text='Click a feature to see what it does and set its options. Click its box (or press Space) to '
                            'tick it. ★ = suggested for this job and your gear. Your own GearSwap rules stay as they are: '
                            'the features run after them and add their gear on top.',
                  foreground='#555', wraplength=1100, justify='left').pack(anchor='w', pady=(4, 6))
        pw = ttk.PanedWindow(tab, orient='horizontal')
        pw.pack(fill='both', expand=True)
        left = ttk.Frame(pw)
        t = ttk.Treeview(left, columns=('why', 'state'), show='tree headings', selectmode='browse')
        t.heading('#0', text='Feature')
        t.column('#0', width=250)
        t.heading('why', text='Suggested because')
        t.column('why', width=210)
        t.heading('state', text='In this file')
        t.column('state', width=100)
        t.tag_configure('sug', foreground='#2e7d32')
        t.tag_configure('group', font=('Segoe UI', 9, 'bold'))
        sb = ttk.Scrollbar(left, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        t.bind('<Button-1>', self._feat_click)
        t.bind('<space>', lambda e: self._feat_toggle(self.feat_cur))
        t.bind('<<TreeviewSelect>>', lambda e: self.feat_show())
        self.feat_tree = t
        pw.add(left, weight=3)
        right = ttk.Frame(pw, padding=(10, 0, 0, 0))
        pw.add(right, weight=4)
        def place(e, done=[]):                                # the list left, the options right (once, when shown)
            if not done and e.width > 900:
                done.append(1)
                pw.sashpos(0, min(600, e.width - 540))
        pw.bind('<Configure>', place)
        self.feat_title = ttk.Label(right, text='', font=('Segoe UI', 12, 'bold'))
        self.feat_title.pack(anchor='w')
        self.feat_what = ttk.Label(right, text='', wraplength=500, justify='left')
        self.feat_what.pack(anchor='w', pady=(2, 4))
        self.feat_note = ttk.Label(right, text='', wraplength=500, justify='left', foreground='#b36b00')
        self.feat_note.pack(anchor='w')
        self.feat_cmds = ttk.Label(right, text='', justify='left', foreground='#2e5c8a', font=MONO, wraplength=500)
        self.feat_cmds.pack(side='bottom', anchor='w')
        # (scrolls: Aftermath has gear lists for each level)
        holder = ttk.Frame(right)
        holder.pack(fill='both', expand=True, pady=6)
        canvas = tk.Canvas(holder, highlightthickness=0)
        bar = ttk.Scrollbar(holder, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        self.feat_opts = ttk.LabelFrame(canvas, text='Options', padding=8)
        canvas.create_window((0, 0), window=self.feat_opts, anchor='nw')
        self.feat_opts.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Enter>', lambda e: canvas.bind_all('<MouseWheel>', lambda ev: canvas.yview_scroll(-1 if ev.delta > 0 else 1, 'units')))
        canvas.bind('<Leave>', lambda e: canvas.unbind_all('<MouseWheel>'))
        for button, step in (('<Button-4>', -1), ('<Button-5>', 1)):   # (Linux's mouse wheel)
            self.feat_opts.bind(button, lambda e, n=step: canvas.yview_scroll(n, 'units'))
            canvas.bind(button, lambda e, n=step: canvas.yview_scroll(n, 'units'))
        bottom = ttk.Frame(tab)
        bottom.pack(fill='x', pady=(6, 0))
        b1 = ttk.Button(bottom, text='✔ Add ticked features to this file', style='Big.TButton', command=self.feat_apply)
        b1.pack(side='left')
        ToolTip(b1, 'Writes the ticked features into the GearSwap file (and takes out the ones you unticked). You see '
                    'the list first; the file is backed up and checked before it is written.')
        ttk.Button(bottom, text='Take them all out of this file', command=self.feat_remove).pack(side='left', padx=8)
        ttk.Button(bottom, text='Show the code it adds', command=self.feat_code).pack(side='left')
        self.feat_status = ttk.Label(bottom, text='', foreground='#555', wraplength=560, justify='left')
        self.feat_status.pack(side='left', padx=10)
        self.feat_conf, self.feat_paths, self.feat_sug, self.feat_src, self.feat_sets = {}, {}, {}, '', []
        self.feat_have, self.feat_path, self.feat_cur, self.feat_job = set(), None, None, None
        self._owned_cache = {}
        self._feat_dirty = True
        self.nb.bind('<<NotebookTabChanged>>', lambda e: self.feat_load() if self._feat_dirty and
                     str(self.nb.select()) == str(self.tab_feat) else None, add='+')

    def feat_owned(self, job, force=False):
        """The gear this character owns that the job can wear (from the saved bags). Without force, nothing until the
        item list is loaded (it loads in the background at start)."""
        if self.items is None and not force:
            return []
        p = os.path.join(doctor.DATA, f'bags_{self.who.get()}.json')
        try:
            stamp = os.path.getmtime(p)
        except OSError:
            return []
        key = (self.who.get(), job, stamp, checks.USE_STORED)
        if key not in self._owned_cache:
            if self.items is None:
                self.items = checks.Items()
            try:
                snap = json.load(open(p, encoding='utf-8'))
            except (OSError, ValueError):
                return []
            self._owned_cache[key] = features.owned_items(self.items, doctor.snap_bags(snap), job)
        return self._owned_cache[key]

    def feat_fill_files(self):
        files = doctor.files_for(self.who.get())
        self.feat_paths = {os.path.basename(f): f for f in files}
        names = list(self.feat_paths)
        self.feat_file.configure(values=names)
        if names and self.feat_file.get() not in names:
            self.feat_file.set(names[0])
        if not names:
            self.feat_file.set('')
        self._feat_dirty = True
        if str(self.nb.select()) == str(self.tab_feat):
            self.feat_load()

    # ---- the GSD library's switches for one job file ----
    def _gsd_files(self, job):
        """This job's GearSwap files that are on GSD-Include (the checked ones, then any added since the check-up)."""
        out = []
        for p in [f['path'] for f in self._files_of(job)] + list(self._unchecked(job)):
            try:
                if p in out:
                    continue
                src = open(p, encoding='utf-8', errors='replace').read()
                mask = fixer._code_positions(src)
                # (only a real include counts: "-- include('GSD-Include.lua')" left in a comment doesn't make it a GSD file - review 2026-12-24)
                if any(mask[m.start()] for m in re.finditer(r"""include\(\s*['"]GSD-Include""", src)):
                    out.append(p)
            except OSError:
                pass
        return out

    def open_switches(self, job, path=None):
        """A small window: the library switches that apply to this job, what each does, its default and what the file has now; Save
        writes only the changed ones into the file's gsd_settings (confirm list, backup and load check as every change)."""
        files = [path] if path else self._gsd_files(job)
        if not files:
            messagebox.showinfo('GearSwap Doctor', f"No {job or ''} file here is on the GSD library (GSD-Include), so it has no library "
                                'switches. Convert it on the Create tab (GSD library) first.')
            return None
        old = getattr(self, 'sw_win', None)
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                pass
        w = tk.Toplevel(self)
        self.sw_win = w
        w.title(f'Library switches - {job}')
        w.geometry('900x640')
        w.transient(self)
        top = ttk.Frame(w, padding=(10, 8))
        top.pack(fill='x')
        ttk.Label(top, text='File:').pack(side='left')
        self.sw_file = ttk.Combobox(top, values=files, state='readonly', width=80)
        self.sw_file.set(files[0])
        self.sw_file.pack(side='left', padx=6)
        self.sw_file.bind('<<ComboboxSelected>>', lambda e: self._switches_fill(job))
        ttk.Label(w, text='Tick or pick, then Save. Only what you change is written (into gsd_settings at the top of the file); a switch put '
                          'back on its default is taken out of the file. In game: //gs reload afterwards.',
                  foreground='#555', wraplength=860, justify='left').pack(anchor='w', padx=10)
        self.sw_body = ttk.Frame(w, padding=(10, 6))
        self.sw_body.pack(fill='both', expand=True)
        bar = ttk.Frame(w, padding=(10, 0, 10, 10))
        bar.pack(fill='x')
        ttk.Button(bar, text='Save', style='Big.TButton', command=lambda: self._switches_save(job)).pack(side='left')
        ttk.Button(bar, text='Close', command=w.destroy).pack(side='left', padx=6)
        self._switches_fill(job)
        return w

    def _switches_fill(self, job):
        """The rows for the file picked: each switch with its choice as the file has it now."""
        for c in self.sw_body.winfo_children():
            c.destroy()
        path = self.sw_file.get()
        self.sw_written = {}
        self.sw_vars = {}
        try:
            written = fixer.read_settings(open(path, encoding='utf-8', errors='replace').read()) or {}
        except OSError:
            written = {}
        except fixer.EditError as e:
            # (a hand-written table the window can't read safely: say why and offer nothing to change, rather than show defaults
            # that aren't what the file really uses)
            self.sw_refused = str(e)
            ttk.Label(self.sw_body, text="This file's switches can't be changed here: " + str(e), foreground='#c0392b',
                      wraplength=840, justify='left').grid(row=0, column=0, sticky='w')
            return
        self.sw_refused = None
        self.sw_written = written
        for r, sw in enumerate(switches_for(job)):
            now = switch_choice(sw, written.get(sw['key']))
            labels = [c[0] for c in sw['choices']]
            if now is None:                          # (something the window can't show: left exactly as it is)
                ttk.Label(self.sw_body, text=sw['title']).grid(row=r, column=0, sticky='w')
                ttk.Label(self.sw_body, text=f"in the file: {written[sw['key']][:40]} (kept)", foreground='#666').grid(row=r, column=1, sticky='w')
            elif len(labels) == 2 and labels[1] in ('On', 'Off'):
                on_is = 1 if labels[1] == 'On' else 0          # (which choice the tick means: On for a switch that is off by default)
                v = tk.BooleanVar(value=(now == on_is))
                self.sw_vars[sw['key']] = (v, lambda v=v, on_is=on_is: on_is if v.get() else 1 - on_is)
                ttk.Checkbutton(self.sw_body, text=sw['title'], variable=v).grid(row=r, column=0, sticky='w')
                ttk.Label(self.sw_body, text='default: ' + ('on' if labels[0].startswith('On') else 'off'),
                          foreground='#666').grid(row=r, column=1, sticky='w')
            else:
                v = tk.StringVar(value=labels[now])
                self.sw_vars[sw['key']] = (v, lambda v=v, labels=labels: labels.index(v.get()) if v.get() in labels else 0)
                ttk.Label(self.sw_body, text=sw['title']).grid(row=r, column=0, sticky='w')
                ttk.Combobox(self.sw_body, values=labels, textvariable=v, state='readonly', width=26).grid(row=r, column=1, sticky='w')
            ttk.Label(self.sw_body, text=sw['means'], foreground='#555', wraplength=520, justify='left').grid(row=r, column=2, sticky='w', padx=(10, 0), pady=1)

    def _switches_save(self, job):
        """Write the switches he changed (nothing else) through the usual Apply: confirm list, backup, load check."""
        path = self.sw_file.get()
        picked = {k: get() for k, (_v, get) in self.sw_vars.items()}
        edits = switch_edits(job, self.sw_written, picked)
        if not edits and getattr(self, 'sw_refused', None):
            messagebox.showinfo('GearSwap Doctor', "Nothing was saved: this file's switches can't be changed here. " + self.sw_refused)
            return False
        if not edits:
            messagebox.showinfo('GearSwap Doctor', 'Nothing changed: every switch is as the file has it.')
            return False
        self._switch_now = {(path, k): v for k, v in (self.sw_written or {}).items()}       # (the confirm list's "Now" column)
        ok = self._apply({path: edits})
        if ok and getattr(self, 'sw_win', None) is not None and self.sw_win.winfo_exists():
            self._switches_fill(job)
        return ok

    def open_features(self, job):
        files = self._files_of(job)
        if files and os.path.basename(files[0]['path']) in self.feat_paths:
            self.feat_file.set(os.path.basename(files[0]['path']))
            self._feat_dirty = True
        self.nb.select(self.tab_feat)
        if self._feat_dirty:
            self.feat_load()

    def feat_load(self):
        self._feat_dirty = False
        t = self.feat_tree
        t.delete(*t.get_children())
        name = self.feat_file.get()
        path = self.feat_paths.get(name)
        self.feat_path = path
        if not path:
            self.feat_style.config(text='No GearSwap files for this character.')
            return
        try:
            self.feat_src = open(path, encoding='utf-8', errors='replace').read()
        except OSError as e:
            self.feat_style.config(text=str(e))
            return
        job = checks.job_of(name)
        self.feat_job = job
        self.feat_sets = [x['path'] for x in self.loaded_file(path).sets]
        owned = self.feat_owned(job, force=True)
        have = features.read(path)
        self.feat_have = {k for k in have if k in features.BY_KEY}
        self.feat_sug = features.suggest(job, self.feat_src, self.feat_sets, owned)
        self.feat_conf = {}
        for f in features.FEATURES:
            d = features.defaults(f, owned, self.feat_sets, job=job)
            if f['key'] in have and isinstance(have[f['key']], dict):
                d.update(have[f['key']])
                d['on'] = True
            else:
                d['on'] = False
            self.feat_conf[f['key']] = d
        sty = features.style_of(self.feat_src)
        self.feat_style.config(text=f"{job or '?'} - " + {'Mote': "a Mote-style file (the features run after Mote's include)",
                                                          'Selindrile': "a Selindrile-style file (the features run after "
                                                                        "Sel-Include)"}.get(sty, 'its own rules (no include)')
                               + ('' if owned else '  -  no saved bags yet: the gear lists are empty (Check now fills them)'))
        for g in features.GROUPS:
            gid = 'g:' + g
            t.insert('', 'end', iid=gid, text=g, open=True, tags=('group',))
            for f in features.FEATURES:
                if f['group'] != g:
                    continue
                t.insert(gid, 'end', iid='f:' + f['key'], text=self._feat_text(f['key']),
                         values=(self.feat_sug.get(f['key'], ''), self._feat_state(f['key'])),
                         tags=('sug',) if f['key'] in self.feat_sug else ())
        self.feat_status.config(text=('In this file now: ' + ', '.join(features.BY_KEY[k]['title'] for k in self.feat_have))
                                if self.feat_have else 'No GearSwap Doctor features in this file yet.')
        first = 'f:' + (self.feat_cur if self.feat_cur in features.BY_KEY else features.FEATURES[0]['key'])
        t.selection_set(first)
        t.see(first)
        self.feat_show()

    def _feat_text(self, key):
        o = self.feat_conf.get(key, {})
        return f"{ON if o.get('on') else OFF} {'★ ' if key in self.feat_sug else ''}{features.BY_KEY[key]['title']}"

    def _feat_state(self, key):
        if key in self.feat_have:
            return '✔ added' + ('' if self.feat_conf.get(key, {}).get('on') else ' (untick = out)')
        if features.already(features.BY_KEY[key], self.feat_src):
            return '⚠ may have it'
        return ''

    def _feat_refresh_row(self, key):
        iid = 'f:' + key
        if self.feat_tree.exists(iid):
            self.feat_tree.item(iid, text=self._feat_text(key), values=(self.feat_sug.get(key, ''), self._feat_state(key)))

    def _feat_click(self, e):
        row = self.feat_tree.identify_row(e.y)
        if row.startswith('f:') and self.feat_tree.identify_column(e.x) == '#0' and e.x < 64:
            self._feat_toggle(row[2:])

    def _feat_toggle(self, key, value=None):
        if key not in self.feat_conf:
            return
        o = self.feat_conf[key]
        o['on'] = (not o.get('on')) if value is None else value
        self._feat_refresh_row(key)

    def _feat_set(self, key, opt, value):
        self.feat_conf[key][opt] = value
        if not self.feat_conf[key].get('on'):
            self._feat_toggle(key, True)          # (changing an option ticks the feature)

    def feat_tick_suggested(self):
        for k in self.feat_sug:
            if k in self.feat_conf:
                self._feat_toggle(k, True)

    def feat_show(self):
        sel = self.feat_tree.selection()
        if not sel or not sel[0].startswith('f:'):
            return
        key = sel[0][2:]
        self.feat_cur = key
        f = features.BY_KEY[key]
        o = self.feat_conf[key]
        owned = self.feat_owned(self.feat_job)
        self.feat_title.config(text=f['title'])
        self.feat_what.config(text=f['what'])
        notes = []
        if key in self.feat_sug:
            notes.append('★ Suggested: ' + self.feat_sug[key] + '.')
        jobs = f.get('jobs')
        if jobs and self.feat_job and self.feat_job not in jobs:
            notes.append(f'Usually not needed for {self.feat_job}.')
        al = features.already(f, self.feat_src)
        if al:
            notes.append('⚠ ' + al + ' - adding this too may double up.')
        if key == 'cancel' and not self._cancel_loaded():
            notes.append("⚠ The Cancel addon isn't loaded at game start here (scripts\\init.txt): type //lua load cancel "
                         "in game, or add the line lua load cancel to init.txt.")
        self.feat_note.config(text='\n'.join(notes))
        for w in self.feat_opts.winfo_children():
            w.destroy()
        box = self.feat_opts
        row = 0
        for k, typ, label, default, extra in f['opts']:
            if typ == 'gear':
                ttk.Label(box, text=label, font=('Segoe UI', 9, 'bold')).grid(row=row, column=0, columnspan=2, sticky='w', pady=(4, 0))
                row += 1
                gear = o.setdefault(k, {})
                for slot in extra['slots']:
                    vals = ['(none)'] + features.choices(owned, slot, features._catalog(f, slot))
                    cur = gear.get(slot) or '(none)'
                    if cur not in vals:
                        vals.append(cur)
                    ttk.Label(box, text='    ' + SLOT_TEXT.get(slot, slot)).grid(row=row, column=0, sticky='w')
                    cb = SearchCombo(box, values=vals, state='readonly', width=30)
                    cb.set(cur)
                    cb.grid(row=row, column=1, sticky='w', pady=1)
                    cb.bind('<<ComboboxSelected>>', lambda e, s_=slot, c=cb, k_=k: self._feat_gear(key, k_, s_, c.get()))
                    row += 1
                continue
            ttk.Label(box, text=label, wraplength=210, justify='left').grid(row=row, column=0, sticky='w', pady=2)
            cur = o.get(k, default)
            if typ in ('set', 'item', 'choice', 'key'):
                if typ == 'set':
                    like = extra.get('like')
                    import re as _re
                    rx = _re.compile(like, _re.I) if like else None
                    vals = ['(none)'] + sorted(self.feat_sets, key=lambda p_: (not (rx and rx.search(p_.replace('sets.', '', 1))),
                                                                               p_.count('.'), p_))
                elif typ == 'item':
                    vals = ['(none)'] + features.choices(owned, extra['slot'], f.get('catalog', {}).get(extra.get('pick'), []))
                elif typ == 'key':
                    vals = features.KEYS
                else:
                    vals = extra['values']
                cur = str(cur) if cur not in (None, '') else '(none)'
                if cur not in vals:
                    vals = vals + [cur]
                cb = SearchCombo(box, values=vals, state='readonly', width=30)
                cb.set(cur)
                cb.grid(row=row, column=1, sticky='w')
                cb.bind('<<ComboboxSelected>>', lambda e, k_=k, c=cb, t_=typ: self._feat_set(key, k_, '' if c.get() == '(none)'
                                                                                             and t_ in ('set', 'item') else c.get()))
                if typ == 'key':
                    warn = ttk.Label(box, text=self._key_clash(key, cur), foreground='#b36b00')
                    row += 1
                    warn.grid(row=row, column=1, sticky='w')
                    cb.bind('<<ComboboxSelected>>', lambda e, k_=k, c=cb, w_=warn: (self._feat_set(key, k_, c.get()),
                                                                                    w_.config(text=self._key_clash(key, c.get()))), add='+')
            elif typ == 'int':
                var = tk.StringVar(value=str(cur))
                sp = ttk.Spinbox(box, from_=extra['lo'], to=extra['hi'], increment=extra['step'], textvariable=var, width=8)
                sp.grid(row=row, column=1, sticky='w')

                def changed(*_a, k_=k, v_=var, lo=extra['lo'], hi=extra['hi']):
                    try:
                        n = int(float(v_.get()))
                    except ValueError:
                        return
                    self._feat_set(key, k_, max(lo, min(hi, n)))
                var.trace_add('write', changed)
                sp._var = var
            elif typ == 'bool':
                var = tk.BooleanVar(value=bool(cur))
                ttk.Checkbutton(box, variable=var, command=lambda k_=k, v_=var: self._feat_set(key, k_, bool(v_.get()))).grid(
                    row=row, column=1, sticky='w')
                box._keep = getattr(box, '_keep', []) + [var]
            elif typ in ('text', 'items'):
                var = tk.StringVar(value=', '.join(cur) if isinstance(cur, (list, tuple)) else str(cur or ''))
                en = ttk.Entry(box, textvariable=var, width=36)
                en.grid(row=row, column=1, columnspan=2, sticky='w')
                var.trace_add('write', lambda *_a, k_=k, v_=var: self._feat_set(key, k_, v_.get()))
                en._var = var
                if typ == 'items':
                    row += 1
                    ttk.Label(box, text='(item names, separated by commas)', foreground='#777').grid(row=row, column=1, sticky='w')
            row += 1
        if key == 'aftermath':
            ttk.Separator(box).grid(row=row, column=0, columnspan=2, sticky='ew', pady=6)
            self.feat_am_text = ttk.Label(box, text=features.am_words(self.feat_sets), wraplength=420, justify='left')
            self.feat_am_text.grid(row=row + 1, column=0, columnspan=2, sticky='w')
            ult = sorted({it['en'] for it in owned if features.fits(it, 'main') and rema.family(it['en']) not in (None, 'Aeonic')})
            ttk.Label(box, text='A set for no weapon in particular: judge it with').grid(row=row + 2, column=0, sticky='w', pady=(4, 0))
            self.feat_am_weapon = SearchCombo(box, values=['(your file decides)'] + ult, state='readonly', width=30)
            self.feat_am_weapon.set('(your file decides)')
            self.feat_am_weapon.grid(row=row + 2, column=1, sticky='w', pady=(4, 0))
            self.feat_am_btn = ttk.Button(box, text='Make the missing Aftermath sets from my gear...', command=self.feat_am_make)
            self.feat_am_btn.grid(row=row + 3, column=0, columnspan=2, sticky='w', pady=(4, 0))
            ToolTip(self.feat_am_btn, 'wsdist finds the best set for each Ultimate Weapon you own that has no Aftermath set yet, with Aftermath up. '
                                      'You see exactly what goes in the file before anything is written.')
        cmds = list(features.COMMANDS.get(key, []))
        if cmds:
            self.feat_cmds.config(text='In game:\n  ' + '\n  '.join(cmds) + '\n  //gs c gsd help')
        else:
            self.feat_cmds.config(text='Works by itself in game - nothing to type.')

    def feat_am_make(self):
        """The sets the Aftermath feature looks for, made with wsdist. His request 2026-10-30: 'look or add gear settings for different levels of aftermath'."""
        if not self.ws_ready:
            messagebox.showinfo('GearSwap Doctor', 'wsdist is still loading - try again in a moment.')
            return
        path, job, who = self.feat_path, self.feat_job, self.who.get()
        sub = (self.cfg.get('subs') or {}).get(job, DEFAULT_SUB.get(job, 'WAR'))
        buffs = W.buff_spec(self.cfg.get('buffs', 'party'), self.cfg.get('buffs_custom'), 'auto', who=self.who.get())
        prefer = self.feat_am_weapon.get()
        self.feat_am_btn.config(state='disabled')
        self.feat_am_text.config(text='wsdist is working ...')

        def work():
            try:
                ld = self.loaded_file(path)
                items = self.items or checks.Items()
                bags = checks.load_bags(who) or {}
                owned_ids = set()
                for b, c in bags.items():
                    if not b.startswith('_') and b in checks.EQUIP_BAGS:
                        owned_ids |= set(c)
                index = W.gear_index()
                todo, have = doctor.am_missing(ld, job, sub, owned_ids, items, index, prefer)
                made = [doctor.am_build(ld, m, job, sub, owned_ids, items, index, buffs, self.cfg.get('ws_tp', 1000), self.cfg.get('enemy', 'Apex Toad'),
                                        self.cfg.get('tp_metric', TP_METRIC_DEFAULT)) for m in todo]
                self.after(0, lambda: self._feat_am_done(path, ld, made, have))
            except Exception as e:
                self.after(0, lambda e=e: self._feat_am_failed(e))
        threading.Thread(target=work, daemon=True).start()

    def _feat_am_failed(self, e):
        self.feat_am_btn.config(state='normal')
        self.feat_am_text.config(text=f'wsdist could not do it: {e}')

    def _feat_am_done(self, path, ld, made, have):
        self.feat_am_btn.config(state='normal')
        if not made:
            self.feat_am_text.config(text=features.am_words(self.feat_sets) + (' Nothing missing for ' + ', '.join(have) + '.' if have else
                                     ' You own no Ultimate Weapon this job can use that wsdist can count.'))
            return
        anchors = [s['path'] for s in ld.sets]
        self.feat_am_text.config(text='; '.join(f"{m['path']} for {m['weapon']}" for m in made))
        if self._apply({path: [('new', m['path'], m['gear'], anchors) for m in made]}) is not False:
            self.feat_load()
        else:
            self.feat_am_text.config(text=features.am_words(self.feat_sets))

    def _feat_gear(self, key, opt, slot, value):
        g = dict(self.feat_conf[key].get(opt) or {})
        if value in ('', '(none)'):
            g.pop(slot, None)
        else:
            g[slot] = value
        self._feat_set(key, opt, g)

    def _key_clash(self, key, label):
        b = features.bind_key(label)
        if not b:
            return ''
        for k, o in self.feat_conf.items():
            if k != key and o.get('on') and features.bind_key(o.get('key', '')) == b:
                return f"⚠ also used by {features.BY_KEY[k]['title']}"
        import re as _re
        if _re.search(r"bind\s+" + _re.escape(b) + r"\b", self.feat_src, _re.I):
            return '⚠ your file binds this key already'
        if features.style_of(self.feat_src) == 'Mote' and b in ('f9', 'f10', 'f11', 'f12', '^f9', '^f10', '^f11', '!f9', '!f10', '!f11', '!f12'):
            return "⚠ Mote's include uses this key"
        return ''

    def _cancel_loaded(self):
        try:
            txt = open(os.path.join(checks.WINDOWER, 'scripts', 'init.txt'), encoding='utf-8', errors='replace').read()
        except OSError:
            return False
        import re as _re
        return bool(_re.search(r'^\s*lua\s+(load|l)\s+cancel\b', txt, _re.I | _re.M))

    def _feat_ticked(self):
        return {k: o for k, o in self.feat_conf.items() if o.get('on')}

    def feat_apply(self):
        path = self.feat_path
        if not path:
            return
        on = self._feat_ticked()
        if not on and not self.feat_have:
            messagebox.showinfo('GearSwap Doctor', 'Tick at least one feature first (click its box).')
            return
        miss = features.missing(self.feat_conf)
        conf = {k: dict(o) for k, o in self.feat_conf.items()}
        if miss:
            if not messagebox.askyesno('GearSwap Doctor', 'These have no gear / set picked yet, so they would do nothing:\n\n  '
                                       + '\n  '.join(miss) + '\n\nAdd the others without them?'):
                return
            for k, o in conf.items():
                if features.BY_KEY[k]['title'] in miss:
                    o['on'] = False
        add = [features.BY_KEY[k]['title'] for k, o in conf.items() if o.get('on')]
        out = [features.BY_KEY[k]['title'] for k in self.feat_have if not conf.get(k, {}).get('on')]
        msg = os.path.basename(path) + ':\n'
        if add:
            msg += '\nAdd / keep:\n  - ' + '\n  - '.join(add) + '\n'
        if out:
            msg += '\nTake out:\n  - ' + '\n  - '.join(out) + '\n'
        msg += ('\nThe file is backed up first and checked before it is written. Your own rules stay as they are.\n\n'
                'In game, on that character: //gs reload  -  then //gs c gsd help for the commands.')
        if not messagebox.askyesno('GearSwap Doctor - add features', msg):
            return
        try:
            bk, names = features.apply(path, conf)
        except (fixer.EditError, OSError) as e:
            messagebox.showerror('GearSwap Doctor', f'Nothing was changed: {e}')
            return
        self.loaded.pop(path, None)
        self.feat_load()
        if bk is None:
            self.feat_status.config(text='Nothing to change - the file already has exactly these.')
            return
        self.fill_backups()
        self.feat_status.config(text=('Done: ' + ', '.join(names) if names else 'Done: the features were taken out')
                                + f'. Backup: {os.path.basename(os.path.dirname(bk))}. In game: //gs reload')
        messagebox.showinfo('GearSwap Doctor', ('Added to ' + os.path.basename(path) + ':\n  - ' + '\n  - '.join(names)
                                                if names else 'The features were taken out of ' + os.path.basename(path))
                            + '\n\nIn game, on that character: //gs reload\nThen //gs c gsd help shows the commands.')

    def feat_remove(self):
        if not self.feat_path or not self.feat_have:
            messagebox.showinfo('GearSwap Doctor', 'This file has no GearSwap Doctor features.')
            return
        if not messagebox.askyesno('GearSwap Doctor', 'Take every GearSwap Doctor feature out of ' + os.path.basename(self.feat_path)
                                   + '? The file is backed up first; your own rules are not touched.'):
            return
        try:
            bk, _ = features.remove(self.feat_path)
        except (fixer.EditError, OSError) as e:
            messagebox.showerror('GearSwap Doctor', f'Nothing was changed: {e}')
            return
        self.loaded.pop(self.feat_path, None)
        self.feat_load()
        self.fill_backups()
        self.feat_status.config(text='Taken out. In game: //gs reload')

    def feat_code(self):
        w = tk.Toplevel(self)
        w.title('The code GearSwap Doctor adds')
        w.geometry('860x560')
        t = tk.Text(w, wrap='none', font=MONO, padx=8, pady=8)
        on = self._feat_ticked()
        t.insert('1.0', (features.render(on) if on else '-- (nothing ticked)\n') + '\n-- It goes at the very end of '
                 + os.path.basename(self.feat_path or 'the file') + '.\n-- The shared code, gsd-features.lua, is put next to '
                 'it (GearSwap\'s data folder) - one copy for all your files.')
        t.config(state='disabled')
        t.pack(fill='both', expand=True)
        ttk.Button(w, text='Close', command=w.destroy).pack(pady=6)

    # ------------------------------------------------------------------ Progression
    # His request 2026-11-07: "build a progression gear tab ... to help towards goals and what to do and how to do it. use
    # the ffxibg and ffxiah as point of reference". progression.py: each job's gear goals (Artifact / Relic / Empyrean armor
    # +1 to +4, JSE neck, Sortie earring, Ambuscade cape, Odyssey sets, Ultimate Weapons), what he has (his bags) and each
    # piece's next step - where, and what it takes (BG Wiki). His goals are kept in the settings (prog_goals).
    def _progress_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_prog = tab
        self.nb.add(tab, text='★ Progression')
        bar = ttk.Frame(tab)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Label(bar, text='Job').pack(side='left')
        self.prog_job = SearchCombo(bar, values=JOBS, state='readonly', width=6)
        self.prog_job.pack(side='left', padx=4)
        self.prog_job.bind('<<ComboboxSelected>>', lambda e: self.prog_load())
        ttk.Label(bar, text='Show').pack(side='left', padx=(10, 0))
        self.prog_view = SearchCombo(bar, state='readonly', width=30,
                                      values=['Everything for this job', 'What to do next (this job)', 'My goals (all jobs)'])
        self.prog_view.set('Everything for this job')
        self.prog_view.pack(side='left', padx=4)
        self.prog_view.bind('<<ComboboxSelected>>', lambda e: self.prog_show())
        self.prog_info = ttk.Label(bar, text='', foreground='#666')
        self.prog_info.pack(side='left', padx=8)
        frame, t = self._tree(tab, ('have', 'next', 'where', 'used'), ('You have', 'Next step', 'Where', 'Used in sets'),
                              (290, 170, 290, 80), tree_width=250)
        t.heading('#0', text='Goal / piece')
        t.tag_configure('goal', font=('Segoe UI', 9, 'bold'))
        t.tag_configure('done', foreground='#2e7d32')
        t.tag_configure('miss', foreground='#b36b00')
        t.tag_configure('mine', background='#fff7d6')
        t.bind('<<TreeviewSelect>>', lambda e: self.prog_pick())
        t.bind('<Double-1>', lambda e: self.prog_toggle_goal())
        frame.pack(fill='both', expand=True)
        self.prog_tree = t
        how = ttk.LabelFrame(tab, text='How to do it', padding=6)
        how.pack(fill='x', pady=(6, 0))
        self.prog_how = self._textbox(how, height=5)
        self.prog_how.pack(fill='x')
        btns = ttk.Frame(how)
        btns.pack(fill='x', pady=(4, 0))
        self.prog_goal_btn = ttk.Button(btns, text='★ Make it one of my goals', command=self.prog_toggle_goal)
        self.prog_goal_btn.pack(side='left')
        self.prog_wiki_btn = ttk.Button(btns, text='Open the BG Wiki page', command=self.prog_wiki)
        self.prog_wiki_btn.pack(side='left', padx=6)
        ttk.Label(btns, text='From your saved bags (all bags). Ranks and augments aren\'t in the bags; BG Wiki checked '
                  '2026-11. Nothing here changes a file.', foreground='#666').pack(side='left', padx=8)
        ToolTip(self.prog_goal_btn, 'Goals are kept and shown together under "My goals (all jobs)". Double-clicking a row '
                                    'does the same.')
        self.prog_goals_now, self.prog_rows, self._prog_dirty = [], {}, True
        self.nb.bind('<<NotebookTabChanged>>', lambda e: self.prog_load() if self._prog_dirty and
                     str(self.nb.select()) == str(self.tab_prog) else None, add='+')

    def prog_fill_jobs(self):
        mine = []
        for f in doctor.files_for(self.who.get()):
            j = checks.job_of(f)
            if j and j not in mine:
                mine.append(j)
        self.prog_job.configure(values=mine + [j for j in JOBS if j not in mine])
        if self.prog_job.get() not in JOBS:
            self.prog_job.set((mine or ['BLU'])[0])
        self._prog_dirty = True
        if str(self.nb.select()) == str(self.tab_prog):
            self.prog_load()

    def _prog_goals_of(self, job):
        sets = []
        for f in doctor.files_for(self.who.get()):
            if checks.job_of(f) == job:
                try:
                    sets += self.loaded_file(f).sets
                except Exception:
                    pass
        return progression.goals(job, checks.load_bags(self.who.get()) or {}, sets)

    def prog_load(self):
        self._prog_dirty = False
        job = self.prog_job.get()
        if job not in JOBS:
            return
        self.prog_info.config(text='reading...')
        self.update_idletasks()
        try:
            self.prog_goals_now = self._prog_goals_of(job)
        except Exception as e:
            self.prog_goals_now = []
            self.prog_info.config(text=f'Could not read the gear list: {e}')
            return
        self.prog_show()

    def _prog_saved(self):
        return list(self.cfg.get('prog_goals', []))

    def prog_show(self):
        t = self.prog_tree
        t.delete(*t.get_children())
        self.prog_rows = {}
        view = self.prog_view.get()
        mine = set(self._prog_saved())
        if view.startswith('What to do next'):
            for g, r in progression.next_steps(self.prog_goals_now, 15):
                self._prog_row('', g, r, label=f'{g["title"].split(" (")[0]}: {r["slot"]}')
            self.prog_info.config(text='Ordered by how many of your sets use the piece; missing pieces first.')
            return
        gs = self.prog_goals_now
        if view.startswith('My goals'):
            gs = []
            cache = {self.prog_job.get(): self.prog_goals_now}
            for key in sorted(mine):
                job = key.split('|')[0]
                if job not in cache:
                    try:
                        cache[job] = self._prog_goals_of(job)
                    except Exception:
                        cache[job] = []
                gs += [dict(g, title=f'{job} - {g["title"]}') for g in cache[job] if g['key'] == key]
            if not gs:
                self.prog_info.config(text='No goals yet: pick a row and click "Make it one of my goals".')
                return
        for g in gs:
            pct = progression.percent(g)
            gid = t.insert('', 'end', text=('★ ' if g['key'] in mine else '') + g['title'],
                           values=(f'{pct}%  ({g["summary"]})', '', '', ''), open=view.startswith('My goals'),
                           tags=('goal', 'done' if pct == 100 else '', 'mine' if g['key'] in mine else ''))
            self.prog_rows[gid] = (g, None)
            for r in g['rows']:
                self._prog_row(gid, g, r)
        job = self.prog_job.get()
        n = sum(1 for g in self.prog_goals_now for r in g['rows'] if 'next' in r)
        self.prog_info.config(text=f'{job}: {n} pieces to get or upgrade' if not view.startswith('My goals') else
                              f'{len(gs)} goals')

    def _prog_row(self, parent, g, r, label=None):
        have = r['have_name'] or 'not yet'
        if r.get('kinds'):
            have += f' ({r["kinds"]} kinds in your sets)'
        nxt = r.get('next_name') or ('done' if r['have'] is not None else '')
        iid = self.prog_tree.insert(parent, 'end', text=label or r['slot'],
                                    values=(have, nxt, r.get('where', '') if 'next' in r else '', r.get('used', 0) or ''),
                                    tags=('done' if 'next' not in r else 'miss' if r['have'] is None else '',))
        self.prog_rows[iid] = (g, r)

    def prog_pick(self):
        x = self._prog_selected()
        if not x:
            return
        g, r = x
        mine = g['key'] in self._prog_saved()
        self.prog_goal_btn.config(text='Take it off my goals' if mine else '★ Make it one of my goals')
        if r is None:
            todo = [y for y in g['rows'] if 'next' in y]
            text = (f'{g["title"]}: {g["summary"]} ({progression.percent(g)}%).\n' +
                    (f'{len(todo)} pieces still to get or upgrade. Open it and pick a piece for what to do.' if todo else
                     'Done - nothing more to get.'))
        elif 'next' not in r:
            text = f'{r["have_name"]}: done (the best there is).'
            if r.get('how'):
                text += '\nMaking more kinds: ' + r['how']
        else:
            text = (f'Next: {r["next_name"]}' + (f' (you have {r["have_name"]})' if r['have_name'] else '') +
                    (f' - used in {r["used"]} of your sets' if r.get('used') else '') + f'.\nWhere: {r["where"]}\n{r["how"]}')
        self._say(self.prog_how, text)

    def _prog_selected(self):
        sel = self.prog_tree.selection()
        return self.prog_rows.get(sel[0]) if sel else None

    def prog_toggle_goal(self):
        x = self._prog_selected()
        if not x:
            return
        key = x[0]['key']
        goals = self._prog_saved()
        if key in goals:
            goals.remove(key)
        else:
            goals.append(key)
        self.cfg['prog_goals'] = goals
        save_settings(self.cfg)
        self.prog_show()
        self.prog_info.config(text=('Goal kept: ' if key in goals else 'Goal taken off: ') + key.replace('|', ' '))

    def prog_wiki(self):
        x = self._prog_selected()
        url = (x[1] or {}).get('wiki') if x else None
        if not url and x:
            url = next((r.get('wiki') for r in x[0]['rows'] if r.get('wiki')), None)
        if url:
            import webbrowser
            webbrowser.open(url)

    # ------------------------------------------------------------------ Gear Optimization
    # His request 2026-11-10: "specifically address paladin right now ... create a new tab called gear optimization. it should be able to look at my current
    # gear and gearswap and look at what each set does and its intention and suggest the best sets for that particular thing. it should also be able to
    # write it. but it should keep in mind what that job is best for". gear_opt.py does the judging; this is the window.
    OPT_COLOURS = {'bad': '#c0392b', 'warn': '#b36b00', 'ok': '#2e7d32'}

    def _optimize_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_opt = tab
        self.nb.add(tab, text='★ Gear Optimization')
        bar = ttk.Frame(tab)
        bar.pack(fill='x')
        ttk.Label(bar, text='File').pack(side='left')
        self.opt_file = SearchCombo(bar, state='readonly', width=26)
        self.opt_file.pack(side='left', padx=4)
        self.opt_file.bind('<<ComboboxSelected>>', lambda e: self.opt_load())
        ttk.Label(bar, text='Sub job').pack(side='left', padx=(8, 0))
        self.opt_sub = SearchCombo(bar, values=JOBS, state='readonly', width=5)
        self.opt_sub.pack(side='left', padx=4)
        self.opt_sub.bind('<<ComboboxSelected>>', lambda e: self.opt_load(keep_sub=True))
        self.opt_cap = tk.BooleanVar(value=bool(self.cfg.get('opt_cap_dt', False)))
        cb = ttk.Checkbutton(bar, text='50 % damage taken in every set', variable=self.opt_cap, command=self._opt_cap_changed)
        cb.pack(side='left', padx=(10, 0))
        ToolTip(cb, "The 2025 FFXIAH Paladin guide's rule: never below 50 % physical and magic damage taken in any set. Off: each set keeps "
                    "what it is for first, and damage taken counts as part of that (the BG Wiki sets cure at 31-36 %).")
        self.opt_go = ttk.Button(bar, text='Look at every set', style='Big.TButton', command=self.opt_run)
        self.opt_go.pack(side='left', padx=(10, 0))
        ToolTip(self.opt_go, 'Builds the best set from your own gear (inventory and wardrobes; stored gear too with the box at the top) for what each set is for. Takes a minute for a '
                             'big Paladin file; the list fills in as it goes. Nothing changes in the file until you press Write.')
        self.opt_stop_btn = ttk.Button(bar, text='Stop', command=self._opt_stop, state='disabled')
        self.opt_stop_btn.pack(side='left', padx=4)
        self.opt_status = ttk.Label(bar, text='', foreground='#555')
        self.opt_status.pack(side='left', padx=8)

        # (his request 2026-11-10: "an option that lets me either choose a weapon and shield, or not choose one to make the sets with. because the sets would
        # be vastly different between weapons")
        wb = ttk.Frame(tab)
        wb.pack(fill='x', pady=(6, 0))
        lb = ttk.Label(wb, text='Make the sets with:')
        lb.pack(side='left')
        ToolTip(lb, "Pick the weapon and shield you'll tank with: their stats count in every set (Burtgang's hate kept and PDT II, Aegis' magic damage "
                    "taken II, Priwen's and Sakpata's Sword's Phalanx ...) and the rest of each set is built around them. They are never written "
                    "into the sets: your weapon sets / keys still choose what you hold. \"Each set's own\": every set as it is in the file.")
        ttk.Label(wb, text='your weapon set').pack(side='left', padx=(8, 0))
        self.opt_wset = SearchCombo(wb, state='readonly', width=20)
        self.opt_wset.pack(side='left', padx=4)
        self.opt_wset.bind('<<ComboboxSelected>>', lambda e: self._opt_wset_picked())
        ttk.Label(wb, text='or Weapon').pack(side='left', padx=(8, 0))
        self.opt_main = SearchCombo(wb, state='readonly', width=24)
        self.opt_main.pack(side='left', padx=4)
        self.opt_main.bind('<<ComboboxSelected>>', lambda e: self._opt_weapons_changed())
        ttk.Label(wb, text='Shield').pack(side='left', padx=(8, 0))
        self.opt_shield = SearchCombo(wb, state='readonly', width=22)
        self.opt_shield.pack(side='left', padx=4)
        self.opt_shield.bind('<<ComboboxSelected>>', lambda e: self._opt_weapons_changed())
        b_all = ttk.Button(wb, text='Every weapon skill for a weapon...', command=self.ws_all_open)
        b_all.pack(side='left', padx=(10, 0))
        ToolTip(b_all, "Builds a weapon skill set for each of a weapon's weapon skills at once (wsdist, your own gear), shows each one's damage now and "
                       "after with what every changed slot adds, and writes the ones you tick (backup first).")
        self.opt_wnote = ttk.Label(wb, text='', foreground='#b36b00')
        self.opt_wnote.pack(side='left', padx=8)

        self.opt_role = ttk.LabelFrame(tab, text='', padding=6)
        self.opt_role.pack(fill='x', pady=(6, 4))
        self.opt_role_text = ttk.Label(self.opt_role, text='', wraplength=1100, justify='left')
        self.opt_role_text.pack(anchor='w')
        self.opt_role_src = ttk.Label(self.opt_role, text='', wraplength=1100, justify='left', foreground='#777', font=('Segoe UI', 8))
        self.opt_role_src.pack(anchor='w')

        body = ttk.Panedwindow(tab, orient='horizontal')
        body.pack(fill='both', expand=True)
        left = ttk.Frame(body)
        body.add(left, weight=3)
        t = ttk.Treeview(left, columns=('write', 'for', 'now', 'best', 'gain'), show='tree headings', selectmode='browse')
        for c, h, w in (('#0', 'Set', 210), ('write', 'Write', 44), ('for', 'It is for', 150), ('now', 'Now', 190), ('best', 'Best from your gear', 190),
                        ('gain', 'Better', 60)):
            t.heading(c, text=h)
            t.column(c, width=w, stretch=c in ('#0', 'now', 'best'), anchor='center' if c in ('write', 'gain') else 'w')
        t.tag_configure('group', font=('Segoe UI', 9, 'bold'), background='#eef2f7')
        t.tag_configure('better', foreground='#1b6e20')
        t.tag_configure('new', foreground='#b36b00')
        t.tag_configure('other', foreground='#888')
        # (his request 2026-11-10 "cant select all": the Write header ticks / unticks every set, a group's box its sets, Ctrl+A all)
        t.heading('write', text='Write ☐', command=self._opt_toggle_all)
        sb = ttk.Scrollbar(left, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        t.bind('<<TreeviewSelect>>', lambda e: self.opt_show())
        t.bind('<Button-1>', self._opt_click, add='+')
        t.bind('<Control-a>', lambda e: (self._opt_set_ticks(self._opt_tickable(), True), 'break')[1])
        t.bind('<Control-A>', lambda e: (self._opt_set_ticks(self._opt_tickable(), True), 'break')[1])
        self.opt_tree = t

        right = ttk.Frame(body)
        body.add(right, weight=2)
        nb = ttk.Notebook(right)
        nb.pack(fill='both', expand=True)
        self.opt_nb = nb
        one = ttk.Frame(nb, padding=6)
        nb.add(one, text='This set')
        self.opt_name = ttk.Label(one, text='Press "Look at every set", or pick a set on the left.', font=('Segoe UI', 10, 'bold'), wraplength=460)
        self.opt_name.pack(anchor='w')
        fr = ttk.Frame(one)
        fr.pack(fill='x', pady=(4, 2))
        ttk.Label(fr, text='It is for').pack(side='left')
        self.opt_focus = SearchCombo(fr, state='disabled', width=28)
        self.opt_focus.pack(side='left', padx=4)
        self.opt_focus.bind('<<ComboboxSelected>>', lambda e: self._opt_focus_changed())
        ToolTip(self.opt_focus, 'What the Doctor thinks this set is for, from its name. Pick another and it is judged again (remembered for this set).')
        self.opt_text = tk.Text(one, height=18, wrap='word', font=('Segoe UI', 9), relief='flat', background=self.cget('background') or '#f0f0f0')
        self.opt_text.pack(fill='both', expand=True)
        self.opt_text.tag_configure('h', font=('Segoe UI', 9, 'bold'))
        self.opt_text.tag_configure('good', foreground='#1b6e20')
        self.opt_text.tag_configure('grey', foreground='#777')
        self.opt_text.config(state='disabled')
        btns = ttk.Frame(one)
        btns.pack(fill='x', pady=(4, 0))
        self.opt_write_one = ttk.Button(btns, text='Write this set', command=self.opt_write_this, state='disabled')
        self.opt_write_one.pack(side='left')
        self.opt_build_btn = ttk.Button(btns, text='Open in Build a set', command=self._opt_open_build, state='disabled')
        self.opt_build_btn.pack(side='left', padx=6)
        self.opt_ideas_btn = ttk.Button(btns, text='Gear I don\'t have', command=self._opt_ideas, state='disabled')
        self.opt_ideas_btn.pack(side='left')
        ToolTip(self.opt_ideas_btn, 'The pieces you don\'t own that would do the most for this set, one at a time (their item text: no augments).')

        two = ttk.Frame(nb, padding=4)
        nb.add(two, text='Gear')
        self.opt_grid_now = GearGrid(two, 'Your set (orange: changes)', lambda: self.items)
        self.opt_grid_now.pack(fill='x')
        self.opt_grid_best = GearGrid(two, 'Best from your gear (green: new)', lambda: self.items)
        self.opt_grid_best.pack(fill='x', pady=(4, 0))

        three = ttk.Frame(nb, padding=6)
        nb.add(three, text='File checks')
        self.opt_checks = tk.Text(three, height=18, wrap='word', font=('Segoe UI', 9), relief='flat', background=self.cget('background') or '#f0f0f0')
        self.opt_checks.pack(fill='both', expand=True)
        for k, c in self.OPT_COLOURS.items():
            self.opt_checks.tag_configure(k, foreground=c)
        self.opt_checks.config(state='disabled')
        self.opt_hp_btn = ttk.Button(three, text='Put HP pieces on first', command=self.opt_hp_order, state='disabled')
        self.opt_hp_btn.pack(anchor='w', pady=(4, 0))
        self.opt_fights_btn = ttk.Button(three, text='Compare with my real fights', command=self.opt_fights)
        self.opt_fights_btn.pack(anchor='w', pady=(4, 0))
        ToolTip(self.opt_fights_btn, 'Needs the "Record my real damage" feature (Add features). For each monster you fought on this job: how often you '
                                     'really hit (and the accuracy still missing), and your real weapon skill averages beside what the Doctor expects '
                                     'with the set in your file.')
        self.opt_names_btn = ttk.Button(three, text='Fix the set names', command=self.opt_fix_names, state='disabled')
        self.opt_names_btn.pack(anchor='w', pady=(4, 0))
        ToolTip(self.opt_names_btn, 'A set named for a spell or ability that does not exist (a typo) is never used by GearSwap. This renames it to the '
                                    'real name, after showing you the change (with a backup).')
        ToolTip(self.opt_hp_btn, "GearSwap puts the highest 'priority' on first: HP pieces first, so a swap never drops your HP on the way "
                                 "(the guides: HP management is one of a tank's most important jobs).")

        # His plan (A1): the upgrade shopping list - across all his jobs, the gear he doesn't own that would improve the most sets
        four = ttk.Frame(nb, padding=6)
        nb.add(four, text='Shopping list')
        top4 = ttk.Frame(four)
        top4.pack(fill='x')
        self.opt_shop_btn = ttk.Button(top4, text='Make my shopping list (all jobs)', command=self.opt_shop)
        self.opt_shop_btn.pack(side='left')
        ToolTip(self.opt_shop_btn, 'Looks at every judged set of every GearSwap file of this character and tries each piece you don\'t own in it. '
                                   'Lists the pieces that would improve the most sets, with where each comes from. Takes a few minutes; nothing is '
                                   'bought or changed. Items are judged on their plain text (no augments).')
        self.opt_shop_stop = ttk.Button(top4, text='Stop', command=lambda: setattr(self, '_shop_stop', True), state='disabled')
        self.opt_shop_stop.pack(side='left', padx=4)
        self.opt_shop_note = ttk.Label(four, text='Double-click a piece to open its BG Wiki page.', foreground='#777', wraplength=460, justify='left')
        self.opt_shop_note.pack(anchor='w', pady=(4, 2))
        st = ttk.Treeview(four, columns=('sets', 'jobs', 'how'), show='tree headings', height=12)
        for c_, h_, w_ in (('#0', 'Piece', 150), ('sets', 'Sets', 40), ('jobs', 'Jobs', 80), ('how', 'Where it comes from', 220)):
            st.heading(c_, text=h_)
            st.column(c_, width=w_, anchor='center' if c_ == 'sets' else 'w', stretch=c_ in ('#0', 'how'))
        sb4 = ttk.Scrollbar(four, orient='vertical', command=st.yview)
        st.configure(yscrollcommand=sb4.set)
        st.pack(side='left', fill='both', expand=True)
        sb4.pack(side='right', fill='y')
        st.bind('<Double-1>', lambda e: self._opt_shop_open())
        self.opt_shop_tree, self._shop_rows, self._shop_stop = st, {}, False

        low = ttk.Frame(tab)
        low.pack(fill='x', pady=(6, 0))
        b = ttk.Button(low, text='Tick all', command=lambda: self._opt_set_ticks(self._opt_tickable(), True))
        b.pack(side='left')
        ToolTip(b, 'Every set that can be better from your gear, and the missing sets that can be made. Also: click the Write header, '
                   'or a group\'s box to tick just that group.')
        ttk.Button(low, text='Tick every better set', command=self._opt_tick_all).pack(side='left', padx=(4, 0))
        ttk.Button(low, text='Untick all', command=self._opt_untick).pack(side='left', padx=4)
        self.opt_write_btn = ttk.Button(low, text='Write the ticked sets (0)', style='Big.TButton', command=self.opt_write_ticked, state='disabled')
        self.opt_write_btn.pack(side='left', padx=8)
        ToolTip(self.opt_write_btn, 'Shows exactly what changes, asks first, and keeps a backup of the file (Backups tab).')
        ttk.Label(low, text='Weapons and shield always stay. In game: //gs reload after writing.', foreground='#777').pack(side='left', padx=8)

        self.opt_paths, self.opt_rows, self.opt_iid, self.opt_ticked = {}, [], {}, set()
        self.opt_group = {}
        self.opt_ctx, self.opt_cur, self._opt_sig = None, None, None
        self._opt_dirty, self._opt_busy, self._opt_stopping = True, False, False
        self.nb.bind('<<NotebookTabChanged>>', lambda e: self.opt_load() if self._opt_dirty and
                     str(self.nb.select()) == str(self.tab_opt) else None, add='+')

    def opt_fill_files(self):
        self.opt_paths = {os.path.basename(f): f for f in doctor.files_for(self.who.get())}
        names = list(self.opt_paths)
        self.opt_file.configure(values=names)
        if self.opt_file.get() not in names:
            first = [n for n in names if checks.job_of(n) == 'PLD']           # (Paladin first: his request)
            self.opt_file.set((first or names or [''])[0])
        self._opt_dirty = True
        if str(self.nb.select()) == str(self.tab_opt):
            self.opt_load()

    def _opt_job(self):
        return checks.job_of(self.opt_file.get() or '') or ''

    # ------------------------------------------------------------------ What next? (his request 2026-11-21: "the logical path forward to increasing
    # the dps output" from all of his gear and all the gear in the game, then "build this and figure out how to do it for healing and pets"). next_up.py
    def _next_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_next = tab
        self.nb.add(tab, text='★ What next?')
        bar = ttk.Frame(tab)
        bar.pack(fill='x')
        ttk.Label(bar, text='File').pack(side='left')
        self.nx_file = SearchCombo(bar, state='readonly', width=26)
        self.nx_file.pack(side='left', padx=4)
        self.nx_file.bind('<<ComboboxSelected>>', lambda e: self.nx_load())
        ttk.Label(bar, text='Sub job').pack(side='left', padx=(8, 0))
        self.nx_sub = SearchCombo(bar, values=JOBS, state='readonly', width=5)
        self.nx_sub.pack(side='left', padx=4)
        self.nx_sub.bind('<<ComboboxSelected>>', lambda e: self.nx_load(keep_sub=True))
        self.nx_stop_btn = ttk.Button(bar, text='Stop', command=self._nx_stop, state='disabled')
        self.nx_stop_btn.pack(side='left', padx=(10, 0))
        self.nx_status = ttk.Label(bar, text='', foreground='#555')
        self.nx_status.pack(side='left', padx=8)
        self.nx_basis = ttk.Label(tab, text='', foreground='#777')
        self.nx_basis.pack(anchor='w', pady=(4, 0))
        nb = ttk.Notebook(tab)
        nb.pack(fill='both', expand=True, pady=(6, 0))
        self.nx_nb = nb

        # 1. which weapons and weapon skill
        p1 = ttk.Frame(nb, padding=6)
        nb.add(p1, text='1. Weapons and weapon skill')
        b1 = ttk.Frame(p1)
        b1.pack(fill='x')
        self.nx_cmp_btn = ttk.Button(b1, text='Compare every weapon', style='Big.TButton', command=self.nx_compare)
        self.nx_cmp_btn.pack(side='left')
        ToolTip(self.nx_cmp_btn, "Every main hand (yours, and the strongest of each kind you don't have) with every off hand and the job's weapon skills: "
                                 "damage per second with your file's sets, then the best few rebuilt from your gear. A few minutes.")
        ttk.Label(b1, text='Double-click a row to plan its upgrades (page 3).', foreground='#777').pack(side='left', padx=10)
        self.nx_cmp = self._nx_tree(p1, (('#0', 'Main hand', 170), ('off', 'Off hand', 170), ('ws', 'Weapon skill', 150), ('dps', 'Damage / second', 120),
                                          ('have', 'Yours?', 70), ('note', 'Notes', 330)))
        self.nx_cmp.bind('<Double-1>', lambda e: self._nx_pick_from(self.nx_cmp))

        # 2. the off hand
        p2 = ttk.Frame(nb, padding=6)
        nb.add(p2, text='2. Off hand')
        b2 = ttk.Frame(p2)
        b2.pack(fill='x')
        ttk.Label(b2, text='Main hand').pack(side='left')
        self.nx_main2 = SearchCombo(b2, width=22)
        self.nx_main2.pack(side='left', padx=4)
        self.nx_main2.bind('<<ComboboxSelected>>', lambda e: self._nx_ws_for(self.nx_main2, self.nx_ws2))
        ttk.Label(b2, text='Weapon skill').pack(side='left', padx=(8, 0))
        self.nx_ws2 = SearchCombo(b2, width=20)
        self.nx_ws2.pack(side='left', padx=4)
        self.nx_off_btn = ttk.Button(b2, text='Find the best off hand', style='Big.TButton', command=self.nx_offhand)
        self.nx_off_btn.pack(side='left', padx=8)
        ToolTip(self.nx_off_btn, "Every off hand worth trying (yours and the game's strongest). Only a TP Bonus augment works in the off hand (Thibron, "
                                 "Centovente ...): an Aeonic's built-in TP Bonus (Sequence) counts for nothing there (BG Wiki).")
        self.nx_off = self._nx_tree(p2, (('#0', 'Off hand', 200), ('dps', 'Damage / second', 120), ('tpb', 'TP Bonus there', 110), ('have', 'Yours?', 70),
                                         ('note', 'Notes', 420)))

        # 3. the upgrade path
        p3 = ttk.Frame(nb, padding=6)
        nb.add(p3, text='3. Upgrade path')
        b3 = ttk.Frame(p3)
        b3.pack(fill='x')
        ttk.Label(b3, text='Main').pack(side='left')
        self.nx_main3 = SearchCombo(b3, width=20)
        self.nx_main3.pack(side='left', padx=4)
        self.nx_main3.bind('<<ComboboxSelected>>', lambda e: self._nx_ws_for(self.nx_main3, self.nx_ws3))
        ttk.Label(b3, text='Off').pack(side='left', padx=(6, 0))
        self.nx_off3 = SearchCombo(b3, width=18)
        self.nx_off3.pack(side='left', padx=4)
        ttk.Label(b3, text='Weapon skill').pack(side='left', padx=(6, 0))
        self.nx_ws3 = SearchCombo(b3, width=18)
        self.nx_ws3.pack(side='left', padx=4)
        self.nx_path_btn = ttk.Button(b3, text='Find my upgrade path', style='Big.TButton', command=self.nx_path)
        self.nx_path_btn.pack(side='left', padx=8)
        ToolTip(self.nx_path_btn, "Your best weapon skill and fighting sets from your own gear, then from every item wsdist knows. Each new piece: the damage "
                                  "per second it adds on its own, biggest first, and where it comes from (double-click: its BG Wiki page). 2-3 minutes.")
        self.nx_sum = ttk.Label(p3, text='', wraplength=1100, justify='left')
        self.nx_sum.pack(anchor='w', pady=(6, 2))
        self.nx_up = self._nx_tree(p3, (('#0', '#', 40), ('get', 'Get', 210), ('use', 'Where it goes (in place of)', 330), ('dps', 'Damage / second', 110),
                                        ('from', 'Where it comes from', 380)))
        self.nx_up.bind('<Double-1>', lambda e: self._nx_wiki(self.nx_up))
        b3b = ttk.Frame(p3)
        b3b.pack(fill='x', pady=(4, 0))
        self.nx_write_btn = ttk.Button(b3b, text='Write my best sets (from my gear)', command=self.nx_write, state='disabled')
        self.nx_write_btn.pack(side='left')
        ToolTip(self.nx_write_btn, 'Writes the weapon skill set and the fighting set built from your own gear into the file: shows every change, '
                                   'asks first, backup first. Weapons stay as they are.')

        # 4. healing, enhancing, enfeebling, nuking, pets (his request 2026-11-25: "also add for nuking, enfeebling, healing, enhancing")
        p4 = ttk.Frame(nb, padding=6)
        nb.add(p4, text='4. Magic and pets')
        b4 = ttk.Frame(p4)
        b4.pack(fill='x')
        ttk.Label(b4, text='Sets for').pack(side='left')
        self.nx_kind = SearchCombo(b4, values=list(next_up.KINDS), state='readonly', width=12)
        self.nx_kind.set('Healing')
        self.nx_kind.pack(side='left', padx=4)
        self.nx_heal_btn = ttk.Button(b4, text='Look at these sets', style='Big.TButton', command=self.nx_heal)
        self.nx_heal_btn.pack(side='left', padx=(4, 0))
        ToolTip(self.nx_heal_btn, "Nuking: wsdist's spell maths (damage of one cast; it takes a minute a set: it also builds the best set from every item in "
                                  "the game). Healing, enhancing, enfeebling and pets use the Doctor's own judges: cures by the game's formulas (HP healed), "
                                  "enhancing and enfeebling by the researched weights (skill, duration, magic accuracy ... in points), the wyvern's breath by "
                                  "BG Wiki's formula, automaton, avatar, jug pet and luopan sets by the researched weights (points). Each set: now, the best "
                                  "from your gear, and the pieces you don't have that add the most.")
        ttk.Label(b4, text='Double-click an item: its BG Wiki page.', foreground='#777').pack(side='left', padx=10)
        self.nx_hl = self._nx_tree(p4, (('#0', 'Set / item', 330), ('now', 'Now', 120), ('best', 'Best from your gear', 150), ('unit', 'In', 120),
                                        ('more', 'Adds', 90), ('from', 'Where it comes from', 330)))
        self.nx_hl.bind('<Double-1>', lambda e: self._nx_wiki(self.nx_hl))
        self.nx_paths, self.nx_ld, self.nx_path_v, self._nx_busy, self._nx_stopping = {}, None, None, False, False
        self.nx_wiki = {}

    def _nx_tree(self, parent, cols):
        fr = ttk.Frame(parent)
        fr.pack(fill='both', expand=True, pady=(6, 0))
        t = ttk.Treeview(fr, columns=[c for c, _h, _w in cols[1:]], show='tree headings')
        for c, h, w in cols:
            t.heading(c, text=h)
            t.column(c, width=w, anchor='w')
        sb = ttk.Scrollbar(fr, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        return t

    def nx_fill_files(self):
        self.nx_paths = {os.path.basename(f): f for f in doctor.files_for(self.who.get())}
        names = list(self.nx_paths)
        self.nx_file.configure(values=names)
        if self.nx_file.get() not in names:
            self.nx_file.set((names or [''])[0])
        self.nx_load()

    def _nx_job(self):
        return checks.job_of(self.nx_file.get() or '') or ''

    def nx_load(self, keep_sub=False):
        if self._nx_busy:
            return
        job = self._nx_job()
        if not keep_sub:
            self.nx_sub.set(self.cfg['subs'].get(job, DEFAULT_SUB.get(job, 'WAR')))
        path = self.nx_paths.get(self.nx_file.get())
        self.nx_ld = None
        for t in (self.nx_cmp, self.nx_off, self.nx_up, self.nx_hl):
            t.delete(*t.get_children())
        self.nx_sum.config(text='')
        self.nx_write_btn.config(state='disabled')
        self.nx_basis.config(text=(f"Judged on: {self.cfg.get('enemy', 'Apex Toad')}, weapon skills at {self.cfg.get('ws_tp', 1000)} TP, "
                                   f"{self._buffs_words() if self.ws_ready else 'party buffs'} (Settings tab). wsdist's numbers: "
                                   "the order is good, the exact damage isn't checked against the game yet."
                                   + (' ' + BRD_SUB_HINT if job == 'BRD' and self.nx_sub.get() not in ('NIN', 'DNC') else '')))
        if not path:
            self.nx_status.config(text='No GearSwap files for this character.')
            return
        try:
            self.nx_ld = self.loaded_file(path)
        except Exception as e:
            self.nx_status.config(text=f'Could not read the file: {e}')
            return
        self.nx_status.config(text='')
        self._nx_weapon_lists()

    def _nx_ctx(self):
        """(job, sub, his item ids, items, gear index) - his bags read again (and the augments with them)."""
        if self.items is None:
            self.items = checks.Items()
        ids, _ = next_up.owned(self.who.get())
        return self._nx_job(), self.nx_sub.get() or 'WAR', ids, self.items, W.gear_index()

    def _nx_weapon_lists(self):
        if not self.ws_ready:
            return
        try:
            job, sub, ids, items, idx = self._nx_ctx()
            mains = next_up.weapons(job, items, idx, ids, top=2)
            offs = next_up.weapons(job, items, idx, ids, off=True, top=2) if next_up.can_dual(job, sub) else []
        except Exception:
            return
        ml = [w['name'] for w in mains]
        ol = ['(nothing)'] + [w['name'] for w in offs]
        for box in (self.nx_main2, self.nx_main3):
            box.configure(values=ml)
            if box.get() not in ml:
                box.set(ml[0] if ml else '')
        self.nx_off3.configure(values=ol)
        if self.nx_off3.get() not in ol:
            self.nx_off3.set(ol[1] if len(ol) > 1 else ol[0])
        self._nx_ws_for(self.nx_main2, self.nx_ws2)
        self._nx_ws_for(self.nx_main3, self.nx_ws3)

    def _nx_ws_for(self, main_box, ws_box):
        try:
            job, _sub, _ids, items, idx = self._nx_ctx()
            lst = next_up.weapon_skills(job, main_box.get(), self.nx_ld, items, idx) if self.nx_ld else []
        except Exception:
            lst = []
        ws_box.configure(values=lst)
        if ws_box.get() not in lst:
            ws_box.set(lst[0] if lst else '')

    def _nx_judging(self):
        b = W.buff_spec(self.cfg.get('buffs', 'party'), self.cfg.get('buffs_custom'), 'auto', who=self.who.get())
        return self.cfg.get('enemy', 'Apex Toad'), int(self.cfg.get('ws_tp', 1000) or 1000), b

    def _nx_run(self, what, work, done):
        """work() in the background (Stop asks it to stop), then done(result) here."""
        if self._nx_busy:
            return
        if not self.ws_ready:
            messagebox.showinfo('GearSwap Doctor', 'wsdist is still loading - try again in a moment.')
            return
        if self.nx_ld is None:
            self.nx_status.config(text='Pick a GearSwap file first.')
            return
        self._nx_busy, self._nx_stopping = True, False
        for b in (self.nx_cmp_btn, self.nx_off_btn, self.nx_path_btn, self.nx_heal_btn):
            b.config(state='disabled')
        self.nx_stop_btn.config(state='normal')
        self.nx_status.config(text=what + ' ...')

        def go():
            try:
                res, err = work(), None
            except Exception as e:
                res, err = None, e
            self.after(0, lambda: finish(res, err))

        def finish(res, err):
            self._nx_busy = False
            for b in (self.nx_cmp_btn, self.nx_off_btn, self.nx_path_btn, self.nx_heal_btn):
                b.config(state='normal')
            self.nx_stop_btn.config(state='disabled')
            if err is not None:
                self.nx_status.config(text=f'Could not finish: {err}')
                return
            done(res)
            if self._nx_stopping:
                self.nx_status.config(text=self.nx_status.cget('text') + ' (stopped)')
        threading.Thread(target=go, daemon=True).start()

    def _nx_stop(self):
        self._nx_stopping = True
        self.nx_status.config(text='Stopping after this one ...')

    def _nx_say(self, m):
        self.after(0, lambda: self.nx_status.config(text=m))

    def nx_compare(self):
        job, sub, ids, items, idx = self._nx_ctx()
        enemy, tp, buffs = self._nx_judging()
        ld = self.nx_ld

        def work():
            return next_up.setups(job, sub, ld, ids, items, idx, enemy, tp, buffs, progress=self._nx_say, stop=lambda: self._nx_stopping)

        def done(rows):
            t = self.nx_cmp
            t.delete(*t.get_children())
            for r in rows:
                if r.get('error'):
                    t.insert('', 'end', text=r['main'], values=(r['off'] or '-', r['ws'], '', '', 'wsdist could not: ' + r['error']))
                    continue
                t.insert('', 'end', text=r['main'], values=(r['off'] or '-', r['ws'], f"{r['dps']:,.0f}", self._have_col(r['owned'], r['main'], r['off']),
                                                            ('best sets from your gear' if r['built'] else "your file's sets") +
                                                            ('; ' + r['note'] if r.get('note') else '')))
            best = next((r for r in rows if not r.get('error')), None)
            self.nx_status.config(text=(f"Best: {best['main']}{' / ' + best['off'] if best['off'] else ''} with {best['ws']}, {best['dps']:,.0f} "
                                        "damage per second" if best else 'Nothing to compare: wsdist knows none of these weapons.'))
        self._nx_run('Comparing weapons', work, done)

    def _nx_pick_from(self, t):
        sel = t.selection()
        if not sel:
            return
        main = t.item(sel[0], 'text')
        off, ws = t.item(sel[0], 'values')[:2]
        self.nx_main3.set(main)
        self._nx_ws_for(self.nx_main3, self.nx_ws3)
        self.nx_ws3.set(ws)
        self.nx_off3.set(off if off != '-' else '(nothing)')
        self.nx_nb.select(2)

    def nx_offhand(self):
        job, sub, ids, items, idx = self._nx_ctx()
        enemy, tp, buffs = self._nx_judging()
        main, ws, ld = self.nx_main2.get(), self.nx_ws2.get(), self.nx_ld
        if not main or not ws:
            self.nx_status.config(text='Pick a main hand and a weapon skill.')
            return

        def work():
            return next_up.off_hands(job, sub, main, ws, ld, ids, items, idx, enemy, tp, buffs, progress=self._nx_say, stop=lambda: self._nx_stopping)

        def done(rows):
            t = self.nx_off
            t.delete(*t.get_children())
            for r in rows:
                if r.get('error'):
                    t.insert('', 'end', text=r['off'], values=('', '', '', 'wsdist could not: ' + r['error']))
                    continue
                t.insert('', 'end', text=r['off'], values=(f"{r['dps']:,.0f}", f"+{r['tpb']}" if r['tpb'] else '-', self._have_col(r['owned'], r['off']),
                                                           r.get('note', '')))
            ok = [r for r in rows if not r.get('error')]
            self.nx_status.config(text=f"Best off hand with {main} and {ws}: {ok[0]['off']}" if ok else 'No off hand to try.')
        self._nx_run('Trying every off hand', work, done)

    def nx_path(self):
        job, sub, ids, items, idx = self._nx_ctx()
        enemy, tp, buffs = self._nx_judging()
        main, ws, ld = self.nx_main3.get(), self.nx_ws3.get(), self.nx_ld
        off = self.nx_off3.get()
        off = None if off in ('', '(nothing)') else off
        if not main or not ws:
            self.nx_status.config(text='Pick a main hand and a weapon skill.')
            return

        def work():
            p = next_up.path(job, sub, main, off, ws, ld, ids, items, idx, enemy, tp, buffs, progress=self._nx_say, stop=lambda: self._nx_stopping)
            if p:
                p['file'] = next_up.judge(job, sub, main, off, ws, ld, ids, items, idx, enemy, tp, buffs)['dps']
            return p

        def done(p):
            t = self.nx_up
            t.delete(*t.get_children())
            self.nx_wiki = {}
            self.nx_path_v = (p, job, main, off, ws)
            if not p:
                return
            pct = (p['best'] / p['base'] - 1) * 100 if p['base'] else 0
            self.nx_sum.config(text=(f"{main}{' / ' + off if off else ''}, {ws}: your file {p['file']:,.0f} damage per second; the best your gear can do "
                                     f"{p['base']:,.0f}; the best from every item in the game {p['best']:,.0f} (+{pct:.0f} %). Below: each new piece "
                                     "alone, biggest first."))
            n = 0
            for e in p['steps']:
                n += 1
                use = '; '.join(f"{w.lower()} set, {gs}" + (f" ({was})" if was else '') for w, gs, was, _g in e['uses'])
                if e.get('covers'):                             # (Onca Suit: its gain is counted with no leg gear, and the legs must come off)
                    use += f"; {', '.join(e['covers'])} off (it leaves no room)"
                row = t.insert('', 'end', text=str(n), values=(e['name'] + ('  (you have it)' if e['yours'] else ''), use, f"+{e['gain']:,.0f}",
                                                               e.get('how', '')))
                self.nx_wiki[row] = e.get('wiki')
            g = p['group']
            if g and g['names']:
                t.insert('', 'end', text='+', values=('Together: ' + ', '.join(g['names']), 'fighting set: each alone is a loss (Dual Wield / haste '
                                                      'balance)', f"{g['gain']:+,.0f}", 'get them as a group'))
            self.nx_write_btn.config(state='normal' if p['own'] else 'disabled')
            self.nx_status.config(text=f"{len(p['steps'])} upgrades found. Double-click one for its BG Wiki page.")
        self._nx_run('Building your best sets, then the best from every item', work, done)

    def _nx_wiki(self, t):
        sel = t.selection()
        url = sel and self.nx_wiki.get(sel[0])
        if url:
            import webbrowser
            webbrowser.open(url)

    def nx_write(self):
        """His best sets from his own gear into the file (the weapon skill's own set, or a new one; the main fighting set)."""
        if not self.nx_path_v or not self.nx_path_v[0]:
            return
        p, job, main, off, ws = self.nx_path_v
        ld = self.nx_ld
        path = self.nx_paths.get(self.nx_file.get())
        items = self.items
        var = ws_all._variants(ld)
        edits = []
        have = ws_all._sets_by_ws(ld, W.ws_list())

        def gs_of(best):
            return {W.GS_SLOT[k]: ws_all.gs_value(v, items, var) for k, v in best.items()
                    if W.GS_SLOT.get(k) not in ('main', 'sub', 'range', None) and v.get('Name') != 'Empty'}
        wsg = gs_of(p['own']['ws_set'])
        if ws in have:
            cur = {k.lower(): (g['name'] if isinstance(g, dict) else g) for k, g in have[ws]['gear'].items()}
            ch = {k: v for k, v in wsg.items() if fixer.item_text(v) != fixer.item_text(cur.get(k, ''))}
            if ch:
                edits.append(('slots', have[ws]['path'], ch))
        else:
            base = next_up.ws_base(ld) or 'sets.precast.WS'
            edits.append(('new', f'{base}["{ws}"]', wsg, [s['path'] for s in ld.sets]))
        tpp = next_up.tp_path(ld)
        if tpp:
            cur = {k.lower(): (g['name'] if isinstance(g, dict) else g) for k, g in next_up._gear(ld, tpp).items()}
            ch = {k: v for k, v in gs_of(p['own']['tp_set']).items() if fixer.item_text(v) != fixer.item_text(cur.get(k, ''))}
            if ch:
                edits.append(('slots', tpp, ch))
        if not edits:
            self.nx_status.config(text='Your sets are already the best your gear makes.')
            return
        if self._apply({path: edits}) is not False:
            self.nx_status.config(text='Written (a backup was made first). In game: //gs reload.')
            self.nx_load()

    def nx_heal(self):
        """The healing / enhancing / enfeebling / nuking / pet sets of the file: now, the best from his gear, and what to get (gear_opt's judges;
        nukes: wsdist's spell maths, next_up.nuke_path)."""
        import gear_opt
        if self.nx_ld is None:
            self.nx_status.config(text='Pick a GearSwap file first.')
            return
        job, sub = self._nx_job(), self.nx_sub.get() or 'WAR'
        ld = self.nx_ld
        if self.items is None:
            self.items = checks.Items()
        if self._heal_data is None:
            self._heal_data = healing.ItemData()
        items, data = self.items, self._heal_data
        who = self.who.get()

        kind = self.nx_kind.get() or 'Healing'
        enemy, buffs = self.cfg.get('enemy', 'Apex Toad'), W.buff_spec(self.cfg.get('buffs', 'party'), self.cfg.get('buffs_custom'), 'auto', who=self.who.get())

        def work():
            bags = checks.load_bags(who) or {}
            cands, counts = doctor._owned_cands(ld, job, bags, items, checks.load_augments(who))
            ctx = gear_opt.Ctx(ld, job, sub, cands, counts, items, data)
            every = None
            rows = [r for r in gear_opt.classify(ld, job) if next_up.kind_of(r, job) == kind]
            out = []
            ids = None
            for i, r in enumerate(rows):
                if self._nx_stopping:
                    break
                self._nx_say(f"{i + 1} / {len(rows)}: {r['path'][5:]}")
                try:
                    if r.get('judge') == 'wsdist':
                        if ids is None:
                            ids = next_up.owned(who)[0]
                        n = next_up.nuke_path(r, job, sub, ld, ids, items, W.gear_index(), enemy=enemy, buffs=buffs,
                                              stop=lambda: self._nx_stopping)
                        res = {'now': n['now'], 'val': n['own'], 'focus': n['spell'], 'unit': 'damage a cast',
                               'all': n['all']}
                        ideas = n['ideas']
                    else:
                        if every is None:
                            every = job_sets.all_candidates(job, items, data)
                        res, ideas = next_up.set_path(r, ctx, every)
                except Exception as e:
                    out.append((r, None, [], str(e)))
                    continue
                out.append((r, res, ideas, None))
            return out

        def done(out):
            t = self.nx_hl
            t.delete(*t.get_children())
            self.nx_wiki = {}
            for r, res, ideas, err in out:
                if err or not res:
                    t.insert('', 'end', text=r['path'][5:], values=('', '', '', '', err or 'not judged'))
                    continue
                u = res.get('unit') or next_up.unit(r, res)
                row = t.insert('', 'end', text=f"{r['path'][5:]}  ({res.get('focus') or r.get('focus')})",
                               values=(f"{res['now']:,.1f}", f"{res['val']:,.1f}", u, '', ''), open=bool(ideas))
                for slot, name, more in ideas:
                    hit = self.items.find(name)
                    how, wiki = shop.how(hit[0], job) if hit else ('', '')
                    c = t.insert(row, 'end', text=f'      {slot}: {name}', values=('', '', '', f'+{more:,.1f}', how))
                    self.nx_wiki[c] = wiki
            if not out:
                self.nx_status.config(text=f'This file has no {kind.lower()} sets the Doctor judges.')
            else:
                self.nx_status.config(text=f'{len(out)} {kind.lower()} sets. "Now" and "Best" in the unit shown; under each: what to get.')
        self._nx_run(f'Judging the {kind.lower()} sets', work, done)

    def opt_load(self, keep_sub=False):
        """The file's sets, what each is for, who judges it (nothing built yet: that's "Look at every set")."""
        if self._opt_busy:
            return
        self._opt_dirty = False
        path = self.opt_paths.get(self.opt_file.get())
        job = self._opt_job()
        if not keep_sub:
            self.opt_sub.set(self.cfg['subs'].get(job, 'BLU' if job == 'PLD' else DEFAULT_SUB.get(job, 'WAR')))
        R = gear_opt.role(job)
        self.opt_role.config(text=R['title'])
        self.opt_role_text.config(text=R['text'] + ('\n' + BRD_SUB_HINT if job == 'BRD' and self.opt_sub.get() not in ('NIN', 'DNC') else ''))
        self.opt_role_src.config(text=('Sources: ' + R['sources']) if R['sources'] else '')
        self.opt_ticked = set()
        if not path:
            self.opt_rows = []
            self._opt_fill()
            self.opt_status.config(text='No GearSwap files for this character.')
            return
        try:
            ld = self.loaded_file(path)
        except Exception as e:
            self.opt_rows = []
            self._opt_fill()
            self.opt_status.config(text=f'Could not read the file: {e}')
            return
        picked = ((self.cfg.get('opt_focus') or {}).get(os.path.basename(path)) or {})
        rows = gear_opt.classify(ld, job) + gear_opt.missing(ld, job)
        for r in rows:
            if picked.get(r['path']) and picked[r['path']] in gear_opt.focus_choices(r, job):
                r['picked'] = picked[r['path']]
        # (results already worked out for this file, gear and choices are kept: only what changed is built again)
        # (and only while the sets he stands in are the same: their HP is the line every other set is held to)
        self._opt_ld, self._opt_path = ld, path
        self._opt_fill_weapons()
        sig, stand = self._opt_signature(), {s['path']: s['gear'] for s in ld.sets if s['path'] in pld.STANDING}
        same = self._opt_sig and [self._opt_sig[i] for i in (0, 1, 3, 4, 5, 6)] == [sig[i] for i in (0, 1, 3, 4, 5, 6)]
        old = {r['path']: r for r in self.opt_rows} if same and getattr(self, '_opt_stand', None) == stand else {}
        self._opt_stand = stand
        for r in rows:
            o = old.get(r['path'])
            if o and o.get('r') and o['gear'] == r['gear'] and o.get('picked') == r.get('picked'):
                r['r'] = o['r']
        self.opt_rows, self._opt_ld, self._opt_path = rows, ld, path
        self._opt_fill()
        n = sum(1 for r in rows if r['judge'] in ('pld', 'idle', 'job', 'pup'))
        self.opt_status.config(text=f"{len(ld.sets)} sets: {n} judged here by what they are for"
                                    + ('' if any(r.get('r') for r in rows) else ' - press "Look at every set"'))
        self._opt_checks_fill()

    def _opt_owned(self):
        """(candidates, counts): his gear in the inventory and wardrobes this job can wear (read once per file and bags)."""
        if self.items is None:
            self.items = checks.Items()
        if self._heal_data is None:
            self._heal_data = healing.ItemData()
        key = (self._opt_path, self.who.get(), self._opt_signature()[3], checks.USE_STORED) if hasattr(self, 'opt_main') else None
        if getattr(self, '_opt_owned_key', None) != key or not hasattr(self, '_opt_owned_v'):
            bags = checks.load_bags(self.who.get()) or {}
            self._opt_owned_v = doctor._owned_cands(self._opt_ld, self._opt_job(), bags, self.items, checks.load_augments(self.who.get()))
            self._opt_owned_key = key
        return self._opt_owned_v

    def _opt_fill_weapons(self):
        """The weapon / shield lists: his own gear, and his file's weapon sets; his pick for this file comes back."""
        try:
            cands, _ = self._opt_owned()
        except Exception:
            cands = []
        self._opt_mains, self._opt_subs = gear_opt.weapon_choices(cands, self._opt_job(), self.opt_sub.get())
        self._opt_wsets = gear_opt.file_weapons(self._opt_ld)
        each = gear_opt.EACH
        self.opt_main.configure(values=[each] + list(self._opt_mains))
        self.opt_shield.configure(values=[each] + list(self._opt_subs))
        self.opt_wset.configure(values=[each] + [n for n, g in self._opt_wsets])
        mine = ((self.cfg.get('opt_weapons') or {}).get(os.path.basename(self._opt_path)) or {})
        self.opt_main.set(mine.get('main') if mine.get('main') in self._opt_mains else each)
        self.opt_shield.set(mine.get('sub') if mine.get('sub') in self._opt_subs else each)
        self.opt_wset.set(mine.get('set') if mine.get('set') in [n for n, g in self._opt_wsets] else each)
        self._opt_wnote_show()

    def _opt_weapons(self):
        """{'main': candidate, 'sub': candidate} he picked (None for "each set's own"), or None."""
        w = {'main': self._opt_mains.get(self.opt_main.get()) if hasattr(self, '_opt_mains') else None,
             'sub': self._opt_subs.get(self.opt_shield.get()) if hasattr(self, '_opt_subs') else None}
        return w if any(w.values()) else None

    def _opt_wset_picked(self):
        """One of his file's weapon sets: both lists set from it (what he doesn't have stays "each set's own", and says so)."""
        name = self.opt_wset.get()
        g = dict(self._opt_wsets).get(name) or {}
        m = gear_opt.find_label(self._opt_mains, g.get('main'))
        s_ = gear_opt.find_label(self._opt_subs, g.get('sub'))
        self.opt_main.set(m or gear_opt.EACH)
        self.opt_shield.set(s_ or gear_opt.EACH)
        lost = [x['name'] for x, k in ((g.get('main'), m), (g.get('sub'), s_)) if x and not k]
        self._opt_weapons_changed(keep_set=True, lost=lost)

    # ------------------------------------------------------------------ every weapon skill for one weapon (his request 2026-11-21)
    def ws_all_open(self):
        """A window: the weapon's weapon skills (ticked: the ones for his job, and the ones his file has), Build (wsdist, his own gear), each one's
        damage now and after with what every changed slot adds, then Write ticked (the usual confirm list and backup)."""
        if not self.ws_ready:
            messagebox.showinfo('GearSwap Doctor', 'wsdist is still loading - try again in a moment.')
            return
        path = getattr(self, '_opt_path', None)
        if not path:
            messagebox.showinfo('GearSwap Doctor', 'Pick a GearSwap file first.')
            return
        job, who = self._opt_job(), self.who.get()
        sub = self.opt_sub.get() or 'WAR'
        mains = [k for k in getattr(self, '_opt_mains', {}) if k != gear_opt.EACH]
        offs = [k for k in getattr(self, '_opt_subs', {}) if k != gear_opt.EACH]
        w = tk.Toplevel(self)
        w.title('Every weapon skill for one weapon')
        w.geometry('860x560')
        w.transient(self)
        top = ttk.Frame(w, padding=8)
        top.pack(fill='x')
        ttk.Label(top, text=f'{os.path.basename(path)}  ({job}/{sub})   Weapon').pack(side='left')
        wpn = SearchCombo(top, values=mains, width=26)
        wpn.pack(side='left', padx=4)
        pick = self.opt_main.get()
        wpn.set(pick if pick in mains else (mains[0] if mains else ''))
        ttk.Label(top, text='Off hand').pack(side='left', padx=(8, 0))
        off = SearchCombo(top, values=['(nothing)'] + offs, width=22)
        off.pack(side='left', padx=4)
        sh = self.opt_shield.get()
        off.set(sh if sh in offs else '(nothing)')
        status = ttk.Label(w, text='Tick the weapon skills to build, then Build. Nothing is written until you press Write ticked.', foreground='#555')
        status.pack(anchor='w', padx=10)
        frame = ttk.Frame(w)
        frame.pack(fill='both', expand=True, padx=10, pady=4)
        t = ttk.Treeview(frame, columns=('set', 'result'), show='tree headings')
        for c, h, wd in (('#0', 'Weapon skill / slot', 250), ('set', 'In your file / item', 330), ('result', 'Damage', 220)):
            t.heading(c, text=h)
            t.column(c, width=wd, anchor='w')
        sb = ttk.Scrollbar(frame, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        st = {'ticks': set(), 'rows': {}, 'results': [], 'ld': None, 'busy': False}

        def weapon_name(label):
            c = self._opt_mains.get(label) if label in getattr(self, '_opt_mains', {}) else None
            return c['name'] if c else label

        def off_name(label):
            c = self._opt_subs.get(label) if label in getattr(self, '_opt_subs', {}) else None
            return c['name'] if c else None

        def fill_choices():
            t.delete(*t.get_children())
            st['rows'], st['ticks'], st['results'] = {}, set(), []
            try:
                ld = st['ld'] = self.loaded_file(path)
                items = self.items or checks.Items()
                ch = ws_all.choices(job, weapon_name(wpn.get()), ld, items, W.gear_index(), W)
            except Exception as e:
                status.config(text=f'Could not read it: {e}')
                return
            if not ch:
                status.config(text="wsdist doesn't know that weapon, so it can't build its weapon skills.")
            for c in ch:
                if c['tick']:
                    st['ticks'].add(c['ws'])
                row = t.insert('', 'end', text=(ON if c['tick'] else OFF) + ' ' + c['ws'],
                               values=(c['have'][5:] if c['have'] else 'new set', c['note']))
                st['rows'][row] = c['ws']

        def click(e):
            row = t.identify_row(e.y)
            ws = st['rows'].get(row)
            if not ws or t.identify_column(e.x) != '#0' or st['busy']:
                return
            if ws in st['ticks']:
                st['ticks'].discard(ws)
            else:
                st['ticks'].add(ws)
            t.item(row, text=(ON if ws in st['ticks'] else OFF) + ' ' + ws)
        t.bind('<Button-1>', click, add='+')
        wpn.bind('<<ComboboxSelected>>', lambda e: fill_choices())

        def build():
            picks = [ws for ws in st['rows'].values() if ws in st['ticks']]
            if not picks or st['busy']:
                return
            st['busy'] = True
            bb.config(state='disabled')
            main, offn = weapon_name(wpn.get()), off_name(off.get())
            buffs = W.buff_spec(self.cfg.get('buffs', 'party'), self.cfg.get('buffs_custom'), 'auto', who=self.who.get())
            enemy, tp = self.cfg.get('enemy', 'Apex Toad'), self.cfg.get('ws_tp', 1000)
            st['enemy'], st['tp'] = enemy, tp

            def work():
                try:
                    items = self.items or checks.Items()
                    bags = checks.load_bags(who) or {}
                    owned_ids = set()
                    for b, c in bags.items():
                        if not b.startswith('_') and b in checks.EQUIP_BAGS:
                            owned_ids |= set(c)
                    res = ws_all.build(job, sub, main, picks, st['ld'], owned_ids, items, W.gear_index(), W, tp=tp, enemy=enemy, buffs=buffs,
                                       progress=lambda m: self.after(0, lambda m=m: status.config(text='wsdist is building: ' + m)), off=offn)
                    self.after(0, lambda: done(res))
                except Exception as e:
                    self.after(0, lambda e=e: failed(e))
            threading.Thread(target=work, daemon=True).start()

        def failed(e):
            st['busy'] = False
            bb.config(state='normal')
            status.config(text=f'wsdist could not do it: {e}')

        def done(res):
            st['busy'] = False
            bb.config(state='normal')
            st['results'] = res
            by_ws = {r['ws']: r for r in res}
            gains = self._ws_gains = {}
            nows = self._ws_new_now = {}
            base = {}
            for s in st['ld'].sets:
                if s['path'] == ws_all.BASE:
                    base = {gs_loader.SLOTS.get(k.lower(), k): (v['name'] if isinstance(v, dict) else v) for k, v in s['gear'].items()}
            for row, ws in st['rows'].items():
                t.delete(*t.get_children(row))
                r = by_ws.get(ws)
                if not r:
                    continue
                t.item(row, values=((r['path'][5:] + ('  (new)' if r['new'] else '')), ws_all.gain_text(r)))
                if r.get('error'):
                    continue
                if r['new']:
                    nows[(path, r['path'])] = base
                for gs, old, new, g in r['slots']:
                    gains[(path, r['path'], gs)] = g
                    t.insert(row, 'end', text='      ' + gs, values=(f"{fixer.item_text(old) or '(base set: nothing)'}  ->  {fixer.item_text(new)}",
                                                                    ws_all.slot_text(g)))
                if not r['slots']:
                    t.insert(row, 'end', text='      (no change)', values=('your set is already the best wsdist finds', ''))
                t.item(row, open=True)
            n = sum(1 for r in res if not r.get('error') and (r['new'] or r['slots']))
            status.config(text=f'{n} set(s) to write. "Damage": one {st["tp"]} TP weapon skill on {st["enemy"]}, now -> after; each slot: what it adds alone. '
                               'Untick any you don\'t want, then Write ticked.')
            wb_.config(state='normal' if n else 'disabled')

        def write():
            if not st['results']:
                return
            edits = ws_all.edits(st['results'], st['ld'], st['ticks'])
            if not edits:
                status.config(text='Nothing ticked to write.')
                return
            if self._apply({path: edits}) is not False:
                status.config(text='Written (a backup was made first). In game: //gs reload.')
                w.destroy()
                self.opt_load()

        bar = ttk.Frame(w, padding=8)
        bar.pack(fill='x')
        bb = ttk.Button(bar, text='Build', style='Big.TButton', command=build)
        bb.pack(side='left')
        wb_ = ttk.Button(bar, text='Write ticked', command=write, state='disabled')
        wb_.pack(side='left', padx=8)
        ttk.Button(bar, text='Close', command=w.destroy).pack(side='right')
        fill_choices()
        return {'window': w, 'tree': t, 'build': build, 'write': write, 'state': st, 'status': status, 'weapon': wpn}   # (for the tests)

    def _opt_weapons_changed(self, keep_set=False, lost=None):
        if not keep_set:
            self.opt_wset.set(gear_opt.EACH)
        allw = self.cfg.setdefault('opt_weapons', {})
        allw[os.path.basename(self._opt_path)] = {'main': self.opt_main.get(), 'sub': self.opt_shield.get(), 'set': self.opt_wset.get()}
        save_settings({'opt_weapons': allw})
        for r in self.opt_rows:
            r.pop('r', None)
            r.pop('ideas', None)
        self.opt_ctx = None
        self._opt_fill()
        self._opt_wnote_show(lost)
        self.opt_status.config(text='Weapons changed: press "Look at every set" again.')

    def _opt_wnote_show(self, lost=None):
        w = self._opt_weapons()
        why = gear_opt.weapons_ok(w)
        if why:
            text = '⚠ ' + why
        elif lost:
            text = f"not in your inventory or wardrobes: {', '.join(lost)} (that slot: each set's own)"
        elif w:
            text = 'every set is made with ' + ' + '.join(c['name'] for c in w.values() if c) + ' (not written into the sets)'
        else:
            text = ''
        self.opt_wnote.config(text=text, foreground='#c0392b' if why or lost else '#555')

    def _opt_signature(self):
        path = self.opt_paths.get(self.opt_file.get()) or ''
        def stamp(p):
            try:
                return os.path.getmtime(p)
            except OSError:
                return None
        # (file, sub job, the file's time, his bags' time, the damage taken choice)
        return (path, self.opt_sub.get(), stamp(path), stamp(os.path.join(doctor.DATA, f'bags_{self.who.get()}.json')), bool(self.opt_cap.get()),
                self.opt_main.get(), self.opt_shield.get(), checks.USE_STORED)

    def _opt_fill(self):
        t = self.opt_tree
        sel = self.opt_cur['path'] if self.opt_cur else None
        t.delete(*t.get_children())
        self.opt_iid, self.opt_group = {}, {}
        order = gear_opt.role(self._opt_job())['order']
        groups = {}
        for r in self.opt_rows:
            if gear_opt.nothing_to_add(r):            # (a missing set his gear has nothing for: not offered)
                continue
            groups.setdefault(r['group'], []).append(r)
        again = None
        for g in sorted(groups, key=lambda g: order.index(g) if g in order else 99):
            rows = groups[g]
            judged = [r for r in rows if r['judge'] in ('pld', 'idle', 'job', 'pup')]
            nb = sum(1 for r in rows if r.get('r') and r['r'].get('better'))
            label = f"{g}  ({len(rows)})" + (f"  - {nb} better" if nb else '')
            can = self._opt_tickable(rows)
            gid = t.insert('', 'end', text=label, open=bool(judged), tags=('group',),
                           values=(('☑' if all(r['path'] in self.opt_ticked for r in can) else '☐') if can else '', '', '', '', ''))
            self.opt_group[gid] = rows
            for r in rows:
                iid = t.insert(gid, 'end', text=('＋ ' if r.get('new') else '') + r['path'][len('sets.'):], values=self._opt_values(r),
                               tags=self._opt_tags(r))
                self.opt_iid[iid] = r
                if r['path'] == sel:
                    again = iid
        if again:
            t.selection_set(again)
            t.see(again)
        self._opt_tick_label()
        self._opt_marks()

    def _opt_values(self, r):
        res = r.get('r')
        focus = r.get('picked') or r['focus'] or ('damage: wsdist' if r['judge'] == 'wsdist' else '-')
        tick = ('☑' if r['path'] in self.opt_ticked else '☐') if res and (res.get('better') or (r.get('new') and res['best'])) else ''
        if r.get('error'):
            return (tick, focus, 'could not judge: ' + r['error'][:40], '', '')
        if not res:
            return (tick, focus, '(new set)' if r.get('new') else ('...' if r['judge'] in ('pld', 'idle', 'job', 'pup') else ''), '', '')
        now = 'none yet' if r.get('new') else gear_opt.short(r, res)
        best = gear_opt.short(r, res, 'best') if (res['changes'] or r.get('new')) else 'already the best'
        gain = 'new' if r.get('new') else (f"+{res['gain']:.0f} %" if res.get('better') and res['gain'] >= 1 else 'fix' if res.get('better') else '')
        return (tick, focus, now, best, gain)

    def _opt_tags(self, r):
        if r.get('new'):
            return ('new',)
        if r.get('r') and r['r'].get('better'):
            return ('better',)
        return () if r['judge'] in ('pld', 'idle', 'job', 'pup') else ('other',)

    def _opt_refresh_row(self, r):
        for iid, x in self.opt_iid.items():
            if x is r:
                self.opt_tree.item(iid, values=self._opt_values(r), tags=self._opt_tags(r))
                break

    def _opt_cap_changed(self):
        save_settings({'opt_cap_dt': bool(self.opt_cap.get())})
        self.cfg['opt_cap_dt'] = bool(self.opt_cap.get())
        for r in self.opt_rows:
            r.pop('r', None)
        self.opt_ctx = None
        self._opt_fill()
        self.opt_status.config(text='Changed: press "Look at every set" again.')

    def _opt_make_ctx(self):
        """The judge's context for this file: built again only when the file, his bags, the sub job or the damage taken choice changed."""
        sig = self._opt_signature()
        if self.opt_ctx is not None and self._opt_sig == sig:
            return self.opt_ctx
        if self.items is None:
            self.items = checks.Items()
        if self._heal_data is None:
            self._heal_data = healing.ItemData()
        job = self._opt_job()
        cands, counts = self._opt_owned()
        targets = (self.cfg.get('dt_targets') or {}).get(os.path.basename(self._opt_path)) or {}
        real.ENEMY = self.cfg.get('enemy', 'Apex Toad')       # (what a spell does is worked out against the monster he picked)
        try:
            import wsdist_runner as _W
            real.BUFFS = _W.buff_spec(self.cfg.get('buffs', 'party'), self.cfg.get('buffs_custom'), str(self.cfg.get('aftermath', 'auto')), who=self.who.get()) if self.ws_ready else None
        except Exception:
            real.BUFFS = None
        self.opt_ctx = gear_opt.Ctx(self._opt_ld, job, self.opt_sub.get(), cands, counts, self.items, self._heal_data, targets=targets,
                                    cap_dt=bool(self.opt_cap.get()), weapons=self._opt_weapons())
        self._opt_sig = sig
        return self.opt_ctx

    def opt_run(self, wait=False):
        """Judge every set (in the background; the list fills in as it goes)."""
        if self._opt_busy or not self.opt_rows:
            return
        why = gear_opt.weapons_ok(self._opt_weapons())
        if why:
            self.opt_status.config(text=why + '.')
            return
        self._opt_busy, self._opt_stopping = True, False
        self.opt_go.config(state='disabled')
        self.opt_stop_btn.config(state='normal')
        self.opt_status.config(text='Reading your gear ...')
        self.progress.config(mode='determinate', value=0)
        rows = [r for r in self.opt_rows if r['judge'] in ('pld', 'idle', 'job', 'pup') and not r.get('r')]

        def work():
            try:
                ctx = self._opt_make_ctx()
                for i, r in enumerate(rows):
                    if self._opt_stopping:
                        break
                    self._opt_post(lambda i=i, r=r: self.opt_status.config(text=f"{i + 1} / {len(rows)}: {r['path'][len('sets.'):]}"), wait)
                    gear_opt.analyze([r], ctx)
                    self._opt_post(lambda i=i, r=r: (self._opt_refresh_row(r), self.progress.config(value=100 * (i + 1) / max(1, len(rows)))), wait)
                self._opt_post(self._opt_done, wait)
            except Exception as e:
                self._opt_post(lambda e=e: self._opt_done(error=e), wait)
        if wait:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()

    def _opt_post(self, fn, wait=False):
        fn() if wait else self.after(0, fn)

    def _opt_stop(self):
        self._opt_stopping = True
        self.opt_status.config(text='Stopping after this set ...')

    def _opt_done(self, error=None):
        self._opt_busy = False
        self.opt_go.config(state='normal')
        self.opt_stop_btn.config(state='disabled')
        self.progress.config(mode='determinate', value=0)
        if error:
            self.opt_status.config(text=f'Could not finish: {error}')
            return
        judged = [r for r in self.opt_rows if r.get('r')]
        nb = sum(1 for r in judged if r['r'].get('better'))
        nn = sum(1 for r in judged if r.get('new') and r['r']['best'])
        self.opt_status.config(text=f"{len(judged)} sets judged: {nb} can be better from your gear" + (f", {nn} missing sets can be made" if nn else '')
                                    + ('' if not self._opt_stopping else ' (stopped)'))
        self._opt_fill()
        self._opt_checks_fill()
        self.opt_show()

    def _opt_checks_fill(self):
        tx = self.opt_checks
        tx.config(state='normal')
        tx.delete('1.0', 'end')
        ctx = self.opt_ctx if self.opt_ctx is not None and self._opt_sig == self._opt_signature() else None
        checks_ = gear_opt.file_checks(self.opt_rows, ctx) if ctx else []
        if not checks_:
            tx.insert('end', 'The guides\' checks on the whole file show here after "Look at every set"' +
                      (' (Paladin).' if self._opt_job() == 'PLD' else ' (written for Paladin so far).'), 'grey')
        for lv, text in checks_:
            tx.insert('end', {'bad': '✖ ', 'warn': '⚠ ', 'ok': '✔ '}[lv] + text + '\n\n', lv)
        miss = [r for r in self.opt_rows if r.get('new')]
        if miss:
            tx.insert('end', f"Sets the guides list that your file doesn't have ({len(miss)}): " + ', '.join(r['path'][len('sets.'):] for r in miss)
                      + ". They're in the list with a ＋: tick them to add them (your file's rules must use them: Mote and Selindrile files pick "
                        'sets by the spell or ability name).\n', 'warn')
        tx.config(state='disabled')
        self._opt_hp = {}
        if self._opt_job() == 'PLD' and getattr(self, '_opt_path', None):
            try:
                self._opt_hp = pld.hp_order(self._opt_ld, open(self._opt_path, encoding='utf-8', errors='replace').read())
            except Exception:
                self._opt_hp = {}
        self.opt_hp_btn.config(text=f'Put HP pieces on first ({len(self._opt_hp)} sets)' if self._opt_hp else 'HP pieces already go on first',
                               state='normal' if self._opt_hp else 'disabled')
        if self._opt_job() != 'PLD':
            self.opt_hp_btn.pack_forget()
        elif not self.opt_hp_btn.winfo_ismapped():
            self.opt_hp_btn.pack(anchor='w', pady=(4, 0), before=self.opt_names_btn)
        try:
            self._opt_names = job_guides.name_fixes(self._opt_ld) if getattr(self, '_opt_ld', None) is not None else []
        except Exception:
            self._opt_names = []
        self.opt_names_btn.config(text=f'Fix the set names ({len(self._opt_names)})' if self._opt_names else 'Set names are all real spells / abilities',
                                  state='normal' if self._opt_names else 'disabled')
        if self._opt_names and not checks_:
            tx.config(state='normal')
            tx.insert('end', '\n✖ ' + job_guides.rename_text(self._opt_names) + '\n', 'bad')
            tx.config(state='disabled')

    def _opt_click(self, e):
        """A click in the Write column ticks / unticks a set; on a group's row, every set of the group."""
        t = self.opt_tree
        if t.identify_region(e.x, e.y) != 'cell' or t.identify_column(e.x) != '#1':
            return
        iid = t.identify_row(e.y)
        if iid in self.opt_group:
            can = self._opt_tickable(self.opt_group[iid])
            if can:
                self._opt_set_ticks(can, not all(r['path'] in self.opt_ticked for r in can))
            return 'break'
        r = self.opt_iid.get(iid)
        if not r or not self._opt_values(r)[0]:
            return
        self.opt_ticked ^= {r['path']}
        self._opt_refresh_row(r)
        self._opt_tick_label()
        self._opt_marks()

    def _opt_tickable(self, rows=None):
        """The sets that can be written: better from his gear, or a missing set that can be made."""
        return [r for r in (self.opt_rows if rows is None else rows) if self._opt_values(r)[0]]

    def _opt_set_ticks(self, rows, on):
        for r in rows:
            if on:
                self.opt_ticked.add(r['path'])
            else:
                self.opt_ticked.discard(r['path'])
            self._opt_refresh_row(r)
        self._opt_tick_label()
        self._opt_marks()

    def _opt_toggle_all(self):
        """The Write header: tick every set that can be written, or untick them all when they all are."""
        can = self._opt_tickable()
        if can:
            self._opt_set_ticks(can, not all(r['path'] in self.opt_ticked for r in can))

    def _opt_marks(self):
        """The group rows' and the header's boxes show whether all their sets are ticked."""
        t = self.opt_tree
        for gid, rows in self.opt_group.items():
            can = self._opt_tickable(rows)
            t.set(gid, 'write', ('☑' if all(r['path'] in self.opt_ticked for r in can) else '☐') if can else '')
        can = self._opt_tickable()
        t.heading('write', text='Write ' + ('☑' if can and all(r['path'] in self.opt_ticked for r in can) else '☐'))

    def _opt_tick_label(self):
        self.opt_ticked &= {r['path'] for r in self.opt_rows if self._opt_values(r)[0]}
        n = len(self.opt_ticked)
        self.opt_write_btn.config(text=f'Write the ticked sets ({n})', state='normal' if n else 'disabled')

    def _opt_tick_all(self):
        for r in self.opt_rows:
            res = r.get('r')
            if res and res.get('better') and not r.get('new'):
                self.opt_ticked.add(r['path'])
        self._opt_fill()

    def _opt_untick(self):
        self._opt_set_ticks(list(self.opt_rows), False)

    def opt_show(self):
        sel = self.opt_tree.selection()
        r = self.opt_iid.get(sel[0]) if sel else None
        if not r:
            return
        self.opt_cur = r
        job = self._opt_job()
        res = r.get('r')
        self.opt_name.config(text=r['path'] + ('   (not in your file yet)' if r.get('new') else ''))
        choices = gear_opt.focus_choices(r, job)
        self.opt_focus.config(values=choices, state='readonly' if choices and not self._opt_busy else 'disabled')
        self.opt_focus.set(r.get('picked') or r['focus'] or '')
        tx = self.opt_text
        tx.config(state='normal')
        tx.delete('1.0', 'end')
        tx.insert('end', 'What it is for\n', 'h')
        tx.insert('end', (gear_opt.why_text(r, job) or '-') + '\n')
        if r.get('judge'):                                # (real results or points: PLAN.md E1 "say which is which")
            real.ENEMY = self.cfg.get('enemy', 'Apex Toad')
            tx.insert('end', gear_opt.basis(r, job)[1] + '\n')
        tx.insert('end', '\n')
        if r.get('error'):
            tx.insert('end', 'Could not judge it: ' + r['error'] + '\n')
        elif res:
            if not r.get('new'):
                tx.insert('end', 'Your set now\n', 'h')
                tx.insert('end', gear_opt.words(r, res, 'now') + '\n\n')
            tx.insert('end', 'Best from your gear\n', 'h')
            if res['changes'] or r.get('new'):
                tx.insert('end', gear_opt.words(r, res, 'best') + '\n', 'good')
                if not r.get('new'):
                    names = lambda g: {s: c['name'] for s, c in g.items() if c}  # noqa: E731
                    a, b = names(res['cur']), names(res['best'])
                    for s, v in res['changes'].items():
                        tx.insert('end', f"   {s}: {a.get(s, 'empty')}  ->  {fixer.item_text(v)}\n")
                tx.insert('end', '\n')
            else:
                tx.insert('end', 'Your set is already the best your gear can do for this.\n\n')
            tp = gear_opt.tip(r, res)
            if tp:
                tx.insert('end', 'The guides say\n', 'h')
                tx.insert('end', tp + '.\n\n')
            notes = [n for n in res.get('notes', []) if not n.startswith('judged for')]
            if notes:
                tx.insert('end', '\n'.join('· ' + n for n in notes) + '\n', 'grey')
            if r.get('ideas') is not None:
                tx.insert('end', '\nGear you don\'t have that would do more\n', 'h')
                tx.insert('end', (', '.join(f'{name} ({s})' for s, name, d in r['ideas']) or 'nothing found') + '\n')
        elif r['judge'] in ('pld', 'idle', 'job', 'pup'):
            tx.insert('end', 'Not judged yet: press "Look at every set".\n', 'grey')
        tx.config(state='disabled')
        if res:
            ch = res['changes'] if not r.get('new') else {s: 1 for s in res['best']}
            self.opt_grid_now.show({s: c['name'] for s, c in res['cur'].items() if c}, {s: '#fbe3c4' for s in ch if not r.get('new')})
            self.opt_grid_best.show({s: c['name'] for s, c in res['best'].items() if c}, {s: '#c8efc0' for s in ch})
        else:
            self.opt_grid_now.show({gs_slot(k): g['name'] for k, g in r['gear'].items() if gs_slot(k)})
            self.opt_grid_best.show({})
        can = bool(res) and (bool(res['changes']) or (bool(r.get('new')) and bool(res['best'])))
        self.opt_write_one.config(state='normal' if can and not self._opt_busy else 'disabled',
                                  text='Add this set to the file' if r.get('new') else 'Write this set')
        self.opt_build_btn.config(state='normal' if not r.get('new') else 'disabled')
        self.opt_ideas_btn.config(state='normal' if res and r['judge'] in ('pld', 'job', 'pup') and not self._opt_busy else 'disabled')

    def _opt_focus_changed(self):
        r = self.opt_cur
        if not r or self._opt_busy:
            return
        f = self.opt_focus.get()
        r['picked'] = f if f != r['focus'] else None
        allp = self.cfg.setdefault('opt_focus', {})
        mine = allp.setdefault(os.path.basename(self._opt_path), {})
        if r['picked']:
            mine[r['path']] = f
        else:
            mine.pop(r['path'], None)
        save_settings({'opt_focus': allp})
        r.pop('r', None)
        r.pop('ideas', None)
        self._opt_one(r)

    def _opt_one(self, r, wait=False):
        """Judge one set again (after he picks what it is for)."""
        self._opt_busy = True
        self.opt_status.config(text='Building ' + r['path'][len('sets.'):] + ' ...')

        def work():
            try:
                gear_opt.analyze([r], self._opt_make_ctx())
            except Exception as e:
                r['error'] = str(e)

            def done():
                self._opt_busy = False
                self._opt_refresh_row(r)
                self.opt_status.config(text='')
                self._opt_tick_label()
                self.opt_show()
            self._opt_post(done, wait)
        if wait:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()

    def _opt_ideas(self, wait=False):
        r = self.opt_cur
        if not r or not r.get('r'):
            return
        self.opt_status.config(text='Looking through every item a ' + self._opt_job() + ' can wear ...')

        def work():
            try:
                ctx = self._opt_make_ctx()
                every = job_sets.all_candidates(ctx.job, self.items, self._heal_data)
                r['ideas'] = gear_opt.ideas(r, r['r'], ctx, every)
            except Exception as e:
                r['ideas'] = []
                r['error_ideas'] = str(e)
            self._opt_post(lambda: (self.opt_status.config(text=''), self.opt_show()), wait)
        if wait:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()

    def _opt_open_build(self):
        if self.opt_cur:
            self.open_build(self._opt_path, self.opt_cur['path'])

    def _opt_write(self, rows):
        edits = [e for e in (gear_opt.edit_for(r, self._opt_ld) for r in rows) if e]
        if not edits:
            return False
        ok = self._apply({self._opt_path: edits})
        if ok is not False:
            self.opt_ticked -= {r['path'] for r in rows}
            self.loaded.pop(self._opt_path, None)
            self.opt_load(keep_sub=True)           # (sets that didn't change keep their results)
            self.opt_status.config(text=f"Written: {len(edits)} set(s). In game: //gs reload. Press \"Look at every set\" to see the file again.")
        return ok

    def opt_write_this(self):
        if self.opt_cur and self.opt_cur.get('r'):
            self._opt_write([self.opt_cur])

    def opt_write_ticked(self):
        rows = [r for r in self.opt_rows if r['path'] in self.opt_ticked and r.get('r')]
        self._opt_write(rows)

    def opt_shop(self, wait=False, files=None):
        who = self.who.get()
        files = files if files is not None else doctor.files_for(who)
        if not files:
            self.opt_shop_note.config(text='No GearSwap files for this character.')
            return
        self._shop_stop = False
        self.opt_shop_btn.config(state='disabled')
        self.opt_shop_stop.config(state='normal')
        subs = dict(self.cfg.get('subs') or {})
        if self.items is None:
            self.items = checks.Items()
        if self._heal_data is None:
            self._heal_data = healing.ItemData()

        def work():
            try:
                found = shop.collect(who, files, subs, self.items, self._heal_data,
                                     progress=lambda i, n, name: self._opt_post(lambda: self.opt_shop_note.config(text=f'{i + 1} / {n}: {name} ...'), wait),
                                     stop=lambda: self._shop_stop)
                rows, err = shop.ranked(found), None
            except Exception as e:
                rows, err = [], str(e)
            self._opt_post(lambda: self._opt_shop_done(rows, err), wait)
        if wait:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()

    def _opt_shop_done(self, rows, err=None):
        self.opt_shop_btn.config(state='normal')
        self.opt_shop_stop.config(state='disabled')
        t = self.opt_shop_tree
        t.delete(*t.get_children())
        self._shop_rows = {}
        for e in rows:
            iid = t.insert('', 'end', text=f"{e['name']} ({e['slot']})", values=(len(e['sets']), ', '.join(sorted(e['jobs'])), e['how']))
            self._shop_rows[iid] = e
            for f_, p_, _ in e['sets'][:12]:
                t.insert(iid, 'end', text='   ' + p_[len('sets.'):], values=('', '', f_))
        self.opt_shop_note.config(text=f'Could not finish: {err}' if err else
                                  (f"{len(rows)} pieces you don't own, the ones that help the most sets first. Open a piece to see which sets. "
                                   'Double-click to open its BG Wiki page.' if rows else 'Nothing found that would do more than your own gear.')
                                  + (' (stopped early)' if self._shop_stop else ''))

    def _opt_shop_open(self):
        sel = self.opt_shop_tree.selection()
        e = self._shop_rows.get(sel[0]) if sel else None
        if e and e.get('wiki'):
            webbrowser.open(e['wiki'])

    def opt_fights(self, wait=False):
        """His plan (E5): the Doctor checks itself against his recorded fights; the lines go under the file checks."""
        path = getattr(self, '_opt_path', None)
        if not path:
            return
        who, sub = self.who.get(), self.opt_sub.get()
        try:
            import wsdist_runner as _W
            spec = _W.buff_spec(self.cfg.get('buffs', 'party'), self.cfg.get('buffs_custom'), str(self.cfg.get('aftermath', 'auto')), who=self.who.get()) if self.ws_ready else None
        except Exception:
            spec = None
        self.opt_status.config(text='Reading your recorded fights ...')

        def work():
            try:
                lines, off = doctor.fight_check(who, path, sub, spec,
                                                progress=None if wait else lambda m: self.after(0, lambda: self.opt_status.config(text=m + ' ...')))
            except Exception as e:
                lines, off = [f'Could not compare: {e}'], None

            def done():
                self.opt_status.config(text='')
                tx = self.opt_checks
                tx.config(state='normal')
                tx.insert('end', '\nYour real fights\n' + '\n'.join(lines) + '\n')
                tx.see('end')
                tx.config(state='disabled')
                self.opt_nb.select(2)
            self._opt_post(done, wait)
        if wait:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()

    def opt_fix_names(self):
        if getattr(self, '_opt_names', None):
            if self._apply({self._opt_path: job_guides.rename_edits(self._opt_names)}) is not False:
                self.loaded.pop(self._opt_path, None)
                self.opt_load(keep_sub=True)

    def opt_hp_order(self):
        if getattr(self, '_opt_hp', None):
            if self._apply({self._opt_path: [('priority', sp, pr) for sp, pr in self._opt_hp.items()]}) is not False:
                self.loaded.pop(self._opt_path, None)
                self.opt_load(keep_sub=True)

    # ------------------------------------------------------------------ Healing
    # His request 2026-10-30: "do research, and figure out how to add in a features for healing and making healing sets".
    # healing.py has the game's formulas (wsdist has none): every healing set of the file with what it heals now, and the
    # best one from his own gear, for the spell he picks, with what it must also have. His numbers stay per set.
    def _healing_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_heal = tab
        self.nb.add(tab, text='★ Healing')
        top = ttk.Frame(tab)
        top.pack(fill='x')
        one = ttk.LabelFrame(top, text='1. The healing set', padding=6)
        one.pack(side='left', fill='both', expand=True)
        bar = ttk.Frame(one)
        bar.pack(fill='x')
        ttk.Label(bar, text='File').pack(side='left')
        self.heal_file = SearchCombo(bar, state='readonly', width=26)
        self.heal_file.pack(side='left', padx=4)
        self.heal_file.bind('<<ComboboxSelected>>', lambda e: self.heal_load())
        ttk.Label(bar, text='Sub job').pack(side='left', padx=(8, 0))
        self.heal_sub = SearchCombo(bar, values=JOBS, state='readonly', width=5)
        self.heal_sub.pack(side='left', padx=4)
        self.heal_sub.bind('<<ComboboxSelected>>', lambda e: self.heal_load(keep_sub=True))
        fr = ttk.Frame(one)
        fr.pack(fill='both', expand=True, pady=(4, 0))
        t = ttk.Treeview(fr, columns=('now', 'note'), show='tree headings', selectmode='browse', height=8)
        t.heading('#0', text='Set')
        t.column('#0', width=190)
        t.heading('now', text='Now')
        t.column('now', width=115)
        t.heading('note', text='')
        t.column('note', width=150)
        t.tag_configure('miss', foreground='#b36b00')
        t.tag_configure('over', foreground='#c0392b')
        sb = ttk.Scrollbar(fr, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        t.bind('<<TreeviewSelect>>', lambda e: self.heal_show())
        self.heal_tree = t

        two = ttk.LabelFrame(top, text='2. What it is judged on', padding=6)
        two.pack(side='left', fill='both', padx=(8, 0))
        self.heal_how = ttk.Label(two, text='', wraplength=300, justify='left', foreground='#555')
        self.heal_how.grid(row=0, column=0, columnspan=4, sticky='w')
        ttk.Label(two, text='Spell').grid(row=1, column=0, sticky='w', pady=(4, 0))
        self.heal_spell = SearchCombo(two, state='readonly', width=18)
        self.heal_spell.grid(row=1, column=1, columnspan=3, sticky='w', padx=4, pady=(4, 0))
        self.heal_spell.bind('<<ComboboxSelected>>', lambda e: self._heal_now())
        ttk.Label(two, text='Day / weather').grid(row=2, column=0, sticky='w')
        self.heal_day = SearchCombo(two, state='readonly', width=32, values=list(healing.DAYWX))
        self.heal_day.set(list(healing.DAYWX)[0])
        self.heal_day.grid(row=2, column=1, columnspan=3, sticky='w', padx=4, pady=2)
        self.heal_day.bind('<<ComboboxSelected>>', lambda e: self._heal_now())
        ToolTip(self.heal_day, 'Light day and weather make cures stronger. With a Hachirin-no-Obi the bonus always happens; '
                               'without it only sometimes. Picks the Obi when it helps.')
        self.heal_base = {}
        rows = (('MND', 'MND', 0, 1, 500), ('VIT', 'VIT', 0, 3, 500), ('CHR', 'CHR', 1, 1, 500), ('skill', 'Healing skill', 1, 3, 800),
                ('jp', 'Cure power (job points)', 2, 1, 200), ('fast', 'Fast Cast from job', 2, 3, 80))
        for k, label, r, c, top_ in rows:
            ttk.Label(two, text=label).grid(row=3 + r, column=c - 1, sticky='w', padx=(0 if c == 1 else 8, 0))
            v = tk.IntVar(value=0)
            ttk.Spinbox(two, from_=0, to=top_, textvariable=v, width=5, command=self._heal_now).grid(row=3 + r, column=c, sticky='w', padx=3, pady=1)
            self.heal_base[k] = v
        ttk.Label(two, text='(without gear - change them if yours differ)', foreground='#777').grid(row=6, column=0, columnspan=4, sticky='w')

        three = ttk.LabelFrame(top, text='3. It must also have', padding=6)
        three.pack(side='left', fill='both', padx=(8, 0))
        self.heal_need = {}
        for i, (k, label, tip) in enumerate((
                ('enmity', 'Enmity -', 'Less hate from curing. The gear cap is -50.'),
                ('dt', 'Damage taken (DT) %', 'Counts for both physical and magic. 50 at most.'),
                ('pdt', 'Physical (PDT) %', 'From weapons and physical TP moves.'),
                ('mdt', 'Magic (MDT) %', 'From spells and magic TP moves.'),
                ('conserve', 'Conserve MP', 'A chance of the spell costing less.'),
                ('meva', 'Magic Evasion', MEVA_TIP),
                ('sird', 'Interruption -%', 'Spell Interruption Rate Down: for tanks curing while being hit.'))):
            lb = ttk.Label(three, text=label)
            lb.grid(row=i, column=0, sticky='w')
            ToolTip(lb, tip)
            v = tk.IntVar(value=0)
            ttk.Spinbox(three, from_=0, to=1500 if k == 'meva' else 110, increment=10 if k == 'meva' else 1, textvariable=v, width=5).grid(row=i, column=1, sticky='w', padx=4, pady=1)
            self.heal_need[k] = v
        self.heal_keep = tk.BooleanVar(value=False)
        ttk.Checkbutton(three, text='Keep my weapons', variable=self.heal_keep).grid(row=7, column=0, columnspan=2, sticky='w', pady=(4, 0))
        self.heal_solace = tk.BooleanVar(value=False)
        self.heal_solace_box = ttk.Checkbutton(three, text='Count Solace stoneskin', variable=self.heal_solace)
        self.heal_solace_box.grid(row=8, column=0, columnspan=2, sticky='w')

        btns = ttk.Frame(tab)
        btns.pack(fill='x', pady=6)
        b = ttk.Button(btns, text='4. Build the best set from my gear', style='Big.TButton', command=self.heal_build)
        b.pack(side='left')
        ToolTip(b, 'Tries your gear (inventory and wardrobes; stored gear too with the box at the top) until nothing helps. Same gear, same answer. Nothing changes in the '
                   'file until you put it in.')
        self.heal_put_btn = ttk.Button(btns, text='Put it in this set', command=self.heal_put, state='disabled')
        self.heal_put_btn.pack(side='left', padx=8)
        self.heal_new_btn = ttk.Button(btns, text='Save it as a new set...', command=self.heal_save_new, state='disabled')
        self.heal_new_btn.pack(side='left')
        self.heal_status = ttk.Label(btns, text='', wraplength=560, justify='left')
        self.heal_status.pack(side='left', padx=8)
        res = ttk.LabelFrame(tab, text='Results', padding=6)
        res.pack(fill='both', expand=True)
        self.heal_head = ttk.Label(res, text='', font=('Courier New', 11))
        self.heal_head.pack(anchor='w')
        cols = ttk.Frame(res)
        cols.pack(fill='both', expand=True)
        left, right = ttk.Frame(cols), ttk.Frame(cols)
        left.pack(side='left', fill='both', expand=True, padx=(0, 4))
        right.pack(side='left', fill='both', expand=True)
        self.heal_grid_now = GearGrid(left, 'The set now', lambda: self.items)
        self.heal_grid_now.pack(fill='x')
        self.heal_now_text = ttk.Label(left, text='', justify='left', wraplength=560)
        self.heal_now_text.pack(anchor='w', pady=(4, 0))
        self.heal_grid_best = GearGrid(right, 'Best from your gear', lambda: self.items)
        self.heal_grid_best.pack(fill='x')
        self.heal_best_text = ttk.Label(right, text='', justify='left', wraplength=560)
        self.heal_best_text.pack(anchor='w', pady=(4, 0))
        self.heal_rows, self.heal_paths, self.heal_cur, self.heal_result = {}, {}, None, None
        self._heal_data = None
        self._heal_dirty = True
        self.nb.bind('<<NotebookTabChanged>>', lambda e: self.heal_load() if self._heal_dirty and
                     str(self.nb.select()) == str(self.tab_heal) else None, add='+')

    def heal_fill_files(self):
        self.heal_paths = {os.path.basename(f): f for f in doctor.files_for(self.who.get())}
        names = list(self.heal_paths)
        self.heal_file.configure(values=names)
        if self.heal_file.get() not in names:
            first = [n for n in names if checks.job_of(n) in healing.WANTED]
            self.heal_file.set((first or names or [''])[0])
        self._heal_dirty = True
        if str(self.nb.select()) == str(self.tab_heal):
            self.heal_load()

    def open_healing(self, job):
        files = self._files_of(job)
        if files and os.path.basename(files[0]['path']) in self.heal_paths:
            self.heal_file.set(os.path.basename(files[0]['path']))
            self._heal_dirty = True
        self.nb.select(self.tab_heal)
        if self._heal_dirty:
            self.heal_load()

    def _heal_values(self, vars_):
        out = {}
        for k, v in vars_.items():
            try:
                out[k] = int(v.get())
            except (tk.TclError, ValueError):
                out[k] = 0
        return out

    def _heal_base(self):
        """His numbers without gear, plus the day / weather of this set."""
        b = dict(self._heal_defaults)
        b.update(self._heal_values(self.heal_base))
        b['daywx'] = healing.DAYWX.get(self.heal_day.get(), 0)
        return b

    def _heal_cands(self, job):
        """Every item this job can wear that he owns (once per augmented copy his files name), and how many of each."""
        if self._heal_data is None:
            self._heal_data = healing.ItemData()
        owned = self.feat_owned(job, force=True)
        loaded = []
        for p in self.heal_paths.values():
            try:
                loaded.append(self.loaded_file(p))
            except Exception:
                pass
        counts = {}
        healing.NATION = None
        try:
            snap = json.load(open(os.path.join(doctor.DATA, f'bags_{self.who.get()}.json'), encoding='utf-8'))
            healing.NATION = snap.get('nation')          # ("Citizen of Windurst:" bonuses count only for that nation)
            for bag, content in doctor.snap_bags(snap).items():
                if bag in checks.EQUIP_BAGS:
                    for n, c in content.items():
                        counts[n] = counts.get(n, 0) + c
        except (OSError, ValueError):
            pass
        return healing.candidates(owned, self._heal_data, healing.known_augments(loaded), checks.load_augments(self.who.get())), counts

    def heal_load(self, keep_sub=False):
        self._heal_dirty = False
        t = self.heal_tree
        t.delete(*t.get_children())
        self.heal_rows = {}
        self.heal_result = None
        name = self.heal_file.get()
        path = self.heal_paths.get(name)
        if not path:
            self.heal_status.config(text='No GearSwap files for this character.')
            return
        job = checks.job_of(name) or 'WHM'
        if not keep_sub:
            self.heal_sub.set(self.cfg['subs'].get(job, 'WHM' if job in ('RDM', 'PLD', 'RUN') else 'SCH' if job == 'WHM' else DEFAULT_SUB.get(job, 'WAR')))
        sub = self.heal_sub.get()
        self._heal_defaults = healing.defaults(job, sub)
        mine = (self.cfg.get('heal_stats') or {}).get(job) or {}
        for k, v in self.heal_base.items():
            v.set(int(mine.get(k, self._heal_defaults.get(k, 0))))
        self._heal_job, self._heal_path = job, path
        if self.items is None:
            self.items = checks.Items()
        if self._heal_data is None:
            self._heal_data = healing.ItemData()
        ld = self.loaded_file(path)
        base = self._heal_base()
        first = None
        for s in healing.find_sets(ld):
            spell = healing.spell_for_set(s['kind'], s['path'], job, sub)
            cur = healing.set_to_gear(s['gear'], self.items, self._heal_data)
            v, tot = healing.evaluate(s['kind'], cur, base, spell)
            note = healing.short_note(s['kind'], tot, base)
            row = t.insert('', 'end', text=s['path'][len('sets.'):], values=(healing.fmt_value(s['kind'], v), note),
                           tags=('over',) if 'wasted' in note else ())
            self.heal_rows[row] = {'path': s['path'], 'kind': s['kind'], 'gear': s['gear'], 'new': False}
            first = first or row
        for k in healing.missing_sets(ld, job, sub):
            row = t.insert('', 'end', text='＋ ' + healing.NEW_PATH[k][len('sets.'):], values=('none yet', healing.KINDS[k]['title']), tags=('miss',))
            self.heal_rows[row] = {'path': healing.NEW_PATH[k], 'kind': k, 'gear': {}, 'new': True}
            first = first or row
        self.heal_status.config(text='' if first else f'No healing sets in {name}, and {job} / {sub} doesn\'t usually need any.')
        if first:
            t.selection_set(first)
            t.see(first)
            self.heal_show()
        else:
            self.heal_head.config(text='')
            self.heal_grid_now.show({})
            self.heal_grid_best.show({})

    def heal_show(self):
        sel = self.heal_tree.selection()
        rec = self.heal_rows.get(sel[0]) if sel else None
        if not rec:
            return
        self.heal_cur = rec
        kind = rec['kind']
        K = healing.KINDS[kind]
        job, sub = self._heal_job, self.heal_sub.get()
        how = K['how']
        spells = healing.spells_for(kind, job)          # (a Blue Mage's cures are its blue magic: Magic Fruit ... - #10, Pb)
        if spells != list(K['spells']):
            try:
                import job_sets
                how = job_sets.FOCUS['Blue magic: cures']['how']
            except Exception:
                pass
        self.heal_how.config(text=K['title'] + ': ' + how)
        h = healing.hints(rec['path'], job)
        saved = ((self.cfg.get('heal_targets') or {}).get(os.path.basename(self._heal_path)) or {}).get(rec['path']) or {}
        spell = saved.get('spell') or healing.spell_for_set(kind, rec['path'], job, sub)
        self.heal_spell.configure(values=spells, state='readonly' if spells else 'disabled')
        self.heal_spell.set(spell or '')
        days = list(healing.DAYWX)
        self.heal_day.set(saved.get('day') or next((d for d in days if healing.DAYWX[d] == h['daywx']), days[0]))
        need = saved.get('need', h['need'])
        for k, v in self.heal_need.items():
            v.set(int(need.get(k, 0)))
        self.heal_keep.set(saved.get('keep', h['keep_weapons']))
        self.heal_solace.set(saved.get('solace', h['solace'] and kind == 'cure'))
        self.heal_solace_box.config(state='normal' if kind == 'cure' else 'disabled')
        self._heal_now()

    def _heal_now(self):
        """The set as it is, with the numbers as they are now."""
        rec = self.heal_cur
        if not rec:
            return
        self.heal_result = None
        self.heal_put_btn.config(state='disabled')
        self.heal_new_btn.config(state='disabled')
        base = self._heal_base()
        spell = self.heal_spell.get() or None
        cur = healing.set_to_gear(rec['gear'], self.items, self._heal_data)
        v, tot = healing.evaluate(rec['kind'], cur, base, spell)
        self.heal_head.config(text=('(this set is not in the file yet)' if rec['new'] else
                                    f"{spell or healing.KINDS[rec['kind']]['title']}: {healing.fmt_value(rec['kind'], v)}"))
        self.heal_grid_now.show({s: c['name'] for s, c in cur.items()})
        self.heal_grid_best.show({})
        self.heal_now_text.config(text='' if rec['new'] else '\n'.join(healing.describe(rec['kind'], tot, base, v, spell)))
        self.heal_best_text.config(text='')

    def heal_build(self, wait=False):
        rec = self.heal_cur
        if not rec:
            messagebox.showinfo('GearSwap Doctor', 'Pick a set on the left first.')
            return
        job, sub = self._heal_job, self.heal_sub.get()
        base = self._heal_base()
        spell = self.heal_spell.get() or None
        need = {k: v for k, v in self._heal_values(self.heal_need).items() if v}
        keep, solace, kind = bool(self.heal_keep.get()), bool(self.heal_solace.get()), rec['kind']
        cands, counts = self._heal_cands(job)
        cur = healing.set_to_gear(rec['gear'], self.items, self._heal_data, cands=cands)
        self._heal_last_cands, self._heal_last_counts = cands, counts
        if not cands:
            self.heal_status.config(text='No saved bags for this character yet: Check now makes the list (from Steward or findAll).')
            return
        # remembered per set
        allt = self.cfg.setdefault('heal_targets', {})
        allt.setdefault(os.path.basename(self._heal_path), {})[rec['path']] = {'spell': spell, 'day': self.heal_day.get(), 'need': need,
                                                                               'keep': keep, 'solace': solace}
        stats = self.cfg.setdefault('heal_stats', {})
        stats[job] = self._heal_values(self.heal_base)
        save_settings({'heal_targets': allt, 'heal_stats': stats})
        self.heal_status.config(text='Trying your gear ...')
        self.progress.config(mode='indeterminate'); self.progress.start(12)

        def work():
            try:
                best, val, now = healing.build(kind, cands, cur, base, job, sub, spell=spell, need=need, keep_weapons=keep, solace=solace, counts=counts)
                done = lambda: self._heal_done(rec, cur, best, val, now, base, spell, need, keep)  # noqa: E731
            except Exception as e:
                done = lambda e=e: self._heal_failed(e)  # noqa: E731
            self.after(0, done) if not wait else done()
        if wait:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()

    def _heal_failed(self, e):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.heal_status.config(text=f'Could not build it: {e}')

    def _heal_done(self, rec, cur, best, val, now, base, spell, need, keep):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        kind = rec['kind']
        v0, t0 = healing.evaluate(kind, cur, base, spell)
        v1, t1 = healing.evaluate(kind, best, base, spell)
        ch = healing.changes(cur, best, keep)
        names = {s: c['name'] for s, c in best.items()}
        self.heal_grid_now.show({s: c['name'] for s, c in cur.items()}, {s: '#fbe3c4' for s in ch})
        self.heal_grid_best.show(names, {s: '#c8efc0' for s in ch if s in names})
        self.heal_now_text.config(text='' if rec['new'] else '\n'.join(healing.describe(kind, t0, base, v0, spell)))
        self.heal_best_text.config(text='\n'.join(healing.describe(kind, t1, base, v1, spell)))
        label = spell or healing.KINDS[kind]['title']
        self.heal_head.config(text=f'{label}:  ' + (f'best {healing.fmt_value(kind, v1)}' if rec['new'] else
                                                    f'your set {healing.fmt_value(kind, v0)}   ->   best {healing.fmt_value(kind, v1)}'))
        short = healing.shortfall(t1, need)
        words = []
        if short:
            words.append(f"⚠ Your gear can't reach everything in part 3: this is the closest ({short} short in all).")
        elif need:
            words.append('✔ It has everything in part 3.')
        if not ch:
            words.append('Your set is already the best your gear can do for this.')
        if rec['new']:
            sty = features.style_of(open(self._heal_path, encoding='utf-8', errors='replace').read())
            if sty == 'plain':
                words.append('Your file has its own rules: also tick "Healing sets go on for healing spells" in Add features.')
        self.heal_status.config(text=' '.join(words))
        self.heal_result = {'rec': rec, 'changes': ch, 'gear': {s: healing.gs_name(c) for s, c in best.items()
                                                                if not (keep and s in ('main', 'sub'))}}
        self.heal_put_btn.config(text='Add this set to the file' if rec['new'] else 'Put it in this set',
                                 state='normal' if (ch or rec['new']) and self.heal_result['gear'] else 'disabled')
        self.heal_new_btn.config(state='normal' if self.heal_result['gear'] and not rec['new'] else 'disabled')
        self._heal_pick_ctx = {'rec': rec, 'cur': cur, 'best': dict(best), 'base': base, 'spell': spell, 'need': need, 'keep': keep,
                               'cands': getattr(self, '_heal_last_cands', None) or [],
                               'counts': getattr(self, '_heal_last_counts', None) or {}, 'words': ' '.join(words)}
        self._heal_offer()

    def _heal_offer(self):
        """A dropdown in every slot of the best healing set (his request 2026-11-24: "this should also have the drop down boxes"): the gear he owns
        that fits, the best for this set first (each judged in the set on its own). A pick is judged again (_heal_picked)."""
        ctx = self._heal_pick_ctx
        kind, best, base, spell = ctx['rec']['kind'], ctx['best'], ctx['base'], ctx['spell']
        for row in GRID:
            for slot in row:
                if slot == 'range' or (ctx['keep'] and slot in ('main', 'sub')):
                    continue
                seen, scored = set(), []
                for c in ctx['cands']:
                    if c['name'].lower() in seen or not healing.fits(c, slot):
                        continue
                    seen.add(c['name'].lower())
                    try:
                        v = healing.evaluate(kind, dict(best, **{slot: c}), base, spell)[0]
                    except Exception:
                        v = 0
                    scored.append((-(v if isinstance(v, (int, float)) else 0), c['name']))
                choices = [n for _v, n in sorted(scored)][:40]
                cur = best[slot]['name'] if best.get(slot) else ''
                if cur and cur not in choices:
                    choices = [cur] + choices
                if choices:
                    self.heal_grid_best.pick(slot, ([] if cur else [PICK_ONE]) + choices, cur or PICK_ONE, self._heal_picked)

    def _heal_picked(self, slot, name):
        """He picked an item from a slot's dropdown: the set is judged again with it, and Put it in / Save it as use it."""
        ctx = getattr(self, '_heal_pick_ctx', None)
        if name == PICK_ONE or not ctx or not self.heal_result:
            return
        c = next((c for c in ctx['cands'] if c['name'].lower() == name.lower() and healing.fits(c, slot)), None)
        if c is None:
            return
        rec, cur, kind, base, spell, keep = ctx['rec'], ctx['cur'], ctx['rec']['kind'], ctx['base'], ctx['spell'], ctx['keep']
        best = ctx['best']
        best[slot] = c
        for s_, x in list(best.items()):           # (Onca Suit takes the legs' place, a cloak the head's: the other piece comes off, 2026-12-03)
            if x and s_ != slot and (s_ in (c.get('blocks') or ()) or slot in (x.get('blocks') or ())):
                best[s_] = None
                if self.heal_grid_best.picks.get(s_):
                    self.heal_grid_best.picks[s_].set(PICK_ONE)
        for other in {'ear1': 'ear2', 'ear2': 'ear1', 'ring1': 'ring2', 'ring2': 'ring1'}.get(slot, '').split() or []:
            have = sum(n for k, n in ctx['counts'].items() if k.lower() == c['name'].lower()) or 1
            if have < 2 and best.get(other) and best[other]['name'] == c['name'] and best[other].get('augments') == c.get('augments'):
                if self.heal_grid_best.picks.get(other):
                    self.heal_grid_best.picks[other].set(PICK_ONE)
                best.pop(other)
        v0, _t0 = healing.evaluate(kind, cur, base, spell)
        v1, t1 = healing.evaluate(kind, best, base, spell)
        ch = healing.changes(cur, best, keep)
        names = {s: c['name'] for s, c in best.items()}
        self.heal_grid_now.show({s: c['name'] for s, c in cur.items()}, {s: '#fbe3c4' for s in ch})
        self.heal_grid_best.show(names, {s: '#c8efc0' for s in ch if s in names}, keep_picks=True)
        self.heal_best_text.config(text='\n'.join(healing.describe(kind, t1, base, v1, spell)))
        label = spell or healing.KINDS[kind]['title']
        self.heal_head.config(text=f'{label}:  ' + (f'with your picks {healing.fmt_value(kind, v1)}' if rec['new'] else
                                                    f'your set {healing.fmt_value(kind, v0)}   ->   with your picks {healing.fmt_value(kind, v1)}'))
        short = healing.shortfall(t1, ctx['need'])
        self.heal_status.config(text=(f"⚠ With your picks it misses part 3 by {short} in all." if short else ctx['words']))
        self.heal_result = {'rec': rec, 'changes': ch, 'gear': {s: healing.gs_name(c) for s, c in best.items()
                                                                if not (keep and s in ('main', 'sub'))}}
        self.heal_put_btn.config(state='normal' if (ch or rec['new']) and self.heal_result['gear'] else 'disabled')
        self.heal_new_btn.config(state='normal' if self.heal_result['gear'] and not rec['new'] else 'disabled')

    def _heal_after_apply(self):
        self.loaded.pop(self._heal_path, None)
        self._heal_dirty = True
        self.heal_load(keep_sub=True)

    def heal_put(self):
        r = self.heal_result
        if not r:
            return
        rec = r['rec']
        if rec['new']:
            anchors = [s['path'] for s in self.loaded_file(self._heal_path).sets]
            edit = ('new', rec['path'], dict(r['gear']), anchors)
        else:
            edit = ('slots', rec['path'], dict(r['changes']))
        if self._apply({self._heal_path: [edit]}) is not False:
            self._heal_after_apply()

    def heal_save_new(self):
        r = self.heal_result
        if not r:
            return
        rec = r['rec']
        from tkinter import simpledialog
        name = simpledialog.askstring('GearSwap Doctor - save as a new set',
                                      f"A name for the new set. It goes right after {rec['path']} in the file:\n\n"
                                      f"    {rec['path']}.<name>\n\nFor example Solace, DT, SIRD. (GearSwap only uses it when your "
                                      "file's rules ask for it.)", initialvalue='DT', parent=self)
        if not name:
            return
        name = name.strip()
        new_path = rec['path'] + ('.' + name if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', name) else '["' + name.replace('"', '') + '"]')
        if self._apply({self._heal_path: [('add', rec['path'], new_path, dict(r['gear']))]}) is not False:
            self._heal_after_apply()

    # ------------------------------------------------------------------ Nuking
    # His request 2026-12-09: "make a new gear tab for nuking gear specifically similar to healing" (elemental magic, blue magic,
    # helix spells). nuke.py says which sets are nuke sets and what their numbers are; the damage is magic.py's (wsdist's spell
    # maths, the Doctor's own magical blue magic). The same steps as Healing: the set, what it's judged on, what it must also have.
    def _nuke_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_nuke = tab
        self.nb.add(tab, text='★ Nuking')
        top = ttk.Frame(tab)
        top.pack(fill='x')
        one = ttk.LabelFrame(top, text='1. The nuke set', padding=6)
        one.pack(side='left', fill='both', expand=True)
        bar = ttk.Frame(one)
        bar.pack(fill='x')
        ttk.Label(bar, text='File').pack(side='left')
        self.nuke_file = SearchCombo(bar, state='readonly', width=26)
        self.nuke_file.pack(side='left', padx=4)
        self.nuke_file.bind('<<ComboboxSelected>>', lambda e: self.nuke_load())
        ttk.Label(bar, text='Sub job').pack(side='left', padx=(8, 0))
        self.nuke_sub = SearchCombo(bar, values=JOBS, state='readonly', width=5)
        self.nuke_sub.pack(side='left', padx=4)
        self.nuke_sub.bind('<<ComboboxSelected>>', lambda e: self.nuke_load(keep_sub=True))
        fr = ttk.Frame(one)
        fr.pack(fill='both', expand=True, pady=(4, 0))
        t = ttk.Treeview(fr, columns=('now', 'note'), show='tree headings', selectmode='browse', height=8)
        t.heading('#0', text='Set')
        t.column('#0', width=210)
        t.heading('now', text='Now (a cast)')
        t.column('now', width=95)
        t.heading('note', text='')
        t.column('note', width=150)
        t.tag_configure('miss', foreground='#b36b00')
        t.tag_configure('over', foreground='#c0392b')
        sb = ttk.Scrollbar(fr, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        t.bind('<<TreeviewSelect>>', lambda e: self.nuke_show())
        self.nuke_tree = t

        two = ttk.LabelFrame(top, text='2. What it is judged on', padding=6)
        two.pack(side='left', fill='both', padx=(8, 0))
        self.nuke_how = ttk.Label(two, text='', wraplength=300, justify='left', foreground='#555')
        self.nuke_how.grid(row=0, column=0, columnspan=4, sticky='w')
        ttk.Label(two, text='Spell').grid(row=1, column=0, sticky='w', pady=(4, 0))
        self.nuke_spell = SearchCombo(two, state='readonly', width=18)
        self.nuke_spell.grid(row=1, column=1, columnspan=3, sticky='w', padx=4, pady=(4, 0))
        self.nuke_spell.bind('<<ComboboxSelected>>', lambda e: self._nuke_now())
        self.nuke_burst = tk.BooleanVar(value=False)
        cb = ttk.Checkbutton(two, text='Magic burst', variable=self.nuke_burst, command=self._nuke_now)
        cb.grid(row=2, column=0, columnspan=2, sticky='w')
        ToolTip(cb, 'Cast into a skillchain: +35 % and more. Magic Burst Damage gear stops at +40 %; Burst Damage II, the job trait '
                    'and job points go past it.')
        ttk.Label(two, text='Enemy').grid(row=3, column=0, sticky='w')
        self.nuke_enemy = SearchCombo(two, values=self.enemy_list, width=26, state='readonly')
        self.nuke_enemy.set(self.cfg.get('enemy') or (self.enemy_list or [''])[0])
        self.nuke_enemy.grid(row=3, column=1, columnspan=3, sticky='w', padx=4, pady=1)
        self.nuke_enemy.bind('<<ComboboxSelected>>', lambda e: self._nuke_now())
        ttk.Label(two, text='Buffs').grid(row=4, column=0, sticky='w')
        self.nuke_buffs = self._buffs_box(two)
        self.nuke_buffs.grid(row=4, column=1, columnspan=3, sticky='w', padx=4, pady=1)
        self.nuke_buffs.bind('<<ComboboxSelected>>', lambda e: self._nuke_now(), add='+')
        ToolTip(self.nuke_buffs, BUFF_HELP)
        sch = ttk.LabelFrame(two, text='Scholar', padding=4)
        sch.grid(row=5, column=0, columnspan=4, sticky='we', pady=(4, 0))
        ttk.Label(sch, text='Storm').grid(row=0, column=0, sticky='w')
        self.nuke_storm = SearchCombo(sch, values=magic.STORMS, state='readonly', width=16)
        self.nuke_storm.set('None')
        self.nuke_storm.grid(row=0, column=1, columnspan=2, sticky='w', padx=4)
        self.nuke_storm.bind('<<ComboboxSelected>>', lambda e: self._nuke_now())
        self.nuke_klim, self.nuke_ebul, self.nuke_dark = tk.BooleanVar(), tk.BooleanVar(), tk.BooleanVar(value=True)
        self.nuke_sch_boxes = []
        for i, (v, label, tip) in enumerate(((self.nuke_klim, 'Klimaform', 'Magic Accuracy +15; with Arbatel Loafers, more damage in '
                                                                            'matching weather.'),
                                             (self.nuke_ebul, 'Ebullience', '+20 % on the next black magic (Arbatel Bonnet +3: +41 %).'),
                                             (self.nuke_dark, 'Dark Arts', 'A helix lasts 168 s (18 more hits) with Dark Arts at 99, 90 s '
                                                                           'without.'))):
            b = ttk.Checkbutton(sch, text=label, variable=v, command=self._nuke_now)
            b.grid(row=1, column=i, sticky='w', padx=(0, 6))
            ToolTip(b, tip)
            self.nuke_sch_boxes.append(b)
        self.nuke_sch_boxes.append(self.nuke_storm)

        three = ttk.LabelFrame(top, text='3. It must also have', padding=6)
        three.pack(side='left', fill='both', padx=(8, 0))
        self.nuke_need = {}
        for i, (k, label, tip) in enumerate((
                ('dt', 'Damage taken (DT) %', 'Counts for both physical and magic. 50 at most.'),
                ('pdt', 'Physical (PDT) %', 'From weapons and physical TP moves.'),
                ('mdt', 'Magic (MDT) %', 'From spells and magic TP moves.'))):
            lb = ttk.Label(three, text=label)
            lb.grid(row=i, column=0, sticky='w')
            ToolTip(lb, tip)
            v = tk.IntVar(value=0)
            ttk.Spinbox(three, from_=0, to=50, textvariable=v, width=5).grid(row=i, column=1, sticky='w', padx=4, pady=1)
            self.nuke_need[k] = v
        self.nuke_keep = tk.BooleanVar(value=False)
        kb = ttk.Checkbutton(three, text='Keep my weapons', variable=self.nuke_keep)
        kb.grid(row=4, column=0, columnspan=2, sticky='w', pady=(4, 0))
        ToolTip(kb, 'A mage (BLM, SCH, GEO, WHM) may change staff and grip for a nuke; a BLU or RDM keeps its weapons (TP).')

        btns = ttk.Frame(tab)
        btns.pack(fill='x', pady=6)
        b = ttk.Button(btns, text='4. Build the best set from my gear', style='Big.TButton', command=self.nuke_build)
        b.pack(side='left')
        ToolTip(b, 'wsdist tries your gear (inventory and wardrobes; stored gear too with the box at the top) for this spell. Nothing changes in the file until you put it in.')
        self.nuke_put_btn = ttk.Button(btns, text='Put it in this set', command=self.nuke_put, state='disabled')
        self.nuke_put_btn.pack(side='left', padx=8)
        self.nuke_new_btn = ttk.Button(btns, text='Save it as a new set...', command=self.nuke_save_new, state='disabled')
        self.nuke_new_btn.pack(side='left')
        self.nuke_status = ttk.Label(btns, text='', wraplength=560, justify='left')
        self.nuke_status.pack(side='left', padx=8)
        res = ttk.LabelFrame(tab, text='Results', padding=6)
        res.pack(fill='both', expand=True)
        self.nuke_head = ttk.Label(res, text='', font=('Courier New', 11))
        self.nuke_head.pack(anchor='w')
        cols = ttk.Frame(res)
        cols.pack(fill='both', expand=True)
        left, right = ttk.Frame(cols), ttk.Frame(cols)
        left.pack(side='left', fill='both', expand=True, padx=(0, 4))
        right.pack(side='left', fill='both', expand=True)
        self.nuke_grid_now = GearGrid(left, 'The set now', lambda: self.items)
        self.nuke_grid_now.pack(fill='x')
        self.nuke_now_text = ttk.Label(left, text='', justify='left', wraplength=560)
        self.nuke_now_text.pack(anchor='w', pady=(4, 0))
        self.nuke_grid_best = GearGrid(right, 'Best from your gear', lambda: self.items)
        self.nuke_grid_best.pack(fill='x')
        self.nuke_best_text = ttk.Label(right, text='', justify='left', wraplength=560)
        self.nuke_best_text.pack(anchor='w', pady=(4, 0))
        self.nuke_rows, self.nuke_paths, self.nuke_cur, self.nuke_result = {}, {}, None, None
        self._nuke_dirty = True
        self._nuke_job = self._nuke_path = None
        self.nb.bind('<<NotebookTabChanged>>', lambda e: self.nuke_load() if self._nuke_dirty and
                     str(self.nb.select()) == str(self.tab_nuke) else None, add='+')

    def nuke_fill_files(self):
        self.nuke_paths = {os.path.basename(f): f for f in doctor.files_for(self.who.get())}
        names = list(self.nuke_paths)
        self.nuke_file.configure(values=names)
        if self.nuke_file.get() not in names:
            first = [n for n in names if checks.job_of(n) in nuke.WANTED]
            self.nuke_file.set((first or names or [''])[0])
        self._nuke_dirty = True
        if str(self.nb.select()) == str(self.tab_nuke):
            self.nuke_load()

    def open_nuking(self, job):
        files = self._files_of(job)
        if files and os.path.basename(files[0]['path']) in self.nuke_paths:
            self.nuke_file.set(os.path.basename(files[0]['path']))
            self._nuke_dirty = True
        self.nb.select(self.tab_nuke)
        if self._nuke_dirty:
            self.nuke_load()

    def _nuke_ctx(self):
        """(job, sub, enemy, buffs, opts, spell) as the boxes say now."""
        job, sub = self._nuke_job, self.nuke_sub.get()
        spell = self.nuke_spell.get() or nuke.default_spell(job, (self.nuke_cur or {}).get('key', 'nuke'))
        opts = {'burst': bool(self.nuke_burst.get()), 'storm': 'None', 'ebullience': False, 'klimaform': False}
        if job == 'SCH':
            opts.update(storm=self.nuke_storm.get() or 'None', ebullience=bool(self.nuke_ebul.get()), klimaform=bool(self.nuke_klim.get()))
        key = buff_key(self.nuke_buffs.get())
        buffs = W.buff_spec(key, self.cfg.get('buffs_custom'), 'auto', who=self.who.get())
        return job, sub, self.nuke_enemy.get() or 'Apex Toad', buffs, opts, spell

    def _nuke_owned(self):
        """The ids of everything in his inventory and wardrobes (his real copies: ranks, augments)."""
        owned_ids = set()
        for b_, c in (checks.load_bags(self.who.get()) or {}).items():
            if not b_.startswith('_') and b_ in checks.EQUIP_BAGS:
                owned_ids |= set(c)
        return owned_ids

    def _nuke_plan(self, gear, owned_ids=None, free=False):
        """magic.plan for a set of this file; the set as it is uses his own copies (owned_ids), so the list, the set now and a
        build all show the same number."""
        ld = self.loaded_file(self._nuke_path)
        weapons = [(s['path'], s['gear']) for s in ld.sets if s['path'].startswith('sets.weapons')]
        if owned_ids is None:
            owned_ids = self._nuke_owned()
        return magic.plan(self._nuke_job, self.nuke_sub.get(), gear, weapons, owned_ids, self.items, W.gear_index(), free=free)

    def nuke_load(self, keep_sub=False):
        self._nuke_dirty = False
        t = self.nuke_tree
        t.delete(*t.get_children())
        self.nuke_rows, self.nuke_result, self.nuke_cur = {}, None, None
        name = self.nuke_file.get()
        path = self.nuke_paths.get(name)
        if not path:
            self.nuke_status.config(text='No GearSwap files for this character.')
            return
        if not updater.installed():
            self.nuke_status.config(text='wsdist has to be downloaded first (Settings > Download wsdist now): the spell maths are wsdist\'s.')
            return
        job = checks.job_of(name) or 'BLM'
        if not keep_sub:
            self.nuke_sub.set(self.cfg['subs'].get(job, 'SCH' if job in ('BLM', 'GEO') else 'RDM' if job in ('SCH', 'BLU') else DEFAULT_SUB.get(job, 'RDM')))
        self._nuke_job, self._nuke_path = job, path
        if self.items is None:
            self.items = checks.Items()
        ld = self.loaded_file(path)
        saved_all = (self.cfg.get('nuke_targets') or {}).get(name) or {}
        buffs = W.buff_spec(buff_key(self.nuke_buffs.get()), self.cfg.get('buffs_custom'), 'auto', who=self.who.get())
        first = None
        for s in nuke.find_sets(ld, job):
            sv = saved_all.get(s['path']) or {}
            spell = sv.get('spell') or s['spell']
            opts = sv.get('opts') or magic.default_options(job, spell, s['burst'])
            try:
                cur = self._nuke_plan(s['gear'])[1]
                enemy = sv.get('enemy') if sv.get('enemy') in (self.enemy_list or []) else (self.nuke_enemy.get() or 'Apex Toad')
                v = magic.value(job, self.nuke_sub.get(), spell, cur, enemy_name=enemy, buffs=buffs, opts=opts)
                st = nuke.stats(job, self.nuke_sub.get(), cur, spell, opts, buffs)
                now, note = f'{v:,.0f}', nuke.short_note(st, s['key'])
            except Exception as e:                         # (one odd set doesn't stop the list)
                now, note = '?', f'could not judge it: {e}'[:60]
            label = s['path'][len('sets.'):] + (' (on its nuke set)' if s['under'] else '')
            row = t.insert('', 'end', text=label, values=(now, note), tags=('over',) if 'wasted' in note else ())
            self.nuke_rows[row] = dict(s, new=False)
            first = first or row
        for k, words, p in nuke.missing_sets(ld, job):
            row = t.insert('', 'end', text='＋ ' + p[len('sets.'):], values=('none yet', words), tags=('miss',))
            self.nuke_rows[row] = {'path': p, 'key': k, 'spell': nuke.default_spell(job, k), 'burst': k in ('burst', 'blueburst'),
                                   'gear': {}, 'own': {}, 'under': None, 'new': True}
            first = first or row
        self.nuke_status.config(text='' if first else f'No nuke sets in {name}, and {job} doesn\'t usually nuke.')
        if first:
            t.selection_set(first)
            t.see(first)
            self.nuke_show()
        else:
            self.nuke_head.config(text='')
            self.nuke_grid_now.show({})
            self.nuke_grid_best.show({})

    def nuke_show(self):
        sel = self.nuke_tree.selection()
        rec = self.nuke_rows.get(sel[0]) if sel else None
        if not rec:
            return
        self.nuke_cur = rec
        job = self._nuke_job
        self.nuke_how.config(text=nuke.HOW[rec['key']] + (f"\n(Worn on top of {rec['under']}: judged as worn.)" if rec['under'] else ''))
        saved = ((self.cfg.get('nuke_targets') or {}).get(os.path.basename(self._nuke_path)) or {}).get(rec['path']) or {}
        spells = nuke.spells_for(job, rec['key'])
        spell = saved.get('spell') or rec['spell']
        self.nuke_spell.configure(values=spells)
        self.nuke_spell.set(spell if spell in spells or spell in magic.BLUE else (spells or [''])[0])
        opts = saved.get('opts') or magic.default_options(job, spell, rec['burst'])
        self.nuke_burst.set(bool(opts.get('burst')))
        self.nuke_storm.set(opts.get('storm') or 'None')
        self.nuke_klim.set(bool(opts.get('klimaform')))
        self.nuke_ebul.set(bool(opts.get('ebullience')))
        self.nuke_dark.set(saved.get('dark', True))
        for w_ in self.nuke_sch_boxes:
            w_.configure(state=('readonly' if w_ is self.nuke_storm else 'normal') if job == 'SCH' else 'disabled')
        if saved.get('enemy') in (self.enemy_list or []):
            self.nuke_enemy.set(saved['enemy'])
        need = saved.get('need') or {}
        for k, v in self.nuke_need.items():
            v.set(int(need.get(k, 0)))
        self.nuke_keep.set(saved.get('keep', not magic.free_weapons(job)))
        self._nuke_now()

    def _nuke_words(self, job, sub, gear, spell, opts, enemy, buffs, value):
        hx = None
        if spell in magic.HELIX:
            hx = nuke.helix_total(job, sub, gear, spell, opts, enemy, buffs, dark_arts=bool(self.nuke_dark.get()))
        st = nuke.stats(job, sub, gear, spell, opts, buffs, enemy=enemy)
        return nuke.describe(st, job, spell, opts, value, hx, enemy=enemy), st

    def _nuke_names(self, gear):
        return {W.GS_SLOT[s_]: doctor._gs_name(e, self.items) for s_, e in gear.items() if e and e.get('Name') != 'Empty'}

    def _nuke_now(self):
        """The set as it is, with the boxes as they are now."""
        rec = self.nuke_cur
        if not rec:
            return
        self.nuke_result = None
        self.nuke_put_btn.config(state='disabled')
        self.nuke_new_btn.config(state='disabled')
        self.nuke_best_text.config(text='')
        self.nuke_grid_best.show({})
        if rec['new']:
            self.nuke_head.config(text='(this set is not in the file yet: build it from your gear)')
            self.nuke_grid_now.show({})
            self.nuke_now_text.config(text='')
            return
        job, sub, enemy, buffs, opts, spell = self._nuke_ctx()
        try:
            cur = self._nuke_plan(rec['gear'])[1]
            v = magic.value(job, sub, spell, cur, enemy_name=enemy, buffs=buffs, opts=opts)
            lines, _st = self._nuke_words(job, sub, cur, spell, opts, enemy, buffs, v)
        except Exception as e:
            self.nuke_status.config(text=f'Could not judge it: {e}')
            return
        self.nuke_head.config(text=f"{magic.words(spell, opts)}: {v:,.0f}")
        self.nuke_grid_now.show(self._nuke_names(cur))
        self.nuke_now_text.config(text='\n'.join(lines))

    def nuke_build(self, wait=False):
        rec = self.nuke_cur
        if not rec:
            messagebox.showinfo('GearSwap Doctor', 'Pick a set on the left first.')
            return
        job, sub, enemy, buffs, opts, spell = self._nuke_ctx()
        need = {k: v for k, v in self._heal_values(self.nuke_need).items() if v}
        keep = bool(self.nuke_keep.get())
        allt = self.cfg.setdefault('nuke_targets', {})
        allt.setdefault(os.path.basename(self._nuke_path), {})[rec['path']] = {
            'spell': spell, 'opts': opts, 'enemy': enemy, 'need': need, 'keep': keep, 'dark': bool(self.nuke_dark.get())}
        save_settings({'nuke_targets': allt})
        owned_ids = self._nuke_owned()
        if not owned_ids:
            self.nuke_status.config(text='No saved bags for this character yet: Check now makes the list (from Steward or findAll).')
            return
        self.nuke_status.config(text='wsdist is trying your gear ...')
        self.progress.config(mode='indeterminate'); self.progress.start(12)

        def work():
            try:
                free = magic.free_weapons(job) and not keep
                owned, cur, notes = self._nuke_plan(rec['gear'], owned_ids, free=free)
                req = W.dt_requirement(need)
                info = {}
                try:                                     # (#19: as the check-up and Sim tab - his file's obi feature puts these on itself)
                    drop = doctor.obi_drop(self.loaded_file(self._nuke_path), job, spell=spell)
                except Exception:
                    drop = ()
                best, dmg, now = magic.best_set(job, sub, spell, owned, cur, enemy_name=enemy, req=req, info=info, buffs=buffs, opts=opts,
                                                path=rec.get('path'), exclude=drop)
                if drop:
                    cur = doctor.refilled_cur(cur, info)
                    notes = [doctor.obi_note(drop, info.get('refilled'))] + list(notes or [])
                best = {s_: e for s_, e in best.items() if e and e.get('Name') != 'Empty'}
                ctx = {'rec': rec, 'cur': cur, 'best': best, 'owned': owned, 'notes': notes, 'job': job, 'sub': sub, 'enemy': enemy,
                       'buffs': buffs, 'opts': opts, 'spell': spell, 'need': need, 'keep': keep, 'info': info, 'now': now}
                done = lambda: self._nuke_done(ctx)  # noqa: E731
            except Exception as e:
                done = lambda e=e: self._nuke_failed(e)  # noqa: E731
            done() if wait else self.after(0, done)
        if wait:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()

    def _nuke_failed(self, e):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.nuke_status.config(text=f'Could not build it: {e}')

    def _nuke_changes(self, ctx):
        """{gs slot: what goes in the file} for every slot the best set changes (the hood rule: a hooded cloak takes the head)."""
        cur, best, keep = ctx['cur'], ctx['best'], ctx['keep']
        ch = {}
        for s_, e in best.items():
            gs = W.GS_SLOT[s_]
            if keep and gs in ('main', 'sub'):
                continue
            c = cur.get(s_)
            if ctx['rec']['new'] or not c or c.get('Name2') != e.get('Name2'):
                ch[gs] = doctor.gs_item(e, self.items)
        body = best.get('body', {}).get('Name')
        if body in magic.HOODED and (cur.get('head') or magic.head_in(ctx['rec'].get('own'))):
            ch['head'] = 'empty'
        main = best.get('main') or {}
        if 'main' in ch and not keep and main.get('Skill Type') in ('Club', 'Dagger', 'Sword', 'Axe', 'Katana') and 'sub' not in ch \
                and any(str(k).lower() == 'sub' for k in (ctx['rec'].get('gear') or {})):
            ch['sub'] = 'empty'                   # (a one-handed weapon: the set's grip comes off)
        return ch

    def _nuke_done(self, ctx):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self._nuke_ctx_last = ctx
        self._nuke_show_result(ctx, first=True)
        self._nuke_offer()

    def _nuke_show_result(self, ctx, first=False):
        rec, cur, best = ctx['rec'], ctx['cur'], ctx['best']
        job, sub, spell, opts, enemy, buffs = ctx['job'], ctx['sub'], ctx['spell'], ctx['opts'], ctx['enemy'], ctx['buffs']
        v1 = magic.value(job, sub, spell, best, enemy_name=enemy, buffs=buffs, opts=opts)
        v0 = ctx['now'] if not rec['new'] else None
        ch = self._nuke_changes(ctx)
        marks_now = {s_: '#fbe3c4' for s_ in ch}
        if not rec['new']:
            self.nuke_grid_now.show(self._nuke_names(cur), marks_now)
            self.nuke_now_text.config(text='\n'.join(self._nuke_words(job, sub, cur, spell, opts, enemy, buffs, v0)[0]))
        names = self._nuke_names(best)
        if ch.get('head') == 'empty':
            names.pop('head', None)
        self.nuke_grid_best.show(names, {s_: '#c8efc0' for s_ in ch}, keep_picks=not first)
        self.nuke_best_text.config(text='\n'.join(self._nuke_words(job, sub, best, spell, opts, enemy, buffs, v1)[0]))
        label = magic.words(spell, opts)
        what = 'best' if first else 'with your picks'
        if v0:
            pct = (v1 - v0) / v0 * 100 if v0 else 0
            self.nuke_head.config(text=f'{label}:  your set {v0:,.0f}   ->   {what} {v1:,.0f}  ({pct:+.1f}%)')
        else:
            self.nuke_head.config(text=f'{label}:  {what} {v1:,.0f}')
        words = []
        info = ctx['info']
        if ctx['need'] and info.get('best'):
            has = info['best']
            words.append(f"Damage taken: physical {-has[0]:g} %, magic {-has[1]:g} %.")
        if not ch:
            words.append('Your set is already the best your gear can do for this.')
        if ctx['notes']:
            words.append('Note: ' + '; '.join(ctx['notes'][:3]) + '.')
        if rec.get('under'):
            words.append(f"Only the changed slots go in {rec['path']}; {rec['under']} stays as it is.")
        if rec['new']:
            sty = features.style_of(open(self._nuke_path, encoding='utf-8', errors='replace').read())
            if sty == 'plain':
                words.append('Your file has its own rules: it may not use a new set until its rules name it.')
        self.nuke_status.config(text=' '.join(words))
        self.nuke_result = {'rec': rec, 'changes': ch, 'gear': {W.GS_SLOT[s_]: doctor.gs_item(e, self.items) for s_, e in best.items()
                                                                 if not (ctx['keep'] and W.GS_SLOT[s_] in ('main', 'sub'))}}
        if ch.get('head') == 'empty':
            self.nuke_result['gear']['head'] = 'empty'
        self.nuke_put_btn.config(text='Add this set to the file' if rec['new'] else 'Put it in this set',
                                 state='normal' if (ch or rec['new']) and self.nuke_result['gear'] else 'disabled')
        self.nuke_new_btn.config(state='normal' if self.nuke_result['gear'] and not rec['new'] else 'disabled')

    def _nuke_offer(self):
        """A dropdown in every slot of the best set (as on Healing): the gear he owns that fits, best for this spell first."""
        ctx = self._nuke_ctx_last
        best = ctx['best']
        job, sub, spell, opts, enemy, buffs = ctx['job'], ctx['sub'], ctx['spell'], ctx['opts'], ctx['enemy'], ctx['buffs']
        for row in GRID:
            for gs in row:
                s_ = W.SLOT_MAP.get(gs)
                if not s_ or gs == 'range' or (ctx['keep'] and gs in ('main', 'sub')):
                    continue
                opts_ = ctx['owned'].get(s_) or []
                seen, scored = set(), []
                for e in opts_:
                    if e['Name2'] in seen:
                        continue
                    seen.add(e['Name2'])
                    try:
                        v = magic.value(job, sub, spell, dict(best, **{s_: e}), enemy_name=enemy, buffs=buffs, opts=opts)
                    except Exception:
                        v = 0
                    scored.append((-v, e['Name2']))
                choices = [n for _v, n in sorted(scored)][:40]
                cur = best[s_]['Name2'] if best.get(s_) else ''
                if cur and cur not in choices:
                    choices = [cur] + choices
                if choices:
                    self.nuke_grid_best.pick(gs, ([] if cur else [PICK_ONE]) + choices, cur or PICK_ONE, self._nuke_picked)

    def _nuke_picked(self, gs, name):
        ctx = getattr(self, '_nuke_ctx_last', None)
        if name == PICK_ONE or not ctx:
            return
        s_ = W.SLOT_MAP.get(gs)
        e = next((x for x in ctx['owned'].get(s_) or [] if x['Name2'] == name), None)
        if e is None:
            return
        ctx['best'][s_] = e
        pair = {'ring1': 'ring2', 'ring2': 'ring1', 'ear1': 'ear2', 'ear2': 'ear1'}.get(s_)
        if pair and ctx['best'].get(pair, {}).get('Name2') == name:          # (one copy can't be in both ears / rings)
            ctx['best'].pop(pair)
            if self.nuke_grid_best.picks.get(W.GS_SLOT[pair]):
                self.nuke_grid_best.picks[W.GS_SLOT[pair]].set(PICK_ONE)
        self._nuke_show_result(ctx)

    def _nuke_after_apply(self):
        self.loaded.pop(self._nuke_path, None)
        self._nuke_dirty = True
        self.nuke_load(keep_sub=True)

    def nuke_put(self):
        r = self.nuke_result
        if not r:
            return
        rec = r['rec']
        if rec['new']:
            anchors = [s['path'] for s in self.loaded_file(self._nuke_path).sets]
            edit = ('new', rec['path'], dict(r['gear']), anchors)
        else:
            edit = ('slots', rec['path'], dict(r['changes']))
        if self._apply({self._nuke_path: [edit]}) is not False:
            self._nuke_after_apply()

    def nuke_save_new(self):
        r = self.nuke_result
        if not r:
            return
        rec = r['rec']
        from tkinter import simpledialog
        name = simpledialog.askstring('GearSwap Doctor - save as a new set',
                                      f"A name for the new set. It goes right after {rec['path']} in the file:\n\n"
                                      f"    {rec['path']}.<name>\n\nFor example Resistant, DT, Occult. (GearSwap only uses it when your "
                                      "file's rules ask for it.)", initialvalue='DT', parent=self)
        if not name:
            return
        name = name.strip()
        new_path = rec['path'] + ('.' + name if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', name) else '["' + name.replace('"', '') + '"]')
        if self._apply({self._nuke_path: [('add', rec['path'], new_path, dict(r['gear']))]}) is not False:
            self._nuke_after_apply()

    # ------------------------------------------------------------------ Create a GearSwap
    # His request 2026-10-31: "add a create gearswap ... that will create a brand new gearswap if one does not exist with recommended sets based on current inventory.
    # make sure its a new tab and a full suite". gs_create.py has the plan and the file; this is the job, the weapons, the sets, the features, the result, the file.
    def _create_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text='★ Create GearSwap')
        self.tab_create = tab
        ttk.Label(tab, text="Makes a brand new GearSwap file for a job that doesn't have one, with recommended sets built from the gear in this character's bags. "
                            "For a job that has a file, it only adds the sets the file doesn't have: yours stay as they are. Pick the job, untick what you don't want, build, look, then create.",
                  wraplength=1100, justify='left').pack(anchor='w', pady=(0, 6))
        top = ttk.LabelFrame(tab, text='1. The job', padding=6)
        top.pack(fill='x')
        ttk.Label(top, text='Job').pack(side='left')
        self.cr_job = SearchCombo(top, values=gs_create.ALL_JOBS, state='readonly', width=6)
        self.cr_job.pack(side='left', padx=(4, 12))
        self.cr_job.bind('<<ComboboxSelected>>', lambda e: self.cr_load())
        ttk.Label(top, text='Sub job').pack(side='left')
        self.cr_sub = SearchCombo(top, values=[subjobs.ALL, 'WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG', 'SMN', 'BLU', 'COR', 'PUP', 'DNC', 'SCH', 'GEO', 'RUN'], state='readonly', width=6)
        self.cr_sub.set(subjobs.ALL)         # (his ask 2026-12-31: "address all possible subjobs and preemptively make gear sets for them")
        self.cr_sub.pack(side='left', padx=(4, 12))
        ToolTip(self.cr_sub, "ALL: a set for the spells and abilities of every sub job (cures, Phalanx, Utsusemi, Waltz, Provoke, Drain, "
                             "dual wield with /NIN or /DNC ...), so you can change sub job without touching the file. The job's own sets are "
                             "judged with the sub job you use most (Settings).\nOr pick one sub job for a shorter file.")
        self.cr_sub.bind('<<ComboboxSelected>>', lambda e: self.cr_load())
        ttk.Label(top, text='Kind of file').pack(side='left')
        self.cr_style = SearchCombo(top, values=['Standalone', 'Mote', 'GSD library'], state='readonly', width=11)
        self.cr_style.set('Mote')            # (his request 2026-11-29: a complete Mote file for every job, by default)
        self.cr_style.pack(side='left', padx=(4, 4))
        self.cr_style.bind('<<ComboboxSelected>>', lambda e: self._cr_fill_sets() if getattr(self, 'cr_weapon_rows', None) is not None else None, add='+')
        ToolTip(self.cr_style, "Mote (the full file): uses Mote-Include, which comes with GearSwap - every mode and key Mote has, the job's own rules "
                               "(songs, rolls, steps, pets, arts, runes...), a set for every ability your gear boosts, Doom, Treasure Hunter, "
                               "dual wield by haste, obi, magic burst. The keys are listed at the top of the file.\n"
                               "GSD library: the same complete file on GearSwap Doctor's own library (GSD-Include, put in GearSwap's data "
                               "folder for you): the same modes, keys and job rules, shorter file, //gs c help in game.\n"
                               "Standalone: a short file with all its rules inside, nothing else needed; F9 fight mode, F10 idle mode.")
        ttk.Button(top, text='Jobs without a file', command=self.cr_missing).pack(side='left', padx=12)
        self.cr_note = ttk.Label(top, text='', foreground='#b36b00', wraplength=620, justify='left')
        self.cr_note.pack(side='left', padx=6)
        # (his ask 2026-11-30: pick a GearSwap file he has, move it to the GSD library, the new file in its place, the old one backed up)
        conv = ttk.LabelFrame(tab, text='Or: move a GearSwap file you have to the GSD library (it replaces the file; the old one is backed up)', padding=6)
        conv.pack(fill='x', pady=(6, 0))
        ttk.Label(conv, text='File').pack(side='left')
        self.cr_conv_file = SearchCombo(conv, values=[], state='readonly', width=34, postcommand=self._cr_conv_files)
        self.cr_conv_file.pack(side='left', padx=(4, 8))
        ttk.Button(conv, text='Convert and replace', command=self.cr_convert).pack(side='left')
        self.cr_conv_note = ttk.Label(conv, text='', wraplength=700, justify='left')
        self.cr_conv_note.pack(side='left', padx=8)
        ToolTip(self.cr_conv_file, "This character's GearSwap files that aren't on the library yet. The new file is <Name>_<JOB>.lua, which GearSwap "
                                   "loads by itself; the old file (and a Selindrile _Gear file or an earlier _gsd try for that job) goes to "
                                   "_backup_<date>_before_library in GearSwap's data folder. The library is put in GearSwap's data folder too.")
        mid = ttk.Frame(tab)
        mid.pack(fill='both', expand=True, pady=6)
        left = ttk.Frame(mid)
        left.pack(side='left', fill='both')
        wf = ttk.LabelFrame(left, text='2. Weapons (the first is what the sets are judged with; the others go in the file to swap to)', padding=4)
        wf.pack(fill='x')
        self.cr_weapons = ttk.Treeview(wf, columns=('sub',), show='tree headings', height=5, selectmode='browse')
        self.cr_weapons.heading('#0', text='Main hand')
        self.cr_weapons.heading('sub', text='Sub')
        self.cr_weapons.column('#0', width=250)
        self.cr_weapons.column('sub', width=170)
        self.cr_weapons.pack(fill='x')
        self.cr_weapons.bind('<Button-1>', self._cr_click)
        # (his ask 2026-12-08: add weapons to a file he already has, without deleting or replacing it)
        self.cr_addw_btn = ttk.Button(wf, text='Add ticked weapons to my file', command=self.cr_add_weapons, state='disabled')
        self.cr_addw_btn.pack(side='left', anchor='w', pady=(4, 0))
        # (his ask 2026-12-26: "a way to add in main/sub without having to redo the entire gearswap ... sometimes i get new weapons")
        self.cr_addone_btn = ttk.Button(wf, text='Add a new weapon (pick main and sub)...', command=self.cr_add_one, state='disabled')
        self.cr_addone_btn.pack(side='left', anchor='w', padx=6, pady=(4, 0))
        ToolTip(self.cr_addone_btn, "Got a new weapon? Pick it as the main hand, pick what goes in the sub slot, and it's added to your "
                                    "file as one weapon set. Every weapon you own for this job is in the list, even brand new ones. "
                                    "Nothing else in the file changes, and a backup is made first.")
        ToolTip(self.cr_addw_btn, "For a job you already have a file for: the ticked weapons are added to it as weapon sets "
                                  "(sets.weapons.<Name>), and to the list your weapon key goes through. Nothing else in the file "
                                  "changes, weapons it already has are skipped, and a backup is made first.")
        sf = ttk.LabelFrame(left, text='3. The sets (click a box to leave one out)', padding=4)
        sf.pack(fill='both', expand=True, pady=(4, 0))
        self.cr_sets = ttk.Treeview(sf, columns=('what',), show='tree headings', height=14, selectmode='browse')
        self.cr_sets.heading('#0', text='Set')
        self.cr_sets.heading('what', text='For')
        self.cr_sets.column('#0', width=250)
        self.cr_sets.column('what', width=210)
        self.cr_sets.tag_configure('group', font=('Segoe UI', 9, 'bold'))
        sb = ttk.Scrollbar(sf, orient='vertical', command=self.cr_sets.yview)
        self.cr_sets.configure(yscrollcommand=sb.set)
        self.cr_sets.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        self.cr_sets.bind('<Button-1>', self._cr_click)
        ff = ttk.LabelFrame(left, text='4. Add features too', padding=4)
        ff.pack(fill='x', pady=(4, 0))
        self.cr_feat = {}
        for i, key in enumerate(('doom', 'obi', 'haste', 'aftermath', 'fights', 'th')):
            v = tk.BooleanVar(value=key in ('doom', 'haste', 'fights'))
            ttk.Checkbutton(ff, text=features.BY_KEY[key]['title'], variable=v).grid(row=i // 2, column=i % 2, sticky='w', padx=(0, 10))
            self.cr_feat[key] = v
        right = ttk.Frame(mid)
        right.pack(side='left', fill='both', expand=True, padx=(8, 0))
        bar = ttk.Frame(right)
        bar.pack(fill='x')
        self.cr_build_btn = ttk.Button(bar, text='5. Build the sets from my gear', style='Big.TButton', command=self.cr_build)
        self.cr_build_btn.pack(side='left')
        self.cr_create_btn = ttk.Button(bar, text='6. Create the file', style='Big.TButton', command=self.cr_create, state='disabled')
        self.cr_create_btn.pack(side='left', padx=8)
        # (he asked 2026-12-31 to add the sub job sets to the files he already has: every file at once)
        self.cr_all_btn = ttk.Button(bar, text='Update all my files...', command=self.cr_all)
        self.cr_all_btn.pack(side='left', padx=(0, 8))
        ToolTip(self.cr_all_btn, "The sub job sets for every job this character has a file for, in one go. It lists what each file is missing, builds "
                                 "the ones you leave ticked, and shows them to you. Nothing is saved until you press Add.")
        self.cr_status = ttk.Label(bar, text='', wraplength=480, justify='left')
        self.cr_status.pack(side='left', padx=6)
        pw = ttk.Notebook(right)
        pw.pack(fill='both', expand=True, pady=(6, 0))
        p1 = ttk.Frame(pw, padding=4)
        pw.add(p1, text='The sets')
        self.cr_result = ttk.Treeview(p1, columns=('note',), show='tree headings', height=9, selectmode='browse')
        self.cr_result.heading('#0', text='Set')
        self.cr_result.heading('note', text='What it has')
        self.cr_result.column('#0', width=240)
        self.cr_result.column('note', width=520)
        self.cr_result.pack(fill='x')
        self.cr_result.bind('<<TreeviewSelect>>', lambda e: self._cr_show())
        self.cr_grid = GearGrid(p1, 'The set', lambda: self.items)
        self.cr_grid.pack(fill='both', expand=True, pady=(6, 0))
        p2 = ttk.Frame(pw, padding=4)
        pw.add(p2, text='The file')
        self.cr_text = tk.Text(p2, wrap='none', font=MONO)
        ys = ttk.Scrollbar(p2, orient='vertical', command=self.cr_text.yview)
        self.cr_text.configure(yscrollcommand=ys.set)
        ys.pack(side='right', fill='y')
        self.cr_text.pack(side='left', fill='both', expand=True)
        self.cr_built = {}
        self.cr_picked = {}                  # {set: ticked} for the boxes he clicked
        self.cr_add_style, self.cr_have_paths, self.cr_exists, self.cr_weapon_list = None, [], [], []
        self.cr_recs = {}
        self.cr_weapon_rows = {}

    def _cr_folder(self):
        return doctor.GS_DATA

    def _cr_ids(self):
        bags = checks.load_bags(self.who.get()) or {}
        ids, counts = set(), {}
        for b, c in bags.items():
            if not b.startswith('_') and b in checks.EQUIP_BAGS:
                ids |= set(c)
        return ids, bags

    def cr_missing(self):
        have = {checks.job_of(p) for p in doctor.files_for(self.who.get(), self._cr_folder())}
        none = [j for j in gs_create.ALL_JOBS if j not in have]
        messagebox.showinfo('GearSwap Doctor', f"{self.who.get()} has no GearSwap file for: {', '.join(none) or 'nothing: every job has one'}.")

    def cr_load(self):
        """The job or sub job changed: what he has, the weapons to use, the sets to make."""
        job, sub = self.cr_job.get(), self.cr_sub.get()
        if not job:
            return
        if sub == job:                                       # (a job can't sub itself)
            sub = 'SAM' if job == 'WAR' else 'WAR'
            self.cr_sub.set(sub)
        who = self.who.get()
        self.cr_built, self.cr_recs, self.cr_add_plan = {}, {}, None
        self.cr_sets.delete(*self.cr_sets.get_children())
        self.cr_create_btn.config(state='disabled')
        self.cr_text.delete('1.0', 'end')
        self.cr_result.delete(*self.cr_result.get_children())
        self.cr_grid.show({})
        have = gs_create.existing(who, job, self._cr_folder())
        self.cr_exists = have
        # (a file he has: the sets it doesn't have can be added to it, when it looks its sets up by the names the Doctor uses)
        path = self._cr_file_for_job()
        self.cr_add_style, self.cr_have_paths = None, []
        if path:
            try:
                ld = self.loaded_file(path)
                self.cr_add_style = None if ld.error else sets_add.style_of(path)
                self.cr_have_paths = [s['path'] for s in ld.sets]
            except Exception:
                pass
        note = ''
        if path:
            note = f"{who} already has {os.path.basename(path)} for {job}: its sets stay as they are. "
            note += ("Below is what it doesn't have, with the sub job sets ticked: Build, look, then add them to the file."
                     if self.cr_add_style else "It has its own rules, so new sets would not be used: move it to the GSD library first (below), then come back here.")
        self.cr_note.config(text=note)
        self.cr_build_btn.config(state='normal' if not path or self.cr_add_style else 'disabled')
        self.cr_create_btn.config(text='6. Add them to my file' if path else '6. Create the file')
        self.cr_addw_btn.config(state='normal' if have else 'disabled')
        self.cr_addone_btn.config(state='normal' if have else 'disabled')
        ids, _bags = self._cr_ids()
        if not self.ws_ready:
            self.cr_status.config(text='wsdist is still loading - pick the job again in a moment.')
            return
        index = W.gear_index()
        items = self.items or checks.Items()
        entries = gs_create.weapon_entries(ids, items, index, W)
        weapons = gs_create.owned_weapons(job, entries, index)
        grips = sorted({e['Name'] for e in entries if e.get('Type') == 'Grip' and job.lower() in e['Jobs']})
        t = self.cr_weapons
        t.delete(*t.get_children())
        self.cr_weapon_rows = {}
        self.cr_weapon_list = weapons
        gun, bullet = job_rules.ranged_for(job, entries, items, ids)
        self.cr_note.config(text=self.cr_note.cget('text') + (f"  {job} keeps {gun}" + (f" with {bullet}" if bullet else '') + " in the file: its ammo slot only takes what goes with it." if gun else ''))
        for i, e in enumerate(weapons[:12]):
            off = gs_create.sub_for(e, weapons, job, sub, grips)
            shown = off or ''
            if sub == subjobs.ALL and not off and gs_create.sub_for(e, weapons, job, 'NIN', []):
                shown = gs_create.sub_for(e, weapons, job, 'NIN', []) + ' (/NIN, /DNC)'
            row = t.insert('', 'end', text=f"{ON if i < 3 else OFF} {e['Name']}", values=(shown,))
            self.cr_weapon_rows[row] = {'main': e['Name'], 'sub': off, 'on': i < 3, 'entry': e, 'range': gun, 'ammo': bullet}
        self.cr_picked = {}
        self._cr_fill_sets()
        self.cr_status.config(text='' if weapons or job in gs_create.MAGES else f"No weapon {job} can use in {who}'s bags that wsdist knows.")

    def _cr_fill_sets(self):
        job, sub = self.cr_job.get(), self.cr_sub.get()
        ticked = [r['entry'] for r in self.cr_weapon_rows.values() if r['on']]
        style = self.cr_add_style or self.cr_style.get()
        recs = subjobs.plan(job, sub, ticked or [], W, style=style, main_sub=self._cr_main_sub(), owned=self.cr_weapon_list)
        if self.cr_exists:
            recs = subjobs.missing(recs, self.cr_have_paths)
            recs.sort(key=lambda r: not r['on'])             # (what will be added first)
        t = self.cr_sets
        t.delete(*t.get_children())
        self.cr_recs = {}
        groups = {}
        for r in recs:
            g = groups.get(r['group'])
            if not g:
                g = groups[r['group']] = t.insert('', 'end', text=r['group'], open=True, tags=('group',))
            on = self.cr_picked.get(r['path'], r.get('on', True))
            row = t.insert(g, 'end', text=f"{ON if on else OFF} {r['path'][len('sets.'):]}", values=(r['title'],))
            self.cr_recs[row] = dict(r, on=on)
        for name, g in groups.items():
            t.item(g, values=('(click here: the whole group on or off)',))
        if not recs and self.cr_exists:
            self.cr_status.config(text='Nothing to add: the file has a set for everything this job and its sub jobs do.')

    def _cr_click(self, e):
        t = e.widget
        row = t.identify_row(e.y)
        if t is self.cr_weapons and row in self.cr_weapon_rows:
            rec = self.cr_weapon_rows[row]
            rec['on'] = not rec['on']
            t.item(row, text=f"{ON if rec['on'] else OFF} {rec['main']}")
            self._cr_fill_sets()
            return 'break'
        if t is self.cr_sets and row in self.cr_recs:
            rec = self.cr_recs[row]
            rec['on'] = not rec['on']
            self.cr_picked[rec['path']] = rec['on']
            t.item(row, text=f"{ON if rec['on'] else OFF} {rec['path'][len('sets.'):]}")
            return 'break'
        if t is self.cr_sets and row and 'indicator' not in str(t.identify_element(e.x, e.y)):      # (a group's title: all of it on, or all off; its arrow still folds it)
            kids = [k for k in t.get_children(row) if k in self.cr_recs]
            on = not all(self.cr_recs[k]['on'] for k in kids)
            for k in kids:
                rec = self.cr_recs[k]
                rec['on'] = self.cr_picked[rec['path']] = on
                t.item(k, text=f"{ON if on else OFF} {rec['path'][len('sets.'):]}")
            return 'break'
        return None

    def cr_build(self):
        job, sub, who = self.cr_job.get(), self.cr_sub.get(), self.who.get()
        if not job or self.cr_exists and not self.cr_add_style:
            return
        if not checks.load_bags(who):
            messagebox.showinfo('GearSwap Doctor', f"No saved bags for {who}: the Doctor needs Steward's or findAll's copy of what they own.")
            return
        recs = [r for r in self.cr_recs.values() if r['on']]
        weapons = [r for r in self.cr_weapon_rows.values() if r['on']]
        first = weapons[0] if weapons else {}
        weapons = subjobs.weapon_sets(weapons, job, sub, self.cr_weapon_list)
        adding = bool(self.cr_exists)
        if sub == subjobs.ALL:
            sub = self._cr_main_sub()
        if not recs:
            self.cr_status.config(text='No set is ticked: the file has everything already, or tick one in the list.')
            return
        self.cr_build_btn.config(state='disabled')
        self.progress.config(mode='determinate', value=0, maximum=max(1, len(recs)))
        buffs = W.buff_spec(self.cfg.get('buffs', 'party'), self.cfg.get('buffs_custom'), 'auto', who=self.who.get())
        enemy = self.cfg.get('enemy', 'Apex Toad')

        def work():
            try:
                items = self.items or checks.Items()
                data = self._heal_data or healing.ItemData()
                self._heal_data = data
                self.cr_load_files = [self.loaded_file(p) for p in doctor.files_for(who, self._cr_folder())]
                ctx = sets_all.context(who, job, sub, first.get('main'), first.get('sub'), (first.get('entry') or {}).get('Skill Type'), items, data, self.cr_load_files, buffs, enemy, W)
                cands = ctx['cands']
                built, notes = {}, {}
                for i, r in enumerate(recs):
                    self.after(0, lambda i=i, r=r: (self.progress.config(value=i), self.cr_status.config(text=f"Building {i + 1} of {len(recs)}: {r['path']}")))
                    try:
                        gear, note = gs_create.build_one(r, ctx)
                    except Exception as e:
                        gear, note = {}, f'could not build it: {e}'
                    notes[r['path']] = note
                    if gear:
                        built[r['path']] = gear
                # gear that names one of the job's abilities (Souleater, Blood Weapon...)
                for name, g in ({} if adding else gs_create.ability_sets(cands, data, gs_create.ability_names(os.path.join(checks.WINDOWER, 'res')), items, job)).items():
                    p = f'sets.precast.JA["{name}"]'
                    if p in built:                                  # (a PLD's: already the enmity set with that piece)
                        continue
                    built[p] = {s: healing.gs_name(c) for s, c in g.items()}
                    notes[p] = 'gear that names this ability'
                self.after(0, lambda: self._cr_built(built, notes, weapons))
            except Exception as e:
                self.after(0, lambda e=e: self._cr_failed(e))
        threading.Thread(target=work, daemon=True).start()

    def _cr_failed(self, e):
        self.progress.config(value=0)
        self.cr_build_btn.config(state='normal')
        self.cr_status.config(text=f'It could not build them: {e}')

    def _cr_built(self, built, notes, weapons):
        import datetime
        self.progress.config(value=0)
        self.cr_build_btn.config(state='normal')
        self.cr_built = built
        t = self.cr_result
        t.delete(*t.get_children())
        self.cr_rows = {}
        for p in sorted(notes, key=lambda x: x):
            away = self.away_words([built.get(p) or {}])
            row = t.insert('', 'end', text=p[len('sets.'):], values=(f"{notes[p]}{'  |  ' if notes[p] and away else ''}{away}",))
            self.cr_rows[row] = p
        name, job = self.who.get(), self.cr_job.get()
        if self.cr_exists:
            self._cr_built_add(built, notes)
            return
        self.cr_file_text = gs_create.render(name, job, self.cr_style.get(), built, [{'key': w.get('key'), 'main': w['main'], 'sub': w.get('sub'), 'range': w.get('range'), 'ammo': w.get('ammo')} for w in weapons], VERSION, datetime.date.today().isoformat(),
                                             sub=self.cr_sub.get())
        self.cr_text.delete('1.0', 'end')
        self.cr_text.insert('1.0', self.cr_file_text)
        empty = [p for p in notes if p not in built]
        self.cr_status.config(text=f"{len(built)} sets ready" + (f", {len(empty)} empty (no gear for them)" if empty else '') + '. Look them over, then create the file. ' + self._away_count(built.values()))
        self.cr_create_btn.config(state='normal' if built else 'disabled')
        kids = t.get_children()
        if kids:
            t.selection_set(kids[0])

    def _cr_main_sub(self):
        """The sub job the job's own sets are judged with: the one picked, or with ALL the one he uses most (Settings)."""
        return self._usual_sub(self.cr_job.get(), self.cr_sub.get())

    def _usual_sub(self, job, sub=subjobs.ALL):
        if sub == subjobs.ALL:
            sub = (self.cfg.get('subs') or {}).get(job, DEFAULT_SUB.get(job, 'WAR'))
        return sub if sub != job else 'SAM' if job == 'WAR' else 'WAR'

    def _cr_built_add(self, built, notes):
        """The sets are built for a job that has a file: what would be added to it, shown on the page 'The file'."""
        path = self._cr_file_for_job()
        self.cr_add_plan = None
        try:
            self.cr_add_plan = sets_add.plan(path, built, self.cr_job.get())
        except Exception as e:
            self.cr_status.config(text=f"These can't be added to {os.path.basename(path or '?')}: {e}")
            return
        new = self.cr_add_plan['added']
        self.cr_text.delete('1.0', 'end')
        self.cr_text.insert('1.0', '\n'.join(self.cr_add_plan['lines']))
        empty = [p for p in notes if p not in built]
        self.cr_status.config(text=f"{len(new)} new sets for {os.path.basename(path)}" + (f", {len(empty)} left out (none of your gear helps them)" if empty else '')
                              + ('. Look them over, then add them. ' if new else '. ') + self._away_count(built.values()))
        self.cr_create_btn.config(state='normal' if new else 'disabled')
        kids = self.cr_result.get_children()
        if kids:
            self.cr_result.selection_set(kids[0])

    def _cr_add_sets(self):
        res = getattr(self, 'cr_add_plan', None)
        if not res or not res['text']:
            return
        name = os.path.basename(res['path'])
        if not getattr(self, 'auto_confirm', False) and not messagebox.askyesno(
                'GearSwap Doctor', f"Add {len(res['added'])} new sets to {name}?\n\nThe sets it has now are not changed. A backup is made first."):
            return
        try:
            res = sets_add.plan(res['path'], self.cr_built, self.cr_job.get())      # (the file as it is now)
            if self.cr_add_style == 'GSD library':
                gsd_library.install(self._cr_folder())
            sets_add.write(res)
        except Exception as e:
            messagebox.showerror('GearSwap Doctor', f'Not added: {e}')
            return
        self.loaded.clear()
        self.cr_load()
        self.cr_status.config(text=f"Added {len(res['added'])} sets to {name}. In game: //gs reload. To undo it: the Backups tab. " + self._away_count(self.cr_built.values()))
        self._files_changed()

    def _cr_show(self):
        sel = self.cr_result.selection()
        p = self.cr_rows.get(sel[0]) if sel else None
        gear = self.cr_built.get(p) or {}
        self.cr_grid.show({s: (v['name'] if isinstance(v, dict) else v) for s, v in gear.items()})

    def cr_create(self):
        name, job = self.who.get(), self.cr_job.get()
        if self.cr_exists:
            self._cr_add_sets()
            return
        path = gs_create.path_for(name, job, self._cr_folder())
        if gs_create.existing(name, job, self._cr_folder()) or os.path.exists(path):
            messagebox.showinfo('GearSwap Doctor', f'{name} has a file for {job} now: nothing was written.')
            return
        if not getattr(self, 'auto_confirm', False) and not messagebox.askyesno('GearSwap Doctor', f'Create {os.path.basename(path)} with {len(self.cr_built)} sets?\n\nNo other file is changed.'):
            return
        try:
            if self.cr_style.get() == 'GSD library':
                gsd_library.install(self._cr_folder())         # (the library the new file includes: copied only when missing or older)
            gs_create.write(path, self.cr_file_text)
            on = {k: dict(features.defaults(features.BY_KEY[k], self.feat_owned(job), [s for s in self.cr_built], job=job), on=True) for k, v in self.cr_feat.items() if v.get()}
            if on:
                features.apply(path, on)
        except Exception as e:
            messagebox.showerror('GearSwap Doctor', f'Not created: {e}')
            return
        self.loaded.clear()
        made = f'Created {os.path.basename(path)}. In game, change to {job} (or //gs load {os.path.basename(path)[:-4]}). Build a set and Jobs now work on it. ' + self._away_count(self.cr_built.values())
        self.cr_status.config(text=made)
        self.cr_create_btn.config(state='disabled')
        self.cr_load()
        self._files_changed()

    # ------------------------------------------------------------------ Overview
    def _overview_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text='Overview')
        self.summary = ttk.Label(tab, text='', font=('Segoe UI', 11))
        self.summary.pack(anchor='w', pady=(0, 6))
        frame, self.files_tree = self._tree(tab, ('job', 'sub', 'sets', 'loads', 'problems', 'upgrades', 'best'),
                                            ('Job', 'Sub', 'Sets', 'Loads', 'Problems', 'Upgrades', 'Best gain'),
                                            (60, 50, 60, 70, 300, 90, 90), tree_width=260)
        frame.pack(fill='both', expand=True)
        self.files_tree.heading('#0', text='GearSwap file')
        self.files_tree.bind('<Double-1>', lambda e: self._open_file_sets())
        ws = ttk.LabelFrame(tab, text='wsdist', padding=6)
        ws.pack(fill='x', pady=(8, 0))
        self.ws_label = ttk.Label(ws, text='')
        self.ws_label.pack(side='left')
        self.ws_btn = ttk.Button(ws, text='Check for a wsdist update', command=self.ws_check)
        self.ws_btn.pack(side='left', padx=8)
        lib = ttk.LabelFrame(tab, text="GearSwap Doctor's library (GSD-Include)", padding=6)
        lib.pack(fill='x', pady=(8, 0))
        b = ttk.Button(lib, text='Move this file to the library', command=self.lib_move)
        b.pack(side='left')
        ToolTip(b, "Pick a file above first. Makes a copy of it on GearSwap Doctor's own library (<Name>_<JOB>_gsd.lua): every set and "
                   "augment kept, its modes, weapons, macro page and the Doctor's features carried over. Your old file is never changed: "
                   "in game, //gs load <Name>_<JOB>_gsd to try it, //gs load <your old file> to go back.")
        ttk.Label(lib, text='every mode, key and job rule for all 22 jobs in one place (//gs c help in game)', foreground='#666').pack(side='left', padx=8)
        ttk.Label(tab, text='Double-click a file to see its sets. Check now reads the files again and asks wsdist for better '
                            'weapon skill sets from the gear you own.', foreground='#666').pack(anchor='w', pady=(6, 0))

    def _cr_conv_files(self):
        """Create: every GearSwap file of this character (his report 2026-11-30: a file already on the library wasn't listed, so it looked
        like he had none); one on the library already says so after its name."""
        try:
            fs = [p for p in doctor.files_for(self.who.get()) if checks.job_of(os.path.basename(p))]
        except Exception:
            fs = []
        self._cr_conv_paths = {}
        for p in fs:
            label = os.path.basename(p) + (LIB_MARK if gsd_convert.is_library(p) else '')
            self._cr_conv_paths[label] = p
        self.cr_conv_file.configure(values=sorted(self._cr_conv_paths, key=str.lower))
        if self.cr_conv_file.get() not in self._cr_conv_paths:
            self.cr_conv_file.set('')                   # (a pick from another character: gone)
        todo =sum(1 for k in self._cr_conv_paths if not k.endswith(LIB_MARK))
        self.cr_conv_note.config(text=(f'{self.who.get()} has no GearSwap files yet.' if not fs else
                                       f'{len(fs)} files; {todo} not on the library yet.' if todo else
                                       f"All {len(fs)} of {self.who.get()}'s files are on the library already."))

    def cr_convert(self):
        """Create: the picked file -> the GSD library, in its place (his click, after he has read what will happen)."""
        name = self.cr_conv_file.get()
        path = (getattr(self, '_cr_conv_paths', None) or {}).get(name)
        if not path or not os.path.isfile(path):
            messagebox.showinfo('GearSwap Doctor', 'Pick a GearSwap file first.')
            return
        if name.endswith(LIB_MARK):
            messagebox.showinfo('GearSwap Doctor', f'{os.path.basename(path)} is on the GSD library already: nothing to convert.')
            return
        res = self._convert_file(path)
        if not res:
            return
        name, out = os.path.basename(path), os.path.basename(res['out'])
        self.cr_conv_note.config(text=f"{name} -> {out} ({res['sets']} sets) on the GSD library. In game: //gs reload")
        messagebox.showinfo('GearSwap Doctor', f"Done: {out} ({res['sets']} sets) is on the GSD library; the old file is in "
                                               f"{os.path.basename(res['backup'])}.\n\nIn game: //gs reload")

    def _convert_file(self, path, parent=None):
        """One file -> the GSD library, in its place, after he has read what will happen. The plan that was carried out, or None."""
        parent = parent or self
        name = os.path.basename(path)
        try:
            res = gsd_convert.replace_plan(path, character=self.who.get())
        except Exception as e:
            messagebox.showerror('GearSwap Doctor', f"Couldn't read {name}: {e}", parent=parent)
            return None
        report = '\n'.join('- ' + r for r in res['report'])
        if not res.get('text'):
            messagebox.showinfo('GearSwap Doctor', report, parent=parent)
            return None
        out = os.path.basename(res['out'])
        moved = ', '.join(os.path.basename(p) for p in res['move'])
        ask = (f"Move {name} to the GSD library?\n\n{report}\n\n"
               f"The new file: {out} (GearSwap loads it by itself).\n"
               f"Backed up first (moved, not deleted): {moved}\n  -> {os.path.basename(res['backup'])}\n\n"
               f"In game: //gs reload. To go back: copy the old file back from that folder.")
        if not getattr(self, 'auto_confirm', False) and not messagebox.askyesno('GearSwap Doctor', ask, parent=parent):
            return None
        try:
            gsd_convert.replace_write(res)
        except Exception as e:
            messagebox.showerror('GearSwap Doctor', f'Not done: {e}', parent=parent)
            return None
        self.loaded.clear()
        self._files_changed()
        return res

    def _have_col(self, owned, *names):
        """'yes', 'no', or where his copy is put away ('Mog Safe', 'slip 15'): owned only counts what he can wear now."""
        if owned and not (checks.USE_STORED and self.items and checks.take_out([{'x': n} for n in names[:1] if n], self.items)):
            return 'yes'
        where = []
        for n in names:
            for it in (self.items.find(n) if n and self.items else []):
                if it['en'].lower() == n.lower():
                    where += (checks.LAST_STORED or {}).get(it['id'], [])
        return 'put away: ' + ', '.join(sorted(set(where))) if where else 'no'

    def cr_add_weapons(self):
        """Create: the ticked weapons -> weapon sets in the file he already has for this job (his click, after the list of what changes)."""
        have = [p for p in (getattr(self, 'cr_exists', None) or []) if os.path.isfile(p)]
        if not have:
            messagebox.showinfo('GearSwap Doctor', 'This job has no GearSwap file yet: use Build and Create to make one.')
            return
        job, who = self.cr_job.get(), self.who.get()
        main_name = f'{who}_{job}.lua'.lower()
        path = next((p for p in have if os.path.basename(p).lower() == main_name), have[0])
        weapons = [r for r in self.cr_weapon_rows.values() if r['on']]
        if not weapons:
            messagebox.showinfo('GearSwap Doctor', 'Tick the weapons to add first (click the box in front of a weapon).')
            return
        self._cr_add_to_file(path, weapons)

    def _cr_file_for_job(self):
        """The file this character already has for the Create tab's job (<Name>_<JOB>.lua first), or None."""
        have = [p for p in (getattr(self, 'cr_exists', None) or []) if os.path.isfile(p)]
        if not have:
            return None
        main_name = f'{self.who.get()}_{self.cr_job.get()}.lua'.lower()
        return next((p for p in have if os.path.basename(p).lower() == main_name), have[0])

    def cr_all(self):
        """Update all my files: the sub job sets every file of this character is missing, built, shown, and added after his click."""
        who = self.who.get()
        if not self.ws_ready:
            self.cr_status.config(text='wsdist is still loading - try again in a moment.')
            return
        if not checks.load_bags(who):
            messagebox.showinfo('GearSwap Doctor', f"No saved bags for {who}: the Doctor needs Steward's or findAll's copy of what they own.")
            return
        w = tk.Toplevel(self)
        w.title(f"Sub job sets for all of {who}'s files")
        w.geometry('980x640')
        w.transient(self)
        f = ttk.Frame(w, padding=10)
        f.pack(fill='both', expand=True)
        ttk.Label(f, wraplength=940, justify='left', text=f"Each of {who}'s files, and how many sub job sets it doesn't have. Untick a file to leave it out. A file with an arrow has to move to the GSD library first: click it. Building takes about a minute "
                                                          "a file. Then open a file here to see its sets, untick any you don't want, and add them. Your own sets are not changed.").pack(anchor='w')
        bar = ttk.Frame(f)
        bar.pack(fill='x', pady=8)
        prog = ttk.Progressbar(f, mode='determinate')
        prog.pack(fill='x')
        status = ttk.Label(f, text='Reading the files...', wraplength=940, justify='left')
        status.pack(anchor='w', pady=(4, 4))
        box = ttk.Frame(f)
        box.pack(fill='both', expand=True)
        t = ttk.Treeview(box, columns=('note',), show='tree headings', selectmode='browse')
        t.heading('#0', text='File / set')
        t.heading('note', text='What')
        t.column('#0', width=300, stretch=False)
        t.column('note', width=640)
        ys = ttk.Scrollbar(box, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=ys.set)
        ys.pack(side='right', fill='y')
        t.pack(side='left', fill='both', expand=True)
        st = {'files': {}, 'sets': {}, 'stop': False, 'busy': True}      # files: {row: what find() gave}; sets: {row: [file's row, set, on]}
        self.cr_all_state = st

        def say(fn):                                       # (from the working thread; the window may have been closed)
            def go():
                if w.winfo_exists():
                    fn()
            self.after(0, go)

        def look_of(r):                                    # (a box only where a click ticks it; an arrow where it moves the file to the library)
            n = len(r['recs'])
            mark = (ON if r['on'] else OFF) if n else '\u2192' if r.get('convert') else '   '
            return {'text': f"{mark} {os.path.basename(r['path'])}", 'values': (r['why'] or (f'{n} sub job sets missing' if n else 'has them all'),)}

        def convert(row):
            r = st['files'][row]
            res = self._convert_file(r['path'], parent=w)
            if not res:
                return
            st['busy'] = True
            name = os.path.basename(res['out'])
            status.config(text=f'Reading {name}...')

            def again():
                try:
                    new = sets_all.find(who, folder, ids, self.items or checks.Items(), W, subs.get, jobs=[r['job']])
                    err = '' if new else f'{name} could not be read again.'
                except Exception as e:
                    new, err = None, f"Couldn't read {name}: {e}"

                def show():
                    if new:
                        st['files'][row] = new[0]
                        t.item(row, **look_of(new[0]))
                    finished(err or f"{name} is on the GSD library ({res['sets']} sets kept; the old file is in {os.path.basename(res['backup'])}). In game: //gs reload.")
                say(show)
            threading.Thread(target=again, daemon=True).start()

        def show_files(rows):
            for r in rows:
                st['files'][t.insert('', 'end', **look_of(r))] = r
            st['busy'] = False
            some = any(r['on'] for r in rows)
            build_btn.config(state='normal' if some else 'disabled')
            old = sum(1 for r in rows if r.get('convert'))
            status.config(text=(f"{sum(1 for r in rows if r['on'])} files can get sub job sets." if some else 'No file to add sets to right now.')
                          + (f" {old} with an arrow: click to move {'it' if old == 1 else 'them'} to the GSD library first." if old else ''))

        def show_built(row, built, notes):
            r = st['files'][row]
            r['built'] = built
            for p in sorted(built):
                pieces = ', '.join(v['name'] if isinstance(v, dict) else v for v in built[p].values())
                st['sets'][t.insert(row, 'end', text=f"{ON} {p[len('sets.'):]}", values=(f'{notes.get(p) or ""}  |  {self.away_words([built[p]])}  {pieces}',))] = [row, p, True]
            t.item(row, values=(f"{len(built)} sets ready" + (f", {len(notes) - len(built)} left out (none of your gear helps them)" if len(notes) > len(built) else ''),))
            add_btn.config(state='normal' if st['sets'] else 'disabled')

        def finished(text):
            st['busy'] = False
            prog.config(value=0)
            stop_btn.config(state='disabled')
            add_btn.config(state='normal' if st['sets'] else 'disabled')
            build_btn.config(state='normal' if any(r['on'] and 'built' not in r for r in st['files'].values()) else 'disabled')
            status.config(text=text)

        def click(e):
            row = t.identify_row(e.y)
            if not row or st['busy'] or 'indicator' in str(t.identify_element(e.x, e.y)):
                return None
            if row in st['sets']:
                x = st['sets'][row]
                x[2] = not x[2]
                t.item(row, text=f"{ON if x[2] else OFF} {x[1][len('sets.'):]}")
            elif st['files'][row]['recs']:
                r = st['files'][row]
                r['on'] = not r['on']
                t.item(row, text=f"{ON if r['on'] else OFF} {os.path.basename(r['path'])}")
                build_btn.config(state='normal' if any(q['on'] and 'built' not in q for q in st['files'].values()) else 'disabled')
            elif st['files'][row].get('convert'):
                convert(row)
            else:
                r = st['files'][row]
                status.config(text=f"{os.path.basename(r['path'])}: {r['why'] or 'it has all its sub job sets, nothing to add'}.")
            return 'break'
        t.bind('<Button-1>', click)

        def build():
            todo = [(row, r) for row, r in st['files'].items() if r['on'] and 'built' not in r]
            if not todo or st['busy']:
                return
            st['busy'], st['stop'] = True, False
            build_btn.config(state='disabled')
            add_btn.config(state='disabled')
            stop_btn.config(state='normal')
            prog.config(maximum=sum(len(r['recs']) for _x, r in todo), value=0)
            buffs = W.buff_spec(self.cfg.get('buffs', 'party'), self.cfg.get('buffs_custom'), 'auto', who=who)
            enemy = self.cfg.get('enemy', 'Apex Toad')
            paths_ = doctor.files_for(who, self._cr_folder())

            def work():
                done, new_sets = 0, []
                try:
                    items = self.items or checks.Items()
                    data = self._heal_data = self._heal_data or healing.ItemData()
                    loaded = [self.loaded_file(p) for p in paths_]
                    for k, (row, r) in enumerate(todo):
                        name = os.path.basename(r['path'])

                        def step(i, rec, done=done, k=k, name=name):
                            say(lambda: (prog.config(value=done + i), status.config(text=f"File {k + 1} of {len(todo)}, {name}: {rec['path']}")))
                        main, skill = sets_all.main_weapon(r)
                        ctx = sets_all.context(who, r['job'], r['sub'], main, None, skill, items, data, loaded, buffs, enemy, W)
                        got = sets_all.build(r, ctx, step, lambda: st['stop'])
                        if got is None:
                            break
                        done += len(r['recs'])
                        new_sets += got[0].values()
                        say(lambda row=row, got=got: show_built(row, *got))
                    text = ('Stopped. The files that were done are below; Build carries on with the rest. ' if st['stop'] else 'Done. ') + 'Look them over, then add them: nothing is saved yet. ' + self._away_count([g for x in st['files'].values() for g in (x.get('built') or {}).values()] + new_sets)
                except Exception as e:
                    text = f'It stopped: {e}. Nothing was saved.'
                say(lambda: finished(text))
            threading.Thread(target=work, daemon=True).start()

        def add():
            todo = []
            for row, r in st['files'].items():
                pick = {p: r['built'][p] for q, p, on in st['sets'].values() if q == row and on} if r['on'] and 'built' in r else {}
                if pick:
                    todo.append((r, pick))
            if not todo or st['busy']:
                return
            if not getattr(self, 'auto_confirm', False) and not messagebox.askyesno(
                    'GearSwap Doctor', f"Add {sum(len(p) for _r, p in todo)} sets to {len(todo)} files?\n\n{', '.join(os.path.basename(r['path']) for r, _p in todo)}\n\n"
                                       "The sets they have now are not changed. Each file is backed up first.", parent=w):
                return
            ok, bad = [], []
            try:
                if any(r['style'] == 'GSD library' for r, _p in todo):
                    gsd_library.install(self._cr_folder())
            except Exception as e:
                messagebox.showerror('GearSwap Doctor', f'Nothing added: the GSD library could not be updated: {e}', parent=w)
                return
            for r, pick in todo:
                name = os.path.basename(r['path'])
                try:
                    res = sets_add.plan(r['path'], pick, r['job'])       # (the file as it is now)
                    if res['text']:
                        sets_add.write(res)
                    ok.append(f"{name} ({len(res['added'])})")
                except Exception as e:
                    bad.append(f'{name}: {e}')
                    continue
                row = next(k for k, v in st['files'].items() if v is r)
                for k in t.get_children(row):
                    st['sets'].pop(k, None)
                    t.delete(k)
                r['on'], r['recs'] = False, []
                t.item(row, text=f'{OFF} {name}', values=(f"added {len(res['added'])} sets",))
            self.loaded.clear()
            self.cr_load()
            self._files_changed()
            finished((f"Added to {', '.join(ok)}. In game: //gs reload. To undo a file: the Backups tab. " + self._away_count([g for _r, p in todo for g in p.values()]) if ok else '') + (f"  Not changed: {'; '.join(bad)}" if bad else ''))

        def close():
            st['stop'] = True
            w.destroy()
        build_btn = ttk.Button(bar, text='1. Build them', style='Big.TButton', command=build, state='disabled')
        build_btn.pack(side='left')
        stop_btn = ttk.Button(bar, text='Stop', command=lambda: st.update(stop=True), state='disabled')
        stop_btn.pack(side='left', padx=8)
        add_btn = ttk.Button(bar, text='2. Add them to my files', style='Big.TButton', command=add, state='disabled')
        add_btn.pack(side='left')
        ttk.Button(bar, text='Close', command=close).pack(side='right')
        w.protocol('WM_DELETE_WINDOW', close)
        st.update(window=w, tree=t, build=build, add=add, status=status, click=click, build_btn=build_btn)
        subs = {j: self._usual_sub(j) for j in gs_create.ALL_JOBS}
        ids, folder = self._cr_ids()[0], self._cr_folder()

        def look():
            try:
                rows = sets_all.find(who, folder, ids, self.items or checks.Items(), W, subs.get, lambda p: say(lambda: status.config(text=f'Reading {os.path.basename(p)}...')))
                say(lambda: show_files(rows))
            except Exception as e:
                say(lambda e=e: finished(f"Couldn't read the files: {e}"))
        threading.Thread(target=look, daemon=True).start()

    def cr_add_one(self):
        """Create: one weapon set (main + sub he picks from everything he owns) added to the file he already has."""
        path = self._cr_file_for_job()
        job = self.cr_job.get()
        if not path:
            messagebox.showinfo('GearSwap Doctor', 'This job has no GearSwap file yet: use Build and Create to make one.')
            return
        ids, _bags = self._cr_ids()
        mains, subs = weapons_add.choices(job, ids, self.items or checks.Items())
        if not mains:
            messagebox.showinfo('GearSwap Doctor', f"No weapon {job} can use was found in {self.who.get()}'s bags. "
                                                   "Log in once with the weapon so the Doctor sees it, then try again.")
            return
        NONE = '(nothing)'
        w = tk.Toplevel(self)
        w.title(f'Add a weapon to {os.path.basename(path)}')
        w.transient(self)
        f = ttk.Frame(w, padding=12)
        f.pack(fill='both', expand=True)
        ttk.Label(f, text=f'Every weapon {self.who.get()} owns that {job} can use. Type to search.').grid(row=0, column=0, columnspan=2, sticky='w')
        ttk.Label(f, text='Main hand:').grid(row=1, column=0, sticky='w', pady=4)
        main = SearchCombo(f, values=mains, width=34)
        main.grid(row=1, column=1, sticky='w', pady=4)
        ttk.Label(f, text='Sub:').grid(row=2, column=0, sticky='w', pady=4)
        sub = SearchCombo(f, values=[NONE] + subs, width=34)
        sub.set(NONE)
        sub.grid(row=2, column=1, sticky='w', pady=4)
        ttk.Label(f, text='Set name:').grid(row=3, column=0, sticky='w', pady=4)
        key = ttk.Entry(f, width=36)
        key.grid(row=3, column=1, sticky='w', pady=4)
        hint = ttk.Label(f, text='', foreground='#555')
        hint.grid(row=4, column=0, columnspan=2, sticky='w')

        def main_picked(_e=None):
            m = main.get().strip()
            if m in mains:
                key.delete(0, 'end')
                key.insert(0, weapons_add.key_for(m))
                hint.config(text=f'It goes in the file as sets.weapons.{weapons_add.key_for(m)}')
        main.bind('<<ComboboxSelected>>', main_picked, add='+')
        main.bind('<FocusOut>', main_picked, add='+')

        def add():
            m, sb = main.get().strip(), sub.get().strip()
            if m not in mains:
                messagebox.showinfo('GearSwap Doctor', 'Pick the main hand weapon from the list first.', parent=w)
                return
            if sb not in subs:
                sb = ''
            if self._cr_add_to_file(path, [{'main': m, 'sub': sb, 'key': key.get().strip() or m}], parent=w):
                w.destroy()
        bar = ttk.Frame(f)
        bar.grid(row=5, column=0, columnspan=2, sticky='e', pady=(10, 0))
        ttk.Button(bar, text='Add to my file', style='Big.TButton', command=add).pack(side='left', padx=4)
        ttk.Button(bar, text='Cancel', command=w.destroy).pack(side='left')
        main.focus_set()

    def _cr_add_to_file(self, path, weapons, parent=None):
        """weapons -> weapon sets in his file, after he says yes to the list of what changes. True when it was added."""
        parent = parent or self
        try:
            res = weapons_add.plan(path, weapons)
        except Exception as e:
            messagebox.showerror('GearSwap Doctor', f"Couldn't add them to {os.path.basename(path)}: {e}", parent=parent)
            return False
        name = os.path.basename(path)
        nl = '\n'
        skipped = ''.join(nl + '- ' + x for x in res['skipped'])
        if not res['text']:
            messagebox.showinfo('GearSwap Doctor', f'Nothing to add to {name}:' + skipped, parent=parent)
            return False
        ask = (f'Add these weapon sets to {name}?' + nl + nl + nl.join(f'- sets.weapons.{k}' for k in res['added'])
               + (nl + nl + 'Already in the file (left as they are):' + skipped if skipped else '')
               + (nl + nl + 'Also added to: ' + ', '.join(res['lists']) if res['lists'] else '')
               + nl + nl + 'Nothing else in the file changes. A backup is made first.')
        if not getattr(self, 'auto_confirm', False) and not messagebox.askyesno('GearSwap Doctor', ask, parent=parent):
            return False
        try:
            bak = weapons_add.write(res)
        except Exception as e:
            messagebox.showerror('GearSwap Doctor', f'Not done: {e}', parent=parent)
            return False
        self.loaded.clear()
        self._files_changed()
        self.cr_status.config(text=f"Added {len(res['added'])} weapon set(s) to {name}. In game: //gs reload")
        messagebox.showinfo('GearSwap Doctor', f"Added to {name}: {', '.join(res['added'])}." + nl + f'Backup: {bak}' + nl + nl
                            + 'In game: //gs reload', parent=parent)
        return True

    def lib_move(self):
        """Overview: the picked file -> a copy on the library (his click; the old file is never changed)."""
        sel = self.files_tree.selection()
        tags = self.files_tree.item(sel[0], 'tags') if sel else None
        path = tags[0] if tags else None
        if not path or not os.path.isfile(path):
            messagebox.showinfo('GearSwap Doctor', 'Pick a GearSwap file in the list first.')
            return
        if path.lower().endswith('_gsd.lua'):
            messagebox.showinfo('GearSwap Doctor', f'{os.path.basename(path)} is on the library already.')
            return
        try:
            res = gsd_convert.convert(path)        # (named for the file's own character)
        except Exception as e:
            messagebox.showerror('GearSwap Doctor', f"Couldn't read {os.path.basename(path)}: {e}")
            return
        report = '\n'.join('- ' + r for r in res['report'])
        if not res['text']:
            messagebox.showinfo('GearSwap Doctor', report)
            return
        out = os.path.basename(res['out'])
        there = os.path.exists(res['out'])
        ask = (f"Make {out}?\n\n{report}\n\nYour old file is not changed."
               + (f"\n\n{out} is there already: it's backed up first, then replaced." if there else '')
               + f"\n\nIn game: //gs load {out[:-4]} to try it, //gs load {os.path.basename(path)[:-4]} to go back.")
        if not getattr(self, 'auto_confirm', False) and not messagebox.askyesno('GearSwap Doctor', ask):
            return
        try:
            gsd_library.install(os.path.dirname(path))
            gsd_convert.write(res)
        except Exception as e:
            messagebox.showerror('GearSwap Doctor', f'Not made: {e}')
            return
        self.loaded.clear()
        self._files_changed()
        messagebox.showinfo('GearSwap Doctor', f"Made {out} ({res['sets']} sets). In game: //gs load {out[:-4]}")

    def _open_file_sets(self):
        sel = self.files_tree.selection()
        if not sel:
            return
        path = self.files_tree.item(sel[0], 'tags')[0] if self.files_tree.item(sel[0], 'tags') else None
        self.nb.select(self.tab_sets)
        if path:
            self.fill_sets(focus=path)

    # ------------------------------------------------------------------ Problems
    def _problems_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_problems = tab
        self.nb.add(tab, text='Problems')
        bar = ttk.Frame(tab)
        bar.pack(fill='x', pady=(0, 6))
        self.only_fix = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text='Only what I can fix with a click', variable=self.only_fix, command=self.fill_problems).pack(side='left', padx=(0, 16))
        shown = ttk.Frame(tab)                                    # (rows of boxes: on one line the newer kinds ran off the window, 2026-12-26)
        shown.pack(fill='x', pady=(0, 6))
        ttk.Label(shown, text='Show').grid(row=0, column=0, sticky='w')
        self.kind_on = {}
        self.kind_box = {}
        for n, (k, label) in enumerate(KIND_TEXT.items()):
            v = tk.BooleanVar(value=(k != 'missing'))        # (Not owned is mostly noise: off until asked for)
            self.kind_on[k] = v
            cbx = ttk.Checkbutton(shown, text=label, variable=v, command=self.fill_problems)
            cbx.grid(row=n // 5, column=1 + n % 5, sticky='w', padx=4)
            self.kind_box[k] = cbx
        ToolTip(self.kind_box['missing'], 'Gear named in your sets that this character does not have. Usually nothing to do, so '
                                          'it is hidden at first - tick it to see the list.')
        frame, self.prob = self._tree(tab, ('level', 'kind', 'item', 'slot', 'detail', 'sets'),
                                      ('Importance', 'What', 'Item / set', 'Slot', 'Details', 'Sets'), (100, 90, 210, 55, 400, 45))
        for lv, col in LEVEL_COLOR.items():
            self.prob.tag_configure(lv, foreground=col if lv != 'info' else '#666')
        frame.pack(fill='both', expand=True)
        self.prob.bind('<Button-1>', self._click_tick)
        self.prob.bind('<<TreeviewSelect>>', lambda e: self._show_info(self.prob, self.prob_text))
        self.prob_text = self._textbox(tab, 6)
        self.prob_text.pack(fill='x', pady=(6, 0))
        ttk.Label(tab, text='Click a row: what it means and what to do show here. Misspelled names have a box - tick it and click '
                            'Apply ticked to fix them.', foreground='#666').pack(anchor='w')

    # ------------------------------------------------------------------ Upgrades
    def _upgrades_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_upgrades = tab
        self.nb.add(tab, text='Upgrades (wsdist)')
        pw = ttk.PanedWindow(tab, orient='horizontal')
        pw.pack(fill='both', expand=True)
        left = ttk.Frame(pw)
        frame, self.upg = self._tree(left, ('gain', 'verdict', 'swaps', 'dmg'), ('Gain', 'Worth it?', 'Items', 'Now -> best'),
                                     (60, 80, 45, 120), tree_width=200)
        self.upg.tag_configure('big', foreground='#2e7d32')
        self.upg.tag_configure('small', foreground='#777')
        frame.pack(fill='both', expand=True)
        self.upg.bind('<Button-1>', self._click_tick)
        self.upg.bind('<<TreeviewSelect>>', lambda e: self.show_upgrade())
        pw.add(left, weight=1)
        right = ttk.Frame(pw, padding=(8, 0, 0, 0))
        self.upg_head = ttk.Label(right, text='Pick a weapon skill on the left.', font=MONO)
        self.upg_head.pack(anchor='w', pady=(0, 4))
        grids = ttk.Frame(right)
        grids.pack(fill='both', expand=True)
        self.grid_now = GearGrid(grids, 'Your set now', lambda: self.items)
        self.grid_now.pack(fill='x', pady=(0, 4))
        self.grid_best = GearGrid(grids, "wsdist's best from your gear", lambda: self.items)
        self.grid_best.pack(fill='x')
        self.upg_text = self._textbox(right, 9)
        self.upg_text.pack(fill='x', pady=(6, 0))
        ub = ttk.Frame(right)
        ub.pack(fill='x')
        ttk.Label(ub, text='Green = a swap. Tick the weapon skill on the left, then Apply ticked.', foreground='#666').pack(side='left')
        ttk.Button(ub, text='Set its damage taken...', command=self._upg_dt).pack(side='right')
        pw.add(right, weight=3)

    def show_upgrade(self):
        sel = self.upg.selection()
        if not sel or sel[0] not in self.rows:
            return
        path, edit = self.rows[sel[0]]
        u = self.info.get(('u', sel[0]))
        if not u:
            return
        now = self.set_gear(path, u['set'])
        best = dict(now)
        best.update({k: item_name(v) for k, v in u['changes'].items()})
        marks = {s: '#c8efc0' for s in u['changes']}
        self.upg_head.config(text=f"{u['ws']:<22} now {u['now']:>6}   best {u['best']:>6}   {gain_text(u)}")
        self.grid_now.show(now, {s: '#fbe3c4' for s in u['changes']})
        self.grid_best.show(best, marks)
        where = self.item_bags()
        lines = [f"{verdict_u(u)}: {gain_text(u)} {gain_words(u)} ({nowbest(u)}), "
                 f"{len(u['changes'])} item(s) change - all gear this character already owns."]
        if dt_words(u):
            lines.append(dt_words(u))
        lines += ['', 'The swaps:']
        for slot, new in u['changes'].items():
            old = now.get(slot) or '(empty)'
            bag, new = where.get(item_name(new).lower()), fixer.item_text(new)      # (one of his two copies: with its augments)
            lines.append(f"  {SLOT_TEXT.get(slot, slot):<7} {old}  ->  {new}" + (f"   (it's in your {bag})" if bag else ''))
        if 0 <= u['gain'] < 5 and not u.get('dt_fix'):
            lines.append('')
            lines.append('A small gain: worth it only if you use this weapon skill a lot.')
        away = self.away_words([u['changes']], 20)
        if away:
            lines += ['', 'First ' + away[0].lower() + away[1:] + ' Take them out, or the set stays as it is in those slots.']
        if u['gain'] > 100:
            lines.append('')
            lines.append(BIG_GAIN_NOTE)
        lines += ['', f"{os.path.basename(path)}  -  {u['set']}"] + list(u.get('notes') or [])
        self._say(self.upg_text, '\n'.join(lines))

    def item_bags(self):
        """{item name (lower): 'Mog Wardrobe 2' ...} from the saved bags."""
        try:
            snap = json.load(open(os.path.join(doctor.DATA, f'bags_{self.who.get()}.json'), encoding='utf-8'))
        except (OSError, ValueError):
            return {}
        nice = {'inventory': 'inventory', 'wardrobe': 'Mog Wardrobe'}
        out = {}
        for n, where in checks.take_out([{n: n} for n in snap.get('slips') or ()], self.items).items() if self.items else ():
            out[n.lower()] = ', '.join(where)
        for bag, content in snap.get('bags', {}).items():
            label = nice.get(bag) or (('Mog Wardrobe ' + bag[8:]) if bag.startswith('wardrobe') else bag)
            for n in content:
                out.setdefault(n.lower(), label)
        return out

    # ------------------------------------------------------------------ Sets
    def _sets_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_sets = tab
        self.nb.add(tab, text='Sets')
        pw = ttk.PanedWindow(tab, orient='horizontal')
        pw.pack(fill='both', expand=True)
        left = ttk.Frame(pw)
        frame, self.sets_tree = self._tree(left, ('n',), ('Items',), (50,), tree_width=330)
        frame.pack(fill='both', expand=True)
        self.sets_tree.bind('<<TreeviewSelect>>', lambda e: self.show_set())
        pw.add(left, weight=1)
        right = ttk.Frame(pw, padding=(8, 0, 0, 0))
        self.set_head = ttk.Label(right, text='Pick a set on the left.', font=MONO)
        self.set_head.pack(anchor='w', pady=(0, 4))
        self.grid_set = GearGrid(right, 'Set', lambda: self.items)
        self.grid_set.pack(fill='x')
        sim = ttk.LabelFrame(right, text='wsdist on this set (weapon skill sets)', padding=6)
        sim.pack(fill='x', pady=(8, 0))
        ttk.Label(sim, text='Enemy').pack(side='left')
        self.set_enemy = SearchCombo(sim, values=self.enemy_list, width=24, state='readonly')
        self.set_enemy.set(self.cfg['enemy'])
        self.set_enemy.pack(side='left', padx=4)
        ttk.Label(sim, text='TP').pack(side='left', padx=(8, 0))
        self.set_tp = tk.IntVar(value=self.cfg['tp'])
        ttk.Spinbox(sim, from_=1000, to=3000, increment=100, textvariable=self.set_tp, width=6).pack(side='left', padx=4)
        ttk.Button(sim, text='Build it with damage taken...', command=self.set_to_sim).pack(side='left', padx=8)
        self.set_text = self._textbox(right, 6)
        self.set_text.pack(fill='both', expand=True, pady=(6, 0))
        ttk.Label(right, text='Red = broken or misspelled, orange = wrong slot / job, blue = not owned or in storage.',
                  foreground='#666').pack(anchor='w')
        pw.add(right, weight=3)

    def loaded_file(self, path):
        if path not in self.loaded:
            self.loaded[path] = gs_loader.load(path)
        return self.loaded[path]

    def set_gear(self, path, set_path):
        """{gs slot: name} of one set."""
        for s in self.loaded_file(path).sets:
            if s['path'] == set_path:
                return {gs_slot(k): g['name'] for k, g in s['gear'].items() if gs_slot(k)}
        return {}

    def fill_sets(self, focus=None):
        t = self.sets_tree
        t.delete(*t.get_children())
        for path in doctor.files_for(self.who.get()):
            try:
                ld = self.loaded_file(path)
            except Exception as e:
                t.insert('', 'end', text=f'{os.path.basename(path)}  (could not read: {e})')
                continue
            fid = t.insert('', 'end', text=os.path.basename(path) + ('  - does not load!' if ld.error else ''),
                           values=(len(ld.sets),), open=(path == focus), tags=(path,))
            # sets grouped by their first part (precast / midcast / idle / engaged / ...)
            groups = {}
            for s in ld.sets:
                parts = s['path'].split('.')
                g = parts[1] if len(parts) > 1 else s['path']
                if g not in groups:
                    groups[g] = t.insert(fid, 'end', text=g, values=('',))
                t.insert(groups[g], 'end', text=s['path'][len('sets.'):] if s['path'].startswith('sets.') else s['path'],
                         values=(len(s['gear']),), tags=(path, s['path']))
            if path == focus:
                t.see(fid)
                t.selection_set(fid)

    def show_set(self):
        sel = self.sets_tree.selection()
        if not sel:
            return
        tags = self.sets_tree.item(sel[0], 'tags')
        if len(tags) < 2:
            return
        path, set_path = tags[0], tags[1]
        gear = self.set_gear(path, set_path)
        marks, lines = {}, []
        f = self._report_file(path)
        for p in (f['problems'] if f else []):
            if set_path in p.get('sets', []):
                slot = p.get('slot')
                if slot in gear:
                    marks[slot] = KIND_COLOR.get(p['kind'], '#eeeeee')
                lines.append(f"{KIND_TEXT.get(p['kind'], p['kind'])}: {p['item']} {p['detail']}")
        self.sel_set = (path, set_path)
        self.set_head.config(text=f"{os.path.basename(path)}   {set_path}")
        self.grid_set.show(gear, marks)
        aug = []
        for s in self.loaded_file(path).sets:
            if s['path'] == set_path:
                aug = [f"{gs_slot(k)}: {g['name']} ({', '.join(g['augments'])})" for k, g in s['gear'].items() if g.get('augments')]
        self._say(self.set_text, ('\n'.join(lines) if lines else 'No problems found in this set.')
                  + (('\n\nAugments:\n' + '\n'.join(aug)) if aug else ''))

    def set_to_sim(self):
        if not getattr(self, 'sel_set', None):
            return
        path, set_path = self.sel_set
        self.nb.select(self.tab_sim)
        self.sim_file.set(os.path.basename(path))
        self.sim_file_changed()
        self.sim_set.set(set_path)
        self.sim_set_changed()
        self.sim_enemy.set(self.set_enemy.get())
        if not doctor.is_tp_set(set_path):
            self.sim_tp.set(self.set_tp.get())

    def _report_file(self, path):
        for f in (self.report or {}).get('files', []):
            if os.path.basename(f['path']).lower() == os.path.basename(path).lower():
                return f
        return None

    # ------------------------------------------------------------------ Simulate
    # His request 2026-10-30: "the user should be able to dictate how much damage taken, magic damage taken, physical
    # damage taken should be in each set. there is no way to get input to make the new gearsets". Build a set: pick a
    # weapon skill or TP set, type the damage taken it must have, wsdist builds the best set from his gear that has it;
    # put it in that set or save it as a new set. The numbers are remembered per set and the check-ups use them too.
    def _simulate_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.tab_sim = tab
        self.nb.add(tab, text='Build a set')
        top = ttk.Frame(tab)
        top.pack(fill='x')
        inp = ttk.LabelFrame(top, text='1. The set', padding=8)
        inp.pack(side='left', fill='both', expand=True)
        top.columnconfigure(0, weight=1)
        ttk.Label(inp, text='File').grid(row=0, column=0, sticky='w')
        self.sim_file = SearchCombo(inp, width=30, state='readonly')
        self.sim_file.grid(row=0, column=1, sticky='w', padx=4, pady=2)
        self.sim_file.bind('<<ComboboxSelected>>', lambda e: self.sim_file_changed())
        ttk.Label(inp, text='Set').grid(row=1, column=0, sticky='w')
        self.sim_set = SearchCombo(inp, width=50)          # (type to search)
        self.sim_set.grid(row=1, column=1, columnspan=3, sticky='w', padx=4, pady=2)
        self.sim_set.bind('<<ComboboxSelected>>', lambda e: self.sim_set_changed())
        ToolTip(self.sim_set, 'Type part of a set name (savage, cross, idle ...) to search; Enter picks the first match.')
        ttk.Label(inp, text='Sub job').grid(row=0, column=2, sticky='w', padx=(16, 0))
        self.sim_sub = SearchCombo(inp, values=JOBS, width=6, state='readonly')
        self.sim_sub.set('WAR')
        self.sim_sub.grid(row=0, column=3, sticky='w', padx=4)
        ttk.Label(inp, text='Enemy').grid(row=2, column=0, sticky='w')
        self.sim_enemy = SearchCombo(inp, values=self.enemy_list, width=30, state='readonly')
        self.sim_enemy.set(self.cfg['enemy'])
        self.sim_enemy.grid(row=2, column=1, sticky='w', padx=4, pady=2)
        self.sim_enemy.bind('<<ComboboxSelected>>', lambda e: self._sim_enemy_meva(), add='+')
        self.sim_tp_label = ttk.Label(inp, text='TP')
        self.sim_tp_label.grid(row=2, column=2, sticky='w', padx=(16, 0))
        self.sim_tp = tk.IntVar(value=self.cfg['tp'])
        tp = ttk.Frame(inp)
        tp.grid(row=2, column=3, sticky='w')
        ttk.Scale(tp, from_=1000, to=3000, variable=self.sim_tp, length=180,
                  command=lambda v: self.sim_tp.set(int(round(float(v) / 50) * 50))).pack(side='left')
        ttk.Label(tp, textvariable=self.sim_tp, font=MONO, width=5).pack(side='left', padx=4)
        ttk.Label(inp, text='Main weapon').grid(row=3, column=0, sticky='w')
        self.sim_main = SearchCombo(inp, width=30, state='readonly', values=[WPN_AUTO])
        self.sim_main.set(WPN_AUTO)
        self.sim_main.grid(row=3, column=1, sticky='w', padx=4, pady=2)
        ttk.Label(inp, text='Sub').grid(row=3, column=2, sticky='w', padx=(16, 0))
        self.sim_subw = SearchCombo(inp, width=26, state='readonly', values=[WPN_AUTO])
        self.sim_subw.set(WPN_AUTO)
        self.sim_subw.grid(row=3, column=3, sticky='w', padx=4)
        ToolTip(self.sim_main, 'The weapon wsdist builds the set for - any weapon you own that this job can use (for a '
                               'weapon skill set: of that weapon skill\'s kind). "As in the file" = the set\'s own weapon, '
                               'else your weapon set. Only for the test: your weapon sets still pick the weapon in game.')
        ToolTip(self.sim_subw, 'The sub slot: a second weapon (dual wield), a shield or a grip - or nothing.')
        lb = ttk.Label(inp, text='Buffs')
        lb.grid(row=4, column=0, sticky='w')
        self.sim_buffs = self._buffs_box(inp)
        self.sim_buffs.grid(row=4, column=1, sticky='w', padx=4, pady=2)
        ToolTip(lb, BUFF_HELP)
        ToolTip(self.sim_buffs, BUFF_HELP)
        lb = ttk.Label(inp, text='Aftermath')
        lb.grid(row=4, column=2, sticky='w', padx=(16, 0))
        self.sim_am = self._am_box(inp)
        self.sim_am.grid(row=4, column=3, sticky='w', padx=4)
        ToolTip(lb, AM_HELP)
        ToolTip(self.sim_am, AM_HELP)
        # a nuke set (his request 2026-11-07: black, scholar and blue magic): the spell and what goes with it
        lb = ttk.Label(inp, text='Spell')
        lb.grid(row=5, column=0, sticky='w')
        ToolTip(lb, 'Nuke sets (black, scholar and blue magic): the spell wsdist judges the set by. It starts from the set\'s name.')
        self.sim_spell = SearchCombo(inp, width=30, state='disabled', values=[])
        self.sim_spell.grid(row=5, column=1, sticky='w', padx=4, pady=2)
        self.sim_spell.bind('<<ComboboxSelected>>', lambda e: self._sim_spell_changed())
        mf = ttk.Frame(inp)
        mf.grid(row=5, column=2, columnspan=2, sticky='w', padx=(16, 0))
        self.sim_burst = tk.BooleanVar(value=False)
        self.sim_burst_btn = ttk.Checkbutton(mf, text='Magic burst', variable=self.sim_burst, state='disabled')
        self.sim_burst_btn.pack(side='left')
        ToolTip(self.sim_burst_btn, 'The spell lands in a skillchain\'s burst window: magic burst damage gear counts (up to +40 %, '
                                    'Magic burst damage II on top).')
        self.sim_storm = SearchCombo(mf, width=15, state='disabled', values=magic.STORMS)
        self.sim_storm.set('None')
        self.sim_storm.pack(side='left', padx=(8, 0))
        ToolTip(self.sim_storm, "A Scholar's storm on you: a Hachirin-no-Obi then gets the weather bonus.")
        self.sim_ebul = tk.BooleanVar(value=False)
        self.sim_ebul_btn = ttk.Checkbutton(mf, text='Ebullience', variable=self.sim_ebul, state='disabled')
        self.sim_ebul_btn.pack(side='left', padx=(8, 0))
        self.sim_klima = tk.BooleanVar(value=False)
        self.sim_klima_btn = ttk.Checkbutton(mf, text='Klimaform', variable=self.sim_klima, state='disabled')
        self.sim_klima_btn.pack(side='left', padx=(4, 0))

        dtf = ttk.LabelFrame(top, text='2. What it must keep (damage taken: % less damage)', padding=8)
        dtf.pack(side='left', fill='both', padx=(8, 0))
        self.sim_dt = {}
        for i, (k, label, tip) in enumerate((
                ('dt', 'Damage taken (DT)', 'Counts for both physical and magic damage, like DT gear does.'),
                ('pdt', 'Physical damage taken (PDT)', 'From weapons and physical TP moves.'),
                ('mdt', 'Magic damage taken (MDT)', 'From spells and magic TP moves.'),
                ('meva', 'Magic Evasion (from gear)', MEVA_TIP),
                ('sird', 'Spell interruption down', 'A PLD\'s sets: how much less often a spell is cut off while you\'re hit, with 5/5 merits (10 %). 102 = never.'),
                ('subtle', 'Subtle Blow', 'Less TP for the enemy when you hit it. Subtle Blow counts to 50 %, Subtle Blow II on top, 75 % in all. '
                                          'The search keeps at least this much.'),
                ('acc', 'Accuracy (main hand)', 'The search keeps at least this much accuracy (as wsdist counts it, buffs included). '
                                                'Why? (the math) shows how much you have and how much caps the hit rate.'),
                ('th', 'Treasure Hunter (gear)', 'Treasure Hunter from gear the set must keep (read from the item text; augments not counted). '
                                                 'Other jobs count to +4 from gear, THF to +5.'),
                ('macc', 'Magic accuracy (nukes)', 'A nuke set keeps at least this much magic accuracy for its spell (gear, skill, INT, burst: as '
                                                   'wsdist counts it), or the most your gear reaches. The notes show how often it lands.'))):
            lb = ttk.Label(dtf, text=label)
            lb.grid(row=i, column=0, sticky='w')
            ToolTip(lb, tip)
            v = tk.IntVar(value=0)
            ttk.Spinbox(dtf, from_=0, to=TARGET_TOP.get(k, 50), increment=10 if k in ('meva', 'acc', 'macc') else 1, textvariable=v, width=5).grid(row=i, column=1, sticky='w', padx=4, pady=1)
            ttk.Label(dtf, text='' if k in NO_PCT else '%').grid(row=i, column=2, sticky='w')
            self.sim_dt[k] = v
        self.sim_content = self.content_picker(dtf, self.sim_dt)
        self.sim_content.grid(row=9, column=0, columnspan=3, sticky='w', pady=(4, 0))
        self.sim_dt_hint = ttk.Label(dtf, text='', foreground='#666', wraplength=300, justify='left')
        self.sim_dt_hint.grid(row=5, column=0, columnspan=3, sticky='w', pady=(4, 0))
        self.sim_remember = tk.BooleanVar(value=True)
        ttk.Checkbutton(dtf, text='Remember for this set (the check-ups use it too)', variable=self.sim_remember).grid(
            row=6, column=0, columnspan=3, sticky='w', pady=(4, 0))
        lb = ttk.Label(dtf, text='Idle / automaton set is for')
        lb.grid(row=7, column=0, sticky='w', pady=(4, 0))
        ToolTip(lb, 'Idle and defense sets: what counts most after your damage taken. It starts from the set\'s name: Refresh, Town, PDT, MEVA...')
        self.sim_focus = SearchCombo(dtf, values=list(idle.FOCUS), state='disabled', width=14)
        self.sim_focus.grid(row=7, column=1, columnspan=2, sticky='w', pady=(4, 0))
        self.sim_shell = tk.BooleanVar(value=False)
        self.sim_shell_btn = ttk.Checkbutton(dtf, text='Idle set: I always have Shell V (21 % magic from gear is enough)', variable=self.sim_shell, state='disabled')
        self.sim_shell_btn.grid(row=8, column=0, columnspan=3, sticky='w', pady=(2, 0))

        mine = ttk.LabelFrame(top, text='Damage taken you set', padding=6)
        mine.pack(side='left', fill='both', padx=(8, 0))
        self.dt_list = ttk.Treeview(mine, columns=('dt',), show='tree headings', height=5, selectmode='browse')
        self.dt_list.heading('#0', text='Set')
        self.dt_list.column('#0', width=150, stretch=True)
        self.dt_list.heading('dt', text='DT/PDT/MDT')
        self.dt_list.column('dt', width=80, stretch=False, anchor='center')
        self.dt_list.pack(fill='both', expand=True)
        self.dt_list.bind('<<TreeviewSelect>>', lambda e: self._dt_pick())
        ttk.Button(mine, text='Forget the picked one', command=self._dt_forget).pack(anchor='w', pady=(4, 0))

        btns = ttk.Frame(tab)
        btns.pack(fill='x', pady=6)
        ttk.Button(btns, text='How this set does now', style='Big.TButton', command=lambda: self.simulate(False)).pack(side='left')
        b = ttk.Button(btns, text='3. Build the best set from my gear', style='Big.TButton', command=lambda: self.simulate(True))
        b.pack(side='left', padx=8)
        ToolTip(b, 'wsdist tries your gear (inventory and wardrobes; stored gear too with the box at the top) and keeps the set that does the most damage (weapon '
                   'skill) or gets TP the fastest (TP set) while having at least the damage taken you typed.')
        b2 = ttk.Button(btns, text='Damage or safety?', command=self.sim_choices)
        b2.pack(side='left')
        ToolTip(b2, 'Builds the best set four times: with no limit, and with 30, 40 and 50 % damage taken. You see what each level of safety '
                    'costs in damage (or TP speed) and pick one. Takes about four times as long as one build. Weapon skill and TP sets.')
        self.sim_apply_btn = ttk.Button(btns, text='Put it in this set', command=self.sim_apply, state='disabled')
        self.sim_apply_btn.pack(side='left', padx=8)
        self.sim_new_btn = ttk.Button(btns, text='Save it as a new set...', command=self.sim_save_new, state='disabled')
        self.sim_new_btn.pack(side='left')
        self.sim_why_btn = ttk.Button(btns, text='Why? (the math)', command=self.sim_why, state='disabled')
        self.sim_why_btn.pack(side='left', padx=(8, 0))
        ToolTip(self.sim_why_btn, 'How wsdist got its answer, step by step: attack against the defense, hit rate, critical hits, fTP, '
                                  'Dual Wield (how much more you need), rounds to the weapon skill, and each swap with what it adds.')
        self.sim_up_btn = ttk.Button(btns, text='Best upgrade per slot', command=self.sim_upgrades, state='disabled')
        self.sim_up_btn.pack(side='left', padx=(8, 0))
        ToolTip(self.sim_up_btn, 'For each slot, the one piece in the game that helps this set most (the rest of the set as it is): New, '
                                 'Rank-up (a higher rank of yours), Owned, Put away (Mog House / slips) or Buy. For a ranked piece, the lowest '
                                 'rank that already beats what you wear. "Try in set" puts it in the best set and scores it.')
        b3 = ttk.Button(btns, text='Paste a set...', command=self.sim_paste)
        b3.pack(side='left', padx=(8, 0))
        ToolTip(b3, 'Fills the dropdowns of the best set from a set you paste (copied from your GearSwap file), or from your last '
                    '//gs export in game, instead of picking each item one by one. The set is scored again with it.')
        self.sim_status = ttk.Label(btns, text='Loading wsdist ...', wraplength=420, justify='left')
        self.sim_status.pack(side='left', padx=8)
        # His request 2026-11-01: tick which slots go in, for "Put it in this set" and "Save it as a new set"
        picks = ttk.Frame(tab)
        picks.pack(fill='x', pady=(0, 6))
        lb = ttk.Label(picks, text='Slots to use:')
        lb.pack(side='left')
        ToolTip(lb, "Only the ticked slots go in. Put it in this set: an unticked slot keeps what your set has. Save it as a new set: an unticked slot isn't in the new set at all.")
        self.sim_slots = {}
        for slot in ('main', 'sub', 'ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet'):
            v = tk.BooleanVar(value=True)
            ttk.Checkbutton(picks, text=SLOT_TEXT.get(slot, slot), variable=v, command=self._sim_slots_changed).pack(side='left', padx=(4, 0))
            self.sim_slots[slot] = v
        ttk.Button(picks, text='All', width=4, command=lambda: self._sim_all_slots(True)).pack(side='left', padx=(10, 2))
        ttk.Button(picks, text='None', width=5, command=lambda: self._sim_all_slots(False)).pack(side='left')
        self.sim_slots_note = ttk.Label(tab, text='', foreground='#b36b00', wraplength=1100, justify='left')
        self.sim_slots_note.pack(anchor='w')
        res = ttk.LabelFrame(tab, text='Results', padding=8)
        res.pack(fill='both', expand=True)
        self.sim_result = ttk.Label(res, text='', font=('Courier New', 11), justify='left')
        self.sim_result.pack(anchor='w', pady=(0, 6))
        grids = ttk.Frame(res)
        grids.pack(fill='both', expand=True)
        self.sim_grid_now = GearGrid(grids, 'The set', lambda: self.items)
        self.sim_grid_now.pack(side='left', fill='both', expand=True, padx=(0, 4))
        self.sim_grid_best = GearGrid(grids, 'Best from your gear', lambda: self.items)
        self.sim_grid_best.pack(side='left', fill='both', expand=True)
        self.sim_best = None
        self.sim_best_gear = None
        self._sim_view = None
        self.fill_dt_list()

    def _sim_enemy_meva(self):
        """Build a set: the Magic Evasion suggested for the picked Enemy (Sortie foes -> Sortie 550, Odyssey boss -> Gaol V20+ 650,
        Apex / Locus -> Escha 350; fast cast sets 50 less, Tank ticked: a tank's number). The box stays his to change."""
        c = content_targets.content_for_enemy(self.sim_enemy.get())
        if not c or not hasattr(self, 'sim_content'):
            return
        tank = bool(self.sim_content.tank.get())
        m = content_targets.meva_for(self.sim_enemy.get(), self.sim_set.get() if hasattr(self, 'sim_set') else '', tank)
        self.sim_content.content.set(c)
        self.sim_content.note.config(text=f"Magic Evasion {m} suggested for {self.sim_enemy.get()} ({c}" + (', tank' if tank else '')
                                     + f"): {content_targets.why(c)}. Change it if you like. Pick content here to fill DT too.")
        self.sim_dt['meva'].set(m)

    def content_picker(self, parent, vals):
        """'For: [content] [ ] Tank' - picking the content you're doing fills the DT and Magic Evasion boxes (content_targets.py: forum
        numbers where there are some, estimates between them). His request 2026-11-29."""
        f = ttk.Frame(parent)
        lb = ttk.Label(f, text='Suggest for:')
        lb.pack(side='left')
        ToolTip(lb, 'Pick what you\'re doing: the damage taken and Magic Evasion a set should keep there go in the boxes. '
                    'Change them if you like, then save.')
        cb = ttk.Combobox(f, values=content_targets.names(), state='readonly', width=34)
        cb.pack(side='left', padx=(4, 6))
        tank = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text='Tank', variable=tank).pack(side='left')
        note = ttk.Label(f, text='', foreground='#666', wraplength=520, justify='left')
        note.pack(side='left', padx=(8, 0))

        def fill(_e=None):
            t = content_targets.target(cb.get(), tank=bool(tank.get()))
            note.config(text=content_targets.describe(cb.get(), bool(tank.get())))
            if t:
                for k in ('dt', 'meva'):
                    if k in vals:
                        vals[k].set(t[k])
        cb.bind('<<ComboboxSelected>>', fill)
        tank.trace_add('write', lambda *a: fill() if cb.get() else None)
        f.content, f.tank, f.note = cb, tank, note
        return f

    # the damage taken he set: settings 'dt_targets' = {file name: {set path: {'dt', 'pdt', 'mdt'(, 'main', 'sub')}}}
    def dt_target(self, path, set_path):
        return ((self.cfg.get('dt_targets') or {}).get(os.path.basename(path or '')) or {}).get(set_path)

    def set_dt_target(self, path, set_path, t):
        allt = self.cfg.setdefault('dt_targets', {})
        f = allt.setdefault(os.path.basename(path), {})
        if t and any(t.get(k) for k in ('dt', 'pdt', 'mdt', 'meva', 'sird', 'subtle', 'acc', 'th', 'macc', 'main', 'sub', 'spell')):
            f[set_path] = {k: int(t.get(k) or 0) for k in ('dt', 'pdt', 'mdt')}
            if t.get('meva'):
                f[set_path]['meva'] = int(t['meva'])
            if t.get('spell'):                              # (a nuke set: the spell and what goes with it)
                f[set_path]['spell'] = t['spell']
                f[set_path]['magic'] = dict(t.get('magic') or {})
            for k in ('sird', 'subtle', 'acc', 'th', 'macc'):
                if t.get(k):
                    f[set_path][k] = int(t[k])
            for k in ('main', 'sub'):
                if t.get(k):
                    f[set_path][k] = t[k]
        else:
            f.pop(set_path, None)
        if not f:
            allt.pop(os.path.basename(path), None)
        save_settings({'dt_targets': allt})
        self.fill_dt_list()

    def fill_dt_list(self):
        t = self.dt_list
        t.delete(*t.get_children())
        self._dt_rows = {}
        mine = {os.path.basename(f) for f in doctor.files_for(self.who.get())}
        for fname, sets_ in sorted((self.cfg.get('dt_targets') or {}).items()):
            if fname not in mine:
                continue
            for sp, v in sorted(sets_.items()):
                wpn = ' / '.join(x for x in (v.get('main'), v.get('sub'), v.get('spell')) if x)
                row = t.insert('', 'end', text=f"{fname.split('_', 1)[-1][:-4]}  {sp[5:]}" + (f'  ({wpn})' if wpn else ''),
                               values=(f"{v.get('dt', 0)} / {v.get('pdt', 0)} / {v.get('mdt', 0)}" + (f" MEva {v['meva']}" if v.get('meva') else '')
                                       + (f" SIRD {v['sird']}" if v.get('sird') else ''),))
                self._dt_rows[row] = (fname, sp)

    def _dt_pick(self):
        sel = self.dt_list.selection()
        if sel and sel[0] in self._dt_rows:
            fname, sp = self._dt_rows[sel[0]]
            self.open_build(os.path.join(doctor.GS_DATA, fname), sp, switch=False)

    def _dt_forget(self):
        sel = self.dt_list.selection()
        if sel and sel[0] in self._dt_rows:
            fname, sp = self._dt_rows[sel[0]]
            self.set_dt_target(fname, sp, None)
            if self.sim_set.get() == sp:
                for v in self.sim_dt.values():
                    v.set(0)

    def open_build(self, path, set_path, switch=True):
        """Build a set, with this file and set picked (and the damage taken he set for it)."""
        if path:
            name = os.path.basename(path)
            if name in (self.sim_file.cget('values') or ()):
                self.sim_file.set(name)
                self.sim_file_changed()
            if set_path and set_path in (self.sim_set.cget('values') or ()):
                self.sim_set.set(set_path)
                self.sim_set_changed()
        if switch:
            self.nb.select(self.tab_sim)

    def _sim_sets(self, ld):
        import wsdist_runner as W
        known = W.ws_list() if self.ws_ready else None
        ws = [s['path'] for s in ld.sets if '.WS' in s['path'] or 'WS[' in s['path']]
        if known:
            ws = [p_ for p_ in ws if doctor.ws_of(p_, known)] or ws
        tp = sorted((s['path'] for s in ld.sets if doctor.is_tp_set(s['path'])), key=lambda p_: (p_.count('.'), p_))
        rest = sorted((s['path'] for s in ld.sets if idle.is_idle(s['path'])), key=lambda p_: (p_.count('.'), p_))
        job = checks.job_of(ld.name)
        pets = sorted((s['path'] for s in ld.sets if pup.is_pet_set(s['path'], job) and s['path'] not in tp + rest), key=lambda p_: (p_.count('.'), p_))
        # (a Paladin's enmity, ability, spell and buff sets: pld.py)
        tank = sorted((s['path'] for s in ld.sets if pld.takes(s['path'], job) and s['path'] not in ws + tp + rest + pets), key=lambda p_: (p_.count('.'), p_))
        nukes = sorted((s['path'] for s in ld.sets if magic.kind_of(s['path'], job) and s['path'] not in ws + tp + rest + pets + tank),
                       key=lambda p_: (p_.count('.'), p_))
        # (every other set of the job, judged by what it is for: job_sets.py - fast cast, enhancing, songs, rolls, TH, abilities ...)
        done = set(ws + tp + rest + pets + tank + nukes)
        others = sorted((s['path'] for s in ld.sets if s['path'] not in done and job_sets.takes(s['path'], job)), key=lambda p_: (p_.count('.'), p_))
        return ws + tp + rest + pets + tank + nukes + others

    def sim_file_changed(self):
        name = self.sim_file.get()
        path = os.path.join(doctor.GS_DATA, name)
        try:
            ld = self.loaded_file(path)
        except Exception:
            return
        sets = self._sim_sets(ld)
        if not sets:
            # (a job file with only the rules: its sets are in <Name>_<JOB>_gear.lua. His MyAlt_PUP.lua, 2026-10-31: an empty list and a set left from the last file)
            other = doctor.gear_file(path)
            if other:
                names = list(self.sim_file.cget('values'))
                base = os.path.basename(other)
                if base not in names:
                    self.sim_file.configure(values=names + [base])
                self.sim_file.set(base)
                self.sim_file_changed()
                self.sim_status.config(text=f"{name} only has your job's rules: its sets are in {base}, so that's open now.")
                return
        self.sim_set.configure(values=sets)
        if sets and self.sim_set.get() not in sets:
            self.sim_set.set(sets[0])
        elif not sets:
            self.sim_set.set('')
        job = checks.job_of(name)
        if job:
            self.sim_sub.set(self.cfg['subs'].get(job, DEFAULT_SUB.get(job, self.sim_sub.get())))
        self.sim_set_changed()

    def sim_set_changed(self):
        sp = self.sim_set.get()
        path = os.path.join(doctor.GS_DATA, self.sim_file.get())
        t = self.dt_target(path, sp) or {}
        for k, v in self.sim_dt.items():
            v.set(int(t.get(k) or 0))
        if not t.get('meva'):                      # (nothing saved for it: the Enemy's content suggests it - he can change it)
            self._sim_enemy_meva()
        is_tp = doctor.is_tp_set(sp) if sp else False
        self._sim_magic_setup(sp, t)
        mains, subs = self._weapon_choices(self.sim_file.get(), sp, is_tp)
        self.sim_main.configure(values=[WPN_AUTO] + mains)
        self.sim_subw.configure(values=[WPN_AUTO, doctor.NO_SUB] + subs)
        self.sim_main.set(t.get('main') or WPN_AUTO)
        self.sim_subw.set(t.get('sub') or WPN_AUTO)
        self.sim_tp_label.config(text='WS at TP' if is_tp else 'TP')
        self.sim_tp.set(self.cfg.get('ws_tp', 1000) if is_tp else self.cfg['tp'])
        is_pld = pld.takes(sp, checks.job_of(self.sim_file.get() or ''))
        is_job = bool(sp) and not is_pld and job_sets.takes(sp, checks.job_of(self.sim_file.get() or ''))
        rest = idle.is_idle(sp) or pup.is_pet_set(sp, checks.job_of(self.sim_file.get() or '')) or is_pld or is_job
        is_pet = pup.is_pet_set(sp, checks.job_of(self.sim_file.get() or ''))
        # (the last set's results don't stay under this one)
        if hasattr(self, 'sim_result') and hasattr(self, 'sim_grid_best'):
            self.sim_result.config(text='')
            self.sim_status.config(text='')
            self.sim_grid_now.show({})
            self.sim_grid_best.show({})
        self.sim_focus.config(state='readonly' if rest else 'disabled')
        self.sim_focus.config(values=list(pld.FOCUS) if is_pld else list(pup.FOCUS) if is_pet else list(job_sets.FOCUS) if is_job else list(idle.FOCUS))
        self.sim_focus.set(pld.focus_for(sp) if is_pld else pup.focus_for(sp) if is_pet else job_sets.focus_for(sp, checks.job_of(self.sim_file.get() or '')) if is_job
                           else idle.focus_for(sp) if rest else '')
        self.sim_shell_btn.config(state='normal' if rest and not is_pet and not is_pld and not is_job else 'disabled')
        self.sim_dt_hint.config(text=("A Paladin set: judged by the FFXIAH PLD guide's rules for what it is for (enmity, interruption, Phalanx, HP ...). Enemy, TP, buffs and Aftermath don't matter here. " if is_pld else
                                      "A set judged by what your job uses it for (pick it under 'For'): fast cast, enhancing, enfeebling, songs, rolls, Treasure Hunter, "
                                      "abilities ... with the game's caps. Enemy, TP, buffs and Aftermath don't matter here. " if is_job else
                                      'An automaton set: judged on the Pet: stats of your gear. These numbers are for you, not the pet. Enemy, TP, buffs and Aftermath don\'t matter here. ' if is_pet else
                                      'An idle set: all 0 = as much as it can get, by what it is for. Enemy, TP, buffs and Aftermath don\'t matter here. ' if rest else
                                      'A TP set: all 0 = keep the damage taken it has now. ' if is_tp else
                                      'A nuke set: all 0 = no limit (most damage a cast). TP and Aftermath don\'t matter here. '
                                      if sp and magic.kind_of(sp, checks.job_of(self.sim_file.get() or '') or '') else
                                      'A weapon skill set: all 0 = no limit (most damage). ')
                                + 'The most is 50 % each. DT counts for both.')
        self.sim_best = None
        self.sim_best_gear = None
        self._sim_view = None
        for v in self.sim_slots.values():                    # (a new set starts with every slot ticked)
            v.set(True)
        self.sim_slots_note.config(text='')
        self.sim_apply_btn.config(state='disabled')
        self.sim_new_btn.config(state='disabled')

    def _sim_magic_setup(self, sp, saved):
        """A nuke set: the spell list, the burst, a Scholar's storm / Ebullience / Klimaform - from what he picked before, else the
        set's name."""
        job = checks.job_of(self.sim_file.get() or '') or ''
        k = magic.kind_of(sp, job) if sp else None
        on = bool(k) and k[0] in ('nuke', 'blue')
        self.sim_spell.config(state='readonly' if on else 'disabled', values=magic.spells_for(job) if on else [])
        for w in (self.sim_burst_btn,):
            w.config(state='normal' if on else 'disabled')
        sch = on and job == 'SCH'
        self.sim_storm.config(state='readonly' if sch else 'disabled')
        self.sim_ebul_btn.config(state='normal' if sch else 'disabled')
        self.sim_klima_btn.config(state='normal' if sch else 'disabled')
        if not on:
            self.sim_spell.set('')
            self.sim_burst.set(False)
            return
        spell, burst = magic.spell_for(sp, job)
        spell = saved.get('spell') or spell
        opts = dict(magic.default_options(job, spell, burst), **(saved.get('magic') or {}))
        self.sim_spell.set(spell)
        self.sim_burst.set(opts['burst'])
        self.sim_storm.set(opts['storm'])
        self.sim_ebul.set(opts['ebullience'])
        self.sim_klima.set(opts['klimaform'])

    def _sim_spell_changed(self):
        job = checks.job_of(self.sim_file.get() or '') or ''
        if job == 'SCH':
            o = magic.default_options(job, self.sim_spell.get(), self.sim_burst.get())
            self.sim_storm.set(o['storm'])
            self.sim_ebul.set(o['ebullience'])

    def _sim_magic_opts(self):
        return {'burst': bool(self.sim_burst.get()), 'storm': self.sim_storm.get() or 'None', 'ebullience': bool(self.sim_ebul.get()),
                'klimaform': bool(self.sim_klima.get())}

    def _sim_target(self):
        out = {}
        for k, v in self.sim_dt.items():
            try:
                out[k] = max(0, min(TARGET_TOP.get(k, 50), int(v.get())))
            except (tk.TclError, ValueError):
                out[k] = 0
        for k, cb in (('main', self.sim_main), ('sub', self.sim_subw)):
            if cb.get() and cb.get() != WPN_AUTO:
                out[k] = cb.get()
        if str(self.sim_spell.cget('state')) != 'disabled' and self.sim_spell.get():
            out['spell'] = self.sim_spell.get()
            out['magic'] = self._sim_magic_opts()
        return out

    def _weapon_choices(self, fname, set_path, is_tp):
        """(main weapons, sub items) he owns that this job can use - for a weapon skill set only that skill's weapons."""
        job = checks.job_of(fname or '')
        if not job:
            return [], []
        if self.items is None:                  # (opened before the background load finished: the list stayed empty, 2026-11-21)
            self.items = checks.Items()
        p = os.path.join(doctor.DATA, f'bags_{self.who.get()}.json')
        try:
            snap = json.load(open(p, encoding='utf-8'))
        except (OSError, ValueError):
            return [], []
        owned = features.owned_items(self.items, doctor.snap_bags(snap), job)
        mains = sorted({it['en'] for it in owned if it['slots'] & 1})
        subs = sorted({it['en'] for it in owned if it['slots'] & 2})
        if self.ws_ready:
            try:                                    # (only weapons wsdist knows - and of the weapon skill's kind)
                import wsdist_runner as W
                idx = W.gear_index()
                skill = None
                if not is_tp and set_path:
                    known = W.ws_list()
                    ws = doctor.ws_of(set_path, known) or (set_path.split('"')[1] if '"' in set_path and set_path.split('"')[1] in known else None)
                    skill = W.ws_skill(ws) if ws else None
                keep = []
                if skill in ('Archery', 'Marksmanship'):    # (a bow or gun is picked here for its weapon skills, 2026-12-27)
                    mains = sorted({it['en'] for it in owned if it['slots'] & 4})
                for n in mains:
                    ents = W.entries_for(n, self.items, idx)
                    if ents and (skill is None or W.pick_variant(ents).get('Skill Type') == skill):
                        keep.append(n)
                mains = keep
                subs = [n for n in subs if W.entries_for(n, self.items, idx)]
            except Exception:
                pass
        return mains, subs

    def _sim_pet(self, find_best, mod=pup):
        """An automaton set: judged on its Pet: stats (pup.py), wsdist doesn't read them. mod=pld: a Paladin's set, the same way (pld.py)."""
        name, set_path = self.sim_file.get(), self.sim_set.get()
        path = os.path.join(doctor.GS_DATA, name)
        job, sub = checks.job_of(name), self.sim_sub.get()
        target = self._sim_target()
        if find_best and self.sim_remember.get():
            self.set_dt_target(path, set_path, target)
        focus = self.sim_focus.get() or None
        need = {k: target[k] for k in ('dt', 'pdt', 'mdt') if target.get(k)}
        self.sim_status.config(text='Working it out from your gear ...')
        self.progress.config(mode='indeterminate'); self.progress.start(12)

        def work():
            try:
                ld = self.loaded_file(path)
                gear = next(s['gear'] for s in ld.sets if s['path'] == set_path)
                cands, counts = self._heal_cands(job)
                self._sim_cands = cands                   # (the dropdowns score a pick from these)
                # (the augments on his Taeon and the like are only known from his files: this one has them)
                if self._heal_data is not None:
                    seen = {(c['name'], tuple(c['augments'])) for c in cands}
                    owned = {c['name'].lower(): c for c in cands}
                    for lower, variants in healing.known_augments([ld]).items():
                        base = owned.get(lower)
                        if base:
                            for a in variants:
                                if (base['name'], tuple(a)) not in seen:
                                    found = (self.items or checks.Items()).find(base['name'])
                                    cands.append(healing.candidate(found[0], self._heal_data, a))
                its = self.items or checks.Items()
                if mod is pld:
                    r = pld.judge(set_path, gear, job, sub, cands, counts, its, self._heal_data, need=doctor.need_of(target, sird=True), focus=focus, build=find_best, idle_hp=pld.idle_hp(ld, its, self._heal_data, counts))
                elif mod is job_sets:
                    job_sets.note_file(ld)            # (this file's melee / dummy facts: not whichever file the last check-up read)
                    every = job_sets.all_candidates(job, its, self._heal_data) if find_best and job in checks.JOBS else None
                    r = job_sets.judge(set_path, gear, job, sub, cands, counts, its, self._heal_data, need=doctor.need_of(target, sird=True), focus=focus,
                                       build=find_best, ideas=every)
                else:
                    r = pup.judge(set_path, gear, job, sub, cands, counts, its, self._heal_data, need=need, focus=focus, build=find_best)
                self.after(0, lambda: self._sim_pet_done(path, set_path, r, need, find_best, mod))
            except Exception as e:
                self.after(0, lambda e=e: self._sim_failed(e))
        threading.Thread(target=work, daemon=True).start()

    def _sim_pet_done(self, path, set_path, r, need, find_best, mod=pup):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.sim_status.config(text='   '.join(r['notes']))
        names = lambda g: {s: c['name'] for s, c in g.items() if c}  # noqa: E731
        now_gear = names(r['cur'])
        advice = (lambda n, f: pld.advice(n, f, r.get('idle_hp'))) if mod is pld else job_sets.tip if mod is job_sets else pup.advice
        say = job_sets.say if mod is job_sets else mod.words
        lines = ['Your set:  ' + say(r['n_now'], r['focus'])]
        self._sim_last = (path, set_path)
        if not find_best:
            tip = advice(r['n_now'], r['focus'])
            self.sim_result.config(text='\n'.join(lines + ([tip + '.'] if tip else [])))
            self.sim_grid_now.show(now_gear)
            self.sim_grid_best.show({})
            self.sim_best = None
            self.sim_apply_btn.config(state='disabled')
            self.sim_new_btn.config(state='disabled')
            return
        lines.append('Best:        ' + say(r['n_best'], r['focus']))
        if not r['changes']:
            lines.append('Your set is already the best your gear can do for this.')
        tip = advice(r['n_best'], r['focus'])
        if tip:
            lines.append(tip + '.')
        if r.get('ideas'):
            lines.append('Upgrade ideas (gear you don\'t have): ' + ', '.join(f'{name} ({slot})' for slot, name, d in r['ideas']) + '.')
        self.sim_result.config(text='\n'.join(lines))
        marks = list(r['changes'])
        self.sim_grid_now.show(now_gear, {s: '#fbe3c4' for s in marks})
        self.sim_grid_best.show(names(r['best']), {s: '#c8efc0' for s in marks})
        self.sim_best = (path, set_path, r['changes']) if r['changes'] else None
        self.sim_best_gear = {s: healing.gs_name(c) for s, c in r['best'].items() if c and (s not in ('main', 'sub') or not r.get('keep', True))}
        self.sim_apply_btn.config(state='normal' if self.sim_best else 'disabled')
        self.sim_new_btn.config(state='normal' if self.sim_best_gear else 'disabled')
        self._sim_view = (now_gear, names(r['best']))
        if mod is job_sets:
            line = lambda g: None if not r['val'] else (lambda v: f"{v / r['val'] * 100 - 100:+.1f} % against the best")(job_sets.value(g, r['focus']))  # noqa: E731
        elif mod is pld:
            line = lambda g: pld.words(pld.numbers(g, r['focus']), r['focus'])  # noqa: E731
        else:
            line = lambda g: pup.words(pup.numbers(g), r['focus'])  # noqa: E731
        self._sim_offer_cands(path, now_gear, r['best'], ('main', 'sub', 'range') if r.get('keep', True) else ('range',), line)
        self._sim_slots_changed()

    def _sim_idle(self, find_best):
        """An idle or defense set: judged on the game's item text (idle.py), wsdist has no idle maths."""
        name, set_path = self.sim_file.get(), self.sim_set.get()
        path = os.path.join(doctor.GS_DATA, name)
        job, sub = checks.job_of(name), self.sim_sub.get()
        target = self._sim_target()
        if find_best and self.sim_remember.get():
            self.set_dt_target(path, set_path, target)
        focus = self.sim_focus.get() or None
        shell = bool(self.sim_shell.get())
        need = {k: target[k] for k in ('dt', 'pdt', 'mdt') if target.get(k)}
        self.sim_status.config(text='Working it out from your gear ...')
        self.progress.config(mode='indeterminate'); self.progress.start(12)

        def work():
            try:
                ld = self.loaded_file(path)
                gear = doctor.with_weapons(next(s['gear'] for s in ld.sets if s['path'] == set_path), target)
                cands, counts = self._heal_cands(job)
                self._sim_cands = cands                   # (the dropdowns score a pick from these)
                keep = True if target.get('main') or target.get('sub') else None
                r = idle.judge(set_path, gear, job, sub, cands, counts, self.items or checks.Items(), self._heal_data, need=need, focus=focus,
                               keep_weapons=keep, build=find_best, shell=shell)
                self.after(0, lambda: self._sim_idle_done(path, set_path, r, need, find_best))
            except Exception as e:
                self.after(0, lambda e=e: self._sim_failed(e))
        threading.Thread(target=work, daemon=True).start()

    def _sim_idle_done(self, path, set_path, r, need, find_best):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.sim_status.config(text='   '.join(r['notes']))
        names = lambda g: {s: c['name'] for s, c in g.items() if c}  # noqa: E731
        now_gear = names(r['cur'])
        lines = ['Your set:  ' + idle.words(r['n_now'], r['base'])]
        if r['n_now']['over']:
            lines.append(f"⚠ {r['n_now']['over']} % of its damage taken is over the 50 % cap: that gear could be doing something else.")
        self._sim_last = (path, set_path)
        if not find_best:
            self.sim_result.config(text='\n'.join(lines))
            self.sim_grid_now.show(now_gear)
            self.sim_grid_best.show({})
            self.sim_best = None
            self.sim_apply_btn.config(state='disabled')
            self.sim_new_btn.config(state='disabled')
            return
        lines.append('Best:        ' + idle.words(r['n_best'], r['base']))
        if need and r['short']:
            lines.append(f"⚠ Your gear can't reach the damage taken you asked for: this is the closest ({r['short']} % short in all).")
        elif need:
            lines.append('✔ It has the damage taken you asked for.')
        if not r['changes']:
            lines.append('Your set is already the best your gear can do for this.')
        tip = idle.advice(r['n_best'], r['base'])
        if tip:
            lines.append(tip + '.')
        self.sim_result.config(text='\n'.join(lines))
        changes = r['changes']
        marks = list(changes)
        self.sim_grid_now.show(now_gear, {s: '#fbe3c4' for s in marks})
        self.sim_grid_best.show(names(r['best']), {s: '#c8efc0' for s in marks})
        self.sim_best = (path, set_path, changes) if changes else None
        self.sim_best_gear = {s: healing.gs_name(c) for s, c in r['best'].items() if c and s not in ('main', 'sub') or (c and not r['keep'])}
        self.sim_apply_btn.config(state='normal' if self.sim_best else 'disabled')
        self.sim_new_btn.config(state='normal' if self.sim_best_gear else 'disabled')
        self._sim_view = (now_gear, names(r['best']))
        self._sim_offer_cands(path, now_gear, r['best'], ('main', 'sub', 'range') if r['keep'] else ('range',),
                              lambda g: idle.words(idle.numbers(g), r['base']))
        self._sim_slots_changed()

    def simulate(self, find_best):
        self._sim_rescore = None                         # (a pick is scored again only for the wsdist result it was made in)
        if self.sim_set.get() and pld.takes(self.sim_set.get(), checks.job_of(self.sim_file.get() or '')):
            self._sim_pet(find_best, mod=pld)
            return
        if self.sim_set.get() and pup.is_pet_set(self.sim_set.get(), checks.job_of(self.sim_file.get() or '')):
            self._sim_pet(find_best)
            return
        if self.sim_set.get() and job_sets.takes(self.sim_set.get(), checks.job_of(self.sim_file.get() or '')):
            self._sim_pet(find_best, mod=job_sets)
            return
        if self.sim_set.get() and idle.is_idle(self.sim_set.get()):
            self._sim_idle(find_best)
            return
        if not updater.installed():
            self.install_wsdist(ask=True)
            return
        if not self.ws_ready:
            messagebox.showinfo('GearSwap Doctor', 'wsdist is still loading - try again in a moment.')
            return
        name, set_path = self.sim_file.get(), self.sim_set.get()
        if not name or not set_path:
            messagebox.showinfo('GearSwap Doctor', 'Pick a file and a set first.')
            return
        k = magic.kind_of(set_path, checks.job_of(name) or '')
        if k and k[0] in ('nuke', 'blue'):
            self._sim_magic(find_best)
            return
        if k and k[0] in ('bluephys', 'bluebreath'):
            self._sim_points(find_best, k[0])
            return
        path = os.path.join(doctor.GS_DATA, name)
        job, sub, tp, enemy = checks.job_of(name), self.sim_sub.get(), int(self.sim_tp.get()), self.sim_enemy.get()
        target = self._sim_target()
        if find_best and self.sim_remember.get():
            self.set_dt_target(path, set_path, target)
        who = self.who.get()
        metric = self.cfg.get('tp_metric', TP_METRIC_DEFAULT)
        buff_key, buffs = self.sim_buff_choice()
        self.sim_status.config(text='wsdist is working ... (a damage taken target takes longer)' if any(target.values())
                               else 'wsdist is working ...')
        self.progress.config(mode='indeterminate'); self.progress.start(12)

        def work():
            try:
                import wsdist_runner as W
                ld = self.loaded_file(path)
                items = self.items or checks.Items()
                bags = checks.load_bags(who) or {}
                owned_ids = set()
                for b, c in bags.items():
                    if not b.startswith('_') and b in checks.EQUIP_BAGS:
                        owned_ids |= set(c)
                index = W.gear_index()
                gear = doctor.with_weapons(next(s['gear'] for s in ld.sets if s['path'] == set_path), target)
                weapons = [(s['path'], s['gear']) for s in ld.sets if s['path'].startswith('sets.weapons')]
                req = W.dt_requirement(target)
                info = {'buffs': W.buff_text(buff_key, buffs)}
                wsd = None
                names = set_name.FileInfo(ld, index)
                if doctor.is_tp_set(set_path):
                    tw, main_ws = doctor.tp_weapons(ld)
                    plan = doctor.plan_set(names, set_path, gear, job, sub, owned_ids, items, index, buffs, None, tw, main_ws)
                    what = 'tp'
                else:
                    what = doctor.ws_of(set_path, W.ws_list()) or doctor.ws_in(set_path, W.ws_list())
                    if not what:
                        raise ValueError(f"{set_path} isn't a weapon skill wsdist knows")
                    plan = doctor.plan_set(names, set_path, gear, job, sub, owned_ids, items, index, buffs, what, weapons)
                if plan['error']:
                    raise ValueError(plan['error'])
                owned, cur, notes, skill, spec = plan['owned'], plan['cur'], plan['notes'], plan['skill'], plan['spec']
                if what == 'tp':
                    wsd = doctor.tp_ws_damage(ld, job, sub, cur, owned_ids, items, index, tp, enemy, spec)
                if 'main' not in cur:
                    raise ValueError(f'no {skill or "matching"} weapon to test it with')
                now_gear = {W.GS_SLOT[s_]: doctor._gs_name(e, items) for s_, e in cur.items() if e and e.get('Name') != 'Empty'}
                best_gear = None
                if what == 'tp':
                    if find_best:
                        best, dmg, now = W.best_tp_set(job, sub, owned, cur, ws_tp=tp, enemy_name=enemy, metric=metric, req=req, info=info, buffs=spec, ws_damage=wsd,
                                                       path=set_path)
                    else:
                        now, dmg = W.tp_set_value(job, sub, cur, ws_tp=tp, enemy_name=enemy, metric=metric, info=info, buffs=spec, ws_damage=wsd), None
                elif find_best:
                    drop = doctor.obi_drop(ld, job, ws=what)                             # (#19: his file's obi feature)
                    best, dmg, now = W.best_ws_set(job, sub, what, owned, cur, tp=tp, enemy_name=enemy, req=req, info=info, buffs=spec,
                                                   path=set_path, exclude=drop)
                    if info.get('refilled'):                     # ('now' was judged with his best other waist in its place)
                        cur = doctor.refilled_cur(cur, info)
                        now_gear = {W.GS_SLOT[s_]: doctor._gs_name(e, items) for s_, e in cur.items() if e and e.get('Name') != 'Empty'}
                    notes = notes + ([doctor.obi_note(drop, info.get('refilled'))] if drop else [])
                else:
                    now, dmg = W.set_damage(job, sub, what, cur, tp=tp, enemy_name=enemy, info=info, buffs=spec), None
                if what == 'tp' and dmg is not None and doctor.hit_note(info, enemy):
                    notes = notes + [doctor.hit_note(info, enemy)]                     # (#23: accuracy still counts)
                if dmg is not None:
                    best_gear = {W.GS_SLOT[s_]: doctor._gs_name(e, items) for s_, e in best.items() if e and e['Name'] != 'Empty'}
                self._sim_rescore = ({'job': job, 'sub': sub, 'what': what, 'tp': tp, 'enemy': enemy, 'metric': metric, 'spec': spec, 'wsd': wsd,
                                      'best': dict(best), 'owned': owned, 'items': items, 'index': index, 'value': dmg, 'picked': {}}
                                     if dmg is not None else None)
                info['asked'] = req
                self._sim_explain = {'path': path, 'job': job, 'sub': sub, 'what': what, 'tp': tp, 'enemy': enemy, 'spec': spec, 'metric': metric,
                                     'cur': dict(cur), 'best': dict(best) if dmg is not None else None, 'items': items, 'set': set_path,
                                     'wsd': wsd}
                self.after(0, lambda: (self.sim_why_btn.config(state='normal'), self.sim_up_btn.config(state='normal')))
                self._sim_explain['owned'] = owned
                self.after(0, lambda: self._sim_done(path, set_path, what, now, dmg, now_gear, best_gear, notes, tp, enemy, info, metric))
            except Exception as e:
                self.after(0, lambda e=e: self._sim_failed(e))
        threading.Thread(target=work, daemon=True).start()

    # His plan 2026-11-13 (E4): "damage and survival in one answer" - the best set at no limit / 30 / 40 / 50 % damage taken, as choices.
    def sim_choices(self):
        name, set_path = self.sim_file.get(), self.sim_set.get()
        job = checks.job_of(name or '') or ''
        if not name or not set_path:
            messagebox.showinfo('GearSwap Doctor', 'Pick a file and a set first.')
            return
        k = magic.kind_of(set_path, job)
        if (pld.takes(set_path, job) or pup.is_pet_set(set_path, job) or job_sets.takes(set_path, job) or idle.is_idle(set_path) or k):
            messagebox.showinfo('GearSwap Doctor', 'This is for weapon skill and TP sets: the sets where damage and damage taken pull against each other.')
            return
        if not updater.installed():
            self.install_wsdist(ask=True)
            return
        if not self.ws_ready:
            messagebox.showinfo('GearSwap Doctor', 'wsdist is still loading - try again in a moment.')
            return
        path = os.path.join(doctor.GS_DATA, name)
        sub, tp, enemy = self.sim_sub.get(), int(self.sim_tp.get()), self.sim_enemy.get()
        target = {k_: v for k_, v in self._sim_target().items() if k_ in ('main', 'sub')}       # (his weapons, not his damage taken numbers)
        who = self.who.get()
        metric = self.cfg.get('tp_metric', TP_METRIC_DEFAULT)
        buff_key, buffs = self.sim_buff_choice()
        self.sim_status.config(text='wsdist is working: four builds ...')
        self.progress.config(mode='indeterminate'); self.progress.start(12)

        def work():
            try:
                import wsdist_runner as W
                ld = self.loaded_file(path)
                items = self.items or checks.Items()
                bags = checks.load_bags(who) or {}
                owned_ids = set()
                for b, c in bags.items():
                    if not b.startswith('_') and b in checks.EQUIP_BAGS:
                        owned_ids |= set(c)
                index = W.gear_index()
                gear = doctor.with_weapons(next(s['gear'] for s in ld.sets if s['path'] == set_path), target)
                weapons = [(s['path'], s['gear']) for s in ld.sets if s['path'].startswith('sets.weapons')]
                names = set_name.FileInfo(ld, index)
                wsd = None
                if doctor.is_tp_set(set_path):
                    tw, main_ws = doctor.tp_weapons(ld)
                    plan = doctor.plan_set(names, set_path, gear, job, sub, owned_ids, items, index, buffs, None, tw, main_ws)
                    what = 'tp'
                else:
                    what = doctor.ws_of(set_path, W.ws_list()) or doctor.ws_in(set_path, W.ws_list())
                    if not what:
                        raise ValueError(f"{set_path} isn't a weapon skill wsdist knows")
                    plan = doctor.plan_set(names, set_path, gear, job, sub, owned_ids, items, index, buffs, what, weapons)
                if plan['error']:
                    raise ValueError(plan['error'])
                owned, cur, notes, skill, spec = plan['owned'], plan['cur'], plan['notes'], plan['skill'], plan['spec']
                if what == 'tp':
                    wsd = doctor.tp_ws_damage(ld, job, sub, cur, owned_ids, items, index, tp, enemy, spec)
                if 'main' not in cur:
                    raise ValueError(f'no {skill or "matching"} weapon to test it with')
                rows = doctor.dt_choices(job, sub, what, owned, cur, tp, enemy, metric, spec, wsd,
                                         progress=lambda m: self.after(0, lambda: self.sim_status.config(text=m + ' ...')))
                now_gear = {W.GS_SLOT[s_]: doctor._gs_name(e, items) for s_, e in cur.items() if e and e.get('Name') != 'Empty'}
                for r_ in rows:
                    r_['gear'] = {W.GS_SLOT[s_]: doctor._gs_name(e, items) for s_, e in r_['best'].items() if e and e['Name'] != 'Empty'}
                info = {'buffs': W.buff_text(buff_key, buffs)}
                self.after(0, lambda: self._sim_choices_done(path, set_path, what, rows, now_gear, notes, tp, enemy, info, metric))
            except Exception as e:
                self.after(0, lambda e=e: self._sim_failed(e))
        threading.Thread(target=work, daemon=True).start()

    # XIGEAR_COMPARISON.md Phase 2 (2026-12-09): show the math - what xi-gear.com's "Why" panel does, from wsdist's own numbers.
    def sim_why(self):
        ex = getattr(self, '_sim_explain', None)
        if not ex:
            messagebox.showinfo('GearSwap Doctor', 'Check a set first (Check this set / Find the best set).')
            return
        self.sim_status.config(text='Working out the math ...')

        def work():
            try:
                lines = self._why_lines(ex)
            except Exception as e:
                lines = [f'Could not work it out: {e}']
            self.after(0, lambda: self._why_show(ex, lines))
        threading.Thread(target=work, daemon=True).start()

    def _why_lines(self, ex):
        import explain
        import wsdist_runner as W
        job, sub, what, tp, enemy, spec = ex['job'], ex['sub'], ex['what'], ex['tp'], ex['enemy'], ex['spec']
        out = []
        sets = [('Your set', ex['cur'])] + ([('Best set', ex['best'])] if ex.get('best') else [])
        for title, gear in sets:
            out.append(f'=== {title} ===')
            if what != 'tp':
                why = explain.why_ws(job, sub, what, gear, tp, enemy, spec)
                for n, v, words in why['steps']:
                    out.append(f'  {n:<20} {v:<34} {words}')
                out.append(f'  {"Average damage":<20} {why["damage"]:,.0f}')
            dw = explain.dual_wield(job, sub, gear, spec)
            if dw:
                out.append('  ' + explain.dual_wield_text(*dw))
            try:                                    # (#23: is the set accuracy-bound against this monster?)
                import gsd_enemies
                out.append('  Main hand ' + W.hit_words(W.set_hit(job, sub, gear, enemy, buffs=spec), enemy in gsd_enemies.CONTENT))
                if what == 'tp' and gsd_enemies.acc_floor(enemy):
                    out.append(f'  {enemy}: TP sets keep at least {gsd_enemies.acc_floor(enemy):,} accuracy (an estimate - Settings)')
            except Exception:
                pass
            if what == 'tp':
                try:
                    import rema
                    ws = rema.linked_ws((gear.get('main') or {}).get('Name'))
                except Exception:
                    ws = None
                ws = ws if ws in W.ws_list() else None
                wsd = ex.get('wsd')                # (his weapon skill set for this weapon, from his file - math audit #22)
                if getattr(wsd, 'gear', None) and getattr(wsd, 'ws', None):
                    ws_gear = dict(wsd.gear, main=gear.get('main') or wsd.gear.get('main'), sub=gear.get('sub') or wsd.gear.get('sub'))
                    out.append(f'  With {wsd.ws} (your set for it) used at {tp} TP: '
                               + explain.tp_plan(job, sub, gear, ws_gear, wsd.ws, tp, enemy, spec)['words'])
                elif ws:
                    out.append(f'  With {ws} at {tp} TP (no set for it in your file: this set on): '
                               + explain.tp_plan(job, sub, gear, gear, ws, tp, enemy, spec)['words'])
                else:
                    plan = explain.tp_plan(job, sub, gear, gear, 'Savage Blade', tp, enemy, spec) if 'Savage Blade' in W.ws_list() else None
                    if plan and plan['tp_per_round'] > 0:
                        out.append(f"  {plan['tp_per_round']:.0f} TP a round: about {tp / plan['tp_per_round']:.1f} rounds from 0 to {tp} TP")
            if gear is ex['cur']:
                his_blu = ''
                if job.upper() == 'BLU':
                    import blu_traits
                    his_blu = blu_traits.summary()
                    his_blu = his_blu or blu_traits.NOT_READ_NOTE         # (#25: one wording, with the fix)
                out.append('  ' + his_blu)
                out.append(f'  Master level used: {checks.ml_for(job)}')
                import merits
                out.append('  ' + merits.words(job))
                if (job or '').upper() == 'DRG':
                    import fight_extras
                    out.append('  ' + fight_extras.wyvern_words())
        if ex.get('best'):
            if what == 'tp':
                metric = ex['metric']
                sign = -1 if metric == 'time' else 1

                def val(g):
                    return sign * W.tp_set_value(job, sub, g, ws_tp=tp, enemy_name=enemy, metric=metric, buffs=spec)
                unit = ' s' if metric == 'time' else ''
            else:
                val = explain.ws_value(job, sub, what, tp, enemy, spec)
                sign, unit = 1, ''
            steps = explain.swap_steps(val, ex['cur'], ex['best'])
            if steps:
                out.append('=== Swaps, biggest first (each adds on top of the ones above) ===')
                for slot, old, new, gain, total in steps:
                    out.append(f'  {W.GS_SLOT.get(slot, slot):<6} {old} -> {new}   {sign * gain:+,.2f}{unit}  -> {sign * total:,.2f}{unit}'
                               if unit else f'  {W.GS_SLOT.get(slot, slot):<6} {old} -> {new}   {gain:+,.0f}  -> {total:,.0f}')
        return [x for x in out if x.strip()]

    # XIGEAR_COMPARISON.md Phase 3.1 / 3.2 / 3.5 (2026-12-09): the best single piece per slot, the rank where a ranked one starts to pay,
    # and what each next rank of his ranked pieces adds.
    def sim_upgrades(self):
        ex = getattr(self, '_sim_explain', None)
        if not ex:
            messagebox.showinfo('GearSwap Doctor', 'Check a set first (Check this set / Find the best set).')
            return
        self.progress.config(mode='indeterminate'); self.progress.start(12)
        self.sim_status.config(text='Trying every piece in every slot ...')

        def work():
            try:
                res = self._upgrade_rows(ex, lambda m: self.after(0, lambda: self.sim_status.config(text='Trying every piece: ' + m)))
            except Exception as e:
                res = e
            self.after(0, lambda: self._upgrades_show(ex, res))
        threading.Thread(target=work, daemon=True).start()

    def _upgrade_rows(self, ex, progress=None):
        """(rows, rank plan lines, base set word) for the upgrade window - no window needed (tests call it)."""
        import upgrades
        job, sub, what, tp, enemy, spec = ex['job'], ex['sub'], ex['what'], ex['tp'], ex['enemy'], ex['spec']
        items = ex.get('items') or self.items or checks.Items()
        gear = ex['cur']                    # (his set as it is in the file: what Put in my GearSwap changes)
        val = upgrades.tp_value(job, sub, tp, enemy, spec) if what == 'tp' else upgrades.ws_value(job, sub, what, tp, enemy, spec)
        cands = upgrades.candidates(job, items)
        best = upgrades.best_per_slot(val, gear, cands, ex.get('owned') or {}, items, job, progress)
        rows = []
        for slot in upgrades.ARMOR_SLOTS:
            b = best.get(slot)
            if not b:
                continue
            e = b['entry']
            cross = ''
            if 'Rank' in e:
                x = upgrades.crossover(val, gear, slot, e['Name'], upgrades.path_of(e))
                cross = x['words'] if x else ''
            rows.append({'slot': slot, 'entry': e, 'pct': b['pct'], 'tag': b['tag'], 'words': b['words'], 'cross': cross})
        plan = upgrades.rank_plan_lines(upgrades.rank_plan(val, gear))
        return rows, plan, 'your set'

    def _upgrades_show(self, ex, res):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.sim_status.config(text='')
        if isinstance(res, Exception):
            messagebox.showerror('GearSwap Doctor', f'Could not work out the upgrades: {res}')
            return
        rows, plan, base = res
        import wsdist_runner as W
        w = tk.Toplevel(self)
        w.title('Best upgrade per slot - ' + ex.get('set', ''))
        w.geometry('1100x520')
        w.transient(self)
        ttk.Label(w, text=f'Each line: the one piece that helps {base} most in that slot, with the rest of the set as it is '
                          f"({'seconds to a weapon skill' if ex['what'] == 'tp' else ex['what']}, {ex['enemy']}).",
                  wraplength=1060).pack(anchor='w', padx=10, pady=(10, 4))
        cols = ('slot', 'piece', 'gain', 'tag', 'where')
        tv = ttk.Treeview(w, columns=cols, show='headings', height=12)
        for c, label, width in (('slot', 'Slot', 60), ('piece', 'Piece', 230), ('gain', 'Better by', 80), ('tag', '', 80), ('where', 'Where / rank', 620)):
            tv.heading(c, text=label)
            tv.column(c, width=width, anchor='w')
        for i, r_ in enumerate(rows):
            tv.insert('', 'end', iid=str(i), values=(W.GS_SLOT.get(r_['slot'], r_['slot']), r_['entry'].get('Name2', r_['entry']['Name']),
                                                    f"{r_['pct']:+.1f}%", r_['tag'], r_['cross'] or r_['words']))
        tv.pack(fill='both', expand=True, padx=10)
        if not rows:
            ttk.Label(w, text='Nothing in the game beats this set slot by slot.').pack(anchor='w', padx=10)
        if plan:
            ttk.Label(w, text='Your ranked pieces - what each next rank adds:\n' + '\n'.join(plan), justify='left').pack(anchor='w', padx=10, pady=6)
        bf = ttk.Frame(w)
        bf.pack(fill='x', padx=10, pady=(4, 10))

        def try_it():
            sel = tv.selection()
            if sel:
                r_ = rows[int(sel[0])]
                self._try_upgrade(r_['slot'], r_['entry'])
        tb = ttk.Button(bf, text='Try in set', command=try_it, state='normal' if getattr(self, '_sim_rescore', None) else 'disabled')
        tb.pack(side='left')
        ToolTip(tb, 'Puts the picked line in the best set (right) and scores it: "With your picks". Needs Find the best set first.')

        def put_it():
            sel = tv.selection()
            if sel:
                self._put_upgrade(ex, rows[int(sel[0])], w)
        pb = ttk.Button(bf, text='Put in my GearSwap', command=put_it)
        pb.pack(side='left', padx=(8, 0))
        ToolTip(pb, 'Writes the picked piece into this set in your GearSwap file (that slot only). A backup is made first, and nothing is '
                    'written if the file would stop loading. In game: //gs reload.')
        ttk.Button(bf, text='Close', command=w.destroy).pack(side='right')
        return w

    def _put_upgrade(self, ex, row, win=None):
        """Phase 4.1: one upgrade straight into his file (fixer's slots edit through _apply: backup, refused if the file breaks)."""
        import wsdist_runner as W
        path, set_path = ex.get('path'), ex.get('set')
        if not path or not set_path:
            messagebox.showinfo('GearSwap Doctor', 'Check the set again first.')
            return False
        gs = W.GS_SLOT.get(row['slot'], row['slot'])
        name = doctor._gs_name(row['entry'], ex.get('items') or self.items or checks.Items())
        now = (ex.get('cur') or {}).get(row['slot']) or {}
        if now.get('Name') == row['entry']['Name']:      # (the file names the piece, not its rank or path: writing it changes nothing)
            what_ = ('rank it up' if row['tag'] == 'Rank-up' else 'get that copy')
            messagebox.showinfo('GearSwap Doctor', f"{name} is already in {gs} of {set_path}. The file names the piece, not its rank or path, "
                                                   f"so there's nothing to write: {what_} ({row['words']}) and the set gets the gain.", parent=win or self)
            return False
        if row['tag'] in ('New', 'Buy') and not messagebox.askyesno(
                'GearSwap Doctor', f"You don't have {name} yet ({row['words'] or row['tag']}).\n\nPut it in the set anyway? GearSwap skips it "
                                   "until you get it.", parent=win or self):
            return False
        return self._apply({path: [('slots', set_path, {gs: doctor.gs_item(row['entry'], ex.get('items') or self.items or checks.Items())})]})

    def _try_upgrade(self, ws_slot, entry):
        ctx = getattr(self, '_sim_rescore', None)
        if not ctx or ctx.get('kind') == 'cands':
            messagebox.showinfo('GearSwap Doctor', 'Use Find the best set first: the piece is tried in its best set.')
            return
        import wsdist_runner as W
        gs = W.GS_SLOT.get(ws_slot, ws_slot)
        ctx['picked'][ws_slot] = entry
        now_gear, best_gear = getattr(self, '_sim_view', ({}, {}))
        best_gear = dict(best_gear)
        best_gear[gs] = doctor._gs_name(entry, ctx['items'])
        self._sim_view = (now_gear, best_gear)
        self.sim_grid_best.show(best_gear, {gs: '#cfe3ff'}, keep_picks=True)
        # (Phase 4.1: what he tries goes in with "Put it in this set" - fixer's slots edit, a backup first, undone if the file doesn't load)
        last = getattr(self, '_sim_last', None)
        if last:
            path, set_path = last
            changes = dict(self.sim_best[2]) if self.sim_best else {}
            if now_gear.get(gs) != best_gear[gs]:
                changes[gs] = best_gear[gs]
            self.sim_best = (path, set_path, changes) if changes else self.sim_best
            self.sim_best_gear = dict(getattr(self, 'sim_best_gear', None) or {}, **{gs: best_gear[gs]})
            self.sim_apply_btn.config(state='normal' if self.sim_best else 'disabled')
        self._sim_rescore_run()

    def _why_show(self, ex, lines):
        self.sim_status.config(text='')
        w = tk.Toplevel(self)
        w.title('Why? - ' + ex.get('set', ''))
        w.geometry('980x560')
        w.transient(self)
        txt = tk.Text(w, wrap='none', font=('Consolas', 10))
        sb = ttk.Scrollbar(w, command=txt.yview)
        txt.config(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        txt.pack(fill='both', expand=True, padx=(10, 0), pady=10)
        txt.insert('end', '\n'.join(lines))
        txt.config(state='disabled')
        bf = ttk.Frame(w)
        bf.pack(fill='x', padx=10, pady=(0, 10))
        if ex.get('best'):
            pb = ttk.Button(bf, text='Put in my GearSwap', command=lambda: self.sim_apply() if self.sim_best else
                            messagebox.showinfo('GearSwap Doctor', 'The best set is the same as yours: nothing to put in.', parent=w))
            pb.pack(side='left')
            ToolTip(pb, 'The same as "Put it in this set": the best set\'s ticked slots go into your file. Backup first; nothing is written '
                        'if the file would stop loading.')
        ttk.Button(bf, text='Close', command=w.destroy).pack(side='right')
        return w

    def _sim_choices_done(self, path, set_path, what, rows, now_gear, notes, tp, enemy, info, metric):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.sim_status.config(text='Pick the trade you want in the window.')
        w = tk.Toplevel(self)
        w.title('Damage or safety? - ' + set_path)
        w.geometry('760x300')
        w.transient(self)
        ttk.Label(w, text=f"{set_path}: the best set from your gear at each level of damage taken ({'time to a weapon skill' if what == 'tp' else what}, "
                          f"{enemy}, {info.get('buffs', '')}). Pick one to see it; nothing changes in the file until you put it in.",
                  wraplength=730, justify='left').pack(anchor='w', padx=10, pady=(10, 6))
        self._sim_choice_rows = rows
        for r_ in rows:
            fr = ttk.Frame(w)
            fr.pack(fill='x', padx=10, pady=2)
            ttk.Button(fr, text='Show this one', command=lambda r_=r_: self._sim_choice_pick(w, path, set_path, what, r_, now_gear, notes, tp, enemy, info, metric)
                       ).pack(side='left')
            ttk.Label(fr, text=doctor.dt_choice_words(r_, what, metric), foreground='#333' if r_['met'] else '#b36b00').pack(side='left', padx=8)
        ttk.Button(w, text='Close', command=w.destroy).pack(anchor='e', padx=10, pady=10)
        return w

    def _sim_choice_pick(self, w, path, set_path, what, r_, now_gear, notes, tp, enemy, info, metric):
        """One choice shown in the tab as a normal result (its damage taken goes in the boxes, so "Put it in this set" and a later build agree)."""
        for k_, v in self.sim_dt.items():
            if k_ in ('dt', 'pdt', 'mdt'):
                try:
                    v.set(r_['dt'] if k_ == 'dt' else 0)
                except Exception:
                    pass
        info2 = dict(info, now=r_.get('dt_now'), best=(-r_['has'][0], -r_['has'][1]), asked=(-float(r_['dt']), -float(r_['dt'])) if r_['dt'] else None)
        try:
            w.destroy()
        except Exception:
            pass
        self._sim_done(path, set_path, what, r_['now'], r_['value'], now_gear, r_['gear'], notes, tp, enemy, info2, metric)

    def _sim_magic(self, find_best, wait=False):
        """A nuke set - black, scholar or blue magic: wsdist's spell maths (magic.py). A mage's weapons may change too."""
        name, set_path = self.sim_file.get(), self.sim_set.get()
        path = os.path.join(doctor.GS_DATA, name)
        job, sub, enemy = checks.job_of(name), self.sim_sub.get(), self.sim_enemy.get()
        target = self._sim_target()
        if find_best and self.sim_remember.get():
            self.set_dt_target(path, set_path, target)
        who = self.who.get()
        buff_key, buffs = self.sim_buff_choice()
        spell, opts = target.get('spell'), target.get('magic') or {}
        self.sim_status.config(text='wsdist is working ...')
        self.progress.config(mode='indeterminate'); self.progress.start(12)

        def work():
            try:
                import wsdist_runner as W
                ld = self.loaded_file(path)
                items = self.items or checks.Items()
                bags = checks.load_bags(who) or {}
                owned_ids = set()
                for b, c in bags.items():
                    if not b.startswith('_') and b in checks.EQUIP_BAGS:
                        owned_ids |= set(c)
                index = W.gear_index()
                worn, under = magic.merged_gear(ld, set_path, job)
                weapons = [(s['path'], s['gear']) for s in ld.sets if s['path'].startswith('sets.weapons')]
                free = magic.free_weapons(job) and not (target.get('main') or target.get('sub'))
                owned, cur, notes = magic.plan(job, sub, doctor.with_weapons(worn, target), weapons, owned_ids, items, index, free=free)
                if under:
                    notes = notes + [f'judged as worn: on top of {under}']
                req = W.dt_requirement(target)
                info = {'buffs': W.buff_text(buff_key, buffs), 'magic': magic.words(spell, opts)}
                now_gear = {W.GS_SLOT[s_]: doctor._gs_name(e, items) for s_, e in cur.items() if e and e.get('Name') != 'Empty'}
                best_gear = None
                if find_best:
                    best, dmg, now = magic.best_set(job, sub, spell, owned, cur, enemy_name=enemy, req=req, info=info, buffs=buffs, opts=opts,
                                                    path=set_path, exclude=doctor.obi_drop(ld, job, spell=spell))
                    if info.get('refilled'):                     # (#19: 'now' was judged with his best other waist in its place)
                        cur = doctor.refilled_cur(cur, info)
                        now_gear = {W.GS_SLOT[s_]: doctor._gs_name(e, items) for s_, e in cur.items() if e and e.get('Name') != 'Empty'}
                    best_gear = {W.GS_SLOT[s_]: doctor._gs_name(e, items) for s_, e in best.items() if e and e['Name'] != 'Empty'}
                    if best_gear.get('body') in magic.HOODED:
                        info['hood'] = True
                        info['head_in_set'] = magic.head_in(worn)
                else:
                    now, dmg = magic.value(job, sub, spell, cur, enemy_name=enemy, buffs=buffs, opts=opts, info=info), None
                notes = notes + doctor.magic_notes(info, enemy, best if dmg is not None else cur, cur, job != 'BLU')   # (#9 / #19)
                info['asked'] = req
                info['free'] = free
                done = lambda: self._sim_done(path, set_path, spell, now, dmg, now_gear, best_gear, notes, 0, enemy, info, 'damage')  # noqa: E731
            except Exception as e:
                done = lambda e=e: self._sim_failed(e)  # noqa: E731
            done() if wait else self.after(0, done)
        if wait:
            work()
        else:
            threading.Thread(target=work, daemon=True).start()

    def _sim_points(self, find_best, kind):
        """A physical or breath blue magic set: wsdist has neither, so points (gs_create.POINTS: STR / DEX / accuracy / attack, or HP)."""
        name, set_path = self.sim_file.get(), self.sim_set.get()
        path = os.path.join(doctor.GS_DATA, name)
        job, sub = checks.job_of(name), self.sim_sub.get()
        target = self._sim_target()
        need = {k: target[k] for k in ('dt', 'pdt', 'mdt') if target.get(k)}

        def work():
            try:
                ld = self.loaded_file(path)
                gear = next(s['gear'] for s in ld.sets if s['path'] == set_path)
                cands, counts = self._heal_cands(job)
                self._sim_cands = cands                   # (the dropdowns score a pick from these)
                its = self.items or checks.Items()
                cur = healing.set_to_gear(gear, its, self._heal_data, cands=cands)
                pool = [c for c in cands if any(c['stats'].get(k) for k in gs_create.POINTS[kind])]
                if find_best:
                    best, val, now = healing.build('points', pool, cur, {}, job, sub, spell=kind, need=need, keep_weapons=True, counts=counts)
                else:
                    best, val, now = cur, None, healing.evaluate('points', cur, {}, kind)[0]
                self.after(0, lambda: self._sim_points_done(path, set_path, kind, cur, best, val, now))
            except Exception as e:
                self.after(0, lambda e=e: self._sim_failed(e))
        self.sim_status.config(text='Working it out from your gear ...')
        self.progress.config(mode='indeterminate'); self.progress.start(12)
        threading.Thread(target=work, daemon=True).start()

    def _sim_points_done(self, path, set_path, kind, cur, best, val, now):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        what = {'bluephys': 'Physical blue magic', 'bluebreath': 'Breath blue magic'}[kind]
        how = {'bluephys': 'STR first, then DEX, accuracy and attack (wsdist has no physical blue magic: points, not damage)',
               'bluebreath': 'HP: breath damage is a share of your HP (wsdist has no breath maths: points)'}[kind]
        names = lambda g: {s: c['name'] for s, c in g.items() if c}  # noqa: E731
        self._sim_last = (path, set_path)
        self.sim_status.config(text=f'{what}: judged by {how}.')
        if val is None:
            self.sim_result.config(text=f'Your set = {now:,.0f} points')
            self.sim_grid_now.show(names(cur))
            self.sim_grid_best.show({})
            self.sim_best = None
            self.sim_apply_btn.config(state='disabled')
            self.sim_new_btn.config(state='disabled')
            return
        ch = healing.changes(cur, best, True)
        self.sim_result.config(text=f'Your set = {now:,.0f} points    Best = {val:,.0f} points' + ('' if ch else '\nYour set is already the best your gear can do for this.'))
        self.sim_grid_now.show(names(cur), {s: '#fbe3c4' for s in ch})
        self.sim_grid_best.show(names(best), {s: '#c8efc0' for s in ch})
        self.sim_best = (path, set_path, ch) if ch else None
        self.sim_best_gear = {s: healing.gs_name(c) for s, c in best.items() if c and s not in ('main', 'sub')}
        self.sim_apply_btn.config(state='normal' if self.sim_best else 'disabled')
        self.sim_new_btn.config(state='normal' if self.sim_best_gear else 'disabled')
        self._sim_view = (names(cur), names(best))
        self._sim_offer_cands(path, names(cur), best, ('main', 'sub', 'range'),
                              lambda g: f"{healing.evaluate('points', g, {}, kind)[0]:,.0f} points (best {val:,.0f})")
        self._sim_slots_changed()

    def _sim_done(self, path, set_path, what, now, dmg, now_gear, best_gear, notes, tp, enemy, info=None, metric='time'):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        info = info or {}
        tpset = what == 'tp'
        label = (f'TP set, weapon skill at {tp} TP' if tpset else info['magic'] if info.get('magic') else f'{what} at {tp} TP') + f' on {enemy}'
        if info.get('buffs'):
            label += ', ' + info['buffs']
        metric = info.get('metric', metric)
        notes = list(notes) + doctor._am_notes(info)
        import gsd_enemies
        if gsd_enemies.note(enemy):
            notes.append(gsd_enemies.note(enemy))
        self.sim_status.config(text=label + (('   (' + '; '.join(notes) + ')') if notes else ''))
        # every slot filled (his request 2026-11-07): what the set wears that wsdist doesn't know stays in both sets
        kept = {s_: n for s_, n in self._set_names(path, set_path).items() if s_ not in now_gear}
        now_gear = dict(now_gear, **kept)
        if best_gear is not None:
            best_gear = dict(best_gear)
            for s_, n in kept.items():
                best_gear.setdefault(s_, n)
        self._sim_tips = {s_: '(kept: not in wsdist)' for s_ in kept}
        self._sim_tips_best = {}
        away = self.away_words([best_gear], 20) if best_gear else ''
        unit = {'time': ' s to a WS', 'dps': ' damage a second'}.get(metric, ' per round') if tpset else ''

        def fmt(v):
            return f'{v:>7.2f}{unit}' if tpset else f'{v:>8.0f}'

        def dts(t):
            return f'physical {t[0]:.0f}%  magic {t[1]:.0f}%' if t else '?'
        if dmg is None:
            self.sim_result.config(text='\n'.join([('Your set = ' + fmt(now) if tpset else f'Average damage = {now:>8.0f}'), 'Damage taken: ' + dts(info.get('now'))]
                                                  + ([] if info.get('magic') else self._real_lines(what, tpset, tp, enemy, now, now_gear))))
            self.sim_grid_now.show(now_gear, None, self._sim_tips)
            self.sim_grid_best.show({})
            self.sim_best = None
            self.sim_apply_btn.config(state='disabled')
            self.sim_new_btn.config(state='disabled')
            return
        if tpset and metric == 'time':
            gain = (now - dmg) / now * 100 if now else 0
        else:
            gain = (dmg - now) / now * 100 if now else 0
        lines = [f'Your set = {fmt(now)}    Best = {fmt(dmg)}    {gain:+.1f}%' + (' faster' if tpset and metric == 'time' else ''),
                 f"Damage taken:  your set {dts(info.get('now'))}   ->   best {dts(info.get('best'))}"]
        if away:
            lines.append(away)
        req = info.get('asked')
        if req:
            b = info.get('best') or (0, 0)
            if b[0] <= req[0] + 0.01 and b[1] <= req[1] + 0.01:
                lines.append(f'✔ It has the damage taken you asked for (physical {req[0]:.0f}%, magic {req[1]:.0f}%).')
            else:
                lines.append(f'⚠ Your gear can\'t reach physical {req[0]:.0f}% / magic {req[1]:.0f}% here - this is the '
                             'closest wsdist found.')
        for k_, d_ in (info.get('keep') or {}).items():       # (Subtle Blow / Accuracy / Treasure Hunter it had to keep - 2026-12-09)
            mark = '✔' if d_.get('best', 0) >= d_['asked'] else '⚠'
            lines.append(f"{mark} {k_}: your set {d_['now']:.0f} -> best {d_.get('best', 0):.0f} (asked {d_['asked']}"
                         + ('' if d_['floor'] >= d_['asked'] else f", your gear reaches {d_['floor']:.0f}") + ')')
        lines += [] if info.get('magic') else self._real_lines(what, tpset, tp, enemy, now, now_gear)
        self.sim_result.config(text='\n'.join(lines))
        keep_w = ('main', 'sub', 'range') if not info.get('free') else ('range',)
        changes = {s_: n for s_, n in best_gear.items() if s_ not in keep_w and now_gear.get(s_) != n}
        if info.get('hood') and (now_gear.get('head') or info.get('head_in_set')):
            changes['head'] = 'empty'                        # (a hooded cloak: the set's head has to go)
        for p1, p2 in (('ear1', 'ear2'), ('ring1', 'ring2')):          # only swapped sides: not a change
            if sorted(filter(None, [now_gear.get(p1), now_gear.get(p2)])) == sorted(filter(None, [best_gear.get(p1), best_gear.get(p2)])):
                changes.pop(p1, None)
                changes.pop(p2, None)
        self.sim_grid_now.show(now_gear, {s_: '#fbe3c4' for s_ in changes})
        self.sim_grid_best.show(best_gear, {s_: '#c8efc0' for s_ in changes})
        self.sim_best = (path, set_path, changes) if changes and (gain > 0 or req) else None
        self.sim_best_gear = {s_: n for s_, n in best_gear.items() if s_ not in keep_w}
        self.sim_apply_btn.config(state='normal' if self.sim_best else 'disabled')
        self.sim_new_btn.config(state='normal')
        self._sim_view = (now_gear, best_gear)
        self._sim_last = (path, set_path)
        self._sim_offer(path, now_gear, best_gear, kept, keep_w)
        self._sim_slots_changed()

    def _set_names(self, path, set_path):
        """{grid slot: item name} the set itself names (empty / none left out)."""
        try:
            gear = next(s['gear'] for s in self.loaded_file(path).sets if s['path'] == set_path)
        except Exception:
            return {}
        out = {}
        for key, g in gear.items():
            slot = gs_loader.SLOTS.get(key.lower())
            name = (g.get('name') if isinstance(g, dict) else g) or ''
            if slot and name.lower() not in checks.SKIP_NAMES:
                out[slot] = name
        return out

    def slot_choices(self, slot, job):
        """What he owns (inventory / wardrobes) that this job can wear in a slot: the ones his files for the job use there
        most first, then the highest item level. Names, at most 30."""
        p = os.path.join(doctor.DATA, f'bags_{self.who.get()}.json')
        try:
            snap = json.load(open(p, encoding='utf-8'))
        except (OSError, ValueError):
            return []
        items = self.items or checks.Items()
        bits = checks.SLOT_BITS.get(slot, [])
        owned = [it for it in features.owned_items(items, doctor.snap_bags(snap), job)
                 if any(it['slots'] & (1 << b) for b in bits)]
        same = {'ear1': ('ear1', 'ear2'), 'ear2': ('ear1', 'ear2'),
                'ring1': ('ring1', 'ring2'), 'ring2': ('ring1', 'ring2')}.get(slot, (slot,))
        used = {}
        for f in doctor.files_for(self.who.get()):
            if checks.job_of(f) != job:
                continue
            try:
                sets = self.loaded_file(f).sets
            except Exception:
                continue
            for st in sets:
                for key, g in st['gear'].items():
                    if gs_loader.SLOTS.get(key.lower()) in same:
                        n = ((g.get('name') if isinstance(g, dict) else g) or '').lower()
                        used[n] = used.get(n, 0) + 1
        ilvl = getattr(self, '_ilvl', None)
        if ilvl is None:
            ilvl = self._ilvl = {it['id']: it.get('ilvl', 0) for it in progression.items()}

        def uses(it):
            return used.get(it['en'].lower(), 0) + (used.get(it['enl'].lower(), 0) if it['enl'].lower() != it['en'].lower() else 0)
        owned.sort(key=lambda it: (-uses(it), -ilvl.get(it['id'], 0), -it.get('level', 0), it['en']))
        return [it['en'] for it in owned][:30]

    def _sim_offer(self, path, now_gear, best_gear, kept, keep_w):
        """A dropdown in every slot of the best set but the weapons (his request 2026-11-21: "always have the option of the dropdown to select gear,
        just like the ammo"): his own gear to pick from, wsdist's pick shown first. A pick is scored again (_sim_picked)."""
        if best_gear is None:
            return
        job = checks.job_of(os.path.basename(path)) or ''
        for row in GRID:
            for slot in row:
                if slot in keep_w or slot == 'range':
                    continue
                choices = self.slot_choices(slot, job)
                cur = best_gear.get(slot, '')
                if cur and cur not in choices:
                    choices = [cur] + choices
                if not choices:
                    self._sim_tips_best[slot] = '(nothing you own fits)'
                    continue
                self.sim_grid_best.pick(slot, ([] if cur else [PICK_ONE]) + choices, cur or PICK_ONE, self._sim_picked)

    def _sim_offer_cands(self, path, now_gear, best, keep_w, line):
        """The dropdowns for an idle / defense / pet / job / points result too (his request 2026-11-23: "why didnt i get dropdown boxes"). A pick is
        judged again the same way: line(gear) is the words for the set with it."""
        names = {s: c['name'] for s, c in best.items() if c}
        self._sim_tips_best = {}
        self._sim_rescore = {'kind': 'cands', 'best': dict(best), 'picked': {}, 'cands': getattr(self, '_sim_cands', None) or [], 'line': line}
        self._sim_offer(path, now_gear, names, {}, keep_w)

    def sim_paste(self):
        """A box to paste a set into (a player's ask 2026-12-07: "a text paste box where I can just copy and paste a gear set I previously have
        ... or let it import a set that's being exported from the game, like //gs export"): its items go in the best set's dropdowns."""
        w = tk.Toplevel(self)
        w.title('GearSwap Doctor - paste a set')
        w.transient(self)
        ttk.Label(w, text='Paste a set from your GearSwap file (sets.engaged = { head="...", ... }), or load the file //gs export made in game.\n'
                          'Its gear goes in the dropdowns of "Best from your gear" and the set is scored again. The weapons stay as picked at the top.',
                  justify='left').pack(anchor='w', padx=8, pady=(8, 4))
        txt = tk.Text(w, width=90, height=18, font=('Courier New', 9))
        txt.pack(fill='both', expand=True, padx=8)
        note = ttk.Label(w, text='', foreground='#b36b00', wraplength=640, justify='left')
        note.pack(anchor='w', padx=8, pady=4)
        bar = ttk.Frame(w)
        bar.pack(fill='x', padx=8, pady=(0, 8))

        def last_export():
            f = set_paste.latest_export(doctor.GS_DATA, self.who.get())
            if not f:
                note.config(text='No //gs export file yet. In game, put the set on and type //gs export, then press this again.')
                return
            try:
                with open(f, encoding='utf-8', errors='replace') as fh:
                    data = fh.read()
            except OSError as e:
                note.config(text=f'Could not read {f}: {e}')
                return
            txt.delete('1.0', 'end')
            txt.insert('1.0', data)
            note.config(text=f'Loaded {os.path.basename(f)}.')

        def use():
            msg = self._sim_paste_apply(txt.get('1.0', 'end'))
            note.config(text=msg)
            if msg.startswith('Done'):
                w.after(1500, w.destroy)

        ttk.Button(bar, text='Put it in the dropdowns', style='Big.TButton', command=use).pack(side='left')
        b = ttk.Button(bar, text='Load my last //gs export', command=last_export)
        b.pack(side='left', padx=8)
        ToolTip(b, 'The newest file in GearSwap\\data\\export for this character (made in game by //gs export: the gear you have on).')
        ttk.Button(bar, text='Close', command=w.destroy).pack(side='right')
        txt.focus_set()

    def _sim_paste_name(self, name, cb):
        """The pasted name as the dropdown writes it (case, short / long name), or None when it isn't one of his items for that slot."""
        low = name.lower()
        for v in cb._all:
            if v.lower() == low:
                return v
        items = self.items
        for it in (items.find(name) if items else []) or []:
            for v in cb._all:
                if v.lower() in (it.get('en', '').lower(), it.get('enl', '').lower()):
                    return v
        return None

    def _sim_paste_apply(self, text):
        """The pasted set into the best set's dropdowns, scored once. Returns the words for the box."""
        picks = set_paste.parse(text)
        if not picks:
            return 'No gear found in that. Paste a set like  sets.engaged = { head="Nyame Helm", body="..." }  or load your //gs export.'
        grid = self.sim_grid_best
        if not self._sim_view or not grid.picks:
            return 'First press "3. Build the best set from my gear" (or Damage or safety?), then paste: the set goes in its dropdowns.'
        put, weapons, missing = [], [], []
        for slot, name in picks.items():
            cb = grid.picks.get(slot)
            if cb is None:
                weapons.append(SLOT_TEXT.get(slot, slot))
                continue
            mine = self._sim_paste_name(name, cb)
            if mine is None:
                cb.configure(values=[name] + list(cb._all))
                missing.append(name)
            cb.set(mine or name)
            self._sim_picked(slot, mine or name, rescore=False)
            if mine is None:
                self._sim_tips_best[slot] = '(pasted - not found in your bags)'
            put.append(slot)
        if not put:
            return 'Nothing to put in: only weapons were in it (' + ', '.join(weapons) + '). Pick the weapons at the top.'
        self._sim_slots_changed()
        self._sim_rescore_run()
        words = [f'Done: {len(put)} slot(s) filled, scored again (see "With your picks").']
        if weapons:
            words.append('Left as picked at the top: ' + ', '.join(weapons) + '.')
        if missing:
            words.append('Not found in your bags: ' + ', '.join(missing) + '.')
        return ' '.join(words)

    def _sim_picked(self, slot, name, rescore=True):
        """He picked an item for a slot from the dropdown: it's in the best set (and in what Put it in / Save it as use)."""
        if name == PICK_ONE or not self._sim_view:
            return
        now, best = self._sim_view
        best[slot] = name
        self.sim_best_gear = dict(self.sim_best_gear or {}, **{slot: name})
        path, set_path = self._sim_last
        changes = dict(self.sim_best[2]) if self.sim_best else {}
        if now.get(slot) != name:
            changes[slot] = name
        else:
            changes.pop(slot, None)
        self.sim_best = (path, set_path, changes) if changes else None
        self._sim_tips_best[slot] = '(your pick)'
        if rescore:
            self._sim_slots_changed()
        self._sim_rescore_pick(slot, name, run=rescore)

    def _sim_rescore_pick(self, slot, name, run=True):
        """wsdist scores the best set again with his picks in it: "With your picks: ..." under the result. An item wsdist doesn't know can't be
        scored (said so in the slot)."""
        ctx = getattr(self, '_sim_rescore', None)
        if not ctx:
            return
        if ctx.get('kind') == 'cands':
            self._sim_rescore_cands(ctx, slot, name)
            return
        import wsdist_runner as W
        ws_slot = W.SLOT_MAP.get(slot)
        items = ctx['items']
        entry = None
        for e in ctx['owned'].get(ws_slot, []):
            if name.lower() in (e['Name'].lower(), doctor._gs_name(e, items).lower()):
                entry = e
                break
        if entry is None:
            ents = W.entries_for(name, items, ctx['index'])
            entry = W.pick_variant(ents, W._bag_augs(name, items)) if ents else None
        if entry is None:
            self._sim_tips_best[slot] = "(your pick - wsdist doesn't know it, not in the numbers)"
            if run:
                self._sim_slots_changed()
            return
        ctx['picked'][ws_slot] = entry
        if run:
            self._sim_rescore_run()

    def _sim_rescore_run(self):
        """wsdist scores the best set with all his picks in it (a thread); "With your picks: ..." under the result."""
        ctx = getattr(self, '_sim_rescore', None)
        if not ctx or ctx.get('kind') == 'cands' or not ctx.get('picked'):
            return
        import wsdist_runner as W
        gear = dict(ctx['best'], **ctx['picked'])
        base = self.sim_result.cget('text').split('\nWith your picks')[0]

        def work():
            try:
                if ctx['what'] == 'tp':
                    v = W.tp_set_value(ctx['job'], ctx['sub'], gear, ws_tp=ctx['tp'], enemy_name=ctx['enemy'], metric=ctx['metric'], buffs=ctx['spec'],
                                       ws_damage=ctx['wsd'])
                else:
                    v = W.set_damage(ctx['job'], ctx['sub'], ctx['what'], gear, tp=ctx['tp'], enemy_name=ctx['enemy'], buffs=ctx['spec'])
            except Exception as e:
                self.after(0, lambda e=e: self.sim_result.config(text=base + f'\nWith your picks: wsdist could not score it ({e})'))
                return
            b = ctx['value'] or 0
            worse = (v > b) if (ctx['what'] == 'tp' and ctx['metric'] == 'time') else (v < b)
            pct = abs(v - b) / b * 100 if b else 0
            unit = {'time': ' s to a WS', 'dps': ' damage a second'}.get(ctx['metric'], ' per round') if ctx['what'] == 'tp' else ' damage'
            word = 'the same as' if pct < 0.05 else (f'{pct:.1f} % worse than' if worse else f'{pct:.1f} % better than')
            line = f"\nWith your picks: {v:,.2f}{unit} - {word} wsdist's best" if ctx['what'] == 'tp' else \
                   f"\nWith your picks: {v:,.0f}{unit} - {word} wsdist's best"
            self.after(0, lambda: self.sim_result.config(text=base + line))
        threading.Thread(target=work, daemon=True).start()

    def _sim_rescore_cands(self, ctx, slot, name):
        """A pick in an idle / pet / job / points result: the set judged again with it ("With your picks: ...")."""
        base = self.sim_result.cget('text').split('\nWith your picks')[0]
        c = next((c for c in ctx['cands'] if c['name'].lower() == name.lower() and healing.fits(c, slot)), None)
        if c is None:
            self._sim_tips_best[slot] = "(your pick - not in the numbers)"
            self._sim_slots_changed()
            return
        ctx['picked'][slot] = c
        gear = dict(ctx['best'], **ctx['picked'])
        gear = healing.uncovered(dict(gear, **{slot: c}))         # (a piece another covers isn't counted: Onca Suit's legs)
        try:
            text = ctx['line'](gear)
        except Exception as e:
            text = f'could not judge it ({e})'
        if text:
            self.sim_result.config(text=base + '\nWith your picks: ' + text)

    def _real_lines(self, what, tpset, tp, enemy, now, now_gear):
        """His real fights beside wsdist's number, when the feature has recorded any."""
        try:
            rows = real_fights.read(self.who.get(), doctor.GS_DATA)
            job = checks.job_of(self.sim_file.get())
            weapon = now_gear.get('main')
            if tpset:
                line = real_fights.melee_line(real_fights.melee(rows, weapon, enemy, job))
            else:
                line = real_fights.compare(real_fights.ws(rows, what, weapon, tp, enemy, job), now, enemy)
            return [line] if line else []
        except Exception:
            return []

    def _sim_failed(self, e):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.sim_status.config(text=f'wsdist could not do it: {e}')

    def _sim_ticked(self, gear):
        """Only what's in a ticked slot (the range slot isn't offered: it's never changed)."""
        return {s: v for s, v in (gear or {}).items() if s not in self.sim_slots or self.sim_slots[s].get()}

    def _sim_all_slots(self, value):
        for v in self.sim_slots.values():
            v.set(value)
        self._sim_slots_changed()

    def _sim_slots_changed(self):
        """The ticks changed: what's offered, the colours in the grids, and a word about what it means."""
        changes = self._sim_ticked(self.sim_best[2]) if self.sim_best else {}
        gear = self._sim_ticked(self.sim_best_gear)
        view = self._sim_view
        self.sim_apply_btn.config(state='normal' if changes else 'disabled')
        self.sim_new_btn.config(state='normal' if gear and view else 'disabled')
        words = []
        off = [s for s, v in self.sim_slots.items() if not v.get()]
        if view:
            now, best = view
            tips = getattr(self, '_sim_tips', {})
            self.sim_grid_now.show(now, {s: '#fbe3c4' for s in changes}, tips)
            tips = dict(tips, **getattr(self, '_sim_tips_best', {}))
            marks = {s: '#c8efc0' for s in changes}
            marks.update({s: '#e4e4e4' for s in off if best.get(s)})
            self.sim_grid_best.show(best, marks, tips, keep_picks=True)
            if off:
                words.append(f"Left out: {', '.join(SLOT_TEXT.get(s, s) for s in off)}. The numbers above are for the whole best set.")
            merged = dict(now)
            merged.update({s: (v.get('name') if isinstance(v, dict) else v) for s, v in changes.items()})
            for a, b in (('ear1', 'ear2'), ('ring1', 'ring2')):
                if merged.get(a) and merged.get(a) == merged.get(b) and (a in changes or b in changes):
                    words.append(f"That puts {merged[a]} in both {SLOT_TEXT[a]} and {SLOT_TEXT[b]}: you'd need two of them.")
        self.sim_slots_note.config(text='  '.join(words))

    def sim_apply(self):
        if not self.sim_best:
            return
        path, set_path, changes = self.sim_best
        changes = self._sim_ticked(changes)
        if changes:
            self._apply({path: [('slots', set_path, changes)]})

    def sim_save_new(self):
        """The best set as a new set next to the one it was built from: sets.engaged + 'HighDT' -> sets.engaged.HighDT."""
        if not self.sim_best_gear or not getattr(self, '_sim_last', None):
            return
        path, set_path = self._sim_last
        from tkinter import simpledialog
        name = simpledialog.askstring('GearSwap Doctor - save as a new set',
                                      f'A name for the new set, with the {len(self._sim_ticked(self.sim_best_gear))} ticked slots. It goes right after {set_path} in the file:\n\n'
                                      f'    {set_path}.<name>\n\nFor example DT, HighDT, Safe. (GearSwap only uses it when '
                                      "your file's rules ask for it - in Mote-style files, a set named after a mode such "
                                      'as DT is used when that mode is on.)', initialvalue='DT', parent=self)
        if not name:
            return
        name = name.strip()
        new_path = set_path + ('.' + name if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', name) else '["' + name.replace('"', '') + '"]')
        target = self._sim_target()
        if self._apply({path: [('add', set_path, new_path, self._sim_ticked(self.sim_best_gear))]}) is not False and self.sim_remember.get():
            self.set_dt_target(path, new_path, target)

    # ------------------------------------------------------------------ My gear
    def _gear_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text='My gear')
        bar = ttk.Frame(tab)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Label(bar, text='Search').pack(side='left')
        self.gear_q = tk.StringVar()
        e = ttk.Entry(bar, textvariable=self.gear_q, width=30)
        e.pack(side='left', padx=6)
        self.gear_q.trace_add('write', lambda *a: self.fill_gear())
        # (his plan, A5: gear cleanup - two more views: spare gear no set uses, and gear sets name that sits in storage)
        self.gear_bag = SearchCombo(bar, values=['all bags', 'equippable (inventory + wardrobes)', CLEAN_SPARE, CLEAN_STORED], state='readonly', width=46)
        self.gear_bag.set('equippable (inventory + wardrobes)')
        self.gear_bag.pack(side='left', padx=6)
        self.gear_bag.bind('<<ComboboxSelected>>', lambda e: self.fill_gear())
        xb = ttk.Button(bar, text='Import from xigear...', command=self.import_xigear)
        xb.pack(side='right')
        pb = ttk.Button(bar, text='My character', command=self.show_profile)
        pb.pack(side='right', padx=(0, 6))
        ToolTip(pb, 'What Steward saved about this character: levels, job points, master levels, merits, race, Mastery Rank and a '
                    "Blue Mage's set spells - and which of them the Doctor's math uses.")
        ToolTip(xb, "For a character without Steward: the file xigear's //xigear export writes (xigear_<Name>_<date>.json). "
                    'Its gear, slips, ranks, levels, master levels and blue spells are read; nothing is sent anywhere. '
                    'Steward\'s own saved bags win when that character has them.')
        self.gear_info = ttk.Label(bar, text='', foreground='#666')
        self.gear_info.pack(side='left', padx=8)
        frame, self.gear_tree = self._tree(tab, ('bag', 'count', 'used'), ('Bag', 'Count', 'Used in sets'), (140, 60, 500), tree_width=300)
        self.gear_tree.heading('#0', text='Item')
        frame.pack(fill='both', expand=True)

    def show_profile(self):
        import profile_view
        who = self.who.get()
        try:
            checks.load_bags(who)
        except Exception:
            pass
        w = tk.Toplevel(self)
        w.title(f'GearSwap Doctor - {who}')
        txt = tk.Text(w, wrap='word', width=96, height=30, font=('Consolas', 10))
        txt.pack(fill='both', expand=True, padx=10, pady=10)
        txt.insert('end', chr(10).join(profile_view.lines(who)))
        txt.config(state='disabled')
        ttk.Button(w, text='Close', command=w.destroy).pack(anchor='e', padx=10, pady=(0, 10))
        return w

    def import_xigear(self):
        """XIGEAR_COMPARISON.md 4.4 (2026-12-09): an xigear export -> the Doctor's own copy in Steward's form (xigear_import)."""
        from tkinter import filedialog
        import xigear_import
        start = os.path.join(checks.WINDOWER, 'addons', 'xigear', 'data')
        path = filedialog.askopenfilename(parent=self, title='Pick the xigear export (xigear_<Name>_<date>.json)',
                                          initialdir=start if os.path.isdir(start) else None, filetypes=[('xigear export', '*.json')])
        if not path:
            return
        try:
            name, words = xigear_import.save(path, doctor.DATA)
        except ValueError as e:
            messagebox.showerror('GearSwap Doctor', str(e))
            return
        stew = os.path.join(checks.WINDOWER, 'addons', 'Steward', 'data', 'chars', name + '.lua')
        messagebox.showinfo('GearSwap Doctor', f'Read {words}.' + ('\n\nSteward has saved bags for this character too: Steward\'s are used.'
                                                                  if os.path.exists(stew) else ''))
        self.fill_gear()

    def fill_gear(self):
        t = self.gear_tree
        t.delete(*t.get_children())
        q = self.gear_q.get().strip().lower()
        if self.gear_bag.get() in (CLEAN_SPARE, CLEAN_STORED):
            try:
                if self.items is None:
                    self.items = checks.Items()
                bags = checks.plain(checks.load_bags(self.who.get()) or {})
                used_ids = cleanup.used_by(doctor.files_for(self.who.get()), self.items, self.loaded_file)
                sp, st = cleanup.spare(bags, used_ids, self.items), cleanup.stored(bags, used_ids, self.items)
            except Exception as e:
                self.gear_info.config(text=f'Could not make the list: {e}')
                return
            rows = sp if self.gear_bag.get() == CLEAN_SPARE else st
            for e in rows:
                if q and q not in e['name'].lower():
                    continue
                note = cleanup.spare_note(e) if rows is sp else cleanup.stored_note(e)
                t.insert('', 'end', text=e['name'], values=(cleanup.bag_word(e['bag']), e.get('count', ''), note))
            self.gear_info.config(text=cleanup.summary(sp, st) + ' Suggestions only: nothing is moved.')
            return
        p = os.path.join(doctor.DATA, f'bags_{self.who.get()}.json')
        try:
            snap = json.load(open(p, encoding='utf-8'))
        except (OSError, ValueError):
            self.gear_info.config(text='No saved bags yet - Check now makes the list (from Steward or findAll).')
            return
        used = {}
        for f in (self.report or {}).get('files', []):
            try:
                for s in self.loaded_file(f['path']).sets:
                    for g in s['gear'].values():
                        used.setdefault(g['name'].lower(), set()).add(f['file'].split('_', 1)[-1].replace('.lua', ''))
            except Exception:
                pass
        q = self.gear_q.get().strip().lower()
        only_eq = self.gear_bag.get().startswith('equippable')
        n = 0
        for bag, content in sorted(snap.get('bags', {}).items()):
            if only_eq and bag not in checks.EQUIP_BAGS:
                continue
            for name, count in content.items():
                if q and q not in name.lower():
                    continue
                t.insert('', 'end', text=name, values=(bag, count, ', '.join(sorted(used.get(name.lower(), [])))))
                n += 1
        old = snap.get('old_file')
        self.gear_info.config(text=f'{n} items - bags {checks.source_words(snap.get("source"))} {ago(snap.get("from_steward"))}'
                                   + (f" ({snap.get('old_from') or 'Steward'}'s list is from {ago(old)}, so it isn't used)" if old else ''))

    # ------------------------------------------------------------------ Backups
    # (Gearswap Lab's history idea, 2026-12-22: each backup says what the Doctor changed, the change can be looked at line by line, and
    # putting a backup back is itself backed up first - so it can be undone too, and nothing is ever lost)
    def _backups_tab(self):
        tab = ttk.Frame(self.nb, padding=8)
        self.nb.add(tab, text='Backups')
        frame, self.bk_tree = self._tree(tab, ('file', 'what'), ('File', 'What the Doctor changed'), (200, 560), tree_width=170)
        self.bk_tree.heading('#0', text='When')
        frame.pack(fill='both', expand=True)
        self.bk_tree.bind('<Double-1>', lambda e: self.show_backup())
        bar = ttk.Frame(tab)
        bar.pack(fill='x', pady=(6, 0))
        ttk.Button(bar, text='Show what changed', command=self.show_backup).pack(side='left')
        ttk.Button(bar, text='Put this backup back', command=self.restore).pack(side='left', padx=8)
        ttk.Button(bar, text='Open the backups folder', command=lambda: open_folder(self._backups())).pack(side='left')
        ttk.Label(bar, text='Every change GearSwap Doctor makes saves the file here first. Putting one back saves the file as it is '
                            'now first, so that can be undone too.', foreground='#666', wraplength=520, justify='left').pack(side='left', padx=8)

    def _backups(self):
        os.makedirs(fixer.BACKUPS, exist_ok=True)
        return fixer.BACKUPS

    def fill_backups(self):
        t = self.bk_tree
        t.delete(*t.get_children())
        for folder in sorted(glob.glob(os.path.join(self._backups(), '*')), reverse=True):
            if not os.path.isdir(folder):
                continue
            when = os.path.basename(folder).replace('_undone', '  (put back)').replace(fixer.PUT_BACK, '')
            for name in fixer.backup_files(folder):
                note = fixer.backup_note(folder, name)
                first = note.splitlines()[0] if note else '(from before the Doctor kept notes)'
                more = len(note.splitlines()) - 1 if note else 0
                t.insert('', 'end', iid=os.path.join(folder, name), text=when,
                         values=(name, first + (f'   (+{more} more)' if more > 0 else '')))

    def _picked_backup(self):
        sel = self.bk_tree.selection()
        if not sel:
            messagebox.showinfo('GearSwap Doctor', 'Click a backup first.')
            return None
        return sel[0]

    def show_backup(self, path=None):
        """What one backup's change did: the Doctor's note, then the lines that differ between the backup and the file now."""
        import difflib
        path = path or self._picked_backup()
        if not path:
            return None
        folder, name = os.path.dirname(path), os.path.basename(path)
        now_path = os.path.join(doctor.GS_DATA, name)
        old = open(path, encoding='utf-8', errors='replace').read().splitlines()
        now = open(now_path, encoding='utf-8', errors='replace').read().splitlines() if os.path.exists(now_path) else []
        diff = list(difflib.unified_diff(old, now, 'the backup (before the change)', 'the file now', n=1, lineterm=''))
        w = tk.Toplevel(self)
        w.title(f'{name} - backup from {os.path.basename(folder)}')
        w.geometry('980x560')
        note = fixer.backup_note(folder, name)
        ttk.Label(w, text='What the Doctor changed: ' + (note.replace('\n', ';  ') if note else '(no notes - an older backup)'),
                  wraplength=940, justify='left').pack(anchor='w', padx=10, pady=(10, 2))
        ttk.Label(w, text=('Red lines (-) are in the backup but not in the file now; green lines (+) are in the file now. '
                           'Later changes to the file show here too.') if diff else 'The file now is the same as this backup.',
                  foreground='#555', wraplength=940, justify='left').pack(anchor='w', padx=10, pady=(0, 6))
        box = tk.Text(w, wrap='none', font=('Consolas', 9))
        box.tag_config('old', background='#fbe3e3')
        box.tag_config('new', background='#e2f4e2')
        box.tag_config('at', foreground='#888')
        for line in diff[2:]:
            box.insert('end', line + '\n', 'old' if line.startswith('-') else 'new' if line.startswith('+') else 'at' if line.startswith('@@') else '')
        box.config(state='disabled')
        box.pack(fill='both', expand=True, padx=10)
        bar = ttk.Frame(w)
        bar.pack(pady=8)
        ttk.Button(bar, text='Put this backup back', command=lambda: (w.destroy(), self.restore(path))).pack(side='left', padx=6)
        ttk.Button(bar, text='Close', command=w.destroy).pack(side='left', padx=6)
        return diff

    def _put_back(self, folder, files):
        """Copy backed-up files over the GearSwap files - after backing up the files as they are now."""
        stamp = os.path.basename(folder)
        for f in files:
            dst = os.path.join(doctor.GS_DATA, f)
            if os.path.exists(dst):
                fixer.backup(dst, f'Before putting back the backup from {stamp}', tag=fixer.PUT_BACK)
            shutil.copy2(os.path.join(folder, f), dst)

    def restore(self, path=None):
        path = path or self._picked_backup()
        if not path:
            return
        folder, name = os.path.dirname(path), os.path.basename(path)
        if not messagebox.askyesno('GearSwap Doctor', f'Put back {name} as it was on {os.path.basename(folder)}?\n\n'
                                   'The file as it is now is backed up first, so this can be undone.'):
            return
        self._put_back(folder, [name])
        self.loaded.clear()
        messagebox.showinfo('GearSwap Doctor', 'Put back: ' + name + '\n\nIn game: //gs reload')
        self._files_changed()
        self.fill_backups()

    # ------------------------------------------------------------------ Settings
    def _settings_tab(self):
        tab = self.tab_cfg = ttk.Frame(self.nb, padding=12)
        self.nb.add(tab, text='Settings')
        ws = ttk.LabelFrame(tab, text='wsdist in the check-ups', padding=8)
        ws.pack(fill='x')
        # His plan (A3): content profiles - where he is going sets the monster and the buffs in one pick
        ttk.Label(ws, text='Where are you going?').grid(row=0, column=2, sticky='w', padx=(24, 0))
        self.cfg_profile = SearchCombo(ws, values=['(my own mix)'] + [p['name'] for p in gsd_enemies.PROFILES], width=32, state='readonly')
        self.cfg_profile.set(gsd_enemies.profile_of(self.cfg.get('enemy'), self.cfg.get('buffs')) or '(my own mix)')
        self.cfg_profile.grid(row=0, column=3, sticky='w', padx=6)
        self.cfg_profile.bind('<<ComboboxSelected>>', lambda e: self.pick_profile())
        ToolTip(self.cfg_profile, 'Sets the monster and the buffs your sets are judged with, for that kind of content. You can still change either '
                                  'below. Press Save to keep it.')
        self.cfg_profile_note = ttk.Label(ws, text='', foreground='#555', wraplength=420, justify='left')
        self.cfg_profile_note.grid(row=1, column=2, columnspan=2, rowspan=2, sticky='nw', padx=(24, 0))
        ttk.Label(ws, text='TP').grid(row=0, column=0, sticky='w')
        self.cfg_tp = tk.IntVar(value=self.cfg['tp'])
        tp_box = ttk.Spinbox(ws, from_=1000, to=3000, increment=50, textvariable=self.cfg_tp, width=6)
        tp_box.grid(row=0, column=1, sticky='w', padx=6)
        ToolTip(tp_box, TP_HELP)
        ttk.Label(ws, text='Enemy').grid(row=1, column=0, sticky='w')
        self.cfg_enemy = SearchCombo(ws, values=self.enemy_list, width=28, state='readonly')
        self.cfg_enemy.set(self.cfg['enemy'])
        self.cfg_enemy.grid(row=1, column=1, sticky='w', padx=6, pady=2)
        self.cfg_enemy.bind('<Button-1>', lambda e: self.cfg_enemy.configure(values=self.enemy_list))
        lb = ttk.Label(ws, text='Buffs')
        lb.grid(row=2, column=0, sticky='w')
        self.cfg_buffs = self._buffs_box(ws)
        self.cfg_buffs.grid(row=2, column=1, sticky='w', padx=6, pady=2)
        ttk.Button(ws, text='Custom buffs...', command=self.open_custom_buffs).grid(row=2, column=2, padx=6)
        lb = ttk.Label(ws, text='Aftermath')
        lb.grid(row=3, column=0, sticky='w')
        self.cfg_am = self._am_box(ws)
        self.cfg_am.grid(row=3, column=1, sticky='w', padx=6, pady=2)
        ToolTip(lb, AM_HELP)
        ToolTip(self.cfg_am, AM_HELP)
        ToolTip(lb, BUFF_HELP)
        ToolTip(self.cfg_buffs, BUFF_HELP)
        tpf = ttk.LabelFrame(tab, text='TP sets (engaged)', padding=8)
        tpf.pack(fill='x', pady=(8, 0))
        self.cfg_tp_sets = tk.BooleanVar(value=self.cfg.get('tp_sets', True))
        ttk.Checkbutton(tpf, text='Also check TP sets (sets.engaged / sets.TP) for faster ones from your gear', variable=self.cfg_tp_sets).grid(row=0, column=0, columnspan=4, sticky='w')
        ttk.Label(tpf, text='Judge them by').grid(row=1, column=0, sticky='w', pady=(4, 0))
        self.cfg_tp_metric = SearchCombo(tpf, values=list(TP_METRIC_TEXT.values()), state='readonly', width=30)
        self.cfg_tp_metric.set(TP_METRIC_TEXT.get(self.cfg.get('tp_metric'), TP_METRIC_TEXT[TP_METRIC_DEFAULT]))
        self.cfg_tp_metric.grid(row=1, column=1, sticky='w', padx=6, pady=(4, 0))
        ttk.Label(tpf, text='Weapon skill at').grid(row=1, column=2, sticky='w', padx=(12, 0), pady=(4, 0))
        self.cfg_ws_tp = tk.IntVar(value=self.cfg.get('ws_tp', 1000))
        ttk.Spinbox(tpf, from_=1000, to=3000, increment=100, textvariable=self.cfg_ws_tp, width=6).grid(row=1, column=3, sticky='w', padx=6, pady=(4, 0))
        ttk.Label(tpf, text='TP sets keep the damage taken they have now (a DT set stays a DT set). Sets made for something else '
                            '(Subtle Blow, Accuracy...) are judged by speed only: check those before applying. A weapon skill used at '
                            f'{self.cfg.get("ws_tp", 1000)} TP really goes off at about {int(self.cfg.get("ws_tp", 1000) or 1000) + WS_OVERSHOOT} '
                            'on average (the last round brings extra TP): weapon skill sets are best judged there (TP, above).', foreground='#666',
                  wraplength=900).grid(row=2, column=0, columnspan=4, sticky='w', pady=(4, 0))
        wyf = ttk.Frame(tab)
        wyf.pack(fill='x', pady=(8, 0))
        ttk.Label(wyf, text='Dragoon: wyvern bonuses (0-5)').pack(side='left')
        self.cfg_wyvern = tk.IntVar(value=int(self.cfg.get('wyvern', 5)))
        wys = ttk.Spinbox(wyf, from_=0, to=5, increment=1, textvariable=self.cfg_wyvern, width=4)
        wys.pack(side='left', padx=6)
        WY_HELP = ('Every 200 exp / limit points with the wyvern out gives one bonus, up to 5 (5/5 Empathy merits: all 5 with Spirit '
                   'Link); zoning loses them. Each: Attack +4 %, ability haste +2 %, weapon skill damage +2 %, and Double Attack +1 % '
                   '(100 job points) or +3 % (1,200) - BG Wiki. wsdist assumes 5 and never added the attack: the Doctor does.')
        ToolTip(wys, WY_HELP)
        ttk.Label(wyf, text='(5 = a fully powered wyvern; the attack wsdist leaves out is counted)', foreground='#666').pack(side='left')
        mon = ttk.LabelFrame(tab, text='Monsters and distances (estimates)', padding=8)
        mon.pack(fill='x', pady=(8, 0))
        lb = ttk.Label(mon, text="Picked monster's Magic Evasion")
        lb.grid(row=0, column=0, sticky='w')
        ToolTip(lb, MEVA_MON_HELP)
        self.cfg_meva = tk.StringVar(value='')
        me = ttk.Entry(mon, textvariable=self.cfg_meva, width=7)
        me.grid(row=0, column=1, sticky='w', padx=6)
        ToolTip(me, MEVA_MON_HELP)
        self.cfg_meva_note = ttk.Label(mon, text='', foreground='#666')
        self.cfg_meva_note.grid(row=0, column=2, columnspan=4, sticky='w')
        self.cfg_spells_land = tk.BooleanVar(value=bool(self.cfg.get('spells_land')))
        ttk.Checkbutton(mon, text='Every spell lands on Apex and Locus monsters (magic accuracy counts for nothing there; not recommended)',
                        variable=self.cfg_spells_land, command=self._meva_show).grid(row=1, column=0, columnspan=6, sticky='w')
        ttk.Label(mon, text='High-Vengeance Odyssey: TP sets keep accuracy').grid(row=2, column=0, sticky='w')
        self.cfg_odyssey_acc = tk.IntVar(value=gsd_enemies.acc_floor(gsd_enemies.HIGH_VENGEANCE))
        ttk.Spinbox(mon, from_=0, to=2500, increment=10, textvariable=self.cfg_odyssey_acc, width=6).grid(row=2, column=1, sticky='w', padx=6)
        ttk.Label(mon, text=f"(an estimate: its Evasion is taken as {gsd_enemies.HV_EVA:,}; 1,670 caps two-handed weapons at 95 %, "
                            f"one-handed ones cap at 99 % with {gsd_enemies.HV_EVA + gsd_enemies.CAP_OVER_EVA['one-handed']:,})",
                  foreground='#666').grid(row=2, column=2, columnspan=4, sticky='w')
        lb = ttk.Label(mon, text="Orpheus's Sash: yalms away - melee / Blue Mage")
        lb.grid(row=3, column=0, sticky='w')
        ToolTip(lb, ORPHEUS_HELP)
        self.cfg_orph_melee = tk.IntVar(value=W.ORPHEUS_YALMS['melee'])
        ttk.Spinbox(mon, from_=0, to=20, increment=1, textvariable=self.cfg_orph_melee, width=4).grid(row=3, column=1, sticky='w', padx=6)
        ttk.Label(mon, text='mage nukes').grid(row=3, column=2, sticky='e')
        self.cfg_orph_nuke = tk.IntVar(value=W.ORPHEUS_YALMS['nuke'])
        ttk.Spinbox(mon, from_=0, to=20, increment=1, textvariable=self.cfg_orph_nuke, width=4).grid(row=3, column=3, sticky='w', padx=6)
        ttk.Label(mon, text='ranged weapon skills').grid(row=3, column=4, sticky='e')
        self.cfg_orph_ranged = tk.IntVar(value=W.ORPHEUS_YALMS['ranged'])
        ttk.Spinbox(mon, from_=0, to=20, increment=1, textvariable=self.cfg_orph_ranged, width=4).grid(row=3, column=5, sticky='w', padx=6)
        ttk.Label(mon, text=ORPHEUS_HELP, foreground='#666', wraplength=900).grid(row=4, column=0, columnspan=6, sticky='w', pady=(4, 0))
        self.cfg_enemy.bind('<<ComboboxSelected>>', lambda e: self._meva_show(), add='+')
        self._meva_show()
        subs = ttk.LabelFrame(tab, text='Sub job used for each job', padding=8)
        subs.pack(fill='x', pady=8)
        self.cfg_subs = {}
        for i, job in enumerate(JOBS):
            ttk.Label(subs, text=job).grid(row=i // 8, column=(i % 8) * 2, sticky='e', padx=(8, 2), pady=2)
            cb = SearchCombo(subs, values=JOBS, width=5, state='readonly')
            cb.set(self.cfg['subs'].get(job, DEFAULT_SUB.get(job, 'WAR')))
            cb.grid(row=i // 8, column=(i % 8) * 2 + 1, sticky='w')
            self.cfg_subs[job] = cb
        ttk.Label(subs, text=BRD_SUB_HINT, foreground='#666', wraplength=900).grid(row=(len(JOBS) - 1) // 8 + 1, column=0, columnspan=16,
                                                                                     sticky='w', pady=(4, 0))
        where = ttk.LabelFrame(tab, text='Folders', padding=8)
        where.pack(fill='x', pady=(0, 8))
        self.win_label = ttk.Label(where, text='Windower: ' + (paths.WINDOWER or '(not found)'))
        self.win_label.grid(row=0, column=0, sticky='w')
        ttk.Button(where, text='Change...', command=self.change_windower).grid(row=0, column=1, padx=8)
        ttk.Label(where, text="GearSwap Doctor's own files (settings, reports, backups, wsdist): " + paths.APP,
                  foreground='#666').grid(row=1, column=0, columnspan=2, sticky='w', pady=(4, 0))
        self.wsdist_label = ttk.Label(where, text='')
        self.wsdist_label.grid(row=2, column=0, sticky='w', pady=(4, 0))
        ttk.Button(where, text='Download wsdist now', command=self.install_wsdist).grid(row=2, column=1, padx=8)
        other = ttk.LabelFrame(tab, text='Other', padding=8)
        other.pack(fill='x')
        self.cfg_daily = tk.BooleanVar(value=self.cfg.get('daily', True))
        ttk.Checkbutton(other, text='Check by itself once a day while open (and look for a newer wsdist)', variable=self.cfg_daily).pack(anchor='w')
        self.cfg_app_updates = tk.BooleanVar(value=self.cfg.get('app_updates', True))
        upd = ttk.Frame(other)
        upd.pack(anchor='w', pady=(4, 0))
        ttk.Checkbutton(upd, text='When it opens, look on GitHub for a newer GearSwap Doctor', variable=self.cfg_app_updates).pack(side='left')
        ttk.Button(upd, text='Check for updates now', command=self.app_update_check).pack(side='left', padx=8)
        mr = ttk.LabelFrame(tab, text='Mastery Rank (Hoxne Earring)', padding=8)
        mr.pack(fill='x', pady=(0, 8))
        self.cfg_mr = {}
        saved = self.cfg.get('mastery_rank') or {}
        for i, c in enumerate(self.chars):
            ttk.Label(mr, text=c).grid(row=i // 4, column=(i % 4) * 2, sticky='e', padx=(8, 2), pady=2)
            b = SearchCombo(mr, values=[MR_UNSET] + [str(n) for n in range(1, 11)], width=15, state='readonly')
            b.set(str(saved[c]) if c in saved else MR_UNSET)
            b.grid(row=i // 4, column=(i % 4) * 2 + 1, sticky='w')
            ToolTip(b, MR_HELP)
            self.cfg_mr[c] = b
        ttk.Label(mr, text=MR_HELP, foreground='#666', wraplength=900).grid(row=(len(self.chars) + 3) // 4, column=0, columnspan=8, sticky='w', pady=(4, 0))
        ttk.Label(other, text='Characters found: ' + ', '.join(self.chars)).pack(anchor='w', pady=(6, 0))
        ttk.Label(other, text=('Item icons: ' + ('shown (wsdist icons32 folder found)' if os.path.isdir(ICONS)
                               else 'not shown (no icons32 folder in gearcheck\\wsdist)'))).pack(anchor='w')
        ttk.Button(tab, text='Save settings', style='Big.TButton', command=self.save_cfg).pack(anchor='w', pady=10)

    def change_windower(self):
        if ask_windower(self):
            self.win_label.config(text='Windower: ' + paths.WINDOWER)
            self.chars = characters() or ['(none)']
            self.loaded.clear()
            self.show_last()

    def install_wsdist(self, ask=True):
        """Download wsdist from Kastra's GitHub (it isn't shipped inside GearSwap Doctor)."""
        if ask and not messagebox.askyesno('GearSwap Doctor', "GearSwap Doctor uses wsdist (Kastra's FFXI damage simulator) "
                                           'for the weapon skill upgrades and Simulate.\n\nDownload it now from Kastra\'s '
                                           'GitHub page (github.com/IzaKastra/wsdist_beta, about 1.5 MB)?'):
            return
        self.status.config(text='Downloading wsdist ...')
        self.progress.config(mode='indeterminate'); self.progress.start(12)

        def work():
            try:
                updater.update(log=lambda m: self.after(0, lambda: self.status.config(text=m)))
                self.after(0, self._wsdist_installed)
            except Exception as e:
                self.after(0, lambda: (self.progress.stop(), self.progress.config(mode='determinate', value=0),
                                       self.status.config(text=f"Couldn't download wsdist: {e}")))
        threading.Thread(target=work, daemon=True).start()

    def _wsdist_installed(self):
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.status.config(text='wsdist downloaded.')
        self.show_ws()
        threading.Thread(target=self._load_background, daemon=True).start()

    # ------------------------------------------------------------------ buffs: what's up while a set is judged
    def _buffs_box(self, parent):
        box = SearchCombo(parent, values=list(W.BUFF_CHOICES.values()), width=22, state='readonly')
        box.set(W.BUFF_CHOICES.get(self.cfg.get('buffs'), W.BUFF_CHOICES['party']))
        box.bind('<<ComboboxSelected>>', lambda e: box.get() == W.BUFF_CHOICES['custom'] and self.open_custom_buffs())
        return box

    def _am_box(self, parent):
        box = SearchCombo(parent, values=list(W.AM_CHOICES.values()), width=25, state='readonly')
        box.set(W.AM_CHOICES.get(str(self.cfg.get('aftermath', 'auto')), W.AM_CHOICES['auto']))
        return box

    def _buffs_words(self):
        """The Settings buffs in words, with his own characters' numbers for a "My Bard + ..." choice: 'your Bard + Geomancer buffs
        (Songs +6, Geomancy +11)'."""
        key = self.cfg.get('buffs', 'party')
        return W.buff_text(key, W.buff_spec(key, self.cfg.get('buffs_custom'), None, who=self.who.get()))

    def sim_buff_choice(self):
        """The Build a set dropdowns: (the Buffs choice, what's up)."""
        key = buff_key(self.sim_buffs.get())
        return key, W.buff_spec(key, self.cfg.get('buffs_custom'), am_key(self.sim_am.get()), who=self.who.get())

    def open_custom_buffs(self):
        """The Custom buffs: wsdist's own lists, as tick boxes. Saved in the settings, used by Settings and Build a set."""
        if not updater.installed():
            messagebox.showinfo('GearSwap Doctor', 'wsdist has to be downloaded first (Settings > Download wsdist now).')
            return None
        opts = W.buff_options()
        spec = self.cfg.get('buffs_custom') or {}
        w = tk.Toplevel(self)
        w.title('Custom buffs')
        w.transient(self)
        self.buff_vars = v = {'songs': {}, 'rolls': {}, 'bubbles': {}, 'haste': {}, 'dia': {}, 'afterglow': {}}
        self.buff_win = w
        note = ttk.Label(w, text='Tick what is up in your party. Only what you tick counts.', foreground='#666')
        note.pack(anchor='w', padx=8, pady=(8, 0))
        cols = ttk.Frame(w, padding=8)
        cols.pack(fill='both', expand=True)

        def limit(kind, name):                                  # (no more than wsdist has places for)
            on = [n for n, b in v[kind].items() if b.get()]
            if len(on) > W.BUFF_LIMITS[kind]:
                v[kind][name].set(False)
                note.config(text=f'{W.BUFF_LIMITS[kind]} {kind} at most: untick one first.')

        def only_one(kind, name):                               # (Haste II replaces Haste, a Dia replaces a Dia)
            if v[kind][name].get():
                for n, b in v[kind].items():
                    if n != name:
                        b.set(False)

        def bonus(parent, row, label, values, val):
            ttk.Label(parent, text=label).grid(row=row, column=0, sticky='w', pady=(6, 0))
            cb = SearchCombo(parent, values=values, width=7, state='readonly')
            cb.set(val)
            cb.grid(row=row, column=1, sticky='w', pady=(6, 0))
            return cb

        left = ttk.Frame(cols)
        left.pack(side='left', fill='y', anchor='n')
        whm = ttk.LabelFrame(left, text='White Magic', padding=6)
        whm.pack(fill='x')
        for kind in ('haste', 'dia'):
            for name in opts[kind]:
                b = tk.BooleanVar(value=spec.get(kind) == name)
                v[kind][name] = b
                ttk.Checkbutton(whm, text=name, variable=b, command=lambda k=kind, n=name: only_one(k, n)).pack(anchor='w')
        ttk.Label(whm, text='Boost / Gain').pack(anchor='w', pady=(6, 0))
        self.buff_boost = SearchCombo(whm, values=['None'] + opts['boost'], width=16, state='readonly')
        self.buff_boost.set(spec.get('boost') or 'None')
        self.buff_boost.pack(anchor='w')
        oth = ttk.LabelFrame(left, text='Food and Afterglow', padding=6)
        oth.pack(fill='x', pady=(8, 0))
        self.buff_food = SearchCombo(oth, values=['None'] + opts['food'], width=20, state='readonly')
        self.buff_food.set(spec.get('food') or 'None')
        self.buff_food.pack(anchor='w')
        ttk.Label(oth, text='Afterglow from someone else\'s\nUltimate Weapon, within 10\'').pack(anchor='w', pady=(6, 0))
        glow = {'Relic': 'Relic: Accuracy +15', 'Empyrean': 'Empyrean: Crit. rate +5%', 'Mythic': 'Mythic / Ergon: Attack +15'}
        for name in opts['afterglow']:
            b = tk.BooleanVar(value=name in (spec.get('afterglow') or []))
            v['afterglow'][name] = b
            ttk.Checkbutton(oth, text=glow.get(name, name), variable=b).pack(anchor='w')

        brd = ttk.LabelFrame(cols, text='Songs', padding=6)
        brd.pack(side='left', fill='y', padx=(8, 0), anchor='n')
        for i, name in enumerate(opts['songs']):
            b = tk.BooleanVar(value=name in (spec.get('songs') or []))
            v['songs'][name] = b
            ttk.Checkbutton(brd, text=name, variable=b, command=lambda n=name: limit('songs', n)).grid(
                row=i % 14, column=i // 14 * 2, columnspan=2, sticky='w', padx=(0, 8))
        self.buff_song_bonus = bonus(brd, 14, 'Songs +', list(range(10)), spec.get('song_bonus', 7))

        cor = ttk.LabelFrame(cols, text='Corsair rolls (and the number rolled)', padding=6)
        cor.pack(side='left', fill='y', padx=(8, 0), anchor='n')
        self.buff_roll_no = {}
        rolls = spec.get('rolls') or {}
        for i, name in enumerate(opts['rolls']):
            b = tk.BooleanVar(value=name in rolls)
            v['rolls'][name] = b
            ttk.Checkbutton(cor, text=name, variable=b, command=lambda n=name: limit('rolls', n)).grid(row=i, column=0, sticky='w')
            cb = SearchCombo(cor, values=W.ROLL_NUMBERS, width=5, state='readonly')
            cb.set(rolls.get(name, 'VII'))
            cb.grid(row=i, column=1, sticky='w', pady=1)
            self.buff_roll_no[name] = cb
        n = len(opts['rolls'])
        self.buff_roll_bonus = bonus(cor, n, 'Rolls +', list(range(9)), spec.get('roll_bonus', 7))
        self.buff_job_bonus = tk.BooleanVar(value=spec.get('job_bonus', True))
        ttk.Checkbutton(cor, text='Job bonus (the job of the roll is in the party)', variable=self.buff_job_bonus).grid(
            row=n + 1, column=0, columnspan=2, sticky='w')

        geo = ttk.LabelFrame(cols, text='Geomancer bubbles', padding=6)
        geo.pack(side='left', fill='y', padx=(8, 0), anchor='n')
        for i, name in enumerate(opts['bubbles']):
            b = tk.BooleanVar(value=name in (spec.get('bubbles') or []))
            v['bubbles'][name] = b
            ttk.Checkbutton(geo, text=name, variable=b, command=lambda n=name: limit('bubbles', n)).grid(
                row=i, column=0, columnspan=2, sticky='w')
        n = len(opts['bubbles'])
        self.buff_bubble_bonus = bonus(geo, n, 'Geomancy +', list(range(31)), spec.get('bubble_bonus', 10))
        self.buff_potency = bonus(geo, n + 1, 'Enemy bubble %', [100, 75, 50, 25], spec.get('bubble_potency', 50))
        ToolTip(self.buff_potency, 'Frailty and the other bubbles on the enemy are rarely at full strength. wsdist uses 50 %.')

        btns = ttk.Frame(w, padding=(8, 0, 8, 8))
        btns.pack(fill='x')
        ttk.Button(btns, text='Use these', style='Big.TButton', command=self.save_custom_buffs).pack(side='left')
        ttk.Button(btns, text='Cancel', command=w.destroy).pack(side='left', padx=8)
        pb = ttk.Button(btns, text='From my characters...', command=self.party_check)
        pb.pack(side='right')
        ToolTip(pb, "Your own Bard's Songs +, Geomancer's Geomancy + and Corsair's Rolls + from their gear (Steward's saved bags), "
                    "instead of wsdist's usual guesses.")
        return w

    # XIGEAR_COMPARISON.md 4.3 (2026-12-09): the party check across his characters
    def party_check(self):
        import party
        me = self.who.get()
        chars = characters()
        stew = os.path.join(checks.WINDOWER, 'addons', 'Steward', 'data', 'chars')
        mine = {os.path.splitext(f)[0] for f in os.listdir(stew)} if os.path.isdir(stew) else set()
        rows = party.check(chars, doctor.GS_DATA, self.items or checks.Items())
        w = tk.Toplevel(self)
        w.title('Party check - your characters')
        w.transient(self)
        ttk.Label(w, text=f"Who buffs {me}? Tick the characters in the party. Their numbers come from their gear (item text and their augments).",
                  wraplength=760).pack(anchor='w', padx=10, pady=(10, 4))
        ticks = {}
        for r_ in rows:
            was = self.cfg.get('party_auto')
            v = tk.BooleanVar(value=(r_['who'] in was) if was else (r_['who'] != me and r_['who'] in mine and r_['bags']))
            ticks[r_['who']] = v
            fr = ttk.Frame(w)
            fr.pack(fill='x', padx=10)
            ttk.Checkbutton(fr, variable=v).pack(side='left', anchor='n')
            ttk.Label(fr, text=chr(10).join(party.lines([r_])), justify='left').pack(side='left', anchor='w')
        if not rows:
            ttk.Label(w, text=chr(10).join(party.lines([]))).pack(anchor='w', padx=10)

        auto = tk.BooleanVar(value=bool(self.cfg.get('party_auto')))
        ab = ttk.Checkbutton(w, text='Keep these up to date by itself: read their gear again at every check-up', variable=auto)
        ab.pack(anchor='w', padx=10, pady=(8, 0))
        ToolTip(ab, 'When one of them gets a new Bard / Geomancer / Corsair piece (or a better augment), the Songs + / Geomancy + / Rolls + '
                    'numbers follow at the next check-up. Untick to keep the numbers you set by hand.')

        def use():
            picked = [r_ for r_ in rows if ticks[r_['who']].get()]
            spec = party.party_spec(picked, {}, me)
            for key, box in (('song_bonus', self.buff_song_bonus), ('bubble_bonus', self.buff_bubble_bonus), ('roll_bonus', self.buff_roll_bonus)):
                if key in spec:
                    box.set(spec[key])
            self.cfg['party_auto'] = [r_['who'] for r_ in picked] if auto.get() else []
            save_settings(self.cfg)
            w.destroy()
        bf = ttk.Frame(w)
        bf.pack(fill='x', padx=10, pady=10)
        ttk.Button(bf, text='Use their numbers', command=use).pack(side='left')
        ttk.Button(bf, text='Cancel', command=w.destroy).pack(side='left', padx=8)
        return w

    def refresh_party_buffs(self, who=None):
        """Party check, automatic (his "Keep these up to date" tick): the Custom buffs' Songs + / Geomancy + / Rolls + from the ticked
        characters' gear as it is now. Returns the keys it changed."""
        names = self.cfg.get('party_auto')
        if not names:
            return {}
        import party
        try:
            rows = party.check(names, doctor.GS_DATA, self.items or checks.Items())
        except Exception:
            return {}
        spec = party.party_spec(rows, {}, who or self.who.get())
        cur = dict(self.cfg.get('buffs_custom') or {})
        changed = {k: v for k, v in spec.items() if k in ('song_bonus', 'bubble_bonus', 'roll_bonus') and cur.get(k) != v}
        if changed:
            cur.update(changed)
            self.cfg['buffs_custom'] = cur
            save_settings(self.cfg)
        return changed

    def custom_buffs_now(self):
        """What the Custom buffs window has ticked, in the form wsdist_runner.buff_stats reads."""
        v = self.buff_vars

        def one(kind):
            return next((n for n, b in v[kind].items() if b.get()), None)

        def pick(box):
            return None if box.get() == 'None' else box.get()
        spec = {'songs': [n for n, b in v['songs'].items() if b.get()], 'song_bonus': int(self.buff_song_bonus.get()),
                'rolls': {n: self.buff_roll_no[n].get() for n, b in v['rolls'].items() if b.get()},
                'roll_bonus': int(self.buff_roll_bonus.get()), 'job_bonus': bool(self.buff_job_bonus.get()),
                'bubbles': [n for n, b in v['bubbles'].items() if b.get()], 'bubble_bonus': int(self.buff_bubble_bonus.get()),
                'bubble_potency': int(self.buff_potency.get()), 'haste': one('haste'), 'dia': one('dia'),
                'boost': pick(self.buff_boost), 'food': pick(self.buff_food), 'afterglow': [n for n, b in v['afterglow'].items() if b.get()]}
        return spec

    def save_custom_buffs(self):
        self.cfg['buffs_custom'] = self.custom_buffs_now()
        save_settings(self.cfg)
        self.buff_win.destroy()

    def _meva_show(self):
        """The Magic Evasion box for the monster picked in Settings: his number, and what blank means."""
        name = self.cfg_enemy.get()
        typed = self.__dict__.setdefault('_meva_typed', {})
        prev = getattr(self, '_meva_name', None)
        if prev is not None and prev != name:             # (what he typed for the last monster is kept until Save)
            typed[prev] = self.cfg_meva.get()
        self._meva_name = name
        mine = typed[name] if name in typed else (self.cfg.get('enemy_meva') or {}).get(name)
        self.cfg_meva.set('' if mine is None else str(mine))
        v, how = gsd_enemies.meva_default(name, every=not self.cfg_spells_land.get())
        self.cfg_meva_note.config(text=f"blank = {v:,} (estimate: low end of BG Wiki's table for its level)" if how == 'estimate' else
                                  "blank = 0 (every spell lands, magic accuracy isn't counted)")

    def pick_profile(self):
        p = gsd_enemies.profile(self.cfg_profile.get())
        if not p:
            self.cfg_profile_note.config(text='')
            return
        note = p['what']
        if p['enemy']:
            if p['enemy'] not in (self.enemy_list or []):
                self.enemy_list = list(self.enemy_list or []) + [p['enemy']]
            self.cfg_enemy.configure(values=self.enemy_list)
            self.cfg_enemy.set(p['enemy'])
        self.cfg_buffs.set(W.BUFF_CHOICES[p['buffs']])
        self.cfg_profile_note.config(text=note + ' Press Save; the next check-up and Gear Optimization use it.')
        self._meva_show()

    def save_cfg(self):
        self.cfg['mastery_rank'] = {c: int(b.get()) for c, b in self.cfg_mr.items() if b.get().isdigit()}
        self.use_mastery()
        self.cfg['tp'] = int(self.cfg_tp.get())
        self.cfg['enemy'] = self.cfg_enemy.get() or 'Apex Toad'
        self.cfg['subs'] = {j: cb.get() for j, cb in self.cfg_subs.items()}
        self.cfg['daily'] = bool(self.cfg_daily.get())
        self.cfg['app_updates'] = bool(self.cfg_app_updates.get())
        self.cfg['tp_sets'] = bool(self.cfg_tp_sets.get())
        self.cfg['tp_metric'] = next((k for k, v in TP_METRIC_TEXT.items() if v == self.cfg_tp_metric.get()), TP_METRIC_DEFAULT)
        self.cfg['ws_tp'] = int(self.cfg_ws_tp.get())
        try:
            self.cfg['wyvern'] = max(0, min(5, int(self.cfg_wyvern.get())))
        except (tk.TclError, ValueError):
            self.cfg['wyvern'] = 5
        import fight_extras
        fight_extras.WYVERN = self.cfg['wyvern']
        self.cfg['buffs'] = buff_key(self.cfg_buffs.get())
        self.sim_buffs.set(self.cfg_buffs.get())
        self.cfg['aftermath'] = am_key(self.cfg_am.get())
        self.sim_am.set(self.cfg_am.get())
        em = dict(self.cfg.get('enemy_meva') or {})            # (#9 / #19 / #23)
        typed = dict(getattr(self, '_meva_typed', None) or {})  # (numbers typed for other monsters before this one was picked)
        typed[self.cfg['enemy']] = self.cfg_meva.get()
        for name_, txt in typed.items():
            txt = str(txt).strip().replace(',', '')
            if txt.isdigit():
                em[name_] = int(txt)
            else:
                em.pop(name_, None)
        self._meva_typed = {}
        self.cfg['enemy_meva'] = em
        self.cfg['spells_land'] = bool(self.cfg_spells_land.get())
        self.cfg.pop('meva_all', None)             # (the box before 2.74: the estimate only when ticked)
        try:
            self.cfg['acc_floor'] = dict(self.cfg.get('acc_floor') or {}, **{gsd_enemies.HIGH_VENGEANCE: max(0, int(self.cfg_odyssey_acc.get()))})
            self.cfg['orpheus_yalms'] = {'melee': int(self.cfg_orph_melee.get()), 'nuke': int(self.cfg_orph_nuke.get()),
                                         'ranged': int(self.cfg_orph_ranged.get())}
        except (tk.TclError, ValueError):
            pass
        apply_monster_settings(self.cfg)
        save_settings(self.cfg)
        if getattr(self, 'report', None):                  # (Start here's Settings tips follow what he just saved)
            self.fill_start()
        messagebox.showinfo('GearSwap Doctor', 'Saved. The next Check now uses them.')

    # ------------------------------------------------------------------ report
    def refresh_files(self):
        """His request 2026-11-07: "add a refresh button for the program to look into the gearswap folder again and see new
        luas". Reads the folder again (new files, new characters) and forgets the files it had read, so edits made outside
        the program show too. The last check-up stays."""
        if self.busy:
            return
        before = getattr(self, '_known_files', set())        # (the files the lists were last filled with)
        found = characters()
        if found:
            self.chars = found
            self.who_box.configure(values=found)
            if self.who.get() not in found:
                self.who.set(found[0])
        self.loaded.clear()
        self.fill()
        now = set(doctor.files_for(self.who.get()))
        new = sorted(os.path.basename(p) for p in now - before)
        gone = sorted(os.path.basename(p) for p in before - now)
        text = f'{len(now)} GearSwap files for {self.who.get()}'
        if new:
            text += ' - new: ' + ', '.join(new)
        if gone:
            text += ' - gone: ' + ', '.join(gone)
        if not new and not gone:
            text += ' - no new files (changed files are read again)'
        later = [os.path.basename(p) for p in self._unchecked()]
        if later:
            text += f' - not in the last check-up: {", ".join(later)} (click Check now to check them)'
        self.status.config(text=text)

    def stored_changed(self):
        """The box "Use my stored gear too": from here on every build also picks from what is put away (or no longer does)."""
        on = bool(self.stored_var.get())
        checks.USE_STORED = self.cfg['stored_gear'] = on
        save_settings({'stored_gear': on})
        self._owned_cache.clear()
        self._opt_owned_key = None
        if self.cr_job.get():
            self.cr_load()
        try:
            self.sim_set_changed()
        except Exception:
            pass
        self.status.config(text=('Sets are now built from your stored gear too.' if on else 'Sets are built from your inventory and wardrobes only.')
                           + ' Check now refreshes the upgrades list.')

    def _away_count(self, sets):
        n = len(checks.take_out(sets, self.items)) if checks.USE_STORED and self.items else 0
        return f"{n} piece{'s are' if n != 1 else ' is'} put away: see What to take out (at the top) once the sets are in your file." if n else ''

    def away_words(self, sets, most=4):
        """'3 of these pieces are put away: X (Mog Safe), Y (slip 15)...' or '' - sets: [{slot: name or {'name', 'augments'}}]."""
        if not checks.USE_STORED or not self.items:
            return ''
        out = checks.take_out(sets, self.items)
        if not out:
            return ''
        some = [f"{n} ({', '.join(w)})" for n, w in sorted(out.items())]
        return (f"{len(out)} piece{'s are' if len(out) != 1 else ' is'} put away: " + ', '.join(some[:most])
                + (f' and {len(some) - most} more' if len(some) > most else '') + '.')

    def show_take_out(self):
        """Everything the sets of this character's files name that is put away, by place."""
        who = self.who.get()
        self.items = self.items or checks.Items()
        checks.load_bags(who)
        text = cleanup.take_out_text(who, cleanup.take_out(doctor.files_for(who), self.items, self.loaded_file))
        w = tk.Toplevel(self)
        w.title(f'What to take out - {who}')
        w.transient(self)
        bar = ttk.Frame(w, padding=8)
        bar.pack(side='bottom', fill='x')
        ttk.Label(bar, text='In game, Steward 1.5 or newer can bring the Mog House pieces in: //stw gearswap shows them first. Slips: a Porter Moogle.',
                  foreground='#666', wraplength=560, justify='left').pack(side='left')
        ttk.Button(bar, text='Close', command=w.destroy).pack(side='right')
        ttk.Button(bar, text='Copy', command=lambda: (self.clipboard_clear(), self.clipboard_append(text))).pack(side='right', padx=6)
        box = ttk.Frame(w, padding=(8, 8, 8, 0))
        box.pack(fill='both', expand=True)
        t = tk.Text(box, width=92, height=32, font=MONO, wrap='none')
        ys = ttk.Scrollbar(box, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=ys.set)
        ys.pack(side='right', fill='y')
        t.pack(side='left', fill='both', expand=True)
        t.insert('1.0', text)
        t.config(state='disabled')
        self.take_out_win, self.take_out_box = w, t

    def change_character(self):
        self.cfg['character'] = self.who.get()
        self.use_mastery()
        save_settings(self.cfg)
        self.loaded.clear()
        self.show_last()

    def use_mastery(self):
        """The Mastery Rank saved for this character (Settings): Hoxne Earring is judged at it."""
        W.MASTERY_RANK = (self.cfg.get('mastery_rank') or {}).get(self.who.get())

    def show_last(self):
        self.report = doctor.last_report(self.who.get())
        self.fill()

    def fill(self):
        self.rows, self.ticked, self.info = {}, set(), {}
        self._update_tick_label()
        r = self.report
        files = doctor.files_for(self.who.get())
        self._known_files = set(files)
        names = [os.path.basename(p) for p in files]
        self.sim_file.configure(values=names)
        if names and self.sim_file.get() not in names:
            self.sim_file.set(names[0])
        if names:
            self.sim_file_changed()
        self.fill_jobs()
        self.feat_fill_files()
        self.heal_fill_files()
        self.nuke_fill_files()
        self.opt_fill_files()
        self.nx_fill_files()
        self.prog_fill_jobs()
        self.fill_overview()
        self.fill_problems()
        self.fill_upgrades()
        self.fill_sets()
        self.fill_gear()
        self.fill_backups()
        if not r:
            self.status.config(text=f'No check-up yet for {self.who.get()} - click Check now')
        else:
            self.status.config(text=f"Checked {ago(r['time'])}  -  bags {checks.source_words(r.get('bags_from'))} {ago(r.get('bags_time'))}"
                                    + (f"  -  wsdist: {r.get('tp', 1500)} TP on {r.get('enemy', 'Apex Toad')}, {r.get('buffs_text', 'no buffs')}" + (f", {r['aftermath_text']}" if r.get('aftermath_text') else '')))

    def fill_overview(self):
        t = self.files_tree
        t.delete(*t.get_children())
        r = self.report
        if not r:
            self.summary.config(text=f'{self.who.get()}: no check-up yet. Click Check now.')
            return
        np = sum(len(f['problems']) for f in r['files'])
        nu = sum(len([u for u in f['upgrades'] if 'error' not in u]) for f in r['files'])
        broken = sum(1 for f in r['files'] for p in f['problems'] if p['kind'] == 'broken')
        self.summary.config(text=f"{self.who.get()}: {len(r['files'])} files  -  {np} problems ({broken} broken)  -  {nu} better weapon skill sets"
                                 + ''.join('\n' + x for x in (r.get('changes') or [])))
        for f in r['files']:
            kinds = {}
            for p in f['problems']:
                kinds[p['kind']] = kinds.get(p['kind'], 0) + 1
            good = [u for u in f['upgrades'] if 'error' not in u]
            best = max((u['gain'] for u in good), default=None)
            loads = 'no' if any(p['kind'] == 'broken' and 'load' in p['detail'].lower() for p in f['problems']) else 'yes'
            t.insert('', 'end', text=f['file'], tags=(f['path'],),
                     values=(f.get('job') or '?', f.get('sub', ''), f['sets'], loads,
                             ', '.join(f'{n} {KIND_TEXT.get(k, k).lower()}' for k, n in kinds.items()) or 'none',
                             len(good), f'+{best}%' if best else ''))

    def fill_problems(self):
        t = self.prob
        t.delete(*t.get_children())
        for row in [k for k in self.rows if self.rows[k][1][0] in ('rename', 'feature')]:
            self.rows.pop(row, None)
            self.ticked.discard(row)
        r = self.report
        if not r:
            return
        counts = {}
        for f in r['files']:
            for p in f['problems']:
                counts[p['kind']] = counts.get(p['kind'], 0) + 1
        for k, cbx in self.kind_box.items():
            cbx.config(text=f"{KIND_TEXT[k]} ({counts.get(k, 0)})")
        for f in r['files']:
            # (a kind with no tickbox yet - new from another part of the check-up - is always shown, never a crash)
            probs = [p for p in f['problems'] if p['kind'] not in self.kind_on or self.kind_on[p['kind']].get()] if f['problems'] else []
            if self.only_fix.get():
                probs = [p for p in probs if (p['kind'] == 'unknown' or p.get('edit')) and p.get('fix')]
            probs.sort(key=lambda p: (LEVEL_RANK[prob_level(p)], p['kind'], p['item']))
            if not probs:
                continue
            fid = t.insert('', 'end', iid=self._iid('p'), text=f"{f['file']}  ({len(probs)})", open=any(p['kind'] in ('broken', 'unknown') for p in probs))
            for p in probs:
                fix = p.get('fix')
                fixable = (p['kind'] == 'unknown' or p.get('edit')) and fix
                detail = p['detail'] + (f'   [fix: {fix}]' if fixable else '')
                if p['kind'] == 'nomodeset' and make_text(p) and make_text(p) not in detail:
                    detail += '   [' + make_text(p) + ']'          # (the sets to make: they don't exist yet, so not under "Sets")
                lv = prob_level(p)
                row = t.insert(fid, 'end', iid=self._iid('p'), text=(OFF + ' ' if fixable else '   ') + KIND_TEXT.get(p['kind'], p['kind']),
                               values=(LEVEL_TEXT[lv], KIND_TEXT.get(p['kind'], p['kind']), p['item'], p['slot'], detail, len(p['sets'])),
                               tags=(lv,))
                if fixable:
                    self.rows[row] = (f['path'], tuple(p['edit']) if p.get('edit') else ('rename', p['item'], fix))
                where = ', '.join(x for x in p['sets'] if x)
                means, todo = KIND_HELP.get('ammo_brd' if p['kind'] == 'ammo' and p.get('what') == 'instrument' else p['kind'], ('', ''))
                self.info[row] = (f"{LEVEL_TEXT[lv]} - {KIND_TEXT.get(p['kind'], p['kind'])}: {p['item']} {p['detail']}"
                                  + (('\nIn: ' + where) if where else '')
                                  + (('\nTo make: ' + make_text(p)) if p['kind'] == 'nomodeset' and make_text(p) else '')
                                  + ('\n(Your GSD library already empties the ammo in game, so this only makes the file say it too.)'
                                     if p['kind'] == 'bellammo' and p.get('covered') else '')
                                  + f'\nWhat it means: {means}\nWhat to do: {todo}'
                                  + (f' (the fix: {fix})' if fixable else ''))
        self._update_tick_label()

    def fill_upgrades(self):
        t = self.upg
        t.delete(*t.get_children())
        for row in [k for k in self.rows if self.rows[k][1][0] == 'slots']:     # (the old list's rows)
            self.rows.pop(row, None)
            self.ticked.discard(row)
        self._update_tick_label()
        r = self.report
        if not r:
            return
        for f in r['files']:
            ups = f['upgrades']
            if not ups:
                continue
            good = [u for u in ups if 'error' not in u]
            checked = doctor.tp_checked_text(f)
            fid = t.insert('', 'end', iid=self._iid('u'), text=f"{f['file']}  ({len(good)})" + (f'   -   {checked}' if checked else ''), open=bool(good))
            ups = sorted(ups, key=lambda u: -(u.get('gain') or -1))           # (the biggest gains first)
            for u in ups:
                if 'error' in u:
                    row = t.insert(fid, 'end', iid=self._iid('u'), text='   ' + u['ws'], values=('-', 'not checked', '', '-'), tags=('small',))
                    self.info[row] = u['error']
                    continue
                row = t.insert(fid, 'end', iid=self._iid('u'), text=OFF + ' ' + u['ws'],
                               values=(gain_text(u), verdict_u(u), len(u['changes']), nowbest(u)),
                               tags=('big' if u['gain'] >= 15 else 'small' if u['gain'] < 5 else '',))
                self.rows[row] = (f['path'], ('slots', u['set'], u['changes']))
                self.info[('u', row)] = u

    def _iid(self, prefix):
        # each list's own row names: the Problems and Upgrades lists both started at I001, so a tick in one could land
        # on the other's row (found by test_app)
        self._n = getattr(self, '_n', 0) + 1
        return f'{prefix}{self._n}'

    def _click_tick(self, e):
        t = e.widget
        row = t.identify_row(e.y)
        if row in self.rows and t.identify_column(e.x) == '#0':
            if row in self.ticked:
                self.ticked.discard(row)
            else:
                self.ticked.add(row)
            txt = t.item(row, 'text')
            t.item(row, text=(ON if row in self.ticked else OFF) + txt[1:])
            self._update_tick_label()

    def _update_tick_label(self):
        n = len(self.ticked)
        self.tick_label.config(text=f'{n} ticked' if n else 'Nothing ticked')

    def _show_info(self, tree, box):
        sel = tree.selection()
        txt = self.info.get(sel[0], '') if sel else ''
        self._say(box, txt if isinstance(txt, str) else '')

    # ------------------------------------------------------------------ check-up
    def run_check(self, quiet=False):
        if self.busy:
            return
        self.busy = True
        self.check_btn.config(state='disabled')
        self.progress.config(mode='indeterminate'); self.progress.start(12)
        try:
            self.refresh_party_buffs()
        except Exception:
            pass
        who, cfg = self.who.get(), dict(self.cfg)

        def work():
            try:
                rep = doctor.checkup(who, wsdist=updater.installed(), sub=cfg.get('subs') or {}, tp=cfg.get('tp', 1000 + WS_OVERSHOOT), enemy=cfg.get('enemy', 'Apex Toad'),
                                     tp_sets=cfg.get('tp_sets', True), ws_tp=cfg.get('ws_tp', 1000), tp_metric=cfg.get('tp_metric', TP_METRIC_DEFAULT),
                                     targets=cfg.get('dt_targets') or {}, buffs=cfg.get('buffs', 'party'), buffs_custom=cfg.get('buffs_custom'), aftermath=str(cfg.get('aftermath', 'auto')),
                                     progress=lambda m: self.after(0, lambda: self.status.config(text=m + ' ...')))
                try:                     # (Phase 4.2: new gear and rank-ups since the last check-up, from Steward's saved bags)
                    import watch
                    bags = checks.plain(checks.load_bags(who) or {})
                    files = []
                    for f in rep.get('files') or []:
                        try:
                            files.append((f['file'], gs_loader.load(f['path'])))
                        except Exception:
                            pass
                    rep['changes'] = watch.check(doctor.DATA, who, bags, self.items or checks.Items(), files,
                                                 checks.load_augments(who, all_bags=True))      # (ranks of put-away pieces too)
                except Exception:
                    rep['changes'] = []
                try:                     # (kept with the check-up: Show last / next start still lists them)
                    with open(os.path.join(doctor.DATA, f'report_{who}.json'), 'w', encoding='utf-8') as fh:
                        json.dump(rep, fh, indent=1)
                except Exception:
                    pass
                self.after(0, lambda: self._done(rep, who))
            except Exception as e:
                self.after(0, lambda e=e: self._failed(e, quiet))
        threading.Thread(target=work, daemon=True).start()

    def _done(self, rep, who):
        self.busy = False
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.check_btn.config(state='normal')
        if who == self.who.get():
            self.loaded.clear()
            self.report = rep
            self.fill()

    def _failed(self, e, quiet):
        self.busy = False
        self.progress.stop(); self.progress.config(mode='determinate', value=0)
        self.check_btn.config(state='normal')
        self.status.config(text=f'Check-up failed: {e}')
        if not quiet:
            messagebox.showerror('GearSwap Doctor', f'The check-up failed:\n{e}')

    def daily(self, opening=False):
        """Once an hour: a check-up when the last one is a day old. Never when the window opens (his report 2026-11-05: "the check now seems to always
        automatically run ... its already storing the previous sets"): the saved report is shown, and Check now is his to click."""
        r = self.report
        if self.cfg.get('daily', True):
            if opening:
                if r and time.time() - r['time'] > 24 * 3600 and not self.busy:
                    self.status.config(text=f"Showing the check-up from {ago(r['time'])}. Click Check now when you want a new one.")
            elif not self.busy and (not r or time.time() - r['time'] > 24 * 3600):
                self.run_check(quiet=True)
            if updater.due():
                threading.Thread(target=self._ws_check_bg, daemon=True).start()
        self.after(3600 * 1000, self.daily)

    # ------------------------------------------------------------------ applying
    def apply(self):
        if not self.ticked:
            messagebox.showinfo('GearSwap Doctor', 'Nothing ticked. Click the box in front of a misspelled item (Problems) '
                                                   'or an upgrade (Upgrades) first.')
            return
        by_file = {}
        for row in self.ticked:
            path, edit = self.rows[row]
            by_file.setdefault(path, []).append(edit)
        self._apply(by_file)

    def _apply(self, by_file):
        # (an upgrade from an older report can still ask for ammo that takes a gun off)
        items = self.items or checks.Items()
        by_file = {p: twice.drop_clashes(job_rules.safe_edits(checks.job_of(p), e, items)) for p, e in by_file.items()}
        by_file = {p: e for p, e in by_file.items() if e}
        if not by_file:
            return False
        lines = []
        for path, edits in by_file.items():
            lines.append(os.path.basename(path) + ':')
            for e in edits:
                lines.append(f'   {e[1]} -> {e[2]}' if e[0] in ('rename', 'rename_key') else f'   new set {e[2]}' if e[0] == 'add'
                             else f'   new set {e[1]}' if e[0] == 'new' else f'   {e[1]}: HP order' if e[0] == 'priority'
                             else '   ' + fixer.setting_text(e[1], e[2]) if e[0] == 'setting'
                             else '   ' + features.edit_text(e) if e[0] == 'feature'
                             else f'   {e[1]}: ' + ', '.join(f'{k} {fixer.item_text(v)}' for k, v in e[2].items()))
        if not self.confirm_changes(by_file):
            return False
        out, written = [], {}
        for path, edits in by_file.items():
            try:
                try:
                    exp = self._read_sha(path)
                    bk, done, failed = fixer.apply(path, edits, expect=exp) if exp else fixer.apply(path, edits)
                except fixer.StaleError:
                    # (Gearswap Lab's idea, 2026-12-22: the file changed after the check-up read it - his own edit in Notepad, or another
                    # program. Ask before writing over it; the suggestions came from the old file.)
                    if not self._ask_stale(path):
                        out.append(f'{os.path.basename(path)}: not changed - it was changed after the check-up (click Check now)')
                        continue
                    bk, done, failed = fixer.apply(path, edits)
                out.append(f"{os.path.basename(path)}: {len(done)} changed" + (f", {len(failed)} skipped: " + '; '.join(failed) if failed else ''))
                written[path] = [e for e in edits if not any(str(e[1]) in f for f in failed)]
            except fixer.EditError as e:
                out.append(f'{os.path.basename(path)}: not changed - {e}')
        messagebox.showinfo('GearSwap Doctor', '\n'.join(out) + '\n\nIn game: //gs reload (or change job) to use the new sets.')
        self._files_changed(written)
        return True

    def _report_entry(self, path):
        key = os.path.normcase(os.path.abspath(path))
        for f in (self.report or {}).get('files', []):
            if os.path.normcase(os.path.abspath(f.get('path', ''))) == key:
                return f
        return None

    def _read_sha(self, path):
        """The fingerprint the file should have now: as the check-up read it, plus the Doctor's own changes since (None: an old
        report, or a file the check-up didn't read - no check)."""
        self._own_changes_seen()
        f = self._report_entry(path)
        return f.get('sha') if f else None

    def _own_changes_seen(self):
        """The Doctor's own changes are no reason to ask before the next Apply: the report follows the Doctor's own writes from what
        the check-up read. A change from outside (Notepad), or a backup put back, still asks."""
        seen = False
        for f in (self.report or {}).get('files', []):
            old = f.get('sha')
            if not old:
                continue
            new = fixer.own_change(f.get('path', ''), old)      # (only the Doctor's own writes; a put-back backup is not one of them)
            if new != old:
                f['sha'] = new
                seen = True
        if seen and self.report.get('character'):           # (kept for next time the window opens too)
            try:
                with open(os.path.join(doctor.DATA, f"report_{self.report['character']}.json"), 'w', encoding='utf-8') as fh:
                    json.dump(self.report, fh, indent=1)
            except OSError:
                pass

    def _ask_stale(self, path):
        if getattr(self, 'auto_stale', None) is not None:              # (the tests answer for the user)
            return self.auto_stale
        when = ago((self.report or {}).get('time'))
        return messagebox.askyesno('GearSwap Doctor', f'{os.path.basename(path)} was changed after the check-up read it ({when}) - '
                                   'by you in a text editor, or by another program.\n\nThe suggestions were worked out from the old file. '
                                   'Click No, then Check now, to get fresh ones (safest).\n\nChange it anyway? (A backup is made first.)',
                                   icon='warning')

    def _files_changed(self, by_file=None):
        """His request 2026-11-11: "after i save a set or add it to the gearswap the program seems to do an entire recheck of the files, i do not want that to
        be automatic i want to be able to decide when that happens". No check-up here: the files are read again when needed, the upgrades just written
        come off the lists, and the status line says the rest of the check-up is from before (Check now when he wants it)."""
        self.loaded.clear()
        self._own_changes_seen()
        r = self.report
        if r and by_file:
            done = {(os.path.normcase(path), e[1]) for path, edits in by_file.items() for e in edits if e[0] in ('slots', 'priority')}
            fed = {(os.path.normcase(path), tuple(e[1:3])) for path, edits in by_file.items() for e in edits if e[0] == 'feature'}
            changed = {}                         # ({(file, set): the slots written}: the 'worn twice' lines those settle)
            for path, edits in by_file.items():
                for e in edits:
                    if e[0] == 'slots':
                        changed.setdefault((os.path.normcase(path), e[1]), set()).update(e[2])
            for f in r.get('files', []):
                key = os.path.normcase(f.get('path', ''))
                if f.get('upgrades'):
                    f['upgrades'] = [u for u in f['upgrades'] if (key, u.get('set')) not in done]
                if f.get('hp_order'):
                    f['hp_order'] = {k: v for k, v in f['hp_order'].items() if (key, k) not in done}
                f['problems'] = [p for p in f.get('problems', []) if not (p['kind'] == 'twice' and twice.touched(p, changed.get((key, p['sets'][0]))))
                                 and not (p['kind'] == 'feature' and (key, tuple(p['edit'][1:3])) in fed)]
            self.rows, self.ticked, self.info = {}, set(), {}
            for fill in (self.fill_jobs, self.fill_overview, self.fill_problems, self.fill_upgrades):
                try:
                    fill()
                except Exception:
                    pass
            self._update_tick_label()
        self._stale = True
        self.status.config(text='Your files changed. The check-up results are from before the change: click Check now when you want them updated.')

    def _slot_gains(self):
        """{(file, set, slot): damage change of that slot alone}: the check-up's weapon skill upgrades and the last "every weapon skill" build."""
        out = dict(getattr(self, '_ws_gains', {}) or {})
        for f in (self.report or {}).get('files', []) if getattr(self, 'report', None) else []:
            for u in f.get('upgrades', []):
                for slot, g in (u.get('slot_gain') or {}).items():
                    out.setdefault((f['path'], u['set'], slot), g)
        return out

    def confirm_changes(self, by_file):
        """A clear list of exactly what will change, before anything is written. True = go ahead."""
        w = tk.Toplevel(self)
        w.title('Change these GearSwap files?')
        w.geometry('900x480')
        w.transient(self)
        n = sum(len(e[2]) if e[0] in ('slots', 'new', 'priority') else len(e[3]) if e[0] == 'add' else 1 for edits in by_file.values() for e in edits)
        ttk.Label(w, text=f'{n} change(s) in {len(by_file)} file(s):', font=('Segoe UI', 11, 'bold')).pack(anchor='w', padx=10, pady=(10, 4))
        frame = ttk.Frame(w)
        frame.pack(fill='both', expand=True, padx=10)
        t = ttk.Treeview(frame, columns=('set', 'slot', 'now', 'new', 'dmg'), show='tree headings')
        gains = self._slot_gains()
        for c, h, wd in (('#0', 'File', 170), ('set', 'Set / name', 230), ('slot', 'Slot', 55), ('now', 'Now', 160), ('new', 'Becomes', 180),
                         ('dmg', 'Damage', 80)):
            t.heading(c, text=h)
            t.column(c, width=wd, anchor='w')
        sb = ttk.Scrollbar(frame, orient='vertical', command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        for path, edits in by_file.items():
            for e in edits:
                if e[0] == 'rename':
                    t.insert('', 'end', text=os.path.basename(path), values=('misspelled name (every set)', '', e[1], e[2]))
                elif e[0] == 'rename_key':
                    t.insert('', 'end', text=os.path.basename(path), values=('set name GearSwap never uses', '', e[1], e[2]))
                elif e[0] == 'add':
                    for slot, new in e[3].items():
                        t.insert('', 'end', text=os.path.basename(path), values=(e[2] + '  (new set)', slot, '', fixer.item_text(new)))
                elif e[0] == 'new':
                    old_ = getattr(self, '_ws_new_now', {}).get((path, e[1]), {})
                    for slot, new in e[2].items():
                        g = gains.get((path, e[1], slot))
                        t.insert('', 'end', text=os.path.basename(path), values=(e[1] + '  (new set)', slot, fixer.item_text(old_.get(slot, '')),
                                                                                 fixer.item_text(new), '' if g is None else f'{g:+,.0f}'))
                elif e[0] == 'setting':                 # (a GSD library switch: one key of the file's gsd_settings)
                    now = self._switch_now.get((path, e[1]), '(the default)') if hasattr(self, '_switch_now') else ''
                    t.insert('', 'end', text=os.path.basename(path), values=('library switch (gsd_settings)', e[1], now,
                                                                             '(the default)' if e[2] is None else e[2]))
                elif e[0] == 'feature':                 # (one option of the features block)
                    t.insert('', 'end', text=os.path.basename(path), values=('feature: ' + features.BY_KEY[e[1]]['title'], '', features.option_title(e[1], e[2]),
                                                                             features.value_text(e[3])))
                elif e[0] == 'priority':
                    cur = self.set_gear(path, e[1]) if path in self.loaded or os.path.exists(path) else {}
                    for slot, n in sorted(e[2].items(), key=lambda x: -x[1]):
                        t.insert('', 'end', text=os.path.basename(path), values=(e[1] + '  (HP order)', slot, cur.get(gs_slot(slot) or slot, ''), f'same, priority={n}'))
                else:
                    cur = self.set_gear(path, e[1]) if path in self.loaded or os.path.exists(path) else {}
                    for slot, new in e[2].items():
                        g = gains.get((path, e[1], slot))
                        t.insert('', 'end', text=os.path.basename(path), values=(e[1], slot, cur.get(slot, ''), fixer.item_text(new),
                                                                                 '' if g is None else f'{g:+,.0f}'))
        ttk.Label(w, text='Each file is backed up first ("Undo last change" puts it back). A change that would stop a file from '
                          'loading is refused. In game: //gs reload afterwards.', foreground='#555', wraplength=860).pack(anchor='w', padx=10, pady=6)
        res = {'ok': False}
        bar = ttk.Frame(w)
        bar.pack(pady=(0, 10))
        ttk.Button(bar, text=f'Change {n}', style='Big.TButton', command=lambda: (res.update(ok=True), w.destroy())).pack(side='left', padx=6)
        ttk.Button(bar, text='Cancel', command=w.destroy).pack(side='left', padx=6)
        if getattr(self, 'auto_confirm', None) is not None:          # (the tests answer for the user)
            w.after(50, lambda: (res.update(ok=self.auto_confirm), w.destroy()))
        w.grab_set()
        self.wait_window(w)
        return res['ok']

    def undo(self):
        folders = sorted(f for f in glob.glob(os.path.join(self._backups(), '*'))
                         if os.path.isdir(f) and not f.endswith(('_undone', fixer.PUT_BACK)))
        if not folders:
            messagebox.showinfo('GearSwap Doctor', 'No backups to put back.')
            return
        last = folders[-1]
        files = fixer.backup_files(last)
        if not messagebox.askyesno('GearSwap Doctor', 'Put back the files from ' + os.path.basename(last) + '?\n\n' + '\n'.join(files)):
            return
        self._put_back(last, files)
        shutil.move(last, last + '_undone')
        self.loaded.clear()
        messagebox.showinfo('GearSwap Doctor', 'Put back: ' + ', '.join(files))
        self._files_changed()

    # ------------------------------------------------------------------ wsdist version
    def show_ws(self):
        st = updater.state()
        latest = st.get('latest') or {}
        txt = f"this copy {st.get('date', '?')}"
        if latest.get('newer'):
            txt += f"  -  newer on GitHub: {latest['date']} ({latest['message']})"
            self.ws_btn.config(text='Update wsdist', command=self.ws_update)
        else:
            txt += f"  -  up to date (looked {ago(st.get('checked'))})"
            self.ws_btn.config(text='Check for a wsdist update', command=self.ws_check)
        self.ws_label.config(text=txt)
        if hasattr(self, 'wsdist_label'):
            self.wsdist_label.config(text=('wsdist: ' + txt) if updater.installed() else 'wsdist: not downloaded yet')

    def _ws_check_bg(self):
        try:
            updater.check()
        except Exception:
            pass
        self.after(0, self.show_ws)

    def ws_check(self):
        try:
            updater.check()
        except Exception as e:
            messagebox.showerror('GearSwap Doctor', f"Couldn't reach GitHub: {e}")
        self.show_ws()

    def ws_update(self):
        if not messagebox.askyesno('GearSwap Doctor', 'Download the newest wsdist source files from GitHub '
                                   '(github.com/IzaKastra/wsdist_beta, about 1.5 MB) and merge them with this copy '
                                   '(your Blue Magic additions are kept)?'):
            return

        def work():
            try:
                merged, kept = updater.update(log=lambda m: self.after(0, lambda: self.ws_label.config(text=m)))
                msg = f'wsdist updated: {len(merged)} files.' + (f"\nKept this copy's version (couldn't merge): {', '.join(kept)}" if kept else '')
            except Exception as e:
                msg = f'The update failed: {e}'
            self.after(0, lambda: (messagebox.showinfo('GearSwap Doctor', msg), self.show_ws()))
        threading.Thread(target=work, daemon=True).start()


def open_folder(path):
    """In the file manager: Explorer on Windows, whatever the desktop uses on Linux."""
    if os.name == 'nt':
        os.startfile(path)
    else:
        import subprocess
        subprocess.Popen(['xdg-open', path])


def selftest(out_path):
    """GSD_SELFTEST=<file>: the exe checks itself without a window (the build script runs it): Windower found, items
    read, wsdist downloaded and loaded, one real check-up with wsdist. Writes the results as JSON."""
    out = {'frozen': paths.FROZEN, 'app': paths.APP, 'windower': paths.WINDOWER}
    try:
        # (what needs no Windower: Lua and the shared features code are really in the build - the Linux build checks these on GitHub)
        out['lua'] = features.simulate_src('function get_sets() sets.idle = {head="Nyame Helm"} end\n' + features.render({'haste': {'on': True, 'tell': 'Never', 'spell': 'Haste II',
                                           'song': 7, 'geo': 40, 'blu_dw': 25}}), 'Selftest_WAR.lua', features.engine_source())
        out['items'] = len(checks.Items().by_id)
        if not updater.installed():
            updater.update(log=lambda m: None)
        out['wsdist'] = updater.installed()
        import wsdist_runner as W
        out['enemies'] = len(W.enemies())
        chars = characters()
        out['characters'] = len(chars)
        for who in chars:
            files = [f for f in doctor.files_for(who) if checks.job_of(f) in ('BLU', 'PLD', 'WAR', 'SAM', 'DRK', 'THF', 'DNC', 'COR')]
            if files and checks.load_bags(who):
                rep = doctor.checkup(who, files=files[:1], buffs='party')
                f = rep['files'][0]
                out['checkup'] = {'buffs': rep['buffs_text'], 'sets': f['sets'], 'problems': len(f['problems']), 'upgrades': len(f['upgrades']),
                                  'tp_sets': [(u['ws'], u.get('now'), u.get('best')) for u in f['upgrades'] if u.get('kind') == 'tp'],
                                  'job_sets': len(f.get('job_judged', [])), 'job_coverage': f.get('job_coverage', ''),
                                  'errors': [u['error'] for u in f['upgrades'] if 'error' in u][:3]}
                break
        # the features (Add features): every one of them on a real file, in the stand-in GearSwap
        conf = {f['key']: dict(features.defaults(f, [], []), on=True) for f in features.FEATURES}
        for who in chars:
            fs = doctor.files_for(who)
            if fs:
                out['features'] = {'count': len(features.FEATURES), 'file_sets': len(gs_loader.load(fs[0]).sets),
                                   'errors': features.simulate(fs[0], conf)[:3]}
                break
        # healing: every healing set of the first file that has any, built from the item list (no bags needed for the test)
        data = healing.ItemData()
        for who in chars:
            for f in doctor.files_for(who):
                ld = gs_loader.load(f)
                found = healing.find_sets(ld)
                if found:
                    job = checks.job_of(f) or 'WHM'
                    base = healing.defaults(job, 'WAR')
                    x = found[0]
                    cur = healing.set_to_gear(x['gear'], checks.Items(), data)
                    v, _ = healing.evaluate(x['kind'], cur, base, healing.spell_for_set(x['kind'], x['path'], job, 'WAR'))
                    out['healing'] = {'sets': len(found), 'first': x['kind'], 'value': v, 'texts': len(data.text), 'base': base['MND']}
                    break
            if 'healing' in out:
                break
        # nukes (magic.py): a blue spell (the Doctor's own maths: wsdist as downloaded has none) and a black one, with one staff
        try:
            items_ = checks.Items()
            staff = {'main': W.pick_variant(W.entries_for('Marin Staff +1', items_, W.gear_index()))}
            out['magic'] = {'Spectral Floe': magic.value('BLU', 'WAR', 'Spectral Floe', staff),
                            'Thunder VI burst': magic.value('BLM', 'RDM', 'Thunder VI', staff, opts={'burst': True})}
        except Exception as e:
            out['magic'] = f'error: {e}'
        try:
            gs = progression.goals('BLU', {})
            out['progression'] = {g['key']: g['total'] for g in gs}
        except Exception as e:
            out['progression'] = f'error: {e}'
        out['ok'] = True
    except Exception as e:
        import traceback
        out['ok'] = False
        out['error'] = traceback.format_exc()
    json.dump(out, open(out_path, 'w', encoding='utf-8'), indent=1)


def main():
    if os.environ.get('GSD_SELFTEST'):
        selftest(os.environ['GSD_SELFTEST'])
        return
    # its own taskbar button and icon (not Python's)
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('GearSwapDoctor.App')
    except Exception:
        pass
    App().mainloop()


if __name__ == '__main__':
    main()
