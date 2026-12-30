"""
GearSwap Doctor: one spelling for every stat (2026-12-29).

The game writes the same stat many ways: "Magic Accuracy+20" on most item texts, "Mag. Acc.+20" / "Mag. Acc+20 /Mag. Dmg.+20" on augments, "Magic
Acc.+" on Laevateinn, "Mag. Eva.+", "Acc.+", "Atk.+" and "M. Def. B."+ on empyrean +2 / +3 armor whose text is long, "Enfeebling Magic effect" (big M)
on the Duelist's Torque. A reader that knows one spelling counts the others as nothing. words() and text() turn them all into the long one, before any
reader sees them. Checked against every augment text Windower knows (addons\\libs\\extdata.lua) and every level 99 item text: tests/test_stat_words.py.
A pet's part ("Pet:", "Avatar:" ...) keeps its own words: pup.py reads those.
"""
import re

_PET = re.compile(r'\b(?:Summoned Pet|Pet|Avatar|Automaton|Wyvern|Luopan):')
AFFINITY = re.compile(r'(?:Fire|Ice|Wind|Earth|Lightning|Thunder|Water|Light|Dark) Affin')
_SHORT = [(re.compile(rx), to) for rx, to in [
    # one element's bonus is not Magic Atk. Bonus or accuracy for every spell (Pixie Hairpin +1: 'Dark Elemental "Magic Atk. Bonus"+28')
    (r'\b(Fire|Ice|Wind|Earth|Lightning|Thunder|Water|Light|Dark) [Ee]lemental\s+(?:"Magic Atk\. Bonus"|Magic Attack) ?\+(\d+)', r'\1 element bonus:\2'),
    (r'\b(Fire|Ice|Wind|Earth|Lightning|Thunder|Water|Light|Dark) [Ee]lemental\s+Magic Accuracy ?\+(\d+)', r'\1 element accuracy:\2'),
    # a space before the number (Kaja / Pandit's Staff 'Magic Damage +217', Premium Hearts 'Accuracy +50')
    (r'(?<!")\b(Accuracy|Attack|Evasion|Haste|Magic Damage) (?=\+\d)', r'\1'),
    # the game's own typing errors on +4 and Odyssey armor (Luhlaza Jubbah +1 '"Refesh"+2', Spae. Petasos +4 'Magic Atk. Bonus"+25', Noble Redingote
    # 'Magic Attack+40', Peda. Bracers +4 '"Cure" potencyII +3%', Brioso Just. +4 'Song casting time -15%')
    (r'"Refesh"', '"Refresh"'), (r'(?<!")\bMagic Atk\. Bonus" ?(?=\+)', '"Magic Atk. Bonus"'), (r'(?<!Ninjutsu )(?<!")\bMagic Attack ?(?=\+)', '"Magic Atk. Bonus"'),
    (r'"Cure" potencyII ?', '"Cure" potency II '), (r'\bSong casting time', 'Song spellcasting time'),
    # (Piety Bliaut +4's second "Accuracy+45" is its magic accuracy: +3 has "Magic Accuracy+40" there, 2026-12-29)
    (r'\bAccuracy\+(\d+) (Attack\+\d+)\s+Accuracy\+\1\b', r'Accuracy+\1 \2 Magic Accuracy+\1'),
    # two stats in one augment (every Ambuscade cape made for nukes or magic weapon skills; evasion capes)
    (r'Mag\. Acc\.? ?\+(\d+) ?/ ?Mag\. Dmg\. ?\+(\d+)', r'Magic Accuracy+\1 Magic Damage+\2'),
    (r'Eva\. ?\+(\d+) ?/ ?Mag\. Eva\. ?\+(\d+)', r'Evasion+\1 Magic Evasion+\2'),
    (r'\bAll (?:Attr\.|[Aa]ttributes|[Bb]ase [Ss]tats) ?\+(\d+)', r'STR+\1 DEX+\1 VIT+\1 AGI+\1 INT+\1 MND+\1 CHR+\1'),
    (r'\bM\. Accuracy ?(?=\+)', 'Magic Accuracy'), (r'\bR\. Accuracy ?(?=\+)', 'Ranged Accuracy'),
    # skills
    (r'\bEnha\. ?mag\. skill', 'Enhancing magic skill'), (r'\bEnfb\. ?mag\. skill', 'Enfeebling magic skill'), (r'\bElem\. magic skill', 'Elemental magic skill'),
    (r'\b(Healing|Enhancing|Enfeebling|Elemental|Divine|Dark|Summoning|Blue) Magic skill', r'\1 magic skill'), (r'\bGeomancy Skill', 'Geomancy skill'), (r'\bHandbell Skill', 'Handbell skill'),
    (r'\bMagic Accuracy Skill', 'Magic Accuracy skill'), (r'^Magic skill (?=\+)', 'All magic skills '),
    # magic
    (r'\bDiv\. mag\. skl\.', 'Divine magic skill'), (r'\bGeomancy magic skill', 'Geomancy skill'),
    (r'\b(?:(?:Mag\. ?|Magic |M\. ?)Acc\.?|Magic accuracy) ?(?=[+\-]\d)', 'Magic Accuracy'), (r'\b(?:Mag\. ?|Magic )(?:Evasion|Eva\.) ?(?=[+\-]\d)', 'Magic Evasion'),
    (r'\b(?:Mag\. Dmg\.|Magic damage) ?(?=\+)', 'Magic Damage'), (r'\b(?:Magic|Mag\.) burst dmg\. ?(?=\+)', 'Magic burst damage '),
    (r'"(?:Mag\. ?Def\. ?Bns\.|M\. ?Def\. ?B\.|Mag(?:ic)?\. ?Def\. ?Bon(?:us|\.))"', '"Magic Def. Bonus"'), (r'(?<!")\bMagic Def(?:ense|\.)(?: Bonus)? ?(?=\+)', '"Magic Def. Bonus"'),
    (r'(?<!")\bMagic (?:Atk\.|Attack) Bonus ?(?=\+)', '"Magic Atk. Bonus"'), (r'"(?:Mag\. ?Atk\. ?(?:Bns\.|Bonus)|M\. ?Atk\. ?B(?:on)?\.)"', '"Magic Atk. Bonus"'),
    (r'\bEnfeebling Magic (?=effect|duration|casting)', 'Enfeebling magic '), (r'\bEnhancing Magic (?=effect|duration|casting)', 'Enhancing magic '),
    (r'\bMag\. crit\. hit dmg\.', 'Magic critical hit damage'), (r'\bMagic crit\. hit rate', 'Magic critical hit rate'),
    (r'(?<!")\bFast Cast ?(?=\+)', '"Fast Cast"'), (r'(?<!")\bSnapshot ?(?=\+)', '"Snapshot"'),
    (r'\bIndi\. eff\. dur\.', 'Indicolure effect duration'), (r'interruption rate down \+', 'interruption rate down '), (r'\bAll Songs', 'All songs'),
    (r'effect received ?\+', 'effect received +'),
    # melee and shots
    (r'\bRng\. ?Acc\. ?', 'Ranged Accuracy'), (r'\bRng\. ?Atk\. ?', 'Ranged Attack'), (r'\bWeapon Skill Acc\. ?(?=\+)', 'Weapon skill accuracy '),
    (r'(?<!")\bStore TP ?(?=[+\-])', '"Store TP"'), (r'\bWeapon Skill [Dd]amage', 'Weapon skill damage'), (r'"(?:Dbl|Double)\. ?Atk\."', '"Double Attack"'), (r'"(?:Triple|Tpl\.) ?Atk\."', '"Triple Attack"'),
    (r'\bCrit\. ?hit (?:damage|dmg\.)', 'Critical hit damage'), (r'(?<!Enemy )\bCrit\. ?hit rate|\bCritical Hit Rate', 'Critical hit rate'),
    (r'\bSk(?:illchain|lchn\.) ?dmg\. ?(?=\+)', '"Skillchain Bonus"'),
    (r'(?<![A-Za-z.] )(?<![A-Za-z.])Acc\. ?(?=\+)', 'Accuracy'), (r'(?<![A-Za-z.] )(?<![A-Za-z."])Atk\. ?(?=\+)', 'Attack'), (r'(?<![A-Za-z.] )(?<![A-Za-z.])Eva\. ?(?=\+)', 'Evasion'),
    # damage taken
    (r'\bDamage Taken\b', 'Damage taken'), (r'\bPhys\. dmg\. taken', 'Physical damage taken'), (r'\bMag(?:ic|\.) dmg\. taken', 'Magic damage taken'),
    (r'\bBreath (?:Damage|dmg\.) taken', 'Breath damage taken'),
]]


