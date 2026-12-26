"""
GearSwap Doctor: party check across his characters (XIGEAR_COMPARISON.md 4.3, 2026-12-09).

He plays three characters, and the Doctor knows each one's GearSwap files and (from Steward) bags. So the buffs a set is judged with
don't have to be wsdist's guesses ("Songs +7", "Geomancy +10", "Rolls +7"): they can be what his own Bard, Geomancer and Corsair have.
  buff_gear(ids)       the most "All songs +", "Geomancy +" and "Phantom Roll +" one character's gear reaches (best piece per slot)
  check(...)           per character: the buff jobs they have a GearSwap file for, and those numbers
  party_spec(...)      the Custom buffs with his characters' real numbers (and their songs / bubbles), for the buffs window
  preset_numbers(...)  the Songs + / Geomancy + of his own Bard + Geomancer / White Mage / Scholar presets (wsdist_runner.buff_spec)
Read from Windower's item text (res\\item_descriptions.lua); plus each character's own augments from Steward (a Linos with All songs +2 counts).
Another character's saved bags are read on the side (_saved_gear): checks.load_bags would make them the judged character's (checks.LAST_*).
"""
import os
import re

import checks
import lupa

BUFF_JOBS = {'BRD': 'songs', 'GEO': 'bubbles', 'COR': 'rolls'}
RX = {
    'songs': re.compile(r'All songs ?\+(\d+)', re.I),
    'bubbles': re.compile(r'"?Geomancy"? ?\+(\d+)(?! *%)'),
    'rolls': re.compile(r'"?Phantom Roll"? ?\+ ?(\d+)(?! *%)'),
}
WSDIST_GUESS = {'songs': 7, 'bubbles': 10, 'rolls': 7}
WORD = {'songs': 'Songs +', 'bubbles': 'Geomancy +', 'rolls': 'Rolls +'}
_TEXT = None


def _texts():
    global _TEXT
    if _TEXT is None:
        _TEXT = {}
        try:
            for line in open(os.path.join(checks.WINDOWER, 'res', 'item_descriptions.lua'), encoding='utf-8', errors='replace'):
                m = re.match(r'\s*\[(\d+)\] = \{id=\d+,en="((?:[^"\\]|\\.)*)"', line)
                if m:
                    _TEXT[int(m.group(1))] = m.group(2).replace('\\n', ' ').replace('\\"', '"')
        except OSError:
            pass
    return _TEXT


def _slot_groups(it):
    """The slot groups an item can go in ('ear' / 'ring' count once each side)."""
    out = []
    for name, bits in checks.SLOT_BITS.items():
        if name in ('ear2', 'ring2'):
            continue
        if any(it['slots'] & (1 << b) for b in bits):
            out.append(name)
    if 'main' in out and 'sub' in out:      # (a weapon: its buff counts in the main hand - a Bard or Geomancer doesn't dual wield for it)
        out.remove('sub')
    return out


def buff_gear(ids, items, job=None, augs=None):
    """{'songs': (total, [(slot, item, n)]), 'bubbles': ..., 'rolls': ...} - the best piece per slot from these item ids.
    job: only gear that job can wear (items' job bits: WAR = bit 1 ...). augs: {item id: [[augment, ...], ...]} (his copies)."""
    text = _texts()
    jb = None
    if job:
        order = ['WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG', 'SMN', 'BLU', 'COR', 'PUP',
                 'DNC', 'SCH', 'GEO', 'RUN']
        jb = 1 << (order.index(job) + 1) if job in order else None
    out = {}
    for kind, rx in RX.items():
        found = []
        for iid in set(int(i) for i in ids):
            it = items.by_id.get(iid)
            if not it or (jb and not it['jobs'] & jb):
                continue
            t = text.get(iid, '')
            if kind == 'bubbles':
                t = re.sub(r'Geomancy skill ?\+\d+', '', t)
            n = sum(int(x) for x in rx.findall(t))
            n += max([sum(int(x) for x in rx.findall(' '.join(str(a) for a in copy))) for copy in (augs or {}).get(iid, ())] or [0])
            if n:
                found.append((n, it['en'], _slot_groups(it)))
        best = {}                       # (each piece once - Idris is a main or a sub, not both: the biggest first, in its first free slot)
        for n, name, slots in sorted(found, key=lambda x: -x[0]):
            for slot in slots:
                if slot not in best:
                    best[slot] = (n, name)
                    break
        out[kind] = (sum(v[0] for v in best.values()), [(s, v[1], v[0]) for s, v in sorted(best.items())])
    return out


