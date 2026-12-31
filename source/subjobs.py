"""
GearSwap Doctor: what every sub job brings to a file (his ask 2026-12-31, on the Create GearSwap page: "this part should address all possible subjobs and
preemptively make gear sets for them, abilities, spells etc").

plan(job, 'ALL', ...) is gs_create's plan for the job, and then for every other job as the sub: the spells and abilities that sub has at its level
(up to 59: 49, and 10 more from Master Levels), named as the GSD library and Mote look them up. A set the job makes for itself anyway is not made
twice. A sub job's set that none of his gear helps is left empty and not written: the file then uses the set above it.

SPELLS was read from Windower's res\\spells.lua (test_subjobs.py checks it against it), the abilities' levels from BG Wiki / the LandSandBoat server data.
Only abilities something in gear makes better are here; a sub with none (/SAM: Hasso, Meditate... only Samurai gear boosts them) has nothing to add.
"""
import fixer
import gs_create

ALL = 'ALL'
SUB_LEVEL = 59
MAGIC, ABIL, FIGHT = 'Sub jobs: spells', 'Sub jobs: abilities', 'Sub jobs: fighting'

# kind: (set, what it is for, how it is built, more). how: gs_create.build_one's. lib: only the GSD library looks for this name.
SETS = {
    'cure': ('sets.midcast.Cure', 'Cure', 'healing', {'kind': 'cure'}),
    'curaga': ('sets.midcast.Curaga', 'Curaga', 'healing', {'kind': 'curaga'}),
    'cursna': ('sets.midcast.Cursna', 'Cursna', 'healing', {'kind': 'cursna'}),
    'regen': ('sets.midcast.Regen', 'Regen', 'healing', {'kind': 'regen'}),
    'removal': ('sets.midcast.StatusRemoval', '-na spells and Erase', 'job', {}),
    'enhancing': ('sets.midcast["Enhancing Magic"]', 'Haste, Protect, Sneak...: duration', 'job', {'focus': 'Enhancing duration'}),
    'stoneskin': ('sets.midcast.Stoneskin', 'Stoneskin', 'job', {}),
    'aquaveil': ('sets.midcast.Aquaveil', 'Aquaveil', 'job', {}),
    'phalanx': ('sets.midcast.Phalanx', 'Phalanx', 'job', {}),
    'refresh': ('sets.midcast.Refresh', 'Refresh', 'job', {}),
    'barelement': ('sets.midcast.BarElement', 'Barfire, Barblizzard...', 'job', {'focus': 'Barspells', 'same': 'bar'}),
    'barstatus': ('sets.midcast.BarStatus', 'Barsleep, Barparalyze...', 'job', {'focus': 'Barspells', 'same': 'bar', 'lib': True}),
    'enfeeble': ('sets.midcast["Enfeebling Magic"]', 'Dia, Silence, Sleep...: landing it', 'job', {'focus': 'Enfeebling (accuracy)'}),
    'mnd': ('sets.midcast.MndEnfeebles', 'Slow, Paralyze...', 'job', {'lib': True}),
    'int': ('sets.midcast.IntEnfeebles', 'Blind, Poison, Gravity...', 'job', {'lib': True}),
    'elemental': ('sets.midcast["Elemental Magic"]', 'Nukes', 'points', {'kind': 'nuke'}),
    'helix': ('sets.midcast.Helix', 'Helix', 'points', {'kind': 'helix'}),
    'eleenf': ('sets.midcast.ElementalEnfeeble', 'Burn, Frost, Shock...', 'job', {'lib': True}),
    'drain': ('sets.midcast.Drain', 'Drain', 'job', {}),
    'aspir': ('sets.midcast.Aspir', 'Aspir', 'job', {}),
    'absorb': ('sets.midcast.Absorb', 'Absorb spells', 'job', {}),
    'stun': ('sets.midcast.Stun', 'Stun', 'job', {}),
    'dark': ('sets.midcast["Dark Magic"]', 'Other dark magic: Bio...', 'job', {'focus': 'Dark magic'}),
    'divine': ('sets.midcast["Divine Magic"]', 'Banish, Holy', 'points', {'kind': 'divine'}),
    'flash': ('sets.midcast.Flash', 'Flash', 'job', {'focus': 'Flash'}),
    'utsusemi': ('sets.midcast.Utsusemi', 'Utsusemi', 'job', {}),
    'ninenf': ('sets.midcast.EnfeeblingNinjutsu', 'Kurayami, Hojo...', 'job', {'focus': 'Ninjutsu enfeeble', 'lib': True}),
    'ninnuke': ('sets.midcast.ElementalNinjutsu', 'Katon, Suiton...', 'job', {'focus': 'Ninjutsu damage'}),
    'blue': ('sets.midcast["Blue Magic"]', 'Blue magic: landing it', 'job', {'focus': 'Blue magic: accuracy'}),
    'bluebuff': ('sets.midcast.Cocoon', 'Cocoon: not interrupted, cheap', 'job', {'focus': 'Spell, not interrupted'}),
    'wildcarrot': ('sets.midcast["Wild Carrot"]', 'Wild Carrot (a cure)', 'job', {'focus': 'Blue magic: cures'}),
    'breeze': ('sets.midcast["Healing Breeze"]', 'Healing Breeze (a cure)', 'job', {'focus': 'Blue magic: cures'}),
    'fruit': ('sets.midcast["Magic Fruit"]', 'Magic Fruit (a cure)', 'job', {'focus': 'Blue magic: cures'}),
    'lullaby': ('sets.midcast.Lullaby', 'Lullaby: landing it', 'job', {'focus': 'Songs: enfeeble'}),
    'indi': ('sets.midcast.Geomancy', 'Indi- spells', 'job', {'focus': 'Indicolure'}),
    # ---- abilities
    'provoke': ('sets.precast.JA.Provoke', 'Provoke: enmity', 'job', {'focus': 'Enmity', 'same': 'enmity'}),
    'sentinel': ('sets.precast.JA.Sentinel', 'Sentinel: enmity', 'job', {'focus': 'Enmity', 'same': 'enmity'}),
    'animated': ('sets.precast.JA["Animated Flourish"]', 'Animated Flourish: enmity', 'job', {'focus': 'Enmity', 'same': 'enmity'}),
    'violent': ('sets.precast.JA["Violent Flourish"]', 'Violent Flourish: landing the stun', 'job', {}),
    'waltz': ('sets.precast.Waltz', 'Curing Waltz', 'healing', {'kind': 'waltz'}),
    'step': ('sets.precast.Step', 'Steps: accuracy', 'job', {}),
    'jump': ('sets.precast.JA.Jump', 'Jump: TP and accuracy', 'job', {'fights': True, 'same': 'jump'}),
    'highjump': ('sets.precast.JA["High Jump"]', 'High Jump: TP and accuracy', 'job', {'fights': True, 'same': 'jump'}),
    'charm': ('sets.precast.JA.Charm', 'Charm', 'job', {}),
    'lunge': ('sets.precast.JA.Lunge', 'Lunge: magic damage', 'job', {'same': 'lunge'}),
    'swipe': ('sets.precast.JA.Swipe', 'Swipe: magic damage', 'job', {'same': 'lunge'}),
    'snapshot': ('sets.precast.RA', 'Starting a shot', 'job', {'gun': True}),
    'shot': ('sets.midcast.RA', 'Shooting', 'job', {'gun': True}),
    'quickdraw': ('sets.precast.CorsairShot', 'Quick Draw', 'job', {'gun': True}),
    'sublimation': ('sets.buff.Sublimation', 'While Sublimation charges', 'job', {}),
}
# abilities a few ordinary items boost: only made for a job that can wear one (test_subjobs.py looks them up in the game's own item text)
BOOSTS = {'WAR': ('Berserk',), 'MNK': ('Chakra',), 'THF': ('Steal', 'Mug'), 'PLD': ('Cover',), 'BST': ('Reward',), 'PUP': ('Repair',),
          'SMN': ('Elemental Siphon',), 'RNG': ('Barrage',)}