# "Label:" in an item's text - the stats after it count only then (On Firesdays:, Sunny weather:, All Jumps:, "Innin":, Song effects:) or belong to
# others (Sphere:). Found 2026-12-29: Angantyr Robe's "Domain Invasion: ... Damage taken-50%" was your damage taken, Hattori Zukin's Innin double attack
# yours all the time. Not DMG: / Delay: / DEF:, nor what always holds: Main hand:, Right ear:, Grimoire: / Arts: (a Scholar's arts are always up);
# "Hasso": and Citizen of ...: are read by their own lines, a pet's part and Set: / Unity Ranking: / Latent effect: cut by the readers.
LABEL = re.compile(r'(?<![A-Za-z])(?<!Unity )(?<!Latent )(?!DMG|Delay|DEF|Main hand|Right ear|Grimoire|Arts:|"?Hasso"|Citizen of|Unity [Rr]anking|Latent [Ee]ffect|Set:|Pet:|Avatar:|Wyvern:|'
                   r'Automaton:|Luopan:|Summoned Pet:|[A-Za-z]+ element )"?[A-Z][A-Za-z\'" ]{2,40}(?<!DEF)(?<!DMG)(?<!Delay):|'
                   r'\b[Vv]s\. [a-z ]{3,30}:|\bIn areas [^:]{3,45}:|\bConsumes \d+% of [^:]{3,45}:')
