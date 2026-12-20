"""
GearSwap Doctor: a Blue Mage's real set spells -> its job traits and stat bonuses (XIGEAR_COMPARISON.md 1.5, 2026-12-09).

wsdist gives every BLU the same assumed spell set ("Zahak Reborn" in create_player.py): Accuracy +48, Store TP +30, Dual Wield +25,
Triple Attack +5, Crit Damage +11, Skillchain Bonus +16 and some attributes. Steward 1.2.3 saves the spells he really has set
(profile.blu, spell ids). Here they become traits, and the difference from wsdist's assumption goes to wsdist as one more buff group
(wsdist_runner.buff_stats), so every set judged for his BLU uses his own set spells. Steward saves them only while BLU is the main
job (and keeps them on other jobs); until then spells_read() is False and wsdist's assumed set stays (math audit #25, 2026-12-18).

The rules (BG Wiki, read 2026-12-09: Category:Blue_Magic, Blue_Mage, and each trait's page - Dual Wield, Store TP, Double / Triple
Attack, Critical Attack Bonus, Skillchain Bonus, Accuracy Bonus, Attack Bonus, Magic Attack Bonus, Magic Accuracy Bonus, Fast Cast,
Magic Burst Bonus):
  - each set spell gives trait points to one trait (4, 6 or 8); every 8 points of a trait is one tier
  - the spells alone reach only some tiers ("*" on BG Wiki); the 100 and 1,200 job point gifts each add one tier to a trait he already
    has from spells ("Job Trait Bonus", not Gilfinder, Double Attack or Auto Refresh)
  - Double / Triple Attack: one tier is Double Attack 7 %, two tiers are Triple Attack 5 % instead
  - Fast Cast starts at tier "0" (5 %)
Spell attributes (STR +4 ...) are each spell's "Stat Bonus" on its BG Wiki page (blu_spell_stats.py).
"""
import os
import re

import checks

# trait: (wsdist stats it raises, values by tier, highest tier from spells alone)
TRAITS = {
    'Dual Wield': (('Dual Wield',), [10, 15, 25, 30, 35, 40], 4),
    'Store TP': (('Store TP',), [10, 15, 20, 25, 30], 3),
    'Critical Attack Bonus': (('Crit Damage',), [5, 8, 11], 1),
    'Skillchain Bonus': (('Skillchain Bonus',), [8, 12, 16, 20, 23], 3),
    'Accuracy Bonus': (('Accuracy', 'Ranged Accuracy'), [10, 22, 35, 48, 60, 73], 4),
    'Attack Bonus': (('Attack', 'Ranged Attack'), [10, 22, 35, 48, 60, 72], 4),
    'Magic Attack Bonus': (('Magic Attack',), [20, 24, 28, 32, 36, 40], 4),
    'Magic Accuracy Bonus': (('Magic Accuracy',), [10, 22], 1),           # (tier III's value isn't on BG Wiki: not counted past II)
    'Fast Cast': (('Fast Cast',), [5, 10, 15, 20, 25], 3),
    'Magic Burst Bonus': (('Magic Burst Damage Trait',), [5, 7, 9, 11, 13], 3),
}
NO_GIFT = {'Double / Triple Attack', 'Gilfinder / Treasure Hunter', 'Auto Refresh'}

