"""
GearSwap Doctor: weapons wsdist (Kastra's simulator) doesn't list, added on top of its gear list when it loads.

His report 2026-11-07: MyAlt's Kaja Katana didn't come up in Build a set's Main weapon list - wsdist only has the
upgraded Ambuscade weapons (Gokotai, Tauret, Shining One), not the Kaja ones, and the Doctor only offers weapons wsdist
can work out. Stats from BG Wiki (Kaja_Katana, Kaja_Knife, Kaja_Lance), written the way gear.py writes the upgrades.
Their weapon skill bonus (the same as the upgrade's) is in updater.FIXES (weapon_bonus.py).
"""

EXTRA = [
    {"Name": "Kaja Katana", "Name2": "Kaja Katana", "Skill Type": "Katana", "Type": "Weapon", "DMG": 148, "Delay": 227,
     "Katana Skill": 242, "Magic Accuracy Skill": 242, "Magic Damage": 217, "DEX": 10, "AGI": 10, "INT": 10,
     "Accuracy": 35, "Attack": 25, "Ranged Accuracy": 35, "Magic Accuracy": 35, "Magic Attack": 13, "Jobs": ["nin"]},
    {"Name": "Kaja Knife", "Name2": "Kaja Knife", "Skill Type": "Dagger", "Type": "Weapon", "DMG": 117, "Delay": 180,
     "Dagger Skill": 242, "Magic Accuracy Skill": 242, "Magic Damage": 217, "DEX": 10, "MND": 10, "INT": 10,
     "Accuracy": 35, "Attack": 25, "Magic Accuracy": 35, "Magic Attack": 13,
     "Jobs": ["rdm", "thf", "bst", "brd", "rng", "nin", "cor", "pup", "dnc"]},
    {"Name": "Kaja Lance", "Name2": "Kaja Lance", "Skill Type": "Polearm", "Type": "Weapon", "DMG": 313, "Delay": 480,
     "DEX": 15, "INT": 15, "MND": 15, "Accuracy": 35, "Attack": 25, "Magic Accuracy": 35, "Magic Attack": 18,
     "Magic Damage": 226, "Polearm Skill": 242, "Magic Accuracy Skill": 242, "Jobs": ["sam", "drg", "war", "pld"]},
]
# one-handed: they can go in the sub slot too (dual wield)
SUB = ("Kaja Katana", "Kaja Knife")


def add_to(gear):
    """Put ours in wsdist's gear module (an item it has itself stays as it is). Returns the names added."""
    added = []
    for e in EXTRA:
        if e["Name2"] in gear.all_gear:
            continue
        gear.all_gear[e["Name2"]] = e
        gear.mains.append(e)
        if e["Name"] in SUB:
            gear.subs.append(e)
        added.append(e["Name"])
    return added


# ---- set bonuses wsdist doesn't count, or counts wrong (2026-11-29, his request: "move past the base of wsdist ... and grow"; checked
# again 2026-12-09, his "look into all the set bonuses and how they compound"; BG Wiki pages read 2026-12-09, RESEARCH.md).
# wsdist counts Ayanmo / Flamma / Mummu / Mallquis, Adhemar +1, Amalric +1, Lustratio +1, Ryuo +1 and Regal Ring / Earring with artifact
# armour itself. Adhemar, Amalric, Ryuo, Lustratio: BG Wiki's numbers, right. The rest is corrected here (we add the difference):
# - Artifact +2/+3/+4 (Reverence_Armor_Set): Accuracy, Ranged Accuracy, Magic Accuracy +15 / 30 / 45 / 60 for 2 / 3 / 4 / 5 pieces, and
#   a Regal Ring / Regal Earring counts as a piece (5 at most: "not activated with 5/5 AF"). wsdist gives nothing without a Regal, +15
#   for every AF piece with one, and twice that with both (3 AF + both Regals: wsdist +90, the game +60). Its BST name is misspelled
#   ("totomic"), so BST never got it.
# - Ambuscade sets: only the +2 armour and the set's ring count ("do not include armor NQ or +1 versions"); wsdist counts NQ / +1 too.
# - Tali'ah +2 (and Tali'ah Ring): DEX / VIT / CHR +8 per piece after the first, 5 pieces at most.
# - Emicho +1: Double Attack +4 / +6 / +8 / +10 % at 2 / 3 / 4 / 5 pieces (BG Wiki Emicho_Coronet_+1).
# - Carmine +1: Accuracy +20 / 30 / 40 / 50 (only the +1 set). Souveran +1: Damage taken -4 / -6 / -8 / -10 % (only the +1 set).
# - Pairs: Lifestorm + Psystorm Earring Magic Accuracy +12; Bladeborn + Steelflash Earring Double Attack +7 %.
# Not counted (a chance, not a stat; listed in hidden.py's words): Empyrean +2 / reforged "augments ..." (2-5 % a proc), Wicce (Conserve MP
# procs add damage), and sets for things wsdist doesn't use (Jhakri Fast Cast, Inyanga Refresh, Meghanada Regen, Sulevia, Hizamaru).
SET_BONUSES = [
    # (name test on wsdist's full item name, slots that count, {stat: per piece after the first}, or a table by count,
    #  'each': per piece from two pieces on)
    {'name': "Tali'ah", 'need': ('+2', 'Ring'), 'slots': ('head', 'body', 'hands', 'legs', 'feet', 'ring1', 'ring2'),
     'per': {'DEX': 8, 'VIT': 8, 'CHR': 8}},
    {'name': 'Emicho', 'need': ('+1',), 'slots': ('head', 'body', 'hands', 'legs', 'feet'),
     'table': {2: {'DA': 4}, 3: {'DA': 6}, 4: {'DA': 8}, 5: {'DA': 10}}},
    {'name': 'Carmine', 'need': ('+1',), 'slots': ('head', 'body', 'hands', 'legs', 'feet'), 'each': {'Accuracy': 10}},
    {'name': 'Souveran', 'need': ('+1',), 'slots': ('head', 'body', 'hands', 'legs', 'feet'), 'each': {'DT': -2}},
]
PAIRS = [(('Lifestorm Earring', 'Psystorm Earring'), {'Magic Accuracy': 12}),
         (('Bladeborn Earring', 'Steelflash Earring'), {'DA': 7})]
