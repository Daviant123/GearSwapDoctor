"""
GSD-Include, GearSwap Doctor's own GearSwap library (GSD_LIBRARY_PROMPT.md): where its files are and how the Doctor installs them.

The library's source is gearcheck\\library (GSD-Include.lua and the gsd\\ folder); the exe carries a copy. install() puts it in GearSwap's
data folder - only when it's missing or older (GSD_VERSION), never over a newer one. Job files and <Name>_<JOB>_rules.lua files are the
player's own and are never touched.
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENTRY = 'GSD-Include.lua'


def folder():
    """The library's source files (the exe's copy when it's the exe)."""
    base = getattr(sys, '_MEIPASS', HERE)
    for f in (os.path.join(base, 'library'), os.path.join(HERE, 'library')):
        if os.path.exists(os.path.join(f, ENTRY)):
            return f
    raise FileNotFoundError('library\\' + ENTRY)


def version_of(text):
    m = re.search(r'GSD_VERSION\s*=\s*(\d+)', text or '')
    return int(m.group(1)) if m else 0


def files(src=None):
    """[(relative path, full path)] of every library file."""
    src = src or folder()
    out = []
    for root, _dirs, names in os.walk(src):
        for n in names:
            if n.endswith('.lua'):
                full = os.path.join(root, n)
                out.append((os.path.relpath(full, src).replace('\\', '/'), full))
    return sorted(out)


def installed_version(gs_data):
    try:
        return version_of(open(os.path.join(gs_data, ENTRY), encoding='utf-8').read())
    except OSError:
        return 0


