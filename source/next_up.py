"""GearSwap Doctor: "What next?" - his request 2026-11-21 ("look at all of my gear ... and look at all the gear available in ffxi, what is the logical path
forward to increasing the dps output", then "yes i want you to build this and figure out how to do it for healing and pets"). What was worked out by
hand that day for his BLU (RESEARCH.md, 2026-11-21), made a tab:

  setups(...)      which weapons and weapon skill: every main hand x off hand x weapon skill, judged with his file's sets (quick), the best few then
                   rebuilt from his gear: damage per second (auto-attacks and weapon skills, wsdist's numbers, Aftermath as the weapon is kept)
  off_hands(...)   every off hand for one main hand and weapon skill (his and the game's): only a TP Bonus augment counts there (wsdist_runner.off_hand)
  path(...)        the upgrade path: his best sets from his own gear, then from every item wsdist knows; each new piece's damage per second alone, a
                   ring / earring he has one of never counted twice, pieces that only pay off together shown as one group, where each comes from
  set_path(...)    the same for a set that isn't about damage (cures: HP healed; pets: the pet judges' numbers): gear_opt's judges and their ideas

The numbers are wsdist's (Kastra's simulator) with his buffs and monster; they rank well, the exact damage isn't checked against the game yet.
"""
import re

import checks
import doctor
import gs_create
import rema
import ws_all
import wsdist_runner as W

DUAL_JOBS = ('NIN', 'DNC', 'THF', 'BLU')            # (Dual Wield from the job itself; /NIN and /DNC give it to any main job)
TWO_HANDED = W.TWO_HANDED


def can_dual(job, sub):
    return (job or '').upper() in DUAL_JOBS or (sub or '').upper() in ('NIN', 'DNC')


def owned(character):
    """(item ids in the inventory and wardrobes, {name: count}). Reads Steward's saved bags (and with them the augments: Tizona's "Path: A")."""
    bags = checks.load_bags(character) or {}
    ids, counts = set(), {}
    for b, c in bags.items():
        if b.startswith('_') or b not in checks.EQUIP_BAGS:
            continue
        ids |= set(c)
    return ids, counts


# ------------------------------------------------------------------ the sets in his file
def ws_base(loaded):
    """The set GearSwap wears for a weapon skill with no set of its own: sets.precast.WS (Mote) or sets.WS (his BLU file)."""
    paths = {s['path'] for s in loaded.sets}
    for p in ('sets.precast.WS', 'sets.WS'):
        if p in paths:
            return p
    return None


def _gear(loaded, path):
    for s in loaded.sets:
        if s['path'] == path:
            return dict(s['gear'])
    return {}


def ws_gear(loaded, ws):
    """His set for a weapon skill (by its name, aliases too), else his base weapon skill set."""
    have = ws_all._sets_by_ws(loaded, W.ws_list())
    if ws in have:
        return dict(have[ws]['gear']), have[ws]['path']
    b = ws_base(loaded)
    return (_gear(loaded, b), b) if b else ({}, None)


def tp_path(loaded):
    """His main fighting set: the plainest TP set (sets.engaged, sets.TP.Standard / Normal ...)."""
    rows = [s for s in loaded.sets if doctor.is_tp_set(s['path']) and s['gear']]
    if not rows:
        return None

    def rank(s):
        p = s['path'].lower()
        plain = 0 if p in ('sets.engaged', 'sets.tp') else 1 if re.search(r'\.(standard|normal|default|base)$', p) else 2
        return (plain, p.count('.'), len(p))
    return min(rows, key=rank)['path']


def with_weapons(gear, main, off):
    g = {k: v for k, v in gear.items() if k.lower() not in ('main', 'sub')}
    g['main'] = {'name': main, 'augments': [], 'bag': None}
    if off:
        g['sub'] = {'name': off, 'augments': [], 'bag': None}
    return g


# ------------------------------------------------------------------ weapons
def _entry(name, items, index):
    ents = W.entries_for(name, items, index)
    return W.pick_variant(ents, W._bag_augs(name, items)) if ents else None


def _skills(job):
    """The kinds of weapon the job's weapon skills use (gs_create's list for the job): Sword, Club for a BLU."""
    out = []
    for ws in gs_create.WS.get(job, []):
        s = W.ws_skill(ws)
        if s and s not in out:
            out.append(s)
    return out


