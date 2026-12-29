# -*- coding: utf-8 -*-
"""Blood Pact and Ready damage against the monster he picked (his request 2026-12-29: "blood pacts and beastermaster ready").

Before this, a Summoner's pact sets and a Beastmaster's Ready sets were scored by points per stat. Now each set is judged by the damage of a move:

  move_for(path, focus)              -> the pact / Ready move a set is for ({'name', 'acc'}); a general set gets a middling one (DEFAULT)
  pact(stats, move) / ready(stats, move, focus) -> {'value', 'damage', 'words', 'level'}

Sources (RESEARCH.md "Blood Pacts and Ready", 2026-12-29): the Japanese avatar tables (atwiki bartlett3, page 329: avatar stats by level, fTP, WSC),
the official forum's pact formula thread, BG Wiki (Blood Pact, Ready, TP Multiplier, Level Correction, item pages), FFXIAH's Beastmaster compendium
(topic 45830, page 1), LandSandBoat for the few pacts no page lists.

Estimates (no page gives them): a jug pet's own strength (about a warrior-type level 119 jug), a magic Ready's base, how often magic lands (magic
accuracy counts a little for every point: MACC). The sets are compared with each other, so these move the damage shown, hardly the gear picked.
"""
import math
import re

import checks

# ------------------------------------------------------------------ the avatars, by level (Ifrit, Shiva, Garuda, Titan, Ramuh, Leviathan, Fenrir, Diabolos, Siren)
KEYS = ('STR', 'DEX', 'VIT', 'AGI', 'INT', 'MND', 'CHR', 'D', 'RD', 'att', 'acc', 'mab', 'mdmg')
AVATAR = {99: (104, 101, 93, 95, 107, 74, 76, 109, 111, 554, 478, 140, 0),
          119: (206, 203, 195, 197, 209, 176, 178, 129, 131, 860, 875, 168, 217),
          120: (211, 208, 200, 202, 214, 181, 183, 130, 132, 888, 912, 169, 227),
          121: (216, 213, 205, 207, 219, 186, 188, 131, 133, 917, 949, 170, 238),
          122: (224, 221, 213, 215, 227, 194, 196, 132, 134, 947, 986, 172, 249),
          123: (232, 229, 221, 223, 235, 202, 204, 133, 135, 977, 1024, 173, 260)}
SKILL_CAP = 417                # (Summoning skill at 99: past it, a point is about 0.9 avatar accuracy and magic accuracy)
JP_BP, GIFTS = 60, {'att': 106, 'acc': 70, 'macc': 70, 'mab': 36}      # (job points: Blood Pact damage +60 a hit; what the gifts give the avatar)
JP = {'att': 40, 'acc': 20, 'macc': 20, 'mdmg': 100}

ALL = True                     # (every hit has the first one's multiplier)
# physical pacts: (part of the stats, multiplier at 0 / 1500 / 3000 TP, hits, ALL or only the first, more crits with TP)
S30, D30, V30 = {'STR': 30}, {'DEX': 30}, {'VIT': 30}
SA, SI = {'STR': 20, 'AGI': 20}, {'STR': 20, 'INT': 20}
PHYSICAL = {
    'punch': (S30, (2, 2, 2), 1, 0, 0), 'double punch': (S30, (3, 3, 3), 2, ALL, 0), 'axe kick': (S30, (2, 2, 2), 1, 0, 0),
    'double slap': ({'CHR': 30}, (3.664,) * 3, 2, ALL, 0), 'rush': ({'STR': 20, 'DEX': 20}, (1.5,) * 3, 5, ALL, 0), 'claw': (D30, (2, 2, 2), 1, 0, 1),
    'predator claws': (D30, (3.898,) * 3, 3, ALL, 1), 'rock buster': (V30, (2.25, 4.5, 6.75), 1, 0, 0), 'mountain buster': (V30, (7.25, 9.25, 11.25), 1, 0, 0),
    'rock throw': (SA, (1, 1, 1), 1, 0, 0), 'megalith throw': (SA, (2.375,) * 3, 1, 0, 0), 'crag throw': (SA, (4, 4, 4), 1, 0, 0),
    'shock strike': (SI, (2, 2, 2), 1, 0, 1), 'chaotic strike': (SI, (4, 4, 4), 3, ALL, 1), 'volt strike': (SI, (5, 5, 5), 3, ALL, 1),
    'barracuda dive': (S30, (2, 2, 2), 1, 0, 0), 'tail whip': (V30, (3, 3, 3), 1, 0, 0), 'spinning dive': (S30, (7, 7, 7), 1, 0, 0),
    'poison nails': (D30, (2, 2, 2), 1, 0, 0), 'regal scratch': (D30, (1, 1, 1), 3, 0, 0), 'regal gash': (D30, (1.5,) * 3, 3, 0, 0),
    'moonlit charge': (V30, (1, 1, 1), 1, 0, 0), 'crescent fang': (S30, (1.5, 3.75, 6), 1, 0, 0), 'eclipse bite': (D30, (3.27, 4.086, 4.902), 3, ALL, 0),
    'welt': (S30, (3, 3, 3), 1, 0, 0), 'roundhouse': (S30, (5, 5, 5), 1, 0, 0), 'hysteric assault': ({'DEX': 20, 'INT': 20}, (5, 5, 5), 3, ALL, 1),
    'blindside': ({'STR': 20, 'MND': 20}, (2, 3, 4), 1, 0, 0), 'camisado': ({'STR': 20, 'MND': 20}, (2, 2, 2), 1, 0, 0)}
