"""
GearSwap Doctor: modes with no set behind them (GSD library files only).

His files 2026-12-24: a scan of every GSD-library job file found idle and fight modes with nothing behind them - IdleMode DT / PDT /
Refresh, HybridMode DT ... - and pet jobs whose pet-out sets were missing for a mode (MyChar's GEO had no sets.idle.TPEat.Pet, a PUP
had no idle PDT pet set, MyAlt's BST had no pet sets, a DRG had no sets.idle.Pet). The library's Auto mode switches to DT when you are hit
or in content, so a DT mode with no set does nothing exactly when it matters.

How the library picks (library\\gsd\\sets.lua idle_set / melee_set; a missing step is skipped without a word):
  idle     sets.idle [.Town] [.<IdleMode>] [.Pet | .Avatar] [.Engaged]
  engaged  sets.engaged [.DW] [.<Weapons>] [.<OffenseMode>] [.<HybridMode>] [.<haste tier>] [.Pet]
  defense  sets.defense.<PhysicalDefenseMode> / .<MagicalDefenseMode> on top, while DefenseMode is Physical / Magical
The modes a file offers: library\\gsd\\core.lua DEFAULT_MODES, then the job's (library\\gsd\\jobs\\<job>.lua gsd.job.modes), then the
file's own (gsd_settings.modes) - each mode's list from the last of those that names it, the same order core.lua uses.
Static reading only: nothing is sent to the game and no file is changed. There is no fix button (Build a set fills sets); the problem
says which set to make.
"""
import os
import re

import gs_loader

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, 'library', 'gsd')

# (used only if core.lua can't be read: a copy of its DEFAULT_MODES, 2026-12-24)
FALLBACK_MODES = {
    'OffenseMode': ['Normal', 'Acc'], 'HybridMode': ['Normal', 'DT'], 'WeaponskillMode': ['Normal', 'Acc'],
    'CastingMode': ['Normal', 'Resistant'], 'IdleMode': ['Normal', 'DT', 'Refresh'], 'RangedMode': ['Normal', 'Acc'],
    'RestingMode': ['Normal'], 'DefenseMode': ['None', 'Physical', 'Magical'], 'PhysicalDefenseMode': ['PDT'],
    'MagicalDefenseMode': ['MDT', 'MEVA'],
}
PET_JOBS = {'BST': 'pet', 'DRG': 'wyvern', 'GEO': 'luopan', 'PUP': 'automaton', 'SMN': 'avatar'}
# jobs with no MP of their own: an idle Refresh mode is never picked by Auto for them (it needs MP), so a missing Refresh set is no loss
NO_MP_JOBS = ('WAR', 'MNK', 'THF', 'BST', 'RNG', 'SAM', 'NIN', 'DRG', 'COR', 'PUP', 'DNC')
PLAIN = ('Normal', 'None')          # (no step: the library looks for sets.idle.Normal, finds none and keeps sets.idle - which is right)
NO_PET_VERSION = ('Reraise',)       # (a Reraise idle set wants the reraise gear on, pet or not)
WORDS = {'IdleMode': 'Idle mode', 'HybridMode': 'Damage taken mode', 'OffenseMode': 'Fight mode',
         'PhysicalDefenseMode': 'Physical defense', 'MagicalDefenseMode': 'Magic defense'}


def _auto_when(mode, value):
    """When the library's Auto picks this value (library\\gsd\\auto.lua PICK), in a few words; '' when Auto never does."""
    v = value.lower()
    if mode == 'IdleMode':
        if v in ('dt', 'pdt'):
            return "Auto picks it when you're hit or in content"
        if v == 'refresh':
            return 'Auto picks it when your MP is low'
        if v == 'regen':
            return "Auto picks it when your HP isn't full"
    if mode == 'HybridMode' and v in ('dt', 'pdt', 'hybrid'):
        return "Auto picks it when you're hit or in content"
    # (Auto's accuracy steps, library\gsd\auto.lua acc_steps, only walk through values with "acc" in the name, so a fight mode
    # like Evasion is never picked by Auto - saying it is would be a false line)
    if mode == 'OffenseMode' and 'acc' in v:
        return 'Auto picks it when you miss a lot'
    if mode in ('PhysicalDefenseMode', 'MagicalDefenseMode'):
        return 'Auto turns it on when your HP is low'
    return ''


# ---------------------------------------------------------------------------------------------------------------- reading the modes
_lua = None


def _lua_rt():
    global _lua
    if _lua is None:
        import lupa
        _lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    return _lua


def _to_modes(t):
    """A Lua {Name = {'a', 'b'}} table -> {'Name': ['a', 'b']} (values that aren't lists of words are left out)."""
    out = {}
    if t is None or not hasattr(t, 'items'):
        return out
    for k, v in t.items():
        if hasattr(v, 'items'):
            vals = [str(v[i]) for i in range(1, len(v) + 1) if isinstance(v[i], str)]
            if vals:
                out[str(k)] = vals
    return out