def weapons(job, items, index, owned_ids, off=False, top=4, skills=None):
    """[{name, entry, owned}] the job can hold: all of his, and the strongest few of each kind he doesn't have (by DMG; for the off hand an
    augmented TP Bonus first: it's the only one that counts there). One-handed only for the off hand."""
    jl = job.lower()
    skills = skills or _skills(job)
    mine, theirs = {}, {}
    for iid in owned_ids:
        it = items.by_id.get(iid)
        e = it and _entry(it['en'], items, index)
        if e and e.get('Type') == 'Weapon' and jl in e['Jobs'] and e.get('Skill Type') in skills:
            mine[e['Name']] = W.his_prime(e, owned_ids, items, index)[0]
    for es in index.values():
        for e in es:
            if e.get('Type') != 'Weapon' or jl not in e.get('Jobs', []) or e.get('Skill Type') not in skills or e['Name'] in mine:
                continue
            o = theirs.get(e['Name'])
            if o is None or _rank_no(e) > _rank_no(o):
                theirs[e['Name']] = e
    if off:
        mine = {k: v for k, v in mine.items() if v.get('Skill Type') not in TWO_HANDED}
        theirs = {k: v for k, v in theirs.items() if v.get('Skill Type') not in TWO_HANDED}

    def strength(e):                                      # (an Ultimate Weapon first for the main hand: it's what he built his job around)
        tpb = W.off_hand(e, items).get('TP Bonus', 0) if off else 0
        fam = rema.family(e['Name'])
        return (tpb, 0 if off or not fam else 1 if fam == 'Aeonic' else 2, e.get('DMG', 0))
    out = [{'name': n, 'entry': e, 'owned': True} for n, e in sorted(mine.items(), key=lambda kv: strength(kv[1]), reverse=True)]
    by_kind = {}
    for n, e in sorted(theirs.items(), key=lambda kv: strength(kv[1]), reverse=True):
        lst = by_kind.setdefault(e.get('Skill Type'), [])
        if len(lst) < top:
            lst.append({'name': n, 'entry': e, 'owned': False})
    for lst in by_kind.values():
        out += lst
    return out


def _rank_no(e):
    m = re.search(r' r(\d+)', e['Name2'].lower())
    return int(m.group(1)) if m else 0


def weapon_skills(job, main, loaded, items, index):
    """The weapon skills worth trying with a main hand: the job's own (gs_create), the ones his file has a set for, the weapon's own Aftermath one.
    Never one the game won't let him use (ws_all.choices' notes)."""
    out = []
    for c in ws_all.choices(job, main, loaded, items, index, W):
        if c['tick'] and not c['note']:
            out.append(c['ws'])
    own = rema.linked_ws(main)
    if own and own in W.ws_list() and own not in out and rema.ws_weapon(own) == main:
        out.append(own)
    liked = gs_create.WS.get(job, [])                     # (the weapon's own first, then the job's picks in their order)
    return sorted(out, key=lambda w: (w != own, liked.index(w) if w in liked else len(liked)))


# ------------------------------------------------------------------ judging one setup
def _buffs(buffs, aftermath='auto'):
    b = dict(buffs or {})
    b['aftermath'] = aftermath
    return b


