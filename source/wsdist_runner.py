"""
GearSwap Doctor: wsdist (Kastra's FFXI damage simulator, merged copy in ./wsdist) run without its window.

best_ws_set(job, sub, ws, owned_names, current) -> the best set wsdist finds for that weapon skill using only gear the
character owns, plus the average damage of that set and of the current one. wsdist knows gear by name (and some by
augment path: "Nyame Helm R25 B"); owned items are matched by name, and for an item with several augment paths the
one marked in wsdist as the usual one is assumed (the report says so).
"""
import contextlib
import checks  # noqa: E402
import io
import os
import re
import sys
import threading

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
            for stat, v in gsd_gear.set_bonus_stats(self.gearset).items():
                self.stats[stat] = self.stats.get(stat, 0) + v
        except Exception:                                 # (a set bonus never stops a build)
            pass
    cls.add_gear_stats = add_gear_stats
    cls._gsd_sets = True


OVERALL_DPS = 'Overall DPS'


def _add_overall_dps(mods):
    """One more way for wsdist to judge a TP set: damage per second with the weapon skills in it. Its own "Time to WS" can't see
    an Aftermath that only adds damage, and its "DPS" leaves out TP ("you really need to include TP and WS phases together",
    its code says). Auto-attacks per second + the weapon skill's damage (abilities['GSD WS damage']) every time it's ready."""
    act = mods['actions']
    plain = act.average_attack_round
    plain_ws = act.average_ws

    def average_attack_round(player, enemy, starting_tp, ws_threshold, input_metric, *a, **k):
        low = _below_accuracy(player)                                # (never the best set: see KEEP_ACC)
        if low:
            return (1 / low, [0, 0, 1, -1], 0) if input_metric == 'Time to WS' else (low, [0, 0, 1, 1], 0)
        if input_metric != OVERALL_DPS:
            return plain(player, enemy, starting_tp, ws_threshold, input_metric, *a, **k)
        to_ws, out, magic = plain(player, enemy, starting_tp, ws_threshold, 'Time to WS', *a, **k)
        dps = out[0] / max(out[2], 0.001) + player.abilities.get('GSD WS damage', 0) / max(to_ws, 0.001)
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
        _GIDX = out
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
        extra = augment_stats(augments)
        if extra:
            e = dict(e)
            for k, v in extra.items():
                e[k] = e.get(k, 0) + v
            own = [a for a in augments if not str(a).lower().startswith(('rank:', 'path:'))]
            e['Name2'] = f"{e['Name']} ({', '.join(own[:3])}{', ...' if len(own) > 3 else ''})"
            AUGMENTED[e['Name2']] = own              # (not in the entry: wsdist adds up every stat in it)
    return e


# {Name2 of an augmented copy: its augment lines} - doctor.gs_item writes that copy by them
AUGMENTED = {}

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
        a = str(a)
        if a.lower().startswith(('pet:', 'path:', 'rank:', 'avatar:', 'wyvern:', 'automaton:')):
            continue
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
    # (an "(night)" / "(day)" entry is the same item with time-of-day stats: use the one that always applies)
    allday = [e for e in entries if 'night' not in e['Name2'].lower()] or entries
    return sorted(allday, key=lambda e: e['Name2'])[-1]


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
    return enemy


# ---- buffs: what the party gives while a set is judged. A choice ('none' / 'solo' / 'party' / 'custom') -> a plain list
# of what's up (BUFF_PRESETS, or his own ticks, saved in the settings) -> wsdist's own numbers (buff_stats, the same sums
# as gui_main.aggregate_buffs, from wsdist's buffs.py and gear.all_food).
BUFF_CHOICES = {'none': 'None', 'solo': 'Solo (food + trusts)', 'party': 'Typical party', 'custom': 'Custom'}
BUFF_TEXT = {'none': 'no buffs', 'solo': 'solo buffs (food + trusts)', 'party': 'typical party buffs', 'custom': 'custom buffs'}
BUFF_PRESETS = {
    'none': {},
    # Haste II from Koru-Moru, two Marches from Joachim + Ulmia (trusts have no Songs+ gear)
    'solo': {'food': 'Grape Daifuku', 'haste': 'Haste II', 'songs': ['Victory March', 'Advancing March'], 'song_bonus': 0},
    # a WHM / RDM, a BRD and a COR, with wsdist's usual gear bonuses; a middling roll, not a lucky one
    'party': {'food': 'Grape Daifuku', 'haste': 'Haste II', 'dia': 'Dia II',
              'songs': ['Honor March', 'Victory March', 'Minuet V', 'Blade Madrigal'], 'song_bonus': 7,
              'rolls': {'Chaos': 'VII', 'Samurai': 'VII'}, 'roll_bonus': 7, 'job_bonus': True},
}
BUFF_LIMITS = {'songs': 5, 'rolls': 4, 'bubbles': 3}        # (as many as wsdist's window has places for)
# Aftermath: 'auto' = what each Ultimate Weapon is normally kept at (rema.py)
AM_CHOICES = {'auto': 'Automatic (each weapon)', '0': 'Off', '1': 'Lv.1', '2': 'Lv.2', '3': 'Lv.3'}
AM_TEXT = {'auto': 'Aftermath for each weapon', '0': 'no Aftermath', '1': 'Aftermath Lv.1', '2': 'Aftermath Lv.2', '3': 'Aftermath Lv.3'}
# From someone else's Ultimate Weapon, within 10' (BG Wiki): each kind once, Ergon's is Mythic's
AFTERGLOW = {'Relic': {'Accuracy': 15, 'Ranged Accuracy': 15}, 'Empyrean': {'Crit Rate': 5},
             'Mythic': {'Attack': 15, 'Ranged Attack': 15}}