ARMOR = ('head', 'body', 'hands', 'legs', 'feet')
# the artifact armour's first word, by job (BG Wiki Reforged artifact list)
AF_WORD = {'war': "pummeler", 'mnk': "anchorite", 'whm': "theophany", 'blm': "spaekona", 'rdm': "atrophy", 'thf': "pillager",
           'pld': "reverence", 'drk': "ignominy", 'bst': "totemic", 'brd': "brioso", 'rng': "orion", 'sam': "wakido", 'nin': "hachiya",
           'drg': "vishap", 'smn': "convoker", 'blu': "assimilator", 'cor': "laksamana", 'pup': "foire", 'dnc': "maxixi",
           'sch': "academic", 'geo': "geomancy", 'run': "runeist"}
# wsdist's own list (create_player.py), to take its amount back out
_WS_AF_WORD = dict(AF_WORD, bst='totomic')
AMBU = {'Flamma': ('STR', 'DEX', 'VIT'), 'Mummu': ('DEX', 'AGI', 'CHR'), 'Mallquis': ('VIT', 'INT', 'MND'), 'Ayanmo': ('STR', 'VIT', 'MND')}


def _nm(gearset, slot):
    return str((gearset.get(slot) or {}).get('Name', ''))


def _af(gearset, job):
    """{Accuracy...: the game's amount minus wsdist's} for artifact armour + Regal Ring / Earring."""
    job = str(job or '').lower()
    word, wword = AF_WORD.get(job), _WS_AF_WORD.get(job)
    if not word:
        return 0
    rings = [_nm(gearset, s) for s in ('ring1', 'ring2')]
    ears = [_nm(gearset, s) for s in ('ear1', 'ear2')]
    af = sum(1 for s in ARMOR if word in _nm(gearset, s).lower() and any(x in _nm(gearset, s) for x in ('+2', '+3', '+4')))
    n = min(5, af + ('Regal Ring' in rings) + ('Regal Earring' in ears))
    game = 15 * (n - 1) if n >= 2 else 0
    wa = sum(1 for s in ARMOR if wword in _nm(gearset, s).lower())
    ws = 15 * (min(wa, 5) if 'Regal Ring' in rings else 0) + 15 * (min(wa, 5) if 'Regal Earring' in ears else 0)
    return game - ws


def set_bonus_stats(gearset, job=None):
    """{stat: value} to add to wsdist's stats for a gearset {slot: entry}: the bonuses it misses, and the difference where it counts
    one wrong (artifact + Regal: needs the main job; Ambuscade NQ / +1 pieces)."""
    out = {}

    def add(k, v):
        if v:
            out[k] = out.get(k, 0) + v
    for sb in SET_BONUSES:
        n = 0
        for slot in sb['slots']:
            nm = _nm(gearset, slot)
            if sb['name'].lower() in nm.lower() and any(x.lower() in nm.lower() for x in sb['need']):
                n += 1
        n = min(n, 5)
        if n < 2:
            continue
        if 'table' in sb:
            adds = sb['table'].get(n, {})
        elif 'each' in sb:
            adds = {k: v * n for k, v in sb['each'].items()}
        else:
            adds = {k: v * (n - 1) for k, v in sb['per'].items()}
        for k, v in adds.items():
            add(k, v)
    names = {_nm(gearset, s) for s in ('ear1', 'ear2', 'ring1', 'ring2')}
    for pair, adds in PAIRS:
        if all(p in names for p in pair):
            for k, v in adds.items():
                add(k, v)
    if job:
        d = _af(gearset, job)
        for k in ('Accuracy', 'Ranged Accuracy', 'Magic Accuracy'):
            add(k, d)
    slots7 = ARMOR + ('ring1', 'ring2')
    for fam, stats in AMBU.items():
        ws = min(5, sum(1 for s in slots7 if fam in _nm(gearset, s)))
        game = min(5, sum(1 for s in slots7 if fam in _nm(gearset, s) and ('+2' in _nm(gearset, s) or 'Ring' in _nm(gearset, s))))
        d = (8 * (game - 1) if game >= 2 else 0) - (8 * (ws - 1) if ws >= 2 else 0)
        for k in stats:
            add(k, d)
    return out
