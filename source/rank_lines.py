"""
GearSwap Doctor: what a ranked piece's "Path: A" / "Rank: 15" stands for, as augment lines (2026-12-29).

The game writes only the path and the rank on a ranked piece, never its stats. wsdist knows them for weapon skill / TP / nuke sets, but every set
that is judged from the item's text (enfeebling, enhancing, fast cast, idle, cures, abilities ...) saw nothing: a Duelist's Torque +2 R25 was its
bare self, without INT & MND +15 and both durations +25 %. expand() writes the lines out, so the text readers count them like any other augment.

Sources (BG Wiki, read 2026-12-29): the item pages' "Augment Path" tables (TABLES: every rank), the pages that list only the top rank (TOP: the
ranks between are filled in evenly, a line opening at rank 1, 6 and 11 as in every table that is listed whole), "JSE Necks" (NECKS: rank 15, 20 and
25, a rank gives the same on every quality, so a +1 at rank 15 has what a NQ has there). Odyssey (Sheol Gaol) gear: odyssey_ranks_data.py.
"""
import re

import odyssey
import stat_words

PATH_RX, RANK_RX = re.compile(r'^Path: ?([A-D])', re.I), re.compile(r'^Rank: ?(\d+)', re.I)
_ALL = ('STR', 'DEX', 'VIT', 'AGI', 'INT', 'MND', 'CHR')