BUBBLE_SLOTS = ('Indi-', 'Geo-', 'Entrust-')
ROLL_NUMBERS = ('I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI')


def buff_spec(choice, custom=None, aftermath=None):
    """What's up for a choice: a copy of the preset, or his own ticks for 'custom'. aftermath: 'auto' or a level ('0'-'3')."""
    spec = dict(custom or {}) if choice == 'custom' else dict(BUFF_PRESETS.get(choice) or {})
    if aftermath is not None:
        spec['aftermath'] = aftermath
    return spec


def buff_text(choice):
    """For the status line: 'typical party buffs'."""
    return BUFF_TEXT.get(choice, 'no buffs')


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
    """The weapon skill's damage for Overall DPS: the one he gave (his weapon skill set), else the weapon's own linked one
    with this set on."""
    if ws_damage is not None:
        return ws_damage
    ws = rema.linked_ws(player.gearset['main'].get('Name'))
    if ws and ws in ws_list():
        try:
            return act.average_ws(player, enemy, ws, ws_tp, 'melee', 'Damage dealt')[1][0]
        except Exception:
            pass
    return 0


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
    dt_asked = True


def dt_requirement(target):
    """His numbers for a set ({'dt': 30, 'pdt': 50, 'mdt': 0, 'meva': 550}, as "% less damage" / gear Magic Evasion) -> wsdist's
    (PDT, MDT) requirement (-50, -30): DT counts for both physical and magic; .meva the Magic Evasion floor. None when nothing is asked."""
    if not target:
        return None
    dt, p, m = (abs(float(target.get(k) or 0)) for k in ('dt', 'pdt', 'mdt'))
    meva = max(0, int(target.get('meva') or 0))
    keep = {KEEP_WORDS[k]: int(target.get(k) or 0) for k in KEEP_WORDS if int(target.get(k) or 0) > 0}
    if not (dt or p or m or meva or keep):
        return None
    r = Req((-min(50.0, max(dt, p)), -min(50.0, max(dt, m))))
    r.meva = meva
    r.keep = keep
    r.dt_asked = bool(dt or p or m)
    return r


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
    abilities, level = _rema_setup(stats, aftermath, start, info, job, sub, buffs)
    metric = _tp_metric(metric, start, level, info)
    m = TP_METRICS.get(metric, 'Time to WS')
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
            req_p, req_m = dreq if dreq else ((min(0, pdt), min(0, mdt)) if keep else (0, 0))
            first = start
            if req:
                first, reach = dt_start(cp, job, sub, ml, start, check, dreq or _with_meva((req_p, req_m), req), abilities, stats)
                if dreq:
                    req_p, req_m = reach
            first = keep_start(first, check, req)
            _keep_meva(cp, job, sub, ml, player0, first, stats, abilities, req, info)
            _keep_accuracy(cp, job, sub, ml, player0, first, stats, abilities, buffs, info)
            try:
                best, _ = ws_mod.build_set(job.lower(), sub.lower(), ml, stats, abilities, enemy, 'None', 'None', 'attack round', ws_tp,
                                           check, dict(first), req_p, req_m, m, False, 0)
            except UnboundLocalError:                                  # (every slot has one choice: wsdist tests nothing, and trips over that)
                best = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(first), buffs=stats, abilities=abilities)
            after = act.average_attack_round(best, enemy, 0, ws_tp, m)
            best, after = _keep_tied(cp, act, job, sub, ml, stats, abilities, enemy, ws_tp, m, metric, start, best, after, req_p, req_m)
            dt_best = dt_of(best)
            if info is not None and info.get('meva'):
                info['meva']['best'] = meva_of(best)
            for k_, d_ in ((info or {}).get('keep') or {}).items():
                d_['best'] = kept_stat(best, k_)
            if metric == 'dps' and info is not None:
                info['time'] = (act.average_attack_round(player0, enemy, 0, ws_tp, 'Time to WS')[0],
                                act.average_attack_round(best, enemy, 0, ws_tp, 'Time to WS')[0])
    finally:
        os.chdir(cwd)
    best_tp_set.kept_dt = ((req_p, req_m) if keep else (0, 0)) if not _dt_part(req) else req
    if info is not None:
        info.update({'now': (pdt, mdt), 'best': dt_best, 'asked': req, 'kept': not req})
    return best.gearset, _tp_value(after, metric), _tp_value(now, metric)