def judge(job, sub, main, off, ws, loaded, owned_ids, items, index, enemy='Apex Toad', tp=1000, buffs=None, build=False):
    """One setup: {ws_dmg, dps, ws_set, tp_set, level, note, cycle, reach}. build False: his file's sets as they are (with these weapons); True:
    wsdist's best sets from owned_ids (his gear, or every item). dps: one whole TP-and-weapon-skill cycle (wsdist_runner.dps_cycle: the TP the
    weapon skill gives back, the TP really reached, the 2 s after it - math audit #11); ws_dmg: the weapon skill's damage at the TP really
    reached (cycle['tp_at']). reach: the TP his weapon skill set is built for - where tp really lands with his TP set (#21)."""
    bf = _buffs(buffs)
    wg, wp = ws_gear(loaded, ws)
    tg = _gear(loaded, tp_path(loaded)) if tp_path(loaded) else {}
    o, cur, notes, _ = W.plan_ws(job, sub, ws, with_weapons(wg, main, off), [], owned_ids if build else set(), items, index)
    ot, ct, _n, _s = W.plan_ws(job, sub, None, with_weapons(tg, main, off), [], owned_ids if build else set(), items, index)
    stage = None
    if cur.get('main'):                                       # (his own stage of a Prime weapon, with his file's sets too - 2026-12-30)
        cur['main'], stage = W.his_prime(cur['main'], owned_ids, items, index)
        if ct.get('main'):
            ct['main'] = W.his_prime(ct['main'], owned_ids, items, index)[0]
    reach = tp
    if build:
        try:
            reach = W.reached_tp(job, sub, ct, tp, enemy, buffs=bf)
        except Exception:
            reach = tp
        best, _dmg, _now = W.best_ws_set(job, sub, ws, o, cur, tp=reach, enemy_name=enemy, buffs=bf,
                                         path=wp)              # (its own seed; a set named for damage taken keeps 0 / 0 - #12, #18)
    else:
        best = cur
    curve = W.ws_curve(job, sub, ws, best, tp=tp, enemy_name=enemy, buffs=bf)
    info = {}
    if build:
        tbest, dps, _v = W.best_tp_set(job, sub, ot, ct, ws_tp=tp, enemy_name=enemy, metric='dps', buffs=bf, ws_damage=curve, info=info,
                                       path=tp_path(loaded))
        cyc = (info.get('cycle') or (None, None))[1]
    else:
        tbest, dps = ct, W.tp_set_value(job, sub, ct, ws_tp=tp, enemy_name=enemy, metric='dps', buffs=bf, ws_damage=curve, info=info)
        cyc = info.get('cycle')
    dmg = cyc['ws_damage'] if cyc else float(curve)
    level = rema.level_for('auto', cur.get('main'))
    fam = rema.family(main)
    note = ''
    if fam and level:
        own = rema.linked_ws(main)
        note = (f'Aftermath Lv.{level} kept up' + (f' with {own}' if own and own != ws else '') if fam not in ('Relic', 'Aeonic') else 'Aftermath counted')
    if stage and stage < 4:
        note = f"your {'unfinished ' if stage == 2 else 'first '}{main}: no Aftermath" + (', and the item says it "slowly devours your soul"' if stage == 2 else '')
    if off and W.builtin_tp_bonus(off, items) and (cur.get('sub') or {}).get('TP Bonus') == 0:
        note = (note + '; ' if note else '') + f"{off}'s TP Bonus doesn't count in the off hand"
    return {'ws_dmg': dmg, 'dps': dps, 'ws_set': best, 'tp_set': tbest, 'level': level, 'note': note, 'notes': notes, 'cycle': cyc,
            'curve': curve, 'reach': reach}


def setups(job, sub, loaded, owned_ids, items, index, enemy='Apex Toad', tp=1000, buffs=None, mains=None, offs=None, rebuild=3, progress=None,
           stop=None):
    """Every main hand x off hand x weapon skill, best first: [{main, off, ws, owned (both weapons his), quick, dps, ws_dmg, note, built}].
    Judged with his own sets first (quick); the best `rebuild` are then built from his gear (built True, dps from those sets)."""
    mains = mains if mains is not None else [w['name'] for w in weapons(job, items, index, owned_ids, top=2)]
    dual = can_dual(job, sub)
    if offs is None:
        offs = [w['name'] for w in weapons(job, items, index, owned_ids, off=True, top=2)] if dual else []
    mine = {items.by_id[i]['en'] for i in owned_ids if i in items.by_id}
    combos = []
    for m in mains:
        e = _entry(m, items, index)
        two = e and e.get('Skill Type') in TWO_HANDED
        early = (W.his_prime(e, owned_ids, items, index)[1] or 9) < 4        # (its own weapon skill comes with the last two stages)
        for ws in weapon_skills(job, m, loaded, items, index):
            if early and rema.linked_ws(m) == ws:
                continue
            for o in ([None] if two or not offs else [x for x in offs if x != m]):
                combos.append((m, o, ws))
    rows = []
    for i, (m, o, ws) in enumerate(combos):
        if stop and stop():
            break
        if progress:
            progress(f'{m}{" / " + o if o else ""}, {ws} ({i + 1} of {len(combos)})')
        try:
            r = judge(job, sub, m, o, ws, loaded, owned_ids, items, index, enemy, tp, buffs)
        except Exception as ex:
            rows.append({'main': m, 'off': o, 'ws': ws, 'error': str(ex), 'dps': 0, 'quick': 0})
            continue
        rows.append({'main': m, 'off': o, 'ws': ws, 'quick': r['dps'], 'dps': r['dps'], 'ws_dmg': r['ws_dmg'], 'note': r['note'], 'built': False,
                     'owned': m in mine and (o is None or o in mine)})
    rows.sort(key=lambda r: -r['dps'])
    done = 0
    for r in rows:
        if done >= rebuild or (stop and stop()):
            break
        if r.get('error'):
            continue
        if progress:
            progress(f"building the best sets from your gear: {r['main']}{' / ' + r['off'] if r['off'] else ''}, {r['ws']}")
        try:
            b = judge(job, sub, r['main'], r['off'], r['ws'], loaded, owned_ids, items, index, enemy, tp, buffs, build=True)
            r.update(dps=b['dps'], ws_dmg=b['ws_dmg'], built=True)
        except Exception:
            pass
        done += 1
    rows.sort(key=lambda r: (not r['built'], -r['dps']))
    return rows


