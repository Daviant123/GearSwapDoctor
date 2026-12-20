"""
GearSwap Doctor: his own merit points (Steward 1.2.3 saves Windower's player.merits) instead of guessed ones (2026-12-09).

Windower's keys (profile.merits in Steward\\data\\chars\\<Name>.lua) are mostly the merit's name in res\\merit_points.lua in lower
case with "_" for spaces ("Store TP Effect" -> store_tp_effect), but a skill merit has no "Skill" ("Sword Skill" -> sword,
"Blue Magic Skill" -> blue, "Geomancy Skill" -> geomancy, "String Instrument Skill" -> string) and "Recycle Rate" is recycle.
key() reads both ways. (Until 2026-12-18 this file looked for sword_skill etc., which Windower never saves: every combat and
magic skill came out 16 too low and the Geomancy / Handbell merits counted 0.) The value is how many merits are in it.
What one merit gives (the same file's text; BG Wiki "Merit Points"):
  a combat or magic skill +2 (8 merits at most, +16), Critical Hit Rate +1 %, Double / Triple Attack Rate +1 %, Store TP Effect +2,
  Zanshin Attack Rate +1 %, Subtle Blow Effect +1, Kick Attack Rate +1 %, Recycle Rate +5 %, Snapshot -2 % delay,
  Spell Interruption Rate -2 %, Cure Cast Time -4 % (5 merits at most for these).
wsdist gives every player the same merits (create_player.py: crit rate +5, every combat skill +16, WAR Double Attack 5, THF Triple
Attack 5, SAM Store TP 10 and Zanshin 5, NIN Subtle Blow 5, MNK Kick Attacks 5, RNG Recycle 25). wsdist_delta() is the difference
to his real ones; it goes to wsdist as one more buff group (wsdist_runner.buff_stats). The Doctor's own sums used 5/5 for
Snapshot and interruption: snap_gear_cap() and sird() give his. With no saved merits (an older Steward) everything stays as before.
"""
import functools
import os
import re

import checks

# wsdist's names for the skills it gives +16 (8 merits) each; key() turns them into Windower's ('Sword Skill' -> sword)
COMBAT_SKILLS = ('Hand-to-Hand Skill', 'Dagger Skill', 'Sword Skill', 'Great Sword Skill', 'Axe Skill', 'Great Axe Skill', 'Scythe Skill',
                 'Polearm Skill', 'Katana Skill', 'Great Katana Skill', 'Club Skill', 'Staff Skill', 'Archery Skill', 'Marksmanship Skill',
                 'Throwing Skill', 'Evasion Skill', 'Divine Magic Skill', 'Elemental Magic Skill', 'Dark Magic Skill', 'Ninjutsu Skill',
                 'Summoning Magic Skill', 'Blue Magic Skill')
# Windower's keys of all 33 skill merits (res\merit_points.lua, ids 192-228 and 256-282), for is_skill()
SKILL_MERITS = ('hand_to_hand', 'dagger', 'sword', 'great_sword', 'axe', 'great_axe', 'scythe', 'polearm', 'katana', 'great_katana',
                'club', 'staff', 'archery', 'marksmanship', 'throwing', 'guarding', 'evasion', 'shield', 'parrying', 'divine', 'healing',
                'enhancing', 'enfeebling', 'elemental', 'dark', 'summoning', 'ninjutsu', 'singing', 'string', 'wind', 'blue', 'geomancy',
                'handbell')
# job: [(merit key as Windower saves it, wsdist stat, per merit, merits wsdist assumes)]
JOB = {
    'WAR': [('double_attack_rate', 'DA', 1, 5)],
    'THF': [('triple_attack_rate', 'TA', 1, 5)],
    'SAM': [('store_tp_effect', 'Store TP', 2, 5), ('zanshin_attack_rate', 'Zanshin', 1, 5)],
    'NIN': [('subtle_blow_effect', 'Subtle Blow', 1, 5)],
    'MNK': [('kick_attack_rate', 'Kick Attacks', 1, 5)],
    'RNG': [('recycle', 'Recycle', 5, 5)],
}
_ALIAS = {'recyclerate': 'recycle'}        # (res\merit_points.lua's "Recycle Rate": Windower saves it as recycle)


