"""
GearSwap Doctor: wsdist (Kastra's FFXI damage simulator, merged copy in ./wsdist) run without its window.

best_ws_set(job, sub, ws, owned_names, current) -> the best set wsdist finds for that weapon skill using only gear the
character owns, plus the average damage of that set and of the current one. wsdist knows gear by name (and some by
augment path: "Nyame Helm R25 B"); owned items are matched by name, and for an item with several augment paths the
one marked in wsdist as the usual one is assumed (the report says so).
"""
import contextlib
import functools
import inspect
import checks  # noqa: E402
import io
import item_fixes
import os
import re
import stat_words
import sys
import threading
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
import paths  # noqa: E402
import gsd_enemies  # noqa: E402
import gsd_gear  # noqa: E402
import job_rules  # noqa: E402
import rema  # noqa: E402
WS_DIR = paths.WSDIST

# wsdist slot names <- GearSwap slot names
SLOT_MAP = {'main': 'main', 'sub': 'sub', 'range': 'ranged', 'ammo': 'ammo', 'head': 'head', 'neck': 'neck',
            'ear1': 'ear1', 'ear2': 'ear2', 'body': 'body', 'hands': 'hands', 'ring1': 'ring1', 'ring2': 'ring2',
            'back': 'back', 'waist': 'waist', 'legs': 'legs', 'feet': 'feet'}
GS_SLOT = {v: k for k, v in SLOT_MAP.items()}

_mods = None
_LOADING = threading.RLock()


def _wsdist():
    """Import wsdist from ./wsdist (once). One thread at a time: the app loads it in the background, and a click can ask for it
    meanwhile (loading changes the folder and hides printed text; two at once left the text hidden for good)."""
    with _LOADING:
        return _load_wsdist()


def _load_wsdist():
    global _mods
    if _mods is None:
        cwd = os.getcwd()
        sys.path.insert(0, WS_DIR)
        # wsdist speeds its maths up with numba; without it (not installed here) the same functions run as plain Python
        try:
            import numba  # noqa: F401
        except ImportError:
            import types
            fake = types.ModuleType('numba')
            def njit(*a, **k):
                if len(a) == 1 and callable(a[0]) and not k:
                    return a[0]
                return lambda f: f
            fake.njit = fake.jit = njit
            sys.modules['numba'] = fake
        # matplotlib: wsdist's charts only (actions.py imports it at the top); a stand-in when it isn't installed
        try:
            import matplotlib.pyplot  # noqa: F401
        except ImportError:
            import types
            mpl = types.ModuleType('matplotlib')
            plt = types.ModuleType('matplotlib.pyplot')
            mpl.pyplot = plt
            mpl.rc = lambda *a, **k: None
            sys.modules['matplotlib'] = mpl
            sys.modules['matplotlib.pyplot'] = plt
        try:                           # (GearSwap Doctor's small fixes in wsdist - see updater.FIXES)
            import updater
            updater.apply_fixes(WS_DIR)
        except Exception:
            pass
        os.chdir(WS_DIR)               # (wsdist reads item_list.csv etc. from its own folder)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                import gear, wsdist, create_player, enemies, actions, buffs
        finally:
            os.chdir(cwd)
        _mods = {'gear': gear, 'wsdist': wsdist, 'create_player': create_player, 'enemies': enemies, 'actions': actions, 'buffs': buffs}
        gsd_enemies.add_to(enemies.preset_enemies)        # (the Locus monsters: our list, on top of Kastra's)
        gsd_gear.add_to(gear)                             # (the Kaja weapons: our list, on top of Kastra's)
        _add_overall_dps(_mods)
        _add_set_bonuses(_mods)                           # (set bonuses wsdist doesn't count: ours, gsd_gear.SET_BONUSES)
    return _mods


def _add_set_bonuses(mods):
    """Set bonuses wsdist doesn't count (2026-11-29, his request to grow past wsdist's base): after wsdist adds the gear's stats, ours
    (gsd_gear.SET_BONUSES) go on top - before finalize_stats, so Accuracy, STR ... feed everything as gear stats would."""
    cls = mods['create_player'].create_player
    if getattr(cls, '_gsd_sets', False):
        return
    plain = cls.add_gear_stats

    def add_gear_stats(self):
        try:                                              # (the game's rule first: Onca Suit leaves no room for leg gear - his report 2026-12-03)
            self.gearset = uncover(self.gearset, mods['gear'].Empty)
        except Exception:
            pass
        plain(self)
        try:
            for stat, v in gsd_gear.set_bonus_stats(self.gearset, getattr(self, 'main_job', None)).items():
                self.stats[stat] = self.stats.get(stat, 0) + v
        except Exception:                                 # (a set bonus never stops a build)
            pass
        try:                                              # (#19: Orpheus's Sash at the distance assumed for this kind of set)
            w = self.gearset.get('waist') or {}
            if w.get('Name') == ORPHEUS:
                yalms = (getattr(self, 'abilities', None) or {}).get(ORPHEUS_KEY, ORPHEUS_YALMS['melee'])
                self.stats['Elemental Bonus'] = self.stats.get('Elemental Bonus', 0) - w.get('Elemental Bonus', 0) + orpheus_bonus(yalms)
        except Exception:
            pass
    cls.add_gear_stats = add_gear_stats
    cls._gsd_sets = True


# Orpheus's Sash (math audit #19, 2026-12-20). wsdist counts +15 % always; BG Wiki "Orpheus's Sash" (rev 2023-04-27, read in full): elemental
# affinity +15 at 1.93' or closer, +1 at 13' or farther (the page gives only these two ends: a straight line between them is the Doctor's
# assumption). Valued at the distance assumed for the kind of set: melee weapon skills and blue magic ~4' (+12), a mage's free nuke ~12' (+2).
# abilities[ORPHEUS_KEY] = yalms (magic.abilities sets it; ws_yalms for weapon skills); his Settings change the three distances. (His own
# gsd_features.lua uses 16 - yalms, which is +4 at 12 yalms where this line gives +2: BG Wiki gives only the ends, so the Doctor keeps to them.)
# Ranged weapon skills (Leaden Salute, Trueflight ...) are usually fired from afar: 'ranged', like a mage's nuke.
ORPHEUS = "Orpheus's Sash"
ORPHEUS_KEY = 'GSD Orpheus distance'
ORPHEUS_YALMS_DEFAULT = {'melee': 4, 'nuke': 12, 'ranged': 12}
ORPHEUS_YALMS = dict(ORPHEUS_YALMS_DEFAULT)


def ranged_ws(ws):
    """A weapon skill fired with a bow or gun (wsdist's own Archery / Marksmanship lists)."""
    try:
        return ws_skill(ws) in ('Archery', 'Marksmanship')
    except Exception:
        return False


def ws_type(ws):
    """wsdist's average_ws wants 'ranged' for a bow / gun weapon skill (the gun's damage, ranged accuracy and attack), else 'melee'."""
    return 'ranged' if ranged_ws(ws) else 'melee'


def ws_yalms(ws):
    """How far away Orpheus's Sash is judged for this weapon skill (#19): the ranged distance for a bow / gun one, else melee."""
    return ORPHEUS_YALMS['ranged' if ranged_ws(ws) else 'melee']


def orpheus_bonus(yalms):
    """Orpheus's Sash's elemental bonus (%) at this distance (BG Wiki's two ends, a straight line between)."""
    try:
        d = float(yalms)
    except (TypeError, ValueError):
        d = ORPHEUS_YALMS['melee']
    if d <= 1.93:
        return 15
    if d >= 13:
        return 1
    return int(round(15 - 14 * (d - 1.93) / (13 - 1.93)))


OVERALL_DPS = 'Overall DPS'
# "Time to WS", with exact ties broken by auto-attack damage (S4 / TP3, math audit #5, 2026-12-19): gear that only adds damage (the
# STR / DEX / Attack Adhemar Wristbands +1 against the ranged one) gives the very same time, and wsdist's random order picked one.
# Only for comparing: the time shown is always wsdist's own "Time to WS".
TIME_TIE = 'GSD Time to WS, ties by damage'
# How much one point of auto-attack damage a second is worth in seconds when comparing: 1e-10 s, so even 5,000 damage a second more
# moves the comparison by only 5e-7 s - it never outweighs a real difference in time (1e-6 s or more), only breaks an exact tie
TIE_WEIGHT = 1e-10
# The pause after a weapon skill before auto-attacks go on (wsdist's run_simulation, from BG Wiki "Forced Delay")
WS_DELAY = 2.0


def _time_parts(o):
    """(wsdist's time to the weapon skill, auto-attack damage a second) from an attack round judged by TIME_TIE or "Time to WS"."""
    out = o[1]
    aps = out[0] / out[2] if out[2] else 0.0
    t = o[0] + TIE_WEIGHT * aps if len(out) > 3 and out[3] == -1 and o[0] != 9999 else o[0]
    return t, aps


class WSCurve(float):
    """A weapon skill's damage for judging TP sets (TP4 / TP7, math audit #11 / #21, 2026-12-19). As a number it is the damage at the TP
    it was asked at (as before); .points [(TP, damage)] a few TP values from there up, .tp_back the TP the weapon skill gives back
    (Conserve TP counted, plus Regain in the 2 s after it), .ws its name, .gear the weapon skill set ({wsdist slot: entry})."""

    def __new__(cls, points, tp_back=0.0, ws=None, gear=None):
        pts = sorted((float(t), float(d)) for t, d in points)
        self = float.__new__(cls, pts[0][1] if pts else 0.0)
        self.points, self.tp_back, self.ws, self.gear = pts, float(tp_back), ws, gear
        return self

    def at(self, tp):
        """The damage at this TP (straight lines between the points worked out; the last point's damage past it)."""
        pts = self.points
        if not pts:
            return float(self)
        if tp <= pts[0][0]:
            return pts[0][1]
        for (t0, d0), (t1, d1) in zip(pts, pts[1:]):
            if tp <= t1:
                return d0 + (d1 - d0) * (tp - t0) / (t1 - t0) if t1 > t0 else d1
        return pts[-1][1]

    def scaled(self, f):
        """The same weapon skill with f times the damage (0: the auto-attacks alone, with the same TP back)."""
        return WSCurve([(t, d * f) for t, d in self.points], self.tp_back, self.ws, self.gear)

    def __reduce__(self):
        return (WSCurve, (self.points, self.tp_back, self.ws, self.gear))


def curve_tps(tp):
    """The TP values a weapon skill's damage is worked out at for a WSCurve: where he uses it and up to 800 above (game cap 3000)."""
    tp = int(tp)
    return sorted({min(3000, tp + d) for d in (0, 150, 300, 500, 800)})


def _curve_from(act, player, enemy, ws, tp, gear=None):
    """A WSCurve for this weapon skill with this player (wsdist's average_ws at curve_tps(tp))."""
    pts, back = [], 0.0
    for t in curve_tps(tp):
        o = act.average_ws(player, enemy, ws, t, ws_type(ws), 'Damage dealt')
        pts.append((t, o[1][0]))
        if t == int(tp):
            back = o[1][1]
    st = player.stats
    regain = st.get('Regain', 0) + st.get('Dual Wield', 0) * ((player.gearset.get('main') or {}).get('Name') == 'Gokotai')
    back += round((2 / 3) * regain, 1)                     # (wsdist's run_simulation: Regain in the 2 s after the weapon skill)
    return WSCurve(pts, back, ws, gear)


def dps_cycle(round_dmg, tp_round, round_time, ws_tp, ws):
    """One TP-and-weapon-skill cycle (TP4, math audit #11, 2026-12-19), as wsdist's own fight simulation runs it: start from the TP the weapon
    skill gave back (R), auto-attack until ws_tp - on average (ws_tp - R) / TP a round + 0.5 rounds, the last round overshoots by half a
    round's TP -, use the weapon skill at the TP really reached, then 2 s before the next round. ws: a WSCurve (else a plain number: that
    damage, no TP back). Returns {dps, rounds, tp_at, seconds, ws_damage, tp_back}."""
    curve = ws if isinstance(ws, WSCurve) else None
    back = curve.tp_back if curve else 0.0
    need = ws_tp - back
    if tp_round <= 0:
        return {'dps': 0.0, 'rounds': 999.0, 'tp_at': float(ws_tp), 'seconds': 9999.0, 'ws_damage': 0.0, 'tp_back': back}
    rounds = max(1.0, need / tp_round + 0.5) if need > 0 else 0.0
    tp_at = min(3000.0, back + rounds * tp_round)
    dmg = curve.at(tp_at) if curve else float(ws or 0)
    secs = rounds * round_time + WS_DELAY
    return {'dps': (rounds * round_dmg + dmg) / secs, 'rounds': rounds, 'tp_at': tp_at, 'seconds': secs, 'ws_damage': dmg, 'tp_back': back}


def _add_overall_dps(mods):
    """One more way for wsdist to judge a TP set: damage per second with the weapon skills in it. Its own "Time to WS" can't see
    an Aftermath that only adds damage, and its "DPS" leaves out TP ("you really need to include TP and WS phases together",
    its code says). The auto-attacks and the weapon skill (abilities['GSD WS damage'], a WSCurve) over one whole cycle: dps_cycle.
    Also TIME_TIE: "Time to WS" with exact ties broken by auto-attack damage."""
    act = mods['actions']
    plain = act.average_attack_round
    plain_ws = act.average_ws

    def average_attack_round(player, enemy, starting_tp, ws_threshold, input_metric, *a, **k):
        low = _below_accuracy(player)                                # (never the best set: see KEEP_ACC)
        if low:
            return (1 / low, [0, 0, 1, -1], 0) if input_metric in ('Time to WS', TIME_TIE) else (low, [0, 0, 1, 1], 0)
        if input_metric == TIME_TIE:
            to_ws, out, magic = plain(player, enemy, starting_tp, ws_threshold, 'Time to WS', *a, **k)
            if to_ws == 9999:
                return to_ws, out, magic
            return to_ws - TIE_WEIGHT * (out[0] / out[2] if out[2] else 0.0), out, magic
        if input_metric != OVERALL_DPS:
            return plain(player, enemy, starting_tp, ws_threshold, input_metric, *a, **k)
        _to_ws, out, magic = plain(player, enemy, starting_tp, ws_threshold, 'Time to WS', *a, **k)
        dps = dps_cycle(out[0], out[1], out[2], ws_threshold, player.abilities.get('GSD WS damage', 0))['dps']
        return dps, [out[0], out[1], out[2], 1], magic

    def average_ws(player, enemy, *a, **k):
        low = _below_accuracy(player)
        if low:
            return low, [0, 0, 1]
        return plain_ws(player, enemy, *a, **k)
    act.average_attack_round = average_attack_round
    mods['wsdist'].average_attack_round = average_attack_round       # (wsdist.py did "from actions import *")
    act.average_ws = average_ws
    mods['wsdist'].average_ws = average_ws


# An Acc or Mid set is there for its accuracy: wsdist would trade it for speed. Like the damage taken, the new set must keep at
# least what the set has (abilities[KEEP_ACC]: its main hand's accuracy).
KEEP_ACC = 'GSD keep accuracy'
# His Magic Evasion target for a set (2026-11-29): the same kind of floor, on the gear's Magic Evasion
KEEP_MEVA = 'GSD keep magic evasion'
# More of the same (XIGEAR_COMPARISON.md 3.3, 2026-12-09): Subtle Blow, Accuracy and Treasure Hunter a set must keep while it's searched
KEEP_STATS = 'GSD keep stats'
KEEP_WORDS = {'subtle': 'Subtle Blow', 'acc': 'Accuracy', 'th': 'Treasure Hunter'}
_TH = None


def th_of_name(name):
    """Treasure Hunter in an item's own text ("Treasure Hunter"+1), by name (a copy's augments: th_of_entry)."""
    global _TH
    if _TH is None:
        _TH = {}
        try:
            names = {}
            for line in open(os.path.join(paths.WINDOWER or '', 'res', 'items.lua'), encoding='utf-8', errors='replace'):
                m = re.match(r'\s*\[(\d+)\] = \{id=\d+,en="([^"]*)"(?:,ja="[^"]*")?,enl="([^"]*)"', line)
                if m:
                    names[int(m.group(1))] = (m.group(2).lower(), m.group(3).lower())
            for line in open(os.path.join(paths.WINDOWER or '', 'res', 'item_descriptions.lua'), encoding='utf-8', errors='replace'):
                m = re.match(r'\s*\[(\d+)\] = \{id=\d+,en="((?:[^"\\]|\\.)*)"', line)
                if m and 'Treasure Hunter' in m.group(2):
                    n = sum(int(x) for x in re.findall(r'Treasure Hunter\\?"? ?\+(\d+)', m.group(2)))
                    for nm in names.get(int(m.group(1)), ()):
                        _TH[nm] = max(_TH.get(nm, 0), n)
        except OSError:
            pass
    return _TH.get((name or '').lower(), 0)


def th_of_entry(e):
    """Treasure Hunter of one piece: its own text (th_of_name) plus his copy's augments ('"Treasure Hunter"+2' on Herculean gear,
    AUGMENTED) - 2026-12-09."""
    if not e:
        return 0
    n = th_of_name(e.get('Name'))
    for a in AUGMENTED.get(e.get('Name2')) or ():
        m = re.search(r'Treasure Hunter\W*\+\s*(\d+)', str(a))
        if m:
            n += int(m.group(1))
    return n


def kept_stat(player, key):
    """What a wsdist player has of a "keep" stat: Subtle Blow (I to 50, with II to 75), Accuracy (main hand), Treasure Hunter (gear)."""
    s = player.stats
    if key == 'Subtle Blow':
        return min(75, min(50, s.get('Subtle Blow', 0)) + s.get('Subtle Blow II', 0))
    if key == 'Accuracy':
        return s.get('Accuracy1', 0)
    if key == 'Treasure Hunter':
        return sum(th_of_entry(g) for g in player.gearset.values() if g)
    return s.get(key, 0)


def _entry_keep(e, key):
    if not e:
        return 0
    if key == 'Subtle Blow':
        return e.get('Subtle Blow', 0) + e.get('Subtle Blow II', 0)
    if key == 'Accuracy':
        return e.get('Accuracy', 0)
    if key == 'Treasure Hunter':
        return th_of_entry(e)
    return e.get(key, 0)