def off_hands(job, sub, main, ws, loaded, owned_ids, items, index, enemy='Apex Toad', tp=1000, buffs=None, progress=None, stop=None):
    """Every off hand worth trying with this main hand and weapon skill (his and the game's strongest), best first."""
    offs = [w for w in weapons(job, items, index, owned_ids, off=True, top=4) if w['name'] != main]
    rows = []
    for i, w in enumerate(offs):
        if stop and stop():
            break
        if progress:
            progress(f"{w['name']} ({i + 1} of {len(offs)})")
        try:
            r = judge(job, sub, main, w['name'], ws, loaded, owned_ids, items, index, enemy, tp, buffs)
        except Exception as ex:
            rows.append({'off': w['name'], 'owned': w['owned'], 'error': str(ex), 'dps': 0})
            continue
        rows.append({'off': w['name'], 'owned': w['owned'], 'dps': r['dps'], 'ws_dmg': r['ws_dmg'], 'note': r['note'],
                     'tpb': W.off_hand(w['entry'], items).get('TP Bonus', 0)})
    rows.sort(key=lambda r: -r['dps'])
    return rows


# ------------------------------------------------------------------ the upgrade path
PAIR = {'ear1': 'ear2', 'ear2': 'ear1', 'ring1': 'ring2', 'ring2': 'ring1'}


def _dup(gear, slot, entry):
    """The same ring / earring already in the other slot of the pair: he'd need two."""
    p = PAIR.get(slot)
    return bool(p) and (gear.get(p) or {}).get('Name') == entry.get('Name')


