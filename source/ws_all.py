"""Every weapon skill set for one weapon at once (his request 2026-11-21: "Build all of a weapon's weapon skills at once. One button builds
every set for one weapon ... and writes them, after your click and with a backup"), and what each changed slot is worth (his request the same
day: "Compare a set before and after ... with the damage change per slot, before anything is written to your file").

choices(): the weapon's weapon skills (wsdist's table for its kind of weapon), ticked when the Doctor recommends it for the job or the file has a
set for it. build(): wsdist's best set from his own gear for each, with the damage of what he wears for it today (its own set, or
sets.precast.WS when it has none: that's what GearSwap puts on then) and each slot's share. edits(): fixer edits, new sets and changed slots.
"""
import re

import doctor
import gs_create
import rema
import wsdist_runner

BASE = 'sets.precast.WS'

# Main jobs that can learn it, and the weapons that give it to any job (BG Wiki, read 2026-11-21). Only those checked so far: the rest are left to him.
# One table with wsdist_runner's (Savage Blade added 2026-11-28: a Bard only with Naegling or Kaja Sword in the main hand).
JOB_ONLY = wsdist_runner.WS_LEARNED


def weapon_skill(main, items, index, W):
    """'Sword' for Naegling (wsdist's entry), None when wsdist doesn't know the weapon."""
    ents = W.entries_for(main, items, index) if main else None
    return W.pick_variant(ents).get('Skill Type') if ents else None


def _sets_by_ws(loaded, known):
    out = {}
    for s in loaded.sets:
        ws = doctor.ws_of(s['path'], known)
        if ws and ws not in out:
            out[ws] = s
    alias = getattr(loaded, 'aliases', {}) or {}
    for a, canon in alias.items():                     # (a second name: the set itself is listed under its first name)
        ws = doctor.ws_of(a, known)
        if ws and ws not in out:
            for s in loaded.sets:
                if s['path'] == canon:
                    out[ws] = s
    return out


def choices(job, main, loaded, items, index, W):
    """[{ws, have (the set's path or None), tick, note}] for the weapon's kind, in wsdist's order."""
    skill = weapon_skill(main, items, index, W)
    if not skill:
        return []
    known = W.ws_list()
    have = _sets_by_ws(loaded, known) if loaded is not None else {}
    liked = set(gs_create.WS.get(job, []))
    out = []
    for ws in W._ws_table().get(skill, []):
        own = rema.ws_weapon(ws)
        need = rema.needs_weapon(ws)
        note, tick = '', ws in liked or ws in have
        if own and own != main and need == 'always':
            continue                                       # (Knights of Round without Excalibur: the game won't do it)
        lim = JOB_ONLY.get(ws)
        if lim and job not in lim[0] and main not in lim[1]:
            note, tick = (f"{job} can't learn it (only {', '.join(lim[0])}, or holding {' / '.join(lim[1])})" if lim[0]
                          else f"only while holding {' / '.join(lim[1])}"), False
        if own and own != main and need == 'quest':
            note, tick = f"needs {own}, or {rema.QUEST[rema.family(own)]} done", False
        out.append({'ws': ws, 'have': have[ws]['path'] if ws in have else None, 'tick': tick, 'note': note})
    return out


def _variants(loaded):
    """{item name: [(augments, uses in weapon skill sets)]}: the augmented copies his file names (Ankou's Mantle STR / VIT / DEX ...)."""
    out = {}
    for s in loaded.sets:
        in_ws = 1 if '.WS' in s['path'] or 'WS[' in s['path'] else 0
        for g in s['gear'].values():
            if isinstance(g, dict) and g.get('augments'):
                lst = out.setdefault(g['name'], [])
                for i, (aug, n) in enumerate(lst):
                    if aug == list(g['augments']):
                        lst[i] = (aug, n + in_ws)
                        break
                else:
                    lst.append((list(g['augments']), in_ws))
    return out


def W_aug(entry):
    import wsdist_runner as W
    return W.AUGMENTED.get(entry.get('Name2'))


def gs_value(entry, items, variants):
    """How a wsdist item goes into his file: the game's short name, or his own augmented copy (the one whose first stat matches wsdist's
    pick - 'Ankou's Mantle STR ...' -> his STR+20 one - else the one his weapon skill sets use most)."""
    name = doctor._gs_name(entry, items)
    if W_aug(entry):                                    # (one of his augmented copies, read from his bags: that copy)
        return doctor.gs_item(entry, items)
    vs = variants.get(name) or variants.get(entry['Name'])
    if not vs:
        return name
    words = entry.get('Name2', '')[len(entry['Name']):].split()
    stat = words[0].upper() if words else ''
    if stat in ('STR', 'DEX', 'VIT', 'AGI', 'INT', 'MND', 'CHR'):
        for aug, _n in vs:
            if any(a.upper().startswith(stat + '+') for a in aug):
                return {'name': name, 'augments': aug}
    aug = max(vs, key=lambda v: v[1])[0]
    return {'name': name, 'augments': aug}