THROWN = ('rock throw', 'megalith throw', 'crag throw')          # (the avatar's ranged damage; no job point damage, no extra hits)
HYBRID = {'burning strike': (SI, (2.75,) * 3, 1, 0, 0), 'flaming crush': (SI, (6, 6, 6), 2, 0, 0)}      # (+ half of it again as fire)
MERIT = {n: n.replace(' ', '_') for n in ('meteor strike', 'geocrush', 'grand fall', 'wind blade', 'heavenly strike', 'thunderstorm')}
MAGIC = {n: (5.3516, 8.0273, 10.7031) for n in MERIT}
MAGIC.update({f'{e} ii': (1.5, 2.75, 3.125) for e in ('fire', 'stone', 'water', 'aero', 'blizzard', 'thunder')})
MAGIC.update({f'{e} iv': (3.625, 5.3125, 6.125) for e in ('fire', 'stone', 'water', 'aero', 'blizzard', 'thunder')})
MAGIC.update({n: (9, 9, 9) for n in ('inferno', 'earthen fury', 'tidal wave', 'aerial blast', 'diamond dust', 'judgment bolt', 'howling moon', 'ruinous omen')})
MAGIC.update({'searing light': (7.977,) * 3, 'conflag strike': (5, 7, 9), 'thunderspark': (2.5, 3, 3.246), 'meteorite': (3.5, 4, 4.25), 'holy mist': (4.5, 5.25, 6),
              'lunar bay': (6.3, 7.5, 8.6), 'impact': (5, 7, 9), 'nether blast': (5, 5, 5), 'night terror': (4.57, 5.57, 6.57), 'somnolence': (2, 2, 2),
              'tornado ii': (6, 7.6875, 8.5), 'sonic buffet': (2, 3, 4)})

# ------------------------------------------------------------------ Ready: (multiplier at 1000 / 2000 / 3000 TP, hits; every hit has it)
TPV = (11, 22.5, 26)
READY = {n: (TPV, 1) for n in ('tail blow', 'blockhead', 'brain crush', 'sensilla blades', 'lamb chop', 'sheep charge', 'recoil dive', 'nimble snap', 'suction',
                               'tortoise stomp', 'rhino attack', 'razor fang', 'scythe tail', 'ripper fang', 'mandibular bite', 'beak lunge', 'sudden lunge',
                               'head butt', 'wild oats', 'leaf dagger', 'needle shot', 'extirpating salvo', 'back heel')}
READY.update({n: ((11,) * 3, 1) for n in ('foot kick', 'big scissors', 'power attack', 'sickle slash', 'spiral spin')})
READY.update({'whirl claws': ((9,) * 3, 1), 'tegmina buffet': ((18, 36.625, 41.875), 1), 'swooping frenzy': ((18,) * 3, 1), 'pentapeck': ((6,) * 3, 5),
              'frogkick': ((7,) * 3, 1), 'queasyshroom': ((13,) * 3, 1), 'numbshroom': ((13,) * 3, 1), 'shakeshroom': ((13,) * 3, 1),
              'cyclotail': ((9, 18.2, 21), 1), 'claw cyclone': ((9, 18.2, 21), 1), 'somersault': ((7, 13.9, 16), 1), 'double claw': ((7, 13.9, 16), 1),
              'disembowel': ((7, 13.9, 16), 1), 'tickling tendrils': ((3, 5.3, 6), 5), 'sweeping gouge': ((6, 11.75, 13.5), 2), 'grapple': ((6, 11.75, 13.5), 1),
              'spinning top': ((8, 15.7, 17.8), 1), 'crossthrash': ((16,) * 3, 1), 'mega scissors': ((16,) * 3, 1), 'chomp rush': ((9.34,) * 3, 3),
              'pecking flurry': ((3.5, 6.375, 7.25), 4), 'wing slap': ((3.39, 6.03, 6.75), 5), 'rhinowrecker': ((17, 33.25, 38.5), 1),
              'hoof volley': ((26,) * 3, 1), 'fluid toss': ((3.75, 5.6, 7.45), 1), 'fluid spread': ((5.5, 7.75, 10), 1)})
