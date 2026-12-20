"""
GearSwap Doctor: the Nuking tab (his request 2026-12-09: "make a new gear tab for nuking gear specifically similar to healing",
for elemental magic, blue magic and helix spells). The damage is magic.py's (wsdist's spell maths, the Doctor's own magical blue
magic); this file says which sets of a file are nuke sets, which ones a job should have, what each set's numbers are against the
caps, and what a whole helix does.

BG Wiki, read 2026-12-09 (RESEARCH.md "Nuking tab"):
  Magic Burst      +35 % (2-step skillchain), +10 % a step more, plus the resist-rank bonus. Burst damage from gear (Magic
                   Burst Damage I) caps at +40 %; the job trait, job points, gifts and Magic Burst Damage II gear go past it.
  Elemental skill  only how well the spell lands (and interruption), not its damage (except Meteor).
  Helix            the first hit is a normal nuke; the same damage again every 10 s ("tock"), at most 9,999 a tock; 90 s at
                   SCH 60-99, 168 s (18 tocks) with Dark Arts at 99. Day / weather always counts for a helix (no Obi needed).
                   Helix merits: +2 % damage each (10 % at 5/5). The tocks here are the first hit without the burst (a burst
                   is a moment, the tocks come later): an estimate, the page doesn't say.
  Klimaform        Magic Accuracy +15; Arbatel Loafers add damage with matching weather (wsdist's "Klimaform Damage%").
  Ebullience       +20 % on the next black magic (Arbatel Bonnet +3: +41 % in all).

  find_sets(...)      the nuke sets of a file: spell, burst or not, the gear as worn (a small burst set on its nuke set)
  missing_sets(...)   the nuke sets this job usually has that the file doesn't
  stats(...)          the wsdist character in a set: the numbers the tab shows
  describe(...)       those numbers in words, with the caps and what's wasted
  helix_total(...)    first hit + tocks
"""
import contextlib
import io
import os

import checks
import magic

MB_CAP = 40
TOCK_CAP = 9999
HELIX_TOCKS = {'dark arts': 18, 'plain': 9}      # (168 s with Dark Arts at SCH 99; 90 s without: 9 tocks after the first hit)

# what each job usually has, in the order the tab lists missing ones: (key, words, new set's path)
WANTED = {
    'BLM': [('nuke', 'Free nuke', "sets.midcast['Elemental Magic']"),
            ('burst', 'Magic burst', "sets.midcast['Elemental Magic'].MagicBurst")],
    'SCH': [('nuke', 'Free nuke', "sets.midcast['Elemental Magic']"),
            ('burst', 'Magic burst', "sets.midcast['Elemental Magic'].MagicBurst"),
            ('helix', 'Helix', 'sets.midcast.Helix')],
    'GEO': [('nuke', 'Free nuke', "sets.midcast['Elemental Magic']"),
            ('burst', 'Magic burst', "sets.midcast['Elemental Magic'].MagicBurst")],
    'RDM': [('nuke', 'Free nuke', "sets.midcast['Elemental Magic']"),
            ('burst', 'Magic burst', "sets.midcast['Elemental Magic'].MagicBurst")],
    'BLU': [('blue', 'Magical blue magic', "sets.midcast['Blue Magic'].Magical"),
            ('blueburst', 'Blue magic burst', "sets.midcast['Blue Magic'].Magical.MagicBurst")],
}
JOBS = tuple(WANTED) + ('DRK',)
# wsdist has no damage maths for Impact (its base damage is 1): Impact sets aren't listed here (they're about landing it)
NOT_JUDGED = ('Impact',)

