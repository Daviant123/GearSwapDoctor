"""
GearSwap Doctor: the best single upgrade for each slot of a set, and the rank where a ranked piece starts to pay
(XIGEAR_COMPARISON.md Phase 3, 2026-12-09).

  candidates()    every piece wsdist knows (or reads from the game's text) that this job can wear, slot by slot; a ranked piece at the
                  top rank of each path
  best_per_slot() the one piece per slot that helps the set most, tagged New / Rank-up / Owned / Put away / Buy
  crossover()     for a ranked piece: the lowest rank that already beats what the set wears now (binary search over the ranks wsdist lists)
  rank_plan()     for the ranked pieces the set wears: what each next rank adds
value(gear) -> number, higher is better (weapon skill damage, or minus the seconds to a weapon skill for a TP set).
"""
import re

import checks
import odyssey
import wsdist_runner as W

ARMOR_SLOTS = ('ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet')
PAIRS = {'ring1': 'ring2', 'ring2': 'ring1', 'ear1': 'ear2', 'ear2': 'ear1'}
_PATH = re.compile(r' R\d+([A-D])?$')


def path_of(e):
    m = _PATH.search(e.get('Name2', ''))
    return (m.group(1) or '') if m else ''


def top_variants(ents):
    """One entry per augment path: the highest rank wsdist lists (or the usual pick for an item without ranks)."""
    if not any('Rank' in e for e in ents):
        return [W.pick_variant(ents)]
    best = {}
    for e in ents:
        p = path_of(e)
        if p not in best or e.get('Rank', 0) > best[p].get('Rank', 0):
            best[p] = e
    if len(best) > 1:
        best.pop('', None)              # (R0 has no path letter: the lettered paths' top ranks are the choices)
    return list(best.values())


def candidates(job, items, index=None, slots=ARMOR_SLOTS, min_level=99):
    """{wsdist slot: [entries]} this job can wear (item level min_level and up)."""
    index = index or W.gear_index()
    job_l = job.lower()
    out = {s: [] for s in slots}
    for name, ents in index.items():
        its = items.by_name.get(name)
        if not its:
            continue
        it = its[0]
        if it.get('level', 0) < min_level:
            continue
        vs = [e for e in top_variants(ents) if job_l in e.get('Jobs', ())]
        if not vs:
            continue
        for slot in slots:
            bits = checks.SLOT_BITS.get(W.GS_SLOT.get(slot, slot))
            if bits and any(it['slots'] & (1 << b) for b in bits):
                out[slot].extend(vs)
    return out


def _owned_ranks(owned):
    """{item name: (best rank he owns (0 when it has none), its path)} from the search's owned options."""
    out = {}
    for ents in (owned or {}).values():
        for e in ents:
            if e['Name'] not in out or e.get('Rank', 0) > out[e['Name']][0]:
                out[e['Name']] = (e.get('Rank', 0), path_of(e))
    return out


def tag(e, owned, items, job=None):
    """(tag, words): New / Rank-up / Owned / Put away / Buy."""
    have = _owned_ranks(owned)
    name = e['Name']
    if name in have:
        rk, p = have[name]
        if p and path_of(e) and p != path_of(e):
            return 'New', f'path {path_of(e)} (yours is path {p} R{rk}): another copy'
        if e.get('Rank', 0) > rk:
            return 'Rank-up', f"you have it at R{rk}: R{e['Rank']} {path_of(e)}".rstrip()
        mine = items.by_name.get(name.lower()) or []
        if checks.USE_STORED and checks.take_out([{'x': name}], items) and mine:      # ("Use my stored gear too" is on)
            import shop
            return 'Put away', shop.put_away(mine[0])
        return 'Owned', 'in your bags'
    its = items.by_name.get(name.lower()) or []
    if its and (checks.LAST_STORED or {}).get(its[0]['id']):
        import shop
        return 'Put away', shop.put_away(its[0])
    where = ''
    if its:
        try:
            import shop
            where = shop.how(its[0], job)[0]
        except Exception:
            where = ''
    if re.search(r'auction|\bAH\b|buy|shop|vendor', where or '', re.I):
        return 'Buy', where
    return 'New', where


def best_per_slot(value, cur, cands, owned, items, job=None, progress=None, stop=None):
    """{slot: {'entry', 'gain', 'value', 'pct', 'tag', 'words'}} - the piece that helps most in each slot, alone (the rest of the set as it is).
    Slots where nothing beats the set are left out."""
    base = value(cur)
    out, ranked = {}, {}
    slots = [s for s in cands if cands[s]]
    for i, slot in enumerate(slots):
        if stop and stop():
            break
        if progress:
            progress(f'{slot}: {i + 1} of {len(slots)}')
        now = (cur.get(slot) or {})
        other = (cur.get(PAIRS[slot]) or {}).get('Name') if slot in PAIRS else None
        found = []
        for e in cands[slot]:
            if e.get('Name2') == now.get('Name2') or (other and e['Name'] == other):
                continue
            trial = dict(cur)
            trial[slot] = e
            try:
                v = value(trial)
            except Exception:
                continue
            if v > base + 1e-9:
                found.append((e, v))
        if found:
            found.sort(key=lambda x: -x[1])
            ranked[slot] = found
    # a pair of slots (rings, earrings) never gets the same piece twice: many are Rare (Cornelia's Ring), and the line says "this one piece".
    # The slot it helps more keeps it; the other gets its best different piece.
    for a_, b_ in (('ring1', 'ring2'), ('ear1', 'ear2')):
        if ranked.get(a_) and ranked.get(b_) and ranked[a_][0][0]['Name'] == ranked[b_][0][0]['Name']:
            keep, move = (a_, b_) if ranked[a_][0][1] >= ranked[b_][0][1] else (b_, a_)
            ranked[move] = [x for x in ranked[move] if x[0]['Name'] != ranked[keep][0][0]['Name']]
    for slot, found in ranked.items():
        if not found:
            continue
        e, v = found[0]
        t, words = tag(e, owned, items, job)
        out[slot] = {'entry': e, 'gain': v - base, 'value': v, 'pct': (v - base) / abs(base) * 100 if base else 0, 'tag': t, 'words': words}
    return out