def _table_after(src, pattern):
    """The {...} written right after pattern in src (braces matched), or None."""
    m = re.search(pattern, src)
    if not m:
        return None
    i = src.find('{', m.end() - 1)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[i:j + 1]
    return None


def _modes_in(path, pattern):
    try:
        body = _table_after(open(path, encoding='utf-8', errors='replace').read(), pattern)
        return _to_modes(_lua_rt().execute('return ' + body)) if body else {}
    except Exception:
        return {}


_core = None
_jobs = {}


def core_modes(lib=None):
    """core.lua's DEFAULT_MODES (read from the library so they stay in step with it)."""
    global _core
    if lib:
        return _modes_in(os.path.join(lib, 'core.lua'), r'local\s+DEFAULT_MODES\s*=\s*\{') or dict(FALLBACK_MODES)
    if _core is None:
        _core = _modes_in(os.path.join(LIB, 'core.lua'), r'local\s+DEFAULT_MODES\s*=\s*\{') or dict(FALLBACK_MODES)
    return _core


def job_modes(job, lib=None):
    """library\\gsd\\jobs\\<job>.lua gsd.job.modes ({} for a job with none)."""
    job = (job or '').lower()
    if not job:
        return {}
    if lib:
        return _modes_in(os.path.join(lib, 'jobs', job + '.lua'), r'\bmodes\s*=\s*\{')
    if job not in _jobs:
        _jobs[job] = _modes_in(os.path.join(LIB, 'jobs', job + '.lua'), r'\bmodes\s*=\s*\{')
    return _jobs[job]


def file_modes(path):
    """The file's own gsd_settings.modes, read by running it in the Doctor's stand-in GearSwap (gs_loader). None: no gsd_settings."""
    L = gs_loader._runtime()
    try:
        src = open(path, encoding='utf-8', errors='replace').read()
        before = [L.table_from([open(c, encoding='utf-8', errors='replace').read(), os.path.basename(c)]) for c in gs_loader.companions(path)]
        env, _errs = L.globals().GS_LOAD(src, os.path.basename(path), L.table_from(before))
    except Exception:
        env = None
    if env is None:          # (the file doesn't run: read the table as written)
        return _modes_in(path, r'gsd_settings\s*=\s*\{[^}]*?\bmodes\s*=\s*\{') or None
    gs = env['gsd_settings'] if 'gsd_settings' in list(env.keys()) else None
    if gs is None or not hasattr(gs, 'items'):
        return None
    try:
        return _to_modes(gs['modes'])
    except Exception:
        return {}


def is_gsd(path):
    try:
        return 'GSD-Include' in open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return False


def offered_modes(path, job, lib=None):
    """{mode: [values]} as the library builds state at start-up: core defaults, the job's, the file's own (each mode from the last that names it)."""
    own = file_modes(path) or {}
    jm = job_modes(job, lib)
    out = {}
    for name, vals in core_modes(lib).items():
        out[name] = own.get(name) or jm.get(name) or vals
    for name, vals in own.items():
        out.setdefault(name, vals)
    return out


# ---------------------------------------------------------------------------------------------------------------- what sets exist
_PART = re.compile(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[\s*"((?:[^"\\]|\\.)*)"\s*\]|\[\s*\'((?:[^\'\\]|\\.)*)\'\s*\]|\[\s*(\d+)\s*\]')


def parts(path):
    """'sets.engaged["Naegling"].DT' -> ('engaged', 'Naegling', 'DT')."""
    p = path[4:] if path.startswith('sets') else path
    return tuple(next(g for g in m.groups() if g is not None) for m in _PART.finditer(p))


def set_tree(loaded):
    """Every set name the file has (its own names, second names and every step on the way): a set of tuples."""
    have = set()
    names = [s['path'] for s in loaded.sets] + list((loaded.aliases or {}).keys())
    for n in names:
        t = parts(n)
        for i in range(1, len(t) + 1):
            have.add(t[:i])
    return have


def _name(t):
    return 'sets' + ''.join('.' + x if re.match(r'^[A-Za-z_]\w*$', x) else '["' + x + '"]' for x in t)


