"""
GearSwap Doctor: a Geomancer's luopan sets (sets.idle.Pet, sets.idle.PDT.Pet, sets.idle.TPEat.Pet, sets.idle.Pet.Engaged ...).

Fixed by hand on 2026-12-24 (MyAlt's PDT.Pet had Agwu's Gages where the Mitaines go, MyChar's Pet set Merlinic hands): the Doctor now judges and
builds them itself. idle.py leaves pet sets alone on purpose (it only counts your own numbers), so they are judged here, through job_sets.judge.

What counts, in this order (BG Wiki Luopan / Geomancer, RESEARCH.md "Geomancer"):
  1. The luopan's damage taken. It has -50 % of its own and stops at -87.5 %, so gear only helps up to -37.5 %. "Luopan: Damage taken" and
     "Pet: Damage taken" both count (Idris -25, Geo. Mitaines +3 -13 / +2 -12 / +1 -11 / base -10, Dunna -5, Psycloth Lappas -4, Lifestream Cape
     augment -2 ...). Magic and physical are counted apart: Handler's Earring (-3, +1 -4) is physical only.
  2. Then its Regen (the luopan loses HP every tick; Regen keeps it out longer): Nantosuelta's Cape augment Pet: "Regen" +10 / +5, Bagua Sandals,
     Azimuth Hood, Isa Belt, Hypaspist Earring.
  3. Then your own damage taken, your Refresh and your movement speed (the same weights between them as idle.py's 'Balanced' idle set:
     Refresh +1 is worth 0.6 % of damage taken, so Agwu's Robe or a Shneddick Ring he chose isn't swapped out for a sliver of damage taken).
The points are strict on purpose: 1 % of luopan damage taken under the cap is worth more than any Regen, and Regen more than your own damage
taken, so the set is never taken below the cap to gain something further down the list.

A handbell (Dunna, Nepote Bell, Filiae Bell, Eminent Bell, Matre Bell ...) goes in the range slot, and ammo can't be worn with it: a set with a
handbell gets ammo="empty", or the bell comes off when the ammo goes on.

Why the item text is read again here: Windower's text writes "Luopan: Damage taken -25%" and healing.parse_text doesn't stop at "Luopan:", so it
counts that -25 % as YOUR damage taken (and Bagua Sandals' luopan Regen as yours). For these sets every piece is read again here (retag): the
luopan's part apart from yours.
"""
import re

import healing

CAP = 37.5                      # luopan damage taken from gear: -87.5 % cap less its own -50 %
INNATE = 50
HANDBELL_SKILL = 45             # (items.lua: skill=45 is a handbell)
BELL_NAMES = ('dunna', 'nepote bell', 'filiae bell', 'eminent bell', 'matre bell', 'prinseps bell', 'sinew bell', 'tsunamachi', 'mericulous bell')

# points: luopan damage taken first, then its Regen, then your own damage taken / Refresh / movement (see above).
# (refresh and move were missing until the 2026-12-24 review: the builder swapped Agwu's Robe (Refresh +3) for Nyame Mail and a Shneddick Ring for
#  a Defending Ring for a sliver of damage taken. Their weights against damage taken are idle.py's 'Balanced' ones: pdt 10 + mdt 10, refresh 12,
#  your own regen 6, move 0.5. As in idle.py, your damage taken under its cap still comes first: Nyame Mail's -9 % beats Agwu's Robe's Refresh +3.)
PTS = {'lu_phys': 100, 'lu_magic': 100, 'lu_regen': 1, 'phys': 0.005, 'magic': 0.005, 'refresh': 0.006, 'regen': 0.003, 'move': 0.00025}
# keys an item must have one of to be worth trying in a luopan set
POOL_KEYS = ('lu_dt', 'lu_pdt', 'lu_mdt', 'lu_regen', 'dt', 'pdt', 'mdt', 'dt2', 'pdt2', 'mdt2', 'refresh', 'regen', 'move')
FOCUS_ENTRY = {'pts': PTS, 'show': ['lu_magic', 'lu_phys', 'lu_regen', 'phys'], 'caps': {},
               'how': 'Luopan out: its damage taken to the cap first (it has -50 % of its own, -87.5 % is the most, so -37.5 % from gear: Idris, '
                      'Geo. Mitaines, Dunna, Psycloth Lappas, Lifestream Cape; Handler\'s Earring is physical only), then its Regen (Nantosuelta\'s '
                      'Cape, Bagua Sandals, Azimuth Hood, Isa Belt), then your own damage taken. A handbell in range means ammo "empty".'}