BOOST_JOBS = {'Berserk': ('DRK', 'PLD', 'RUN'), 'Chakra': ('PUP',), 'Barrage': ('COR',), 'Sublimation': ('WHM', 'BLM', 'RDM', 'SMN', 'GEO', 'BRD'),
              'Cover': ('WAR', 'DRK', 'SAM', 'DRG', 'BST'), 'Elemental Siphon': ('WHM', 'BLM', 'RDM', 'BRD', 'SCH', 'GEO')}
SPELLS = {
    'WHM': ('cure', 'curaga', 'cursna', 'regen', 'removal', 'enhancing', 'stoneskin', 'aquaveil', 'barelement', 'barstatus', 'enfeeble', 'mnd', 'divine', 'flash'),
    'BLM': ('elemental', 'eleenf', 'enfeeble', 'int', 'drain', 'aspir', 'stun', 'dark'),
    'RDM': ('cure', 'regen', 'enhancing', 'stoneskin', 'aquaveil', 'phalanx', 'refresh', 'barelement', 'barstatus', 'enfeeble', 'mnd', 'int', 'elemental', 'dark'),
    'PLD': ('cure', 'enhancing', 'divine', 'flash'),
    'DRK': ('drain', 'aspir', 'absorb', 'stun', 'dark', 'enfeeble', 'int', 'elemental'),
    'BRD': ('lullaby',),
    'NIN': ('utsusemi', 'ninenf', 'ninnuke'),
    'BLU': ('blue', 'bluebuff', 'wildcarrot', 'breeze', 'fruit'),
    'SCH': ('cure', 'cursna', 'regen', 'removal', 'enhancing', 'stoneskin', 'aquaveil', 'elemental', 'helix', 'enfeeble', 'int', 'drain', 'aspir', 'dark'),
    'GEO': ('indi', 'elemental', 'enfeeble', 'drain', 'aspir'),
    'RUN': ('regen', 'enhancing', 'stoneskin', 'aquaveil', 'barelement', 'barstatus', 'flash'),
}
ABILITIES = {
    'WAR': ('provoke',), 'PLD': ('sentinel',), 'BST': ('charm',), 'DRG': ('jump', 'highjump'), 'RNG': ('snapshot', 'shot'), 'COR': ('quickdraw',),
    'DNC': ('waltz', 'step', 'violent', 'animated'), 'SCH': ('sublimation',), 'RUN': ('lunge', 'swipe'),
}
# the sub a shared set is judged with, when it isn't the one he uses most: the first of these that brings it
ORDER = ('WHM', 'SCH', 'RDM', 'BLM', 'DRK', 'PLD', 'NIN', 'DNC', 'BLU', 'RUN', 'WAR', 'THF', 'SAM', 'DRG', 'RNG', 'COR', 'MNK', 'BST', 'BRD', 'GEO', 'SMN', 'PUP')
# a set for some spells of a kind the job casts itself: its own set for all of them already covers these
COVERED = {'sets.midcast.mndenfeebles': 'sets.midcast.enfeebling magic', 'sets.midcast.intenfeebles': 'sets.midcast.enfeebling magic',
           'sets.midcast.aspir': 'sets.midcast.drain'}
