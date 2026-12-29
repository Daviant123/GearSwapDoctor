"""
Real results in place of points (PLAN.md E1, 2026-11-14): what a set really does, by the game's own formulas, where one is known.

  phalanx_hit(job, enh_skill_gear, phalanx_gear)   damage Phalanx takes off every hit, or None for a job whose Enhancing skill isn't listed here
  spell_of(path)                                    the enfeebling spell a set is named for, when its strength has a formula here
  enfeeble(spell, skill_gear, mnd_gear, effect_gear, job, sub, enemy)   {'value', 'unit', 'cap', 'words', 'macc_skill', 'macc_mnd'}
  landing_macc(spell, e)                            the magic accuracy the stats a formula replaces still give for landing (dstat_macc: dMND steps)
  basis(judge, focus, path, job)                    ('real' or 'points', a line for the tab)

Formulas (RESEARCH.md "Real results, 2026-11-14"): BG Wiki's spell pages. Frazzle III / Distract III: exact. Slow II / Paralyze II: the pages give the
lowest and highest value and the MND difference for each; a straight line between is assumed (said as "about").
What still runs on points, and why: landing a spell needs the monster's Magic Evasion, which no source gives for the monsters in the list.
So landing is points: magic accuracy gear, and (math audit #24, 2026-12-19) the magic accuracy the gear's Enfeebling skill and MND give.
"""
import os
import math
import re

import magic_skill

# Enhancing magic skill at 99 with no gear, full merits (the jobs phalanx_hit answers for; his own number: magic_skill.base)
ENH_BASE = {'RDM': 404 + 16, 'RUN': 388 + 16, 'PLD': 334 + 16}
# Enfeebling magic skill with no gear (RDM A+: 424, + 16 merits; his own: magic_skill.base). Only RDM has the spells below.
ENF_BASE = {'RDM': 424 + 16}
ENEMY = 'Apex Toad'             # the monster picked in the app (doctor.checkup and the window set it)
SPELLS = {
    'frazzleiii': 'Frazzle III', 'distractiii': 'Distract III', 'slowii': 'Slow II', 'paralyzeii': 'Paralyze II',
}
_BASE_MND = {}


