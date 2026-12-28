"""
GearSwap Doctor: show the math (XIGEAR_COMPARISON.md Phase 2, 2026-12-09).

  why_ws()      "Why" for one weapon skill set: attack against the enemy's defense (and the cap), hit rate, critical hits, fTP,
                multi-attacks, damage per hit - each step in plain words, from wsdist's own numbers.
  dual_wield()  how much Dual Wield the set has, how much reaches the delay cap with the haste that's up, "need X% more".
  tp_plan()     a TP set and a weapon skill set together: rounds to "Use WS at", the TP split, damage per minute.
  swap_steps()  the swaps from one set to another, biggest first, each with what it adds on top: "+812 -> 31,204".
All of it is wsdist (create_player, weaponskill_info, average_ws, average_attack_round); nothing new is guessed here.
"""
import contextlib
import io
import os

import checks
import wsdist_runner as W

ONE_HANDED = ('Axe', 'Club', 'Dagger', 'Sword', 'Katana')
PDIF_CAP = {'Katana': 3.25, 'Dagger': 3.25, 'Sword': 3.25, 'Axe': 3.25, 'Club': 3.25, 'Great Katana': 3.5, 'Hand-to-Hand': 3.5,
            'Great Sword': 3.75, 'Staff': 3.75, 'Great Axe': 3.75, 'Polearm': 3.75, 'Scythe': 4.0}
WS_ANIMATION = W.WS_DELAY  # seconds after a weapon skill before auto-attacks go on (wsdist's fight simulation: 2 s)


@contextlib.contextmanager
def _in_wsdist():
    cwd = os.getcwd()
    os.chdir(W.WS_DIR)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            yield
    finally:
        os.chdir(cwd)


def player(job, sub, gear, buffs=None, ml=None, enemy_name='Apex Toad'):
    """(wsdist player, enemy, mods) for this set, the way the Doctor judges it (his master level, his BLU spells, the buffs)."""
    ml = checks.ml_for(job) if ml is None else ml
    mods = W._wsdist()
    stats, debuffs, aftermath = W.buff_stats(buffs, job)
    enemy = W._enemy(enemy_name, debuffs)
    empty = mods['gear'].Empty
    start = {slot: gear.get(slot) or empty for slot in W.SLOT_MAP.values()}
    abilities, _level = W._rema_setup(stats, aftermath, start, None, job, sub, buffs)
    with _in_wsdist():
        p = mods['create_player'].create_player(job.lower(), sub.lower(), ml, gearset=dict(start), buffs=stats, abilities=abilities)
    return p, enemy, mods


def hit_rate(acc, eva, cap):
    return max(0.2, min(cap, (75 + 0.5 * (acc - eva)) / 100))


def pdif_words(ratio, pdif, cap):
    """(value, plain words) for the damage multiplier. pdif: wsdist's average (with its x1.025 random multiplier); cap: the multiplier cap.
    Each hit's multiplier is a random pick between two limits that is then capped (BG Wiki PDIF), so more Attack helps until the LOWER
    limit reaches the cap (ratio about cap + 0.375), not when the average gets near it (math audit #17, integration 2026-12-20)."""
    try:
        W._wsdist()
        with _in_wsdist():
            import get_pdif
            capped = get_pdif._gsd_qlims_melee(ratio)[0] >= cap
    except Exception:                               # (a wsdist without the #17 fix: the average next to the cap)
        capped = pdif >= cap * 1.025 * 0.995
    share = min(100, pdif / (cap * 1.025) * 100)
    return (f'{pdif / 1.025:.2f} of {cap:.2f}',
            'at the cap: more Attack does nothing, Physical Damage Limit does' if capped else
            f'{share:.0f}% of the cap: more Attack still helps')