def keep_start(first, check, req):
    """The search's starting set with the Subtle Blow / Accuracy / Treasure Hunter asked put in from his options, the biggest piece
    first (wsdist only climbs from where it starts: a set far under the target never gets there)."""
    keep = getattr(req, 'keep', None) if req else None
    if not keep:
        return first
    out = dict(first)
    pairs = {'ring1': 'ring2', 'ring2': 'ring1', 'ear1': 'ear2', 'ear2': 'ear1'}
    for key, want in keep.items():
        for _ in range(len(out)):
            have = sum(_entry_keep(e, key) for e in out.values())
            if have >= want:
                break
            best = None
            for slot, opts in check.items():
                other = (out.get(pairs[slot]) or {}).get('Name') if slot in pairs else None
                for e in opts:
                    if other and e.get('Name') == other:
                        continue
                    gain = _entry_keep(e, key) - _entry_keep(out.get(slot), key)
                    if gain > 0 and (best is None or gain > best[0]):
                        best = (gain, slot, e)
            if not best:
                break
            out[best[1]] = best[2]
    return out


def keeps_ok(player):
    return all(kept_stat(player, k) >= v - 1e-9 for k, v in (player.abilities.get(KEEP_STATS) or {}).items())


def _below_accuracy(player):
    """0 when the set has the accuracy (and Magic Evasion) asked. Otherwise a score worse than any real set's, better the closer it
    is: wsdist's search starts from a random set and only moves to a higher score, so it has to be able to climb to the accuracy
    (0.001 - 0.002: its search ignores 0.0001 and under, real scores start around 0.01)."""
    floor = player.abilities.get(KEEP_ACC)
    gap = 0 if floor is None else floor - player.stats.get('Accuracy1', 0)
    mfloor = player.abilities.get(KEEP_MEVA)
    gap += 0 if not mfloor else max(0, mfloor - player.stats.get('Magic Evasion', 0))
    for key, want in (player.abilities.get(KEEP_STATS) or {}).items():
        gap += max(0, want - kept_stat(player, key)) * (10 if key == 'Treasure Hunter' else 1)
    return 0.001 * (1 + 1 / (1 + gap)) if gap > 0.01 else 0


_GIDX = None


def gear_index():
    """{lower-case item name: [wsdist gear entries]} - several entries when wsdist lists augment paths / ranks."""
    global _GIDX
    if _GIDX is None:
        g = _wsdist()['gear']
        out = {}
        for e in g.all_gear.values():
            out.setdefault(e['Name'].lower(), []).append(e)
        _GIDX = item_fixes.apply(out)              # (numbers wsdist has wrong: the game's own)
    return _GIDX


_RANK = re.compile(r' r(\d+) ?([a-d])?\b')


def _by_path(entries, augments):
    """The highest rank wsdist lists for an item whose augments name a path ("Path: A" on his Tizona: it's the ranked one, Tizona R15) - the
    game shows the path, not the rank; the highest is assumed. None when the augments name no path or wsdist has no ranks for it."""
    text = ' '.join(augments or ()).lower()
    m = re.search(r'path: ?([a-d])\b', text)
    rk = re.search(r'rank: ?(\d+)', text)          # (Steward 1.2.1+ saves the rank too, 2026-11-22: then it isn't guessed)
    if not m and not rk:
        return None
    cap = int(rk.group(1)) if rk else None
    best = None
    for e in entries:
        r = _RANK.search(e['Name2'].lower()[len(e['Name']):] + ' ')
        if not r or 'night' in e['Name2'].lower():
            continue
        n, letter = int(r.group(1)), r.group(2)
        if m and letter not in (None, m.group(1)):
            continue
        if not m and letter is not None:
            continue
        if cap is not None and n > cap:
            continue
        if best is None or n > best[0]:
            best = (n, e)
    return best[1] if best else None


def pick_variant(entries, augments=None):
    """_pick_variant, plus the stats of the copy's own augments when wsdist's entry is the plain item (2026-11-22, his request: "is gearswap
    doctor able to see the rank and effects of augmented gear"). Herculean Boots with 'Weapon skill damage +3%', 'STR+7' gets them."""
    e = _pick_variant(entries, augments)
    own = [a for a in (augments or ()) if not str(a).lower().startswith(('rank:', 'path:'))]
    made_up = e.get('Name2') != e.get('Name') and 'Rank' not in e and not any(x['Name2'] == x['Name'] for x in entries)
    guessed = made_up and e.get('Type') == 'Instrument' and not _matches(e, augments)
    if own and made_up:
        # wsdist lists only made-up augment versions of it (Merlinic Jubbah "(Occult Acumen)"): his real augments on the game's item instead
        base = game_armor(e['Name']) or game_weapon(e['Name']) or (_bare(e) if guessed else None)
        if base:
            e = base
    elif guessed:
        # an instrument wsdist only has made-up rolls of (Linos: 23 of them), and his copy matches none: the plain item, no stats guessed
        # (the alphabetical last one was 'Linos VIT Weapon Skill Damage' for every Linos, found 2026-11-28)
        e = _bare(e)
    if augments and e.get('Name2') == e.get('Name'):
        e = _add_augments(e, augments)
    return e


# stats that are better the lower they are (damage taken): a roll on them is a negative number
_LOWER_BETTER = ('DT', 'PDT', 'MDT', 'DT2', 'PDT2', 'MDT2')


def _rolled(key, extra):
    """wsdist's number is over the game's own by a roll (more of a good stat, less damage taken)."""
    return extra < 0 if key in _LOWER_BETTER else extra > 0


def _aug_key(key):
    """A stat an augment line can carry (one text_stats reads)."""
    global _TEXT_KEYS
    if _TEXT_KEYS is None:
        _TEXT_KEYS = {k for _, k in _TEXT_STATS}
    return key in _TEXT_KEYS or key.endswith(' Skill')


_TEXT_KEYS = None
_BASES = {}


def game_base(name):
    """The game's own stats of an item - its text, no augments - or None when the game's data doesn't have it."""
    key = (name or '').lower()
    if key not in _BASES:
        e = game_armor(name) or game_weapon(name) or game_shield(name)
        _BASES[key] = {k: v for k, v in e.items() if isinstance(v, (int, float)) and not isinstance(v, bool)
                       and k not in ('DMG', 'Delay', 'GSD blocks')} if e else None
    return _BASES[key]


def _blank_text(name):
    """The game's text for the item has no stats at all: everything on it is its augments (Moonshade Earring)."""
    rec = _game_items().get((name or '').lower())
    return rec is not None and not (rec[2] or '').strip()


def _add_augments(e, augments):
    """The plain item plus his copy's own augments (2026-11-22). Some of wsdist's plain entries already have one usual roll in them (WSP-2,
    2026-12-18: Moonshade Earring Accuracy+4 TP Bonus +250, Samnuha Tights STR+10 DEX+10 "Dbl.Atk."+3 "Triple Atk."+3, the Sortie earrings
    +1): when a stat of his roll is over the game's own number in wsdist's entry, every rolled stat is the game's number plus his roll - not
    the roll twice, and a roll his copy doesn't have is gone. Other stats (wsdist-only ones too) stay as wsdist has them; an entry with no
    roll in it (Herculean) just gets his augments, as before. An item whose game text has no stats (Moonshade Earring) is only its augments:
    wsdist's roll is gone whenever his copy has any (a Moonshade with Regain instead of TP Bonus has no TP Bonus, 2026-12-19)."""
    extra = augment_stats(augments)
    own = [a for a in augments if not str(a).lower().startswith(('rank:', 'path:'))]
    base = None if e.get('GSD from game data') else game_base(e['Name'])
    blank = base is not None and bool(own) and _blank_text(e['Name'])
    if not extra and not blank:
        return e
    rolled = base is not None and (blank or any(_rolled(k, e.get(k, 0) - base.get(k, 0)) for k in extra))
    keys = set(extra)
    if rolled:
        keys |= {k for k in e if isinstance(e[k], (int, float)) and _aug_key(k) and _rolled(k, e[k] - base.get(k, 0))}
    out = dict(e)
    for k in keys:
        have = e.get(k, 0)
        out[k] = (base.get(k, 0) if rolled and _rolled(k, have - base.get(k, 0)) else have) + extra.get(k, 0)
        if not out[k]:
            out.pop(k)
    out['Name2'] = f"{e['Name']} ({', '.join(own[:3])}{', ...' if len(own) > 3 else ''})"
    AUGMENTED[out['Name2']] = own              # (not in the entry: wsdist adds up every stat in it)
    return out


# {Name2 of an augmented copy: its augment lines} - doctor.gs_item writes that copy by them
AUGMENTED = {}
# {Name2 of a piece judged at a rank under every rank wsdist lists (_below_rank): (his rank, wsdist's lowest, not an estimate)} - the notes
# say so (rank_words)
RANK_BUILT = {}

# what an item is, without the stats of one made-up augment roll
_IDENTITY = ('Name', 'Type', 'Skill Type', 'Jobs', 'DMG', 'Delay')


def _bare(e):
    """The plain item behind one of wsdist's made-up rolls (Linos STP QA -> Linos): what it is, none of the roll's stats. pick_variant then
    adds the copy's own augments (Linos 'Accuracy+15', '"Store TP"+4' -> Accuracy 15, Store TP 4: no WSD, VIT or QA it doesn't have)."""
    out = {k: e[k] for k in _IDENTITY if k in e}
    out['Name2'] = out['Name']
    return out


def _matches(e, augments):
    """The made-up roll's tail words are all in his augments (the same test as _pick_variant's)."""
    text = ' '.join(augments or ()).lower()
    tail = e['Name2'][len(e['Name']):].strip().lower()
    return bool(text and tail and all(part in text for part in tail.replace('path', '').split()))


_AUG_WORDS = [('Rng.Acc.', 'Ranged Accuracy'), ('Rng. Acc.', 'Ranged Accuracy'), ('Rng.Atk.', 'Ranged Attack'), ('Rng. Atk.', 'Ranged Attack'),
              ('Mag. Acc.', 'Magic Accuracy'), ('Mag.Acc.', 'Magic Accuracy'), ('"Mag.Atk.Bns."', '"Magic Atk. Bonus"'),
              ('"Mag. Atk. Bns."', '"Magic Atk. Bonus"'), ('"Dbl.Atk."', '"Double Attack"'), ('"Dbl. Atk."', '"Double Attack"'),
              ('"Triple Atk."', '"Triple Attack"'), ('Crit.hit rate', 'Critical hit rate'), ('Crit. hit rate', 'Critical hit rate'),
              ('Crit.hit damage', 'Critical hit damage'), ('Crit. hit damage', 'Critical hit damage'), ('Phys. dmg. taken', 'Physical damage taken'),
              ('Magic dmg. taken', 'Magic damage taken'), ('Mag. dmg. taken', 'Magic damage taken'), ('"Mag. Dmg."', 'Magic Damage'),
              ('Mag. Dmg.', 'Magic Damage'), ('Magic burst dmg.', 'Magic burst damage'), ('Mag. burst dmg.', 'Magic burst damage'),
              ('Magic Damage taken', 'Magic damage taken'), ('Mag. Evasion', 'Magic Evasion'), ('Elem. magic skill', 'Elemental magic skill'), ('"Dual Wield"', '"Dual Wield"'), ('"Subtle Blow"', '"Subtle Blow"')]


def augment_stats(augments):
    """wsdist stats from a copy's augment lines ('Accuracy+21 Attack+21', 'Weapon skill damage +3%', '"Triple Atk."+3' ...). Pet: lines, the
    path and the rank are not the wearer's stats."""
    out = {}
    for a in augments or ():
        if str(a).lower().startswith(('pet:', 'path:', 'rank:', 'avatar:', 'wyvern:', 'automaton:')):
            continue
        a = stat_words.words(a)                 # ("Mag. Acc+20 /Mag. Dmg.+20": its magic accuracy was lost, 2026-12-29)
        for w, to in _AUG_WORDS:
            a = a.replace(w, to)
        for k, v in text_stats(a).items():
            out[k] = out.get(k, 0) + v
    return out


# The character's Mastery Rank (Settings, his request 2026-12-01): Hoxne Earring's stats follow it. None: judged as MR10, wsdist's best.
MASTERY_RANK = None
# BG Wiki (Hoxne Earring, 2026-12-01): All attributes -30 / -20 / -10 / +0 at ranks 1-4, then +5 per rank to +30 at 10 (wsdist lists 5-10)
_HOXNE_LOW = {1: -30, 2: -20, 3: -10, 4: 0}
_BASE_STATS = ('STR', 'DEX', 'AGI', 'VIT', 'INT', 'MND', 'CHR')


def _by_mastery(entries):
    """A Hoxne Earring at the character's Mastery Rank, or None (not that item, or no rank set)."""
    mrs = [e for e in entries if re.search(r' MR\d+$', e.get('Name2', ''))]
    if not mrs or not MASTERY_RANK:
        return None
    rank = max(1, min(10, int(MASTERY_RANK)))
    want = f"{mrs[0]['Name']} MR{rank:02d}"
    hit = next((e for e in mrs if e['Name2'] == want), None)
    if hit is not None:
        return hit
    e = dict(min(mrs, key=lambda x: x['Name2']))
    e['Name2'] = want
    for st in _BASE_STATS:
        e[st] = _HOXNE_LOW.get(rank, 0)
    return e


def _pick_variant(entries, augments=None):
    """One wsdist entry for an owned item: the plain one, else the one whose augments look like the set's, else the
    highest rank listed (R25 / R30 ...). An item whose augments name only a path ("Path: A", what the game shows on a ranked Ultimate Weapon)
    is the highest rank of that path: plain Tizona is the unranked one (DMG 147), his has Path: A (Tizona R15, DMG 165) - found 2026-11-21."""
    mr = _by_mastery(entries)
    if mr is not None:
        return mr
    plain = [e for e in entries if e['Name2'] == e['Name']]
    if augments and plain:
        ranked = _by_path(entries, augments)
        if ranked is not None:
            return ranked
    if plain:
        return plain[0]
    if augments:
        text = ' '.join(augments).lower()
        for e in entries:
            tail = e['Name2'][len(e['Name']):].strip().lower()       # e.g. "r25 b" / "path a"
            if tail and all(part in text for part in tail.replace('path', '').split()):
                return e
    ranked = _by_path(entries, augments)
    if ranked is not None:
        return ranked
    low = _below_rank(entries, augments)
    if low is not None:
        return low
    # (an "(night)" / "(day)" entry is the same item with time-of-day stats: use the one that always applies)
    allday = [e for e in entries if 'night' not in e['Name2'].lower()] or entries
    return sorted(allday, key=lambda e: e['Name2'])[-1]


# sections of an item's text: the wearer's own stats (latent, daytime, Unity Ranking) or not (a pet's, a set's, night-only)
_SECTION = re.compile(r'\b(Unity Ranking|Latent effect|Pet|Avatar|Wyvern|Automaton|Set|Daytime|Dusk to dawn|Nighttime|Aftermath)\s*:', re.I)
_NOT_WEARERS = ('pet', 'avatar', 'wyvern', 'automaton', 'set', 'dusk to dawn', 'nighttime', 'aftermath')


def _own_text_stats(text, latent=False):
    """What an item's own text gives the wearer at any time of day: the Unity Ranking bonus at its top ("Accuracy+10～15": 15, as wsdist
    counts it), latent effects only when latent=True, never a pet's, a set's or night-only lines. An element's own "Magic Atk. Bonus"
    ("Wind Elemental" / "Magic Atk. Bonus"+11 on Marin Staff +1) is wsdist's "Wind Elemental Bonus", not Magic Attack for every spell."""
    skip_words = _NOT_WEARERS + (() if latent else ('latent effect',))
    keep, skip = [], False
    for line in re.sub(r'(\d+)\s*[～~]\s*(\d+)', r'\2', text or '').split('\n'):
        parts, pos = [], 0
        for m in _SECTION.finditer(line):
            if not skip:
                parts.append(line[pos:m.start()])
            skip = m.group(1).lower() in skip_words
            pos = m.end()
        if not skip:
            parts.append(line[pos:])
        keep.append(' '.join(parts))
    kept, elemental = '\n'.join(keep), {}
    for m in _ELEMENT_MAB.finditer(kept):
        key = f"{_ELEMENT_NAME.get(m.group(1), m.group(1))} Elemental Bonus"
        elemental[key] = elemental.get(key, 0) + int(m.group(2))
    out = text_stats(_ELEMENT_MAB.sub('', kept))
    out.update(elemental)
    return out


# "Wind Elemental" then "Magic Atk. Bonus"+11 (one line or two) in an item's text: that element's spells only (wsdist's names on the right)
_ELEMENT_MAB = re.compile(r'\b(Fire|Ice|Wind|Earth|Lightning|Thunder|Water|Light|Dark) [Ee]lemental\s*(?:"Magic Atk\. Bonus"|Magic Attack)\s*([+-]\d+)')
_ELEMENT_NAME = {'Lightning': 'Thunder'}

# BG Wiki's rank tables (2026-12-19, the item pages read in full) for pieces wsdist lists at one rank only: what the ranks add at each rank.
# With one, a lower rank is exact - wsdist's own numbers minus what the ranks above his add - not the linear estimate. A rank BG Wiki
# leaves blank (Gazu Bracelets +1 R2-R8: None) is still estimated.
_ATTRS = ('STR', 'DEX', 'VIT', 'AGI', 'INT', 'MND', 'CHR')


