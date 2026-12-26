"""
GearSwap Doctor: the same ring, earring or weapon in both slots of a set when only one is owned (2026-12-26).

His DRK file: Lehko's Ring in ring1 and ring2 of 37 sets, one owned (an older Doctor's TP search wrote them; the search has kept two copies
apart since 2.67.0, but nothing looked at the sets already in a file). In game one goes on and the other slot keeps whatever was there, so
the set fights a ring short. Two owned where GearSwap can reach them (Chirich, Stikini) is right; none owned is the 'missing' problem.

The fix is taken from the file itself, never made up: what the closest set wears beside that same ring (sets.engaged.Haste.Mid ->
sets.engaged.Haste -> sets.engaged), else the ring most often worn beside it. No such ring: no fix, Build a set can pick one.
"""
import collections
import itertools

import checks
import fixer
import gs_loader

PAIRS = (('ring1', 'ring2', 'ring'), ('ear1', 'ear2', 'earring'), ('main', 'sub', 'weapon'))
TAG = 'twice'            # (the 4th part of the 'slots' edit, so an upgrade of the same slots can take its place: drop_clashes)


def _name(gear, slot):
    """The piece a set has in ring1 / ear2 ..., whatever the file calls the slot (left_ring, rear, ...)."""
    g = gear.get(slot) or next((v for k, v in gear.items() if gs_loader.SLOTS.get(str(k).lower()) == slot), None)
    n = ((g or {}).get('name') or '').strip()
    return '' if n.lower() == 'empty' else n


def _ids(name, items):
    return {it['id'] for it in items.find(name)}


def _count(name, items, bags, equip):
    ids = _ids(name, items)
    return sum(int(n) for b, c in bags.items() if not str(b).startswith('_') and isinstance(c, dict) and (b in checks.EQUIP_BAGS) == equip
               for i, n in c.items() if i in ids)


def parts_of(path):
    """sets.precast.WS["Savage Blade"].Acc -> ('sets', 'precast', 'WS', 'Savage Blade', 'Acc')"""
    return tuple(fixer._path_parts(path))


def _relatives(path):
    """The set's closest relatives in the file, nearest first: its path with one step left out, then two ... (never the first two steps)."""
    parts = parts_of(path)
    head, rest = parts[:2], parts[2:]
    for keep in range(len(rest) - 1, -1, -1):
        for some in itertools.combinations(rest, keep):
            yield head + some


def _replacement(s, a, b, dup, sets, by_parts, good):
    """The piece to put in one of the two slots, and the set it comes from: (name, set path) or (None, None)."""
    for beside in (True, False):                 # (first: a relative that wears this same piece with another beside it)
        for parts in _relatives(s['path']):
            rel = by_parts.get(parts)
            if not rel:
                continue
            x, y = _name(rel['gear'], a), _name(rel['gear'], b)
            if beside and dup.lower() not in (x.lower(), y.lower()):
                continue
            for n in (y, x):
                if n and n.lower() != dup.lower() and good(n):
                    return n, rel['path']
    root = parts_of(s['path'])[:2]
    seen, first = collections.Counter(), {}
    for o in sets:
        x, y = _name(o['gear'], a), _name(o['gear'], b)
        if parts_of(o['path'])[:2] == root and x and y and x.lower() != y.lower() and dup.lower() in (x.lower(), y.lower()):
            n = y if x.lower() == dup.lower() else x
            if good(n):
                seen[n] += 1
                first.setdefault(n, o['path'])
    if seen:
        n = seen.most_common(1)[0][0]
        return n, first[n]
    return None, None


def problems(loaded, job, bags, items):
    """Check-up problems (kind 'twice'), one per set and pair of slots; [] when his bags aren't known."""
    if loaded.error or not bags:
        return []
    bit = 1 << checks.JOBS[job] if job in checks.JOBS else 0
    sides = checks.ear_sides()
    by_parts = {}
    for s in loaded.sets:
        by_parts.setdefault(parts_of(s['path']), s)
    counts = {}

    def owned(n):
        if n.lower() not in counts:
            counts[n.lower()] = _count(n, items, bags, True)
        return counts[n.lower()]

    out = []
    for s in loaded.sets:
        for a, b, word in PAIRS:
            dup = _name(s['gear'], a)
            if not dup or dup.lower() != _name(s['gear'], b).lower() or owned(dup) != 1:
                continue

            def good(n):
                return owned(n) >= 1 and (not bit or any(it['jobs'] & bit for it in items.find(n)))
            fix, src = (None, None) if word == 'weapon' else _replacement(s, a, b, dup, loaded.sets, by_parts, good)
            edit = None
            if fix:
                right = {n for n in (dup, fix) if any(sides.get(i) == b for i in _ids(n, items))}      # (works only in the right ear)
                if right == {dup, fix}:
                    fix = None                   # (only one of them can go in the right ear)
                else:
                    edit = ('slots', s['path'], {(a if dup in right else b): fix}, TAG)
            away = _count(dup, items, bags, False)
            detail = f"{s['path'][5:]}: "
            if fix:
                g = by_parts[parts_of(src)]['gear']
                detail += f"{fix} instead, as {src[5:]} wears {'beside it' if dup.lower() in (_name(g, a).lower(), _name(g, b).lower()) else 'there'}. "
            detail += (f'It is in both {word} slots, but you own one' if not away else
                       f'It is in both {word} slots, but only one is in your inventory or wardrobes (you have {1 + away})')
            detail += f', so the other slot keeps whatever {word} was on before'
            out.append({'kind': 'twice', 'item': dup, 'slot': next(iter(edit[2])) if edit else b, 'sets': [s['path']], 'fix': fix, 'edit': edit,
                        'detail': detail})
    return out


_PAIR_OF = {x: {a, b} for a, b, _w in PAIRS for x in (a, b)}


def touched(p, slots):
    """These changed slots settle this 'twice' problem (either side of its pair was written)."""
    return bool(slots and _PAIR_OF.get(p.get('slot'), set()) & set(slots))


def drop_clashes(edits):
    """An upgrade ticked for the same set changes the pair itself (and never doubles it), so the 'twice' fix for those slots is left out."""
    ups = {}
    for e in edits:
        if e[0] == 'slots' and TAG not in e[3:]:
            ups.setdefault(e[1], set()).update(e[2])
    return [e for e in edits if not (e[0] == 'slots' and TAG in e[3:] and any(_PAIR_OF.get(k, set()) & ups.get(e[1], set()) for k in e[2]))]