SAME = {'sets.magicburst': 'sets.magic_burst'}


def key(path):
    """A set's name whichever way it is written: sets.midcast["Dark Magic"] = sets.midcast['Dark Magic']."""
    k = '.'.join(fixer._path_parts(path)).lower()
    return SAME.get(k, k)


def subs_of(job):
    return [s for s in ORDER if s != (job or '').upper()]


def extras(job, sub, style=None, fights=True):
    """The sets this sub job brings: [plan record]. fights: a weapon is ticked (Jump needs one)."""
    job, sub = job.upper(), sub.upper()
    out = []
    for group, names in ((MAGIC, SPELLS.get(sub, ())), (ABIL, ABILITIES.get(sub, ()))):
        for n in names:
            path, title, how, more = SETS[n]
            if more.get('lib') and style != 'GSD library' or more.get('fights') and not fights:
                continue
            if job == 'PLD' and n in ('flash', 'sentinel'):          # (a Paladin's own: the enmity set, gs_create.pld_copies)
                continue
            if job == 'RUN' and n == 'blue':                         # (a tank's blue magic is for hate)
                title, more = 'Blue magic: enmity', {'focus': 'Enmity'}
            if job == 'PLD' and more.get('focus') == 'Enmity':
                how, more = 'pld', {'focus': 'Enmity', 'same': 'enmity'}
            if n == 'sublimation' and (job not in BOOST_JOBS['Sublimation'] or style not in ('GSD library', 'Mote')):
                continue
            out.append(dict({k: v for k, v in more.items() if k not in ('lib', 'fights')}, path=path, title=title, how=how, group=group, on=True))
    for a in BOOSTS.get(sub, ()):
        if job in BOOST_JOBS.get(a, (job,)):
            out.append({'path': gs_create._path(['sets', 'precast', 'JA', a]), 'title': f'{a}: gear that boosts it', 'how': 'job', 'group': ABIL, 'on': True})
    return out