@functools.lru_cache(maxsize=None)
def key(stat):
    """A merit's name as compared here: letters and digits only, and a skill without its "Skill" (with the "Magic" / "Instrument"
    before it), so wsdist's "Sword Skill", Windower's sword and an older sword_skill all give sword; "Divine Magic Skill" -> divine,
    "Hand-to-Hand Skill" -> handtohand. "Recycle Rate" -> recycle.
    Remembered (lru_cache; a few hundred merit names exist): known() runs it on all 274 saved keys at every call, and job_sets / pld
    read his merits for every set they try. Uncached, its two regex passes made a Bard's or Geomancer's set check 1-3 s slower
    (2026-12-19)."""
    k = re.sub(r'(?:magic|instrument)?skill$', '', re.sub(r'[^a-z0-9]', '', str(stat).lower()))
    return _ALIAS.get(k, k)


_SKILL_KEYS = frozenset(key(s) for s in SKILL_MERITS)


def is_skill(name):
    """True for a skill merit, under any of its names (sword, Sword Skill, sword_skill; blue, Blue Magic Skill)."""
    return key(name) in _SKILL_KEYS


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
    for stat in COMBAT_SKILLS:              # (m.get reads 'Sword Skill' as Windower's sword)
        d = 2 * int(m.get(stat, 0) or 0) - 16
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
    """Geomancy + Handbell skill his merits add (2 a merit; 8 + 8 at most = 32: 746 bare at 99, 778 with merits), 0 when they
    aren't known. Windower's keys: geomancy, handbell. (His merits read once: job_sets asks for every set it tries.)"""
    m = known(profile)
    return 0 if m is None else 2 * (int(m.get('geomancy', 0) or 0) + int(m.get('handbell', 0) or 0))


def cure_cast(profile=None):
    """Cure spellcasting time from his merits (4 % each), 0 when they aren't known."""
    return 4 * (count('cure_cast_time', profile, 0) or 0)


_JOB_SKILLS = {}


def job_skills(job):
    """{key()} of the skills wsdist gives the job at 99 (its create_player.py, job_combat_stats; read once), None when that can't
    be read. A merit in a skill the job doesn't have changes nothing for it (Axe Skill for a Geomancer)."""
    if not _JOB_SKILLS:
        try:
            import ast
            import paths
            with open(os.path.join(paths.WSDIST, 'create_player.py'), encoding='utf-8') as f:
                tree = ast.parse(f.read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict) and \
                        any(getattr(t, 'id', None) == 'job_combat_stats' for t in node.targets):
                    for jk, jv in zip(node.value.keys, node.value.values):
                        if isinstance(jk, ast.Constant) and isinstance(jv, ast.Dict):
                            _JOB_SKILLS[str(jk.value).upper()] = frozenset(key(s.value) for s in jv.keys if isinstance(s, ast.Constant))
                    break
        except Exception:
            _JOB_SKILLS.clear()
    return _JOB_SKILLS.get((job or '').upper())


def words(job, profile=None):
    """One line for the Why window. It names only the skills the job has (wsdist still gets all 22: the others change nothing for
    the job)."""
    m = known(profile)
    if m is None:
        return "Merits: wsdist's usual ones (Steward hasn't saved yours yet)"
    d = wsdist_delta(job, profile)
    has = job_skills(job)
    if has is not None:
        d = {k: v for k, v in d.items() if k not in COMBAT_SKILLS or key(k) in has}
    if not d:
        return "Merits: yours match what wsdist assumes"
    return 'Merits: yours, not wsdist\'s usual ones (' + ', '.join(f'{k} {v:+d}' for k, v in sorted(d.items())[:6]) + \
        (' ...' if len(d) > 6 else '') + ')'