# spell: (trait, trait points) - BG Wiki's Blue Magic list (Category:Blue_Magic), only spells that give a trait
SPELL_TRAITS = {
    'Pollen': ('Resist Sleep', 4), 'Foot Kick': ('Lizard Killer', 4), 'Sprout Smack': ('Beast Killer', 4), 'Wild Oats': ('Beast Killer', 4),
    'Power Attack': ('Plantoid Killer', 4), 'Metallic Body': ('Max MP Boost', 4), 'Battle Dance': ('Attack Bonus', 4),
    'Feather Storm': ('Rapid Shot', 4), 'Healing Breeze': ('Auto Regen', 4), 'Sheep Song': ('Auto Regen', 4),
    'Cursed Sphere': ('Magic Attack Bonus', 4), 'Bludgeon': ('Undead Killer', 4), 'Claw Cyclone': ('Lizard Killer', 4),
    'Poison Breath': ('Clear Mind', 4), 'Soporific': ('Clear Mind', 4), 'Screwdriver': ('Evasion Bonus', 4), 'Grand Slam': ('Defense Bonus', 4),
    'Wild Carrot': ('Resist Sleep', 4), 'Chaotic Eye': ('Conserve MP', 4), 'Sound Blast': ('Magic Attack Bonus', 4),
    'Smite of Rage': ('Undead Killer', 4), 'Jet Stream': ('Rapid Shot', 4), 'Uppercut': ('Attack Bonus', 4),
    'Mysterious Light': ('Max MP Boost', 4), 'Terror Touch': ('Defense Bonus', 4), 'Venom Shell': ('Clear Mind', 4),
    'Stinking Gas': ('Auto Refresh', 1), 'Mandibular Bite': ('Plantoid Killer', 4), 'Awful Eye': ('Clear Mind', 4),
    'Magnetite Cloud': ('Magic Defense Bonus', 4), 'Sickle Slash': ('Store TP', 4), 'Ice Break': ('Magic Defense Bonus', 4),
    'Self-Destruct': ('Auto Refresh', 2), 'Frightful Roar': ('Auto Refresh', 2), 'Cold Wave': ('Auto Refresh', 1),
    'Filamented Hold': ('Clear Mind', 4), 'Hecatomb Wave': ('Max MP Boost', 4), 'Feather Barrier': ('Resist Gravity', 4),
    'Light of Penance': ('Auto Refresh', 2), 'Flying Hip Press': ('Max HP Boost', 4), 'Magic Fruit': ('Resist Sleep', 4),
    'Dimensional Death': ('Accuracy Bonus', 4), 'Spiral Spin': ('Plantoid Killer', 4), 'Death Scissors': ('Attack Bonus', 4),
    'Eyes On Me': ('Magic Attack Bonus', 4), 'Bad Breath': ('Fast Cast', 4), 'Maelstrom': ('Clear Mind', 4), 'Seedspray': ('Beast Killer', 4),
    '1000 Needles': ('Beast Killer', 4), 'Memento Mori': ('Magic Attack Bonus', 4), 'Body Slam': ('Max HP Boost', 4),
    'Hydro Shot': ('Rapid Shot', 4), 'Frypan': ('Max HP Boost', 4), 'Frenetic Rip': ('Accuracy Bonus', 4), 'Spinal Cleave': ('Attack Bonus', 4),
    'Voracious Trunk': ('Auto Refresh', 3), 'Feather Tickle': ('Clear Mind', 4), 'Yawn': ('Resist Sleep', 4), 'Zephyr Mantle': ('Conserve MP', 4),
    'Corrosive Ooze': ('Clear Mind', 4), 'Sandspray': ('Clear Mind', 4), 'Frost Breath': ('Conserve MP', 4), 'Enervation': ('Counter', 4),
    'Firespit': ('Magic Attack Bonus', 4), 'Warm-Up': ('Clear Mind', 4), 'Regurgitation': ('Resist Gravity', 4), 'Tail Slap': ('Store TP', 4),
    'Hysteric Barrage': ('Evasion Bonus', 4), 'Asuran Claws': ('Counter', 4), 'Heat Breath': ('Magic Attack Bonus', 4), 'Lowing': ('Clear Mind', 4),
    'Saline Coat': ('Defense Bonus', 4), 'Disseverment': ('Accuracy Bonus', 4), 'Sub-zero Smash': ('Fast Cast', 4),
    'Temporal Shift': ('Attack Bonus', 4), 'Ram Charge': ('Lizard Killer', 4), 'Mind Blast': ('Clear Mind', 4), 'Actinic Burst': ('Auto Refresh', 4),
    'Reactor Cool': ('Magic Attack Bonus', 4), 'Magic Hammer': ('Magic Attack Bonus', 4), 'Exuviation': ('Resist Sleep', 4),
    'Plasma Charge': ('Auto Refresh', 4), 'Vertical Cleave': ('Defense Bonus', 4), 'Acrid Stream': ('Double / Triple Attack', 4),
    'Leafstorm': ('Magic Burst Bonus', 6), 'Cimicine Discharge': ('Magic Burst Bonus', 6), 'Animating Wail': ('Dual Wield', 4),
    'Blazing Bound': ('Dual Wield', 4), 'Demoralizing Roar': ('Double / Triple Attack', 4), 'Final Sting': ('Zanshin', 4),
    'Goblin Rush': ('Skillchain Bonus', 6), 'Vanity Dive': ('Accuracy Bonus', 4), 'Magic Barrier': ('Max MP Boost', 4), 'Whirl of Rage': ('Zanshin', 4),
    'Benthic Typhoon': ('Skillchain Bonus', 4), 'Auroral Drape': ('Fast Cast', 4), 'Osmosis': ('Magic Defense Bonus', 4),
    'Quad. Continuum': ('Dual Wield', 4), 'Fantod': ('Store TP', 4), 'Thermal Pulse': ('Attack Bonus', 4),
    'Empty Thrash': ('Double / Triple Attack', 4), 'Dream Flower': ('Magic Attack Bonus', 4), 'Occultation': ('Evasion Bonus', 4),
    'Charged Whisker': ('Gilfinder / Treasure Hunter', 6), 'Winds of Promy.': ('Auto Refresh', 4), 'Delta Thrust': ('Dual Wield', 4),
    'Evryone. Grudge': ('Gilfinder / Treasure Hunter', 6), 'Reaving Wind': ('Magic Burst Bonus', 6), 'Barrier Tusk': ('Max HP Boost', 4),
    'Mortal Ray': ('Dual Wield', 4), 'Water Bomb': ('Conserve MP', 4), 'Heavy Strike': ('Double / Triple Attack', 4), 'Dark Orb': ('Counter', 4),
    'White Wind': ('Auto Regen', 4), 'Sudden Lunge': ('Store TP', 4), 'Quadrastrike': ('Skillchain Bonus', 6), 'Vapor Spray': ('Max MP Boost', 4),
    'Thunder Breath': ('Max HP Boost', 4), 'O. Counterstance': ('Counter', 4), 'Amorphic Spikes': ('Gilfinder / Treasure Hunter', 6),
    'Wind Breath': ('Fast Cast', 4), 'Barbed Crescent': ('Dual Wield', 4), "Nature's Meditation": ('Accuracy Bonus', 8),
    'Nat. Meditation': ('Accuracy Bonus', 8), 'Glutinous Dart': ('Max HP Boost', 4), 'Paralyzing Triad': ('Skillchain Bonus', 8),
    'Tem. Upheaval': ('Evasion Bonus', 8), 'Embalming Earth': ('Attack Bonus', 8), 'Rending Deluge': ('Magic Defense Bonus', 8),
    'Foul Waters': ('Resist Silence', 8), 'Retinal Glare': ('Conserve MP', 8), 'Erratic Flutter': ('Fast Cast', 8),
    'Subduction': ('Magic Attack Bonus', 8), 'Thrashing Assault': ('Double / Triple Attack', 8), 'Diffusion Ray': ('Store TP', 8),
    'Rail Cannon': ('Magic Burst Bonus', 8), 'Restoral': ('Max HP Boost', 8), 'Sinker Drill': ('Critical Attack Bonus', 8),
    'Sweeping Gouge': ('Lizard Killer', 8), 'Molting Plumage': ('Dual Wield', 8), 'Nectarous Deluge': ('Beast Killer', 8),
    'Atra. Libations': ('Defense Bonus', 8), 'Searing Tempest': ('Attack Bonus', 8), 'Blinding Fulgor': ('Magic Evasion Bonus', 8),
    'Spectral Floe': ('Magic Attack Bonus', 8), 'Scouring Spate': ('Magic Defense Bonus', 8), 'Anvil Lightning': ('Accuracy Bonus', 8),
    'Silent Storm': ('Evasion Bonus', 8), 'Entomb': ('Defense Bonus', 8), 'Tenebral Crush': ('Magic Accuracy Bonus', 8),
    'Saurian Slide': ('Inquartata', 8), 'Palling Salvo': ('Tenacity', 8),
}