# where the luopan's / pet's part of an item's text starts and ends
_START = re.compile(r'(?<!Summoned )\b(?:Luopan|Pet):')
_END = re.compile(r'(?:\bSet:|Unity Ranking:|Latent effect|Avatar:|Wyvern:|Automaton:|Enchantment:|Reives:|Campaign:|Assault:|Salvage:|'
                  r'Dynamis[^:]{0,20}:|Besieged:|Nighttime:|Daytime:|Dusk[^:]{0,12}:|Dawn[^:]{0,12}:|\bOn [A-Za-z]+:|Aftermath|Summoned Pet:|'
                  r'Sortie:|Odyssey:|(?<!Summoned )\b(?:Luopan|Pet):)')
_PDT = re.compile(r'(?:Physical [Dd]amage taken|Phys\. dmg\. taken|\bPDT) ?([+\-]) ?(\d+)')
_MDT = re.compile(r'(?:Magic(?:al)? [Dd]amage taken|Mag(?:ic)?\. dmg\. taken|\bMDT) ?([+\-]) ?(\d+)')
_DT = re.compile(r'(?<![A-Za-z.] )(?<![A-Za-z])(?:[Dd]amage taken|Dmg\. taken|\bDT)(?! II) ?([+\-]) ?(\d+)')
_REGEN = re.compile(r'"?Regen"? ?\+ ?(\d+)')
_OWN_WORSE = re.compile(r'(?<![A-Za-z.] )(?:(Physical|Magic) )?[Dd]amage taken ?\+ ?(\d+)')    # (Hypaspist Earring: your physical damage taken +5 %)


def _signed(rx, text):
    return sum((-1 if s == '-' else 1) * int(n) for s, n in rx.findall(text))


def split(text):
    """(your part of the text, [the luopan's / pet's parts])."""
    text = text or ''
    own, parts, pos = [], [], 0
    for m in _START.finditer(text):
        if m.start() < pos:
            continue
        own.append(text[pos:m.start()])
        rest = text[m.end():]
        e = _END.search(rest)
        parts.append(rest[:e.start()] if e else rest)
        pos = m.end() + (e.start() if e else len(rest))
    own.append(text[pos:])
    return ' '.join(own), parts


def parse(text):
    """{'lu_dt', 'lu_pdt', 'lu_mdt', 'lu_regen'} (damage taken as "% less": -25 % is 25) and your own damage taken, from an item's text or one augment."""
    own, parts = split(text)
    out = {}
    for p in parts:
        # (a pet's "Damage taken +10%", Kyrene's Earring, is damage taken MORE: it counts against)
        for k, rx in (('lu_pdt', _PDT), ('lu_mdt', _MDT), ('lu_dt', _DT)):
            out[k] = out.get(k, 0) - _signed(rx, p)
        out['lu_regen'] = out.get('lu_regen', 0) + sum(int(x) for x in _REGEN.findall(p))
    st = healing.parse_text(own)
    for k in ('dt', 'pdt', 'mdt', 'dt2', 'pdt2', 'mdt2', 'regen'):
        out[k] = st.get(k, 0)
    for kind, n in _OWN_WORSE.findall(own):
        k = {'Physical': 'pdt', 'Magic': 'mdt'}.get(kind, 'dt')
        out[k] = out.get(k, 0) - int(n)
    return {k: v for k, v in out.items() if v}


OWN_KEYS = ('dt', 'pdt', 'mdt', 'dt2', 'pdt2', 'mdt2', 'regen')
LU_KEYS = ('lu_dt', 'lu_pdt', 'lu_mdt', 'lu_regen')
_CACHE = {}
DATA = [None]                   # (the item text judge() last had: numbers() reads pieces that weren't read again with it)