def path(job, sub, main, off, ws, loaded, owned_ids, items, index, enemy='Apex Toad', tp=1000, buffs=None, progress=None, stop=None, all_ids=None):
    """{'own': judge(his gear), 'all': judge(every item), 'steps': [{name, slot, set, gain, was, yours, how, wiki}], 'group': {names, gain}}.
    gain: damage per second the piece adds alone in his best set. 'yours': he has it already (a free change)."""
    import shop
    bf = _buffs(buffs)
    all_ids = all_ids if all_ids is not None else set(items.by_id)
    if progress:
        progress('your best sets from your own gear')
    own = judge(job, sub, main, off, ws, loaded, owned_ids, items, index, enemy, tp, buffs, build=True)
    if stop and stop():
        return None
    if progress:
        progress('the best sets from every item in the game (a couple of minutes)')
    top = judge(job, sub, main, off, ws, loaded, all_ids, items, index, enemy, tp, buffs, build=True)
    base = own['dps']
    curve = own['curve']
    cyc = own['cycle'] or W.dps_cycle(0, 1, 1, tp, curve)
    t_ws = cyc['seconds']                                 # (seconds per weapon skill: rounds + the 2 s after it - math audit #11)
    tp_at = int(round(cyc['tp_at']))                      # (a weapon skill set piece counts at the TP really reached)
    d0 = W.set_damage(job, sub, ws, own['ws_set'], tp=tp_at, enemy_name=enemy, buffs=bf)
    mine = {items.by_id[i]['en'].lower() for i in owned_ids if i in items.by_id}
    found = {}
    if progress:
        progress('what each new piece adds')
    for which, cur, best in (('Weapon skill', own['ws_set'], top['ws_set']), ('Fighting', own['tp_set'], top['tp_set'])):
        for slot in W.SLOT_MAP.values():
            if slot in ('main', 'sub', 'ranged') or (stop and stop()):
                continue
            b, a = best.get(slot), cur.get(slot)
            if not b or b.get('Name') == 'Empty' or (a or {}).get('Name2') == b['Name2']:
                continue
            tries = [slot] + ([PAIR[slot]] if slot in PAIR else [])
            gain, where = None, slot
            for s in tries:
                if _dup(cur, s, b) or (cur.get(s) or {}).get('Name2') == b['Name2']:
                    continue
                one = dict(cur)
                one[s] = b
                try:
                    g = ((W.set_damage(job, sub, ws, one, tp=tp_at, enemy_name=enemy, buffs=bf) - d0) / t_ws if which == 'Weapon skill' else
                         W.tp_set_value(job, sub, one, ws_tp=tp, enemy_name=enemy, metric='dps', buffs=bf, ws_damage=curve) - base)
                except Exception:
                    continue
                if gain is None or g > gain:
                    gain, where = g, s
            if gain is None:
                continue
            key = b['Name2']
            e = found.setdefault(key, {'name': b['Name2'], 'item': b['Name'], 'uses': [], 'gain': 0, 'yours': b['Name'].lower() in mine,
                                       'covers': [W.GS_SLOT.get(x, x) for x in W.entry_covers(b)]})   # (Onca Suit: the legs come off)
            e['uses'].append((which, W.GS_SLOT[where], (cur.get(where) or {}).get('Name2', ''), gain))
            e['gain'] += gain
    steps = sorted((e for e in found.values() if e['gain'] > 0.5), key=lambda e: -e['gain'])
    lone = [e for e in found.values() if e['gain'] <= 0.5]
    group = None
    if lone:                                              # (pieces that only pay off together: Dual Wield / haste balanced across the set)
        g = dict(own['tp_set'])
        names = []
        for e in lone:
            for which, gs, _was, _g in e['uses']:
                if which == 'Fighting':
                    s = W.SLOT_MAP[gs]
                    g[s] = top['tp_set'][s]
                    names.append(e['name'])
        if names:
            try:
                gg = W.tp_set_value(job, sub, g, ws_tp=tp, enemy_name=enemy, metric='dps', buffs=bf, ws_damage=curve) - base
                group = {'names': names, 'gain': float(gg)} if gg > 0.5 else None
            except Exception:
                group = None
    for e in steps + (lone if group else []):
        hit = items.find(e['item'])
        e['how'], e['wiki'] = shop.how(hit[0], job) if hit else ('', '')
    return {'own': own, 'all': top, 'base': base, 'best': top['dps'], 'file': None, 'steps': steps, 'group': group, 'time_per_ws': t_ws}


def step_text(e):
    uses = '; '.join(f"{w.lower()} {gs}" + (f' (in place of {was})' if was else '') for w, gs, was, _g in e['uses'])
    off = f" ({', '.join(e['covers'])} come off: nothing can be worn there with it)" if e.get('covers') else ''
    return f"{e['name']}: {uses}{off}"


# ------------------------------------------------------------------ sets that aren't about damage (cures, pets)
def set_path(row, ctx, every, n=10):
    """(the set's judge result, [(slot, item, more)]): his best from his own gear and the pieces he doesn't have that add the most to it, in the
    judge's own numbers (cures: HP healed; pets: the pet judges' points, wyvern breath: % breath damage)."""
    import gear_opt
    r = gear_opt.judge(row, ctx)
    if not r:
        return None, []
    return r, gear_opt.ideas(row, r, ctx, every, n)


def unit(row, r):
    """What the numbers of a set_path are in."""
    import healing
    import job_sets
    f = (r or {}).get('focus') or row.get('focus') or ''
    hk = (job_sets.FOCUS.get(f) or {}).get('healing')
    if hk:
        return healing.KINDS[hk]['unit'] or 'points'
    if f == 'Wyvern breath':
        return '% breath damage'
    return 'points'


PET_FOCUS = ('Blood Pact', 'Ready', 'Geocolure', 'Indicolure', 'Entrust', 'Wyvern breath')


def is_care(row):
    """A set for cures or a pet (what page 4 lists): healing.py's kinds, the automaton's, the avatar's, the jug pet's, the luopan's, the wyvern's."""
    import job_sets
    if row.get('judge') == 'pup':
        return True
    if row.get('judge') != 'job':
        return False
    f = row.get('focus') or ''
    return bool((job_sets.FOCUS.get(f) or {}).get('healing')) or f.startswith(PET_FOCUS)


