"""
GearSwap Doctor's own enemies, added to wsdist's (Kastra's) list: it survives a wsdist update, and it can grow without waiting for one.

Numbers from each monster's BG Wiki page, the middle of its range. That's Kastra's way: Apex Toad's page says DEF 1206-1272, EVA 1103-1163, his table 1239 and 1133.
No page gives VIT, AGI, MND, INT or CHR for these: they come from wsdist's Apex monsters of about the same level. A missing DEF or EVA does too, and says so (note()).
'Magic Defense' is above the usual 100, as wsdist counts it (Apex Toad's page says 100, his table 0).
"""
# name: (level, DEF or None, EVA or None, M.DEF or None, zone). bg-wiki.com/ffxi/<name>, 2026-10-31
LOCUS = {
    'Locus Colibri': (134, 1259, 1202, 114, 'Bhaflau Thickets'),
    'Locus Wivre': (136, 1404, 1254, 100, 'Bhaflau Thickets'),
    'Locus Bight Rarab': (136, 1380, 1254, 100, 'Bibiki Bay'),
    'Locus Camelopard': (136, 1380, 1254, 100, 'Bibiki Bay'),
    'Locus Hypnos Eft': (136, 1380, 1254, 100, 'Bibiki Bay'),
    'Locus Fiddler Crab': (138, 1446, 1341, 122, 'Bibiki Bay'),
    'Locus Ghost Crab': (138, 1446, 1341, 122, 'Bibiki Bay'),
    # (these pages have gaps. Dire Bat's one number, 1272 - 1344, fits DEF at its level; Imp's, 1171 - 1231, fits EVA)
    'Locus Dire Bat': (134, 1308, None, None, "King Ranperre's Tomb"),
    'Locus Imp': (135, None, 1201, None, 'Caedarva Mire'),
    'Locus Armet Beetle': (134, None, None, None, "King Ranperre's Tomb"),
    'Locus Tomb Worm': (132, None, None, None, "King Ranperre's Tomb"),
}
HIGH_VENGEANCE = 'Odyssey boss, high Vengeance (level 139)'
# Content monsters (PLAN.md A3, 2026-11-14): BG Wiki gives their level but not Defense or Evasion, so both are estimated from the level with wsdist's
# Apex table (the same way as a Locus page with gaps) and every result says so. Levels: BG Wiki Bumba (139), Category:Sortie (sector foes A 119-121 ...
# H 137-139, Naakuals 140). Sortie's bosses have no level on the wiki: the Naakual's 140 stands for them.
CONTENT = {
    'Odyssey boss (level 139)': (139, None, None, None, 'Sheol Gaol'),
    'Sortie foes A-D (level 126)': (126, None, None, None, 'Sortie'),
    'Sortie foes E-H (level 137)': (137, None, None, None, 'Sortie'),
    'Sortie boss / Naakual (level 140)': (140, None, None, None, 'Sortie'),
    # (BG Wiki Limbus, 2026-12-09: its monsters take the content level the player picks, 119-135; 135 is the top)
    'Limbus foes (content level 135)': (135, None, None, None, 'Temenos / Apollyon'),
    # (math audit #23, 2026-12-20: BG Wiki's Odyssey page, read in full, gives no numbers for what Vengeance adds - only that it "determines
    #  its strength and the abilities it can use". So level 139, with the Evasion of the hardest monster wsdist knows (HV_EVA, an estimate),
    #  and an accuracy floor for TP sets worked out from it: ACC_FLOOR)
    HIGH_VENGEANCE: (139, None, 1628, None, 'Sheol Gaol'),
}
LOCUS = dict(LOCUS, **CONTENT)