# {item name in lower case: [(line with # for the number, its value at rank 1 ... 15)]}
TABLES = {
    'demers. degen +1': [('Accuracy+# Mag. Acc.+#', [3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36, 39, 42, 45]),
        ('DEX+#', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
        ('Sword enhancement spell damage +#%', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 10, 20, 30, 40, 50])],
    'kustawi +1': [('Rng. Atk.+#', [2, 4, 6, 8, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]),
        ('Rng. Acc.+# Mag. Acc.+#', [0, 0, 0, 0, 0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40]),
        ('Enmity-#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5])],
    'loxotic mace +1': [('DMG:+#', [3, 6, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27, 29, 31, 33]),
        ('Accuracy+# Mag. Acc.+#', [0, 0, 0, 0, 0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40]),
        ('Weapon skill damage +#%', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 4, 6, 8, 10])],
    'montante +1': [('DMG:+#', [2, 4, 6, 8, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]),
        ('Accuracy+# Mag. Acc.+#', [0, 0, 0, 0, 0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40]),
        ('HP+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 20, 40, 60, 80, 100])],
    'tanmogayi +1': [('DMG:+#', [1, 2, 3, 4, 5, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11]),
        ('Accuracy+# Mag. Acc.+#', [0, 0, 0, 0, 0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40]),
        ('Attack+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 8, 18, 24, 32, 40])],
    'ternion dagger +1': [('DMG:+#', [2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17]),
        ('Accuracy+# Mag. Acc.+#', [0, 0, 0, 0, 0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40]),
        ('Weapon skill damage +#%', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 5])],
    'marin staff +1': [('"Mag. Atk. Bns."+#', [3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 32, 34, 36, 38, 40]),
        ('Accuracy+# Mag. Acc.+#', [0, 0, 0, 0, 0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40]),
        ('INT/MND+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 4, 6, 8, 10])],
    'contemplator +1': [('Mag. Acc.+#', [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 54, 58, 62, 64, 70]),
        ('Enfeebling magic skill +#', [0, 0, 0, 0, 0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20]),
        ('MND+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 4, 6, 8, 10])],
    'ajax +1': [('Shield block rate +#%', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 10, 10]),
        ('Enhancing magic received duration +#%', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])],
    'forfend +1': [('Accuracy+#', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]),
        ('Mag. Acc.+#', [0, 0, 0, 0, 0, 2, 4, 6, 8, 10, 11, 12, 13, 14, 15]),
        ('Enhancing magic skill +#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 4, 6, 8, 10])],
    'blistering sallet +1': [('Accuracy+# Mag. Acc.+#', [3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36, 39, 42, 45]),
        ('Critical hit rate +#%', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
        ('STR/DEX+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 5, 10, 15, 20, 25])],
    'loess barbuta +1': [('Enmity+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 10]),
        ('Damage taken -#%', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 10]),
        ('All Attr.+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 10])],
    'cohort cloak +1': [('Mag. Acc.+#', [10, 20, 30, 40, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100]),
        ('"Mag. Atk. Bns."+#', [0, 0, 0, 0, 0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100]),
        ('All Attr.+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 8, 12, 16, 20])],
    'emet harness +1': [('Evasion+#', [2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30]),
        ('Accuracy+#', [0, 0, 0, 0, 0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40]),
        ('All Attr.+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 4, 6, 8, 10])],
    'ros. jaseran +1': [('Mag. Acc.+#', [3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36, 39, 42, 45]),
        ('Damage taken -#%', [0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5]),
        ('All Attr.+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 4, 6, 8, 10])],
    'gazu bracelets +1': [('Accuracy+#', [4, 8, 12, 16, 20, 24, 27, 30, 33, 36, 39, 42, 45, 47, 50]),
        ('Haste+#%', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
        ('All Attr.+#', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 4, 6, 8, 10])],
    'tatena. gote +1': [('Accuracy+#', [3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 32, 34, 36, 38, 40]),
        ('All Attr.+#', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
        ('"Triple Attack"+#%', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 4])],
    'tatena. sune. +1': [('Accuracy+#', [4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60]),
        ('All Attr.+#', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
        ('"Triple Attack"+#%', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 3])],
    # (Sailfi Belt +1 and Alabaster Earring: wsdist_runner.RANK_TABLES has the same numbers, read 2026-12-19)
    'sailfi belt +1': [('STR+#', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]),
        ('"Double Attack"+#%', [0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5])],
    'alabaster earring': [('Accuracy+# Rng. Acc.+# Mag. Acc.+#', list(range(1, 16)) + [15] * 15), ('All Attr.+#', [0] * 15 + list(range(1, 11)) + [10] * 5),
        ('"Store TP"+#', [0] * 25 + [1, 2, 3, 4, 5])],
    'acuity belt +1': [('Mag. Acc.+#', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]),
        ('INT+#', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])],
    "aurist's cape +1": [('Accuracy+# Mag. Acc.+#', [2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 21, 22, 23, 24, 25]),
        ('INT/MND+#', [0, 0, 0, 0, 0, 3, 6, 9, 12, 15, 17, 19, 21, 23, 25])],
    'bathy choker +1': [('Evasion+#', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]),
        ('"Counter"+#', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])],
    'arete del luna +1': [('"Resist Sleep"+#', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]),
        ('"Resist Charm"+#', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 7, 9, 11, 13, 15])],
    'cacoethic ring +1': [('DEX+#', [1, 2, 3, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10]),
        ('AGI+#', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])],
    'fi follet cape +1': [('"Fast Cast"+#%', [1, 2, 3, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10]),
        ('Spell interruption rate down #%', [0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5])],
    'gelatinous ring +1': [('VIT+#', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]),
        ('HP+#', [0, 0, 0, 0, 0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100])],
    'metamor. ring +1': [('Mag. Acc.+#', [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 10, 10]),
        ('INT/MND/CHR+#', [0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])],
}

# top rank (15) only
TOP = {
    'aizkora +1': ['Accuracy+45 Mag. Acc.+45', '"Triple Attack"+3%', 'Quadruple Attack +3%'],
    'combuster +1': ['DMG:+19', 'Accuracy+40 Mag. Acc.+40', '"Store TP"+10'],
    'anathema harpe +1': ['DMG:+20', 'Accuracy+40 Mag. Acc.+40', 'Critical hit rate +10%'],
    'beheader +1': ['DMG:+53', 'Accuracy+40 Mag. Acc.+40', 'Haste+10%'],
    'buramgh +1': ['DMG:+30', 'Pet: Accuracy+30 Mag. Acc.+30', 'Accuracy+35 Mag. Acc.+35'],
    'fists of fury +1': ['DMG:+14', 'Accuracy+40 Mag. Acc.+40', '"Regen"+5'],
    'comeuppances +1': ['DEX+20', 'Accuracy+40 Mag. Acc.+40', '"Store TP"+10'],
    'emeici +1': ['DMG:+30', 'Accuracy+30 Mag. Acc.+30', 'Critical hit rate +10%'],
    'gae derg +1': ['DMG:+62', 'Accuracy+40 Mag. Acc.+40', '"Store TP"+8'],
    'habilitator +1': ['DMG:+21', 'Accuracy+40 Mag. Acc.+40', 'STR/DEX/CHR+10'],
    'flyssa +1': ['DMG:+10', 'Accuracy+40 Mag. Acc.+40', 'Damage taken -5%'],
    'jugo kukri +1': ['DMG:+13', 'Accuracy+40 Mag. Acc.+40', 'Evasion+20'],
    'kunimune +1': ['TP Bonus +500', 'Accuracy+30 Mag. Acc.+30', 'STR+10'],
    'kladenets +1': ['DMG:+50', 'Accuracy+40 Mag. Acc.+40', '"Fast Cast"+10%'],
    'mdomo axe +1': ['DMG:+24', 'Accuracy+40 Mag. Acc.+40', 'Pet: Accuracy+50 Mag. Acc.+50'],
    'norifusa +1': ['DMG:+10', 'Accuracy+40 Mag. Acc.+40', 'Skillchain dmg. +20%'],
    'perun +1': ['Rng. Atk.+45', 'Rng. Acc.+30 Mag. Acc.+30', '"Snapshot"+5'],
    'pixquizpan +1': ['DMG:+36', 'Accuracy+40 Mag. Acc.+40', '"Mag. Atk. Bns."+50'],
    'nullis +1': ['DMG:+33', 'Accuracy+40 Mag. Acc.+40', 'Dark magic skill +10'],
    'raicho +1': ['DMG:+20', 'Accuracy+40 Mag. Acc.+40', '"Mag. Def. Bns."+5'],
    'pukulatmuj +1': ['DMG:+38', 'Accuracy+30 Mag. Acc.+30', 'Sword enhancement spell damage +150%'],
    'tancho +1': ['DMG:+25', 'Accuracy+20 Rng. Acc.+20 Mag. Acc.+20', '"Mag. Atk. Bns."+20'],
    'sangarius +1': ['DMG:+35', 'Accuracy+30 Mag. Acc.+30', 'Quadruple Attack +3%'],
    'triska scythe +1': ['DMG:+56', 'Accuracy+40 Mag. Acc.+40', 'Critical hit rate +10%'],
    'ushenzi +1': ['DMG:+28', 'Accuracy+40 Mag. Acc.+40', 'Potency of "Cure" effects received +10%'],
    'magesmasher +1': ['DMG:+45', 'Accuracy+30 Mag. Acc.+30', 'Weapon skill damage +15%'],
    'ababinili +1': ['Healing magic skill +10', 'Enhancing magic skill +10', 'Damage taken -10%'],
    'pouwhenua +1': ['DMG:+45', 'Accuracy+30 Mag. Acc.+30', '"Store TP"+10'],
    'septoptic +1': ['DMG:+10', 'Accuracy+40 Mag. Acc.+40', '"Mag. Atk. Bns."+30'],
    'imati +1': ['DMG:+17', 'Rng. Acc.+40', '"Snapshot"+10'],
    'antitail +1': ['Magic Evasion+15', '"Double Attack"+3%'],
    'malison +1': ['Rng. Atk.+45', 'Rng. Acc.+40 Mag. Acc.+40', 'DMG:+5'],
    'wingcutter +1': ['Accuracy+10', 'Evasion+10'],
    'paloma bow +1': ['DMG:+9', 'Rng. Acc.+40', '"Rapid Shot"+15'],
    'deliverance +1': ['Accuracy+30 Mag. Acc.+30', 'Shield skill +10'],
    'evalach +1': ['HP+150', 'Shield skill +10', 'Accuracy+20 Mag. Acc.+20'],
    'refined grip +1': ['DEF+20', 'Parrying skill +10'],
    'mengado +1': ['"Snapshot"+15', 'DMG:+10', 'Rng. Acc.+20'],
    'rigorous grip +1': ['Attack+30', 'STR+15'],
    'adorned helm +1': ['Accuracy+45 Mag. Acc.+45', 'Attack+50', 'All Attr.+10'],
    'alhazen hat +1': ['All Attr.+30', 'Evasion+50', 'Accuracy+25 Rng. Acc.+25 Mag. Acc.+25'],
    'hike khat +1': ['Physical damage taken -10%', 'Pet: Damage taken -5%', 'All Attr.+10'],
    'imp. wing hair. +1': ['Accuracy+35', 'Magic Evasion+100', 'Critical hit rate +10%'],
    'stinger helm +1': ['Accuracy+30 Mag. Acc.+30', 'Physical damage limit +5%', 'All Attr.+10'],
    'agony jerkin +1': ['Attack+60', '"Store TP"+10', 'All Attr.+10'],
    'lugra cloak +1': ['Mag. Acc.+60', 'Spell interruption rate down 20%', 'All Attr.+20'],
    'hime domaru +1': ['Accuracy+45', '"Double Attack"+5%', 'All Attr.+10'],
    'obviat. cuirass +1': ['Magic Evasion+60', 'Enmity+5', 'All Attr.+10'],
    'tatena. harama. +1': ['Accuracy+30', 'All Attr.+10', '"Triple Attack"+5%'],
    'shomonjijoe +1': ['Avatar: TP Bonus +300', 'Avatar: Accuracy+30 Mag. Acc.+30', 'Avatar: All Attr.+10'],
    'asteria mitts +1': ['MP+45', 'Avatar: Accuracy+40 Mag. Acc.+40', 'Avatar: Magic burst damage +10'],
    'kachi. kote +1': ['Attack+45', 'Accuracy+30 Mag. Acc.+30', 'All Attr.+10'],
    'macabre gaunt. +1': ['Magic Evasion+75', 'Occ. inc. resist. to stat. ailments +10', 'All Attr.+10'],
    'lamassu mitts +1': ['Avatar: All Attr.+30', 'Avatar: Accuracy+40 Mag. Acc.+40', 'Avatar perpetuation cost -5'],
    'assid. pants +1': ['Avatar: Accuracy+35 Mag. Acc.+35', 'Avatar: All Attr.+20', 'MP+20'],
    'shigure tekko +1': ['Evasion+90', 'Magic Evasion+80', 'All Attr.+10'],
    'tatena. haidate +1': ['Accuracy+60', 'All Attr.+10', '"Triple Attack"+3%'],
    'hippo. socks +1': ['"Resist Bind"+45', 'Evasion+20', 'All Attr.+10'],
    'augury cuisses +1': ['Attack+60', '"Mag. Atk. Bns."+30', 'All Attr.+10'],
    'zoar subligar +1': ['Accuracy+30', 'Critical hit rate +5%', 'All Attr.+10'],
    'hygieia clogs +1': ['"Cure" potency +15%', 'Healing magic skill +10', 'All Attr.+10'],
    'jute boots +1': ['DEX/AGI+15', 'Magic Evasion+30', 'All Attr.+10'],
    'regal pumps +1': ['Healing magic skill +10', 'Enhancing magic skill +10', 'All Attr.+10'],
    'apeile ring +1': ['DEF+20', '"Mag. Def. Bns."+5'],
    'canto necklace +1': ['Mag. Acc.+15', 'CHR+10'],
    'domin. earring +1': ['Accuracy+10', 'DEX+6'],
}

# JSE necks: (line, at rank 15, at rank 20, at rank 25)
NECKS = {
    "warrior's beads|war. beads": [('HP+#', 50, 75, 100), ('STR/DEX+#', 10, 12, 15), ('"Double Attack"+#%', 5, 6, 7)],
    "monk's nodowa|mnk. nodowa": [('DEX/MND+#', 10, 12, 15), ('"Kick Attacks"+#', 15, 20, 25), ('Physical damage limit +#%', 6, 8, 10)],
    "cleric's torque|clr. torque": [('INT/MND+#', 10, 12, 15), ('Enmity-#', 15, 20, 25), ('"Fast Cast"+#%', 6, 8, 10)],
    "sorcerer's stole|src. stole": [('INT/MND+#', 10, 12, 15), ('Magic burst damage +#', 6, 8, 10), ('Magic burst accuracy +#', 15, 20, 25)],
    "duelist's torque|dls. torque": [('INT/MND+#', 10, 12, 15), ('Enh. Mag. eff. dur. +#', 15, 20, 25), ('Enf. Mag. eff. dur. +#', 15, 20, 25)],
    "assassin's gorget|asn. gorget": [('DEX/AGI+#', 10, 12, 15), ('Evasion+#', 15, 20, 25), ('"Triple Attack"+#%', 2, 3, 4)],
    "knight's beads|knight's bead necklace|kgt. beads": [('HP+#', 30, 45, 60), ('VIT/MND+#', 10, 12, 15), ('Damage taken -#%', 5, 6, 7)],
    'abyssal beads': [('STR+#', 15, 20, 25), ('"Store TP"+#', 5, 6, 7), ('Physical damage limit +#%', 6, 8, 10)],
    'beastmaster collar|bst. collar': [('STR/DEX+#', 10, 12, 15), ('Physical damage limit +#%', 6, 8, 10), ('Pet: "Double Attack"+#%', 15, 20, 25)],
    "bard's charm": [('DEX/CHR+#', 15, 20, 25), ('"Store TP"+#', 5, 6, 7), ('Physical damage limit +#%', 6, 8, 10)],
    "scout's gorget": [('AGI+#', 15, 20, 25), ('"Store TP"+#', 5, 6, 7), ('Physical damage limit +#%', 6, 8, 10)],
    "samurai's nodowa|sam. nodowa": [('STR+#', 15, 20, 25), ('"Store TP"+#', 5, 6, 7), ('Physical damage limit +#%', 6, 8, 10)],
    'ninja nodowa': [('DEX/AGI+#', 10, 12, 15), ('"Daken"+#', 15, 20, 25), ('Physical damage limit +#%', 6, 8, 10)],
    "dragoon's collar|dgn. collar": [('STR/VIT+#', 10, 12, 15), ('Physical damage limit +#%', 6, 8, 10), ('Wyvern: Damage taken -#%', 15, 20, 25)],
    "summoner's collar|smn. collar": [('MP+#', 30, 40, 50), ('Avatar: All Attr.+#', 15, 20, 25), ('"Blood Pact" damage +#', 6, 8, 10)],
    'mirage stole': [('STR/DEX+#', 15, 20, 25), ('"Store TP"+#', 5, 6, 7), ('Critical hit rate +#%', 3, 4, 5)],
    'commodore charm|comm. charm': [('STR/AGI+#', 10, 12, 15), ('Magic Damage+#', 15, 20, 25), ('"Mag. Atk. Bns."+#', 5, 6, 7)],
    "puppetmaster's collar|pup. collar": [('DEX/AGI+#', 10, 12, 15), ('Physical damage limit +#%', 6, 8, 10), ('Pet: "Mag. Atk. Bns."+#', 15, 20, 25)],
    'etoile gorget': [('DEX/CHR+#', 15, 20, 25), ('"Store TP"+#', 5, 6, 7), ('Physical damage limit +#%', 6, 8, 10)],
    'argute stole': [('INT/MND+#', 10, 12, 15), ('Magic Damage+#', 15, 20, 25), ('Helix eff. dur. +#%', 6, 8, 10)],
    'bagua charm': [('MP+#', 30, 40, 50), ('Luopan duration +#%', 15, 20, 25), ('Luopan: Absorbs damage +#%', 6, 8, 10)],
    'futhark torque': [('HP+#', 30, 45, 60), ('STR/MND+#', 10, 12, 15), ('Damage taken -#%', 5, 6, 7)],
}
_NECK = {n: v for k, v in NECKS.items() for n in k.split('|')}


def _between(at, rank, start):
    """A JSE neck line's value at a rank: BG Wiki gives ranks 15 / 20 / 25; the ranks between are filled in evenly, rounded down."""
    a, b, c = at
    if rank < start:
        return 0
    if rank <= 15:
        return int(a * (rank - start + 1) / (15 - start + 1))
    if rank <= 20:
        return int(a + (b - a) * (rank - 15) / 5)
    return int(b + (c - b) * (min(rank, 25) - 20) / 5)


def top_rank(name):
    """The most a piece can be ranked: Odyssey (and the Alabaster Earring) 30, a JSE neck 15 / 20 / 25 by its quality, the rest 15."""
    n = str(name).lower()
    if odyssey.known(name):
        return odyssey.TOP
    if re.sub(r' \+\d$', '', n) in _NECK:
        return 25 if n.endswith('+2') else 20 if n.endswith('+1') else 15
    if n in TABLES:
        return len(TABLES[n][0][1])
    return 15


def known(*names):
    return any(odyssey.known(n) or str(n).lower() in TABLES or str(n).lower() in TOP or re.sub(r' \+\d$', '', str(n).lower()) in _NECK for n in names)


def lines(name, path, rank):
    """The augment lines of one piece at a path and rank; [] when this file doesn't know the piece."""
    n = str(name).lower()
    rank = max(0, min(int(rank), top_rank(name)))
    if not rank:
        return []
    out = []
    if odyssey.known(name):
        out = odyssey.lines_at(name, path, rank)
    elif n in TABLES:
        out = [t.replace('#', str(v[rank - 1])) for t, v in TABLES[n] if v[rank - 1]]
    elif n in TOP:
        for i, line in enumerate(TOP[n]):
            start = 1 + 5 * i
            part = (rank - start + 1) / (15 - start + 1)
            if part > 0:
                line = re.sub(r'\d+', lambda m, p=part: str(int(int(m.group()) * p)), line)
                if not re.search(r'[+\- ]0(?!\d)', line):
                    out.append(line)
    else:
        neck = _NECK.get(re.sub(r' \+\d$', '', n))
        for i, (t, *at) in enumerate(neck or []):
            v = _between(at, rank, 1 + 5 * i)
            if v:
                out.append(t.replace('#', str(v)))
    return [y for x in out for y in plain(x)]


def plain(line):
    """A BG Wiki line in the words the game uses on augments, one stat each: 'INT/MND+15' -> INT+15, MND+15; 'All Attr.+10' -> all seven."""
    m = re.fullmatch(r'((?:Pet: |Avatar: )?)(All Attr\.|[A-Z]{3}(?:/[A-Z]{3})+) ?\+(\d+)', line.strip())
    if not m:
        return [line]
    names = _ALL if m.group(2).startswith('All') else m.group(2).split('/')
    return [f'{m.group(1)}{s}+{m.group(3)}' for s in names]


def expand(names, augments):
    """augments, with what "Path: X" (and "Rank: n") gives written out. names: the item's names (short, long). A path with no rank - how
    GearSwap files write it - counts as the top rank, as wsdist_runner takes it; the copies read from his bags have their own rank."""
    augs = [str(a) for a in augments or []]
    path = next((m.group(1).upper() for m in map(PATH_RX.match, augs) if m), None)
    if path is None:
        return augs
    name = next((n for n in names if n and known(n)), None)
    if name is None:
        return augs
    rank = next((int(m.group(1)) for m in map(RANK_RX.match, augs) if m), None)
    return augs + lines(name, path, top_rank(name) if rank is None else rank)


def read(names, augments):
    """The augments of a piece as every text reader wants them: ranks written out, short words made long."""
    return [w for w in map(stat_words.words, expand(names, augments)) if w]
