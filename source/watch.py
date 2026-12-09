"""
GearSwap Doctor: what changed in his gear since the Doctor last looked (XIGEAR_COMPARISON.md 4.2, 2026-12-09).

Steward saves his bags (and the ranks of his Odyssey pieces). Each check-up the Doctor keeps a short note of what he had
(data\\seen_<name>.json): the gear's item ids and each ranked piece's rank. Next time it says what's new:
  "Nyame Mail is now R30 (was R20): 3 of your sets wear it - they hit harder now"
  "New: Sakpata's Helm - none of your sets wear it yet: Best upgrade per slot / Find the best set shows where it helps"
The first time there's nothing to compare with: it only takes the note.
"""
import json
import os
import re

import checks

_RANK = re.compile(r'^Rank: ?(\d+)')


def snapshot(bags, augs=None):
    """{'ids': [item ids he has, every bag], 'ranks': {item id: highest rank}} - gear only (the caller's items list decides)."""
    ids = set()
    for b, c in (bags or {}).items():
        if not str(b).startswith('_') and isinstance(c, dict):
            ids |= {int(i) for i in c}
    ranks = {}
    for iid, copies in (augs if augs is not None else checks.LAST_AUGS or {}).items():
        for c in copies or []:
            for a in c or []:
                m = _RANK.match(str(a))
                if m:
                    ranks[str(int(iid))] = max(ranks.get(str(int(iid)), 0), int(m.group(1)))
    return {'ids': sorted(ids), 'ranks': ranks}


def diff(old, new, items):
    """[('new', item id, None, None) / ('rank', item id, old rank, new rank)] for gear (items.by_id), new first."""
    if not old:
        return []
    out = []
    before = set(old.get('ids') or [])
    for iid in new.get('ids') or []:
        if iid not in before and iid in items.by_id:
            out.append(('new', iid, None, None))
    for iid, rk in (new.get('ranks') or {}).items():
        was = (old.get('ranks') or {}).get(iid)
        if was is not None and rk > was and int(iid) in items.by_id:
            out.append(('rank', int(iid), was, rk))
    return out


def sets_wearing(name, loaded_files):
    """[(file name, set path)] whose gear names this item. loaded_files: [(file name, gs_loader result)]."""
    low = name.lower()
    out = []
    for fname, ld in loaded_files:
        for s in getattr(ld, 'sets', None) or []:
            if any((g or {}).get('name', '').lower() == low for g in (s.get('gear') or {}).values()):
                out.append((fname, s['path']))
    return out


def lines(changes, items, loaded_files, limit=8):
    """Plain words for the Overview."""
    out = []
    for kind, iid, was, now in changes[:limit]:
        it = items.by_id[iid]
        name = it['en']
        wear = sets_wearing(name, loaded_files) or sets_wearing(it.get('enl', name), loaded_files)
        n = len(wear)
        if kind == 'rank':
            out.append(f"{name} is now R{now} (was R{was}): " + (f"{n} of your sets wear it - they hit harder now" if n else
                                                                 "none of your sets wear it - Best upgrade per slot shows where it helps"))
        else:
            out.append(f"New: {name}" + (f" - {n} of your sets already wear it" if n else
                                          " - none of your sets wear it yet: Best upgrade per slot / Find the best set shows where it helps"))
    if len(changes) > limit:
        out.append(f'... and {len(changes) - limit} more')
    return out


def _path(data_dir, who):
    return os.path.join(data_dir, f'seen_{who}.json')


def check(data_dir, who, bags, items, loaded_files, augs=None):
    """The lines for what changed since last time, and the note saved for next time."""
    p = _path(data_dir, who)
    try:
        old = json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        old = None
    new = snapshot(bags, augs)
    ch = diff(old, new, items)
    try:
        os.makedirs(data_dir, exist_ok=True)
        json.dump(new, open(p, 'w', encoding='utf-8'))
    except OSError:
        pass
    return lines(ch, items, loaded_files)