def pair(job, weapons):
    """(main, off hand) wsdist entries for a job that only dual wields with /NIN or /DNC: its first ticked one-handed weapon and another one, or None."""
    if job in gs_create.DW_MAIN:
        return None
    for m in weapons:
        if m.get('Skill Type') in gs_create.ONE_HANDED:
            off = gs_create.sub_for(m, weapons, job, 'NIN', [])
            if off:
                return m, off
    return None


def plan(job, sub, weapons, W, style=None, main_sub=None, owned=None):
    """The sets for a job with this sub, or with every sub job (sub 'ALL'; main_sub: the one he uses most, what the job's own sets are judged with).
    weapons: the ticked ones; owned: every weapon he has for the job (for an off hand). A record a sub job brings has 'subs': [who], 'sub': judged with."""
    job, sub = job.upper(), (sub or '').upper()
    every = sub == ALL
    main_sub = (main_sub or '').upper() if every else sub
    if main_sub == job or main_sub == ALL:
        main_sub = ''
    ws = gs_create.recommended_ws(job, weapons, W)
    own = gs_create.plan(job, '', weapons, W, ws_list=ws, style=style)
    out = [dict(r) for r in own]
    at = {key(r['path']): r for r in out}
    out = [r for r in out if at[key(r['path'])] is r]        # (a Puppetmaster's plan names some pet sets twice: the last one is the one written)
    native = set(at)
    dw = pair(job, list(weapons) + [w for w in owned or () if w not in weapons]) if weapons else None
    order = ([main_sub] if main_sub else []) + [s for s in (subs_of(job) if every else []) if s != main_sub]
    for s in order:
        recs = [r for r in gs_create.plan(job, s, weapons, W, ws_list=ws, style=style) if key(r['path']) not in native]
        if s != 'NIN':                       # (the complete file's list gives Utsusemi to every caster: only /NIN has it)
            recs = [r for r in recs if key(r['path']) != 'sets.midcast.utsusemi']
        for r in recs:
            fight = r['path'].startswith('sets.engaged')
            r['group'] = FIGHT if fight else ABIL if '.precast.' in r['path'] else MAGIC
            if fight and every:                      # (judged with two one-handed weapons, not the great axe ticked first)
                r.update({'main': dw[0]['Name'], 'off': dw[1], 'main_skill': dw[0].get('Skill Type')} if dw else {'skip': True})
        for r in recs + extras(job, s, style, bool(weapons)):
            k = key(r['path'])
            if k in native or r.get('skip') or COVERED.get(k) in native:
                continue
            if k in at:
                if s not in at[k]['subs']:
                    at[k]['subs'].append(s)
                continue
            at[k] = dict(r, sub=s, subs=[s])
            out.append(at[k])
    for r in out:
        if r.get('subs'):
            r['title'] = f"{r['title']}  ({' '.join('/' + s for s in r['subs'])})"
    return out


def nothing(job, recs):
    """The sub jobs that add no set of their own."""
    have = {s for r in recs for s in r.get('subs', ())}
    return [s for s in subs_of(job) if s not in have]


def missing(recs, paths):
    """The plan for a file he already has (paths: the sets in it): only what it doesn't have. What a sub job brings is ticked; the job's own sets he
    left out are listed unticked, and so is a set that would take over from one he made (his MND + INT enfeebling set, his dual wield set)."""
    have = {key(p) for p in paths}
    out = []
    for r in recs:
        k = key(r['path'])
        if k in have:
            continue
        over = COVERED.get(k) in have or any(k.startswith(p + '.') for p in have if p.startswith('sets.engaged.'))
        out.append(dict(r, on=bool(r.get('subs')) and not over))
    return out


def weapon_sets(rows, job, sub, owned):
    """The ticked weapons as the file's weapon sets. With every sub job: each one-handed weapon alone, and again with its off hand under a name with
    DW in it (the library only offers those with /NIN or /DNC)."""
    out = []
    for w in rows:
        if (sub or '').upper() != ALL or job in gs_create.DW_MAIN or w['entry'].get('Skill Type') not in gs_create.ONE_HANDED:
            out.append(w)
            continue
        off = gs_create.sub_for(w['entry'], owned, job, 'NIN', [])
        out.append(dict(w, sub=None))
        if off:
            out.append(dict(w, sub=off, key=w['main'] + 'DW'))
    return out