# ---------------------------------------------------------------------------------------------------------------- the check
def missing_modes(loaded, job, modes):
    """[{'mode', 'value', 'sets': [set names to make], 'pet': bool, 'auto': text}] for mode values with no set at their step.
    modes: offered_modes(). The first value of a list is the plain set (sets.idle / sets.engaged), never missing."""
    if loaded.error:
        return []
    job = (job or '').upper()
    have = set_tree(loaded)
    pet = PET_JOBS.get(job)
    pet_keys = ('Avatar', 'Pet') if job == 'SMN' else ('Pet',)
    out = []

    def add(mode, value, make, is_pet=False, plain=False):
        out.append({'mode': mode, 'value': value, 'sets': make, 'pet': is_pet, 'plain': plain, 'auto': _auto_when(mode, value)})

    # idle: sets.idle.<IdleMode>, and for a pet job sets.idle.<IdleMode>.Pet (.Avatar)
    if ('idle',) in have:
        vals = modes.get('IdleMode') or []
        if pet and not any(('idle', k) in have for k in pet_keys):
            add('IdleMode', vals[0] if vals else 'Normal', [_name(('idle', pet_keys[0]))], True, True)
        for v in vals[1:]:
            if v in PLAIN or (v == 'Refresh' and job in NO_MP_JOBS):
                continue
            make = []
            if ('idle', v) not in have:
                make.append(_name(('idle', v)))
            if pet and v not in NO_PET_VERSION and not any(('idle', v, k) in have for k in pet_keys):
                make.append(_name(('idle', v, pet_keys[0])))
            if make:
                add('IdleMode', v, make, bool(pet) and ('idle', v) in have)
    # engaged: the value anywhere after sets.engaged (after DW / a weapon name / the fight mode) counts
    eng = [t for t in have if t[:1] == ('engaged',)]
    if eng:
        for mode in ('OffenseMode', 'HybridMode'):
            for v in (modes.get(mode) or [])[1:]:
                if v not in PLAIN and not any(v in t[1:] for t in eng):
                    add(mode, v, [_name(('engaged', v))])
    # defense: sets.defense.<value> while DefenseMode is Physical / Magical
    # (a value in both lists, e.g. the GEO files' NukeLock, is one set - sets.defense.NukeLock - so it's asked for once, not twice)
    dm = modes.get('DefenseMode') or []
    seen = set()
    for mode, on in (('PhysicalDefenseMode', 'Physical'), ('MagicalDefenseMode', 'Magical')):
        if on in dm:
            for i, v in enumerate(modes.get(mode) or []):
                if v not in PLAIN and ('defense', v) not in have and v not in seen:
                    seen.add(v)
                    add(mode, v, [_name(('defense', v))])
                    if i:                    # (Auto turns defense on with the first value only)
                        out[-1]['auto'] = ''
    return out


def _detail(m, job):
    pet = PET_JOBS.get((job or '').upper(), 'pet')
    word = WORDS.get(m['mode'], m['mode'])
    sets_ = m['sets']
    if m.get('plain'):
        return f"no idle set for when your {pet} is out, so your own idle set is worn. Make {sets_[0]}"
    if m['pet']:
        return f"{word} {m['value']} has no set for when your {pet} is out, so it wears the {pet}-less one. Make {' and '.join(sets_)}"
    head = f"{word} {m['value']} has no set, so picking it changes nothing"
    if m['auto']:
        head += f" ({m['auto']})"
    tail = f" (the .{sets_[1].rsplit('.', 1)[1]} one for when your {pet} is out)" if len(sets_) > 1 else ''
    return head + '. Make ' + ' and '.join(sets_) + tail


def problems(path, loaded, job, lib=None):
    """Check-up problems (kind 'nomodeset') for one file; [] for a file that doesn't use the GSD library."""
    if loaded.error or not is_gsd(path):
        return []
    out = []
    for m in missing_modes(loaded, job, offered_modes(path, job, lib)):
        # ('sets' stays empty: the app shows 'sets' as "In: ..." - sets that already hold the problem - but these sets don't exist
        # yet. The ones to make are in 'to_make' and spelled out in 'make'.)
        out.append({'kind': 'nomodeset', 'item': f"{WORDS.get(m['mode'], m['mode'])} {m['value']}", 'slot': '', 'sets': [],
                    'to_make': list(m['sets']), 'fix': None, 'mode': m['mode'], 'value': m['value'], 'pet': m['pet'], 'detail': _detail(m, job),
                    'make': 'Make ' + ' and '.join(m['sets']) + ' (Build a set can fill it from your gear)'})
    return out


def bell_problems(loaded, path=None):
    """Check-up problems (kind 'bellammo'): a handbell set whose ammo takes the bell off. Fix: ammo="empty" in that set (fixer 'slots').
    A GSD-library file is still told (the file should say what it wears), but 'covered' marks that the library's GEO rules
    (library\\gsd\\jobs\\geo.lua: job.last / wear_bell) already empty the ammo in game."""
    import job_rules
    covered = bool(path) and is_gsd(path)
    out = []
    for p in job_rules.bell_ammo_problems(loaded):
        why = (f"{p['ammo']} in the ammo slot takes {p['item']} off" if p['ammo'] else
               f"no ammo named, so the ammo from your idle set stays on and takes {p['item']} off")
        out.append({'kind': 'bellammo', 'item': p['item'], 'slot': 'ammo', 'sets': [p['set']], 'fix': 'empty', 'covered': covered,
                    'edit': ('slots', p['set'], {'ammo': 'empty'}),
                    'detail': f'{why} (a handbell and ammo can\'t be worn together). Fix: ammo="empty"'
                              + (' - the GSD library already does this in game; this makes the file say it too' if covered else '')})
    return out