def _gear_of(loaded, path):
    for s in loaded.sets:
        if s['path'] == path:
            return dict(s['gear'])
    return {}


def build(job, sub, main, picks, loaded, owned_ids, items, index, W, tp=1500, enemy='Apex Toad', buffs=None, progress=None, stop=None, off=None):
    """[{ws, path, new, now, best, now_dmg, dmg, slots: [(slot, now, new, damage change)], error}] for each picked weapon skill."""
    known = W.ws_list()
    have = _sets_by_ws(loaded, known)
    variants = _variants(loaded)
    weapons = {'main': {'name': main, 'augments': [], 'bag': None}}
    if off:
        weapons['sub'] = {'name': off, 'augments': [], 'bag': None}
    out = []
    for i, ws in enumerate(picks):
        if stop and stop():
            break
        if progress:
            progress(f'{ws} ({i + 1} of {len(picks)})')
        s = have.get(ws)
        path = s['path'] if s else f'{BASE}["{ws}"]'
        gear = dict(s['gear']) if s else _gear_of(loaded, BASE)
        for k in [k for k in gear if k.lower() in ('main', 'sub')]:
            gear.pop(k)
        gear.update(weapons)
        row = {'ws': ws, 'path': path, 'new': s is None}
        try:
            owned, cur, notes, _skill = W.plan_ws(job, sub, ws, gear, [], owned_ids, items, index)
            best, dmg, now = W.best_ws_set(job, sub, ws, owned, cur, tp=tp, enemy_name=enemy, buffs=buffs,
                                           path=path)          # (its own seed; a set named for damage taken keeps 0 / 0 - #12, #18)
        except Exception as e:                              # (one weapon skill failing doesn't stop the rest)
            row['error'] = f'wsdist could not simulate it: {e}'
            out.append(row)
            continue
        for p1, p2 in (('ear1', 'ear2'), ('ring1', 'ring2')):    # (an item stays on the side it is on)
            c1, c2 = (cur.get(p1) or {}).get('Name'), (cur.get(p2) or {}).get('Name')
            if best[p1]['Name'] == c2 or best[p2]['Name'] == c1:
                best[p1], best[p2] = best[p2], best[p1]
        slots = []
        for wslot, gs in W.GS_SLOT.items():
            if wslot in ('main', 'sub', 'ranged'):
                continue
            a = cur.get(wslot)
            b = best.get(wslot)
            an = a['Name2'] if a and a.get('Name') != 'Empty' else None
            bn = b['Name2'] if b and b.get('Name') != 'Empty' else None
            if bn and an != bn:
                one = dict(cur)
                one[wslot] = b
                try:
                    gain = W.set_damage(job, sub, ws, one, tp=tp, enemy_name=enemy, buffs=buffs) - now
                except Exception:
                    gain = None
                slots.append((gs, doctor._gs_name(a, items) if an else '', gs_value(b, items, variants), gain))
        row.update(now=now, dmg=dmg, slots=slots, notes=notes,
                   best={W.GS_SLOT[k]: gs_value(v, items, variants) for k, v in best.items()
                         if W.GS_SLOT.get(k) not in ('main', 'sub', 'range', None) and v.get('Name') != 'Empty'})
        out.append(row)
    return out


def edits(results, loaded, ticked=None):
    """fixer edits for the results he kept (ticked: the weapon skills; None = all): a new set for one the file doesn't have (with every slot,
    so it stands on its own), the changed slots for one it has."""
    anchors = [s['path'] for s in loaded.sets]
    out = []
    for r in results:
        if r.get('error') or (ticked is not None and r['ws'] not in ticked):
            continue
        if r['new']:
            out.append(('new', r['path'], dict(r['best']), anchors))
        elif r['slots']:
            out.append(('slots', r['path'], {gs: new for gs, _old, new, _g in r['slots']}))
    return out


def gain_text(r):
    if r.get('error'):
        return r['error']
    if not r['now']:
        return f"{r['dmg']:,.0f}"
    pct = (r['dmg'] / r['now'] - 1) * 100
    return f"{r['now']:,.0f} -> {r['dmg']:,.0f} ({pct:+.1f} %)"


def slot_text(gain):
    return '' if gain is None else f'{gain:+,.0f}'


def safe_name(ws):
    return re.sub(r'[^A-Za-z]', '', ws)
