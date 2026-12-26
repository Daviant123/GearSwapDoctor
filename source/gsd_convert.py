"""
"Move this file to the library": a GearSwap file (Mote, Selindrile, or his own style) as a GSD-Include file (GSD_LIBRARY_PROMPT.md,
step 2, 2026-11-29). Every set and augment is kept; set names are moved to the library's (the usual GearSwap names) where the style
names them differently; modes, weapons and the macro page are carried over; the GearSwap Doctor features block is copied as it is.
Code the library can't run (the old file's own functions) is NOT copied: it's listed in the report, so nothing is dropped silently.

convert(path) -> {'text': the new file, 'report': [lines], 'out': where it should go (<Name>_<JOB>_gsd.lua beside it), 'sets': n}
The original file is never changed: the new one has its own name, and //gs load <name> switches between them.
"""
import os
import re

import checks
import fixer
import gs_create
import gs_loader

STYLES = ('mote', 'selindrile', 'blu_custom', 'custom')
HOOKS = {'get_sets', 'init_gear_sets', 'user_setup', 'job_setup', 'user_unload', 'file_unload', 'select_default_macro_book',
         'set_lockstyle', 'precast', 'midcast', 'aftercast', 'status_change', 'buff_change', 'self_command', 'pet_midcast',
         'pet_aftercast', 'pet_change', 'sub_job_change',
         # (Mote's and Selindrile's hooks: the library does their job)
         'job_precast', 'job_post_precast', 'job_midcast', 'job_post_midcast', 'job_aftercast', 'job_post_aftercast', 'job_buff_change',
         'job_state_change', 'job_handle_equipping_gear', 'job_update', 'job_self_command', 'job_get_spell_map', 'job_status_change',
         'job_pet_midcast', 'job_pet_change', 'job_sub_job_change', 'customize_idle_set', 'customize_melee_set', 'job_customize_idle_set',
         'job_customize_melee_set', 'display_current_job_state', 'get_custom_wsmode', 'user_job_setup', 'user_job_buff_change'}


def style_of(src):
    if re.search(r"include\(\s*['\"]Mote-Include", src):
        return 'mote'
    if re.search(r'sets\.BlueMagic\b', src) and re.search(r'sets\.TP\b', src):
        return 'blu_custom'
    if re.search(r'^function\s+user_setup\s*\(', src, re.M) and re.search(r'state\.Weapons\s*:\s*options', src):
        return 'selindrile'
    if re.search(r'^function\s+user_setup\s*\(', src, re.M) and not re.search(r'^function\s+get_sets\s*\(', src, re.M):
        return 'selindrile'
    return 'custom'


# his own Blue Mage style (MyChar_BLU.lua) -> the library's names
BLU_RENAME = [
    (r'^sets\.TP\.Standard$', 'sets.engaged'), (r'^sets\.TP\.(.+)$', r'sets.engaged.\1'),
    (r'^sets\.Idle\.Standard$', 'sets.idle'), (r'^sets\.Idle\.(.+)$', r'sets.idle.\1'),
    (r'^sets\.WS$', 'sets.precast.WS'), (r'^sets\.WS(.*)$', r'sets.precast.WS\1'),
    (r'^sets\.JA\.AzureLore$', 'sets.precast.JA["Azure Lore"]'), (r'^sets\.JA\.ChainAffinity$', 'sets.buff["Chain Affinity"]'),
    (r'^sets\.JA\.BurstAffinity$', 'sets.buff["Burst Affinity"]'), (r'^sets\.JA\.Efflux$', 'sets.buff.Efflux'),
    (r'^sets\.JA\.Diffusion$', 'sets.buff.Diffusion'), (r'^sets\.JA\.(.+)$', r'sets.precast.JA.\1'),
    (r'^sets\.precast\.FC\.Blue$', 'sets.precast.FC["Blue Magic"]'), (r'^sets\.precast\.FC\.Standard$', 'sets.precast.FC'),
    (r'^sets\.BlueMagic\.(.+)$', r'sets.midcast.\1'),
    (r'^sets\.Utility\.Weather$', 'sets.Obi'), (r'^sets\.Utility\.Stoneskin$', 'sets.midcast.Stoneskin'),
    (r'^sets\.Utility\.Phalanx$', 'sets.midcast.Phalanx'), (r'^sets\.Utility\.MB$', 'sets.MagicBurst'),
    (r'^sets\.Utility\.Steps$', 'sets.precast.Step'), (r'^sets\.Utility\.(.+)$', r'sets.\1'),
    (r'^sets\.Defense\.DT$', 'sets.defense.PDT'), (r'^sets\.Defense\.Status$', 'sets.defense.MEVA'), (r'^sets\.Defense\.(.+)$', r'sets.defense.\1'),
    (r'^sets\.TH$', 'sets.TreasureHunter'),
]