def _sailfi_rank(n):
    """Sailfi Belt +1 (Path A, R15): STR +1 a rank; Double Attack from R6, +1 every 2 ranks (R14 and R15: +5 %)."""
    return {'STR': n, 'DA': max(0, (n - 4) // 2)}


# Gazu Bracelets +1 (Path A, R15): (Accuracy, Haste %, all attributes) at the ranks BG Wiki lists
_GAZU_RANKS = {0: (0, 0, 0), 1: (4, 0, 0), 9: (33, 4, 0), 10: (36, 5, 0), 11: (39, 6, 2), 12: (42, 7, 4), 13: (45, 8, 6), 14: (47, 9, 8),
               15: (50, 10, 10)}


def _gazu_rank(n):
    if n not in _GAZU_RANKS:
        return None
    acc, haste, attrs = _GAZU_RANKS[n]
    return dict({'Accuracy': acc, 'Gear Haste': haste}, **{k: attrs for k in _ATTRS})


def _alabaster_rank(n):
    """Alabaster Earring (R30): Accuracy / Ranged Accuracy / Magic Accuracy +1 a rank to R15, then all attributes +1 a rank to R25, then
    Store TP +1 a rank to R30."""
    a = min(n, 15)
    return dict({'Accuracy': a, 'Ranged Accuracy': a, 'Magic Accuracy': a, 'Store TP': max(0, min(n, 30) - 25)},
                **{k: max(0, min(n, 25) - 15) for k in _ATTRS})


RANK_TABLES = {'Sailfi Belt +1': _sailfi_rank, 'Gazu Bracelets +1': _gazu_rank, 'Alabaster Earring': _alabaster_rank}


def _table_between(table, n, top):
    """A rank the table leaves blank: a straight line between the nearest ranks it has under and over it (rounded down) - an estimate."""
    lo = next((r for r in range(n - 1, -1, -1) if table(r) is not None), None)
    hi = next((r for r in range(n + 1, top + 1) if table(r) is not None), None)
    if lo is None or hi is None:
        return None
    a, b = table(lo), table(hi)
    return {k: a.get(k, 0) + int((b.get(k, 0) - a.get(k, 0)) * (n - lo) / (hi - lo)) for k in set(a) | set(b)}


def _below_rank(entries, augments):
    """His copy's rank is under every rank wsdist lists for the item (IN6, 2026-12-18: his Alabaster Earring at rank 0 was judged as R30, Gazu
    Bracelets +1 at rank 0 as R15, Sailfi Belt +1 R14 as R15). Steward 1.2.3 saves "Rank: N" (or the raw bytes, LAST_UNREAD) for every
    upgraded piece, so a ranked piece with nothing saved has never been upgraded: rank 0 (_copies). Rank 0: the item's own stats, what its
    game text gives (never more than wsdist's lowest rank has: wsdist's own numbers stay the top); a rank in between: that plus the same
    share of what the ranks add up to wsdist's lowest rank (R14 of R15: 14/15 of it, rounded down) - an estimate, as wsdist has only the one
    rank. Items with BG Wiki's rank table (RANK_TABLES: Sailfi Belt +1, Gazu Bracelets +1, Alabaster Earring - stats added in steps) are
    exact at the ranks it lists: wsdist's numbers minus what the ranks above his add (Sailfi Belt +1 R14: DA 5, as R15). None when no rank is saved,
    wsdist lists one at or under his (or the plain item), the game's text isn't there, or the rank is only _copies' guess (_WhatIf: a "What
    next?" pick, gear in the Mog Safe, a file from an older Steward or xigear - judged at wsdist's rank, as before)."""
    if isinstance(augments, _WhatIf):
        return None
    text = ' '.join(str(a) for a in (augments or ())).lower()
    rk = re.search(r'rank: ?(\d+)', text)
    if not rk or any(e['Name2'] == e['Name'] for e in entries):
        return None
    n = int(rk.group(1))
    m = re.search(r'path: ?([a-d])\b', text)
    listed = []
    for e in entries:
        r = _RANK.search(e['Name2'].lower()[len(e['Name']):] + ' ')
        if not r or 'night' in e['Name2'].lower():
            continue
        letter = r.group(2)
        if (m and letter not in (None, m.group(1))) or (not m and letter is not None):
            continue
        listed.append((int(r.group(1)), e['Name2'], e))
    if not listed or min(x[0] for x in listed) <= n:
        return None
    low, _, top = min(listed)
    rec = _game_items().get(top['Name'].lower())
    if not rec:
        return None
    own, lat = _own_text_stats(rec[2]), _own_text_stats(rec[2], latent=True)
    table = RANK_TABLES.get(top['Name'])
    have, at_low = (table(n), table(low)) if table else (None, None)
    exact = have is not None and at_low is not None
    if table and at_low is not None and have is None:
        have = _table_between(table, n, low)           # (Gazu Bracelets +1 R5: between BG Wiki's R1 and R9)
    out = {}
    for k, v in top.items():
        if k in ('Name', 'Name2', 'Jobs', 'Type', 'Skill Type', 'Delay', 'Rank') or k.startswith('Pet:') \
                or not isinstance(v, (int, float)) or isinstance(v, bool):
            out[k] = v
            continue
        if have is not None and at_low is not None and k in at_low:
            val = v - (at_low[k] - have.get(k, 0))      # (BG Wiki's table: what the ranks from his up to wsdist's add)
        else:
            if k == 'DMG':
                z = min(v, rec[1].get('damage') or v)
            elif lat.get(k, 0) != own.get(k, 0) and v == lat.get(k, 0):
                z = v                  # (a latent effect wsdist counts in full - Vim Torque +1's Regain+20: the item has it at any rank)
            elif k in _LOWER_BETTER:
                z = max(v, own.get(k, 0))
            else:
                z = min(v, own.get(k, 0))
            val = z + int((v - z) * n / low)
        if val:
            out[k] = val
    out['Name2'] = f"{top['Name']} R{n}"
    out['Rank'] = n
    RANK_BUILT[out['Name2']] = (n, low, exact or n == 0)
    return out


def rank_words(entries):
    """The note for pieces judged at his own rank, under every rank wsdist lists (RANK_BUILT): None when there are none."""
    low = sorted({(e['Name'], RANK_BUILT[e['Name2']][0], RANK_BUILT[e['Name2']][2]) for e in entries if e and e.get('Name2') in RANK_BUILT})
    if not low:
        return None
    between = '; ranks above 0 estimated' if any(not ex for _, _, ex in low) else ''
    return f"judged at your rank (wsdist only lists higher ones{between}): {', '.join(f'{n} R{r}' for n, r, _ in low[:4])}"


def _ws_table():
    """wsdist's own table in its build_set: {skill: [weapon skills]}, one line per skill (Katana's is on the "ws_dict = {" line: it
    was missed until 2026-10-30, so no Blade: skill was ever judged)."""
    import inspect
    out = {}
    for line in inspect.getsource(_wsdist()['wsdist'].build_set).splitlines():
        line = line.strip()
        if line.startswith('ws_dict = {'):
            line = line[len('ws_dict = {'):]
        if line.startswith('"') and '":' in line and '[' in line:
            out[line.split('"')[1]] = [x.strip().strip('"') for x in line.split('[', 1)[1].split(']')[0].split(',') if x.strip()]
    return out


def ws_list():
    """Weapon skills wsdist can simulate."""
    return {ws for names in _ws_table().values() for ws in names}


def enemies():
    """wsdist's preset enemies (names), for the app's Enemy menu."""
    return sorted(_wsdist()['enemies'].preset_enemies)


def _enemy(enemy_name, debuffs=None):
    """A wsdist enemy, with Dia / Frailty etc. on it the way wsdist's window does it (buff_stats)."""
    mods = _wsdist()
    cp, en = mods['create_player'], mods['enemies']
    e = dict(en.preset_enemies[enemy_name])
    e['Magic Evasion'] = gsd_enemies.meva(enemy_name, e.get('Level'))[0]      # (#9: 0 in wsdist's list; his number or an estimate)
    enemy = cp.create_enemy({k: e[k] for k in e if k not in ('Level', 'Location', 'Name')})
    for stat, v in (debuffs or {}).items():
        if stat == 'Defense':
            enemy.stats['Defense'] *= 1 - v
        else:
            enemy.stats[stat] = enemy.stats.get(stat, 0) - v
    enemy.stats['Base Defense'] = e['Defense']
    enemy.stats['Defense'] = max(1, enemy.stats.get('Defense', 1))
    enemy.stats['Magic Defense'] = max(-50, enemy.stats.get('Magic Defense', 0))
    enemy.stats['Magic Damage Taken'] = enemy.stats.pop('Magic DT%', 0)
    enemy.stats['Weapon Types'] = gsd_enemies.weapon_types(enemy_name)      # (BG Wiki Damage Type, 2026-12-29)
    return enemy


# ---- buffs: what the party gives while a set is judged. A choice ('none' / 'solo' / 'party' / 'custom') -> a plain list
# of what's up (BUFF_PRESETS, or his own ticks, saved in the settings) -> wsdist's own numbers (buff_stats, the same sums
# as gui_main.aggregate_buffs, from wsdist's buffs.py and gear.all_food).
BUFF_CHOICES = {'none': 'None', 'solo': 'Solo (food + trusts)', 'party': 'Typical party', 'brd_geo': 'My Bard + Geomancer',
                'brd_whm': 'My Bard + White Mage', 'brd_sch': 'My Bard + Scholar', 'custom': 'Custom'}
BUFF_TEXT = {'none': 'no buffs', 'solo': 'solo buffs (food + trusts)', 'party': 'typical party buffs',
             'brd_geo': 'your Bard + Geomancer buffs', 'brd_whm': 'your Bard + White Mage buffs', 'brd_sch': 'your Bard + Scholar buffs',
             'custom': 'custom buffs'}
# His own party (IN3, 2026-12-19): his three characters are a Bard and a Geomancer / White Mage / Scholar besides the one judged - no
# Corsair, Samurai or Dark Knight, so no rolls and no roll job bonus. What each casts is what his Vanguard profiles cast on MyChar
# (addons\Vanguard\data\settings.xml, 2026-12-19): the Bard's songs (MyBard's BRD profile; a Bard holds 4 with Daurdabla, BG Wiki
# Community Bard Guide), MyAlt's GEO Indi-Fury, Geo-Frailty and Dia II, her SCH Haste (and Protect / Shell / Regen). A White Mage casts
# Haste, not Haste II (BG Wiki Haste II: Red Mage 96 only; Haste: WHM 40), and Dia II (BG Wiki Dia II: WHM 36).
# Songs + / Geomancy + here are wsdist's usual numbers: buff_spec(..., who=) puts in his own characters' (party.preset_numbers).
MY_SONGS = ['Honor March', 'Victory March', 'Minuet V', 'Minuet IV']
BUFF_PRESETS = {
    'none': {},
    # Haste II from Koru-Moru, two Marches from Joachim + Ulmia (trusts have no Songs+ gear)
    'solo': {'food': 'Grape Daifuku', 'haste': 'Haste II', 'songs': ['Victory March', 'Advancing March'], 'song_bonus': 0},
    # a WHM / RDM, a BRD and a COR, with wsdist's usual gear bonuses; a middling roll, not a lucky one
    'party': {'food': 'Grape Daifuku', 'haste': 'Haste II', 'dia': 'Dia II',
              'songs': ['Honor March', 'Victory March', 'Minuet V', 'Blade Madrigal'], 'song_bonus': 7,
              'rolls': {'Chaos': 'VII', 'Samurai': 'VII'}, 'roll_bonus': 7, 'job_bonus': True},
    'brd_geo': {'food': 'Grape Daifuku', 'dia': 'Dia II', 'songs': list(MY_SONGS), 'song_bonus': 7, 'bubbles': ['Fury', 'Frailty'],
                'bubble_bonus': 10, 'job_bonus': False},
    'brd_whm': {'food': 'Grape Daifuku', 'haste': 'Haste', 'dia': 'Dia II', 'songs': list(MY_SONGS), 'song_bonus': 7, 'job_bonus': False},
    'brd_sch': {'food': 'Grape Daifuku', 'haste': 'Haste', 'songs': list(MY_SONGS), 'song_bonus': 7, 'job_bonus': False},
}
MY_PARTY = ('brd_geo', 'brd_whm', 'brd_sch')
BUFF_LIMITS = {'songs': 5, 'rolls': 4, 'bubbles': 3}        # (as many as wsdist's window has places for)
# Aftermath: 'auto' = what each Ultimate Weapon is normally kept at (rema.py)
AM_CHOICES = {'auto': 'Automatic (each weapon)', '0': 'Off', '1': 'Lv.1', '2': 'Lv.2', '3': 'Lv.3'}
AM_TEXT = {'auto': 'Aftermath for each weapon', '0': 'no Aftermath', '1': 'Aftermath Lv.1', '2': 'Aftermath Lv.2', '3': 'Aftermath Lv.3'}
# From someone else's Ultimate Weapon, within 10' (BG Wiki): each kind once, Ergon's is Mythic's
AFTERGLOW = {'Relic': {'Accuracy': 15, 'Ranged Accuracy': 15}, 'Empyrean': {'Crit Rate': 5},
             'Mythic': {'Attack': 15, 'Ranged Attack': 15}}
BUBBLE_SLOTS = ('Indi-', 'Geo-', 'Entrust-')
ROLL_NUMBERS = ('I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI')


def buff_spec(choice, custom=None, aftermath=None, who=None):
    """What's up for a choice: a copy of the preset, or his own ticks for 'custom'. aftermath: 'auto' or a level ('0'-'3'). who: the
    character whose sets are judged - his own party presets (MY_PARTY) then take his other characters' Songs + / Geomancy + (party.py)."""
    spec = dict(custom or {}) if choice == 'custom' else {k: (type(v)(v) if isinstance(v, (list, dict)) else v)
                                                          for k, v in (BUFF_PRESETS.get(choice) or {}).items()}
    if who and choice in MY_PARTY:
        try:
            import party
            spec.update(party.preset_numbers(choice, who))
        except Exception:                      # (nothing saved to read: wsdist's usual numbers stay)
            pass
    if aftermath is not None:
        spec['aftermath'] = aftermath
    return spec


def buff_text(choice, spec=None):
    """For the status line: 'typical party buffs'; his own party presets with the numbers judged with ('your Bard + Geomancer buffs
    (Songs +6, Geomancy +11)') when spec is given."""
    text = BUFF_TEXT.get(choice, 'no buffs')
    if spec and choice in MY_PARTY:
        import party
        nums = party.preset_text(spec)
        text += f' ({nums})' if nums else ''
    return text


def buff_options():
    """What wsdist knows, for the Custom ticks. Shell V is left out: a melee set doesn't do more with it, and it would
    count towards the damage taken he types for the gear."""
    mods = _wsdist()
    b = mods['buffs']
    return {'songs': list(b.brd), 'rolls': list(b.cor), 'bubbles': list(b.geo) + list(b.geo_debuffs),
            'food': list(mods['gear'].all_food), 'haste': ['Haste', 'Haste II'], 'dia': list(b.whm_debuffs),
            'boost': [k for k in b.whm if k.startswith(('Boost-', 'Gain-'))], 'afterglow': list(AFTERGLOW)}


def buff_stats(spec, job=None):
    """(buffs for create_player / build_set, debuffs for the enemy, aftermath level) from what's up. A name this wsdist
    doesn't know (after an update) is skipped. job 'BLU': his own set spells instead of wsdist's assumed set (blu_traits)."""
    spec = spec or {}
    mods = _wsdist()
    b = mods['buffs']
    out = {'brd': {}, 'cor': {}, 'geo': {}, 'whm': {}, 'food': {}}
    debuffs = {}

    def add(group, stat, v):
        group[stat] = group.get(stat, 0) + v
    bonus = spec.get('song_bonus', 7)
    for song in (spec.get('songs') or [])[:BUFF_LIMITS['songs']]:
        for stat, v in b.brd.get(song, {}).items():
            add(out['brd'], stat, v[0] + min(b.brd_song_limits.get(song, bonus), bonus) * v[1]
                + 20 * ('minuet' in song.lower() and stat.lower() in ('attack', 'ranged attack')))
    for stat in ('Attack', 'Ranged Attack'):
        if stat in out['brd']:
            out['brd'][stat] = int(out['brd'][stat])
    for roll, number in list((spec.get('rolls') or {}).items())[:BUFF_LIMITS['rolls']]:
        for stat, v in b.cor.get(roll, {}).items():
            add(out['cor'], stat, v[0].get(number, 0) + spec.get('roll_bonus', 7) * v[1] + (v[2] if spec.get('job_bonus', True) else 0))
    potency = spec.get('bubble_potency', 50) / 100          # (a debuff bubble is rarely at full strength: wsdist's 50 %)
    for slot, bubble in zip(BUBBLE_SLOTS, spec.get('bubbles') or []):
        extra = spec.get('bubble_bonus', 10) if slot != 'Entrust-' else 0        # (Entrust doesn't get Geomancy+)
        for stat, v in b.geo.get(bubble, {}).items():
            add(out['geo'], stat, v[0] + extra * v[1])
        for stat, v in b.geo_debuffs.get(bubble, {}).items():
            add(debuffs, stat, (v[0] + extra * v[1]) * potency)
    for spell in (spec.get('haste'), spec.get('boost')):
        for stat, v in b.whm.get(spell, {}).items():
            add(out['whm'], stat, v)
    for stat, v in b.whm_debuffs.get(spec.get('dia'), {}).items():
        add(debuffs, stat, v)
    for stat, v in mods['gear'].all_food.get(spec.get('food'), {}).items():
        if stat not in ('Name', 'Name2', 'Type'):
            # (food's Attack comes after Attack % from Chaos Roll etc: wsdist has its own name for it)
            out['food'][{'Attack': 'Food Attack', 'Ranged Attack': 'Food Ranged Attack'}.get(stat, stat)] = v
    for kind in spec.get('afterglow') or []:
        for stat, v in AFTERGLOW.get(kind, {}).items():
            add(out.setdefault('afterglow', {}), stat, v)
    level = spec.get('set_haste')                            # (from the set's name: set_name.HASTE)
    if level == 'cap':
        out['set name'] = {'Gear Haste': 26, 'JA Haste': 26, 'Magic Haste': 1}      # (over each cap: delay capped whatever the gear)
    elif level:
        out['set name'] = {'Magic Haste': level / 100 - sum(g.get('Magic Haste', 0) for g in out.values())}
    if (job or '').upper() == 'BLU':
        try:
            import blu_traits
            d = blu_traits.delta()
        except Exception:
            d = None
        if d:
            out['blu set'] = d
    if job:
        try:                                    # (his own merit points instead of wsdist's usual ones - merits.py, 2026-12-09)
            import merits
            md = merits.wsdist_delta(job)
        except Exception:
            md = None
        if md:
            out['merits'] = md
    if (job or '').upper() == 'DRG':
        try:                                    # (his wyvern bonuses and job points; wsdist's +20 % attack it never applied - fight_extras.py)
            import fight_extras
            out['wyvern'] = fight_extras.wyvern_delta()
        except Exception:
            pass
    am = spec.get('aftermath') or 0
    return out, debuffs, am if am == 'auto' else int(am)


def _abilities(aftermath=0, on=()):
    out = {'Enemy Resist Rank': 0, '99999': False, 'Aftermath': aftermath, 'Storm spell': 'None', 'Enhancing Skill': 0,
           'Verbose Swaps': False}
    out.update({name: True for name in on})
    return out


# What a job keeps up while fighting, under wsdist's own names (create_player.add_buffs). Not what's used now and then: Sneak
# Attack, Footwork, Saber Dance, Focus. wsdist counts each only for the jobs that have it, Hasso only with a two-handed weapon.
JOB_ABILITIES = {'WAR': ('Berserk', 'Aggressor'), 'DRK': ('Last Resort',), 'SAM': ('Hasso',), 'MNK': ('Impetus',), 'NIN': ('Innin',),
                 'RDM': ('Composure',), 'RUN': ('Swordplay',)}
SUB_ABILITIES = {'WAR': ('Berserk', 'Aggressor'), 'DRK': ('Last Resort',), 'SAM': ('Hasso',), 'RUN': ('Swordplay',)}
# What a job does keep up but wsdist has no number for (it needs his HP)
NOT_IN_WSDIST = {'DRK': ('Souleater',)}
TWO_HANDED = ('Great Sword', 'Great Katana', 'Great Axe', 'Polearm', 'Scythe', 'Staff')


def job_abilities(job, sub, spec=None, main=None):
    """The abilities to count: his own list (spec['abilities']), else what the job and sub job keep up."""
    if (spec or {}).get('abilities') is not None:
        names = list(spec['abilities'])
    else:
        names = list(JOB_ABILITIES.get((job or '').upper(), ()))
        names += [a for a in SUB_ABILITIES.get((sub or '').upper(), ()) if a not in names]
    if main and main.get('Skill Type') not in TWO_HANDED:
        names = [a for a in names if a != 'Hasso']
    return names


def abilities_note(job, sub, names):
    """For the notes: 'abilities counted: Last Resort, Hasso; Souleater isn't in wsdist, so it isn't counted'."""
    out = 'abilities counted: ' + (', '.join(names) if names else 'none')
    missing = NOT_IN_WSDIST.get((job or '').upper())
    if missing:
        out += f"; {', '.join(missing)} isn't in wsdist, so it isn't counted"
    return out


TP_METRICS = {'time': 'Time to WS', 'damage': 'Damage dealt', 'dps': OVERALL_DPS}


def _rema_setup(stats, aftermath, start, info=None, job=None, sub=None, spec=None):
    """The Aftermath for the weapon in this set's main hand and the job's abilities: (wsdist's abilities, the level). What wsdist
    has different from the game goes in as a buff. info gets it in words."""
    main = start.get('main')
    level = rema.level_for(aftermath, main)
    extra = rema.extras(main, level)
    if extra:
        stats['rema'] = extra
    if info is not None and rema.family((main or {}).get('Name')):
        why = (spec or {}).get('aftermath_why')
        info['aftermath'] = rema.note(main, level, aftermath) + (f' ({why})' if why else '')
    on = job_abilities(job, sub, spec, main)
    if info is not None:
        info['abilities'] = abilities_note(job, sub, on)
        info['level'] = level
    out = _abilities(level, on)
    out[NAEGLING_BUFFS] = buff_count(spec, on)
    return out, level


# Naegling: weapon skill Attack +1 % per buff on you (BG Wiki; songs on the Bard count too). wsdist assumes 13; GearSwap Doctor's
# fix (updater.FIXES, weaponskill_info.py) reads this count instead, worked out from the buffs he picked.
NAEGLING_BUFFS = 'Naegling buffs'


def buff_count(spec, abilities=()):
    """How many buff icons are on you with these buffs up: each song (up to 5) and roll (up to 4), Haste, Boost / Gain, food, each
    Indi- / Geo- / Entrust- bubble that helps you (not one that weakens the monster), the job's own abilities (Berserk, Hasso ...), and
    Protect + Shell when someone casts Haste on you (a healer is there). 'none' is 0 plus the abilities."""
    spec = spec or {}
    try:
        b = _wsdist()['buffs']
        good = set(b.geo)
    except Exception:
        good = set()
    n = len((spec.get('songs') or [])[:BUFF_LIMITS['songs']]) + len(list((spec.get('rolls') or {}))[:BUFF_LIMITS['rolls']])
    n += sum(1 for k in ('haste', 'boost', 'food') if spec.get(k))
    n += sum(1 for x in (spec.get('bubbles') or [])[:BUFF_LIMITS['bubbles']] if x in good)
    n += 2 if spec.get('haste') else 0
    return n + len(list(abilities or ()))


def _tp_metric(metric, start, level, info=None):
    """How a TP set is judged: an Ultimate Weapon's Aftermath is invisible to time to a weapon skill, so it counts damage too."""
    if metric == 'time' and rema.judged_by_dps(start.get('main'), level):
        metric = 'dps'
    if info is not None:
        info['metric'] = metric
    return metric


def _ws_worth(act, player, enemy, ws_damage, ws_tp):
    """The weapon skill for Overall DPS: the one he gave (his weapon skill set: a WSCurve, or a plain damage number), else the weapon's
    own linked one with this set on (a WSCurve)."""
    if ws_damage is not None:
        return ws_damage
    ws = rema.linked_ws(player.gearset['main'].get('Name'))
    if ws and ws in ws_list():
        try:
            return _curve_from(act, player, enemy, ws, ws_tp, dict(player.gearset))
        except Exception:
            pass
    return 0


def _cycle_of(act, player, enemy, ws_tp):
    """dps_cycle for a player whose abilities hold 'GSD WS damage'."""
    o = act.average_attack_round(player, enemy, 0, ws_tp, 'Time to WS')
    return dps_cycle(o[1][0], o[1][1], o[1][2], ws_tp, player.abilities.get('GSD WS damage', 0))


def reached_tp(job, sub, tp_gear, ws_tp=1000, enemy_name='Apex Toad', ml=None, buffs=None):
    """The TP a weapon skill used at ws_tp really goes off at on average with this TP set (TP7, math audit #21, 2026-12-19): the round that
    crosses ws_tp brings half a round's TP more on average (wsdist's fight simulation with his BLU sets: about 1,170-1,290 for 1000).
    Rounded to 10; ws_tp when the set gets no TP."""
    ml = checks.ml_for(job) if ml is None else ml
    mods = _wsdist()
    cp, act = mods['create_player'], mods['actions']
    stats, debuffs, aftermath = buff_stats(buffs, job)
    enemy = _enemy(enemy_name, debuffs)
    empty = mods['gear'].Empty
    start = {slot: tp_gear.get(slot) or empty for slot in SLOT_MAP.values()}
    abilities, _level = _rema_setup(stats, aftermath, start, None, job, sub, buffs)
    cwd = os.getcwd()
    os.chdir(WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            p = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
            o = act.average_attack_round(p, enemy, 0, ws_tp, 'Time to WS')
    finally:
        os.chdir(cwd)
    tpr = o[1][1] if o[1][2] else 0
    return int(min(3000, round((ws_tp + max(0.0, tpr) / 2) / 10) * 10))


def dt_of(player):
    """(physical, magic) damage taken of a wsdist player, as wsdist counts it: DT counts for both, each capped at -50 %,
    then the uncapped PDT2 / MDT2 / DT2 (negative numbers: -50 = takes 50 % less)."""
    st = player.stats
    pdt = max(-50, st.get('PDT', 0) + st.get('DT', 0)) + st.get('PDT2', 0) + st.get('DT2', 0)
    mdt = max(-50, st.get('MDT', 0) + st.get('DT', 0)) + st.get('MDT2', 0) + st.get('DT2', 0)
    return round(pdt, 1), round(mdt, 1)


class Req(tuple):
    """wsdist's (PDT, MDT) requirement, plus .meva: the gear Magic Evasion the new set must keep (0 = none asked; 2026-11-29).
    A plain tuple everywhere else, so every caller that passes req on keeps working."""
    meva = 0
    macc = 0
    dt_asked = True


def dt_requirement(target):
    """His numbers for a set ({'dt': 30, 'pdt': 50, 'mdt': 0, 'meva': 550}, as "% less damage" / gear Magic Evasion) -> wsdist's
    (PDT, MDT) requirement (-50, -30): DT counts for both physical and magic; .meva the Magic Evasion floor. None when nothing is asked."""
    if not target:
        return None
    dt, p, m = (abs(float(target.get(k) or 0)) for k in ('dt', 'pdt', 'mdt'))
    meva = max(0, int(target.get('meva') or 0))
    keep = {KEEP_WORDS[k]: int(target.get(k) or 0) for k in KEEP_WORDS if int(target.get(k) or 0) > 0}
    macc = max(0, int(target.get('macc') or 0))           # (#9: a nuke set's "keep magic accuracy at least" - magic.best_set)
    if not (dt or p or m or meva or keep or macc):
        return None
    r = Req((-min(50.0, max(dt, p)), -min(50.0, max(dt, m))))
    r.meva = meva
    r.keep = keep
    r.macc = macc
    r.dt_asked = bool(dt or p or m)
    return r


def profile_floor(req, enemy_name):
    """#23 (2026-12-20): a content profile's accuracy floor (gsd_enemies.acc_floor, high-Vengeance Odyssey) added to a TP set's
    requirement as "keep accuracy at least N" (the keep path a set's own Accuracy target uses); what he asked for the set wins when higher."""
    n = gsd_enemies.acc_floor(enemy_name)
    if not n:
        return req
    keep = dict(getattr(req, 'keep', None) or {}) if req else {}
    if keep.get('Accuracy', 0) >= n:
        return req
    keep['Accuracy'] = n
    r = Req(tuple(req) if req else (0.0, 0.0))
    r.meva = getattr(req, 'meva', 0) if req else 0
    r.macc = getattr(req, 'macc', 0) if req else 0
    r.dt_asked = getattr(req, 'dt_asked', True) if req else False
    r.keep = keep
    r.profile_acc = n
    return r


def hit_info(player, enemy):
    """The main hand's hit rate as wsdist works it out (BG Wiki Hit Rate: 75 % + (accuracy - Evasion) / 2, 20 % to 95 %, 99 % with a
    one-handed weapon or hand-to-hand): {'acc', 'eva', 'hit' (%), 'cap' (%)}."""
    acc = player.stats.get('Accuracy1', 0)
    eva = enemy.stats.get('Evasion', 0)
    skill = (player.gearset.get('main') or {}).get('Skill Type')
    cap = 0.99 if skill in ('Axe', 'Club', 'Dagger', 'Sword', 'Katana', 'Hand-to-Hand') else 0.95
    hit = min(cap, max(0.2, (75 + 0.5 * (acc - eva)) / 100))
    return {'acc': int(acc), 'eva': int(eva), 'hit': round(hit * 100, 1), 'cap': round(cap * 100)}


def hit_words(h, eva_estimated=False):
    """'hit rate 88 % (accuracy 1,480 vs Evasion 1,556): accuracy still helps' / '... capped'."""
    if not h:
        return ''
    capped = h['hit'] >= h['cap'] - 1e-9
    return (f"hit rate {h['hit']:g} % (accuracy {h['acc']:,} vs Evasion {h['eva']:,}{' - an estimate' if eva_estimated else ''})"
            + (': capped' if capped else f": {h['cap']} % is the cap, so accuracy still helps"))


def set_hit(job, sub, current, enemy_name='Apex Toad', ml=None, buffs=None):
    """hit_info for a set ({wsdist slot: entry}) against this monster, with these buffs."""
    ml = checks.ml_for(job) if ml is None else ml
    mods = _wsdist()
    cp = mods['create_player']
    stats, debuffs, aftermath = buff_stats(buffs, job)
    enemy = _enemy(enemy_name, debuffs)
    empty = mods['gear'].Empty
    start = {slot: current.get(slot) or empty for slot in SLOT_MAP.values()}
    abilities, _level = _rema_setup(stats, aftermath, start, None, job, sub, buffs)
    cwd = os.getcwd()
    os.chdir(WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            p = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
    finally:
        os.chdir(cwd)
    return hit_info(p, enemy)


def meva_of(player):
    """A wsdist player's gear Magic Evasion (wsdist adds no job base for it)."""
    return int(player.stats.get('Magic Evasion', 0))


def _dt_part(req):
    """The damage taken part of a requirement: None when only Magic Evasion was asked (then the set keeps the DT it has)."""
    return None if not req or not getattr(req, 'dt_asked', True) else req


def _dt_score(it, need_p, need_m):
    """How much damage taken an item takes off where it's still needed (higher = more)."""
    p = -(it.get('PDT', 0) + it.get('DT', 0) + it.get('PDT2', 0) + it.get('DT2', 0))
    m = -(it.get('MDT', 0) + it.get('DT', 0) + it.get('MDT2', 0) + it.get('DT2', 0))
    return (p if need_p else 0) + (m if need_m else 0)


def dt_start(cp, job, sub, ml, start, check, req, abilities, buffs=None):
    """A starting set for a damage taken target: the set as it is when it has it already; otherwise the gear with the
    most damage taken goes into the slots (weapons stay). Returns (start, the target it can reach): when his gear can't
    reach the target, the most it can - wsdist then looks for the best set with that."""
    player = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=buffs or {}, abilities=abilities)
    p, m = dt_of(player)
    want_meva = getattr(req, 'meva', 0)
    if p <= req[0] + 0.01 and m <= req[1] + 0.01:
        if want_meva and meva_of(player) < want_meva:
            return _meva_start(cp, job, sub, ml, dict(start), check, req, abilities, buffs), req
        return start, req
    new = dict(start)
    for _ in range(2):                                      # (twice: after the first pass, one of the two may be met)
        need_p, need_m = p > req[0] + 0.01, m > req[1] + 0.01
        if not (need_p or need_m):
            break
        taken = {}
        for slot in ('ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet'):
            pair = {'ear1': 'ear2', 'ear2': 'ear1', 'ring1': 'ring2', 'ring2': 'ring1'}.get(slot)
            best = new.get(slot)
            best_s = _dt_score(best, need_p, need_m) if best else 0
            for it in check.get(slot, []):
                if pair and it.get('Name2') == (new.get(pair) or {}).get('Name2') or it.get('Name') == taken.get(pair):
                    continue
                sc = _dt_score(it, need_p, need_m)
                if sc > best_s:
                    best, best_s = it, sc
            if best is not None:
                new[slot] = best
                taken[slot] = best.get('Name')
        player = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(new), buffs=buffs or {}, abilities=abilities)
        p, m = dt_of(player)
    if want_meva and meva_of(player) < want_meva:
        new = _meva_start(cp, job, sub, ml, new, check, req, abilities, buffs)
    reach = Req((max(req[0], p), max(req[1], m)))
    reach.meva, reach.dt_asked = want_meva, getattr(req, 'dt_asked', True)
    return new, reach


def mark_filled(abilities, start, first):
    """When dt_start had to fill his set with damage taken gear (his set misses the target), wsdist makes its own random start
    (abilities['GSD random start'], updater.FIXES #14): one round from the fill can't trade the extra damage taken back for speed or
    damage (U2's verifier, 2026-12-19: BLU TP at 45 % 4.318-4.329 s vs wsdist's own 4.296-4.306). His own set, when it meets the
    target, stays the start. Returns whether it was filled."""
    def name(e):
        return (e or {}).get('Name2', (e or {}).get('Name'))
    filled = any(name(start.get(k)) != name(first.get(k)) for k in set(start) | set(first))
    if filled:
        abilities['GSD random start'] = True
    return filled


def _meva_start(cp, job, sub, ml, new, check, req, abilities, buffs):
    """Raise the starting set's gear Magic Evasion toward req.meva, slot by slot, never with an item that has less damage taken than
    the one it replaces (the DT target comes first: zixxer, FFXIAH 2024 'capDT > DEF > MEVA')."""
    want = getattr(req, 'meva', 0)
    player = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(new), buffs=buffs or {}, abilities=abilities)
    have = meva_of(player)
    taken = {}
    for slot in ('body', 'legs', 'head', 'hands', 'feet', 'back', 'ring1', 'ring2', 'ear1', 'ear2', 'neck', 'waist', 'ammo'):
        if have >= want:
            break
        pair = {'ear1': 'ear2', 'ear2': 'ear1', 'ring1': 'ring2', 'ring2': 'ring1'}.get(slot)
        cur = new.get(slot) or {}
        cur_dt = _dt_score(cur, True, True) if cur else 0
        best, gain = None, 0
        for it in check.get(slot, []):
            if pair and (it.get('Name2') == (new.get(pair) or {}).get('Name2') or it.get('Name') == taken.get(pair)):
                continue
            g = it.get('Magic Evasion', 0) - cur.get('Magic Evasion', 0)
            if g > gain and _dt_score(it, True, True) >= cur_dt:
                best, gain = it, g
        if best is not None:
            new[slot] = best
            taken[slot] = best.get('Name')
            have += gain
    return new


def _keep_accuracy(cp, job, sub, ml, player0, first, stats, abilities, spec, info=None):
    """An Acc or Mid set: the search can't go under the accuracy it has (nor under what his damage taken target leaves: that
    comes first)."""
    if not (spec or {}).get('keep_accuracy'):
        return
    start = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(first), buffs=stats, abilities=abilities)
    floor = min(player0.stats.get('Accuracy1', 0), start.stats.get('Accuracy1', 0))
    abilities[KEEP_ACC] = floor
    if info is not None:
        info['accuracy'] = floor


