"""
GearSwap Doctor: his own merit points (Steward 1.2.3 saves Windower's player.merits) instead of guessed ones (2026-12-09).

Windower's keys are the merit's name in lower case with "_" for spaces (res\\merit_points.lua: "Store TP Effect" -> store_tp_effect),
the value is how many merits are in it. What one merit gives (the same file's text):
  a combat or magic skill +2, Critical Hit Rate +1 %, Double / Triple Attack Rate +1 %, Store TP Effect +2, Zanshin Attack Rate +1 %,
  Subtle Blow Effect +1, Kick Attack Rate +1 %, Recycle Rate +5 %, Snapshot -2 % delay, Spell Interruption Rate -2 %,
  Cure Cast Time -4 %.
wsdist gives every player the same merits (create_player.py: crit rate +5, every combat skill +16, WAR Double Attack 5, THF Triple
Attack 5, SAM Store TP 10 and Zanshin 5, NIN Subtle Blow 5, MNK Kick Attacks 5, RNG Recycle 25). wsdist_delta() is the difference
to his real ones; it goes to wsdist as one more buff group (wsdist_runner.buff_stats). The Doctor's own sums used 5/5 for
Snapshot and interruption: snap_gear_cap() and sird() give his. With no saved merits (an older Steward) everything stays as before.
"""
import re

import checks

COMBAT_SKILLS = ('Hand-to-Hand Skill', 'Dagger Skill', 'Sword Skill', 'Great Sword Skill', 'Axe Skill', 'Great Axe Skill', 'Scythe Skill',
                 'Polearm Skill', 'Katana Skill', 'Great Katana Skill', 'Club Skill', 'Staff Skill', 'Archery Skill', 'Marksmanship Skill',
                 'Throwing Skill', 'Evasion Skill', 'Divine Magic Skill', 'Elemental Magic Skill', 'Dark Magic Skill', 'Ninjutsu Skill',
                 'Summoning Magic Skill', 'Blue Magic Skill')
# job: [(merit key, wsdist stat, per merit, merits wsdist assumes)]
JOB = {
    'WAR': [('double_attack_rate', 'DA', 1, 5)],
    'THF': [('triple_attack_rate', 'TA', 1, 5)],
    'SAM': [('store_tp_effect', 'Store TP', 2, 5), ('zanshin_attack_rate', 'Zanshin', 1, 5)],
    'NIN': [('subtle_blow_effect', 'Subtle Blow', 1, 5)],
    'MNK': [('kick_attack_rate', 'Kick Attacks', 1, 5)],
    'RNG': [('recycle_rate', 'Recycle', 5, 5)],
}


def key(stat):
    """A merit's name as compared here: letters and digits only ("Hand-to-Hand Skill", hand_to_hand_skill -> handtohandskill)."""
    return re.sub(r'[^a-z0-9]', '', stat.lower())


class _Merits(dict):
    def get(self, k, default=None):
        return dict.get(self, key(k), default)


def known(profile=None):
    """His merits {key: count}, or None when Steward hasn't saved them."""
    pr = profile if profile is not None else (checks.LAST_PROFILE or {})
    m = pr.get('merits')
    return _Merits({key(k): v for k, v in m.items()}) if m else None


def count(name, profile=None, default=None):
    m = known(profile)
    if m is None:
        return default
    return int(m.get(name, 0) or 0)


def wsdist_delta(job, profile=None):
    """{wsdist stat: change} from wsdist's assumed merits to his, or {} when they aren't known."""
    m = known(profile)
    if m is None:
        return {}
    out = {}
    have = int(m.get('critical_hit_rate', 0) or 0)
    if have != 5:
        out['Crit Rate'] = have - 5
    for stat in COMBAT_SKILLS:
        d = 2 * int(m.get(key(stat), 0) or 0) - 16
        if d:
            out[stat] = d
    for name, stat, per, assumed in JOB.get((job or '').upper(), []):
        d = per * (int(m.get(name, 0) or 0) - assumed)
        if d:
            out[stat] = out.get(stat, 0) + d
    return out


def sird(profile=None):
    """Spell interruption down from his merits (%), 10 (5/5) when they aren't known."""
    c = count('spell_interruption_rate', profile)
    return 10 if c is None else 2 * c


def snap_gear_cap(profile=None):
    """Snapshot that counts from gear: 70 % in all, minus his merits (2 % each); 60 when they aren't known."""
    c = count('snapshot', profile)
    return 60 if c is None else 70 - 2 * c


def geo_skill(profile=None):
    """Geomancy + Handbell skill his merits add (2 a merit), 0 when they aren't known."""
    return 2 * ((count('geomancy_skill', profile, 0) or 0) + (count('handbell_skill', profile, 0) or 0))


def cure_cast(profile=None):
    """Cure spellcasting time from his merits (4 % each), 0 when they aren't known."""
    return 4 * (count('cure_cast_time', profile, 0) or 0)


def words(job, profile=None):
    """One line for the Why window."""
    m = known(profile)
    if m is None:
        return "Merits: wsdist's usual ones (Steward hasn't saved yours yet)"
    d = wsdist_delta(job, profile)
    if not d:
        return "Merits: yours match what wsdist assumes"
    return 'Merits: yours, not wsdist\'s usual ones (' + ', '.join(f'{k} {v:+d}' for k, v in sorted(d.items())[:6]) + \
        (' ...' if len(d) > 6 else '') + ')'