# Where he is going: the monster and the buffs a set is judged with, in one pick. buffs: a key of wsdist_runner.BUFF_PRESETS. A profile with no
# monster keeps the one he has picked (Dynamis and Ambuscade monsters have no published level to estimate from; Ambuscade changes every month).
# Odyssey and Sortie are where he takes his own three characters (IN3, 2026-12-19): his Bard + Geomancer, and his Bard + Scholar in Sortie
# (Vanguard's Sortie module runs his Scholar there), not a six-person party with a Corsair.
PROFILES = [
    {'name': 'Apex monsters with trusts (solo)', 'enemy': 'Apex Toad', 'buffs': 'solo',
     'what': 'Farming Apex monsters alone: food and trust buffs (Haste II, two Marches).'},
    {'name': 'Apex monsters in a party', 'enemy': 'Apex Bat', 'buffs': 'party',
     'what': 'An experience or capacity party: a healer, a Bard and a Corsair.'},
    {'name': 'Master levels (Locus monsters)', 'enemy': 'Locus Colibri', 'buffs': 'party',
     'what': 'A master level party on Locus monsters.'},
    {'name': 'Odyssey boss (Sheol Gaol)', 'enemy': 'Odyssey boss (level 139)', 'buffs': 'brd_geo',
     'what': 'A Sheol Gaol boss with your Bard and Geomancer. Level 139 is from BG Wiki; its Defense and Evasion are estimated from that '
             'level, and a real Vengeance fight is harder.'},
    {'name': 'Odyssey boss, high Vengeance (estimate)', 'enemy': HIGH_VENGEANCE, 'buffs': 'brd_geo',
     'what': 'A Sheol Gaol boss at high Vengeance (V15-V25) with your Bard and Geomancer. Nobody has published how much harder Vengeance makes '
             'it, so its Evasion is set to 1,628 (the hardest monster wsdist knows) and TP sets must keep at least the accuracy set in '
             'Settings - both estimates. Why? (the math) shows your hit rate.'},
    {'name': 'Sortie, sectors A-D', 'enemy': 'Sortie foes A-D (level 126)', 'buffs': 'brd_sch',
     'what': 'Sortie ground floor foes (levels 119-133) with your Bard and Scholar. Defense and Evasion estimated from the level.'},
    {'name': 'Sortie, sectors E-H', 'enemy': 'Sortie foes E-H (level 137)', 'buffs': 'brd_sch',
     'what': 'Sortie basement foes (levels 134-139) with your Bard and Scholar. Defense and Evasion estimated from the level.'},
    {'name': 'Sortie bosses', 'enemy': 'Sortie boss / Naakual (level 140)', 'buffs': 'brd_sch',
     'what': 'Sortie bosses with your Bard and Scholar: BG Wiki gives them no level, so the Naakuals\' 140 stands in. Defense and '
             'Evasion estimated.'},
    {'name': 'Limbus (content level 135)', 'enemy': 'Limbus foes (content level 135)', 'buffs': 'party',
     'what': 'Temenos / Apollyon: the monsters take the content level you pick at the Operator (119-135). Defense and Evasion '
             'estimated from level 135.'},
    {'name': 'Dynamis - Divergence', 'enemy': None, 'buffs': 'party',
     'what': 'Party buffs. No level is published for its monsters, so the monster you picked stays.'},
    {'name': 'Ambuscade', 'enemy': None, 'buffs': 'party',
     'what': 'Party buffs. The monster changes every month, so the monster you picked stays.'},
]


def profile(name):
    return next((p for p in PROFILES if p['name'] == name), None)


def profile_of(enemy, buffs):
    """The profile these settings are, or '' (his own mix)."""
    return next((p['name'] for p in PROFILES if p['enemy'] == enemy and p['buffs'] == buffs), '')


STATS = ('VIT', 'AGI', 'MND', 'INT', 'CHR')
_estimated = {}


def _from_table(table, level, stat):
    """A stat at this level, from the Apex monsters in wsdist's table: straight between the two nearest levels."""
    rows = sorted((e['Level'], e[stat]) for n, e in table.items() if n.startswith('Apex') and e.get('Level', 0) < 200)
    below = [r for r in rows if r[0] <= level]
    above = [r for r in rows if r[0] >= level]
    if not below or not above:
        return (below or above)[-1 if below else 0][1]
    a, b = below[-1], above[0]
    if a[0] == b[0]:
        return a[1]
    return round(a[1] + (b[1] - a[1]) * (level - a[0]) / (b[0] - a[0]))


def add_to(table):
    """Put ours in wsdist's preset_enemies (a monster it has itself stays as it is)."""
    for name, (level, dfn, eva, mdef, zone) in LOCUS.items():
        if name in table:
            continue
        guessed = []
        e = {'Name': name, 'Level': level, 'Magic Evasion': 0, 'Magic Defense': max(0, (mdef or 100) - 100), 'Magic DT%': 0, 'Location': zone}
        e['Defense'] = dfn if dfn else _from_table(table, level, 'Defense')
        e['Evasion'] = eva if eva else _from_table(table, level, 'Evasion')
        if not dfn:
            guessed.append('Defense')
        if not eva:
            guessed.append('Evasion')
        for s in STATS:
            e[s] = _from_table(table, level, s)
        _estimated[name] = guessed
        table[name] = e
    return table


