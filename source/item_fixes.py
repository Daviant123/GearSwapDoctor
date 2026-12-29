"""Numbers wsdist's gear list has wrong or leaves out, set to what the game's own item text says (2026-12-29, his request: "any other types
of damage or potency modifiers and make sure doctor is reading them correctly"). Found by comparing all 940 plain items and every ranked one
with Windower's item texts (tests/test_item_fixes.py does it again on every run), and with BG Wiki's Magic Burst / Burst Affinity tables.

  SET   {item: {stat: the right number}}      the plain item (and an ultimate weapon's R15)
  ADD   {item: {stat: what is missing}}       every version wsdist lists of it (ranks, paths, cape rolls): the item's own stat, no augment

apply(index) changes wsdist's entries in memory once; wsdist's files stay as they are. A number wsdist corrects later is simply the same."""
import re

SET = {
    # burst damage that wasn't counted at all
    "Archmage's Gloves +3": {'Magic Burst Damage': 20},
    "Spaekona's Sabots +3": {'Magic Burst Damage': 10},
    # "Burst Affinity" gear (BG Wiki: the spell's stat share x2 becomes x2.21 with Hashishin Basmak +3)
    'Hashishin Basmak +3': {'Burst Affinity': 21},
    "Assimilator's Shalwar +3": {'Burst Affinity': 16}, "Assimilator's Shalwar +4": {'Burst Affinity': 16},
    # "Combat skills +30, Magic skills +30": the magic half was missing
    'Hoxne Torque': {'Elemental Magic Skill': 30, 'Blue Magic Skill': 30, 'Ninjutsu Skill': 30},
    # accuracy, attack, attributes, haste, magic
    'Ragnarok': {'Accuracy': 60}, 'Guttler': {'Attack': 70}, 'Sanctity Necklace': {'Accuracy': 10}, 'Donar Gun': {'Ranged Accuracy': 27, 'Recycle': 10},
    'Ashera Harness': {'Ranged Accuracy': 45}, 'Hauksbok Arrow': {'Ranged Accuracy': 30},
    'Karambit': {'Magic Accuracy Skill': 250}, 'Ukonvasara': {'Magic Accuracy Skill': 228}, 'Mandau': {'Magic Damage': 155},
    'Reikiko': {'Crit Rate': 0, 'Crit Damage': 5},
    'Air Knife': {'DMG': 114, 'AGI': 40, 'Accuracy': 50}, 'Dragon Fangs': {'DMG': 217, 'DEX': 40, 'Accuracy': 50},
    'Yagyu Darkblade': {'DMG': 173, 'DEX': 40, 'Accuracy': 50, 'Ranged Accuracy': 50, 'Magic Accuracy': 50},
    "Wizard's Rod": {'DMG': 165, 'INT': 40, 'Magic Accuracy': 50, 'Magic Attack': 45, 'Magic Damage': 272},
    'Ice Brand': {'DMG': 201, 'INT': 40, 'Accuracy': 50, 'Magic Accuracy': 50, 'Magic Attack': 45, 'Magic Damage': 257},
    'Flametongue': {'DMG': 201, 'STR': 40, 'Accuracy': 50, 'Magic Accuracy': 50},
    'Onion Sword III': {'DMG': 183, 'DEX': 40, 'Accuracy': 50},
    'Orion Bracers +3': {'INT': 22, 'MND': 40, 'CHR': 27}, 'Orion Beret +3': {'VIT': 27},
    'Piety Cap +3': {'Magic Accuracy': 37}, 'Piety Bliaut +3': {'Magic Accuracy': 40}, 'Piety Mitts +3': {'Magic Accuracy': 38},
    'Piety Pantaloons +3': {'Magic Accuracy': 39}, 'Piety Duckbills +3': {'Magic Accuracy': 36},
    'Pteroslaver Brais +3': {'Magic Accuracy': 39}, "Fallen's Flanchard +3": {'Magic Accuracy': 39}, "Fallen's Cuirass +3": {'Magic Attack': 60},
    'Pedagogy Mortarboard +3': {'Accuracy': 37}, 'Hizamaru Somen +2': {'Accuracy': 44, 'Martial Arts': 13}, 'Hizamaru Kote +2': {'Attack': 25},
    'Ankusa Jackcoat +4': {'STR': 43, 'VIT': 39, 'INT': 40, 'Accuracy': 45, 'Magic Accuracy': 45, 'Attack': 75, 'Evasion': 94, 'Magic Evasion': 124},
    'Mummu Jacket +2': {'STR': 28, 'Crit Rate': 9}, 'Azimuth Coat +2': {'INT': 45}, 'Azimuth Coat +3': {'INT': 50}, "Archmage's Tonban +3": {'INT': 50},
    'Arbatel Pants +2': {'Magic Accuracy': 84}, 'Arbatel Pants +3': {'Magic Attack': 54}, 'Arbatel Bracers +2': {'Magic Damage': 22},
    'Lethargy Houseaux +2': {'Magic Attack': 45, 'MND': 27}, 'Wicce Chausses +2': {'VIT': 18}, 'Wicce Chausses +3': {'VIT': 23},
    'Wicce Sabots +2': {'Gear Haste': 3}, 'Wicce Sabots +3': {'Gear Haste': 3}, 'Jhakri Robe +2': {'Gear Haste': 1}, 'Vitiation Gloves +4': {'Gear Haste': 3},
    "Ninurta's Sash": {'Gear Haste': 6}, 'Perdition Slops': {'Gear Haste': 5},
    "Anchorite's Crown +3": {'MND': 34}, "Anchorite's Cyclas +3": {'DEX': 35, 'VIT': 36}, 'Wakido Kote +3': {'MND': 37}, 'Wakido Haidate +3': {'CHR': 22},
    'Wakido Sune-Ate +3': {'DEX': 28, 'CHR': 37}, 'Vishap Finger Gauntlets +3': {'MND': 36}, 'Bhikku Cyclas +2': {'CHR': 28},
    "Peltast's Vambraces +2": {'CHR': 26}, 'Amin Turban': {'VIT': 25},
    "Chasseur's Bottes +2": {'Quick Draw Damage%': 28}, "Chasseur's Bottes +3": {'Quick Draw Damage%': 31},
    'Wakido Domaru +4': {'DT': -8}, 'Alber Strap': {'PDT': -2}, 'Crematio Earring': {'Staff Skill': 5},
    'Levante Dagger': {'Subtle Blow': 8}, 'Dampening Tam': {'Subtle Blow': 8}, "Skulker's Earring +1": {'Subtle Blow': 6}, "Skulker's Earring +2": {'Subtle Blow': 7},
    'Boii Earring +1': {'Subtle Blow': 6}, 'Boii Earring +2': {'Subtle Blow': 7}, 'Sacro Breastplate': {'Subtle Blow': 15}, 'Oshosi Gloves +1': {'Subtle Blow': 15},
    'Herculean Gloves': {'Subtle Blow': 5}, 'Herculean Boots': {'Subtle Blow': 6}, 'Apate Ring': {'Subtle Blow': 5}, 'Clotharius Torque': {'Subtle Blow': 4},
    'Hachiya Hatsuburi +3': {'Subtle Blow': 9}, 'Sherida Earring': {'Subtle Blow II': 5},
    # evasion, magic evasion, magic defense (the damage-taken and evasion sets)
    'Boii Mask +2': {'Evasion': 76}, 'Boii Lorica +2': {'Evasion': 84}, 'Enki Strap': {'Magic Evasion': 10}, 'Amar Cluster': {'Evasion': 10},
    'Hashishin Bazubands +2': {'Evasion': 64, 'Magic Evasion': 77, 'Magic Defense': 6}, 'Hashishin Bazubands +3': {'Evasion': 74, 'Magic Defense': 7},
    "Spaekona's Petasos +3": {'Evasion': 56, 'Magic Evasion': 95}, 'Hachiya Tekko +3': {'Evasion': 52}, 'Totemic Trousers +3': {'Evasion': 58},
    'Luhlaza Keffiyeh +3': {'Evasion': 64, 'Magic Evasion': 73, 'Magic Defense': 4}, 'Luhlaza Jubbah +3': {'Evasion': 69, 'Magic Evasion': 84, 'Magic Defense': 8},
    'Luhlaza Bazubands +3': {'Evasion': 57, 'Magic Evasion': 57, 'Magic Defense': 4}, 'Luhlaza Shalwar +3': {'Evasion': 58, 'Magic Evasion': 89, 'Magic Defense': 7},
    'Luhlaza Charuqs +3': {'Evasion': 92, 'Magic Evasion': 89, 'Magic Defense': 7}, 'Futhark Mitons +3': {'Evasion': 44, 'Magic Evasion': 57},
    'Volte Harness': {'Evasion': 88}, 'Null Masque': {'Evasion': 100, 'Magic Evasion': 100}, 'Balder Earring +1': {'Evasion': 10},
    'Shukuyu Ring': {'Magic Evasion': 5}, 'Sroda Tathlum': {'Magic Evasion': -10}, 'Sroda Earring': {'Evasion': -10, 'Magic Evasion': -10}, 'Welkin Crown': {'Magic Defense': 5},
    'Ankusa Gaiters +3': {'PDT': 0},          # (the pet's: "Pet: Evasion+38 Physical Damage taken-5%")
}