# ------------------------------------------------------------------ healing, enhancing, enfeebling, nuking, pets (his request 2026-11-25)
KINDS = ('Healing', 'Enhancing', 'Enfeebling', 'Nuking', 'Pets')
ENHANCING = ('Enhancing', 'Barspells', 'Refresh (cast)', 'Stoneskin', 'Aquaveil', 'Phalanx', 'Fast cast: enhancing', 'Fast cast: Stoneskin')
ENFEEBLING = ('Enfeebling', 'Elemental enfeeble', 'Impact', 'Songs: enfeeble', 'Ninjutsu enfeeble', 'Stun', 'Absorb')
NUKING = ('Ninjutsu damage', 'Ninjutsu burst', 'Quick Draw: damage')


def kind_of(row, job):
    """Which page-4 list a set goes in: 'Healing', 'Enhancing', 'Enfeebling', 'Nuking', 'Pets' - or None. A nuke set (black, scholar, magical
    blue magic) is judged by wsdist's spell damage (nuke_path); the rest by the Doctor's own judges (set_path)."""
    import job_sets
    import magic
    if row.get('judge') == 'pup':
        return 'Pets'
    if row.get('judge') == 'wsdist':
        try:
            k = magic.kind_of(row['path'], job)
        except Exception:
            k = None
        return 'Nuking' if k and k[0] in ('nuke', 'blue') else None
    if row.get('judge') != 'job':
        return None
    f = row.get('focus') or ''
    if (job_sets.FOCUS.get(f) or {}).get('healing'):
        return 'Healing'
    if f.startswith(PET_FOCUS):
        return 'Pets'
    if f.startswith(ENHANCING):
        return 'Enhancing'
    if f.startswith(ENFEEBLING):
        return 'Enfeebling'
    if f.startswith(NUKING):
        return 'Nuking'
    return None


def nuke_path(row, job, sub, loaded, owned_ids, items, index, enemy='Apex Toad', buffs=None, all_ids=None, n=10, stop=None):
    """A nuke set's path forward, in damage of one cast (wsdist's spell maths, magic.py): {'spell', 'now', 'own', 'all',
    'ideas': [(gs slot, item, damage more)]}. own: the best from his gear; all: from every item wsdist knows; each idea is one piece of that
    set put alone into his best set."""
    import magic
    spell, burst = magic.spell_for(row['path'], job)
    opts = magic.default_options(job, spell, burst)
    worn, _under = magic.merged_gear(loaded, row['path'], job)
    weapons = [(s['path'], s['gear']) for s in loaded.sets if s['path'].startswith('sets.weapons')]
    free = magic.free_weapons(job)
    bf = _buffs(buffs)
    owned, cur, _notes = magic.plan(job, sub, worn, weapons, owned_ids, items, index, free=free)
    best, dmg, now = magic.best_set(job, sub, spell, owned, cur, enemy_name=enemy, buffs=bf, opts=opts)
    out = {'spell': magic.words(spell, opts), 'now': now, 'own': dmg, 'all': dmg, 'ideas': []}
    if stop and stop():
        return out
    all_ids = all_ids if all_ids is not None else set(items.by_id)
    every, _c, _n = magic.plan(job, sub, worn, weapons, all_ids, items, index, free=free)
    top, top_dmg, _ = magic.best_set(job, sub, spell, every, best, enemy_name=enemy, buffs=bf, opts=opts)
    out['all'] = top_dmg
    mine = {items.by_id[i]['en'].lower() for i in owned_ids if i in items.by_id}
    found = []
    for slot, e in top.items():
        if stop and stop():
            break
        if not e or e.get('Name') in (None, 'Empty') or (best.get(slot) or {}).get('Name2') == e.get('Name2'):
            continue
        if e['Name'].lower() in mine:
            continue
        pair = {'ear1': 'ear2', 'ear2': 'ear1', 'ring1': 'ring2', 'ring2': 'ring1'}.get(slot)
        if pair and (best.get(pair) or {}).get('Name') == e['Name']:
            continue
        g = dict(best)
        g[slot] = e
        try:
            v = magic.value(job, sub, spell, g, enemy_name=enemy, buffs=bf, opts=opts)
        except Exception:
            continue
        if v > dmg:
            found.append((W.GS_SLOT.get(slot, slot), e['Name'], v - dmg))
    out['ideas'] = sorted(found, key=lambda x: -x[2])[:n]
    return out