def retag(c, data=None):
    """A copy of a candidate with the luopan's numbers apart from yours (its 'stats' read again from the item text and its augments).
    A made-up piece with no item id (the tests) is taken as its stats say."""
    data = data or DATA[0]
    if data is None:                # (called before any judge() - Gear Optimization's ideas: the Doctor's own item text, when it is loaded)
        import doctor
        data = doctor._IDLE_DATA
    if not c or c.get('_luopan') or data is None or 'id' not in c:
        return c
    key = (c['id'], tuple(str(a) for a in c.get('augments') or ()))
    if key not in _CACHE:
        st = parse(data.text.get(c['id'], ''))
        for a in c.get('augments') or ():
            healing.add(st, parse(str(a)))
        _CACHE[key] = st
    st = dict(c['stats'])
    for k in OWN_KEYS + LU_KEYS:
        st.pop(k, None)
    st.update(_CACHE[key])
    out = dict(c)
    out['stats'], out['_luopan'] = st, True
    return out


def is_bell(c):
    return bool(c) and (c.get('skill') == HANDBELL_SKILL or str(c.get('name', '')).lower() in BELL_NAMES)


# words in a set's name that give it a job of its own (idle.SPECIAL: reraise, a lock, HP, evasion): those luopan sets are left as he made them.
# TPEat is the one kept: it is still a luopan set, but its neck is what turns TP into MP, so the neck stays (judge: locked).
SKIP_WORDS = ('reraise', 'lock', 'geolock', 'nukelock', 'hp', 'evasion')


def is_luopan_set(path, job):
    """A Geomancer's set for when the luopan is out: sets.idle[...].Pet / .Luopan (and sets.idle.Pet.Engaged ...).
    Not sets.idle.Reraise.Pet / GeoLock.Pet / HP.Pet ... (a job of their own, as idle.py skips them)."""
    if (job or '').upper() != 'GEO':
        return False
    import fixer
    w = [p.lower() for p in fixer._path_parts(path or '')]
    if any(x in SKIP_WORDS for x in w[2:]):
        return False
    return len(w) >= 3 and w[0] == 'sets' and w[1] == 'idle' and any(x in ('pet', 'luopan') for x in w[2:])


def is_tpeat(path):
    import fixer
    return any(p.lower() == 'tpeat' for p in fixer._path_parts(path or ''))


def numbers(gear):
    """The luopan's numbers of a set: damage taken from gear (physical / magic, before the cap), Regen; whether ammo knocks the handbell off."""
    gear = {s: retag(c) for s, c in gear.items()}
    bell = gear.get('range') if is_bell(gear.get('range')) else None
    off = bool(bell and gear.get('ammo'))
    t = {}
    for s, c in gear.items():
        if not c or (off and s == 'range'):
            continue
        if c.get('side') and s in ('ear1', 'ear2') and s != c['side']:
            continue
        for k in LU_KEYS:
            t[k] = t.get(k, 0) + c['stats'].get(k, 0)
    # movement speed doesn't add up: the fastest piece counts (as idle.py does), less anything that slows you
    moves = [c['stats'].get('move', 0) for c in gear.values() if c]
    slowed = sum(c['stats'].get('slowed', 0) for c in gear.values() if c)
    return {'lu_phys': t.get('lu_dt', 0) + t.get('lu_pdt', 0), 'lu_magic': t.get('lu_dt', 0) + t.get('lu_mdt', 0), 'lu_regen': t.get('lu_regen', 0),
            'lu_cap': CAP, 'lu_bell': bell['name'] if bell else None, 'lu_bell_off': off, 'move': max(moves + [0]) - slowed}


def main_points(n):
    """How good the set is at its job, on a scale where a gain of 1 % means something (doctor.job_upgrades only shows a row for a gain of 1 % or more).
    PTS can't be used for that: its luopan damage taken is worth 100 a point, so going from Regen +24 to +26 was 0.03 % and never showed.
    Here 1 % of luopan damage taken (to the cap) = 1 point, luopan Regen +1 = 1 point, 1 % of your own damage taken (physical or magic) = 0.1,
    Refresh +1 = 0.12, your own Regen +1 = 0.06, 1 % movement = 0.005 (the same weights against each other as PTS below the cap tier)."""
    return round(min(n.get('lu_magic', 0), CAP) + min(n.get('lu_phys', 0), CAP) + n.get('lu_regen', 0)
                 + 0.1 * (n.get('phys', 0) + n.get('magic', 0)) + 0.12 * n.get('refresh', 0) + 0.06 * n.get('regen', 0) + 0.005 * n.get('move', 0), 3)