# ---- Magic Evasion (math audit #9, 2026-12-20). wsdist gives every monster 0 (its spells then always land fully, so magic accuracy is never
# worth anything). BG Wiki "Magic Hit Rate" (rev 2024-11-25, read in full): hit rate = 50 % + dMAcc above, 50 % + dMAcc / 2 below, cap 95 %;
# its table "Estimated Magic Accuracy to Cap Hit Rate" by monster level (124-150), neutral element ('100%' column) - "may be off by ~10".
# The cap is 45 over the monster's Magic Evasion, so Magic Evasion ~ that number - 45. An estimate: used by default only for the Doctor's
# content monsters (CONTENT) until 2.74, 2026-12-29 ("do magic"): now for every monster with a level in the table, because at 0 a set was
# told to take gear that gets it resisted (his Kaustra set landed half the time on a Locus Colibri and nothing said so). His own number or
# 'every spell lands' (Settings) replaces it.
MACC_TO_CAP = {124: 755, 125: 779, 126: 804, 127: 829, 128: 854, 129: 879, 130: 904, 131: 928, 132: 953, 133: 978, 134: 1003, 135: 1028,
               136: 1052, 137: 1077, 138: 1102, 139: 1127, 140: 1152, 141: 1176, 142: 1201, 143: 1226, 144: 1251, 145: 1276, 146: 1300,
               147: 1325, 148: 1350, 149: 1375, 150: 1400}
# The Doctor uses the table's most forgiving column ('150%': a monster weak to the element) - the low end of BG Wiki's numbers for the level,
# 80 under the neutral column at level 139 (math audit #9 follow-up, 2026-12-20: the neutral column put his main nukes at wsdist's 0 % floor
# on every content monster, where the search can no longer see magic accuracy at all). His own number (Settings) replaces it.
MACC_TO_CAP_LOW = {124: 729, 125: 750, 126: 772, 127: 793, 128: 814, 129: 835, 130: 856, 131: 878, 132: 899, 133: 920, 134: 941, 135: 962,
                   136: 984, 137: 1005, 138: 1026, 139: 1047, 140: 1068, 141: 1090, 142: 1111, 143: 1132, 144: 1153, 145: 1174, 146: 1196,
                   147: 1217, 148: 1238, 149: 1259, 150: 1280}
CAP_OVER_MEVA = 45
MEVA_SET = {}            # his own numbers, {monster: Magic Evasion} (Settings 'enemy_meva')
MEVA_ALL = True          # the BG Wiki estimate for every monster with a level in the table; False: every spell lands (Settings 'spells_land')
# A content profile's accuracy floor for TP sets (#23): {monster: accuracy}. High-Vengeance Odyssey: no published number. The hardest monster
# wsdist lists, Apex Archaic Cogs (level 147), has Evasion 1,628 (HV_EVA: the high-Vengeance boss is simulated with it too, so the hit rate,
# the Why line and the floor agree). wsdist's hit rate is 75 % + (accuracy - Evasion) / 2: the two-handed cap (95 %) is 40 over Evasion,
# 1,668 -> 1,670; the one-handed cap (99 %) is 48 over, 1,676. His Settings change it.
HV_EVA = 1628
CAP_OVER_EVA = {'two-handed': 40, 'one-handed': 48}
ACC_FLOOR_DEFAULT = {HIGH_VENGEANCE: 1670}
ACC_FLOOR = dict(ACC_FLOOR_DEFAULT)


def meva_estimate(level, low=True):
    """BG Wiki's estimate of a monster's Magic Evasion at this level (the table's cap - 45), or None outside 124-150. low: the table's most
    forgiving column (MACC_TO_CAP_LOW, what the Doctor uses); else the neutral one (MACC_TO_CAP)."""
    try:
        cap = (MACC_TO_CAP_LOW if low else MACC_TO_CAP).get(int(level))
    except (TypeError, ValueError):
        return None
    return cap - CAP_OVER_MEVA if cap else None


def _level(name, table=None):
    if name in LOCUS:
        return LOCUS[name][0]
    try:
        import wsdist_runner as W
        e = (table if table is not None else W._wsdist()['enemies'].preset_enemies).get(name) or {}
    except Exception:
        e = {}
    return e.get('Level')


def meva_default(name, level=None, every=None):
    """(Magic Evasion, 'estimate' / 'none') without his own number: BG Wiki's level estimate, for every monster (every / MEVA_ALL), or only
    for the Doctor's content monsters when he said every spell lands; else 0."""
    every = MEVA_ALL if every is None else every
    if name in CONTENT or every:
        est = meva_estimate(level if level is not None else _level(name))
        if est is not None:
            return est, 'estimate'
    return 0, 'none'


def meva(name, level=None):
    """(Magic Evasion the Doctor uses for this monster, where it comes from: 'yours' / 'estimate' / 'none')."""
    if name in MEVA_SET:
        try:
            return max(0, int(MEVA_SET[name])), 'yours'
        except (TypeError, ValueError):
            pass
    return meva_default(name, level)