HOW = {
    'nuke': 'One cast of the spell, no burst: INT, Magic Attack Bonus and Magic Damage matter most; magic accuracy so it lands.',
    'burst': 'One magic-bursted cast: Magic Burst Damage gear first (it stops at +40 %), then Burst Damage II (no cap), Magic '
             'Attack Bonus, INT, Magic Damage.',
    'helix': 'A helix: its first hit, then the same again every 10 s (18 times with Dark Arts). Day and weather always count, no '
             'Obi needed. Judged by the first hit; the whole helix is shown too.',
    'blue': 'One cast of a magical blue spell: the spell\'s own stats (INT for Spectral Floe, STR for Searing Tempest ...), Magic '
            'Attack Bonus, Magic Damage. Blue magic skill only helps it land.',
    'blueburst': 'One magic-bursted blue spell: Magic Burst Damage gear (+40 % at most), then Burst Damage II and your set spells\' '
                 'Magic Burst Bonus, then the spell\'s stats and Magic Attack Bonus.',
}


def key_of(spell, burst, job):
    if job == 'BLU' or spell in magic.BLUE:
        return 'blueburst' if burst else 'blue'
    if spell in magic.HELIX:
        return 'helix'
    return 'burst' if burst else 'nuke'


def find_sets(loaded, job):
    """[{'path', 'spell', 'burst', 'key', 'gear' (as worn), 'under' (its nuke set when it's a small burst set) }] in file order."""
    out = []
    for s in loaded.sets:
        k = magic.kind_of(s['path'], job)
        if not k or k[0] not in ('nuke', 'blue'):
            continue
        spell, burst = magic.spell_for(s['path'], job)
        if spell in NOT_JUDGED:
            continue
        gear, under = magic.merged_gear(loaded, s['path'], job)
        out.append({'path': s['path'], 'spell': spell, 'burst': bool(burst), 'key': key_of(spell, burst, job), 'gear': gear,
                    'under': under, 'own': s['gear']})
    return out


def missing_sets(loaded, job):
    """[(key, words, path)] this job usually has but the file doesn't."""
    have = {x['key'] for x in find_sets(loaded, job)}
    paths = {s['path'] for s in loaded.sets}
    return [(k, w, p) for k, w, p in WANTED.get(job, []) if k not in have and p not in paths]


def spells_for(job, key):
    if key in ('blue', 'blueburst'):
        return magic.blue_spells()
    sp = [x for x in magic.spells_for(job) if x not in NOT_JUDGED]
    if key == 'helix':
        return [s for s in sp if s in magic.HELIX] or magic.HELIX
    return [s for s in sp if s not in magic.HELIX]


def default_spell(job, key):
    if key in ('blue', 'blueburst'):
        return magic.BLUE_DEFAULT
    if key == 'helix':
        return 'Noctohelix II'
    return magic.DEFAULT_SPELL.get(job, 'Thunder V')


def stats(job, sub, gear, spell, opts=None, buffs=None, ml=None, enemy='Apex Toad'):
    """The wsdist character wearing this gear ({wsdist slot: entry}): its stats dict, plus '_landing' (magic.landing against `enemy`:
    magic accuracy, the monster's Magic Evasion, how often it lands - math audit #9)."""
    import wsdist_runner as W
    ml = checks.ml_for(job) if ml is None else ml
    opts = opts or {}
    mods, st, _enemy, _empty, start = magic._setup(job, sub, gear, enemy, buffs, opts)
    ab = magic.abilities(job, spell, opts.get('burst'), opts.get('storm'), opts.get('ebullience'), opts.get('klimaform'))
    cwd = os.getcwd()
    os.chdir(W.WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            p = mods['create_player'].create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=st, abilities=ab)
            land = magic.landing(p, _enemy, spell)
    finally:
        os.chdir(cwd)
    return dict(p.stats, _landing=land)


def helix_total(job, sub, gear, spell, opts, enemy='Apex Toad', buffs=None, dark_arts=True):
    """(first hit, one tock, tocks, whole helix): the tocks are the first hit without the burst, 9,999 at most each."""
    first = magic.value(job, sub, spell, gear, enemy_name=enemy, buffs=buffs, opts=opts)
    tock = min(TOCK_CAP, magic.value(job, sub, spell, gear, enemy_name=enemy, buffs=buffs, opts=dict(opts, burst=False)))
    n = HELIX_TOCKS['dark arts' if dark_arts else 'plain'] if job == 'SCH' else 6      # (/SCH: 60 s at most)
    return first, tock, n, first + tock * n


