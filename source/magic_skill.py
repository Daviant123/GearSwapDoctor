# -*- coding: utf-8 -*-
"""A job's magic skill with no gear on: the level 99 cap + HIS merits + HIS job point gifts + HIS master level (one place, 2026-12-29).

Before 2.73 every caster was counted at the cap + 16 (all merits, no job points, no master levels): a Red Mage with 2,100 job points and master
level 29 has 505 Enfeebling skill, not 440, so Frazzle III / Distract III reach their caps with far less skill gear than the Doctor thought.

base(job, 'enfeebling')  -> 440 when nothing about him is known (cap + full merits), else his own number
words(job, 'enfeebling') -> "424 + 16 merits + 36 job points + 29 master levels"

Caps: BG Wiki Category:Enhancing_Magic / Enfeebling_Magic. Gifts: BG Wiki Red_Mage / Rune_Fencer / Scholar job point gifts (read 2026-12-28). Jobs whose
gift table hasn't been read have none here (their number is a little low, never too high). Master levels: +1 skill a level.
"""
import checks

CAP = {'enhancing': {'RDM': 404, 'SCH': 404, 'RUN': 388, 'WHM': 378, 'PLD': 334, 'BLM': 300},      # (SCH under Light Arts)
       'enfeebling': {'RDM': 424, 'SCH': 404}, 'healing': {'SCH': 404}}
GIFTS = {('RDM', 'enfeebling'): ((55, 5), (355, 8), (905, 10), (1620, 13)),
         ('RDM', 'enhancing'): ((60, 5), (360, 8), (910, 10), (1710, 13)),
         ('SCH', 'enhancing'): ((60, 5), (360, 8), (910, 10), (1710, 13)),       # (BG Wiki Scholar, read 2026-12-29)
         ('SCH', 'healing'): ((125, 5), (450, 8), (1050, 10), (1900, 13)),
         ('RUN', 'enhancing'): ((100, 5), (445, 8), (1045, 10), (1805, 13))}


def parts(job, kind):
    """(cap, merits, gifts, master levels), or None for a job without that skill here. Unknown merits count as full, unknown job points and
    master levels as none."""
    job = (job or '').upper()
    cap = CAP.get(kind, {}).get(job)
    if cap is None:
        return None
    import merits
    pr = checks.LAST_PROFILE or {}
    m = merits.count(kind)
    jp = int((pr.get('jp') or {}).get(job, 0) or 0)
    ml = int((pr.get('ml') or {}).get(job, 0) or 0)
    return cap, 16 if m is None else 2 * m, sum(v for need, v in GIFTS.get((job, kind), ()) if jp >= need), ml


_SEEN = {}


def base(job, kind, default=None):
    if _SEEN.get('of') is not checks.LAST_PROFILE:           # (asked for every set the builder tries: worked out once a character)
        _SEEN.clear()
        _SEEN['of'] = checks.LAST_PROFILE
    k = (job, kind)
    if k not in _SEEN:
        p = parts(job, kind)
        _SEEN[k] = None if p is None else sum(p)
    return default if _SEEN[k] is None else _SEEN[k]


def words(job, kind):
    p = parts(job, kind)
    if p is None:
        return ''
    return str(p[0]) + ''.join(f' + {v} {w}' for v, w in zip(p[1:], ('merits', 'job points', 'master levels')) if v)