def _physical_steps(p, enemy, info, skill, shoots, mods):
    """The Attack, hit rate and critical lines of why_ws: the main hand's, or the bow / gun's for its weapon skills."""
    steps = []
    atk, dfn = info['player_rangedattack' if shoots else 'player_attack1'], max(1, info['enemy_def'])
    ratio = atk / dfn
    pdl = p.stats.get('PDL', 0) / 100
    cap = (PDIF_CAP.get(skill, 3.25) + p.stats.get('PDL Trait', 0) / 100) * (1 + pdl)
    steps.append(('Attack', f'{atk:.0f} vs defense {dfn:.0f}',
                  f'ratio {ratio:.2f}; damage multiplier cap {cap:.2f}' + (' (Physical Damage Limit gear raises it)' if pdl else '')))
    with _in_wsdist():
        import get_pdif
        pdif = (get_pdif.get_avg_pdif_ranged if shoots else get_pdif.get_avg_pdif_melee)(atk, skill, p.stats.get('PDL Trait', 0) / 100, pdl, dfn, 0)
    steps.append(('Damage multiplier',) + pdif_words(ratio, pdif, cap))
    acc = info['player_rangedaccuracy' if shoots else 'player_accuracy1'] + p.stats.get('Weapon Skill Accuracy', 0)
    eva = enemy.stats['Evasion']
    hcap = 0.99 if skill in ONE_HANDED or skill == 'Hand-to-Hand' else 0.95
    h1, h2 = hit_rate(acc + 100, eva, hcap), hit_rate(acc, eva, hcap)
    need = 2 * (hcap * 100 - 75) + eva
    steps.append(('Hit rate', f'first hit {h1 * 100:.0f}%, others {h2 * 100:.0f}%',
                  f'accuracy {acc:.0f} vs evasion {eva:.0f}' + ('' if h2 >= hcap else f'; {need - acc:.0f} more accuracy caps it')))
    crit = min(1.0, info['crit_rate'])
    steps.append(('Critical hits', f'{crit * 100:.0f}%', f'critical damage +{p.stats.get("Crit Damage", 0):.0f}%'))
    return steps


def _magic_steps(p, enemy, info):
    """The lines for an element's damage: Magic Attack, the element's own bonus (Pixie Hairpin +1, Archon Ring, Orpheus's Sash), Magic Damage."""
    st, el = p.stats, str(info.get('element') or 'None')
    mab, mdb = st.get('Magic Attack', 0), enemy.stats.get('Magic Defense', 0)
    own, every = st.get(f'{el.capitalize()} Elemental Bonus', 0), st.get('Elemental Bonus', 0)
    return [('Magic Attack', f'+{mab:.0f} vs magic defense +{mdb:.0f}', f'x{(100 + mab) / (100 + mdb):.2f}'),
            (f'{el.capitalize()} damage', f'+{own + every:.0f}%', 'gear for this element (multiplies the rest)'),
            ('Magic Damage', f"+{st.get('Magic Damage', 0):.0f}", 'added to the base damage')]


def why_ws(job, sub, ws, gear, tp=1500, enemy_name='Apex Toad', buffs=None, ml=None):
    """{'steps': [(name, value, plain words)], 'damage': average damage} for one weapon skill with this set."""
    p, enemy, mods = player(job, sub, gear, buffs, ml, enemy_name)
    import weaponskill_info as wi
    main = p.gearset['main']
    dual = p.gearset['sub'].get('Type') == 'Weapon' or main.get('Skill Type') == 'Hand-to-Hand'
    with _in_wsdist():
        eff_tp = max(1000, min(3000, tp + p.stats.get('TP Bonus', 0)))
        info = wi.weaponskill_info(ws, eff_tp, p, enemy, p.stats.get('WSC', []), dual)
        dmg = mods['actions'].average_ws(p, enemy, ws, tp, W.ws_type(ws), 'Damage dealt')[1][0]
    shoots = W.ranged_ws(ws)
    skill = (p.gearset['ranged'] if shoots else main).get('Skill Type', 'Sword')
    steps = [] if info.get('magical') else _physical_steps(p, enemy, info, skill, shoots, mods)
    if info.get('magical') or info.get('hybrid'):
        steps += _magic_steps(p, enemy, info)
    steps.append(('fTP', f'{info["ftp"]:.2f}' + (' every hit' if info['ftp_rep'] else ' first hit only'),
                  f'at {eff_tp:.0f} TP (TP Bonus +{p.stats.get("TP Bonus", 0):.0f}); {info["nhits"]} hit(s)'))
    qa, ta, da = (min(100, p.stats.get(k, 0)) for k in ('QA', 'TA', 'DA'))
    if not info.get('magical') and not shoots:
        steps.append(('Multi-attack', f'QA {qa:.0f}% TA {ta:.0f}% DA {da:.0f}%', 'extra hits on the weapon skill (up to 8 in all)'))
    steps.append(('Weapon Skill Damage', f'+{p.stats.get("Weapon Skill Damage", 0):.0f}%', 'first hit'))
    return {'steps': steps, 'damage': dmg}