# what wsdist already gives every BLU (create_player.py, "Zahak Reborn"): taken off again before his own set is added
ASSUMED = {'Accuracy': 48, 'Ranged Accuracy': 48, 'Magic Accuracy': 36, 'Store TP': 30, 'Dual Wield': 25, 'TA': 5, 'Crit Damage': 11,
           'Skillchain Bonus': 16, 'STR': 5 + 4 + 3 + 2 - 3, 'DEX': 8 + 6 + 2 + 4 + 4 + 1 + 8 + 4, 'VIT': 4 + 7 + 4, 'AGI': 5 + 2 + 1,
           'MND': 4 + 2, 'INT': 4 - 1, 'CHR': 1 + 5 - 2}

ATTRS = ('STR', 'DEX', 'VIT', 'AGI', 'INT', 'MND', 'CHR', 'HP', 'MP')


def _norm(name):
    return re.sub(r'[^a-z0-9]', '', (name or '').lower())


_NAMES = None
_BLUE = set()       # (the ids res/spells.lua marks type="BlueMagic": only those can be set spells)


def spell_names(ids):
    """Windower res/spells.lua ids -> English names."""
    global _NAMES
    if _NAMES is None:
        names, blue = {}, set()          # (filled first, then shown: another thread never sees half a list)
        try:
            for line in open(os.path.join(checks.WINDOWER, 'res', 'spells.lua'), encoding='utf-8'):
                m = re.search(r'\[(\d+)\] = \{id=\d+,en="([^"]+)"', line)
                if m:
                    names[int(m.group(1))] = m.group(2)
                    if re.search(r'type\s*=\s*"BlueMagic"', line):
                        blue.add(int(m.group(1)))
        except OSError:
            pass
        _BLUE.update(blue)
        _NAMES = names
    return [_NAMES.get(int(i), str(i)) for i in ids or []]