def _n(st, k):
    v = st.get(k, 0)
    return int(v) if float(v).is_integer() else round(v, 1)


def describe(st, job, spell, opts, value=None, helix=None, enemy=None):
    """Lines for the result box: the numbers that make the damage, with the caps."""
    burst = opts.get('burst')
    blue = spell in magic.BLUE
    lines = []
    if value is not None:
        lines.append(f"{spell}{' (burst)' if burst else ''}: {value:,.0f} a cast")
    if helix:
        first, tock, n, whole = helix
        lines.append(f"Whole helix: {first:,.0f} + {n} x {tock:,.0f} = {whole:,.0f}")
    if blue:
        wsc = magic.BLUE[spell][1]
        lines.append('Spell stats: ' + ', '.join(f"{k} {_n(st, k)} (x{v})" for k, v in wsc.items()) + f", INT {_n(st, 'INT')}")
    else:
        lines.append(f"INT {_n(st, 'INT')}")
    lines.append(f"Magic Attack Bonus {_n(st, 'Magic Attack')}   Magic Damage {_n(st, 'Magic Damage')}")
    skill = 'Blue Magic Skill' if blue else 'Elemental Magic Skill'
    land = st.get('_landing') or {}
    if land.get('meva'):                         # (#9: the monster's Magic Evasion - an estimate unless he typed it)
        lines.append(f"Magic Accuracy {_n(st, 'Magic Accuracy')} + {skill.replace(' Skill', '')} skill {_n(st, skill)}: "
                     + magic.landing_words(land, None, enemy))
    else:
        lines.append(f"Magic Accuracy {_n(st, 'Magic Accuracy')} + {skill.replace(' Skill', '')} skill {_n(st, skill)} (landing only; "
                     "the monster's Magic Evasion is 0 here, so every spell lands)")
    if burst:
        mb = st.get('Magic Burst Damage', 0)
        over = mb - MB_CAP
        lines.append(f"Magic burst damage {_n(st, 'Magic Burst Damage')} / {MB_CAP} %" + (f"  ({over:g} wasted over the cap)" if over > 0 else
                                                                                       f"  ({-over:g} short of the cap)" if over < 0 else '  (at the cap)'))
        lines.append(f"Burst damage II {_n(st, 'Magic Burst Damage II')} %   trait / job points {_n(st, 'Magic Burst Damage Trait')} %  (no cap)")
    if spell in magic.HELIX and st.get('Helix Magic Attack'):
        lines.append(f"Helix Magic Attack Bonus {_n(st, 'Helix Magic Attack')}")
    eb = st.get('Elemental Bonus', 0) + st.get(f"{(magic.element_of(spell) or '').capitalize()} Elemental Bonus", 0)
    if eb:
        lines.append(f"Elemental damage bonus {eb:g} % (Orpheus's Sash at your distance in Settings, Archon Ring ...)")
    if st.get('Magic Crit Rate II'):
        lines.append(f"Magic Crit. II {_n(st, 'Magic Crit Rate II')} %")
    return lines


def mb_wasted(st):
    return max(0, st.get('Magic Burst Damage', 0) - MB_CAP)


def short_note(st, key):
    """A few words for the set list."""
    if key in ('burst', 'blueburst'):
        mb = st.get('Magic Burst Damage', 0)
        if mb > MB_CAP:
            return f'MB {mb:g}%: {mb - MB_CAP:g} wasted'
        return f'MB {mb:g}/{MB_CAP}%'
    return f"MAB {_n(st, 'Magic Attack')}, M.Dmg {_n(st, 'Magic Damage')}"