def _keep_tied(cp, act, job, sub, ml, stats, abilities, enemy, ws_tp, m, metric, start, best, after, req_p, req_m):
    """A slot wsdist changed for nothing goes back to what the set had (2026-11-28: a delay-capped Bard TP set judged by time swapped
    Sanctity Necklace for Quanpur Necklace, Magic Attack only - the neck was a tie, and an item that does nothing was shown as a change).
    Each changed slot is put back in turn; it stays back when the set is no worse at what it's judged by and keeps the damage taken asked."""
    higher = metric != 'time'
    val = _tp_value(after, metric)
    for slot in SLOT_MAP.values():
        old, new = start.get(slot), best.gearset.get(slot)
        if not old or not new or old.get('Name2') == new.get('Name2') or old.get('Name') == 'Empty':
            continue                                   # (an empty slot is never put back: the set would lose what's in it - 2026-11-29)
        trial = dict(best.gearset)
        trial[slot] = old
        try:
            p = cp.create_player(job.lower(), sub.lower(), ml, gearset=trial, buffs=stats, abilities=abilities)
            out = act.average_attack_round(p, enemy, 0, ws_tp, m)
        except Exception:                                  # (wsdist trips over one odd item: keep its pick)
            continue
        v = _tp_value(out, metric)
        tol = 1e-6 * max(1.0, abs(val))
        pdt, mdt = dt_of(p)
        if (v >= val - tol if higher else v <= val + tol) and pdt <= req_p + 1e-9 and mdt <= req_m + 1e-9 and meva_of(p) >= (abilities.get(KEEP_MEVA) or 0)                 and keeps_ok(p):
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
    cwd = os.getcwd()
    os.chdir(WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            player0 = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
            now = act.average_ws(player0, enemy, ws, tp, 'melee', 'Damage dealt')
            if info is not None:
                info['now'] = dt_of(player0)
    finally:
        os.chdir(cwd)
    return now[1][0]


def best_ws_set(job, sub, ws, owned, current, tp=1500, enemy_name='Apex Toad', ml=None, req=None, info=None, buffs=None):
    """owned: {wsdist slot: [entries]}; current: {wsdist slot: entry}. Returns (best {slot: entry}, best damage,
    current damage) or raises. req: (PDT, MDT) the new set must reach (dt_requirement), None = no damage taken asked.
    info (a dict) gets the damage taken: now / best / asked. buffs: what's up (buff_spec), none when left out."""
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
    abilities, level = _rema_setup(stats, aftermath, start, info, job, sub, buffs)
    cwd = os.getcwd()
    os.chdir(WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            player0 = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
            now = act.average_ws(player0, enemy, ws, tp, 'melee', 'Damage dealt')
            dt_now = dt_of(player0)
            dreq = _dt_part(req)
            rp, rm = dreq if dreq else (0, 0)
            first = start
            if req:
                first, reach = dt_start(cp, job, sub, ml, start, check, dreq or _with_meva((0, 0), req), abilities, stats)
                if dreq:
                    rp, rm = reach
            first = keep_start(first, check, req)
            _keep_meva(cp, job, sub, ml, player0, first, stats, abilities, req, info)
            _keep_accuracy(cp, job, sub, ml, player0, first, stats, abilities, buffs, info)
            try:
                best, _ = ws_mod.build_set(job.lower(), sub.lower(), ml, stats, abilities, enemy, ws, 'None', 'weapon skill', tp,
                                           check, dict(first), rp, rm, 'Damage dealt', False, 0)
            except UnboundLocalError:                                  # (the same)
                best = cp.create_player(job.lower(), sub.lower(), ml, gearset=dict(first), buffs=stats, abilities=abilities)
            after = act.average_ws(best, enemy, ws, tp, 'melee', 'Damage dealt')
            dt_best = dt_of(best)
            if info is not None and info.get('meva'):
                info['meva']['best'] = meva_of(best)
            for k_, d_ in ((info or {}).get('keep') or {}).items():
                d_['best'] = kept_stat(best, k_)
    finally:
        os.chdir(cwd)
    if info is not None:
        info.update({'now': dt_now, 'best': dt_best, 'asked': req})
    return best.gearset, after[1][0], now[1][0]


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
    (r'(?<!Ranged )(?<!Magic )(?<!Skill )(?<!skill )(?<!" )\bAccuracy([+-]\d+)', 'Accuracy'), (r'(?<!Ranged )(?<!Magic )\bAttack([+-]\d+)', 'Attack'),
    (r'Ranged Accuracy([+-]\d+)', 'Ranged Accuracy'), (r'Ranged Attack([+-]\d+)', 'Ranged Attack'),
    (r'Magic Accuracy([+-]\d+)', 'Magic Accuracy'), (r'"Magic Atk\. Bonus"([+-]\d+)', 'Magic Attack'), (r'Magic Damage([+-]\d+)', 'Magic Damage'),
    (r'"Store TP"([+-]\d+)', 'Store TP'), (r'"TP Bonus"([+-]\d+)', 'TP Bonus'), (r'(?<!")\bTP Bonus ?([+-]\d+)', 'TP Bonus'),(r'"Double Attack"([+-]\d+)', 'DA'),
    (r'"Triple Attack"([+-]\d+)', 'TA'), (r'"?Quad(?:ruple|\.)? ?(?:Attack|Atk\.)"? ?([+-]\d+)', 'QA'),(r'"Dual Wield"([+-]\d+)', 'Dual Wield'), (r'"Subtle Blow" ?([+-]\d+)', 'Subtle Blow'),
    (r'Critical hit rate ?([+-]\d+)', 'Crit Rate'), (r'Critical hit damage ?([+-]\d+)', 'Crit Damage'),
    (r'Weapon skill damage ?([+-]\d+)', 'Weapon Skill Damage'), (r'Haste([+-]\d+)', 'Gear Haste'), (r'"Regain"([+-]\d+)', 'Regain'),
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
]
_CUT = re.compile(r'\b(Pet:|Avatar:|Wyvern:|Automaton:|Latent effect|Aftermath|Unity Ranking|Set:|Dynamis|Daytime|Nighttime|In Assault|'
                  r'Reives|Campaign|Besieged|Odyssey|Sortie|Weather|Additional effect|vs\.|Enhances|Occasionally|Converts|Adds|Ignores)', re.I)
_PET = re.compile(r'(Pet|Avatar|Wyvern|Automaton):', re.I)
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
                enl = re.search(r'enl="([^"]*)"', line)
                rec = (m.group(2), f, text.get(int(m.group(1)), ''))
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
    for line in (text or '').split('\n'):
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
    return {k: v for k, v in out.items() if v}


def game_weapon(name):
    """A wsdist entry for a weapon wsdist doesn't list, from the game's own data: DMG, Delay, kind of weapon, the jobs that use it and the
    stats in its text. Missing: anything the text says only sometimes (latents, Aftermath, Pet:) - so it can be a little low, never high."""
    rec = _game_items().get((name or '').lower())
    if not rec:
        return None
    en, f, text = rec
    skill = SKILL_NAMES.get(f.get('skill'))
    if not skill or f.get('skill', 99) > 12 or not f.get('damage'):          # (melee weapons: a bow / gun / throwing item has more wsdist needs)
        return None
    e = {'Name': long_name(en), 'Name2': long_name(en), 'Type': 'Weapon', 'Skill Type': skill, 'DMG': f['damage'], 'Delay': f.get('delay', 0),
         'Jobs': [j for i, j in enumerate(JOB_BITS) if f.get('jobs', 0) & (1 << (i + 1))], 'GSD from game data': True}
    for k, v in text_stats(text).items():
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
    return bool(rec) and (rec[1].get('item_level') or 0) >= 119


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


def _copies(iid):
    """The augments of each copy of an owned item Steward saw ([None] when it saw none). A ranked (Odyssey ...) piece without any, when the
    saved bags have ranks (Steward 1.2.1+), is rank 0: ['Rank: 0']."""
    import checks
    got = checks.LAST_AUGS.get(iid)
    if got:
        return got
    if iid in getattr(checks, 'LAST_UNREAD', ()):     # (Steward 1.2.3: item data nothing could read - its rank isn't known, so not counted as 0)
        return [None]
    if getattr(checks, 'LAST_RANKED', False):
        return [['Rank: 0']]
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
              'Savage Blade': (('WAR', 'RDM', 'PLD', 'DRK', 'SAM', 'BLU', 'COR', 'RUN'), ('Naegling', 'Kaja Sword'))}