def _lookup(table, name):
    n = _norm(name)
    for k, v in table.items():
        if _norm(k) == n:
            return v
    return None


def traits(names, jp_spent=0):
    """{trait: (tier count, points)} from the set spells, gifts included (jp_spent: BLU job points spent)."""
    points = {}
    for nm in names:
        t = _lookup(SPELL_TRAITS, nm)
        if t:
            points[t[0]] = points.get(t[0], 0) + t[1]
    gifts = (jp_spent >= 100) + (jp_spent >= 1200)
    out = {}
    for trait, p in points.items():
        tiers = p // 8
        if trait in TRAITS:
            tiers = min(tiers, TRAITS[trait][2])
            if tiers and trait not in NO_GIFT:
                tiers = min(tiers + gifts, len(TRAITS[trait][1]))
        elif trait == 'Double / Triple Attack':
            tiers = min(tiers, 2)
        if tiers:
            out[trait] = (tiers, p)
    return out


def stats(names, jp_spent=0):
    """{wsdist stat: value} his set spells give: traits, then the spells' own attributes."""
    import blu_spell_stats
    out = {}
    for trait, (tiers, _p) in traits(names, jp_spent).items():
        if trait in TRAITS:
            keys, values, _cap = TRAITS[trait]
            for k in keys:
                out[k] = out.get(k, 0) + values[tiers - 1]
        elif trait == 'Double / Triple Attack':
            if tiers >= 2:
                out['TA'] = out.get('TA', 0) + 5
            else:
                out['DA'] = out.get('DA', 0) + 7
    for nm in names:
        bonus = _lookup(blu_spell_stats.STATS, nm) or {}
        for k, v in bonus.items():
            out[k] = out.get(k, 0) + v
    return out