def _owned_ids(who):
    return _saved_gear(who)[0]


def _saved_gear(who, steward_chars=None):
    """(item ids in all his bags, {item id: [[augment, ...], ...]}) of a character, as checks.load_bags / load_augments find them (Steward's
    saved file, else an xigear import, else findAll's copy - no augments there), but without changing checks.LAST_*: those are the
    character whose sets are being judged (wsdist_runner reads his augments, ranks and copies from them) - 2026-12-19, #8."""
    import paths
    folder = steward_chars or os.path.join(checks.WINDOWER, 'addons', 'Steward', 'data', 'chars')
    path = os.path.join(folder, who + '.lua')
    if not os.path.exists(path) and not steward_chars:
        path = os.path.join(paths.DATA, 'imported_chars', who + '.lua')
    ids, augs = set(), {}
    if os.path.exists(path):
        try:
            t = lupa.LuaRuntime(unpack_returned_tuples=True).execute(open(path, encoding='utf-8').read())
        except Exception:
            return ids, augs
        fresh = None if steward_chars else checks.newer_findall(who, path, t)      # (an old Steward file: as checks.load_bags, 2026-12-26)
        if fresh is not None:
            for bag, content in fresh.items():
                if not str(bag).startswith('_') and isinstance(content, dict):
                    ids |= {int(i) for i in content}
        elif t is not None and t.bags is not None:
            for _bag, content in t.bags.items():
                if content:
                    ids |= {int(k) for k in content.keys()}
        augs = checks._augs_of(t, all_bags=True)        # (all_bags: it leaves checks.LAST_UNREAD alone)
        if fresh is not None:
            augs = {i: a for i, a in augs.items() if i in ids}
    elif not steward_chars:
        for bag, content in (checks._findall_bags(who) or {}).items():
            if not str(bag).startswith('_') and isinstance(content, dict):
                ids |= {int(i) for i in content}
    return ids, augs


def jobs_of(who, gs_data):
    """The jobs a character has GearSwap files for (<Name>_<JOB>.lua)."""
    out = set()
    try:
        for f in os.listdir(gs_data):
            if f.lower().startswith(who.lower() + '_') and f.lower().endswith('.lua'):
                j = checks.job_of(f)
                if j:
                    out.add(j)
    except OSError:
        pass
    return out


def check(characters, gs_data, items=None, owned=None, owned_augs=None):
    """[{'who', 'jobs': [buff jobs], 'gear': {kind: (total, pieces)}}] for each character with a Bard, Geomancer or Corsair file.
    owned: {who: item ids} (tests); else Steward's saved bags."""
    items = items or checks.Items()
    out = []
    for who in characters:
        jobs = sorted(j for j in jobs_of(who, gs_data) if j in BUFF_JOBS)
        if not jobs:
            continue
        ids = (owned or {}).get(who)
        augs = (owned_augs or {}).get(who)
        if ids is None:
            ids, saved = _saved_gear(who)
            if augs is None and owned is None:
                augs = saved
        if augs is None:
            augs = {}
        gear = {}
        for j in jobs:
            kind = BUFF_JOBS[j]
            gear[kind] = buff_gear(ids, items, j, augs)[kind]
        out.append({'who': who, 'jobs': jobs, 'gear': gear, 'bags': bool(ids)})
    return out


def lines(rows, me=None):
    out = []
    for r in rows:
        if not r['bags']:
            out.append(f"{r['who']}: {', '.join(r['jobs'])} - no saved bags (load Steward on that character): wsdist's usual numbers are used")
            continue
        for j in r['jobs']:
            kind = BUFF_JOBS[j]
            total, pieces = r['gear'][kind]
            what = ', '.join(f'{nm} +{n}' for _s, nm, n in pieces) or 'no gear for it'
            out.append(f"{r['who']} {j}: {WORD[kind]}{total} ({what}) - wsdist guesses +{WSDIST_GUESS[kind]}")
    if not out:
        out.append('None of your characters has a Bard, Geomancer or Corsair GearSwap file.')
    return out


