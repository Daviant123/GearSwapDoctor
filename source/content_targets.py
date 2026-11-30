"""
What a set should keep for the content you're doing: damage taken and Magic Evasion (his request 2026-11-29: "give suggestions
depending on the content, similar to how the enemy part gives you different targets").

Magic Evasion here is GEAR ONLY (the sum on the equipment, what the Doctor can count and what forum posters add up); your job's own
base Magic Evasion comes on top in game. It's what resists status effects (petrify, terror, charm, amnesia, sleep...) and lowers
magic damage landing: damage taken does neither. No agreed cap: more is better, with less return once you resist nearly everything.

Where the numbers come from (read 2026-11-29; there is no official number, so these are guides, not rules):
- FFXIAH "How much Magic Evasion is enough in Sets?" (2024-11/12): Phoenix.Iocus for Odyssey / Sortie: 450 in gear the low end for
  special sets, 500+ for fast cast sets, 550+ for idle / engaged; Eiryl / Nariont: a RUN tank set ~890-910 in gear, a BLM / SCH / GEO
  set ~820; Saevel: V25 Sheol Gaol can't really be capped except by a RUN; Dodik: Reisenjima CL150 and Omen are hard to cap for melee.
  zixxer: cap DT first, then defense, then Magic Evasion.
- BG Wiki Magic Evasion: about +2 Magic Evasion = +1 % resist below 50 % resist, +2 % above it.
- BG Wiki Endgame Progression Guide: tanks stack Magic Evasion and HP; damage dealers "some extra" Magic Evasion.
The other steps (Escha, Ambuscade, Dynamis-Divergence, Sheol Gaol V0-V15) are placed between those numbers by how hard the content
hits with status effects: estimates, marked so.
"""

CUSTOM = 'Custom (type your own)'

# name: (DT %, gear Magic Evasion, a tank's gear Magic Evasion, what it's based on)
CONTENT = {
    'Open world / Unity / leveling': (25, 0, 400, 'estimate: monsters rarely land dangerous status effects'),
    'Escha (Zi\'Tah, Ru\'Aun) / Reisenjima': (30, 350, 600, 'estimate'),
    'Ambuscade (normal / difficult)': (40, 400, 650, 'estimate'),
    'Ambuscade (very difficult) / Vagary': (50, 500, 750, 'estimate'),
    'Odyssey Sheol A / B / C (segments)': (50, 450, 800, 'FFXIAH 2024: 450 in gear the low end for Odyssey sets'),
    'Dynamis-Divergence': (50, 550, 850, 'estimate (tanks: as much as possible)'),
    'Omen / Reisenjima CL150 NMs': (50, 550, 850, 'FFXIAH 2024: "pretty hard" to cap for melee'),
    'Sortie': (50, 550, 850, 'FFXIAH 2024: 550+ for idle / engaged; some boss moves land whatever you wear'),
    'Odyssey Sheol Gaol V0-V15': (50, 550, 850, 'FFXIAH 2024: 550+ for idle / engaged'),
    'Odyssey Sheol Gaol V20+': (50, 650, 900, 'FFXIAH 2024: V25 can\'t really be capped except by a RUN (~900 in gear)'),
}


# wsdist's enemies (Build a set's Enemy list) -> the content they're from, so picking an enemy fills in the Magic Evasion
# (his request 2026-11-29: "this program should take the list from [Enemy] and auto fill in the magic evasion")
ENEMY_CONTENT = [
    ('sortie boss', 'Sortie'), ('naakual', 'Sortie'), ('sortie', 'Sortie'),
    ('odyssey boss', 'Odyssey Sheol Gaol V20+'), ('odyssey', 'Odyssey Sheol Gaol V0-V15'),
    ('apex', "Escha (Zi'Tah, Ru'Aun) / Reisenjima"), ('locus', "Escha (Zi'Tah, Ru'Aun) / Reisenjima"),
    ('dynamis', 'Dynamis-Divergence'), ('omen', 'Omen / Reisenjima CL150 NMs'), ('ambuscade', 'Ambuscade (normal / difficult)'),
]


# GSD-Include's content sets (library\gsd\content.lua: sets.idle.Sortie, sets.engaged.Odyssey ...) -> the content above they're built for
LIBRARY_CONTENT = {
    'Escha': "Escha (Zi'Tah, Ru'Aun) / Reisenjima", 'Ambuscade': 'Ambuscade (normal / difficult)', 'Odyssey': 'Odyssey Sheol Gaol V0-V15',
    'Dynamis': 'Dynamis-Divergence', 'Omen': 'Omen / Reisenjima CL150 NMs', 'Sortie': 'Sortie',
}
TANKS = ('PLD', 'RUN')


def library_target(name, job=None):
    """{'dt', 'meva'} for a GSD-Include content set (Sortie, Odyssey ...), a tank's for PLD / RUN; None for an unknown name."""
    c = LIBRARY_CONTENT.get(name)
    return target(c, tank=(job or '').upper() in TANKS) if c else None


def library_content_of(path):
    """The content a set is for, from its last name: sets.idle.Sortie -> 'Sortie'; None for any other set."""
    last = str(path or '').split('.')[-1]
    return last if last in LIBRARY_CONTENT else None


def content_for_enemy(enemy):
    """The content an enemy from the Enemy list is from, or None (BG Wiki sets, Octorok, Ozma: no suggestion)."""
    low = (enemy or '').lower()
    return next((c for k, c in ENEMY_CONTENT if k in low), None)


def meva_for(enemy, set_path='', tank=False):
    """The gear Magic Evasion to suggest for a set against this enemy (fast cast sets a bit less), or None."""
    c = content_for_enemy(enemy)
    kind = 'fast cast' if 'precast' in (set_path or '').lower() else None
    t = target(c, tank=tank, kind=kind) if c else None
    return t['meva'] if t else None


def names():
    return list(CONTENT) + [CUSTOM]


def target(content, tank=False, kind=None):
    """{'dt', 'meva'} to suggest for a set, or None for Custom / unknown. kind: 'fast cast' sets (precast) keep a bit less (FFXIAH 2024:
    500+ for fast cast sets vs 550+ idle / engaged), never under 450 when the content asks for more."""
    c = CONTENT.get(content)
    if not c:
        return None
    dt, meva, tank_meva, _why = c
    m = tank_meva if tank else meva
    if kind == 'fast cast' and m > 450:
        m = max(450, m - 50)
    return {'dt': dt, 'meva': m}


def why(content):
    c = CONTENT.get(content)
    return c[3] if c else ''


def describe(content, tank=False):
    t = target(content, tank)
    if not t:
        return 'Type the numbers you want.'
    return (f"DT {t['dt']} %, Magic Evasion {t['meva']} from gear" + (' (tank)' if tank else '') + f" - {why(content)}. "
            "Magic Evasion resists status effects (petrify, terror, sleep...); DT doesn't.")