# (math audit #25, 2026-12-18) the line for BLU results while spells_read() is False: wsdist's assumed set is used, not his.
# Steward saves the set only while BLU is the main job (not /BLU); //stw find saves at once.
NOT_READ_NOTE = "Your BLU spells aren't saved yet: a usual endgame set is assumed. On BLU main job, type //stw find (Steward)."


def _known(profile=None):
    """(his saved set spells, his BLU job points spent). profile: a character's profile (checks.load_bags -> checks.LAST_PROFILE,
    the one used when profile is None). Steward saves the set (profile.blu) only while BLU is his main job. Left out: an id that
    isn't a blue spell (res/spells.lua unreadable, junk, another kind of spell), and a spell saved twice counts once."""
    pr = (profile if profile is not None else checks.LAST_PROFILE) or {}
    raw = pr.get('blu') or []
    ids = []
    for i in (raw.values() if isinstance(raw, dict) else raw):
        try:
            i = int(i)
        except (TypeError, ValueError):
            continue
        if i not in ids:
            ids.append(i)
    names = spell_names(ids)
    blue = _BLUE or None                 # (a spell list without types: any spell it names counts)
    names = [n for i, n in zip(ids, names) if n != str(i) and (blue is None or i in blue)]
    return names, (pr.get('jp') or {}).get('BLU', 0)


def spells_read(profile=None):
    """True when his own BLU set spells are known (saved by Steward while BLU was his main job, or an xigear import), so BLU sets
    are judged with his real traits. False: nothing usable saved, wsdist's assumed endgame set ("Zahak Reborn") is used: show
    NOT_READ_NOTE. Always the same as delta(profile) is not None. profile: that character's profile; None reads
    checks.LAST_PROFILE, which checks.load_bags sets from a Steward or imported file (call it right after load_bags for him)."""
    return bool(_known(profile)[0])


def delta(profile=None):
    """{wsdist stat: change} that turns wsdist's assumed BLU set into his own, or None when his set isn't known (spells_read)."""
    names, jp = _known(profile)
    if not names:
        return None
    mine = stats(names, jp)
    keys = set(mine) | set(ASSUMED)
    return {k: mine.get(k, 0) - ASSUMED.get(k, 0) for k in keys if mine.get(k, 0) != ASSUMED.get(k, 0)}


def summary(profile=None):
    """One line for the window: his BLU traits from the set spells ('' when they aren't known)."""
    names, jp = _known(profile)
    if not names:
        return ''
    t = traits(names, jp)
    parts = []
    for trait in ('Dual Wield', 'Store TP', 'Double / Triple Attack', 'Critical Attack Bonus', 'Skillchain Bonus', 'Accuracy Bonus',
                  'Attack Bonus', 'Magic Attack Bonus', 'Fast Cast', 'Magic Burst Bonus'):
        if trait in t:
            tiers = t[trait][0]
            if trait in TRAITS:
                v = TRAITS[trait][1][tiers - 1]
                parts.append(f"{trait} {v}{'%' if trait in ('Dual Wield', 'Critical Attack Bonus', 'Skillchain Bonus', 'Fast Cast', 'Magic Burst Bonus') else ''}")
            else:
                parts.append('Triple Attack 5%' if tiers >= 2 else 'Double Attack 7%')
    return f"Your {len(names)} set blue spells: " + (', '.join(parts) if parts else 'no fighting traits')