def capped(c):
    c['lu_phys'] = min(c.get('lu_phys', 0), CAP)
    c['lu_magic'] = min(c.get('lu_magic', 0), CAP)
    return c


def _pct(v):
    return f"{v:g}"


def _neg(v):
    """'-16' for 16 % less, '0' for none (not '-0')."""
    return f"-{v:g}" if v else '0'


def words(n):
    """'luopan damage taken -37.5 % magic / -37.5 % physical of -37.5 (its own -50 % makes the -87.5 % cap), luopan Regen +20, your damage taken ...'"""
    m, p = n.get('lu_magic', 0), n.get('lu_phys', 0)
    if m >= CAP and p >= CAP:
        dt = f"luopan damage taken at the cap (-{_pct(INNATE + CAP)} %: gear -{_pct(min(m, p))} with its own -{INNATE})"
    else:
        dt = (f"luopan damage taken from gear {_neg(min(m, CAP))} % magic / {_neg(min(p, CAP))} % physical of -{_pct(CAP)} "
              f"(so -{_pct(INNATE + min(m, CAP))} / -{_pct(INNATE + min(p, CAP))} % with its own -{INNATE}, cap -{_pct(INNATE + CAP)})")
    out = [dt, f"luopan Regen +{n.get('lu_regen', 0)}", f"your damage taken {n.get('phys', 0)} % / {n.get('magic', 0)} %"]
    if n.get('refresh'):
        out.append(f"Refresh +{n['refresh']}")
    if n.get('move'):
        out.append(f"Movement {n['move']} %")
    if n.get('lu_bell_off'):
        out.append(f"{n['lu_bell']} knocked off by the ammo")
    return ', '.join(out)


def advice(n):
    tips = []
    m, p = n.get('lu_magic', 0), n.get('lu_phys', 0)
    short = CAP - min(m, p)
    if short > 0:
        tips.append(f"the luopan is {_pct(round(CAP - m, 1)) if m < CAP else 0} % (magic) / {_pct(round(CAP - p, 1)) if p < CAP else 0} % (physical) "
                    "short of its damage taken cap: Idris -25, Geo. Mitaines +3 -13, Dunna -5, Psycloth Lappas -4, a Lifestream Cape with "
                    "Pet: Damage taken -2 % (Handler's Earring is physical only)")
    if not n.get('lu_regen'):
        tips.append('no luopan Regen: Nantosuelta\'s Cape with Pet: "Regen" augments, Bagua Sandals, Azimuth Hood, Isa Belt')
    if n.get('lu_bell_off'):
        tips.append(f'ammo and {n["lu_bell"]} can\'t be worn together: ammo="empty" keeps the handbell on')
    return '; '.join(tips)


def _bell_value(c):
    st = (c or {}).get('stats', {})
    return (2 * st.get('lu_dt', 0) + st.get('lu_pdt', 0) + st.get('lu_mdt', 0), st.get('lu_regen', 0))


def _ammo_is_empty(set_gear):
    for k, g in (set_gear or {}).items():
        if str(k).lower() == 'ammo':
            return str((g or {}).get('name', '')).lower() in ('empty', 'none', '')
    return False


