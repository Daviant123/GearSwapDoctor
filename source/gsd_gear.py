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


# ---- set bonuses wsdist doesn't count (2026-11-29, his request: "move past the base of wsdist ... and grow"). wsdist counts Ayanmo,
# Flamma, Mummu, Mallquis, Adhemar +1, Amalric +1, Lustratio +1, Ryuo +1 and Regal Ring / Earring with artifact armour itself.
# Ours, only where BG Wiki gives the numbers (read 2026-11-29):
# - Tali'ah +2 (and Tali'ah Ring): DEX / VIT / CHR +8 per piece after the first, 5 pieces at most (+8~32, Category:Ambuscade_Rewards:
#   "set bonuses from rings and +2 variants do not include armor NQ or +1 versions").
# - Emicho +1: Double Attack +4 / +6 / +8 / +10 % at 2 / 3 / 4 / 5 pieces (BG Wiki Emicho_Coronet_+1).
# Not counted (no numbers on BG Wiki, or not a stat wsdist uses): artifact +2/+3/+4 accuracy sets, Souveran, Carmine, Empyrean "augments"
# (chances), Jhakri (Fast Cast), Inyanga (Refresh), Sulevia / Hizamaru, Meghanada.
SET_BONUSES = [
    # (name test on wsdist's full item name, slots that count, {stat: per piece after the first}, or a table by count)
    {'name': "Tali'ah", 'need': ('+2', 'Ring'), 'slots': ('head', 'body', 'hands', 'legs', 'feet', 'ring1', 'ring2'),
     'per': {'DEX': 8, 'VIT': 8, 'CHR': 8}},
    {'name': 'Emicho', 'need': ('+1',), 'slots': ('head', 'body', 'hands', 'legs', 'feet'),
     'table': {2: {'DA': 4}, 3: {'DA': 6}, 4: {'DA': 8}, 5: {'DA': 10}}},
]


def set_bonus_stats(gearset):
    """{stat: value} from SET_BONUSES for a wsdist gearset {slot: entry}."""
    out = {}
    for sb in SET_BONUSES:
        n = 0
        for slot in sb['slots']:
            e = gearset.get(slot) or {}
            nm = str(e.get('Name', ''))
            if sb['name'].lower() in nm.lower() and any(x.lower() in nm.lower() for x in sb['need']):
                n += 1
        n = min(n, 5)
        if n < 2:
            continue
        add = sb['table'].get(n, {}) if 'table' in sb else {k: v * (n - 1) for k, v in sb['per'].items()}
        for k, v in add.items():
            out[k] = out.get(k, 0) + v
    return out