def _with_meva(pm, req):
    """A requirement with only his Magic Evasion: the damage taken part is what the set keeps anyway."""
    r = Req(tuple(pm))
    r.meva, r.dt_asked = getattr(req, 'meva', 0), False
    r.keep = getattr(req, 'keep', None)
    return r


def _keep_meva(cp, job, sub, ml, player0, first, stats, abilities, req, info=None):
    """His Magic Evasion target (req.meva): the search may not go under it, or under what his gear can reach when it can't
    (the starting set has the most it could gather). info['meva'] = (now, asked, floor used)."""
    want = getattr(req, 'meva', 0) if req else 0
    abilities.pop(KEEP_MEVA, None)
    abilities.pop(KEEP_STATS, None)
    keep = getattr(req, 'keep', None) if req else None
    if keep:                     # (Subtle Blow / Accuracy / Treasure Hunter: as asked, or the most his gear reaches when it can't)
        start = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(first), buffs=stats, abilities=abilities)
        floors = {k: min(v, max(kept_stat(start, k), kept_stat(player0, k))) for k, v in keep.items()}
        abilities[KEEP_STATS] = floors
        if info is not None:
            info['keep'] = {k: {'now': kept_stat(player0, k), 'asked': v, 'floor': floors[k]} for k, v in keep.items()}
    if not want:
        return
    start = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(first), buffs=stats, abilities=abilities)
    floor = min(want, max(meva_of(start), meva_of(player0)))
    abilities[KEEP_MEVA] = floor
    if info is not None:
        info['meva'] = {'now': meva_of(player0), 'asked': want, 'floor': floor}