def new_name(path, style):
    if style == 'blu_custom':
        for rx, rep in BLU_RENAME:
            if re.match(rx, path):
                return re.sub(rx, rep, path)
    return path


def _in_file(path, src):
    """The set is made in this file (not in <Name>-Globals / -Items, which the library loads by itself)."""
    # (quotes and escaped apostrophes written any way: sets.precast.WS['Rudra\'s Storm'] is sets.precast.WS["Rudra's Storm"])
    def flat(s):
        return s.replace('\\', '').replace("'", '').replace('"', '')
    norm, p = flat(src), flat(path)
    if p in norm:
        return True
    last = re.split(r'[.\[\]"]+', p.rstrip('"]'))[-1]
    return bool(last) and (re.search(r'\b' + re.escape(last) + r'\s*=\s*(\{|set_combine)', norm) is not None or f'[{last}]' in norm)


SLOT_NAME = {'left_ear': 'ear1', 'right_ear': 'ear2', 'left_ring': 'ring1', 'right_ring': 'ring2', 'ranged': 'range', 'lear': 'ear1',
             'rear': 'ear2', 'lring': 'ring1', 'rring': 'ring2'}


def _item(g):
    a = [x for x in (g.get('augments') or []) if x]
    return {'name': g['name'], 'augments': a} if a else g['name']


def _lua_list(vals):
    return ', '.join("'" + str(v).replace("'", "\\'") + "'" for v in vals)


def _modes(src, style):
    """{state name: [values]} from the file."""
    out = {}
    for name, vals in re.findall(r'state\.(\w+)\s*:\s*options\(([^)]*)\)', src):
        out[name] = re.findall(r"['\"]([^'\"]+)['\"]", vals)
    if style == 'blu_custom':
        m = re.search(r'\btp\s*=\s*\{\s*list\s*=\s*\{([^}]*)\}', src)
        if m:
            out['OffenseMode'] = ['Normal' if v == 'Standard' else v for v in re.findall(r"'([^']+)'", m.group(1))]
        m = re.search(r'\bidle\s*=\s*\{\s*list\s*=\s*\{([^}]*)\}', src)
        if m:
            out['IdleMode'] = ['Normal' if v == 'Standard' else v for v in re.findall(r"'([^']+)'", m.group(1))]
        m = re.search(r'\bws\s*=\s*\{\s*list\s*=\s*\{([^}]*)\}', src)
        if m:
            out['WeaponskillMode'] = re.findall(r"'([^']+)'", m.group(1))
    out.pop('Weapons', None)                        # (the library makes it from sets.weapons)
    return out


def _blue_groups(src):
    """His Blue Mage spell groups (MyChar_BLU.lua spell_groups) as gsd_settings.blue_groups."""
    m = re.search(r'local\s+spell_groups\s*=\s*\{(.*?)\n\}', src, re.S)
    if not m:
        return None
    out = []
    for g in re.finditer(r'\{\s*set\s*=\s*(nil|\'[^\']*\')\s*,\s*kind\s*=\s*\'(\w+)\'\s*,(.*?)\}', m.group(1), re.S):
        out.append({'set': None if g.group(1) == 'nil' else g.group(1).strip("'"), 'kind': g.group(2),
                    'spells': re.findall(r"'([^']+)'", g.group(3))})
    return out


FEATURES_RX = re.compile(r'-- ==== GearSwap Doctor features \(start\).*?-- ==== GearSwap Doctor features \(end\) ====', re.S)