def ranks_of(name, path, index=None):
    """wsdist's entries of one ranked piece on one path, lowest rank first."""
    index = index or W.gear_index()
    ents = [e for e in index.get(name.lower(), []) if 'Rank' in e and (path_of(e) == path or not path_of(e) or e.get('Rank', 0) == 0)]
    return sorted(ents, key=lambda e: e.get('Rank', 0))


def crossover(value, cur, slot, name, path='', index=None):
    """The lowest rank of a ranked piece that already beats what the set wears in that slot. Binary search over every rank 0-30 for
    Odyssey gear (odyssey.py: wsdist's listed ranks plus BG Wiki's augments between them), else over the ranks wsdist lists.
    Returns {'rank', 'value', 'top', 'top_value', 'base', 'listed', 'words', 'rp'} or None when not even the top rank beats it."""
    every = odyssey.every_rank(name, path, index)
    ents = every or ranks_of(name, path, index)
    if not ents:
        return None
    base = value(cur)
    vals = {}

    def v_at(i):
        if i not in vals:
            trial = dict(cur)
            trial[slot] = ents[i]
            vals[i] = value(trial)
        return vals[i]
    top = len(ents) - 1
    if v_at(top) <= base + 1e-9:
        return None
    lo, hi = 0, top                     # (more rank never makes a piece worse: the first index that beats the set)
    while lo < hi:
        mid = (lo + hi) // 2
        if v_at(mid) > base + 1e-9:
            hi = mid
        else:
            lo = mid + 1
    r, rt = ents[lo].get('Rank', 0), ents[top].get('Rank', 0)
    listed = [e.get('Rank', 0) for e in ents]
    pct = lambda v: (v - base) / abs(base) * 100 if base else 0  # noqa: E731
    rp = odyssey.rp_cost(0, r) if every else None
    words = (f"{name}{' path ' + path if path else ''}: R{r} already beats your current {slot}"
             + (f" ({odyssey.rp_words(0, r)} from a new one)" if every and r > 1 else '')
             + (f" (wsdist lists R{', R'.join(str(x) for x in listed)}: between R{listed[lo - 1]} and R{r} it isn't known)"
                if lo > 0 and not every else '')
             + f"; R{rt} is {pct(v_at(top)):+.1f}%")
    return {'rank': r, 'value': v_at(lo), 'top': rt, 'top_value': v_at(top), 'base': base, 'listed': listed, 'words': words, 'rp': rp}


def rank_plan(value, cur, index=None):
    """For each ranked piece the set wears: [(slot, name, path, now rank, [(rank, % on top of the set now)])] for the ranks above his
    (the ranks wsdist lists; rank_plan_lines adds what each costs in RP)."""
    out = []
    base = value(cur)
    for slot, e in cur.items():
        if not e or 'Rank' not in e:
            continue
        p = path_of(e)
        by_rank = {}                    # (R0 has no path yet: each rank's best path)
        paths = [p] if p else sorted({path_of(x) for x in (index or W.gear_index()).get(e['Name'].lower(), []) if path_of(x)}) or ['']
        for pp in paths:
            for r in ranks_of(e['Name'], pp, index):
                if r.get('Rank', 0) <= e.get('Rank', 0):
                    continue
                trial = dict(cur)
                trial[slot] = r
                v = value(trial)
                pct = (v - base) / abs(base) * 100 if base else 0
                if r['Rank'] not in by_rank or pct > by_rank[r['Rank']][1]:
                    by_rank[r['Rank']] = (r['Rank'], pct, path_of(r))
        steps = [by_rank[k][:2] for k in sorted(by_rank)]
        if steps:
            best_p = max(by_rank.values(), key=lambda x: x[1])[2]
            out.append((slot, e['Name'], p or (best_p and f'best path {best_p}'), e.get('Rank', 0), steps))
    return out


def rank_plan_lines(plan):
    lines = []
    for slot, name, p, now, steps in plan:
        best = max(steps, key=lambda s: s[1])
        tail = ', '.join(f'R{r} {pct:+.1f}%' + (f' ({odyssey.rp_words(now, r)})' if odyssey.known(name) else '') for r, pct in steps)
        lines.append(f"{name}{' ' + p if p else ''} ({slot}) R{now}: {tail}" + ('' if best[1] > 0.05 else ' - ranks add little to this set'))
    return lines


def ws_value(job, sub, ws, tp=1500, enemy_name='Apex Toad', buffs=None):
    return lambda g: W.set_damage(job, sub, ws, g, tp, enemy_name, None, None, buffs)


def tp_value(job, sub, ws_tp=1000, enemy_name='Apex Toad', buffs=None):
    """Minus the seconds to a weapon skill (so higher is better)."""
    return lambda g: -W.tp_set_value(job, sub, g, ws_tp=ws_tp, enemy_name=enemy_name, metric='time', buffs=buffs)