def dual_wield(job, sub, gear, buffs=None, ml=None):
    """(Dual Wield the set has, Dual Wield that reaches the delay cap, haste counted) - None when he isn't dual wielding."""
    p, _enemy, _mods = player(job, sub, gear, buffs, ml)
    if p.gearset['sub'].get('Type') != 'Weapon' or p.gearset['main'].get('Skill Type') == 'Hand-to-Hand':
        return None
    s = p.stats
    haste = min(s.get('Gear Haste', 0), 0.25) + min(s.get('JA Haste', 0), 0.25) + min(s.get('Magic Haste', 0), 448 / 1024)
    need = max(0.0, 1 - 0.2 / (1 - haste)) * 100
    return s.get('Dual Wield', 0), need, haste * 100


def dual_wield_text(have, need, haste):
    if have + 0.5 >= need:
        return f'Dual Wield {have:.0f}% - capped (needs {need:.0f}% with {haste:.0f}% haste)'
    return f'Dual Wield {have:.0f}% - need {need - have:.0f}% more to reach the delay cap ({need:.0f}% with {haste:.0f}% haste)'


def tp_plan(job, sub, tp_gear, ws_gear, ws, ws_at=1000, enemy_name='Apex Toad', buffs=None, ml=None):
    """The TP set and the weapon skill set together (TP6, math audit #22, 2026-12-19): one whole cycle as wsdist's fight simulation runs it
    (wsdist_runner.dps_cycle): from the TP the weapon skill gives back, rounds to ws_at TP on average (the round that crosses it brings half a
    round's TP more), the weapon skill (ws_gear: his weapon skill set) at the TP really reached, then 2 s. Damage per minute from that."""
    tp_p, enemy, mods = player(job, sub, tp_gear, buffs, ml, enemy_name)
    ws_p, _e, _m = player(job, sub, ws_gear, buffs, ml, enemy_name)
    act = mods['actions']
    with _in_wsdist():
        r = act.average_attack_round(tp_p, enemy, 0, ws_at, 'Time to WS')
        round_dmg, tp_round, round_time = r[1][0], r[1][1], r[1][2]
        curve = W._curve_from(act, ws_p, enemy, ws, ws_at)
    c = W.dps_cycle(round_dmg, tp_round, round_time, ws_at, curve)
    rounds, at_ws, ws_dmg, back = c['rounds'], c['tp_at'], c['ws_damage'], c['tp_back']
    dpm = c['dps'] * 60
    exact = max(0.0, ws_at - back) / tp_round if tp_round else 999
    return {'tp_per_round': tp_round, 'rounds': rounds, 'rounds_exact': exact, 'tp_at_ws': at_ws, 'ws_tp_back': back,
            'round_damage': round_dmg, 'round_time': round_time, 'ws_damage': ws_dmg, 'ws_damage_at': float(curve), 'dpm': dpm,
            'seconds': c['seconds'],
            'words': (f'{tp_round:.0f} TP a round: about {rounds:.1f} rounds to {ws_at} TP (the weapon skill gives {back:.0f} back); '
                      f'on average you reach {at_ws:.0f} TP, where {ws} does {ws_dmg:,.0f}. '
                      f'About {dpm:,.0f} damage a minute.')}


def swap_steps(value, start, target):
    """Swaps from start to target ({slot: entry}), the biggest gain first, each with what it adds on top of the ones before.
    value(gear) -> number (higher is better). Returns [(slot, old name, new name, gain, new total)]."""
    cur = dict(start)
    total = value(cur)
    left = [s for s in target if (target[s] or {}).get('Name') != (cur.get(s) or {}).get('Name')]
    out = []
    while left:
        best = None
        for s in left:
            trial = dict(cur)
            trial[s] = target[s]
            v = value(trial)
            if best is None or v > best[1]:
                best = (s, v)
        s, v = best
        out.append((s, (cur.get(s) or {}).get('Name', 'empty'), (target[s] or {}).get('Name', 'empty'), v - total, v))
        cur[s] = target[s]
        total = v
        left.remove(s)
    return out


def swap_lines(steps, unit=''):
    return [f'{slot}: {old} -> {new}   {gain:+,.0f}{unit}  -> {total:,.0f}{unit}' for slot, old, new, gain, total in steps]


def ws_value(job, sub, ws, tp=1500, enemy_name='Apex Toad', buffs=None, ml=None):
    """value() for swap_steps: average weapon skill damage."""
    def v(gear):
        return W.set_damage(job, sub, ws, gear, tp, enemy_name, ml, None, buffs)
    return v