def party_spec(rows, base, me=None):
    """The Custom buffs (base: the spec now) with his other characters' Bard / Geomancer / Corsair numbers: the highest each kind reaches
    (me: the character whose sets are judged - he doesn't buff himself from another job)."""
    spec = dict(base or {})
    for kind, key in (('songs', 'song_bonus'), ('bubbles', 'bubble_bonus'), ('rolls', 'roll_bonus')):
        totals = [r['gear'][kind][0] for r in rows if r['bags'] and kind in r['gear'] and r['who'] != me]
        if totals:
            spec[key] = max(totals)
    return spec


# ---- his own three characters as buff presets (IN3, 2026-12-19): wsdist_runner.BUFF_PRESETS 'brd_geo' / 'brd_whm' / 'brd_sch'. A White
# Mage's Haste / Dia II and a Scholar's nothing have no gear number; the Bard's Songs + and the Geomancer's Geomancy + do.
PRESET_KINDS = {'brd_geo': ('songs', 'bubbles'), 'brd_whm': ('songs',), 'brd_sch': ('songs',)}
KEYS = {'songs': 'song_bonus', 'bubbles': 'bubble_bonus', 'rolls': 'roll_bonus'}
_ITEMS = None
_ROWS = {}


def characters(gs_data):
    """His characters: the names of the <Name>_<JOB>.lua GearSwap files (as the app lists them)."""
    out = set()
    try:
        for f in os.listdir(gs_data):
            who = f.split('_')[0]
            if f.lower().endswith('.lua') and '_' in f and who[:1].isupper() and checks.job_of(f):
                out.add(who)
    except OSError:
        pass
    return sorted(out)


def mine(gs_data):
    """His own characters: the ones with GearSwap files that Steward saved (the party check ticks them first; findAll also keeps copies of
    characters that only logged in on this PC once). Players without Steward: every character with GearSwap files."""
    chars = characters(gs_data)
    stew = os.path.join(checks.WINDOWER, 'addons', 'Steward', 'data', 'chars')
    saved = {os.path.splitext(f)[0] for f in os.listdir(stew)} if os.path.isdir(stew) else set()
    return [c for c in chars if c in saved] or chars


def _rows_now(gs_data, items=None):
    """party.check for his own characters (mine), read again only when a saved file or GearSwap file changed."""
    global _ITEMS
    import paths
    chars = mine(gs_data)
    stamp = []
    for who in chars:
        for p in (os.path.join(checks.WINDOWER, 'addons', 'Steward', 'data', 'chars', who + '.lua'),
                  os.path.join(paths.DATA, 'imported_chars', who + '.lua'),
                  os.path.join(checks.WINDOWER, 'addons', 'findAll', 'data', who + '.lua')):
            stamp.append(os.path.getmtime(p) if os.path.exists(p) else 0)
        stamp.append(tuple(sorted(jobs_of(who, gs_data))))
    key = (gs_data, tuple(chars), tuple(stamp))
    if key not in _ROWS:
        if items is None:
            _ITEMS = _ITEMS or checks.Items()
            items = _ITEMS
        _ROWS.clear()
        _ROWS[key] = check(chars, gs_data, items)
    return _ROWS[key]


def preset_numbers(choice, me, gs_data=None, items=None, rows=None):
    """{'song_bonus': n (, 'bubble_bonus': n)} for one of his own party presets (PRESET_KINDS), from his own characters' gear (mine): the
    best of the others with that job's file and saved bags (party_spec: me, the judged character, doesn't buff himself from another job).
    One whose gear gives none of it (his MyChar has a Bard file but no Songs + gear) isn't that party's Bard. A kind none of them has is
    left out: the preset keeps wsdist's usual number. {} for any other choice."""
    kinds = PRESET_KINDS.get(choice)
    if not kinds:
        return {}
    if rows is None:
        if gs_data is None:
            import doctor
            gs_data = doctor.GS_DATA
        rows = _rows_now(gs_data, items)
    out = {}
    for k in kinds:
        spec = party_spec([r for r in rows if r['gear'].get(k, (0,))[0] > 0], {}, me)
        if KEYS[k] in spec:
            out[KEYS[k]] = spec[KEYS[k]]
    return out


def preset_text(spec):
    """'Songs +6, Geomancy +11' for the numbers a preset was judged with."""
    return ', '.join(f'{WORD[k]}{spec[KEYS[k]]}' for k in ('songs', 'bubbles') if spec.get(KEYS[k]) is not None)
