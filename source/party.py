"""
GearSwap Doctor: party check across his characters (XIGEAR_COMPARISON.md 4.3, 2026-12-09).

He plays three characters, and the Doctor knows each one's GearSwap files and (from Steward) bags. So the buffs a set is judged with
don't have to be wsdist's guesses ("Songs +7", "Geomancy +10", "Rolls +7"): they can be what his own Bard, Geomancer and Corsair have.
  buff_gear(ids)       the most "All songs +", "Geomancy +" and "Phantom Roll +" one character's gear reaches (best piece per slot)
  check(...)           per character: the buff jobs they have a GearSwap file for, and those numbers
  party_spec(...)      the Custom buffs with his characters' real numbers (and their songs / bubbles), for the buffs window
Read from Windower's item text (res\\item_descriptions.lua); plus each character's own augments from Steward (a Linos with All songs +2 counts).
"""
import os
import re

import checks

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
    bags = checks.load_bags(who) or {}
    ids = set()
    for b, c in bags.items():
        if not str(b).startswith('_') and isinstance(c, dict):
            ids |= {int(i) for i in c}
    return ids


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
        if ids is None:
            ids = _owned_ids(who)
        augs = (owned_augs or {}).get(who)
        if augs is None:
            augs = checks.load_augments(who) if owned is None else {}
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