def _norm(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def phalanx_from_skill(skill):
    import pld
    return pld.phalanx_from_skill(skill)


def phalanx_hit(job, enh_skill_gear=0, phalanx_gear=0):
    base = magic_skill.base(job, 'enhancing') if (job or '').upper() in ENH_BASE else None
    if base is None:
        return None
    return phalanx_from_skill(base + enh_skill_gear) + phalanx_gear


def spell_of(path):
    """'Frazzle III' for sets.midcast['Frazzle III'] ...; None for any other set."""
    parts = [_norm(p) for p in re.split(r"[.\[\]'\"]+", path or '') if p]
    for p in parts:
        if p in SPELLS:
            return SPELLS[p]
    return None


def base_mnd(job, sub):
    """MND with no gear (wsdist's table of the job at 99; a middling number when wsdist isn't there)."""
    key = ((job or '').upper(), (sub or '').upper())
    if key not in _BASE_MND:
        try:
            import healing
            _BASE_MND[key] = healing.job_base(key[0], key[1] or 'WHM')[0]
        except Exception:
            _BASE_MND[key] = 95
    return _BASE_MND[key]


def enemy_stat(stat, enemy=None, default=250):
    """A stat of the picked monster from wsdist's list (with GearSwap Doctor's own monsters)."""
    try:
        import wsdist_runner as W
        e = W._wsdist()['enemies'].preset_enemies.get(enemy or ENEMY)
        return int(e[stat]) if e and e.get(stat) else default
    except Exception:
        return default


def _line(x, x0, x1, y0, y1):
    x = max(x0, min(x1, x))
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def dstat_macc(d):
    """Magic accuracy from the caster's stat minus the target's (BG Wiki Magic Accuracy, rev 2025-05-30): 1 for 1 within +/-10, 1 for 2
    up to +/-30 (= +/-20), 1 for 4 up to +/-70 (= +/-30), nothing more past it. (The page gives no rounding: none here.)"""
    a = abs(d)
    m = a if a <= 10 else 10 + (a - 10) / 2 if a <= 30 else 20 + (a - 30) / 4 if a <= 70 else 30
    return m if d >= 0 else -m


def enfeeble(spell, skill_gear=0, mnd_gear=0, effect_gear=0, job='RDM', sub='', enemy=None):
    """What the spell does when it lands, with this gear: {'value': number, 'unit', 'cap', 'words', 'dmnd', 'skill', 'macc_skill', 'macc_mnd'};
    None for a job without the spell. "Enfeebling magic effect +n" gear multiplies it (n %); Saboteur is not counted (it's the same for every set).
    macc_skill / macc_mnd: the magic accuracy the gear's Enfeebling skill and MND add for landing it (math audit #24, 2026-12-19; BG Wiki Magic
    Accuracy: 1 skill = 1 magic accuracy, dMND by its steps - dstat_macc. MND for all four: Slow II / Paralyze II are white magic, and Frazzle III /
    Distract III use dMND, not dINT, their pages say)."""
    job = (job or '').upper()
    if job not in ENF_BASE or spell not in SPELLS.values():
        return None
    skill = magic_skill.base(job, 'enfeebling') + skill_gear
    dmnd0 = base_mnd(job, sub) - enemy_stat('MND', enemy)
    dmnd = dmnd0 + mnd_gear
    mult = 1 + effect_gear / 100
    who = enemy or ENEMY
    acc = {'macc_skill': skill_gear, 'macc_mnd': round(dstat_macc(dmnd) - dstat_macc(dmnd0), 2)}
    if spell in ('Frazzle III', 'Distract III'):
        start = 205 if spell == 'Frazzle III' else 190
        raw = min(130, max(0, math.floor(6 / 21 * (skill - start))) + max(0, min(10, math.floor(dmnd / 5))))
        v = math.floor(raw * mult)
        what = 'Magic Evasion' if spell == 'Frazzle III' else 'Evasion'
        return dict(acc, value=v, unit=what, cap=130, dmnd=dmnd, skill=skill, capped=raw >= 130,
                    words=f"{spell}: {what} -{v} on {who}" + (' (130 before effect gear is the most)' if raw >= 130 else f' (skill {skill}, 130 before effect gear is the most)'))
    if spell == 'Slow II':
        raw = _line(dmnd, -75, 75, 16.5, 39.1)
    else:
        raw = _line(dmnd, -40, 40, 14.0, 34.0)
    v = round(raw * mult, 1)
    top = 75 if spell == 'Slow II' else 40
    return dict(acc, value=v, unit='%', cap=None, dmnd=dmnd, skill=skill, capped=dmnd >= top,
                words=f"{spell}: about {v} % on {who} (your MND {dmnd:+d} against its MND" + (': more MND adds nothing)' if dmnd >= top else f', the most at +{top})'))


def landing_macc(spell, e):
    """The magic accuracy (for landing it) that the stats a real formula takes the place of would otherwise lose: their points are dropped
    (REPLACES), so it is given back here. Slow II / Paralyze II keep Enfeebling skill's points, so only MND's part comes back for them."""
    gone = REPLACES.get(spell, ())
    return (e.get('macc_skill', 0) if 'enf_skill' in gone else 0) + (e.get('macc_mnd', 0) if 'MND' in gone else 0)


# which stats the formula stands in for (their points are dropped), and how much one unit of the real number weighs against the points that stay
REPLACES = {'Hit rate': ('racc', 'acc', 'step_acc'), 'Frazzle III': ('enf_skill', 'MND', 'enf_eff'), 'Distract III': ('enf_skill', 'MND', 'enf_eff'), 'Slow II': ('MND', 'enf_eff'),
            'Paralyze II': ('MND', 'enf_eff'), 'Phalanx': ('phalanx', 'enh_skill')}
WEIGHT = {'Frazzle III': 6, 'Distract III': 6, 'Slow II': 30, 'Paralyze II': 30, 'Phalanx': 30}

# ------------------------------------------------------------------ hit rate against the picked monster (PLAN.md E1 b, 2026-11-14)
# wsdist makes the player with only the set's weapons on (its own job tables, skills, traits, buffs); the armour's accuracy is added on top:
# Accuracy+ and DEX x 0.75 (melee), Ranged Accuracy+ and AGI x 0.75 (shots). Hit rate = 75 + (accuracy - Evasion) / 2, 20 to 95 %
# (99 % for a one-handed main weapon): BG Wiki Hit Rate, as wsdist's get_hit_rate has it.
BUFFS = None                    # what's up while sets are judged (wsdist_runner.buff_spec; the app sets it like ENEMY)
WEAPON_SLOTS = ('main', 'sub', 'range', 'ammo')
_ACC = {}


def acc_base(job, sub, weapons):
    """{'melee', 'ranged', 'cap_melee', 'evasion', 'buffs'} with only these weapons on ((slot, item name) pairs), or None when wsdist can't say."""
    try:                    # (his merits and master level are part of the key: a switch of character never reuses another's result)
        import merits
        import checks
        mine = (repr(sorted(merits.wsdist_delta((job or '').upper()).items())), checks.ml_for((job or '').upper()))
    except Exception:
        mine = None
    key = ((job or '').upper(), (sub or '').upper(), tuple(sorted(weapons)), repr(BUFFS), ENEMY, mine)
    if key in _ACC:
        return _ACC[key]
    out = None
    try:
        import contextlib
        import io
        import wsdist_runner as W
        mods = W._wsdist()
        cp, empty, idx = mods['create_player'], mods['gear'].Empty, W.gear_index()
        start = {s: empty for s in W.SLOT_MAP.values()}
        main_skill = None
        for slot, name in weapons:
            e = idx.get(name.lower())
            if e and slot in W.SLOT_MAP:
                start[W.SLOT_MAP[slot]] = W.pick_variant(e)
                if slot == 'main':
                    main_skill = start['main'].get('Skill Type')
        stats, debuffs, _am = W.buff_stats(BUFFS, key[0])          # (with the job: his own merits count, math audit #6)
        cwd = os.getcwd()
        os.chdir(W.WS_DIR)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                p = cp.create_player(key[0].lower(), (key[1] or 'war').lower(), mine[1] if mine else 20, gearset=start, buffs=stats, abilities={})
        finally:
            os.chdir(cwd)
        two = main_skill in ('Great Sword', 'Great Axe', 'Scythe', 'Polearm', 'Great Katana', 'Staff')
        out = {'melee': int(p.stats.get('Accuracy1', 0)), 'ranged': int(p.stats.get('Ranged Accuracy', 0)), 'cap_melee': 95 if two else 99,
               'evasion': int(W._enemy(ENEMY, debuffs).stats.get('Evasion', 0)), 'buffs': bool(BUFFS)}
        if not out['evasion']:
            out = None
    except Exception:
        out = None
    _ACC[key] = out
    return out


def hit_rate(accuracy, evasion, cap=95):
    """% of hits that land."""
    return max(20.0, min(float(cap), 75 + 0.5 * (accuracy - evasion)))


def hit(kind, base, gear, extra=0):
    """{'value' (%), 'acc', 'words'} for a set: gear = {slot: candidate}; the weapons are in base already. kind 'ranged' / 'melee'."""
    import math
    arm = [c['stats'] for s, c in gear.items() if c and s not in WEAPON_SLOTS]
    if kind == 'ranged':
        acc = base['ranged'] + sum(x.get('racc', 0) for x in arm) + math.floor(0.75 * sum(x.get('AGI', 0) for x in arm))
        cap = 95
    else:
        acc = base['melee'] + sum(x.get('acc', 0) for x in arm) + math.floor(0.75 * sum(x.get('DEX', 0) for x in arm)) + extra
        cap = base['cap_melee']
    v = hit_rate(acc, base['evasion'], cap)
    over = acc - (base['evasion'] + 2 * (cap - 75))
    return {'value': round(v, 1), 'acc': acc, 'cap': cap,
            'words': (f"hits {v:.0f} % of the time on {ENEMY} ({'ranged ' if kind == 'ranged' else ''}accuracy {acc} against its Evasion {base['evasion']}"
                      + (f': {over} more than the {cap} % cap needs' if over > 0 else f', the cap is {cap} %')
                      + ('' if base['buffs'] else ', no buffs counted') + ')')}


REAL_FOCUS = ('Fast cast', 'Dread Spikes', 'Snapshot', 'Treasure Hunter', 'Blood Pact delay', 'Phantom Roll')
# worked out in job_sets (math audit #13 / #15, 2026-12-18): Stoneskin's HP; the recast of spells whose strength gear can't change (Stun stays
# points: magic accuracy decides it)
RECAST_FOCI = ('Spell recast', 'Utsusemi', 'Blue magic: buffs')
STONESKIN_LINE = ('Scored by real results: the HP Stoneskin absorbs (skill + 3 x MND - 190 up to 350, Stoneskin+ gear past it to 475), then interruption '
                  'down and damage taken.')
RECAST_LINE = 'Scored by real results: the recast gear haste and Fast Cast (at half) cut, then damage taken.'


def basis(judge, focus, path='', job=''):
    """('real' | 'points', a plain line): how this set is scored. For the Gear Optimization tab."""
    import pet_moves
    job = (job or '').upper()
    f = focus or ''
    if judge == 'pup':
        return 'points', ("Scored by points: no source gives the automaton's formulas (wsdist's automaton part is unfinished), so each pet stat "
                          "counts by the guides' order, gear haste first up to its 25 % cap.")
    if judge == 'wsdist':
        return 'real', 'Scored by real results: damage simulated against the monster you picked (wsdist).'
    if judge == 'pld' and f.startswith('Phalanx'):
        return 'real', 'Scored by real results: the damage Phalanx takes off each hit (Enhancing skill steps + Phalanx gear).'
    if judge in ('pld', 'job') and f == 'Stoneskin':          # (job_sets.stoneskin: math audit #13)
        return 'real', STONESKIN_LINE
    if judge == 'job':
        sp = spell_of(path)
        if sp and job in ENF_BASE and f.startswith('Enfeebling') and f != 'Enfeebling (accuracy)':
            return 'real', (f"Scored by real results: what {sp} does to the monster you picked (BG Wiki's formula). Landing it is still points (no source "
                            "gives the monster's Magic Evasion): magic accuracy, with what Enfeebling skill (1 for 1) and MND (in steps) add to it.")
        if f.startswith('Ranged shots') or f == 'Steps':
            return 'real', ("Scored by real results where wsdist is there: how often you hit the monster you picked (accuracy against its Evasion, "
                            "with the buffs you set); accuracy past the cap counts for nothing.")
        if f == 'Phalanx' and job in ENH_BASE:
            return 'real', 'Scored by real results: the damage Phalanx takes off each hit (Enhancing skill steps + Phalanx gear).'
        if f.startswith('Fast cast'):
            return 'real', 'Scored by real results: casting time cut, against the 80 % cap.'
        if f in ('Cure', 'Curaga', 'Cure (self)', 'Waltz') or f.startswith(('Cure', 'Curaga')):
            return 'real', 'Scored by real results: HP healed by the spell.'
        if f.startswith('Blue magic: cures'):                # (healing.BLUE: math audit #10)
            return 'real', ("Scored by real results: HP healed by the spell (Magic Fruit unless the set names another blue cure), by BG Wiki's "
                            "blue magic cure formula.")
        if f in RECAST_FOCI:                                  # (job_sets.recast_cut: math audit #15)
            return 'real', RECAST_LINE
        if f in pet_moves.FOCI:
            return 'real', ("Scored by real results: the damage of the " + ('Ready move' if f.startswith('Ready') else 'Blood Pact') + " on the monster you picked (level, "
                            "attack, hit rate, TP, Double Attack). How often magic lands is an estimate: magic accuracy counts a little for every point"
                            + ("; the pet is a typical level 119 warrior-type jug." if f.startswith('Ready') else '.'))
        if f in REAL_FOCUS:
            return 'real', 'Scored by real results: the number the game uses, against its cap.'
        if any(w in f.lower() for w in ('enfeebl', 'accuracy', 'stun', 'absorb', 'flash', 'impact', 'songs: enfeeble')):
            return 'points', "Scored by points: landing it depends on the monster's Magic Evasion, which no source gives, so each stat counts by the guides' order."
    return 'points', "Scored by points: no formula is known for this kind of set, so each stat counts by the guides' order."