def judge(path, set_gear, job, sub, cands, counts, items, data, need=None, build=True, ideas=None, keep=None):
    """job_sets.judge for a luopan set: the same shape of result."""
    import job_sets
    DATA[0] = data
    focus = 'Luopan'
    spec = (focus, job_sets.ctx_for(job, sub))
    mine = [retag(c, data) for c in cands]
    cur = {s: retag(c, data) for s, c in healing.set_to_gear(set_gear, items, data, cands=cands, keep_range=True).items()}
    notes = [f"judged for: {focus} ({FOCUS_ENTRY['how']})"]
    away = sorted({c['name'] for c in cur.values() if counts and c['name'] not in counts})
    if away:
        cur = {s: c for s, c in cur.items() if c['name'] not in away}
        notes.append(f"not in your inventory or wardrobes, so GearSwap can't wear it: {', '.join(away)}")
    # (a Geomancer's idle weapons hold no TP, so Idris goes in when it helps - unless he keeps them (Gear Optimization), or the set is a TPEat
    #  one: that mode is for building TP, and a new weapon throws the TP away)
    tpeat = is_tpeat(path)
    keep_weapons = bool(keep) or (keep is None and tpeat)
    if keep_weapons:
        notes.append('weapons kept: a new weapon throws away TP')
    # the handbell: the set's own, or the one that does the most for the luopan (Dunna); never a bell that adds nothing in place of none
    now_r = cur.get('range')
    bell = now_r
    if not now_r or is_bell(now_r):
        bells = [c for c in mine if is_bell(c) and healing.fits(c, 'range')]
        top = max(bells, key=_bell_value, default=None)
        if top and _bell_value(top) > _bell_value(now_r) and _bell_value(top) > (0, 0):
            bell = top
    has_bell = is_bell(bell)
    start = dict(cur)
    if bell:
        start['range'] = bell
    if has_bell:
        start.pop('ammo', None)                # (ammo off: it would knock the handbell off)
    locked = job_sets._locked(cur, data) - {'range'}
    if locked:
        notes.append('kept: ' + ', '.join(sorted(cur[s]['name'] for s in locked if s in cur)) + ' (it lets you cast the spell)')
    if tpeat:                                   # (the TPEat mode's neck turns TP into MP: that is what the mode is for, so it stays)
        locked = locked | {'neck'}
        if cur.get('neck'):
            notes.append(f"kept: {cur['neck']['name']} (the TPEat mode's neck)")
    only = set(healing.SLOTS) - ({'ammo'} if has_bell else set()) - locked
    pool = [c for c in mine if any(c['stats'].get(k) for k in POOL_KEYS) and any(healing.fits(c, s) for s in only)]
    n0 = job_sets.numbers(cur, focus, spec[1])
    v0, m0 = job_sets.value(cur, spec), job_sets.main_value(cur, spec)
    out = {'cur': cur, 'best': cur, 'now': v0, 'val': v0, 'n_now': n0, 'n_best': n0, 'changes': {}, 'focus': focus, 'keep': keep_weapons, 'notes': notes,
           'short': 0, 'short_now': healing.shortfall(healing.totals(cur), need or None), 'ideas': [], 'main_now': m0, 'main_best': m0}
    if not build:
        return out
    best, _, _ = healing.build('jobset', pool, start, {}, job, sub, spell=spec, need=need or None, keep_weapons=keep_weapons, counts=counts,
                               only_slots=only)
    if bell is not now_r and is_bell(now_r):          # (Dunna only when it does something: at the cap already, the set's own bell stays)
        t = dict(best)
        t['range'] = now_r
        if job_sets.value(t, spec) >= job_sets.value(best, spec) - 1e-9:
            best, bell = t, now_r
    elif has_bell and not is_bell(now_r):
        # (a set with no bell got one: keep it only if it beats the set built the old way - its own range and its ammo, ammo slot open. At the cap
        #  already Dunna adds nothing, and taking the ammo off and writing ammo="empty" for it would be a change for no gain.)
        plain = dict(cur)
        only2 = set(healing.SLOTS) - locked - {'range'}
        pool2 = [c for c in mine if any(c['stats'].get(k) for k in POOL_KEYS) and any(healing.fits(c, s) for s in only2)]
        alt, _, _ = healing.build('jobset', pool2, plain, {}, job, sub, spell=spec, need=need or None, keep_weapons=keep_weapons, counts=counts,
                                  only_slots=only2)
        if job_sets.value(alt, spec) >= job_sets.value(best, spec) - 1e-9:
            best, bell = alt, now_r
            has_bell = False                          # (no bell in the end: ammo ideas count again)
            only = only | {'ammo'}
    changes = healing.changes(cur, best, keep_weapons)
    if best.get('range') is not now_r and best.get('range'):
        changes['range'] = healing.gs_name(best['range'])
    if is_bell(best.get('range')) and not _ammo_is_empty(set_gear):
        changes['ammo'] = 'empty'
        notes.append(f"ammo=\"empty\": ammo and a handbell ({best['range']['name']}) can't be worn together")
    val = job_sets.value(best, spec)
    out.update(best=best, val=val, n_best=job_sets.numbers(best, focus, spec[1]), changes=changes, main_best=job_sets.main_value(best, spec),
               short=healing.shortfall(healing.totals(best), need or None))
    if ideas:
        out['ideas'] = job_sets.upgrade_ideas(best, spec, [retag(c, data) for c in ideas], counts, only, keep_weapons, job=job)
    return out
