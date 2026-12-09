"""
GearSwap Doctor: fight extras from XIGEAR_COMPARISON.md 3.4, checked against BG Wiki (read 2026-12-09).

Wyvern (BG Wiki "Wyvern (Dragoon Pet)", Parameter Increase): every 200 exp / limit points with the wyvern out gives one bonus, up to 5
(lost on zoning, a Unity / Geas Fete battle or a level restriction; 5/5 Empathy merits give all 5 at once with Spirit Link).
For the Dragoon, each bonus: Attack +4 % [10/256] (cap +20 % [51/256]), Job Ability Haste +2 % (cap 10 %), Weapon Skill Damage +2 %
(cap 10 %), and with the 100 job point gift Double Attack +1 % (cap 5 %), with the 1,200 gift +2 % more (+3 % a bonus, cap 15 %).
wsdist (create_player.py) always assumes all 5 and the 1,200 gift: WSD +10, JA haste +10, DA +15 - and it marks the +20 % attack
("Wyvern Bonus Attack%") but never applies it. wyvern_delta() gives wsdist the difference for his number of bonuses and job points,
the attack included.

Not added, on purpose:
  - Killer effects (BG Wiki "Killer Effects", "Beast Killer"): a Killer trait's value is a chance to intimidate (the monster's attack
    fails) - nothing about a player's trait adding damage; the +5 % damage there is the innate edge monsters have over their prey.
  - "Limbus enemies take -50 %" (xigear): BG Wiki's Limbus page says nothing like it. What it does say: Limbus monsters take the
    content level the player picks (119-135) - gsd_enemies has "Limbus foes (content level 135)" estimated from that level.
"""
import checks

WYVERN_MAX = 5
_ATTACK_256 = [0, 10, 20, 30, 40, 51]
WYVERN = WYVERN_MAX              # (the app sets it from his setting: cfg['wyvern'])


def _drg_jp(profile=None):
    pr = profile if profile is not None else (checks.LAST_PROFILE or {})
    jp = (pr.get('jp') or {}).get('DRG')
    return None if jp is None else int(jp)


def wyvern_delta(n=None, jp=None, profile=None):
    """{wsdist stat: change} from wsdist's DRG assumption (5 bonuses, 1,200 JP gift, no attack applied) to his:
    n wyvern bonuses (0-5), DRG job points spent (None: unknown -> the 1,200 gift, as wsdist)."""
    n = WYVERN if n is None else n
    n = max(0, min(WYVERN_MAX, int(n)))
    jp = _drg_jp(profile) if jp is None else jp
    per_da = 3 if jp is None or jp >= 1200 else 1 if jp >= 100 else 0
    out = {'Attack%': _ATTACK_256[n] / 256}          # (wsdist leaves it out: always add it)
    for stat, have in (('Weapon Skill Damage Trait', 2 * n), ('JA Haste', 2 * n), ('DA', per_da * n)):
        d = have - {'DA': 15}.get(stat, 10)
        if d:
            out[stat] = d
    return out


def wyvern_words(n=None, jp=None, profile=None):
    n = WYVERN if n is None else n
    jp = _drg_jp(profile) if jp is None else jp
    da = (3 if jp is None or jp >= 1200 else 1 if jp >= 100 else 0) * n
    return (f'Wyvern bonuses {n} of 5: Attack +{_ATTACK_256[n] * 100 / 256:.0f}%, ability haste +{2 * n}%, weapon skill damage +{2 * n}%, '
            f'Double Attack +{da}%' + (' (job points unknown: the 1,200 gift counted)' if jp is None else ''))