def _tp_value(out, metric):
    """What to show for a TP set: seconds to the weapon skill, or damage per attack round."""
    return out[0] if metric in ('time', 'dps') else out[1][0]


DT_WORDS = ('dt', 'pdt', 'mdt', 'hybrid', 'tank', 'meva', 'mdef', 'defense', 'def', 'safe', 'turtle', 'emergency', 'emergencydt', 'dtlite', 'hybriddt')


def dt_named(path):
    """A set whose name says it is for damage taken (sets.engaged.DT, sets.TP.Hybrid, sets.engaged.Acc.PDT ...)."""
    if not path:
        return False
    parts = [p.strip('"\'[] ').lower() for p in re.split(r'[.\[\]]', path) if p]
    return any(p in DT_WORDS or re.fullmatch(r'(?:melee|hybrid|light|lite|full|max|mid|acc|tp|engaged)?[pm]?dt\d*(?:lite)?', p) for p in parts[1:])


# wsdist's damage taken limit when none is asked (S2, 2026-12-18): 0 / 0 made every set "take no more damage than with nothing on", so
# DT+ gear (Ratri Gadlings +1: damage taken +10 %) could never win a weapon skill or plain TP set however much damage it adds
NO_DT_LIMIT = (100, 100)


def dt_plus(gearset):
    """The pieces of a set that make you take more damage (damage taken +: Ratri gear), by name."""
    out = []
    for slot in SLOT_MAP.values():
        e = (gearset or {}).get(slot) or {}
        if _name(e) == 'Empty':
            continue
        if e.get('PDT', 0) + e.get('DT', 0) + e.get('PDT2', 0) + e.get('DT2', 0) > 0 or e.get('MDT', 0) + e.get('DT', 0) + e.get('MDT2', 0) + e.get('DT2', 0) > 0:
            out.append(e['Name'])
    return out


def _seed(job, path=None, ws=None):
    """The search's random numbers for one set (S6, 2026-12-18): the same job, set and weapon skill give the same numbers."""
    return zlib.crc32(f"{(job or '').upper()}|{path or ''}|{ws or ''}".encode('utf-8'))


@contextlib.contextmanager
def _seeded(job, path=None, ws=None):
    """wsdist's search starts from a random set and tries the slots and items in a random order (numpy's random numbers), so two clicks
    could give two different sets: seeded from the set right before the search (the same click gives the same set), numpy's own state
    put back after."""
    import numpy as np
    state = np.random.get_state()
    np.random.seed(_seed(job, path, ws))
    try:
        yield
    finally:
        np.random.set_state(state)


PAIRS = (('ear1', 'ear2'), ('ring1', 'ring2'))
_PARTNER = {'ear1': 'ear2', 'ear2': 'ear1', 'ring1': 'ring2', 'ring2': 'ring1'}
RARE = 0x8000            # (items.lua flags: Rare - one per character; Windower's libs/resources.lua)


def _name(e):
    return (e or {}).get('Name') or 'Empty'


def two_ok(name):
    """He may wear this ring / earring in both slots (TP1, 2026-12-18): it isn't Rare (the game allows one of those) and he has two where
    GearSwap can equip them (checks.LAST_COUNTS: inventory and wardrobes). No saved bags at all (LAST_COUNTS empty): nothing says how many he
    has, so a non-Rare one may be worn twice, as his own file may do. An item the game's data doesn't know: once."""
    rec = _game_items().get((name or '').lower())
    if not rec or rec[1].get('flags', 0) & RARE:
        return False
    counts = getattr(checks, 'LAST_COUNTS', None) or {}
    return not counts or counts.get(rec[1].get('id'), 0) >= 2


def _right_ear(e):
    """An earring that works only in the right ear (its text is all "Right ear:" - the JSE earrings)."""
    rec = _game_items().get(_name(e).lower())
    return bool(rec) and checks.ear_sides().get(rec[1].get('id')) == 'ear2'


def _no_double(cp, job, sub, ml, stats, abilities, check, best, empty, score, higher, req_p, req_m):
    """The last word on every set the Doctor returns (TP1 / S1, 2026-12-18): never the same ring or earring in both slots unless he may wear
    two (two_ok). wsdist keeps two copies apart only when they are the very same entry, and a put-back could add the one the other slot had
    (two Lehko's Rings, two Dedition Earrings in a BLU TP set). One side gets the best other choice he has for it (or nothing), under the
    search's own limits (when no choice keeps them, the one nearest the damage taken asked). score(player) -> (value, wsdist's output).
    Returns (player, output); output None when nothing was wrong."""
    out = None
    for a, b in PAIRS:
        g = best.gearset
        name = _name(g.get(a))
        if name == 'Empty' or name != _name(g.get(b)) or two_ok(name):
            continue
        picks = []
        for side in (a, b):
            for c in list(check.get(side, [])) + [empty]:
                if (_name(c) == name and name != 'Empty') or job.lower() not in c.get('Jobs', ()):
                    continue
                trial = dict(g)
                trial[side] = c
                if a == 'ear1' and _right_ear(trial['ear1']) and not _right_ear(trial['ear2']):
                    trial['ear1'], trial['ear2'] = trial['ear2'], trial['ear1']       # (as wsdist leaves a "Right ear:" earring)
                try:
                    p = cp.create_player(job.lower(), sub.lower(), ml, gearset=trial, buffs=stats, abilities=abilities)
                    v, o = score(p)
                except Exception:                              # (wsdist trips over one odd item: the next choice)
                    continue
                pdt, mdt = dt_of(p)
                over = max(0, pdt - req_p) + max(0, mdt - req_m)
                ok = over <= 1e-9 and meva_of(p) >= (abilities.get(KEEP_MEVA) or 0) and keeps_ok(p)
                picks.append((ok, -over, v if higher else -v, p, o))
        if picks:
            best, out = max(picks, key=lambda x: x[:3])[3:]
    return best, out


def worn_first(search):
    """For best_tp_set, best_ws_set and magic.best_set: with "Use my stored gear too" on (checks.USE_STORED), the best set from what he can wear now
    comes first, then a second search from that set with what is put away. The second is kept only when it is really better (0.1 %, or closer to the
    damage taken / accuracy asked): wsdist's search stops at the first set no swap improves, so more gear alone could end in a worse one."""
    sig = inspect.signature(search)

    def away(e):
        return bool(e) and e.get('Name', 'Empty') != 'Empty' and checks.stored_only(e['Name'], AUGMENTED.get(e.get('Name2')))

    def short(info, req):
        gap = 0
        part = _dt_part(req) if req else None
        if part and info.get('best'):
            gap += sum(max(0, b - r) for b, r in zip(info['best'], part))
        for d in [info.get('meva'), info.get('macc')] + list((info.get('keep') or {}).values()):
            if isinstance(d, dict) and d.get('asked') and d.get('best') is not None:
                gap += max(0, d['asked'] - d['best'])
        return gap

    @functools.wraps(search)
    def go(*a, **k):
        b = sig.bind(*a, **k)
        b.apply_defaults()
        x = b.arguments
        if not checks.USE_STORED or not any(away(e) for ents in x['owned'].values() for e in ents):
            return search(*a, **k)
        info, everything, counts = x['info'], x['owned'], checks.LAST_COUNTS
        i1, i2 = dict(info or {}), dict(info or {})
        try:
            checks.LAST_COUNTS = checks.LAST_WORN              # (two of a ring only when he can wear two now)
            x.update(info=i1, owned={s: [e for e in ents if not away(e)] for s, ents in everything.items()})
            first, v1, now = search(*b.args, **b.kwargs)
        finally:
            checks.LAST_COUNTS = counts
        x.update(info=i2, owned=everything, current=dict(first))
        best, v2, from_ = search(*b.args, **b.kwargs)
        lower = 'metric' in x and i2.get('metric', x['metric']) == 'time'
        s1, s2 = short(i1, x.get('req')), short(i2, x.get('req'))
        better = s2 < s1 - 0.01 or (s2 <= s1 + 0.01 and (v2 < from_ * 0.999 if lower else v2 > from_ * 1.001))
        if better:                                             # (what the set has now is still the first search's)
            for key, v in i2.items():
                was = i1.get(key)
                if key in ('time', 'cycle') and isinstance(v, tuple) and isinstance(was, tuple):
                    i2[key] = (was[0], v[1])
                elif key == 'now':
                    i2[key] = was
                elif key == 'keep' and isinstance(v, dict):
                    for n, d in v.items():
                        d['now'] = ((was or {}).get(n) or d).get('now')
                elif isinstance(v, dict) and 'now' in v and isinstance(was, dict) and 'now' in was:
                    v['now'] = was['now']
            if 'refilled' in i1:
                i2['refilled'] = i1['refilled']
        if info is not None:
            info.update(i2 if better else i1)
        return (best, v2, now) if better else (first, v1, now)
    return go


@worn_first
def best_tp_set(job, sub, owned, current, ws_tp=1000, enemy_name='Apex Toad', metric='time', ml=None, req=None, info=None, buffs=None, ws_damage=None,
                path=None, keep_dt=None):
    """The best TP (engaged) set from the owned gear (wsdist's "attack round" - Melee TP set). metric 'time': the
    seconds of auto-attacks from 0 TP to ws_tp (lower is better); 'damage': damage per attack round. Returns (best
    {slot: entry}, best value, current value). req: (PDT, MDT) the new set must reach (his numbers, dt_requirement);
    None = at least what the set has now - but only for a set whose name says it is for damage taken (dt_named(path), or keep_dt=True): his
    question 2026-11-21, "how is defending ring better than all other options for blu tp, there are no limits of dt": a plain TP set
    (sets.TP.Standard) is built for damage alone. keep_dt=None with no path: kept, as before. info (a dict) gets the damage taken: now / best /
    asked. buffs: what's up (buff_spec), none when left out."""
    ml = checks.ml_for(job) if ml is None else ml     # (his master level on this job, from Steward's profile; else 20)
    asked0 = req
    req = profile_floor(req, enemy_name)              # (#23: a content profile's accuracy floor - high-Vengeance Odyssey)
    mods = _wsdist()
    cp, ws_mod, act = mods['create_player'], mods['wsdist'], mods['actions']
    stats, debuffs, aftermath = buff_stats(buffs, job)
    enemy = _enemy(enemy_name, debuffs)
    empty = mods['gear'].Empty
    start = {slot: current.get(slot) or empty for slot in SLOT_MAP.values()}
    check = {slot: list(owned.get(slot, [])) for slot in SLOT_MAP.values()}
    for slot in check:
        seen, uniq = set(), []
        for x in check[slot]:
            if x['Name2'] not in seen:
                seen.add(x['Name2']); uniq.append(x)
        check[slot] = uniq
        if start[slot] is not empty and all(x['Name2'] != start[slot]['Name2'] for x in check[slot]):
            check[slot].append(start[slot])
        if not check[slot]:
            check[slot] = [start[slot]]
        check[slot].sort(key=lambda x: x['Name2'])           # (S6: the options in one order every time, so the seeded search repeats)
    abilities, level = _rema_setup(stats, aftermath, start, info, job, sub, buffs)
    metric = _tp_metric(metric, start, level, info)
    m = TP_METRICS.get(metric, 'Time to WS')
    ms = TIME_TIE if m == 'Time to WS' else m              # (the search: exact time ties go to more auto-attack damage - #5)
    cwd = os.getcwd()
    os.chdir(WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            player0 = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
            if metric == 'dps':
                abilities['GSD WS damage'] = _ws_worth(act, player0, enemy, ws_damage, ws_tp)
            now = act.average_attack_round(player0, enemy, 0, ws_tp, m)
            # keep the set's damage taken: a TP.DT set made "faster" by dropping its DT gear would be no use - the new
            # set must have at least the physical / magic DT the set has now (wsdist's PDT / MDT requirement)
            pdt, mdt = dt_of(player0)
            keep = keep_dt if keep_dt is not None else (dt_named(path) if path else True)
            dreq = _dt_part(req)
            req_p, req_m = dreq if dreq else ((min(0, pdt), min(0, mdt)) if keep else NO_DT_LIMIT)
            first = start
            if req:
                first, reach = dt_start(cp, job, sub, ml, start, check, dreq or _with_meva((req_p, req_m), req), abilities, stats)
                mark_filled(abilities, start, first)
                if dreq:
                    req_p, req_m = reach
            first = keep_start(first, check, req)
            _keep_meva(cp, job, sub, ml, player0, first, stats, abilities, req, info)
            _keep_accuracy(cp, job, sub, ml, player0, first, stats, abilities, buffs, info)
            try:
                with _seeded(job, path):
                    best, _ = ws_mod.build_set(job.lower(), sub.lower(), ml, stats, abilities, enemy, 'None', 'None', 'attack round', ws_tp,
                                               check, dict(first), req_p, req_m, ms, False, 0)
            except UnboundLocalError:                                  # (every slot has one choice: wsdist tests nothing, and trips over that)
                best = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(first), buffs=stats, abilities=abilities)
            after = act.average_attack_round(best, enemy, 0, ws_tp, ms)
            best, after = _keep_tied(cp, act, job, sub, ml, stats, abilities, enemy, ws_tp, ms, metric, start, best, after, req_p, req_m)

            def score(p):
                o = act.average_attack_round(p, enemy, 0, ws_tp, ms)
                return _tp_value(o, metric), o
            best, fixed = _no_double(cp, job, sub, ml, stats, abilities, check, best, empty, score, metric != 'time', req_p, req_m)
            after = fixed if fixed is not None else after
            if ms != m:                                                # (the time shown: wsdist's own, never the tie-break's)
                after = act.average_attack_round(best, enemy, 0, ws_tp, m)
            dt_best = dt_of(best)
            if info is not None and info.get('meva'):
                info['meva']['best'] = meva_of(best)
            for k_, d_ in ((info or {}).get('keep') or {}).items():
                d_['best'] = kept_stat(best, k_)
            if info is not None:                                       # (#23: the hit rate, for the notes and Why?)
                info['hit'] = {'now': hit_info(player0, enemy), 'best': hit_info(best, enemy)}
                if getattr(req, 'profile_acc', 0):
                    info['profile_acc'] = req.profile_acc
            if metric == 'dps' and info is not None:
                info['time'] = (act.average_attack_round(player0, enemy, 0, ws_tp, 'Time to WS')[0],
                                act.average_attack_round(best, enemy, 0, ws_tp, 'Time to WS')[0])
                info['cycle'] = (_cycle_of(act, player0, enemy, ws_tp), _cycle_of(act, best, enemy, ws_tp))
    finally:
        os.chdir(cwd)
    best_tp_set.kept_dt = ((req_p, req_m) if keep else (0, 0)) if not _dt_part(req) else req
    if info is not None:
        info.update({'now': (pdt, mdt), 'best': dt_best, 'asked': asked0, 'kept': not asked0,
                     'dt_plus': dt_plus(best.gearset) if max(dt_best) > 0 else []})
    return best.gearset, _tp_value(after, metric), _tp_value(now, metric)


def hands_ok(job, sub, g):
    """wsdist build_set's own weapon rules for a set's main / sub (integration 2026-12-20: _keep_tied's put-back skipped them, so a WAR/SAM
    set could get its Ternion Dagger +1 back in the off hand): a weapon in the off hand only for NIN / DNC / THF / BLU or /NIN /DNC, and
    never next to a two-handed or hand-to-hand weapon; no grip with a one-handed weapon; no shield with a two-handed one."""
    main, off = g.get('main') or {}, g.get('sub') or {}
    mk, ty = main.get('Skill Type', 'None'), off.get('Type', 'None')
    if off.get('Name', 'Empty') != 'Empty' and main.get('Name') == off.get('Name'):
        return False
    if ty == 'Weapon' and not (str(job).upper() in ('NIN', 'DNC', 'THF', 'BLU') or str(sub).upper() in ('NIN', 'DNC')):
        return False
    if mk in TWO_HANDED and ty in ('Weapon', 'Shield'):
        return False
    if mk in ('Axe', 'Club', 'Dagger', 'Sword', 'Katana') and ty == 'Grip':
        return False
    if mk == 'Hand-to-Hand' and off.get('Name', 'Empty') != 'Empty':
        return False
    return True


def _keep_tied(cp, act, job, sub, ml, stats, abilities, enemy, ws_tp, m, metric, start, best, after, req_p, req_m):
    """A slot wsdist changed for nothing goes back to what the set had (2026-11-28: a delay-capped Bard TP set judged by time swapped
    Sanctity Necklace for Quanpur Necklace, Magic Attack only - the neck was a tie, and an item that does nothing was shown as a change).
    Each changed slot is put back in turn; it stays back when the set is no worse at what it's judged by and keeps the damage taken asked.
    Earrings and rings (TP1, 2026-12-18): the same two on swapped sides are no change, and an item is never put back where the other ear /
    ring slot already has it (that made two Lehko's Rings, two Dedition Earrings)."""
    higher = metric != 'time'
    val = _tp_value(after, metric)
    same = set()
    for a, b in PAIRS:
        if sorted((_name(start.get(a)), _name(start.get(b)))) == sorted((_name(best.gearset.get(a)), _name(best.gearset.get(b)))):
            same |= {a, b}
    for slot in SLOT_MAP.values():
        old, new = start.get(slot), best.gearset.get(slot)
        if slot in same or not old or not new or old.get('Name2') == new.get('Name2') or old.get('Name') == 'Empty':
            continue                                   # (an empty slot is never put back: the set would lose what's in it - 2026-11-29)
        trial = dict(best.gearset)
        if slot in _PARTNER and _name(trial.get(_PARTNER[slot])) == old.get('Name'):
            continue
        trial[slot] = old
        if slot in ('main', 'sub') and not hands_ok(job, sub, trial):
            continue                                   # (wsdist's own weapon rules: no dagger off hand for WAR/SAM, no shield with a great sword)
        try:
            p = cp.create_player(job.lower(), sub.lower(), ml, gearset=trial, buffs=stats, abilities=abilities)
            out = act.average_attack_round(p, enemy, 0, ws_tp, m)
        except Exception:                                  # (wsdist trips over one odd item: keep its pick)
            continue
        v = _tp_value(out, metric)
        tol = 1e-6 * max(1.0, abs(val))
        pdt, mdt = dt_of(p)
        if higher:
            same_or_better = v >= val - tol
        else:                                          # (time: an exact tie stays back only with no less auto-attack damage - #5)
            (tv, av), (tb, ab) = _time_parts(out), _time_parts(after)
            tol = 1e-6 * max(1.0, abs(tb))
            same_or_better = tv < tb - tol or (tv <= tb + tol and av >= ab - 1e-9 * max(1.0, ab))
        if same_or_better and pdt <= req_p + 1e-9 and mdt <= req_m + 1e-9 and meva_of(p) >= (abilities.get(KEEP_MEVA) or 0)                 and keeps_ok(p):
            best, after, val = p, out, v
    return best, after