ADD = {
    'Kunimitsu': {'Gear Haste': 2, 'Skillchain Bonus': 5}, 'Tsuru': {'Magic Accuracy': 40}, "Agwu's Axe": {'Magic Accuracy Skill': 242},
    "Agwu's Claymore": {'Skillchain Bonus': 10}, "Ikenga's Lance": {'VIT': 15}, 'Sagitta': {'DT': -10}, "Mpaca's Bow": {'Recycle': 10},
    'Montante +1': {'Store TP': 11}, 'Blistering Sallet +1': {'PDT': -3}, "Scout's Gorget +1": {'Ranged Accuracy': 20}, "Scout's Gorget +2": {'Ranged Accuracy': 25},
    'Beastmaster collar +1': {'Magic Accuracy': 20}, 'Beastmaster collar +2': {'Magic Accuracy': 25}, 'Carmine Scale Mail +1': {'MDT': -4},
    'Amalric Gages +1': {'Elemental Magic Skill': 14}, 'Amalric Slops +1': {'Skillchain Bonus': 9}, 'Adhemar Gamashes +1': {'True Shot': 2},
    "Smertrios's Mantle": {'Skillchain Bonus': 3}, "Belenus's Cape": {'Double Shot Damage%': 20},
}

_DONE = set()


# one rank only (wsdist's name for it): BG Wiki "Dynamis Divergence Weapon Augments" and "Ultimate Weapon Augments", read 2026-12-29. wsdist gives the
# plain relic / empyrean weapon some of what only its R15 has.
RANK = {
    'Xiucoatl R25': {'Weapon Skill Damage': 15}, 'Bhima R25C': {'DMG': 202},
    'Mandau': {'TA Damage%': 0}, 'Ragnarok': {'Crit Damage': 0}, 'Yoichinoyumi': {'Crit Rate': 0}, 'Ukonvasara': {'DEX': 0}, 'Gambanteinn': {'MND': 0},
}