# ... and these have their stats on the lines after it too (Domain Invasion: STR+30 / DEX+20 VIT+30 ...; Lugra Earring's Dusk to dawn: ... / INT+7)
TO_END = re.compile(r'\b(?:Domain Invasion|Dynamis[^:\n]{0,20}|Legion|Dusk[^:\n]{0,12}|Dawn[^:\n]{0,12}|Nighttime|Daytime|On [A-Za-z]+|Salvage|Assault|Barehanded|Poison|Climactic Flourish|Striking Flourish|Enchantment|'
                    r'Sword enhancement spells|Reives|Besieged|Campaign|In Assault)\s*:')


def wearer(s):
    """An item's text without the parts under a label: what the wearer always has (and the pet / set / Unity / latent parts, as they are)."""
    s = str(s or '')
    if ':' not in s:
        return s
    end = TO_END.search(s)
    if end:                                             # (what follows as a part of its own stays: "Unity Ranking:" after "Dusk to dawn:", "Pet:")
        rest = _KEEP.search(s, end.end())
        s = s[:end.start()] + ('\n' + s[rest.start():] if rest else '')
    out = []
    for line in s.split('\n'):
        m = LABEL.search(line)
        if m:
            k = _KEEP.search(line, m.end())
            line = line[:m.start()] + (line[k.start():] if k else '')
        out.append(line)
    return '\n'.join(out)


_KEEP = re.compile(r'\b(?:Summoned Pet|Pet|Avatar|Automaton|Wyvern|Luopan|Set|Unity [Rr]anking|Latent [Ee]ffect):')


def _long(s):
    for rx, to in _SHORT:
        s = rx.sub(to, s)
    return s


def text(s):
    """An item's text with every stat of the wearer spelled the long way."""
    s = str(s or '')
    m = _PET.search(s)
    return _long(s[:m.start()]) + s[m.start():] if m else _long(s)


def words(line):
    """One augment, the same way. '' for one that works only against a kind of monster ("Vs. beasts: Accuracy+5") or for one element ("Fire
    Affinity: Magic Damage+2" is no Magic Damage for the other seven)."""
    s = str(line)
    if s.startswith('Vs. ') or AFFINITY.match(s):
        return ''
    return text(s)