def convert(path, character=None, owned=None):
    """owned: names (lower case) of what the character has, to leave out weapon choices he doesn't own; None reads his bags (Steward /
    findAll), or skips the check when there are none."""
    src = open(path, encoding='utf-8', errors='replace').read()
    style = style_of(src)
    base = os.path.basename(path)
    job = checks.job_of(base) or '?'
    who = character or base.split('_')[0]
    if owned is None:
        try:
            bags = checks.load_bags(who)
            if bags:
                items = checks.Items()
                owned = {(items.by_id[i]['en']).lower() for b, c in bags.items() if not str(b).startswith('_') for i in c if i in items.by_id}
                owned |= {(items.by_id[i]['enl']).lower() for b, c in bags.items() if not str(b).startswith('_') for i in c if i in items.by_id}
        except Exception:
            owned = None
    ld = gs_loader.load(path)
    report = [f'{base}: a {dict(mote="Mote", selindrile="Selindrile", blu_custom="his own Blue Mage", custom="custom")[style]} file, '
              f'{job}']
    if ld.error:
        return {'text': None, 'report': report + [f"it doesn't load, so it can't be moved: {ld.error}"], 'out': None, 'sets': 0}
    built, renamed, skipped_shared, empty = {}, [], [], []
    for s in ld.sets:
        p = s['path']
        if not _in_file(p, src):
            skipped_shared.append(p)
            continue
        if not s['gear']:
            empty.append(p)
            continue
        n = new_name(p, style)
        if n != p:
            renamed.append(f'{p} -> {n}')
        # (left_ear / right_ring ... are the same slots as ear1 / ring2: written the way the set writer knows, so none is lost)
        built[n] = {SLOT_NAME.get(slot, slot): _item(g) for slot, g in s['gear'].items()}
    # (Mote files often have no plain sets.idle, only sets.idle.Field for outside town: that one is the library's idle set)
    if 'sets.idle' not in built and 'sets.idle.Field' in built:
        built = {('sets.idle' if k == 'sets.idle.Field' else k): v for k, v in built.items()}
        report.append('sets.idle.Field is now sets.idle (the idle set outside town)')
    # weapons a Mote file picks with its own WeaponSet mode
    m = re.search(r"state\.WeaponSet\s*=\s*M\{[^}]*\}", src)
    if m and 'sets.weapons' not in ' '.join(built):
        for w in re.findall(r"'([^']+)'", m.group(0))[1:]:
            if w not in ('Weapon Set', 'Free', 'None') and w.replace(' ', '').isalnum():
                if owned is not None and w.lower() not in owned:
                    report.append(f"{w} was a weapon choice but isn't in {who}'s bags: no weapon set made for it")
                    continue
                built[f'sets.weapons.{w.replace(" ", "")}'] = {'main': w}
        report.append('its WeaponSet choices are now weapon sets (Ctrl+F8): the main hand only, as the old file put them on')
    modes = _modes(src, style)
    macro = re.search(r'set_macro_page\(\s*(\d+)\s*,\s*(\d+)\s*\)', src)
    groups = _blue_groups(src) if style == 'blu_custom' else None
    features = FEATURES_RX.search(src)
    funcs = sorted(set(re.findall(r'^\s*(?:local\s+)?function\s+([\w.:]+)\s*\(', src, re.M)) - HOOKS)

    settings = []
    if modes:
        settings.append('    modes = {' + ', '.join(f'{k} = {{{_lua_list(v)}}}' for k, v in sorted(modes.items())) + '},')
    if macro:
        settings.append(f'    macro = {{page = {macro.group(1)}, book = {macro.group(2)}}},')
    if groups:
        settings.append('    blue_groups = {')
        for g in groups:
            settings.append(f"        {{set = {repr(g['set']) if g['set'] else 'nil'}, kind = '{g['kind']}', {_lua_list(g['spells'])}}},".replace('"', "'"))
        settings.append('    },')
    body = '\n'.join(gs_create.set_lines(built))
    text = (f"-- {who}'s {job} GearSwap on GSD-Include (GearSwap Doctor's library), moved from {base} by GearSwap Doctor.\n"
            f"-- Your old file is unchanged. To use this one: //gs load {os.path.splitext(base)[0].split('_')[0]}_{job}_gsd   "
            f"To go back: //gs load {os.path.splitext(base)[0]}\n"
            "-- Keys and commands: //gs c help. Your own extra rules can go in " + f"{who}_{job}_rules.lua.\n\n"
            "function get_sets()\n    include('GSD-Include.lua')\nend\n\n"
            "gsd_settings = {\n" + '\n'.join(settings) + "\n}\n\n"
            "function init_gear_sets()\n" + body + "\nend\n")
    if features:
        text += '\n' + features.group(0) + '\n'
        report.append("GearSwap Doctor's features: copied as they were")
    report.append(f'{len(built)} sets moved' + (f' ({len(renamed)} with the library\'s names)' if renamed else ''))
    if style == 'blu_custom':
        report.append(f'his Blue Mage spell groups: {len(groups or [])} carried over (each group keeps its own set)')
        report.append("his own auto-defense code isn't carried over: GearSwap Doctor's React feature does that job (it's on in his features)")
    if skipped_shared:
        report.append(f'{len(skipped_shared)} sets come from {who}-Globals / -Items (shared by every job): left there, the library loads them')
    if empty:
        report.append(f'{len(empty)} empty sets left out (the set above them is used): ' + ', '.join(empty[:6]) + (' ...' if len(empty) > 6 else ''))
    if funcs:
        report.append('the old file\'s own code, not carried over (the library has its own rules; check these do what you need): '
                      + ', '.join(funcs[:12]) + (' ...' if len(funcs) > 12 else ''))
    out = os.path.join(os.path.dirname(path), f'{who}_{job}_gsd.lua')
    return {'text': text, 'report': report, 'out': out, 'sets': len(built), 'renamed': renamed, 'style': style}