def tp_set_value(job, sub, current, ws_tp=1000, enemy_name='Apex Toad', metric='time', ml=None, info=None, buffs=None, ws_damage=None):
    """A TP set as it is: seconds to the weapon skill (or damage per round); info gets its damage taken."""
    ml = checks.ml_for(job) if ml is None else ml     # (his master level on this job, from Steward's profile; else 20)
    mods = _wsdist()
    cp, act = mods['create_player'], mods['actions']
    stats, debuffs, aftermath = buff_stats(buffs, job)
    enemy = _enemy(enemy_name, debuffs)
    empty = mods['gear'].Empty
    start = {slot: current.get(slot) or empty for slot in SLOT_MAP.values()}
    abilities, level = _rema_setup(stats, aftermath, start, info, job, sub, buffs)
    metric = _tp_metric(metric, start, level, info)
    cwd = os.getcwd()
    os.chdir(WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            player0 = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
            if metric == 'dps':
                abilities['GSD WS damage'] = _ws_worth(act, player0, enemy, ws_damage, ws_tp)
            now = act.average_attack_round(player0, enemy, 0, ws_tp, TP_METRICS.get(metric, 'Time to WS'))
            if info is not None:
                info['now'] = dt_of(player0)
                if metric == 'dps':
                    info['cycle'] = _cycle_of(act, player0, enemy, ws_tp)
    finally:
        os.chdir(cwd)
    return _tp_value(now, metric)


def set_damage(job, sub, ws, current, tp=1500, enemy_name='Apex Toad', ml=None, info=None, buffs=None):
    """The average damage of one weapon skill with this set (wsdist's Quicklook), or raises."""
    ml = checks.ml_for(job) if ml is None else ml     # (his master level on this job, from Steward's profile; else 20)
    mods = _wsdist()
    cp, act = mods['create_player'], mods['actions']
    stats, debuffs, aftermath = buff_stats(buffs, job)
    enemy = _enemy(enemy_name, debuffs)
    empty = mods['gear'].Empty
    start = {slot: current.get(slot) or empty for slot in SLOT_MAP.values()}
    abilities, level = _rema_setup(stats, aftermath, start, info, job, sub, buffs)
    abilities[ORPHEUS_KEY] = ws_yalms(ws)                  # (#19: a ranged weapon skill is judged from afar)
    cwd = os.getcwd()
    os.chdir(WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            player0 = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
            now = act.average_ws(player0, enemy, ws, tp, ws_type(ws), 'Damage dealt')
            if info is not None:
                info['now'] = dt_of(player0)
    finally:
        os.chdir(cwd)
    return now[1][0]


def ws_curve(job, sub, ws, current, tp=1000, enemy_name='Apex Toad', ml=None, buffs=None):
    """This weapon skill set's WSCurve for judging TP sets (#11 / #21): its damage at tp (the number) and a little above it, and the TP it
    gives back. Raises like set_damage."""
    ml = checks.ml_for(job) if ml is None else ml
    mods = _wsdist()
    cp, act = mods['create_player'], mods['actions']
    stats, debuffs, aftermath = buff_stats(buffs, job)
    enemy = _enemy(enemy_name, debuffs)
    empty = mods['gear'].Empty
    start = {slot: current.get(slot) or empty for slot in SLOT_MAP.values()}
    abilities, _level = _rema_setup(stats, aftermath, start, None, job, sub, buffs)
    cwd = os.getcwd()
    os.chdir(WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            player0 = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
            return _curve_from(act, player0, enemy, ws, tp, dict(start))
    finally:
        os.chdir(cwd)


@worn_first
def best_ws_set(job, sub, ws, owned, current, tp=1500, enemy_name='Apex Toad', ml=None, req=None, info=None, buffs=None, path=None,
                exclude=()):
    """owned: {wsdist slot: [entries]}; current: {wsdist slot: entry}. Returns (best {slot: entry}, best damage,
    current damage) or raises. req: (PDT, MDT) the new set must reach (dt_requirement), None = no damage taken asked: no limit then, unless
    the set's name (path) says it is for damage taken - then no damage taken gear that makes you take more (2026-12-18).
    info (a dict) gets the damage taken: now / best / asked. buffs: what's up (buff_spec), none when left out. exclude: item names the
    new set may not pick (#19: Orpheus's Sash / Hachirin-no-Obi when his file's GSD obi feature puts them on by itself)."""
    ml = checks.ml_for(job) if ml is None else ml     # (his master level on this job, from Steward's profile; else 20)
    mods = _wsdist()
    cp, ws_mod, act = mods['create_player'], mods['wsdist'], mods['actions']
    stats, debuffs, aftermath = buff_stats(buffs, job)
    enemy = _enemy(enemy_name, debuffs)
    empty = mods['gear'].Empty
    start = {slot: current.get(slot) or empty for slot in SLOT_MAP.values()}
    check = {slot: list(owned.get(slot, [])) for slot in SLOT_MAP.values()}
    for slot in check:
        # (a slot can't be offered the same ring / earring twice: wsdist keeps ring1 and ring2 apart itself)
        seen, uniq = set(), []
        for x in check[slot]:
            if x['Name2'] not in seen:
                seen.add(x['Name2']); uniq.append(x)
        check[slot] = uniq
    for slot in check:                                       # the current item is always one of the options
        if start[slot] is not empty and all(x['Name2'] != start[slot]['Name2'] for x in check[slot]):
            check[slot].append(start[slot])
        if not check[slot]:
            check[slot] = [start[slot]]
        check[slot].sort(key=lambda x: x['Name2'])           # (S6: the options in one order every time, so the seeded search repeats)
    dropped = {}
    start = drop_items(check, start, exclude, empty, dropped)   # (#19: judged without them, now and new - his file puts them on itself)
    abilities, level = _rema_setup(stats, aftermath, start, info, job, sub, buffs)
    abilities[ORPHEUS_KEY] = ws_yalms(ws)                  # (#19: a ranged weapon skill is judged from afar)
    cwd = os.getcwd()
    os.chdir(WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            if dropped:                                    # (the emptied slot gets his best other item: 'now' is never judged bare)
                start, refilled = refill(cp, job, sub, ml, start, check, stats, abilities, dropped, empty,
                                         lambda p: act.average_ws(p, enemy, ws, tp, ws_type(ws), 'Damage dealt')[1][0])
                if info is not None:
                    info['refilled'] = refilled
            player0 = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
            now = act.average_ws(player0, enemy, ws, tp, ws_type(ws), 'Damage dealt')
            dt_now = dt_of(player0)
            dreq = _dt_part(req)
            rp, rm = dreq if dreq else ((0, 0) if dt_named(path) else NO_DT_LIMIT)
            first = start
            if req:
                first, reach = dt_start(cp, job, sub, ml, start, check, dreq or _with_meva((rp, rm), req), abilities, stats)
                mark_filled(abilities, start, first)
                if dreq:
                    rp, rm = reach
            first = keep_start(first, check, req)
            _keep_meva(cp, job, sub, ml, player0, first, stats, abilities, req, info)
            _keep_accuracy(cp, job, sub, ml, player0, first, stats, abilities, buffs, info)
            try:
                with _seeded(job, path, ws):
                    best, _ = ws_mod.build_set(job.lower(), sub.lower(), ml, stats, abilities, enemy, ws, 'None', 'weapon skill', tp,
                                               check, dict(first), rp, rm, 'Damage dealt', False, 0)
            except UnboundLocalError:                                  # (the same)
                best = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(first), buffs=stats, abilities=abilities)
                if not req:
                    # (a bare slot with one owned choice: wsdist puts it on before it starts and then finds nothing "better", so put it on here)
                    gs, top = dict(first), act.average_ws(best, enemy, ws, tp, ws_type(ws), 'Damage dealt')[1][0]
                    for slot in check:
                        for e in check[slot]:
                            if _name(e) == 'Empty' or slot in ('main', 'sub', 'ranged') or _name(gs[slot]) != 'Empty' or job.lower() not in e.get('Jobs', ()):
                                continue
                            if slot in _PARTNER and _name(gs[_PARTNER[slot]]) == _name(e):
                                continue
                            p = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(gs, **{slot: e}), buffs=stats, abilities=abilities)
                            d = act.average_ws(p, enemy, ws, tp, ws_type(ws), 'Damage dealt')[1][0]
                            if d > top:
                                gs[slot], top, best = e, d, p
            after = act.average_ws(best, enemy, ws, tp, ws_type(ws), 'Damage dealt')

            def score(p):
                o = act.average_ws(p, enemy, ws, tp, ws_type(ws), 'Damage dealt')
                return o[1][0], o
            best, fixed = _no_double(cp, job, sub, ml, stats, abilities, check, best, empty, score, True, rp, rm)
            after = fixed if fixed is not None else after
            dt_best = dt_of(best)
            if info is not None and info.get('meva'):
                info['meva']['best'] = meva_of(best)
            for k_, d_ in ((info or {}).get('keep') or {}).items():
                d_['best'] = kept_stat(best, k_)
    finally:
        os.chdir(cwd)
    if info is not None:
        info.update({'now': dt_now, 'best': dt_best, 'asked': req, 'dt_plus': dt_plus(best.gearset) if max(dt_best) > 0 else []})
    return best.gearset, after[1][0], now[1][0]


def drop_items(check, first, names, empty, dropped=None):
    """Take these items (by name) out of the search's options and out of its starting set (that slot is left Empty here: refill() then
    puts his best other item there, so 'now' is never judged with a bare slot). Returns the new starting set; check is changed in place.
    A slot left with no option keeps Empty. dropped (a dict) gets {slot: the name taken out}."""
    names = {n for n in (names or ()) if n}
    if not names:
        return first
    out = dict(first)
    for slot in check:
        kept = [x for x in check[slot] if x.get('Name') not in names]
        check[slot] = kept or [empty]
        if (out.get(slot) or {}).get('Name') in names:
            if dropped is not None:
                dropped[slot] = out[slot]['Name']
            out[slot] = empty
    return out


def refill(cp, job, sub, ml, start, check, stats, abilities, dropped, empty, value):
    """#19 (verify, 2026-12-20): each slot drop_items emptied gets the option it still has that scores best (value(player) -> number,
    higher = better), one quick pass, so 'now' is judged with a real waist in place of Orpheus's Sash and a set that only differs there
    shows no change. Returns (start, {slot: (name taken out, entry put in)}); a slot with no other option stays Empty."""
    out, filled = dict(start), {}
    for slot, gone in dropped.items():
        other = _name(out.get(_PARTNER[slot])) if slot in _PARTNER else None
        best = None
        for e in check.get(slot, []):
            if _name(e) == 'Empty' or (other and _name(e) == other and not two_ok(other)) or job.lower() not in e.get('Jobs', (job.lower(),)):
                continue
            trial = dict(out)
            trial[slot] = e
            try:
                v = value(cp.create_player(job.lower(), sub.lower(), ml, gearset=trial, buffs=stats, abilities=abilities))
            except Exception:                              # (wsdist trips over one odd item: the next one)
                continue
            if best is None or v > best[0]:
                best = (v, e)
        if best:
            out[slot] = best[1]
            filled[slot] = (gone, best[1])
    return out, filled


def ws_skill(ws):
    """'Sword' for Savage Blade - from wsdist's own weapon skill table."""
    for skill, names in _ws_table().items():
        if ws in names:
            return skill
    return None


def entries_for(name, items, index):
    """wsdist entries for a GearSwap item name, through the game's short and long names. A weapon wsdist doesn't list (an Arasy Tabar,
    2026-11-21: the axe was missing from Build a set) is built from the game's own data instead - game_weapon(); armour too (Merlinic,
    Chironic, Telchine ..., his request 2026-11-25: "the doctor should always read augmented gear") - game_armor(). Their augments are
    added by pick_variant like any plain item's."""
    out = index.get(name.lower())
    if out:
        return out
    for it in items.find(name):
        for n in (it['en'].lower(), it['enl'].lower()):
            if n in index:
                return index[n]
    e = game_weapon(name) or ((_modern(name) or _has_augs(name, items)) and (game_armor(name) or game_shield(name)))
    if e:
        index[name.lower()] = [e]          # (kept: the same entry everywhere after this)
        return index[name.lower()]
    return None


SKILL_NAMES = {1: 'Hand-to-Hand', 2: 'Dagger', 3: 'Sword', 4: 'Great Sword', 5: 'Axe', 6: 'Great Axe', 7: 'Scythe', 8: 'Polearm',
               9: 'Katana', 10: 'Great Katana', 11: 'Club', 12: 'Staff', 25: 'Archery', 26: 'Marksmanship', 27: 'Throwing'}
JOB_BITS = ['war', 'mnk', 'whm', 'blm', 'rdm', 'thf', 'pld', 'drk', 'bst', 'brd', 'rng', 'sam', 'nin', 'drg', 'smn', 'blu', 'cor', 'pup',
            'dnc', 'sch', 'geo', 'run']
# the item text's words -> wsdist's stat names (only stats that always apply: a "Pet:", "Latent effect:", "Aftermath:" ... part is left out)
_TEXT_STATS = [
    (r'\bSTR([+-]\d+)', 'STR'), (r'\bDEX([+-]\d+)', 'DEX'), (r'\bVIT([+-]\d+)', 'VIT'), (r'\bAGI([+-]\d+)', 'AGI'),
    (r'\bINT([+-]\d+)', 'INT'), (r'\bMND([+-]\d+)', 'MND'), (r'\bCHR([+-]\d+)', 'CHR'),
    # (Accuracy: not Ranged / Magic, nor Weapon Skill Accuracy or "Barrage" Accuracy - 2026-11-29)
    (r'(?<!Ranged )(?<!Magic )(?<!Skill )(?<!skill )(?<!" )\bAccuracy([+-]\d+)', 'Accuracy'), (r'(?<!Ranged )(?<!Magic )(?<!" )\bAttack([+-]\d+)', 'Attack'),
    (r'Ranged Accuracy([+-]\d+)', 'Ranged Accuracy'), (r'Ranged Attack([+-]\d+)', 'Ranged Attack'),
    (r'Magic Accuracy([+-]\d+)', 'Magic Accuracy'), (r'"Magic Atk\. Bonus"([+-]\d+)', 'Magic Attack'), (r'Magic Damage([+-]\d+)', 'Magic Damage'),
    (r'"Store TP"([+-]\d+)', 'Store TP'), (r'"TP Bonus"([+-]\d+)', 'TP Bonus'), (r'(?<!")(?<!" )(?<!Jumps )\bTP Bonus ?([+-]\d+)', 'TP Bonus'),(r'"Double Attack"([+-]\d+)', 'DA'),
    (r'"Triple Attack"([+-]\d+)', 'TA'), (r'"?Quad(?:ruple|\.)? ?(?:Attack|Atk\.)"? ?([+-]\d+)', 'QA'),(r'"Dual Wield"([+-]\d+)', 'Dual Wield'), (r'"Subtle Blow" ?([+-]\d+)', 'Subtle Blow'),
    (r'(?<!Magic )(?<!" )Critical hit rate ?([+-]\d+)', 'Crit Rate'), (r'(?<!Magic )(?<!" )Critical hit damage ?([+-]\d+)', 'Crit Damage'),
    (r'Weapon skill damage ?([+-]\d+)', 'Weapon Skill Damage'), (r'(?<!": )Haste([+-]\d+)', 'Gear Haste'), (r'"Regain"([+-]\d+)', 'Regain'),
    (r'(?<![A-Za-z] )(?i:damage taken) ?([+-]\d+)', 'DT'), (r'(?i:physical damage taken) ?([+-]\d+)', 'PDT'),
    (r'(?i:magic damage taken) ?([+-]\d+)', 'MDT'),
    (r'(?i:magic burst damage) ?\+(\d+)(?! *II)', 'Magic Burst Damage'), (r'(?i:magic burst damage II) ?\+(\d+)', 'Magic Burst Damage II'),
    (r'(?i:elemental magic skill) ?\+(\d+)', 'Elemental Magic Skill'), (r'(?<!Magic )Evasion([+-]\d+)', 'Evasion'),
    (r'Magic Evasion([+-]\d+)', 'Magic Evasion'),
    (r'Magic Accuracy skill ?\+(\d+)', 'Magic Accuracy Skill'),
    # (2026-11-29, his request "add all the gear from the past 2 years": every stat wsdist uses that the game's text writes, so new gear
    # wsdist doesn't list yet is judged in full)
    (r'"Magic Def\. Bonus" ?([+-]\d+)', 'Magic Defense'), (r'"Skillchain Bonus" ?\+(\d+)', 'Skillchain Bonus'),
    (r'(?i:physical damage limit) ?\+(\d+)', 'PDL'), (r'(?i:weapon skill accuracy) ?\+(\d+)', 'Weapon Skill Accuracy'),
    (r'"Zanshin" ?\+(\d+)', 'Zanshin'), (r'"Martial Arts" ?\+(\d+)', 'Martial Arts'), (r'"Kick Attacks" ?\+(\d+)', 'Kick Attacks'),
    (r'"Double Shot" ?\+(\d+)', 'Double Shot'), (r'"Double Shot" damage ?\+(\d+)', 'Double Shot Damage%'),
    (r'"Triple Shot" ?\+(\d+)', 'Triple Shot'), (r'"True Shot" ?\+(\d+)', 'True Shot'), (r'"Barrage" Accuracy ?\+(\d+)', 'Barrage Ranged Accuracy'),
    (r'"Daken" ?\+(\d+)', 'Daken'), (r'"Subtle Blow II" ?\+(\d+)', 'Subtle Blow II'),
    (r'"Occult Acumen" ?\+(\d+)', 'Occult Acumen'), (r'"Recycle" ?\+(\d+)', 'Recycle'), (r'"Fencer" ?\+(\d+)', 'Fencer'),
    (r'Magic burst accuracy ?\+(\d+)', 'Magic Burst Accuracy'), (r'"Blood Pact" damage ?\+(\d+)', 'Blood Pact Damage'),
    (r'"Quick Draw" ?\+(\d+)', 'Quick Draw Damage'),
    # (2026-12-29, every damage stat wsdist counts: the pieces it doesn't list - Burst Affinity, enspells, ninjutsu, stratagems, double / triple
    # attack and kick damage - were read without them)
    (r'"(?:Burst Affinity|Azure Burst)" ?\+(\d+)', 'Burst Affinity'), (r'Sword enhancement spell damage ?\+(\d+)(?!\d*%)', 'EnSpell Damage'),
    (r'Sword enhancement spell damage ?\+(\d+)%', 'EnSpell Damage%'), (r'(?<!Elemental )[Nn]injutsu damage ?\+(\d+)', 'Ninjutsu Magic Attack'),
    (r'Elemental ninjutsu damage ?\+(\d+)', 'Ninjutsu Magic Attack'), (r'"Futae" ?\+(\d+)', 'Futae Bonus'), (r'"Conserve TP" ?\+(\d+)', 'Conserve TP'),
    (r'"Ebullience" ?\+(\d+)', 'Ebullience Bonus'), (r'"Klimaform" ?\+(\d+)', 'Klimaform Damage%'), (r'Elemental weapon skill damage ?\+(\d+)', 'Elemental WS Damage%'),
    (r'Magic critical hit rate II ?\+(\d+)', 'Magic Crit Rate II'), (r'"?Double Attack"? damage ?\+(\d+)', 'DA Damage%'),
    (r'"?Triple Attack"? damage ?\+(\d+)', 'TA Damage%'), (r'"Kick(?:s| Attacks)" [Aa]ttack ?\+(\d+)', 'Kick Attacks DMG'), (r'"Hasso"(?:: Haste| ?)\+(\d+)', 'Hasso+ JA Haste'),
]
_CUT = re.compile(r'\b(Pet:|Avatar:|Wyvern:|Automaton:|Luopan:|Latent effect|Aftermath|Unity Ranking|Set:|Dynamis|Daytime|Nighttime|In Assault|'
                  r'Reives|Campaign|Besieged|Odyssey|Sortie|Weather|Additional effect|vs\.|Enhances|Occasionally|Converts|Adds|Ignores)', re.I)
_PET = re.compile(r'(Pet|Avatar|Wyvern|Automaton|Luopan):', re.I)
_GAME = None
_LONG = {}        # (short name -> the game's long name: "Pumm. Mask +4" -> "pummeler's mask +4")


def long_name(en):
    """The item's full name, capitalised like wsdist writes its gear ("Pummeler's Mask +4", "Ayanmo Zucchetto +2"), so wsdist's own set
    bonus checks ("Ayanmo" in the name, the job's artifact name with a Regal Ring) see gear read from the game (2026-11-29)."""
    _game_items()
    long = _LONG.get((en or '').lower())
    if not long:
        return en
    return ' '.join(w[:1].upper() + w[1:] for w in long.split(' '))


def _game_items():
    """{lower-case name: (items.lua fields, item text)} for every weapon of a skill, read once."""
    global _GAME
    if _GAME is None:
        _GAME = {}
        res = os.path.join(paths.WINDOWER or '', 'res')
        text = {}
        try:
            for line in open(os.path.join(res, 'item_descriptions.lua'), encoding='utf-8', errors='replace'):
                m = re.match(r'\s*\[(\d+)\] = \{id=\d+,en="((?:[^"\\]|\\.)*)"', line)
                if m:
                    text[int(m.group(1))] = m.group(2).replace('\\n', '\n').replace('\\"', '"')
            for line in open(os.path.join(res, 'items.lua'), encoding='utf-8', errors='replace'):
                weapon = 'category="Weapon"' in line and 'skill=' in line and 'damage=' in line
                if not weapon and 'category="Armor"' not in line:
                    continue
                m = re.match(r'\s*\[(\d+)\] = \{id=\d+,en="([^"]*)"', line)
                if not m:
                    continue
                f = {k: int(v) for k, v in re.findall(r'\b(\w+)=(\d+)', line)}
                rt = re.search(r'range_type="(\w+)"', line)
                if rt:
                    f['range_type'] = rt.group(1)
                enl = re.search(r'enl="([^"]*)"', line)
                rec = (m.group(2), f, text.get(int(m.group(1)), ''))
                _GAME[int(m.group(1))] = rec                         # (by its number too: the four stages of a Prime weapon share a name)
                _GAME.setdefault(m.group(2).lower(), rec)
                if enl:
                    _GAME.setdefault(enl.group(1).lower(), rec)
                    _LONG.setdefault(m.group(2).lower(), enl.group(1))
        except OSError:
            pass
    return _GAME


def text_stats(text, skill=None):
    """wsdist stats from an item's text ("DMG:148 Delay:288 STR+6 ... Axe skill +242 ... Pet: Accuracy+10" -> STR 6, Axe Skill 242 ...)."""
    out = {}
    pet = False
    for line in stat_words.wearer(stat_words.text(text)).split('\n'):
        if pet:
            continue                                   # (a pet's stats go on after "Avatar:": Grioavolr's "Magic Atk. Bonus"+115 is the avatar's)
        cut = _CUT.search(line)
        if cut and _PET.match(cut.group(1)):
            pet = True
        line = line[:cut.start()] if cut else line
        for m in re.finditer(r'([A-Z][A-Za-z\- ]+?) skill ?\+(\d+)', line):
            k = m.group(1).strip() + ' Skill'
            if k.lower() != 'magic accuracy skill' and not k.lower().endswith('magic skill'):     # (Elemental magic skill: _TEXT_STATS)
                out[k] = out.get(k, 0) + int(m.group(2))
        for rx, key in _TEXT_STATS:
            for m in re.finditer(rx, line):
                out[key] = out.get(key, 0) + int(m.group(1))
        for m in re.finditer(r'\b([A-Z][a-z]+) element bonus:(\d+)', line):          # (stat_words: Donar Gun's 'Lightning elemental "Magic Atk. Bonus"+15')
            k = f"{_ELEMENT_NAME.get(m.group(1), m.group(1))} Elemental Bonus"
            out[k] = out.get(k, 0) + int(m.group(2))
    return {k: v for k, v in out.items() if v}


def game_weapon(name, iid=None):
    """A wsdist entry for a weapon wsdist doesn't list, from the game's own data: DMG, Delay, kind of weapon, the jobs that use it and the
    stats in its text. Missing: anything the text says only sometimes (latents, Aftermath, Pet:) - so it can be a little low, never high."""
    rec = _game_items().get((name or '').lower() if iid is None else iid)
    if not rec:
        return None
    en, f, text = rec
    skill = SKILL_NAMES.get(f.get('skill'))
    if not skill or f.get('skill', 99) > 12 or not f.get('damage'):          # (melee weapons: a bow / gun / throwing item has more wsdist needs)
        return None
    e = {'Name': long_name(en), 'Name2': long_name(en), 'Type': 'Weapon', 'Skill Type': skill, 'DMG': f['damage'], 'Delay': f.get('delay', 0),
         'Jobs': [j for i, j in enumerate(JOB_BITS) if f.get('jobs', 0) & (1 << (i + 1))], 'GSD from game data': True}
    if skill == 'Hand-to-Hand':
        # (2026-12-30: items.lua counts bare hands in - DMG +3, Delay +240 - and wsdist adds them itself: Pitre Fists, "DMG:+191 Delay:+121",
        # was judged with a delay of 361 on top of the fists' own 480)
        e['DMG'], e['Delay'] = e['DMG'] - 3, e['Delay'] - 240
    for k, v in text_stats(text).items():
        e[k] = e.get(k, 0) + v
    return e


def his_prime(entry, owned_ids, items, index):
    """(the entry of the stage he owns, that stage) of a Prime weapon: the game has one item per stage under one name. wsdist has the last
    two (IV, V); the ones before are read from the game's own text - the unfinished one has no stats, no weapon skill and no Aftermath
    (his PUP's Varga Purnikawa, DMG +181, was judged as the finished one, 2026-12-30). (entry, None): not a Prime weapon, or not his."""
    if not entry or rema.family(entry['Name']) != 'Prime':
        return entry, None
    stage = rema.owned_stage(entry['Name'], owned_ids, items)
    if not stage:
        return entry, None
    if stage >= 4:
        want = 'V' if stage >= 5 else 'IV'
        for e in index.get(entry['Name'].lower(), []):
            if e['Name2'].split()[-1] == want:
                return e, stage
        return entry, stage
    e = game_weapon(entry['Name'], rema.stage_ids(entry['Name'], items)[5 - stage])
    if not e:
        return entry, stage
    return dict(e, Name=entry['Name'], Name2=f"{entry['Name']} {'(unfinished)' if stage == 2 else '(first 119)'}"), stage


def gun_entry(g, items, index):
    """The wsdist entry of a bow or gun a set names ({'name', 'augments'}), or None. One wsdist doesn't list (Anarchy +2, held for its TP Bonus)
    is read from the game's own data plus its augments."""
    if not g:
        return None
    augs = g.get('augments') or _bag_augs(g['name'], items)
    ents = entries_for(g['name'], items, index)
    if ents:
        return pick_variant(ents, augs)
    rec = _game_items().get((g['name'] or '').lower())
    f = rec[1] if rec else {}
    if f.get('skill') not in (25, 26) or f.get('range_type') not in ('Gun', 'Bow', 'Crossbow') or not f.get('damage'):
        return None
    e = {'Name': long_name(rec[0]), 'Name2': long_name(rec[0]), 'Type': f['range_type'], 'Skill Type': SKILL_NAMES[f['skill']], 'DMG': f['damage'],
         'Delay': f.get('delay', 0), 'Jobs': [j for i, j in enumerate(JOB_BITS) if f.get('jobs', 0) & (1 << (i + 1))], 'GSD from game data': True}
    for part in (text_stats(rec[2]), augment_stats(augs)):
        for k, v in part.items():
            e[k] = e.get(k, 0) + v
    return e


# armour slots (items.lua slot bits): head to feet, neck, waist, ears, rings, back - not sub / range / ammo (a shield, grip, instrument or
# ammo has wsdist rules of its own: its "Type")
_ARMOR_BITS = (4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)


def _has_augs(name, items):
    """Steward saw augments on his copy (an augmented piece is worth reading; plain old armour wsdist doesn't list isn't - it only slowed
    every build down, 4 times over)."""
    import checks
    for it in items.find(name):
        if it['en'].lower() == (name or '').lower() and any(any(not str(x).lower().startswith(('rank:', 'path:')) for x in (c or ()))
                                                           for c in (checks.LAST_AUGS.get(it['id']) or ())):
            return True
    return False


def _modern(name):
    """Item level 119 gear (2026-11-29, his request "add all the gear from the past 2 years": Perfection Plate and the like were "your
    pick - wsdist doesn't know it"). Everything new is iL119, so the game's own text - updated by Windower with each patch - covers new
    gear before wsdist lists it. Old lower-level armour stays out (it only slowed the builds down)."""
    rec = _game_items().get((name or '').lower())
    if not rec:
        return False
    return (rec[1].get('item_level') or 0) >= 119 or (rec[1].get('level') or 0) >= 75 and bool(_NUKE_OLD.search(rec[2]))


# older pieces nothing newer replaces for one element's spells or a burst (Chimera Hairpin, Weatherspoon Ring, Kaikias' Cape): read like iL119 (2026-12-29)
_NUKE_OLD = re.compile(r'(?:Fire|Ice|Wind|Earth|Lightning|Water|Light|Dark) [Ee]lemental\s+"Magic Atk\. Bonus"|[Mm]agic burst (?:damage|dmg\.) ?\+')

def game_armor(name):
    """A wsdist entry for armour wsdist doesn't list (Merlinic, Chironic, Telchine, older pieces), from the game's own data: the jobs and
    the stats in its text. Missing like game_weapon: what the text says only sometimes (latents, set bonuses, Pet:)."""
    rec = _game_items().get((name or '').lower())
    if not rec:
        return None
    en, f, text = rec
    if f.get('damage') or f.get('skill') or not any(f.get('slots', 0) & (1 << b) for b in _ARMOR_BITS) or f.get('slots', 0) & 0b1111:
        return None
    e = {'Name': long_name(en), 'Name2': long_name(en), 'Jobs': [j for i, j in enumerate(JOB_BITS) if f.get('jobs', 0) & (1 << (i + 1))], 'GSD from game data': True}
    for k, v in text_stats(text).items():
        e[k] = e.get(k, 0) + v
    item_fixes.own(e)
    if blocks_of(name):
        # (Onca Suit: no leg gear with it - wsdist's check, updater.FIXES. A number - head 1, hands 2, legs 4, feet 8 - since wsdist adds up
        # every value of a piece as a stat)
        e['GSD blocks'] = sum(1 << BLOCK_ORDER.index(b) for b in blocks_of(name))
    return e


BLOCK_ORDER = ('head', 'hands', 'legs', 'feet')


def covers(e):
    """The wsdist slots a wsdist entry covers (its 'GSD blocks' number)."""
    n = int((e or {}).get('GSD blocks') or 0)
    return [s for i, s in enumerate(BLOCK_ORDER) if n & (1 << i)]


_COVERS = {}


def entry_covers(e):
    """The wsdist slots a wsdist entry leaves no room for: its 'GSD blocks' number, else its name's game text (wsdist's own cloaks)."""
    got = covers(e)
    if got:
        return got
    name = (e or {}).get('Name') or ''
    if not name or name == 'Empty':
        return []
    if name not in _COVERS:
        _COVERS[name] = [b for b in blocks_of(name) or blocks_of((e or {}).get('Name2') or '')]
    return _COVERS[name]


def uncover(gearset, empty):
    """The set as the game wears it (his report 2026-12-03: "there are still instances that say onca suit is being used and not blocking out
    the other gear slots"): a slot another worn piece covers is empty, so nothing is counted twice - every score (weapon skill, TP, nukes, the
    upgrade paths that drop one piece into a set) goes through here. The covering piece stays, as in game."""
    gone = {b for s, e in (gearset or {}).items() for b in entry_covers(e) if b != s}
    if not any((gearset.get(b) or {}).get('Name', 'Empty') != 'Empty' for b in gone):
        return gearset
    g = dict(gearset)
    for b in gone:
        if b in g:
            g[b] = empty
    return g


def blocks_of(name):
    """The slots an item leaves no room for, from its game text ("Cannot equip leggear": Onca Suit, his report 2026-12-03; a cloak's headgear)."""
    import healing
    rec = _game_items().get((name or '').lower())
    return healing.blocked_slots(rec[2]) if rec else ()


def game_shield(name):
    """A wsdist entry for a shield wsdist doesn't list (Genbu's Shield: Evasion+10, Physical damage taken -10 %), from the game's own data
    (a sub-slot item with a shield size; a grip has none)."""
    rec = _game_items().get((name or '').lower())
    if not rec:
        return None
    en, f, text = rec
    if f.get('damage') or f.get('skill') or f.get('slots') != 2 or not f.get('shield_size'):
        return None
    e = {'Name': long_name(en), 'Name2': long_name(en), 'Type': 'Shield', 'Skill Type': 'Shield', 'Jobs': [j for i, j in enumerate(JOB_BITS) if f.get('jobs', 0) & (1 << (i + 1))],
         'GSD from game data': True}
    for k, v in text_stats(text).items():
        e[k] = e.get(k, 0) + v
    return e


# jobs whose sets' own armour / shields wsdist doesn't list are read from the game's data (2026-11-28, a melee Bard: Bard's Charm with only
# 'Path: A', plain Chirich Ring, Kentarch Belt, Genbu's Shield were counted as empty slots and locked). Other jobs: as before.
SET_GAME_DATA_JOBS = ('BRD',)


def set_entries(name, items, index, job=None):
    """entries_for for an item a set names: for SET_GAME_DATA_JOBS also armour without augments and shields from the game's data."""
    out = entries_for(name, items, index)
    if out or (job or '').upper() not in SET_GAME_DATA_JOBS:
        return out
    key = (name or '').lower()
    if key not in _SET_GAME:                   # (its own cache: index is shared with the other jobs' files)
        e = game_armor(name) or game_shield(name)
        _SET_GAME[key] = [e] if e else None
    return _SET_GAME[key]


_SET_GAME = {}


_TPB = None


def builtin_tp_bonus(name, items):
    """True when the TP Bonus is in the item's own text (Aeonic weapons, Lycurgos): BG Wiki's TP Bonus page - only a TP Bonus *augment* counts
    from the off hand ("Equipping Aeneas in the offhand will not grant TP Bonus"; Sequence's page says the same). Thibron, Centovente, Ukaldi,
    Fernagu, Hitaki have theirs as an augment: their text has none, and they work in the off hand. Checked 2026-11-21."""
    global _TPB
    if _TPB is None:
        _TPB = set()
        try:
            text = open(os.path.join(paths.WINDOWER or '', 'res', 'item_descriptions.lua'), encoding='utf-8', errors='replace').read()
            for m in re.finditer(r'\[(\d+)\]\s*=\s*\{id=\d+,en="([^\n]*?)",ja=', text):
                if 'tp bonus' in m.group(2).lower():
                    _TPB.add(int(m.group(1)))
        except OSError:
            pass
    return any(it['id'] in _TPB for it in items.find(name) if it['en'].lower() == (name or '').lower())


def off_hand(entry, items):
    """The wsdist entry as it works in the sub slot: a built-in TP Bonus doesn't count there (wsdist counts it anyway)."""
    if entry and entry.get('TP Bonus') and builtin_tp_bonus(entry['Name'], items):
        entry = dict(entry, **{'TP Bonus': 0})
    return entry


class _WhatIf(list):
    """_copies' ['Rank: 0'] when nothing says what rank that copy has: wsdist's R0 when it lists one, as before, but never built under
    wsdist's ranks (_below_rank). An item that isn't in his inventory or wardrobes (a "What next?" or every-item pick, or gear he keeps in
    the Mog Safe - Steward's augments read here cover only the inventory and wardrobes; 2026-12-19: Mirage Stole +2 as a what-if was judged
    at rank 0 and never picked), or a saved file that doesn't mark the ranks it couldn't read (an older Steward, an xigear import:
    checks.LAST_RAW_AWARE - a maxed Gazu Bracelets +1 was judged at rank 0 there, 2026-12-19)."""


def _copies(iid):
    """The augments of each copy of an owned item Steward saw ([None] when it saw none). A ranked (Odyssey ...) piece without any, when the
    saved bags have ranks (Steward 1.2.1+), is rank 0: ['Rank: 0'] - a _WhatIf (never under wsdist's ranks) unless the file marks the ranks
    it couldn't read (Steward 1.2.3+) and the piece is in his inventory or wardrobes."""
    import checks
    got = checks.LAST_AUGS.get(iid)
    if got:
        return got
    if iid in getattr(checks, 'LAST_UNREAD', ()):     # (Steward 1.2.3: item data nothing could read - its rank isn't known, so not counted as 0)
        return [None]
    if getattr(checks, 'LAST_RANKED', False):
        counts = getattr(checks, 'LAST_COUNTS', None) or {}      # (none: no saved bags to tell - his, as before)
        sure = getattr(checks, 'LAST_RAW_AWARE', False) and (not counts or iid in counts)
        return [['Rank: 0'] if sure else _WhatIf(['Rank: 0'])]
    return [None]


def _bag_augs(name, items):
    """The augments Steward saw on his copy of an item (checks.LAST_AUGS), for a set that names none."""
    import checks
    same = [it for it in items.find(name) if it['en'].lower() == (name or '').lower()]
    for it in same:                       # (two items share a name - Tizona has two ids: the one he owns has the augments)
        got = checks.LAST_AUGS.get(it['id'])
        if got:
            return got[0]
    return _copies(same[0]['id'])[0] if same else None


def _can_use(job, e):
    """This job can hold the weapon (wsdist's own job list: Sakpata's Sword is RDM / PLD / BLU only, never a Bard's off hand)."""
    return not e or e.get('Type') != 'Weapon' or not e.get('Jobs') or (job or '').lower() in e['Jobs']


# Weapon skills only some main jobs learn, and the weapons that give it to any job holding them in the main hand (BG Wiki, read
# 2026-11-21 / 2026-11-28). ws_all.JOB_ONLY is this table. Savage Blade: a Bard (THF, BST, RNG, NIN, DRG too) only with Naegling or Kaja Sword.
WS_LEARNED = {'Swift Blade': (('PLD', 'RUN'), ('Hepatizon Sapara', 'Hepatizon Sapara +1')),
              'Black Halo': (('PLD', 'WHM', 'GEO', 'WAR', 'BLU', 'MNK', 'BLM', 'SMN'), ('Kaja Rod', 'Maxentius')),
              'Savage Blade': (('WAR', 'RDM', 'PLD', 'DRK', 'SAM', 'BLU', 'COR', 'RUN'), ('Naegling', 'Kaja Sword')),
              # (no job learns these, 2026-12-30: "Equipment Modifying Ability: Dragon Fangs - Weapon skill access"; wsdist's restricted_ws agrees)
              'Dragon Blow': ((), ('Dragon Fangs',)), 'Fast Blade II': ((), ('Onion Sword III',))}


def ws_weapons_only(job, ws):
    """The weapons that let this job use the weapon skill, when the job can't learn it (BRD + Savage Blade: Naegling, Kaja Sword); None
    when any weapon of the kind will do."""
    lim = WS_LEARNED.get(ws)
    return lim[1] if lim and (job or '').upper() not in lim[0] else None


AMMO_OF = {'Gun': 'Bullet', 'Bow': 'Arrow', 'Crossbow': 'Bolt'}
PRICEY_AMMO = ('Hauksbok Bullet', 'Hauksbok Arrow', 'Animikii Bullet')     # (hard to get: never picked by the Doctor for a shot)


def _plan_shooter(job, sub, skill, set_gear, current, locked, weapon_sets, owned_ids, items, index, notes):
    """The weapons for a bow / gun weapon skill, into current: the bow or gun in the range slot (the set's own, the weapon set's, else his
    strongest), ammo that fits it, and what he holds with it (that weapon set's main and off hand). Without a bow / gun he can use nothing
    is left in the main hand either: the callers then say he has no weapon for it."""
    def entry(g):
        se = g and set_entries(g['name'], items, index, job)
        e = se and pick_variant(se, g.get('augments') or _bag_augs(g['name'], items))
        return e if e and _can_use(job, e) else None

    def part(gear, *keys):
        return next((g for k, g in gear.items() if k.lower() in keys), None)

    held = current.get('main')
    if held and held.get('Skill Type') in ('Archery', 'Marksmanship'):     # (picked as "the weapon": it goes where it is worn)
        current['ranged'] = current.pop('main')
        locked.discard('ranged')
    if (current.get('ranged') or {}).get('Skill Type') != skill:
        current.pop('ranged', None)
        for wname, wg in weapon_sets:
            e = gun_entry(part(wg, 'range', 'ranged'), items, index)
            if e and job.lower() in e['Jobs'] and e.get('Skill Type') == skill:
                current['ranged'] = e
                notes.append(f"weapon from {wname}: {e['Name']}")
                break
    if 'ranged' not in current:
        best = None
        for iid in owned_ids:
            it = items.by_id.get(iid)
            ents = it and entries_for(it['en'], items, index)
            e = ents and pick_variant(ents, _copies(iid)[0])
            if e and e.get('Skill Type') == skill and job.lower() in e.get('Jobs', ()) and e.get('Type') in AMMO_OF:
                if best is None or _handy(e) > _handy(best):
                    best = e
        if best:
            current['ranged'] = best
            notes.append(f"no weapon set: tested with your {best['Name']}")
    if 'ranged' not in current:
        current.pop('main', None)
        current.pop('sub', None)
        return
    if 'main' not in current:
        # what he holds with it: the weapon set with this gun first, then any other
        same = [w for w in weapon_sets if (gun_entry(part(w[1], 'range', 'ranged'), items, index) or {}).get('Name') == current['ranged']['Name']]
        for wname, wg in same + [w for w in weapon_sets if w not in same]:
            m = entry(part(wg, 'main'))
            if m and m.get('Skill Type') not in ('Archery', 'Marksmanship'):
                current['main'] = m
                sb = entry(part(wg, 'sub'))
                if sb and 'sub' not in current:
                    current['sub'] = sb
                notes.append(f"in your hands: {m['Name']}" + (f" / {sb['Name']}" if sb else '') + f' ({wname})')
                break
    if 'main' not in current:
        best = None
        for iid in owned_ids:
            it = items.by_id.get(iid)
            ents = it and entries_for(it['en'], items, index)
            e = ents and pick_variant(ents, _copies(iid)[0])
            if e and e.get('Type') == 'Weapon' and _can_use(job, e) and e.get('Skill Type') in ('Dagger', 'Sword', 'Axe', 'Club', 'Katana'):
                if best is None or _handy(e) > _handy(best):
                    best = e
        if best:
            current['main'] = best
            notes.append(f"in your hands: {best['Name']} (your strongest: no weapon set names one)")
    if current.get('sub') and current.get('main') and not hands_ok(job, sub, current):
        notes.append(f"off hand {current.pop('sub')['Name']} left out: {job}/{sub} can't hold it with {current['main']['Name']}")
    kind = AMMO_OF.get(current['ranged'].get('Type'))
    if kind and (current.get('ammo') or {}).get('Type') != kind:
        named = part(set_gear, 'ammo')
        best = None
        for iid in owned_ids:
            it = items.by_id.get(iid)
            ents = it and entries_for(it['en'], items, index)
            e = ents and pick_variant(ents, _copies(iid)[0])
            if e and e.get('Type') == kind and e['Name'] not in PRICEY_AMMO and job.lower() in e.get('Jobs', ()):
                if best is None or _handy(e) > _handy(best):
                    best = e
        if best:
            current['ammo'] = best
            notes.append(f"ammo: {best['Name']} (" + (f"{named['name']} doesn't fit a {current['ranged']['Type'].lower()}" if named else 'the set names none') + ')')


def _handy(e):
    """For "his strongest weapon of that kind": one in his bags before one that is put away (checks.USE_STORED), then DMG, then name."""
    return (not (checks.USE_STORED and checks.stored_only(e['Name'], AUGMENTED.get(e.get('Name2')))), e.get('DMG', 0), e['Name'])


def _gun_for_ammo(job, current, locked, weapon_sets, owned_ids, items, index, notes):
    """A set with a bullet / arrow / bolt and no gun or bow (a Corsair's Savage Blade set: his weapon set holds the gun). wsdist calls a bullet
    without a gun impossible and its search then finds nothing better at all (2026-12-27): the gun he holds goes in - the weapon set with
    this main hand first, then any that fits, then his strongest."""
    kind = (current.get('ammo') or {}).get('Type')
    if kind not in AMMO_OF.values() or 'ranged' in current or 'ranged' in locked:
        return
    main = (current.get('main') or {}).get('Name', '').lower()
    first = sorted(weapon_sets, key=lambda w: next((g['name'].lower() for k, g in w[1].items() if k.lower() == 'main'), '') != main)
    for wname, wg in first:
        g = next((g for k, g in wg.items() if k.lower() in ('range', 'ranged')), None)
        e = gun_entry(g, items, index)
        if e and AMMO_OF.get(e.get('Type')) == kind and job.lower() in e['Jobs']:
            current['ranged'] = e
            notes.append(f"{e['Type'].lower()} in your hands: {e['Name']} ({wname})")
            return
    best = None
    for iid in owned_ids:
        it = items.by_id.get(iid)
        ents = it and entries_for(it['en'], items, index)
        e = ents and pick_variant(ents, _copies(iid)[0])
        if e and AMMO_OF.get(e.get('Type')) == kind and job.lower() in e.get('Jobs', ()):
            if best is None or _handy(e) > _handy(best):
                best = e
    if best:
        current['ranged'] = best
        notes.append(f"{best['Type'].lower()} in your hands: {best['Name']} (no weapon set names one)")
    else:
        gun = next(k for k, v in AMMO_OF.items() if v == kind).lower()       # (the set's ammo stays: test_job_rules)
        notes.append(f"no {gun} found for {current['ammo']['Name']}: name yours in a weapon set (sets.weapons...), better gear can't be looked for without it")


def plan_ws(job, sub, ws, set_gear, weapon_sets, owned_ids, items, index, bag_where=None, file_range=False, keep_range=None, off=None):
    """Everything for one weapon skill set: the options per slot (owned, this job, known to wsdist), the current set
    as wsdist sees it, locked slots (the weapon, items wsdist doesn't know). Returns (owned, current, notes).
    keep_range: (where, gear) of the instrument GearSwap leaves on when the set names no range (a Bard's engaged Linos).
    off: [(where, gear)] off hand weapons for a set that names no sub (a /NIN Bard's dual wield off hand): the first that fits - or a
    function (the main hand's entry) -> that list, when the off hand depends on the main (doctor._dw_sources, #2, 2026-12-19)."""
    import checks
    from gs_loader import SLOTS
    notes = []
    current, locked = {}, set()
    for key, g in set_gear.items():
        gs = SLOTS.get(key.lower())
        slot = SLOT_MAP.get(gs)
        if not slot or g['name'].lower() in ('empty', 'none', ''):
            continue
        ents = set_entries(g['name'], items, index, job)
        if ents:
            current[slot] = pick_variant(ents, g.get('augments') or _bag_augs(g['name'], items))
            if slot in ('main', 'sub') and not _can_use(job, current[slot]):
                current.pop(slot)
                notes.append(f"{g['name']} ({gs}): {job} can't use it, so it's left out")
        elif owned_ids and slot not in ('main', 'sub', 'ranged') and items.find(g['name']) \
                and not any(it['id'] in owned_ids for it in items.find(g['name'])):
            notes.append(f"{g['name']} ({gs}) isn't in your inventory or wardrobes: not counted")
        else:
            locked.add(slot)
            notes.append(f"{g['name']} ({gs}) isn't in wsdist: kept as it is")
    read = sorted({e['Name'] for e in current.values() if e.get('GSD from game data')})
    if read:
        # (2026-11-29: gear wsdist doesn't list yet is read from the game's own text - its set bonus / latent lines aren't counted)
        notes.append(f"read from the game's item text (wsdist doesn't list it yet; set bonuses and latent effects not counted): {', '.join(read[:6])}")
    low = rank_words(current.values())
    if low:
        notes.append(low)                                # (IN6, 2026-12-18: a piece under every rank wsdist lists was judged at wsdist's rank)
    # the weapon: the set's own, else the first weapon set with the right kind of weapon for this weapon skill
    skill = ws_skill(ws) if ws else None                 # (a TP set: any weapon from the weapon sets)
    only = ws_weapons_only(job, ws) if ws else None      # (Savage Blade on a Bard: Naegling or Kaja Sword only)
    shoots = skill in ('Archery', 'Marksmanship')
    if shoots:
        # (2026-12-27: Leaden Salute was judged with Death Penalty in the main hand and no gun, so nothing better was ever found)
        _plan_shooter(job, sub, skill, set_gear, current, locked, weapon_sets, owned_ids, items, index, notes)
    if 'main' not in current and not shoots:
        for wname, wg in weapon_sets:
            main = wg.get('main')
            ents = main and entries_for(main['name'], items, index)
            if ents and (ws is None or pick_variant(ents).get('Skill Type') == skill) and _can_use(job, pick_variant(ents)) \
                    and (not only or pick_variant(ents)['Name'] in only):
                current['main'] = pick_variant(ents, main.get('augments') or _bag_augs(main['name'], items))
                subg = wg.get('sub')
                se = subg and set_entries(subg['name'], items, index, job)
                if se and not _can_use(job, pick_variant(se)):
                    notes.append(f"{subg['name']} (sub): {job} can't use it, so it's left out")
                    se = None
                if se:
                    current['sub'] = pick_variant(se, subg.get('augments') or _bag_augs(subg['name'], items))
                notes.append(f"weapon from {wname}: {main['name']}" + (f" / {subg['name']}" if se else ''))
                break
    if 'main' not in current and skill and not shoots:
        # no set names one: the strongest owned weapon of that kind this job can use (DMG, then name)
        best = None
        for iid in owned_ids:
            it = items.by_id.get(iid)
            ents = it and entries_for(it['en'], items, index)
            if not ents:
                continue
            e = pick_variant(ents, _copies(iid)[0])
            if only and e['Name'] not in only:
                continue
            if e.get('Skill Type') == skill and job.lower() in e['Jobs'] and e.get('Type') == 'Weapon':
                if best is None or _handy(e) > _handy(best):
                    best = e
        if best:
            current['main'] = best
            notes.append(f"no weapon set: tested with your {best['Name']}")
    # a Prime weapon: the game has one item per stage under one name. wsdist has stages IV and V: the one nearest his
    main = current.get('main')
    if main:
        current['main'], stage = his_prime(main, owned_ids, items, index)
        if stage and stage < 4:
            notes.append(f"{main['Name']}: yours is {'the unfinished one' if stage == 2 else 'the first 119 one'}, judged by its own item text (no Aftermath)")
    if off and 'sub' not in current and 'sub' not in locked and current.get('main') \
            and current['main'].get('Skill Type') not in TWO_HANDED + ('Hand-to-Hand',):
        # the set names no off hand: the one the file dual wields with, so a /NIN Bard's Savage Blade isn't judged single wield (with
        # Fencer's TP Bonus she doesn't have while holding a knife). off: [(where, gear)], the first weapon that fits is used: never the
        # main hand's own (one of each Rare weapon) or a two-handed one
        for where, g in (off(current['main']) if callable(off) else off):
            se = entries_for(g['name'], items, index)
            e = se and pick_variant(se)
            if e and e.get('Type') == 'Weapon' and e['Name'] != current['main']['Name'] and _can_use(job, e) \
                    and e.get('Skill Type') not in TWO_HANDED + ('Hand-to-Hand',):
                current['sub'] = pick_variant(se, g.get('augments') or _bag_augs(g['name'], items))
                notes.append(f"off hand: {g['name']} ({where})")
                break
    if keep_range and not shoots and 'ranged' not in current and 'ranged' not in locked:
        # the set names no range: GearSwap leaves the engaged instrument on, so it's judged with it (never range="empty": that costs TP)
        where, g = keep_range
        re_ = entries_for(g['name'], items, index)
        if re_:
            current['ranged'] = pick_variant(re_, g.get('augments') or _bag_augs(g['name'], items))
            notes.append(f"range: {g['name']} from {where} (GearSwap leaves it on)")
    _gun_for_ammo(job, current, locked, weapon_sets, owned_ids, items, index, notes)
    if 'sub' in current:
        current['sub'] = off_hand(current['sub'], items)
    locked |= {'main', 'sub', 'ranged'}                     # weapons are GearSwap's weapon sets' business
    if job_rules.lock_ammo(job, set_gear, file_range):      # (ammo that isn't a bullet takes a COR's gun off: wsdist can't see a gun his sets don't name)
        locked.add('ammo')
    if shoots:                                              # (the bullet is a choice about cost too: his set's stays)
        locked.add('ammo')
    owned = {}
    for iid in owned_ids:
        it = items.by_id.get(iid)
        if not it:
            continue
        ents = entries_for(it['en'], items, index)
        if not ents:
            continue
        seen = set()
        for augs in _copies(iid):                          # (two Herculean Boots, augmented differently: both are choices)
            e = pick_variant(ents, augs)
            if job.lower() not in e['Jobs'] or e['Name2'] in seen:
                continue
            seen.add(e['Name2'])
            for slot in SLOT_MAP.values():
                if slot in locked:
                    continue
                bits = checks.SLOT_BITS.get(GS_SLOT[slot])
                if bits and any(it['slots'] & (1 << b) for b in bits):
                    owned.setdefault(slot, []).append(e)
    named = {SLOT_MAP.get(SLOTS.get(k.lower())): g['name'] for k, g in set_gear.items()}
    # armour the set names that isn't in his inventory or wardrobes: GearSwap can't wear it, so it neither counts now nor stays in the new set
    # (2026-12-29: a set of borrowed names was judged as if he wore them, and nothing he owns ever beat them)
    if owned_ids:
        away = [slot for slot, e in current.items() if slot not in ('main', 'sub', 'ranged')
                and not any(it['id'] in owned_ids for it in items.find(e['Name']))]
        if away:
            notes.append(f"not in your inventory or wardrobes, so not counted: {', '.join(sorted({named.get(s, current[s]['Name']) for s in away}))}")
            for slot in away:
                current.pop(slot)
                if slot in locked:                      # (ammo that is kept as the set has it: nothing to keep)
                    owned[slot] = []
    for slot in locked:
        owned[slot] = [current[slot]] if slot in current else []
    return owned, current, notes, skill