def apply(index):
    """Correct wsdist's entries ({lower-case name: [entries]}) in place, once."""
    if id(index) in _DONE:
        return index
    _DONE.add(id(index))
    for name, stats in SET.items():
        for e in index.get(name.lower(), ()):
            # (a relic, mythic or empyrean weapon's R15 has the same own stats: its ranks only add weapon skill damage and the like)
            if e.get('Name2') == e.get('Name') or e.get('Name2') == name + ' R15':
                for k, v in stats.items():
                    e[k] = v
    for name, stats in ADD.items():
        for e in index.get(name.lower(), ()):
            for k, v in stats.items():
                if not e.get(k):                      # (wsdist has it by now: nothing to add)
                    e[k] = v
    for rank, stats in RANK.items():
        for e in index.get(re.sub(r' R\d+[A-D]?$', '', rank).lower(), ()):
            if e.get('Name2') == rank:
                e.update(stats)
    return index


# pieces read from the game's text whose words mean something else there: "Quick Draw"+n is flat damage on Laksamana's, a percentage on Chasseur's
OWN = {"chasseur's bottes": {'Quick Draw Damage': 0, 'Quick Draw Damage%': 22}, "chasseur's bottes +1": {'Quick Draw Damage': 0, 'Quick Draw Damage%': 25}}


def own(entry):
    """The same for an entry built from the game's text (wsdist doesn't list the piece)."""
    for k, v in OWN.get((entry.get('Name') or '').lower(), {}).items():
        entry[k] = v
        if not v:
            entry.pop(k)
    return entry