def install(gs_data=None):
    """Copy the library into GearSwap's data folder when it's missing or older. Returns (installed version, copied files)."""
    import paths
    gs_data = gs_data or paths.gs_data()
    src = folder()
    new = version_of(open(os.path.join(src, ENTRY), encoding='utf-8').read())
    have = installed_version(gs_data)
    if have > new:
        return have, []
    copied = []
    for rel, full in files(src):
        dst = os.path.join(gs_data, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            same = open(dst, encoding='utf-8').read() == open(full, encoding='utf-8').read()
        except OSError:
            same = False
        if not same:
            shutil.copyfile(full, dst)
            copied.append(rel)
    return new, copied


JOB_NAMES = {'war': 'Warrior', 'mnk': 'Monk', 'whm': 'White Mage', 'blm': 'Black Mage', 'rdm': 'Red Mage', 'thf': 'Thief', 'pld': 'Paladin',
             'drk': 'Dark Knight', 'bst': 'Beastmaster', 'brd': 'Bard', 'rng': 'Ranger', 'sam': 'Samurai', 'nin': 'Ninja', 'drg': 'Dragoon',
             'smn': 'Summoner', 'blu': 'Blue Mage', 'cor': 'Corsair', 'pup': 'Puppetmaster', 'dnc': 'Dancer', 'sch': 'Scholar',
             'geo': 'Geomancer', 'run': 'Rune Fencer'}
KEY_WORDS = {'^': 'Ctrl+', '!': 'Alt+', '@': 'Win+'}


def _key(k):
    """'^f9' -> 'Ctrl+F9', '!`' -> 'Alt+`'."""
    mods = ''
    while len(k) > 1 and k[0] in KEY_WORDS:
        mods, k = mods + KEY_WORDS[k[0]], k[1:]
    return mods + k.upper()


def guide(src=None):
    """GUIDE.md: the keys and commands every file has, then each job's own keys and sets - read from the library's own files (the job
    modules' notes at their top), so the page is never out of date."""
    import re
    src = src or folder()
    rules = open(os.path.join(src, 'gsd', 'rules.lua'), encoding='utf-8').read()
    common = re.findall(r"\{'([^']+)',\s*'([^']+)'\}", rules.split('gsd.keys = {')[1].split('\n}')[0])
    out = ['# GSD-Include: the keys and sets for every job', '',
           "GearSwap Doctor's own GearSwap library. A job file is its sets and a few settings; the library does the rest. "
           'In game, `//gs c help` lists the keys and `//gs c show` says which set is on and why. (This page is made from the library\'s own '
           'files: GearSwap Doctor writes it.)', '',
           '## Every job', '', '| Key | Does |', '|---|---|']
    out += [f'| {_key(k)} | `//gs c {c}` |' for k, c in common]
    out += ['', 'Also: the on-screen box (click a mode to change it, right click back, drag it; `//gs c hud` hides it), your modes kept for '
            'next time, content sets (`sets.idle.Sortie`, `sets.engaged.Odyssey` ...) worn by themselves in that zone (`//gs c set Content None` '
            'stops it), `sets.Kiting` while running idle, Doom / charm / Reraise warnings.', '',
            "A press that can't go off (on recast, no MP, under 1000 TP, silenced, amnesia, asleep) changes no gear and the chat says why.", '',
            'While somebody casts on you: `sets.Cure_Received` (under 75% HP), `sets.Phalanx_Received` (Phalanx II), `sets.Refresh_Received`, '
            '`sets.Sheltered` (Protect / Shell); weapons never change. In a Reive: `sets.Reive`, or the Reive neck you own.', '',
            'A nuke, -ga, helix or Ninjutsu nuke on recast or short of MP casts the next tier down that is ready (Stone V -> Stone IV). '
            '`//gs c nuke | ga | ja | helix | storm | ninjutsu [target]`: the best ready tier of your element (Win+F11 on BLM / SCH / RDM / '
            'GEO / NIN / DRK, `//gs c cycle Element`); after a skillchain on your target the element turns to one that bursts it. '
            '`sets.Obi` also on cures, Drain and Aspir on their day / in their weather. Scholar: `sets.precast.FC.Grimoire` for white '
            'magic under Light Arts, black magic under Dark Arts. A chat line when your food wears off; paralyzed with a Remedy in your '
            'inventory: it is used. A few seconds after loading, one chat line names the pieces your sets use that sit in a safe, storage '
            'or other bag GearSwap can\'t reach (`//gs c gearcheck`). `//gs c lock ranged` (Win+F12 on COR / RNG) keeps your gun or bow.', '',
            '**Ideas from other games** (each can be turned off in `gsd_settings`): after every swap the gear you really wear is checked; '
            'a piece that did not go on gets one red line and a "Gear not on" line in the box (`//gs c fix`, `verify = false`). A slot '
            'can list stand-ins: `head = {"Nyame Helm", "Malignance Chapeau"}` wears the first you can reach (`stand_in = false`). '
            '"Buffs down" in the box while food, Reraise, Haste or a job buff you keep up is missing; `//gs c ready` lists them (`watch = false`). '
            'Recast row for your job\'s key abilities, with a sound if you put a `data/gsd/ready.wav` there (`recasts = false`, `chime = false`). '
            '`//gs c diff <set>` and `//gs c saveset <set>` + `confirm`: save what you wear into a set, kept in `<Name>_<JOB>_saved.lua` '
            '(your job file is never written; `saveset = false`). A warning when you engage with a slip-up (Kiting on, a slot locked, '
            'dual wield weapons on a sub job without it ...; `engage_check = false`). `//gs c alert add <move> [set]`: a big warning and that '
            'set while a monster readies the move (off until `alerts = true`). `//gs c preview <set>`: what a set would put on, nothing '
            'equipped. `//gs c hits`: the last hits on you and the set you wore; on death by itself (`recap = false`). `//gs c report`: '
            'weapon skill average by set, buff uptime, kill time (`report_auto = true`: after each fight). Low-stock line for ninja tools, '
            'Echo Drops, Remedy, Holy Water, Reraise items (`stock = false`, or your own amounts). Party line: your other characters\' TP, '
            'HP and missing buffs in the box (off until `party_line = true` or `//gs c partyline`). `//gs c loadout <name>`: modes, macros, lockstyle and BLU spells at once '
            '(`loadouts = {...}`). Resist memory: the box says what the monster you target resisted (`resists = false`). '
            'GearSwap Doctor\'s haste and accuracy news goes in the box, not the chat, when the box is on.', '',
            'Settings (`gsd_settings = {...}` in the job file): `modes = {OffenseMode = {...}}`, `macro = {book = 1, page = 1}`, '
            '`lockstyle = 3`, `hud = false`, `remember_modes = false`, `auto_move = false`, `press_guard = false`, `received = false`, `received_hp = 75`, `reive = false`, `auto_dismiss = false` (no Full Circle / Release before a new Geo- bubble or avatar), `step_down = false`, `burst_element = false`, `obi_heals = false`, `grimoire = false`, `food_warn = false`, `remedy = false`, `gear_check = false`, `content = \'None\'`, `keys = {{\'^`\', \'cycle X\'}}`, '
            '`auto = false` (or `auto = {DefenseMode = false}`).',
            '', '**Auto** (every mode starts on it): Fight steps up to Acc when you miss (under 85%) and back down when you hit everything; '
            'Weapon skill follows it; Damage taken and Idle go DT while a monster hits you, under 60% / 75% HP or in content; Idle goes '
            'Refresh under 70% MP; Casting goes Resistant after your target resists you (SIRD while hit); Defense goes on under 35% HP '
            'while hit and off over 70%; Magic burst is on 9 s after a skillchain on your target; Treasure Hunter is on until you have hit '
            'your target once; Kiting is on while you run. A key or click picks by hand; after the last value comes Auto again.',
            '', 'Your own extra rules can go in `<Name>_<JOB>_rules.lua`: `user_precast(spell, map, ev)`, `user_midcast`, `user_aftercast`, '
            '`user_idle(set)`, `user_melee(set)`, `user_buff_change(buff, gain)`, `user_command(args)`.', '']
    for f in sorted(os.listdir(os.path.join(src, 'gsd', 'jobs'))):
        if not f.endswith('.lua'):
            continue
        text = open(os.path.join(src, 'gsd', 'jobs', f), encoding='utf-8').read()
        head = []
        for line in text.splitlines():
            if not line.startswith('--'):
                break
            head.append(line[2:].strip())
        while len(head) > 1 and head[0] and not head[0].endswith(':'):   # (a first note that runs onto the next line)
            head[0:2] = [head[0] + ' ' + head[1]]
        first = head[0] if head else ''
        first = re.sub(r'^[\w ]+\(GSD-Include\)\.\s*', '', first)
        out += [f'## {JOB_NAMES.get(f[:-4], f[:-4].upper())} ({f[:-4].upper()})', '']
        if first:
            out.append(first)
        keys = re.findall(r"\{'([^']+)',\s*'([^']+)'\}", text.split('keys = {')[1].split('}},')[0] + '}}') if 'keys = {' in text else []
        if keys:
            out.append('')
            out += [f'- {_key(k)}: `//gs c {c}`' for k, c in keys]
        rest = []
        for h in head[1:]:
            if not h:
                continue
            if rest and not h.startswith(('sets.', '(')) and not rest[-1].endswith(':'):
                rest[-1] += ' ' + h          # (a note that runs onto the next comment line)
            else:
                rest.append(h)
        if rest:
            out += [''] + [f'- {h}' for h in rest]
        out.append('')
    return '\n'.join(out)


def write_guide(src=None):
    p = os.path.join(src or folder(), 'GUIDE.md')
    open(p, 'w', encoding='utf-8', newline='\n').write(guide(src))
    return p


def uses_library(gs_data):
    """GearSwap files in that folder that are on GSD-Include."""
    out = []
    try:
        names = os.listdir(gs_data)
    except OSError:
        return out
    for n in names:
        if n.lower().endswith('.lua') and n != ENTRY:
            try:
                with open(os.path.join(gs_data, n), encoding='utf-8', errors='replace') as f:
                    if re.search(r"""include\(\s*['"]GSD-Include""", f.read()):
                        out.append(n)
            except OSError:
                pass
    return sorted(out)


def ensure(gs_data=None):
    """For a new player (or after an update): when a file in GearSwap's data folder is on GSD-Include, make sure the library is there and
    whole (missing files put back, an older one updated). Returns (files on the library, files copied)."""
    import paths
    gs_data = gs_data or paths.gs_data()
    users = uses_library(gs_data)
    if not users:
        return users, []
    return users, install(gs_data)[1]
