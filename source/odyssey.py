"""GearSwap Doctor: Odyssey (Sheol Gaol) gear at every rank, and what a rank-up costs in Reinforcement Points (RP).

wsdist lists these pieces at ranks 0 / 15 / 20 / 25 / 30 only. BG Wiki's item pages list the augments at every rank 1-30
(odyssey_ranks_data.py, read 2026-12-09). entry_at() builds any rank from the closest rank wsdist lists at or below it, plus only
the difference in BG Wiki's augment lines between the two ranks: so it matches wsdist exactly at the listed ranks and fills the gaps.

RP (BG Wiki "Odyssey", RP Allocation, 2026-12-09): RP_TOTAL[r] = RP spent on a piece to reach rank r. The table starts at rank 1
with 0 RP, so rank 0 counts as rank 1 here. RP is earned per NM (the one that sells the piece), up to 50,000 held per NM.
"""
import re

import wsdist_runner as W
from odyssey_ranks_data import DATA

RP_TOTAL = {1: 0, 2: 50, 3: 130, 4: 250, 5: 420, 6: 640, 7: 920, 8: 1260, 9: 1670, 10: 2150, 11: 2710, 12: 3360, 13: 4110,
            14: 4970, 15: 5950, 16: 7060, 17: 8310, 18: 9720, 19: 11300, 20: 13060, 21: 15020, 22: 17190, 23: 19590, 24: 22240,
            25: 25150, 26: 28330, 27: 31790, 28: 35550, 29: 39620, 30: 44020}
TOP = 30

# BG Wiki wording the augment reader doesn't know (wsdist's own stat names on the right)
_FIXED = [(r'DMG:\+(\d+)', 'DMG'), (r'Weapon Skill Acc\.\+(\d+)', 'Weapon Skill Accuracy'),
          (r'Skillchain dmg\. \+?(\d+)%', 'Skillchain Bonus'), (r'"Mag\. Def\. Bns\."\+(\d+)', 'Magic Defense'),
          (r'"Double Attack" damage \+(\d+)%', 'DA Damage%'), (r'"Triple Attack" damage \+(\d+)%', 'TA Damage%')]
_NAMES = {'STR', 'DEX', 'VIT', 'AGI', 'INT', 'MND', 'CHR'}


def _key(name):
    return next((k for k in DATA if k.lower() == str(name).lower()), None)


def known(name):
    return _key(name) is not None


def paths(name):
    k = _key(name)
    return sorted(DATA[k]) if k else []


def lines_at(name, path, rank):
    """BG Wiki's augment lines of one piece at one rank ('' / None path = the only path, 'A')."""
    k = _key(name)
    if not k or rank < 1:
        return []
    tab = DATA[k].get(path or 'A') or DATA[k].get('A') or []
    out = []
    for tmpl, start, vals in tab:
        if rank < start:
            continue
        v = vals[min(rank, TOP) - start]
        it = iter(v if isinstance(v, list) else [v])
        out.append(re.sub('#', lambda m: str(next(it)), tmpl))
    return out


def stats_of_lines(lines):
    """wsdist stats from BG Wiki's lines ('STR/VIT+3' counts for both)."""
    out = {}
    rest = []
    for a in lines:
        if a.lower().startswith(('pet:', 'avatar:')):
            continue
        hit = False
        for rx, key in _FIXED:
            m = re.fullmatch(rx, a.strip())
            if m:
                out[key] = out.get(key, 0) + int(m.group(1))
                hit = True
        m = re.fullmatch(r'([A-Z]{3}(?:/[A-Z]{3})+)\+(\d+)', a.strip())
        if m and set(m.group(1).split('/')) <= _NAMES:
            for s in m.group(1).split('/'):
                out[s] = out.get(s, 0) + int(m.group(2))
            hit = True
        if not hit:
            rest.append(a)
    for k, v in W.augment_stats(rest).items():
        out[k] = out.get(k, 0) + v
    return out


def _path_letter(e):
    m = re.search(r' R\d+([A-D])$', e.get('Name2', ''))
    return m.group(1) if m else ''


def entry_at(name, path, rank, index=None):
    """A wsdist-style entry of a ranked piece at any rank 0-30 on one path (None: not an Odyssey piece wsdist knows)."""
    index = index or W.gear_index()
    ents = [e for e in index.get(str(name).lower(), []) if 'Rank' in e and (e.get('Rank', 0) == 0 or _path_letter(e) in ('', path or ''))]
    if not ents or not known(name):
        return None
    below = [e for e in ents if e.get('Rank', 0) <= rank]
    if not below:
        return None
    lo = max(below, key=lambda e: e.get('Rank', 0))
    if lo.get('Rank', 0) == rank:
        return lo
    p = path or (paths(name)[0] if len(paths(name)) == 1 else '')
    if not p and len(paths(name)) > 1:
        return None                     # (a piece with paths has none before rank 1 is chosen)
    now, then = stats_of_lines(lines_at(name, p, lo.get('Rank', 0))), stats_of_lines(lines_at(name, p, rank))
    e = dict(lo)
    for k in set(now) | set(then):
        d = then.get(k, 0) - now.get(k, 0)
        if d:
            e[k] = e.get(k, 0) + d
    e['Rank'] = rank
    e['Name2'] = f"{e['Name']} R{rank}{p if len(paths(name)) > 1 else ''}"
    e['_built'] = True                  # (filled in from BG Wiki, not one of wsdist's own entries)
    return e


def every_rank(name, path, index=None):
    """Entries for ranks 0-30 (lowest first), or [] when this isn't an Odyssey piece."""
    out = []
    for r in range(0, TOP + 1):
        e = entry_at(name, path, r, index)
        if e is not None:
            out.append(e)
    return out if len(out) > 5 else []


def rp_cost(now, to):
    """RP needed to take a piece from rank `now` to rank `to` (0 when it is already there)."""
    a, b = max(1, int(now or 0)), max(1, min(TOP, int(to)))
    return max(0, RP_TOTAL[b] - RP_TOTAL[a])


def rp_words(now, to):
    c = rp_cost(now, to)
    return f"{c:,} RP" if c else 'no RP'