JUG = {'STR': 206, 'INT': 180, 'D': 121, 'att': 791, 'acc': 889}         # (a level 119 warrior-type jug with no bonus of its own: typical)
JUG_LEVEL = {'STR': 6, 'D': 1, 'att': 28, 'acc': 36}                     # (one level more: as an avatar's, an estimate)
READY_BASE, READY_CURVE = 1200, (1, 1.8, 2.04)                           # (a magic Ready before Magic Atk. Bonus, from measured Fireballs)
READY_TP_GIFT = 40

MACC, MACC_ACC = 0.0015, 0.0045      # what a point of the pet's magic accuracy adds to the damage of a magic move (no source gives its own accuracy)
EVA_STEP = {'someacc': 50, 'acc': 100, 'fullacc': 150}      # (an .Acc set is worn for monsters that are harder to hit: judged with that much more Evasion)
DEFAULT = {'Blood Pact: physical': 'volt strike', 'Blood Pact: hybrid': 'flaming crush', 'Ready: physical': 'physical', 'Ready: magic': 'magic'}
FOCI = tuple(DEFAULT) + ('Blood Pact: magic',)
# areas where a monster's level takes nothing off (BG Wiki PDIF: content added after 2013 - Adoulin, Ambuscade, Escha, Reisenjima, Odyssey, Sortie)
NO_LEVEL = ('escha', 'reisenjima', 'sheol', 'odyssey', 'sortie', 'woh gates', 'dho gates', "ra'kaznar", 'ambuscade')


def _count(name, most=5):
    import merits
    v = merits.count(name)
    return most if v is None else v


def best_merit_pact():
    """(name, merits) of the magic merit pact he has the most merits in; Thunderstorm with 5 when they aren't known."""
    import merits
    if merits.known() is None:
        return 'thunderstorm', 5
    n, k = max(((name, _count(key, 0)) for name, key in MERIT.items()), key=lambda x: (x[1], x[0] == 'thunderstorm'))
    return (n, k) if k else ('thunderstorm', 5)


def move_for(path, focus):
    """{'name', 'acc': Evasion added} for a pet set, or None when the set isn't one of these."""
    if focus not in FOCI:
        return None
    segs = [s.strip().lower() for s in re.split(r'''[.\[\]"']+''', (path or '').replace("\\'", '')) if s.strip()]
    table = READY if focus.startswith('Ready') else dict(PHYSICAL, **MAGIC, **HYBRID)
    name = next((s for s in reversed(segs) if s in table), None)
    if name and focus.startswith('Blood') and (name in MAGIC) != (focus == 'Blood Pact: magic'):
        name = None
    return {'name': name or DEFAULT.get(focus) or best_merit_pact()[0], 'acc': next((v for k, v in EVA_STEP.items() if k in segs), 0), 'named': bool(name)}