def meva_words(name, level=None):
    """'Magic Evasion 1,082 (estimate: BG Wiki, level 139)' - for the notes; '' when it is 0 (wsdist's way: every spell lands)."""
    v, how = meva(name, level)
    if not v:
        return ''
    lv = level if level is not None else _level(name)
    return f"monster's Magic Evasion {v:,} " + ('(your number)' if how == 'yours' else f"(estimate: low end of BG Wiki's table for level {lv})")


# What a monster's family takes from each kind of weapon, in % (BG Wiki Damage Type, read in full 2026-12-29; notorious monsters are special
# cases there, so none are here). ranged: bows, guns and thrown weapons, listed apart from the other piercing ones.
FAMILY_TAKES = {'Colibris': {'piercing': 25}, 'Archaic Gears': {'piercing': 25, 'ranged': 25}, 'Bats': {'piercing': 25, 'ranged': 25},
                'Imps': {'piercing': 12.5, 'ranged': 12.5}, 'Wivre': {'slashing': -12.5}}
FAMILY = {'Locus Colibri': 'Colibris', 'Apex Archaic Cogs': 'Archaic Gears', 'Apex Archaic Cog': 'Archaic Gears', 'Apex Bat': 'Bats',
          'Apex Bats': 'Bats', 'Locus Dire Bat': 'Bats', 'Locus Imp': 'Imps', 'Locus Wivre': 'Wivre'}
KIND_OF = dict({k: 'blunt' for k in ('Hand-to-Hand', 'Club', 'Staff')}, **{k: 'piercing' for k in ('Dagger', 'Polearm')},
               **{k: 'ranged' for k in ('Archery', 'Marksmanship', 'Throwing')},
               **{k: 'slashing' for k in ('Axe', 'Great Axe', 'Great Sword', 'Sword', 'Scythe', 'Katana', 'Great Katana')})


def weapon_types(name):
    """{weapon skill type: multiplier} for a monster that takes more or less from some weapons, else {}."""
    takes = FAMILY_TAKES.get(FAMILY.get(name)) or {}
    return {k: 1 + takes[kind] / 100 for k, kind in KIND_OF.items() if takes.get(kind)}


def weapon_words(name):
    """'takes 25 % more damage from piercing weapons (dagger, polearm)', or ''."""
    takes = FAMILY_TAKES.get(FAMILY.get(name)) or {}
    say = {'piercing': 'daggers and polearms', 'ranged': 'bows, guns and thrown weapons', 'slashing': 'swords, axes, scythes and katanas',
           'blunt': 'clubs, staves and fists'}
    by = {}
    for kind, v in takes.items():
        by.setdefault(v, []).append(say[kind])
    return '; '.join(f"takes {abs(v):g} % {'more' if v > 0 else 'less'} damage from {', '.join(w)}" for v, w in by.items())


def acc_floor(name):
    """The accuracy a content profile asks TP sets to keep against this monster, or 0."""
    try:
        return max(0, int(ACC_FLOOR.get(name) or 0))
    except (TypeError, ValueError):
        return 0


def configure(cfg):
    """His Settings: 'enemy_meva' {monster: number}, 'spells_land' True/False (every spell lands), 'acc_floor' {monster: accuracy}."""
    global MEVA_ALL
    MEVA_SET.clear()
    for k, v in ((cfg or {}).get('enemy_meva') or {}).items():
        try:
            MEVA_SET[k] = max(0, int(v))
        except (TypeError, ValueError):
            pass
    MEVA_ALL = not (cfg or {}).get('spells_land')          # (the old 'meva_all' box was off unless ticked: no answer from him)
    ACC_FLOOR.clear()
    ACC_FLOOR.update(ACC_FLOOR_DEFAULT)
    for k, v in ((cfg or {}).get('acc_floor') or {}).items():
        try:
            ACC_FLOOR[k] = max(0, int(v))
        except (TypeError, ValueError):
            pass


def note(name):
    """For the notes: how much of a monster's numbers are known, and the weapons it takes more or less from."""
    known, w = _known(name), weapon_words(name)
    return '; '.join(x for x in (known, w and (w if known else f'{name}: {w}')) if x)


def _known(name):
    if name not in _estimated:
        return ''
    guessed = _estimated[name]
    if name == HIGH_VENGEANCE:
        return (f"{name}: no published numbers for high Vengeance - Evasion {HV_EVA:,} (the hardest monster wsdist knows) and Defense from "
                f"level 139 are estimates, and TP sets keep at least {acc_floor(name):,} accuracy (an estimate you can change in Settings)")
    if name in CONTENT:
        return f"{name}: its level is from BG Wiki; Defense and Evasion are estimated from the level, so treat the numbers as a guide"
    if guessed:
        return f"{name}: {' and '.join(guessed)} not on BG Wiki yet, estimated from its level"
    return f"{name}: Defense and Evasion from BG Wiki"