def ws_weapons_only(job, ws):
    """The weapons that let this job use the weapon skill, when the job can't learn it (BRD + Savage Blade: Naegling, Kaja Sword); None
    when any weapon of the kind will do."""
    lim = WS_LEARNED.get(ws)
    return lim[1] if lim and (job or '').upper() not in lim[0] else None


def plan_ws(job, sub, ws, set_gear, weapon_sets, owned_ids, items, index, bag_where=None, file_range=False, keep_range=None, off=None):
    """Everything for one weapon skill set: the options per slot (owned, this job, known to wsdist), the current set
    as wsdist sees it, locked slots (the weapon, items wsdist doesn't know). Returns (owned, current, notes).
    keep_range: (where, gear) of the instrument GearSwap leaves on when the set names no range (a Bard's engaged Linos).
    off: [(where, gear)] off hand weapons for a set that names no sub (a /NIN Bard's dual wield off hand): the first that fits."""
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
        else:
            locked.add(slot)
            notes.append(f"{g['name']} ({gs}) isn't in wsdist: kept as it is")
    read = sorted({e['Name'] for e in current.values() if e.get('GSD from game data')})
    if read:
        # (2026-11-29: gear wsdist doesn't list yet is read from the game's own text - its set bonus / latent lines aren't counted)
        notes.append(f"read from the game's item text (wsdist doesn't list it yet; set bonuses and latent effects not counted): {', '.join(read[:6])}")
    # the weapon: the set's own, else the first weapon set with the right kind of weapon for this weapon skill
    skill = ws_skill(ws) if ws else None                 # (a TP set: any weapon from the weapon sets)
    only = ws_weapons_only(job, ws) if ws else None      # (Savage Blade on a Bard: Naegling or Kaja Sword only)
    if 'main' not in current:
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
    if 'main' not in current and skill:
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
                if best is None or (e.get('DMG', 0), e['Name']) > (best.get('DMG', 0), best['Name']):
                    best = e
        if best:
            current['main'] = best
            notes.append(f"no weapon set: tested with your {best['Name']}")
    # a Prime weapon: the game has one item per stage under one name. wsdist has stages IV and V: the one nearest his
    main = current.get('main')
    if main and rema.family(main['Name']) == 'Prime':
        stage = rema.owned_stage(main['Name'], owned_ids, items)
        if stage:
            want = 'V' if stage >= 5 else 'IV'
            for e in index.get(main['Name'].lower(), []):
                if e['Name2'].split()[-1] == want:
                    current['main'] = e
            if stage < 4:
                notes.append(f"{main['Name']}: your stage {stage} is judged as stage IV, the lowest wsdist has")
    if off and 'sub' not in current and 'sub' not in locked and current.get('main') \
            and current['main'].get('Skill Type') not in TWO_HANDED + ('Hand-to-Hand',):
        # the set names no off hand: the one the file dual wields with, so a /NIN Bard's Savage Blade isn't judged single wield (with
        # Fencer's TP Bonus she doesn't have while holding a knife). off: [(where, gear)], the first weapon that fits is used
        for where, g in off:
            se = entries_for(g['name'], items, index)
            e = se and pick_variant(se)
            if e and e.get('Type') == 'Weapon' and e['Name'] != current['main']['Name'] and _can_use(job, e):
                current['sub'] = pick_variant(se, g.get('augments') or _bag_augs(g['name'], items))
                notes.append(f"off hand: {g['name']} ({where})")
                break
    if keep_range and 'ranged' not in current and 'ranged' not in locked:
        # the set names no range: GearSwap leaves the engaged instrument on, so it's judged with it (never range="empty": that costs TP)
        where, g = keep_range
        re_ = entries_for(g['name'], items, index)
        if re_:
            current['ranged'] = pick_variant(re_, g.get('augments') or _bag_augs(g['name'], items))
            notes.append(f"range: {g['name']} from {where} (GearSwap leaves it on)")
    if 'sub' in current:
        current['sub'] = off_hand(current['sub'], items)
    locked |= {'main', 'sub', 'ranged'}                     # weapons are GearSwap's weapon sets' business
    if job_rules.lock_ammo(job, set_gear, file_range):      # (ammo that isn't a bullet takes a COR's gun off: wsdist can't see a gun his sets don't name)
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
    for slot in locked:
        owned[slot] = [current[slot]] if slot in current else []
    return owned, current, notes, skill