def _between(x, xs, ys):
    if x <= xs[0]:
        return ys[0]
    for x0, x1, y0, y1 in zip(xs, xs[1:], ys, ys[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return ys[-1]


def avatar(level):
    """An avatar's own numbers at this level (between the table's levels in a straight line; past 123 as from 122 to 123)."""
    if level > 123:
        return {k: v + (level - 123) * (v - w) for k, v, w in zip(KEYS, AVATAR[123], AVATAR[122])}
    lv = sorted(AVATAR)
    return {k: _between(level, lv, [AVATAR[x][i] for x in lv]) for i, k in enumerate(KEYS)}


_FOE = {}


def foe():
    """The picked monster with the party's Dia / Frailty on it: {'Defense', 'Evasion', 'VIT', 'INT', 'mdb', 'mdt', 'level', 'penalty', 'name'}."""
    import real
    key = (real.ENEMY, repr(real.BUFFS))
    if key in _FOE:
        return _FOE[key]
    e = {}
    try:
        import wsdist_runner as W
        raw = W._wsdist()['enemies'].preset_enemies.get(real.ENEMY) or {}
        try:
            debuffs = W.buff_stats(real.BUFFS, 'SMN')[1] if real.BUFFS else {}
        except Exception:
            debuffs = {}
        s = W._enemy(real.ENEMY, debuffs).stats if raw else {}
        e = {'Defense': s.get('Defense'), 'Evasion': s.get('Evasion'), 'VIT': s.get('VIT'), 'INT': s.get('INT'), 'mdb': s.get('Magic Defense', 0),
             'mdt': s.get('Magic Damage Taken', 0), 'level': raw.get('Level') or 0, 'where': f"{raw.get('Location', '')} {real.ENEMY}".lower()}
    except Exception:
        e = {}
    out = {'Defense': e.get('Defense') or 1259, 'Evasion': e.get('Evasion') or 1202, 'VIT': e.get('VIT') or 283, 'INT': e.get('INT') or 276,
           'mdb': e.get('mdb') or 0, 'mdt': e.get('mdt') or 0, 'level': e.get('level') or 0, 'name': real.ENEMY or 'the monster'}
    out['penalty'] = 0 < out['level'] < 200 and not any(w in e.get('where', '') for w in NO_LEVEL)
    _FOE[key] = out
    return out


def _qlims(w):          # (BG Wiki PDIF's limits for a melee hit, the same as in wsdist's get_pdif)
    hi = w + 0.5 if w < 0.5 else 1.0 if w < 0.7 else w + 0.3 if w < 1.2 else 1.25 * w if w < 1.5 else w + 0.375
    lo = 0.0 if w < 0.38 else (1176 * w - 448) / 1024 if w < 1.25 else 1.0 if w < 1.51 else (1176 * w - 755) / 1024 if w < 2.44 else w - 0.375
    return lo, hi


def _capped_avg(lo, hi, cap):
    lo = max(0.0, lo)
    if hi <= lo:
        return min(lo, cap)
    top = min(hi, cap)
    total = (top * top - lo * lo) / 2 if top > lo else 0.0
    if hi > cap:
        total += cap * (hi - max(lo, cap))
    return total / (hi - lo)


def _avg(w, cap):
    """The average pick at this ratio. Under -0.3 (a monster far too high) hits do next to nothing: it fades out instead of stopping, so that a set
    is still told what helps."""
    return _capped_avg(*_qlims(w), cap) if w >= -0.3 else _capped_avg(*_qlims(-0.3), cap) * math.exp(5 * (w + 0.3))


def pdif(attack, defense, crit=0.0, levels=0, cap=4.0, crit_dmg=8):
    """The average damage ratio. levels: how far the monster is above the pet (0.05 off the ratio each, BG Wiki PDIF)."""
    r = attack / max(1.0, defense) - 0.05 * max(0, levels)
    crit = min(1.0, max(0.0, crit))
    return (1 - crit) * _avg(r, cap) + crit * _avg(r + 1, cap) * (1 + crit_dmg / 100)


def hits(acc, evasion, levels=0, cap=0.99):
    """(how often a hit lands, the same with a little slope left under the 20 % floor for comparing sets)."""
    h = 0.75 + (acc - evasion) / 200 - 0.02 * max(0, levels)
    shown = max(0.2, min(cap, h))
    return shown, shown if h >= 0.2 else 0.2 * math.exp(h - 0.2)


def fstr(d):
    return max(-20.0, min(24.0, d * 0.24))


def _swing(base, ftp, n, same, stats, pre, first_acc, acc, evasion, levels, ratio, multi=True):
    """The physical part: every hit x how often it lands, with Double / Triple Attack on the first two."""
    h1, s1 = hits(acc + first_acc, evasion, levels)
    h2, s2 = hits(acc, evasion, levels)
    extra = min(n, 2) * (min(100, stats.get(pre + 'da', 0)) + 2 * min(100, stats.get(pre + 'ta', 0))) / 100 if multi else 0
    rest = ftp if same else 1.0
    return base * ratio * (ftp * s1 + rest * s2 * (n - 1 + min(extra, 8 - n))), h2 if n > 1 else h1


def _jp(job):
    """(share of the 2,100 job points he has spent on the job, master levels): full when they aren't known."""
    jp = (checks.LAST_PROFILE or {}).get('jp') or {}
    return min(1.0, jp[job] / 2100) if job in jp else 1.0, checks.ml_for(job)


def pact(t, move=None, focus='Blood Pact: physical'):
    """One Blood Pact's average damage with these totals (ava_*, bp_dmg, smn_skill)."""
    move = move or move_for('', focus)
    name, e = move['name'], foe()
    level = 99 + t.get('ava_lvl', 0)
    a = avatar(level)
    share, ml = _jp('SMN')
    own = {k: a[k] + t.get('ava_' + k.lower(), 0) + t.get('ava_all', 0) for k in ('STR', 'DEX', 'VIT', 'AGI', 'INT', 'MND', 'CHR')}
    over = max(0, 2 * _count('summoning', 8) + ml + t.get('smn_skill', 0)) * 0.9
    levels = max(0, e['level'] - level) if e['penalty'] else 0
    tp = t.get('ava_tpb', 0)
    merit = 0
    if name in MERIT:
        merit = _count(MERIT[name], 5)
        tp += 400 * max(0, (merit or 1) - 1)
    tp = min(3000, tp)
    more = (1 + t.get('bp_dmg', 0) / 100) * (1 + t.get('ava_dmg', 0) / 100)
    acc = a['acc'] + (own['DEX'] - a['DEX']) * 0.5 + 3 * _count('avatar_physical_accuracy') + (JP['acc'] + GIFTS['acc']) * share + (30 if ml >= 20 else 1.5 * ml) \
        + over + t.get('ava_acc', 0)
    att = a['att'] + (own['STR'] - a['STR']) * 0.5 + 2 * _count('avatar_physical_attack') + (JP['att'] + GIFTS['att']) * share + (30 if ml >= 20 else 1.5 * ml) \
        + t.get('ava_att', 0)
    mab = (a['mab'] + 2 * _count('avatar_magical_attack') + GIFTS['mab'] * share + t.get('ava_matk', 0)) / max(50, 100 + e['mdb'])
    mab *= 1 + min(100, t.get('ava_mcrit', 0)) * 0.25 / 100                        # (a magic critical hit: a quarter more)
    mdmg = a['mdmg'] + JP['mdmg'] * share + t.get('ava_mdmg', 0)
    macc = t.get('ava_macc', 0) + over
    lands = 1 + (MACC_ACC if move['acc'] else MACC) * macc
    magic_side = mab * max(0.1, 1 + e['mdt'] / 100) * lands
    said = [f'avatar level {level}']
    if name in MAGIC:
        ftp = _between(tp, (0, 1500, 3000), MAGIC[name])
        wsc = 0 if name in ('nether blast', 'somnolence') else math.floor(own['INT'] * 0.3 * 0.85)
        d = own['INT'] - e['INT']
        dmg = ((min(level, 99) + 2 + wsc) * ftp + JP_BP * share + mdmg + max(-65, d * 1.5 if d > 0 else d)) * magic_side * more
        shown = dmg / lands
        said += [f'{tp} TP counted'] + ([f'{merit} merits'] if name in MERIT else []) + [f"Magic Atk. Bonus +{t.get('ava_matk', 0)}", f"magic accuracy +{t.get('ava_macc', 0)}"]
    else:
        spec, thrown = PHYSICAL.get(name) or HYBRID[name], name in THROWN
        ftp = _between(tp, (0, 1500, 3000), spec[1])
        crit = (5 + (_between(tp, (0, 1500, 3000), (10, 20, 25)) if spec[4] else 0) + t.get('ava_crit', 0)) / 100
        base = a['RD' if thrown else 'D'] + fstr(own['STR'] - e['VIT']) * (2 if thrown else 1) + math.floor(sum(own[k] * v for k, v in spec[0].items()) / 100 * 0.85) \
            + (0 if thrown else JP_BP * share)
        if thrown:
            acc += t.get('ava_racc', 0) - t.get('ava_acc', 0)
            att += t.get('ava_ratt', 0) - t.get('ava_att', 0)
        ratio = pdif(att, e['Defense'], crit, levels / 2 if thrown else levels, 3.0 if thrown else 4.0)
        dmg, h = _swing(base, ftp, spec[2], spec[3], t, 'ava_', 100, acc, e['Evasion'] + move['acc'], levels, ratio, not thrown)
        shown = dmg
        if name in HYBRID:
            fire = (dmg * 0.5 + JP_BP * share + mdmg) * magic_side
            dmg, shown = dmg + fire, dmg + fire / lands
        dmg, shown = dmg * more, shown * more
        said += [f'{h * 100:.0f} % of its hits land' + (f" with {move['acc']} more Evasion" if move['acc'] else ''), f"attack {att:,.0f} on Defense {e['Defense']:,.0f}" + (f", {levels} levels under the monster" if levels else '')]
        if name in HYBRID:
            said.append(f"Magic Atk. Bonus +{t.get('ava_matk', 0)}")
    said.append(f"Blood Pact damage +{t.get('bp_dmg', 0)} %")
    return {'value': round(dmg / 10, 3), 'damage': shown, 'level': level,
            'words': f"{name.title()} about {round(shown, -1):,.0f} damage on {e['name']} ({', '.join(said)})"}


def ready(t, move=None, focus='Ready: physical'):
    """One Ready move's average damage with these totals (pet_*, ready_tp, jug_lvl). A set for every physical move is judged on the middle of a one-hit
    move and a two-hit one (Double Attack only helps moves of several hits)."""
    move = move or move_for('', focus)
    name, e = move['name'], foe()
    up = t.get('pet_lvl', 0) + t.get('jug_lvl', 0)
    level = 119 + up
    share, _ = _jp('BST')
    levels = max(0, e['level'] - level) if e['penalty'] else 0
    tp = min(3000, 1000 + READY_TP_GIFT * share + t.get('ready_tp', 0) + t.get('pet_tpb', 0))
    more = (1 + 0.2 * share) * (1 + t.get('pet_dmg', 0) / 100)
    said = [f'pet level {level}', f'{tp:,.0f} TP counted']
    if focus == 'Ready: magic':
        lands = 1 + (MACC_ACC if move['acc'] else MACC) * t.get('pet_macc', 0)
        base = READY_BASE * _between(tp, (1000, 2000, 3000), READY_CURVE) + t.get('pet_mdmg', 0) + t.get('pet_int', 0) + t.get('pet_all', 0) + 8 * up
        shown = base * (100 + t.get('pet_matk', 0)) / max(50, 100 + e['mdb']) * (1 + min(100, t.get('pet_mcrit', 0)) * 0.25 / 100) * more
        said += [f"Magic Atk. Bonus +{t.get('pet_matk', 0)}", f"magic accuracy +{t.get('pet_macc', 0)}"]
        return {'value': round(shown * lands / 10, 3), 'damage': shown, 'level': level,
                'words': f"a magic Ready (Fireball) about {round(shown, -1):,.0f} damage ({', '.join(said)})"}
    str_ = JUG['STR'] + 8 * share + JUG_LEVEL['STR'] * up + t.get('pet_str', 0) + t.get('pet_all', 0)
    att = JUG['att'] + GIFTS['att'] * share + JUG_LEVEL['att'] * up + t.get('pet_att', 0) + (t.get('pet_str', 0) + t.get('pet_all', 0)) * 0.5
    acc = JUG['acc'] + (GIFTS['acc'] + JP['acc']) * share + JUG_LEVEL['acc'] * up + t.get('pet_acc', 0) + (t.get('pet_dex', 0) + t.get('pet_all', 0)) * 0.5
    base = JUG['D'] + JUG_LEVEL['D'] * up + t.get('pet_wdmg', 0) + fstr(str_ - e['VIT'])
    ratio = pdif(att, e['Defense'], (5 + t.get('pet_crit', 0)) / 100, levels, crit_dmg=0)
    total = h = 0
    moves = [READY[name]] if name in READY else [(TPV, 1), READY['sweeping gouge']]
    for curve, n in moves:
        d, h = _swing(base, _between(tp, (1000, 2000, 3000), curve), n, ALL, t, 'pet_', 0, acc, e['Evasion'] + move['acc'], levels, ratio, multi=n > 1)
        total += d * more / len(moves)
    said += [f'{h * 100:.0f} % of its hits land' + (f" with {move['acc']} more Evasion" if move['acc'] else ''), f"attack {att:,.0f} on Defense {e['Defense']:,.0f}" + (f", {levels} levels under the monster" if levels else '')]
    return {'value': round(total / 10, 3), 'damage': total, 'level': level,
            'words': f"{name.title() if name in READY else 'a physical Ready'} about {round(total, -1):,.0f} damage on {e['name']} ({', '.join(said)})"}


def result(t, focus, move=None):
    return ready(t, move, focus) if focus.startswith('Ready') else pact(t, move, focus)