def write(result):
    """Write the new file (never over the old one; a backup first if a _gsd file is already there)."""
    out = result['out']
    if os.path.exists(out):
        fixer.backup(out, 'Replaced by a new GSD-library file') if hasattr(fixer, 'backup') else None
    open(out, 'w', encoding='utf-8', newline='\n').write(result['text'])
    return out


# ------------------------------------------------------------------------------------------------ convert and replace (Create tab)
# His ask 2026-11-30: "select a current gearswap file to convert it to the GSD library and replace the file". The new file is
# <Name>_<JOB>.lua (the name GearSwap loads by itself); the old file - and the other files that made that job (a Selindrile _Gear file,
# an earlier _gsd try) - go to data\_backup_<date>_before_library first. Nothing is deleted.

def _files_of(folder, who, job):
    """{'job': <Name>_<JOB>.lua, 'gear': <Name>_<Job>_Gear.lua, 'gsd': <Name>_<JOB>_gsd.lua} that are there (any case)."""
    out = {}
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    want = {f'{who}_{job}.lua'.lower(): 'job', f'{who}_{job}_gear.lua'.lower(): 'gear', f'{who}_{job}_gsd.lua'.lower(): 'gsd'}
    for n in names:
        k = want.get(n.lower())
        if k:
            out[k] = os.path.join(folder, n)
    return out


def is_library(path):
    try:
        return 'GSD-Include' in open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return False


def replace_plan(path, character=None, today=None):
    """What 'Convert and replace' will do, before anything is changed: the convert() result plus 'out' (<Name>_<JOB>.lua), 'move' (the files
    that go to the backup folder) and 'backup' (that folder)."""
    import datetime
    folder = os.path.dirname(path)
    base = os.path.basename(path)
    job = checks.job_of(base)
    first = base.split('_')[0]
    who = character if character and first.lower() == character.lower() else first
    who = who[:1].upper() + who[1:]
    if not job:
        return {'text': None, 'report': [f"{base}: its name doesn't say the job (it should be <Name>_<JOB>.lua)"], 'out': None}
    if is_library(path):
        return {'text': None, 'report': [f'{base} is on the GSD library already'], 'out': None}
    have = _files_of(folder, who, job)
    src = path
    # (a Selindrile job file only loads Sel-Include; its sets are in the _Gear file)
    if have.get('gear') and os.path.normcase(path) != os.path.normcase(have['gear']):
        if re.search(r"include\(\s*['\"]Sel", open(path, encoding='utf-8', errors='replace').read()):
            src = have['gear']
    res = convert(src, character=who)
    if not res.get('text'):
        return res
    day = today or datetime.date.today().isoformat()
    backup = os.path.join(folder, f'_backup_{day}_before_library')
    move = []
    for p in [path, src, have.get('job'), have.get('gear'), have.get('gsd')]:
        if p and os.path.exists(p) and os.path.normcase(p) not in [os.path.normcase(m) for m in move] and not is_library(p):
            move.append(p)
    out = os.path.join(folder, f'{who}_{job}.lua')
    lines = res['text'].split('\n')
    lines[0] = f"-- {who}'s {job} GearSwap on GSD-Include (GearSwap Doctor's library), moved from {os.path.basename(src)} on {day}."
    lines[1] = (f"-- The old file is in {os.path.basename(backup)}. To go back: copy it back here over this one, then //gs reload")
    res.update(text='\n'.join(lines), out=out, move=move, backup=backup, source=src, who=who, job=job)
    if src != path:
        res['report'].insert(1, f'its sets are in {os.path.basename(src)} (the Selindrile gear file): moved from there')
    return res


def replace_write(res):
    """Do it: the library first, then the old files to the backup folder, then the new file. Returns the new file's path."""
    import gsd_library
    import shutil
    folder = os.path.dirname(res['out'])
    gsd_library.install(folder)
    os.makedirs(res['backup'], exist_ok=True)
    for p in res['move']:
        dst = os.path.join(res['backup'], os.path.basename(p))
        n = 2
        while os.path.exists(dst):                       # (one there from earlier today: kept too)
            stem, ext = os.path.splitext(os.path.basename(p))
            dst = os.path.join(res['backup'], f'{stem}_{n}{ext}')
            n += 1
        shutil.move(p, dst)
    open(res['out'], 'w', encoding='utf-8', newline='\n').write(res['text'])
    return res['out']
