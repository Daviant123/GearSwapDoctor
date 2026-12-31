"""
GearSwap Doctor: one check-up of a character's GearSwap files.

  checkup(character) -> report: per file, its problems (checks.py) and, for each weapon skill set wsdist can simulate,
  the best set from the gear the character owns (wsdist_runner.py) when it's better than the current one.
  The report is saved (data/report_<Name>.json) with the time, so the app can show it and redo it once a day.
  snapshot(character): a small daily copy of the character's bags by item name (data/bags_<Name>.json), from
  Steward's saved copy - for the tests and for filling sets in.
"""
import datetime
import glob
import json
import os
import re
import time

import checks
import gs_loader

import paths

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = paths.DATA
GS_DATA = paths.gs_data() if paths.WINDOWER else os.path.normpath(os.path.join(HERE, '..', 'data'))
def ws_of(path, known):
    """The weapon skill a set is for, when it's that skill's plain set: sets.precast.WS["Savage Blade"], sets.WS.Expiacion
    (not .Acc / .Mid etc.)."""
    import fixer
    parts = fixer._path_parts(path)
    if len(parts) >= 3 and parts[-2] == 'WS' and parts[-1] in known:
        return parts[-1]
    return None


def ws_in(path, known):
    """The weapon skill in any of its sets: sets.precast.WS.Insurgency.Acc, sets.precast.WS["Cross Reaper"].Mid."""
    import fixer
    parts = fixer._path_parts(path)
    if 'WS' in parts[:-1] and parts[parts.index('WS') + 1] in known:
        return parts[parts.index('WS') + 1]
    return None


def files_for(character, folder=None):
    """The character's GearSwap files: <Name>_*.lua / <Name>-*.lua, without the shared globals / items files."""
    folder = folder or GS_DATA
    out = []
    for p in sorted(glob.glob(os.path.join(folder, character + '_*.lua')) + glob.glob(os.path.join(folder, character + '-*.lua'))):
        low = os.path.basename(p).lower()
        if low.endswith(('-globals.lua', '-items.lua')) or 'crafting' in low:
            continue
        out.append(p)
    return out


def snapshot(character, items=None, bags=None):
    """Write data/bags_<Name>.json: {time, bags: {bag: {item name: count}}} - weapons and armour only."""
    items = items or checks.Items()
    bags = bags if bags is not None else checks.load_bags(character)
    if bags is None:
        return None
    out = {'character': character, 'time': int(time.time()), 'from_steward': bags.get('_time'), 'source': bags.get('_source'), 'old_file': bags.get('_old_file'), 'old_from': bags.get('_old_from'),
           'nation': bags.get('_nation'), 'bags': {}}
    slips = {}
    for iid, _w in bags.get('_slips') or ():
        if iid in items.by_id:
            slips[items.by_id[iid]['en']] = 1
    out['slips'] = dict(sorted(slips.items()))
    for bag, content in checks.plain(bags).items():
        if bag.startswith('_'):
            continue
        named = {}
        for iid, n in content.items():
            it = items.by_id.get(iid)
            if it:
                named[it['en']] = named.get(it['en'], 0) + n
        if named:
            out['bags'][bag] = dict(sorted(named.items()))
    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, f'bags_{character}.json')
    json.dump(out, open(path, 'w', encoding='utf-8'), indent=1)
    return path


def snap_bags(snap):
    """The bags of a snapshot by item name; with "Use my stored gear too" on, also 'stored': what is put away (as checks.load_bags)."""
    bags = dict((snap or {}).get('bags') or {})
    if checks.USE_STORED and bags:
        away = dict((snap or {}).get('slips') or {})
        for bag, content in bags.items():
            if checks._away_bag(bag):
                for n, c in content.items():
                    away[n] = away.get(n, 0) + c
        bags[checks.STORED] = away
    return bags


def _gs_name(entry, items):
    """GearSwap's (the game's short) name for a wsdist entry: "Chevalier's Armet +3" -> "Chev. Armet +3"."""
    found = items.find(entry['Name'])
    return found[0]['en'] if found else entry['Name']


def gs_item(entry, items):
    """What goes in his file for a wsdist entry: the name, or {name, augments} for one augmented copy of several (2026-11-22)."""
    import wsdist_runner as W
    augs = W.AUGMENTED.get(entry.get('Name2'))
    if augs:
        return {'name': _gs_name(entry, items), 'augments': list(augs)}
    return _gs_name(entry, items)


def _pairs_same(a, b):
    return sorted(x for x in a if x) == sorted(x for x in b if x)


NO_SUB = '(nothing)'


def with_weapons(gear, target):
    """The set with the weapons he picked for it in Build a set (target 'main' / 'sub'; sub '(nothing)' = an empty
    sub slot). His request 2026-10-30: "i cant select the weapon that i would like to use"."""
    if not target or not (target.get('main') or target.get('sub')):
        return gear
    g = dict(gear)
    for k in ('main', 'sub'):
        v = target.get(k)
        if not v:
            continue
        for alias in [x for x in g if x.lower() == k]:
            g.pop(alias)
        g[k] = {'name': 'empty' if v == NO_SUB else v, 'augments': [], 'bag': None}
    return g


def _dt_fields(info, req):
    """The damage taken of an upgrade, for the app: now / new (physical, magic), what he asked, and whether the new set
    reaches it."""
    out = {'dt_now': list(info.get('now') or (0, 0)), 'dt_best': list(info.get('best') or (0, 0))}
    if req and getattr(req, 'dt_asked', True):
        out['dt_asked'] = list(req)
        out['dt_met'] = out['dt_best'][0] <= req[0] + 0.01 and out['dt_best'][1] <= req[1] + 0.01
        out['dt_was_met'] = out['dt_now'][0] <= req[0] + 0.01 and out['dt_now'][1] <= req[1] + 0.01
    elif req:                                                  # (only Magic Evasion asked: met is about it alone)
        out['dt_met'] = out['dt_was_met'] = True
    mv = info.get('meva') or {}
    if mv.get('asked'):
        # (his Magic Evasion target, 2026-11-29): now / new / asked; met only when the new set has it
        out.update(meva_now=mv.get('now', 0), meva_best=mv.get('best', mv.get('now', 0)), meva_asked=mv['asked'])
        out['meva_met'] = out['meva_best'] >= mv['asked']
        out['meva_was_met'] = out['meva_now'] >= mv['asked']
        if 'dt_met' in out:
            out['dt_met'] = out['dt_met'] and out['meva_met']
            out['dt_was_met'] = out['dt_was_met'] and out['meva_was_met']
    return out


def meva_note(entry):
    """'Magic Evasion 282 -> 496 (you asked 450)' for an upgrade with a Magic Evasion target, else ''."""
    if not entry.get('meva_asked'):
        return ''
    reach = '' if entry.get('meva_met') else ' - the most your gear can reach'
    return f"Magic Evasion {entry.get('meva_now', 0)} -> {entry.get('meva_best', 0)} (you asked {entry['meva_asked']}{reach})"


# ---- each set with the weapon and conditions it's really for (his question 2026-10-30, set_name.py reads the names)
DW_MAIN = ('NIN', 'DNC', 'THF', 'BLU')
DW_SUB = ('NIN', 'DNC')


def can_dual_wield(job, sub):
    """The job has Dual Wield (NIN, DNC, THF; BLU from its spells) or gets it from the sub job (/NIN, /DNC)."""
    return (job or '').upper() in DW_MAIN or (sub or '').upper() in DW_SUB


class _Sources(list):
    """tp_weapons' weapon sources [(where, gear)], with what a dual wield TP set needs from the file (#2, 2026-12-19): state - the weapons of
    its weapon state (state.WeaponSet ...), links - [(weapon skill, its own weapon, only that weapon does it)] of its weapon skill sets."""
    state = ()
    links = ()


def _owns(name, owned_ids, items):
    return any(it['id'] in owned_ids for it in items.find(name))


def _best_owned(skills, job, owned_ids, items, index, names):
    """The owned weapons of these kinds this job can use, the one to test with first: in the file's lists and without sets of
    their own (those are who a "Scythe" set is for), then without sets of their own, then the rest; the strongest first."""
    import wsdist_runner as W
    found = {}
    for iid in owned_ids:
        it = items.by_id.get(iid)
        ents = it and W.entries_for(it['en'], items, index)
        if ents:
            e = W.pick_variant(ents)
            if e.get('Type') == 'Weapon' and e.get('Skill Type') in skills and job.lower() in e['Jobs']:
                found[e['Name']] = e

    def rank(e):
        own_sets = e['Name'] in names.named
        return (own_sets, not names.is_listed(e['Name']) if not own_sets else 0, -e.get('DMG', 0), e['Name'])
    return sorted(found.values(), key=rank)


# ---- a Bard's idle, song and fast cast sets hold song weapons (Carnwenhan, Daybreak, a staff); a melee Bard fights with Naegling (2026-11-28)
SONG_WEAPON_JOBS = ('BRD',)
DEFAULT_SUB = {'BRD': 'NIN'}           # (no sub saved for the job: a melee Bard dual wields on /NIN - BG Wiki Community Bard Guide)
# sets that are not where a Bard's melee weapon comes from
NOT_MELEE = re.compile(r'sets\.(?:idle|precast(?!\.WS\b)|midcast|defense|Kiting|latent|buff|resting|JA)\b', re.I)
_STATE_M = re.compile(r'state\.(?:WeaponSet|Weapons|CombatWeapon|MainWeapon)\s*=\s*M\s*\{([^}]*)\}')
_STATE_OPT = re.compile(r'state\.(?:WeaponSet|Weapons|CombatWeapon|MainWeapon)\s*:\s*options\s*\(([^)]*)\)')


def _source(loaded):
    try:
        return open(loaded.path, encoding='utf-8', errors='replace').read()
    except (OSError, AttributeError, TypeError):
        return ''


def state_weapons(loaded):
    """The weapons the file's own weapon state picks from, in its order: state.WeaponSet = M{['description']='Weapon Set', 'Carnwenhan',
    'Naegling', ...} (Mote), state.Weapons:options('Naegling', ...) (Selindrile)."""
    out = []
    text = _source(loaded)
    for m in list(_STATE_M.finditer(text)) + list(_STATE_OPT.finditer(text)):
        body = re.sub(r"\[\s*['\"]description['\"]\s*\]\s*=\s*(['\"]).*?\1", '', m.group(1))
        for a, b in re.findall(r"'([^']*)'|\"([^\"]*)\"", body):
            if (a or b) and (a or b) not in out:
                out.append(a or b)
    return out


def melee_bard(loaded, job):
    """A Bard file with a Savage Blade set: it fights with Naegling (or Kaja Sword), the only way a Bard can use Savage Blade."""
    return (job or '').upper() in SONG_WEAPON_JOBS and any(ws_in(s['path'], {'Savage Blade'}) for s in loaded.sets)


def _gear_slot(gear, keys):
    """The item in one of these slots of a set (None when empty)."""
    for k, g in (gear or {}).items():
        if k.lower() in keys and g.get('name', '').lower() not in ('empty', 'none', ''):
            return g
    return None


def melee_context(loaded, job, sub, weapons=()):
    """A Bard file's melee side, so its weapon skill and TP sets are judged the way GearSwap wears them (None for other jobs):
    'range' (where, gear): the instrument the engaged set wears - a weapon skill set that names no range keeps it on in game;
    'off' [(where, gear)]: on /NIN or /DNC, the off hands the file's weapon sets and dual wield sets hold; 'dw': the sub dual wields."""
    if (job or '').upper() not in SONG_WEAPON_JOBS:
        return None
    dw = (sub or '').upper() in DW_SUB
    by = {s['path']: s['gear'] for s in loaded.sets}
    rng = None
    for p in (('sets.engaged.DW', 'sets.engaged') if dw else ('sets.engaged',)):
        g = _gear_slot(by.get(p), ('range', 'ranged'))
        if g:
            rng = (p, g)
            break
    off = []
    if dw:
        off = [(w, _gear_slot(g, ('sub',))) for w, g in weapons if _gear_slot(g, ('sub',))]
        off += [(s['path'], _gear_slot(s['gear'], ('sub',))) for s in loaded.sets
                if is_tp_set(s['path']) and re.search(r'\bDW\b|Dual', s['path']) and _gear_slot(s['gear'], ('sub',))]
    return {'range': rng, 'off': off, 'dw': dw}


def _off_rank(e, in_file=2):
    """How good a weapon is as a melee off hand, best first: one the file holds in a melee weapon set's sub (in_file 0), then in any
    sub slot (1); a dagger or sword before a club; a magic weapon (Daybreak: Magic Damage, no melee stats) last; then the strongest."""
    kind = {'Dagger': 0, 'Sword': 1}.get(e.get('Skill Type'), 2)
    magic = bool(e.get('Magic Damage')) and not any(e.get(k) for k in ('TA', 'DA', 'QA', 'Store TP', 'Crit Rate'))
    return (in_file, kind, magic, -e.get('DMG', 0), e['Name'])


def _tp_weapon(r, gear, job, sub, owned_ids, items, index, names, weapons=()):
    """The weapon a TP set's name asks for: (gear with it in the main hand, why it's that one, why it can't be checked). weapons: the
    file's weapon sources (tp_weapons) - a Bard's dual wield pair is taken from them first."""
    import set_name
    import wsdist_runner as W
    pick = {}
    why = None
    bard = job.upper() in SONG_WEAPON_JOBS
    if any(k.lower() == 'main' for k in gear):
        return gear, 'the set itself has it', None
    if r['form'] == 'DW' and job.upper() not in DW_MAIN and (sub or '').upper() not in DW_SUB:
        more = '; a melee Bard dual wields on /NIN' if bard else ''
        return gear, None, f"{job}/{sub} can't dual wield (the sub job is set per job in Settings{more})"
    if r['weapon']:
        w = r['weapon']
        if not _owns(w, owned_ids, items):
            return gear, None, f"you don't own {w}"
        ents = W.entries_for(w, items, index)
        if not ents:
            return gear, None, f"wsdist doesn't know {w}"
        if job.lower() not in W.pick_variant(ents)['Jobs']:
            return gear, None, f"{job} can't use {w}"
        pick['main'], why = w, "the set's name says so"
    elif r['kind']:
        best = _best_owned((r['kind'],), job, owned_ids, items, index, names)
        if not best:
            return gear, None, f"no {r['kind']} {job} can use in your bags"
        own = ' (the others have sets of their own)' if best[0]['Name'] not in names.named and len(best) > 1 else ''
        pick['main'], why = best[0]['Name'], f"the set is named for the kind: your best {r['kind']}{own}"
    elif r['form']:
        best = _best_owned(set_name.ONE_HANDED, job, owned_ids, items, index, names)
        if not best:
            return gear, None, f"no one-handed weapon {job} can use in your bags"
        pick['main'], why = best[0]['Name'], f"a {r['form']} set is for a one-handed weapon: your best one"
        mains = [g['main']['name'] for _w, g in weapons if _gear_slot(g, ('main',))]
        first = next((e['Name'] for m in mains for e in best if set_name.norm(e['Name']) == set_name.norm(m)), None)
        if bard and first:                     # (a Bard: her melee weapon, not the strongest club or song dagger)
            pick['main'], why = first, f"a {r['form']} set: your melee weapon"
    if r['form'] == 'DW':
        others = [e for e in _best_owned(set_name.ONE_HANDED, job, owned_ids, items, index, names) if e['Name'] != pick.get('main')]
        if not others:
            return gear, None, 'no second one-handed weapon in your bags for a dual wield set'
        if bard:                               # (by what it does as an off hand, not by DMG: Daybreak, a magic club, was picked)
            held = [set_name.norm(g['sub']['name']) for _w, g in weapons if _gear_slot(g, ('sub',))]
            named = getattr(names, 'gsd_subs', ())                 # (every sub in the file: tp_upgrades fills it in)
            others.sort(key=lambda e: _off_rank(e, 0 if set_name.norm(e['Name']) in held else 1 if set_name.norm(e['Name']) in named else 2))
        pick['sub'] = others[0]['Name']
    elif r['form'] == 'SW':
        pick['sub'] = NO_SUB
    return with_weapons(gear, pick) if pick else gear, why, None


def _ws_weapon(ws, skill, gear, weapons, job, owned_ids, items, index):
    """The weapon for a weapon skill set: (gear, why it's that one, why it can't be checked, more notes). A weapon's own skill is
    judged with that weapon; one that needs its weapon is never judged with another."""
    import rema
    import set_name
    import wsdist_runner as W
    linked = rema.ws_weapon(ws)
    if not linked:
        return gear, None, None, []
    how = rema.needs_weapon(ws)
    shoots = skill in ('Archery', 'Marksmanship')           # (its weapon is the bow / gun, not what's in the main hand)
    held = _gear_slot(gear, ('main',)) if shoots else None
    e = held and W.entries_for(held['name'], items, index)
    if e and W.pick_variant(e).get('Skill Type') == skill:  # (a gun he picked as "the weapon" in Build a set)
        gear = dict({k: v for k, v in gear.items() if k.lower() not in ('main', 'range', 'ranged')}, range=held)
    mains = [v['name'] for k, v in gear.items() if k.lower() in (('range', 'ranged') if shoots else ('main',))]
    own_name = linked if set_name.norm(linked) in [set_name.norm(m) for m in mains] else None
    if own_name:
        return gear, f'{ws} is its own weapon skill', None, []
    if mains and not (how == 'always' and rema.family(mains[0])):       # (another Ultimate Weapon can't do it; a lesser version may)
        more = [f'{ws} on {mains[0]} needs {rema.QUEST[rema.family(linked)]}'] if how == 'quest' else []
        return gear, 'the set itself has it', None, more
    ents = W.entries_for(linked, items, index)
    if ents and _owns(linked, owned_ids, items) and job.lower() in W.pick_variant(ents)['Jobs']:
        if shoots:
            return dict(gear, range={'name': linked, 'augments': [], 'bag': None}), f'{ws} is its own weapon skill', None, []
        return with_weapons(gear, {'main': linked}), f'{ws} is its own weapon skill', None, []
    if how == 'always':
        return gear, None, rema.needs_text(ws), []
    if how == 'quest':
        for _name, wg in weapons:
            main = _gear_slot(wg, ('range', 'ranged')) if shoots else wg.get('main')
            e = main and W.entries_for(main['name'], items, index)
            if e and W.pick_variant(e).get('Skill Type') == skill:          # (his file names a weapon of the kind for it)
                return gear, None, None, [f'{ws} on another {skill} needs {rema.QUEST[rema.family(linked)]}']
        return gear, None, rema.needs_text(ws), []
    return gear, None, None, [f"{linked} isn't in your bags: {ws} tested with another {skill}"]


def _single_wield_sub(weapons, main, job, items, index):
    """(where, entry) of the shield (or other non-weapon sub) a weapon source holds with this main hand - a Bard's single wield pair."""
    import wsdist_runner as W
    if not main:
        return None
    for where, g in weapons:
        m, sb = _gear_slot(g, ('main',)), _gear_slot(g, ('sub',))
        if not (m and sb) or m['name'].lower() != main['Name'].lower():
            continue
        se = W.set_entries(sb['name'], items, index, job)
        e = se and W.pick_variant(se, sb.get('augments') or W._bag_augs(sb['name'], items))
        if e and e.get('Type') != 'Weapon' and W._can_use(job, e):
            return where, e
    return None


def _guess_off_hand(notes, cur, weapons):
    """A weapon skill judged with a main hand that came from a source with no off hand (state.WeaponSet (Carnwenhan): her file's
    customize_melee_set equips only main) and an off hand taken from another weapon set (sets.MeleeWeapons: Naegling + Fusetto +2): in game
    the off hand is whatever was on last, so the note says the off hand is a guess (2026-11-28, #44)."""
    main = (cur.get('main') or {}).get('Name', '').lower()
    mains = {w: (_gear_slot(g, ('main',)) or {}).get('name', '') for w, g in weapons}
    subs = {w for w, g in weapons if _gear_slot(g, ('sub',))}
    src = next((m.group(1) for n in notes for m in [re.match(r'weapon from (.+): ', n)] if m), None)     # (greedy: a weapon skill can hold ': ', Blade: Shun)
    if not src or src in subs:
        return notes
    out = []
    for n in notes:
        m = re.match(r'off hand: (.+) \((.+)\)$', n)
        if m and mains.get(m.group(2)) and mains[m.group(2)].lower() != main:
            n = (f"off hand: {m.group(1)} - a guess ({m.group(2)} holds it with {mains[m.group(2)]}; {src} puts on only the main "
                 f"hand, so in game the off hand is whatever was on last)")
        out.append(n)
    return out


def _dw_sources(weapons, main_ws, job, owned_ids, items, index, names, melee=None):
    """A TP set that names no weapon, for a job or sub job that dual wields (#2, TP2 / IN5, 2026-12-19: his BLU sets.engaged was judged
    with Sequence alone, so Dual Wield gear counted for nothing; measured 2-4.5 % slower): (more weapon sources, a function: the main
    hand's entry -> [(where, gear)] off hands, for wsdist_runner.plan_ws). The main hand comes from the file's own weapon sources first
    (unchanged), then its weapon state's weapons, then the weapon of its main weapon skill (Expiacion -> Tizona). The off hand: one the file
    holds with that main, any other its weapon sources hold, the weapons of his other weapon skill sets (Chant du Cygne -> Almace; a skill
    only its weapon does first), then his best one-handed weapon (the same kind first, then DMG). Never the main itself (one of each Rare
    weapon: plan_ws). A Bard: her own off hands (melee_context), as for her weapon skill sets. Each 'where' reads after the weapon's name."""
    import set_name
    import wsdist_runner as W
    held = {set_name.norm((_gear_slot(g, ('main',)) or {}).get('name', '')) for _w, g in weapons}
    extra = []
    def one_handed(n):              # (only a one-handed main hand has an off hand: a two-handed one stays as plan_tp finds it)
        ents = W.entries_for(n, items, index)
        e = ents and W.pick_variant(ents)
        return bool(e) and e.get('Type') == 'Weapon' and e.get('Skill Type') in set_name.ONE_HANDED and W._can_use(job, e)
    for n in getattr(weapons, 'state', ()):
        if set_name.norm(n) not in held and _owns(n, owned_ids, items) and one_handed(n):
            extra.append(('from your weapon mode', {'main': {'name': n, 'augments': [], 'bag': None}}))
            held.add(set_name.norm(n))
    links = list(getattr(weapons, 'links', ()))
    skill = W.ws_skill(main_ws) if main_ws else None
    for ws_, w, _only in sorted(links, key=lambda x: x[0] != main_ws):         # (the main weapon skill's weapon first)
        if (ws_ == main_ws or W.ws_skill(ws_) == skill) and set_name.norm(w) not in held and _owns(w, owned_ids, items) \
                and one_handed(w):
            extra.append((f'for your {ws_} sets', {'main': {'name': w, 'augments': [], 'bag': None}}))
            break

    def offs(main):
        if melee is not None:
            best = sorted(_best_owned(set_name.ONE_HANDED, job, owned_ids, items, index, names), key=_off_rank)
            return list(melee.get('off') or []) + [('as your best off hand', {'name': e['Name'], 'augments': []}) for e in best]
        mk = set_name.norm(main['Name'])
        out = []
        for w, g in weapons:                         # (the file holds this pair)
            m, sb = _gear_slot(g, ('main',)), _gear_slot(g, ('sub',))
            if m and sb and set_name.norm(m['name']) == mk:
                out.append((f'held with it in {w}', sb))
        out += [(f'from {w}', _gear_slot(g, ('sub',))) for w, g in weapons if _gear_slot(g, ('sub',))]
        out += [(f'for your {ws_} sets', {'name': w, 'augments': [], 'bag': None}) for ws_, w, _only in links
                if set_name.norm(w) != mk and _owns(w, owned_ids, items)]
        rest = _best_owned(set_name.ONE_HANDED, job, owned_ids, items, index, names)
        # (the same kind first, a magic weapon - Daybreak - last, then as _best_owned ranks them)
        rest.sort(key=lambda e: (e.get('Skill Type') != main.get('Skill Type'), _off_rank(e)[2]))
        return out + [('as your best off hand', {'name': e['Name'], 'augments': [], 'bag': None}) for e in rest]
    return extra, offs


def _dw_why(why, notes, cur):
    """The plain words for a TP set judged the dual wield way (#2): 'dual wield: Tizona for your Expiacion sets, Almace for your Chant du
    Cygne sets', or 'for your Chant du Cygne sets; single wield: no second one-handed weapon in your bags'. Takes plan_ws's own notes on
    where each hand came from out of the notes: (why, notes)."""
    main = cur['main']['Name']
    src_note = next((n for n in notes if n.startswith(('weapon from ', 'no weapon set: tested with your '))), None)
    src = src_note and re.match(r'weapon from (.+): ', src_note)      # (greedy: 'for your Blade: Shun sets: Heishi Shorinken')
    if why:                                          # (the main from the set's name)
        main_where = None
    elif src and ' / ' not in src_note:
        where = src.group(1)
        main_where = where if where.startswith(('for your', 'from your')) else f"from {where}"
    elif src_note and not src:                       # ('no weapon set: tested with your X': his strongest of the kind)
        main_where = f"your strongest {(cur['main'].get('Skill Type') or 'weapon').lower()}"
    else:                                            # (a weapon set that holds both hands keeps its own note)
        return why, notes
    main_part = main_where and (f"{main} ({main_where})" if main_where.startswith('your ') else f"{main} {main_where}")
    sub = cur.get('sub') or {}
    if sub.get('Type') != 'Weapon':
        if 'sub' in cur:
            return why, notes
        rest = [n for n in notes if n != src_note] if main_where else notes
        return f"{why or main_where}; single wield: no second one-handed weapon in your bags", rest
    off_note = next((n for n in reversed(notes) if n.startswith('off hand: ')), None)
    m = off_note and re.match(r'off hand: (.+?) \((.+)\)$', off_note)
    if not m:
        return why, notes
    where = m.group(2)
    off_part = f"{sub['Name']} {where if where.startswith(('for ', 'from ', 'held ', 'as ')) else 'from ' + where}"
    rest = [n for n in notes if n not in (off_note, src_note)] if main_part else [n for n in notes if n != off_note]
    if not main_part:
        return f"{why}; dual wield with {off_part}", rest
    return f"dual wield: {main_part}, {off_part}", rest


def plan_set(names, path, gear, job, sub, owned_ids, items, index, buffs=None, ws=None, weapons=(), main_ws=None, melee=None,
             weapon_given=False):
    """One set with what it's for: {'owned', 'cur', 'notes', 'skill', 'spec', 'error'}. spec: buffs plus what the name says
    (wsdist_runner reads 'aftermath', 'aftermath_why', 'set_haste', 'keep_accuracy'). names: set_name.FileInfo. melee: a Bard file's
    melee_context (the engaged instrument, the dual wield off hands). A TP set that names no weapon, for a job or sub job that dual
    wields, is judged with an off hand too (_dw_sources); weapon_given: the main hand in gear is the caller's (am_build), not the set's."""
    import rema
    import wsdist_runner as W
    r = names.read(path)
    out = {'owned': {}, 'cur': {}, 'notes': [], 'skill': None, 'spec': dict(buffs or {}), 'error': None, 'read': r}
    more = []
    # (#2: the set itself names a weapon - main or sub, also "empty" - so it's judged as it is)
    set_weapon = not weapon_given and any(k.lower() in ('main', 'sub') for k in gear)
    if ws:
        gear, why, out['error'], more = _ws_weapon(ws, W.ws_skill(ws), gear, weapons, job, owned_ids, items, index)
        only = W.ws_weapons_only(job, ws)
        named = _gear_slot(gear, ('main',))
        if not out['error'] and only and named and named['name'] not in only:
            out['error'] = f"{job} can't learn {ws}: only with {' / '.join(only)} in the main hand"
    else:
        gear, why, out['error'] = _tp_weapon(r, gear, job, sub, owned_ids, items, index, names, weapons)
    if out['error']:
        return out
    rng = (melee or {}).get('range')
    if ws:
        off = None
        if melee and melee.get('dw'):
            import set_name
            best = sorted(_best_owned(set_name.ONE_HANDED, job, owned_ids, items, index, names), key=_off_rank)
            off = list(melee.get('off') or []) + [('your best off hand', {'name': e['Name'], 'augments': []}) for e in best]
        owned, cur, notes, out['skill'] = W.plan_ws(job, sub, ws, gear, weapons, owned_ids, items, index, file_range=names.file_range,
                                                    keep_range=rng, off=off)
    else:
        extra, off = [], None
        if not set_weapon and r['form'] not in ('SW', 'DW') and can_dual_wield(job, sub):
            extra, off = _dw_sources(weapons, main_ws, job, owned_ids, items, index, names, melee)
        owned, cur, notes = plan_tp(job, sub, gear, list(weapons) + extra, main_ws, owned_ids, items, index, names.file_range,
                                    keep_range=rng, off=off)
        import set_name
        if off and (cur.get('main') or {}).get('Skill Type') in set_name.ONE_HANDED:
            why, notes = _dw_why(why, notes, cur)
    if melee and not melee.get('dw') and (cur.get('sub') or {}).get('Type') == 'Weapon':
        # (a Bard who can't dual wield on this sub job: a weapon set's knife can't go in her off hand)
        notes = notes + [f"off hand {cur['sub']['Name']} left out: {job}/{sub} can't dual wield"]
        cur = dict(cur)
        cur.pop('sub')
        owned = dict(owned, sub=[])
        shield = _single_wield_sub(weapons, cur.get('main'), job, items, index)
        if shield:
            # (her single wield pair holds a shield with that weapon - sets.MeleeWeaponsSingle: Naegling + Genbu's Shield: judged with it,
            # so a damage taken set counts its PDT)
            cur['sub'], owned['sub'] = shield[1], [shield[1]]
            notes.append(f"off hand: {shield[1]['Name']} ({shield[0]}, single wield)")
    if ws and melee:
        notes = _guess_off_hand(notes, cur, weapons)
    if ws and not melee and (cur.get('sub') or {}).get('Type') == 'Weapon' and not can_dual_wield(job, sub):
        # (2026-12-29: a set with a knife in the off hand on RDM/WAR: the game won't hold it, the search refused every swap because of it and
        #  the set was called the best there is)
        notes = notes + [f"off hand {cur['sub']['Name']} left out: {job}/{sub} can't dual wield"]
        cur = {k: v for k, v in cur.items() if k != 'sub'}
        owned = dict(owned, sub=[])
    main = cur.get('main')
    out.update(owned=owned, cur=cur)
    if main and out['skill'] in ('Archery', 'Marksmanship') and cur.get('ranged'):
        more.insert(0, f"weapon: {cur['ranged']['Name2']} ({why or 'the set names no other'})")
    elif main:
        off = cur.get('sub')
        more.insert(0, f"weapon: {main['Name2']}" + (f" / {off['Name2']}" if off and off.get('Name') != 'Empty' else '')
                    + f" ({why or 'nothing names a weapon for this set'})")
    spec = out['spec']
    if main and rema.family(main['Name']):
        if spec.get('aftermath') != 'auto':
            if 'aftermath' in spec:
                spec['aftermath_why'] = 'the level you picked'
        elif r['am'] is not None:
            spec['aftermath'] = rema.named_level(r['am'], main)
            spec['aftermath_why'] = "the set's name says Aftermath is up"
        elif r['am_down'] and not ws:
            spec['aftermath'] = 0
            spec['aftermath_why'] = f"this file has Aftermath sets for {names.label(r) or 'this weapon'}: this one is for when it's down"
    if r['haste']:
        spec['set_haste'] = r['haste']
        more.append("delay capped: it's a Haste set, so gear haste doesn't decide it" if r['haste'] == 'cap'
                    else f"magic haste {r['haste']}%, from the set's name")
    # (an Aftermath set too: built for damage, one simulator's Lv.3 set came out 130 accuracy lower - FFXIAH, 57175)
    if r['acc'] or r['mid'] or r['am'] is not None:
        spec['keep_accuracy'] = True
    out['notes'] = more + notes
    return out


def _judged(s, plan, info, entry=None):
    """What a set was judged with, for the report (also when nothing better was found)."""
    main = plan['cur'].get('main') or {}
    return {'set': s['path'], 'weapon': main.get('Name2'), 'aftermath': info.get('level'), 'metric': info.get('metric'),
            'haste': plan['spec'].get('set_haste'), 'keep_accuracy': bool(plan['spec'].get('keep_accuracy')),
            'notes': plan['notes'] + _am_notes(info), 'upgrade': bool(entry)}


# Weapon skills that do elemental damage (gsd_features.lua MAGIC_WS: the ones its obi feature swaps Orpheus's Sash / the Obi in for)
MAGIC_WS = ('Leaden Salute', 'Wildfire', 'Hot Shot', 'Aeolian Edge', 'Cyclone', 'Gust Slash', 'Sanguine Blade', 'Red Lotus Blade',
            'Burning Blade', 'Seraph Blade', 'Shining Blade', 'Frostbite', 'Freezebite', 'Herculean Slash', 'Thunder Thrust', 'Raiden Thrust',
            'Blade: Ei', 'Blade: Yu', 'Blade: Teki', 'Blade: To', 'Blade: Chi', 'Tachi: Jinpu', 'Tachi: Koki', 'Tachi: Goten',
            'Tachi: Kagero', 'Dark Harvest', 'Shadow of Death', 'Infernal Scythe', 'Energy Steal', 'Energy Drain', 'Shining Strike',
            'Seraph Strike', 'Flash Nova', 'Rock Crusher', 'Earth Crusher', 'Starburst', 'Sunburst', 'Cataclysm', 'Vidohunir',
            'Garland of Bliss', 'Omniscience', 'Primal Rend', 'Cloudsplitter', 'Trueflight', 'Flaming Arrow', 'Spirits Within')


# Blue spells gsd_features.lua's obi feature swaps a waist in for (its BLU_MAGIC list); other blue spells never get one.
OBI_BLUE = ('Anvil Lightning', 'Spectral Floe', 'Searing Tempest', 'Blinding Fulgor', 'Scouring Spate', 'Silent Storm', 'Entomb',
            'Tenebral Crush', 'Subduction', 'Magic Hammer', 'Rending Deluge', 'Charged Whisker', 'Thermal Pulse', 'Gates of Hades',
            'Leafstorm', 'Firespit', 'Molting Plumage', 'Uproot', 'Tem. Upheaval', 'Polar Roar', 'Water Bomb', 'Regurgitation',
            'Eyes On Me', 'Magic Fruit', 'Wild Carrot', 'White Wind', 'Healing Breeze', 'Plenilune Embrace', 'Restoral', 'Evryone. Grudge',
            'Acrid Stream', 'Dark Orb', 'Ice Break', 'Death Ray', 'Blazing Bound', 'Droning Whirlwind', 'Crashing Thunder',
            'Nectarous Deluge', 'Atra. Libations')


def obi_spell(spell):
    """Does his obi feature swap a waist in for this spell (gsd_features.lua elemental())? Blue magic: only its list; Dark Magic (Kaustra):
    only Drain / Aspir; nukes and helixes (Elemental Magic): yes."""
    import magic
    if spell in magic.BLUE:
        return spell in OBI_BLUE or spell.replace('Temporal', 'Tem.').replace('Everyone', 'Evryone.').replace('Atramentous', 'Atra.') in OBI_BLUE
    if spell == 'Kaustra':
        return False
    return True


def obi_feature(loaded, yalms=None):
    """The waists his file's GSD obi feature (gsd_features.lua G.obi) puts on by itself when they help - Orpheus's Sash when close,
    Hachirin-no-Obi on the right day / weather - or () when the file doesn't use it (#19, 2026-12-20). A set is then judged without them.
    The feature wears Orpheus only when 16 - distance >= its 'orpheus_min' (8): at `yalms` (default: the melee distance) farther than
    that it never does, so Orpheus stays an option there."""
    import wsdist_runner as W
    path = getattr(loaded, 'path', None)
    if not path:
        return ()
    try:
        import features
        o = (features.read(path) or {}).get('obi')
    except Exception:
        return ()
    if not isinstance(o, dict) or o.get('on') is not True:           # (as the Lua's on(): only an explicit on = true)
        return ()
    d = W.ORPHEUS_YALMS['melee'] if yalms is None else yalms
    try:
        o_min = int(o.get('orpheus_min') or 8)
    except (TypeError, ValueError):
        o_min = 8
    names = []
    if max(1, min(15, 16 - float(d))) >= o_min:
        names.append(o.get('orpheus'))
    names.append(o.get('obi'))
    return tuple(n for n in names if isinstance(n, str) and n.strip())


def obi_drop(loaded, job, spell=None, ws=None):
    """What a set may not use because his obi feature puts it on by itself, for this spell or weapon skill at its distance (#19)."""
    import wsdist_runner as W
    if ws is not None:
        return obi_feature(loaded, W.ws_yalms(ws)) if ws in MAGIC_WS else ()
    if spell is not None:
        import magic
        return obi_feature(loaded, magic.orpheus_yalms(job)) if obi_spell(spell) else ()
    return obi_feature(loaded)


def obi_note(names, refilled=None):
    """'Orpheus's Sash left out: your file's GSD obi feature puts it on by itself when it helps; your set is judged with Eschan Stone in
    its place'."""
    if not names:
        return ''
    out = (f"{' and '.join(names)} left out: your file's GSD obi feature puts {'them' if len(names) > 1 else 'it'} on by itself when "
           f"{'they help' if len(names) > 1 else 'it helps'}")
    put = [f"{e.get('Name2') or e.get('Name')} in place of {gone}" for gone, e in (refilled or {}).values()]
    return out + (f"; your set is judged with {', '.join(put)}" if put else '')


def orpheus_note(best, cur, nuke=False, excluded=(), yalms=None):
    """'Orpheus's Sash counted at +2 % (about 12 yalms away)' when the set (now or new) wears it (#19); '' when it was left out."""
    import wsdist_runner as W
    if W.ORPHEUS in (excluded or ()):
        return ''
    if W.ORPHEUS not in ((best.get('waist') or {}).get('Name'), (cur.get('waist') or {}).get('Name')):
        return ''
    d = W.ORPHEUS_YALMS['nuke' if nuke else 'melee'] if yalms is None else yalms
    return f"{W.ORPHEUS} counted at +{W.orpheus_bonus(d)} % (about {d:g} yalms from the monster; Settings)"


def refilled_cur(cur, info):
    """The set as 'now' was judged: a slot his obi feature's waist was taken out of holds what refill() put there."""
    rf = (info or {}).get('refilled') or {}
    return dict(cur, **{slot: e for slot, (gone, e) in rf.items()}) if rf else cur


def hit_note(info, enemy):
    """The TP set's hit rate (#23), when it isn't capped or a content profile asked for an accuracy floor; else ''."""
    import gsd_enemies
    import wsdist_runner as W
    h = (info.get('hit') or {}).get('best')
    if not h:
        return ''
    if h['hit'] >= h['cap'] - 1e-9 and not info.get('profile_acc'):
        return ''
    out = W.hit_words(h, enemy in gsd_enemies.CONTENT)
    if info.get('profile_acc'):
        n = info['profile_acc']
        out += (f"; {enemy} asks for at least {n:,} accuracy (an estimate)"
                + ('' if h['acc'] >= n else f" - {h['acc']:,} is the most this set reaches"))
    return out


def ws_upgrades(loaded, job, sub, owned_ids, items, index, only=None, progress=None, tp=1500, enemy='Apex Toad',
                targets=None, buffs=None, stats=None):
    """[{set, ws, now, best, gain, changes: {gs slot: name}, notes, dt_now, dt_best (, dt_asked, dt_met)}] for weapon
    skill sets with a better owned set. targets: {set path: {'dt', 'pdt', 'mdt'}} - the damage taken he wants in that
    set (the new set must reach it, even if it costs damage). buffs: what's up (wsdist_runner.buff_spec). stats (a dict) gets
    'judged': what each set was judged with."""
    import set_name
    import wsdist_runner as W
    known = W.ws_list()
    names = set_name.FileInfo(loaded, index)
    # weapons to test with: the weapon sets first, then any set that names one
    weapons = [(s['path'], s['gear']) for s in loaded.sets if s['path'].startswith('sets.weapons')]
    weapons += [(s['path'], s['gear']) for s in loaded.sets if not s['path'].startswith('sets.weapons') and 'main' in s['gear']]
    melee = None
    if job.upper() in SONG_WEAPON_JOBS:              # (a Bard: not her song / idle weapons; Naegling first with a Savage Blade set)
        weapons = tp_weapons(loaded, job, owned_ids, items)[0]
        melee = melee_context(loaded, job, sub, weapons)
    out = []
    import pld
    for s in loaded.sets:
        ws = ws_of(s['path'], known)
        if not ws or (only and ws not in only) or pld.takes(s['path'], job):      # (a PLD's Atonement is about enmity: pld_upgrades)
            continue
        if progress:
            progress(f'wsdist: {ws}')
        if W.ws_skill(ws) in ('Archery', 'Marksmanship'):
            out.append({'set': s['path'], 'ws': ws, 'error': 'ranged weapon skills are not checked yet'})
            continue
        try:
            plan = plan_set(names, s['path'], with_weapons(s['gear'], (targets or {}).get(s['path'])), job, sub, owned_ids, items, index,
                            buffs, ws, weapons, melee=melee)
            if plan['error']:
                out.append({'set': s['path'], 'ws': ws, 'error': plan['error']})
                continue
            owned, cur, notes, skill = plan['owned'], plan['cur'], plan['notes'], plan['skill']
            if 'main' not in cur:
                need_w = W.ws_weapons_only(job, ws)      # (never 'only': that is which weapon skills to judge)
                out.append({'set': s['path'], 'ws': ws, 'error': f"{job} can only use {ws} with {' / '.join(need_w)} in the main hand: none in your bags"
                            if need_w else f'no {skill or "matching"} weapon {job} can use in the bags to test it with'})
                continue
            req = W.dt_requirement((targets or {}).get(s['path']))
            kept = False
            if req is None and job == 'PLD':                      # (the guide's WS sets keep damage taken capped: a tank still gets hit)
                req = keep_dt(s['gear'], items)
                kept = bool(req)
                if req:
                    notes = notes + [f'damage taken kept as it is now ({-req[0]:.0f} % / {-req[1]:.0f} %), as a tank']
            info = {}
            drop = obi_drop(loaded, job, ws=ws)
            best, dmg, now = W.best_ws_set(job, sub, ws, owned, cur, tp=tp, enemy_name=enemy, req=req, info=info, buffs=plan['spec'],
                                           path=s['path'], exclude=drop)
            cur = refilled_cur(cur, info)                     # (#19: compared with the set 'now' was judged as)
            if drop:
                notes = notes + [obi_note(drop, info.get('refilled'))]
            if stats is not None:
                stats.setdefault('judged', []).append(_judged(s, plan, info))
        except Exception as e:                                         # one weapon skill failing doesn't stop the rest
            out.append({'set': s['path'], 'ws': ws, 'error': f'wsdist could not simulate it: {e}'})
            continue
        for p1, p2 in (('ear1', 'ear2'), ('ring1', 'ring2')):
            w1, w2 = W.SLOT_MAP[p1], W.SLOT_MAP[p2]
            c1 = cur.get(w1, {}).get('Name') if cur.get(w1) else None
            c2 = cur.get(w2, {}).get('Name') if cur.get(w2) else None
            if best[w1]['Name'] == c2 or best[w2]['Name'] == c1:       # keep an item on the side it already is
                best[w1], best[w2] = best[w2], best[w1]
        changes = {}
        for slot, gs in W.GS_SLOT.items():
            if slot in ('main', 'sub', 'ranged'):
                continue
            a = cur.get(slot, {}).get('Name2') if cur.get(slot) else None
            b = best[slot]['Name2'] if best.get(slot) and best[slot]['Name'] != 'Empty' else None
            if b and a != b:
                changes[gs] = gs_item(best[slot], items)
        # earrings / rings that only swapped sides aren't a change
        for p1, p2 in (('ear1', 'ear2'), ('ring1', 'ring2')):
            w1, w2 = W.SLOT_MAP[p1], W.SLOT_MAP[p2]
            cur_pair = [cur.get(w1, {}).get('Name') if cur.get(w1) else None, cur.get(w2, {}).get('Name') if cur.get(w2) else None]
            best_pair = [best[w1]['Name'] if best[w1]['Name'] != 'Empty' else None, best[w2]['Name'] if best[w2]['Name'] != 'Empty' else None]
            if _pairs_same(cur_pair, best_pair):
                changes.pop(p1, None)
                changes.pop(p2, None)
        _cover(W, changes, best, cur)
        notes = notes + _am_notes(info) + dt_plus_note(info)
        if ws in MAGIC_WS:
            notes = notes + [x for x in (orpheus_note(best, cur, excluded=drop, yalms=W.ws_yalms(ws)), _ws_meva_note(enemy)) if x]
        notes = notes + _rank_notes(W, [best[sl] for sl in best if W.GS_SLOT.get(sl) in changes], notes)
        assumed = [f"{best[sl]['Name2']}" for sl in best if best[sl]['Name2'] != best[sl]['Name'] and W.GS_SLOT.get(sl) in changes
                   and best[sl]['Name2'] not in W.RANK_BUILT]          # (his own rank, not assumed: said above)
        if assumed:
            notes = notes + ['augment path assumed: ' + ', '.join(assumed)]
        gain = (dmg - now) / now * 100 if now else 0
        dtf = _dt_fields(info, req)
        dt_fix = bool(req) and not kept and not dtf.get('dt_was_met') and changes      # his damage taken, even if it costs damage (not the tank's own: only a gain)
        if changes and (gain >= 1 or dt_fix):
            slot_gain = {}                     # (what each changed slot alone adds: shown beside the change before it is written, his request 2026-11-21)
            for wslot, gs in W.GS_SLOT.items():
                if gs in changes:
                    try:
                        slot_gain[gs] = round(W.set_damage(job, sub, ws, dict(cur, **{wslot: best[wslot]}), tp=tp, enemy_name=enemy, buffs=plan['spec']) - now)
                    except Exception:
                        pass
            out.append(dict({'set': s['path'], 'ws': ws, 'now': round(now), 'best': round(dmg), 'gain': round(gain, 1),
                             'changes': changes, 'notes': notes + ([meva_note(dtf)] if dtf.get('meva_asked') else []), 'dt_fix': bool(dt_fix), 'slot_gain': slot_gain}, **dtf))
    return out


def _ws_meva_note(enemy):
    import gsd_enemies
    w = gsd_enemies.meva_words(enemy)
    return f'judged against the {w}' if w else ''


def magic_notes(info, enemy, best, cur, nuke):
    """#9 / #19 notes for a nuke set: how often it lands (the monster's Magic Evasion, an estimate), the magic accuracy floor, Orpheus."""
    import magic
    out = []
    land = info.get('landing') or {}
    w = magic.landing_words(land.get('now'), land.get('best'), enemy)
    if w:
        out.append('Now ' + w)
    else:
        out.append("every spell is taken to land (Settings), so magic accuracy isn't counted")
    if info.get('macc_search'):
        out.append('the spell lands rarely, so the search also started from your most magic accuracy')
    mc = info.get('macc')
    if mc:
        reach = '' if mc['floor'] >= mc['asked'] else f" - {mc['floor']:,} is the most your gear reaches"
        out.append(f"magic accuracy kept at least {mc['asked']:,}{reach} (now {mc['now']:,}, new {mc['best']:,})")
    o = orpheus_note(best, cur, nuke, excluded=info.get('excluded') or ())
    if o:
        out.append(o)
    if info.get('excluded'):
        out.append(obi_note(info['excluded'], info.get('refilled')))
    return out


def magic_upgrades(loaded, job, sub, owned_ids, items, index, progress=None, enemy='Apex Toad', targets=None, buffs=None, stats=None,
                   limit=8, seconds=90):
    """Nuke sets - black, scholar and blue magic (magic.py; his request 2026-11-07): [{set, ws: 'Magic: <spell>', kind: 'magic', now,
    best, gain, changes, notes, spell, opts}]. A mage's set may change its weapons too. The first `limit` sets always (the shortest
    names first), then the rest while `seconds` last: a Scholar's or Black Mage's HighTierNuke sets, worn for every tier V nuke, were past the
    old limit of 8 and nobody said so (2026-12-29). Sets with the same gear and spell are worked out once. stats gets 'total' and 'checked'."""
    import magic
    import wsdist_runner as W
    weapons = [(s['path'], s['gear']) for s in loaded.sets if s['path'].startswith('sets.weapons')]
    weapons += [(s['path'], s['gear']) for s in loaded.sets if not s['path'].startswith('sets.weapons') and 'main' in s['gear']]
    rows = [s for s in loaded.sets if (magic.spell_for(s['path'], job) or ('Impact',))[0] != 'Impact']     # (Impact: job_sets, it has to land)
    rows.sort(key=lambda s: (s['path'].count('.') + s['path'].count('['), len(s['path'])))
    wanted = [s for s in rows if (targets or {}).get(s['path'])]
    out = []
    import copy
    import time
    first = rows[:limit] + [s for s in wanted if s not in rows[:limit]]
    began, done, checked = time.time(), {}, 0
    for i, s in enumerate(first + [s for s in rows[limit:] if s not in wanted]):
        if i >= len(first) and time.time() - began > seconds:
            break
        checked += 1
        tg = (targets or {}).get(s['path']) or {}
        spell, burst = magic.spell_for(s['path'], job)
        spell = tg.get('spell') or spell
        opts = dict(magic.default_options(job, spell, burst), **(tg.get('magic') or {}))
        label = 'Magic: ' + magic.words(spell, opts)
        key = repr((spell, sorted(opts.items(), key=str), sorted(tg.items(), key=str), s['path'].lower().rsplit('.', 1)[-1] if s['path'].lower().endswith(
            ('.resistant', '.fodder', '.acc')) else '', sorted(((str(k), str(v)) for k, v in magic.merged_gear(loaded, s['path'], job)[0].items()))))
        if key in done:                                       # (the same gear, spell and mode under another name)
            entry, judged = copy.deepcopy(done[key])
            if entry:
                out.append(dict(entry, set=s['path']))
            if stats is not None:
                stats.setdefault('judged', []).append(dict(judged, set=s['path']))
            continue
        if progress:
            progress(f'wsdist: {label}')
        try:
            free = magic.free_weapons(job) and not (tg.get('main') or tg.get('sub'))
            worn, under = magic.merged_gear(loaded, s['path'], job)
            owned, cur, notes = magic.plan(job, sub, with_weapons(worn, tg), weapons, owned_ids, items, index, free=free)
            if under:
                notes = notes + [f'judged as worn: on top of {under}']
            req = W.dt_requirement(tg)
            info = {}
            best, dmg, now = magic.best_set(job, sub, spell, owned, cur, enemy_name=enemy, req=req, info=info, buffs=buffs, opts=opts,
                                            path=s['path'], exclude=obi_drop(loaded, job, spell=spell))
            cur = refilled_cur(cur, info)                     # (#19: compared with the set 'now' was judged as)
        except Exception as e:
            out.append({'set': s['path'], 'ws': label, 'kind': 'magic', 'error': f'wsdist could not simulate it: {e}'})
            continue
        changes = {}
        for slot, gs in W.GS_SLOT.items():
            if slot == 'ranged' or (slot in ('main', 'sub') and not free):
                continue
            a = cur.get(slot, {}).get('Name2') if cur.get(slot) else None
            b = best[slot]['Name2'] if best.get(slot) and best[slot]['Name'] != 'Empty' else None
            if b and a != b:
                changes[gs] = gs_item(best[slot], items)
        for p1, p2 in (('ear1', 'ear2'), ('ring1', 'ring2')):
            w1, w2 = W.SLOT_MAP[p1], W.SLOT_MAP[p2]
            cp_ = [cur.get(w1, {}).get('Name') if cur.get(w1) else None, cur.get(w2, {}).get('Name') if cur.get(w2) else None]
            bp_ = [best[w1]['Name'] if best[w1]['Name'] != 'Empty' else None, best[w2]['Name'] if best[w2]['Name'] != 'Empty' else None]
            if _pairs_same(cp_, bp_):
                changes.pop(p1, None)
                changes.pop(p2, None)
        _no_double_written(W, changes, best, cur)
        notes = notes + _rank_notes(W, [best[sl] for sl in best if W.GS_SLOT.get(sl) in changes], notes)
        assumed = [best[sl]['Name2'] for sl in best if best[sl]['Name2'] != best[sl]['Name'] and W.GS_SLOT.get(sl) in changes
                   and best[sl]['Name2'] not in W.RANK_BUILT]
        if assumed:
            notes = notes + ['augment path assumed: ' + ', '.join(assumed)]
        notes = notes + magic_notes(info, enemy, best, cur, job != 'BLU')
        magic.hood_fix(changes, (best.get('body') or {}).get('Name'), cur.get('head') or magic.head_in(worn))
        _cover(W, changes, best, cur)
        gain = (dmg - now) / now * 100 if now else 0
        dtf = _dt_fields(info, req)
        dt_fix = bool(req) and not dtf.get('dt_was_met') and changes
        mc = info.get('macc') or {}
        if mc and mc['now'] < mc['asked'] and mc['best'] > mc['now'] and changes:
            dt_fix = True                                  # (#9: the magic accuracy he asked for, even if it costs damage)
        entry = None
        if changes and (gain >= 1 or dt_fix):
            entry = dict({'set': s['path'], 'ws': label, 'kind': 'magic', 'spell': spell, 'opts': opts, 'now': round(now), 'best': round(dmg),
                          'gain': round(gain, 1), 'changes': changes, 'notes': notes + ([meva_note(dtf)] if dtf.get('meva_asked') else []), 'dt_fix': bool(dt_fix)}, **dtf)
            out.append(entry)
        judged = {'set': s['path'], 'weapon': (cur.get('main') or {}).get('Name2'), 'spell': spell, 'opts': opts, 'notes': notes, 'upgrade': bool(entry)}
        done[key] = copy.deepcopy((entry, judged))
        if stats is not None:
            stats.setdefault('judged', []).append(judged)
    if stats is not None:
        stats.update(total=len(rows), checked=checked)
    return out


def keep_dt(gear, items):
    """(PDT, MDT) a set has now, as wsdist's requirement (-50, -38); None when it has none."""
    global _IDLE_DATA
    import healing
    if _IDLE_DATA is None:
        _IDLE_DATA = healing.ItemData()
    pd, md = healing.dt_totals(healing.totals(healing.set_to_gear(gear, items, _IDLE_DATA)))
    pd, md = min(50, pd), min(50, md)
    return (-float(pd), -float(md)) if pd or md else None


def tp_ws_damage(loaded, job, sub, cur, owned_ids, items, index, ws_tp, enemy, buffs, cache=None):
    """What a weapon skill does with this TP set's weapon, for judging by overall damage per second: the set in his file for
    the weapon's linked weapon skill, else the one of his weapon skill sets for that weapon's kind that does the most damage with it (Savage
    Blade for a BLU with Naegling). A wsdist_runner.WSCurve (a number: the damage at ws_tp; with the damage a little above it and the TP it
    gives back). None: no such set (wsdist_runner then uses the linked weapon skill with the TP set on).
    (Math audit #5, 2026-12-19: a weapon with no linked weapon skill - Naegling - used to get none, so "damage a second" left the weapon
    skills out for it.)"""
    import rema
    import wsdist_runner as W
    main = cur.get('main')
    if not main:
        return None
    key = (main['Name2'], (cur.get('sub') or {}).get('Name2'), (buffs or {}).get('aftermath'))
    if cache is not None and key in cache:
        return cache[key]
    known, linked = W.ws_list(), rema.linked_ws(main['Name'])
    found, cands = None, {}
    for s in loaded.sets:
        ws = ws_of(s['path'], known)
        if not ws or W.ws_skill(ws) != main.get('Skill Type'):
            continue
        if rema.needs_weapon(ws) and ws != linked:                     # (another weapon's own: not this one's)
            continue
        cands.setdefault(ws, s)                                         # (the first set for each: sets.precast.WS["X"] before its .Acc)
        if ws == linked and not found:
            found = (s, ws)
    spec = {k: v for k, v in (buffs or {}).items() if k not in ('set_haste', 'keep_accuracy', 'aftermath_why')}

    def curve(s, ws):
        try:
            _o, wc, _n, _s = W.plan_ws(job, sub, ws, s['gear'], [], owned_ids, items, index)
            wc = dict(wc, main=main)
            if cur.get('sub'):
                wc['sub'] = cur['sub']
            return W.ws_curve(job, sub, ws, wc, tp=ws_tp, enemy_name=enemy, buffs=spec)   # (#11: its damage a little above ws_tp too, TP back)
        except Exception:
            return None
    if found:
        out = curve(*found)
    else:
        tries = [c for c in (curve(s, ws) for ws, s in cands.items()) if c is not None]
        out = max(tries, key=float) if tries else None
    if cache is not None:
        cache[key] = out
    return out


_IDLE_DATA = None


def idle_upgrades(loaded, job, sub, bags, items, targets=None, stats=None, real=None):
    """[{set, ws: 'Idle: <set>', kind: 'idle', now, best, gain, unit: 'idle', now_text, best_text, changes, notes, dt...}] for idle sets with a better owned set.
    Not wsdist: idle.py, on the game's item text. targets: the damage taken he set for them (the new set must reach it)."""
    global _IDLE_DATA
    import healing
    import idle
    import wsdist_runner as W
    if _IDLE_DATA is None:
        _IDLE_DATA = healing.ItemData()
    counts, seen = {}, set()
    for b, c in bags.items():
        if not b.startswith('_') and b in checks.EQUIP_BAGS:
            for iid, n in c.items():
                it = items.by_id.get(iid)
                if it:
                    counts[it['en']] = counts.get(it['en'], 0) + n
                    seen.add(iid)
    owned = [items.by_id[i] for i in seen if not (job in checks.JOBS and items.by_id[i]['jobs'] and not items.by_id[i]['jobs'] & (1 << checks.JOBS[job]))]
    healing.NATION = (bags or {}).get('_nation')
    cands = healing.candidates(owned, _IDLE_DATA, healing.known_augments([loaded]), real)      # (real: checks.load_augments, the gear as it is in his bags)
    out = []
    import pld
    # (all of them since 2026-12-29: it stopped at the six shortest names, so a file's defense and mode sets were never looked at. pld_upgrades: a PLD's)
    todo = [s for s in idle.checked_sets(loaded, limit=60) if not pld.takes(s['path'], job)]
    wanted = [s for s in loaded.sets if idle.is_idle(s['path']) and (targets or {}).get(s['path']) and s not in todo and not pld.takes(s['path'], job)]
    for s in todo + wanted:
        target = (targets or {}).get(s['path']) or {}
        need = need_of(target)
        r = _either_copy(s['gear'], cands, lambda cs: idle.judge(s['path'], s['gear'], job, sub, cs, counts, items, _IDLE_DATA, need=need, keep_weapons=True if target.get('main') or target.get('sub') else None))
        if stats is not None:
            stats.setdefault('judged', []).append({'set': s['path'], 'focus': r['focus'], 'now': idle.words(r['n_now'], r['base']), 'best': idle.words(r['n_best'], r['base'])})
        gain = (r['val'] - r['now']) / r['now'] * 100 if r['now'] else (100 if r['val'] > 0 else 0)
        req = W.dt_requirement(target)
        info = {'now': (-r['n_now']['pdt'], -r['n_now']['mdt']), 'best': (-r['n_best']['pdt'], -r['n_best']['mdt'])}
        if target.get('meva'):
            info['meva'] = {'now': r['n_now'].get('meva', 0), 'best': r['n_best'].get('meva', 0), 'asked': int(target['meva'])}
        dtf = _dt_fields(info, req)
        dt_fix = bool(req) and not dtf.get('dt_was_met') and bool(r['changes'])
        if r['changes'] and (gain >= 1 or dt_fix):
            changes = dict(r['changes'])        # ({name, augments} when he has two different copies: the name alone lets GearSwap pick the wrong one)
            out.append(dict({'set': s['path'], 'ws': 'Idle: ' + s['path'][len('sets.'):], 'kind': 'idle', 'now': r['now'], 'best': r['val'], 'gain': round(gain, 1), 'unit': 'idle',
                             'now_text': idle.words(r['n_now'], r['base']), 'best_text': idle.words(r['n_best'], r['base']), 'changes': changes,
                             'notes': r['notes'] + ([meva_note(dtf)] if dtf.get('meva_asked') else []), 'dt_fix': dt_fix}, **dtf))
    return out


def gear_file(path):
    """A Selindrile / Mote job file holds the rules; the sets are in <Name>_<JOB>_gear.lua beside it (any capitals). None if there isn't one."""
    folder, base = os.path.split(path)
    want = os.path.splitext(base)[0].lower() + '_gear.lua'
    try:
        for n in os.listdir(folder or '.'):
            if n.lower() == want:
                return os.path.join(folder, n)
    except OSError:
        pass
    return None


def pet_upgrades(loaded, job, sub, bags, items, targets=None, stats=None, real=None):
    """Automaton sets (pup.py), the same kind of entries as idle_upgrades. kind 'pet'."""
    global _IDLE_DATA
    import healing
    import pup
    if _IDLE_DATA is None:
        _IDLE_DATA = healing.ItemData()
    counts, seen = {}, set()
    for b, c in bags.items():
        if not b.startswith('_') and b in checks.EQUIP_BAGS:
            for iid, n in c.items():
                it = items.by_id.get(iid)
                if it:
                    counts[it['en']] = counts.get(it['en'], 0) + n
                    seen.add(iid)
    owned = [items.by_id[i] for i in seen if not (job in checks.JOBS and items.by_id[i]['jobs'] and not items.by_id[i]['jobs'] & (1 << checks.JOBS[job]))]
    healing.NATION = (bags or {}).get('_nation')
    cands = healing.candidates(owned, _IDLE_DATA, healing.known_augments([loaded]), real)      # (real: checks.load_augments, the gear as it is in his bags)
    out = []
    for s in pup.checked_sets(loaded):
        target = (targets or {}).get(s['path']) or {}
        need = need_of(target)
        r = _either_copy(s['gear'], cands, lambda cs: pup.judge(s['path'], s['gear'], job, sub, cs, counts, items, _IDLE_DATA, need=need))
        if stats is not None:
            stats.setdefault('judged', []).append({'set': s['path'], 'focus': r['focus'], 'now': pup.words(r['n_now'], r['focus']), 'best': pup.words(r['n_best'], r['focus'])})
        gain = (r['val'] - r['now']) / r['now'] * 100 if r['now'] else (100 if r['val'] > 0 else 0)
        if r['changes'] and gain >= 1:
            changes = dict(r['changes'])        # ({name, augments} when he has two different copies: the name alone lets GearSwap pick the wrong one)
            out.append({'set': s['path'], 'ws': 'Automaton: ' + s['path'][len('sets.'):], 'kind': 'pet', 'now': r['now'], 'best': r['val'], 'gain': round(gain, 1), 'unit': 'pet',
                        'now_text': pup.words(r['n_now'], r['focus']), 'best_text': pup.words(r['n_best'], r['focus']), 'changes': changes, 'notes': r['notes'], 'dt_fix': False})
    return out


def need_of(target, sird=False):
    """What a set must have from his numbers ({'dt', 'pdt', 'mdt', 'sird'}): damage taken up to 50 %; interruption down as he typed it, with 5/5 merits
    (10 %) taken off for what gear must give."""
    need = {k: min(50, int(target.get(k) or 0)) for k in ('dt', 'pdt', 'mdt') if target.get(k)}
    if target.get('meva'):
        need['meva'] = int(target['meva'])                  # (gear Magic Evasion, no cap - 2026-11-29)
    if sird and target.get('sird'):
        import pld
        need['sird'] = max(0, min(pld.SIRD_CAP, int(target['sird'])) - pld.sird_merits())
    return need


def pld_upgrades(loaded, job, sub, bags, items, targets=None, stats=None, limit=None, only=None, real=None):
    """A Paladin's tank sets (pld.py: the FFXIAH PLD guide's rules), the same kind of entries as idle_upgrades. kind 'pld'."""
    global _IDLE_DATA
    import healing
    import pld
    if _IDLE_DATA is None:
        _IDLE_DATA = healing.ItemData()
    counts, seen = {}, set()
    for b, c in bags.items():
        if not b.startswith('_') and b in checks.EQUIP_BAGS:
            for iid, n in c.items():
                it = items.by_id.get(iid)
                if it:
                    counts[it['en']] = counts.get(it['en'], 0) + n
                    seen.add(iid)
    owned = [items.by_id[i] for i in seen if not (job in checks.JOBS and items.by_id[i]['jobs'] and not items.by_id[i]['jobs'] & (1 << checks.JOBS[job]))]
    healing.NATION = (bags or {}).get('_nation')
    cands = healing.candidates(owned, _IDLE_DATA, healing.known_augments([loaded]), real)      # (real: checks.load_augments, the gear as it is in his bags)
    ihp = pld.idle_hp(loaded, items, _IDLE_DATA, counts)
    out, done = [], {}
    for s in pld.checked_sets(loaded, limit):
        if only and s['path'] != only:
            continue
        target = (targets or {}).get(s['path']) or {}
        need = need_of(target, sird=True)
        # (his ability sets are often the same gear: the same set for the same purpose is worked out once)
        key = (pld.focus_for(s['path']), tuple(sorted((k, g['name'], tuple(g.get('augments') or ())) for k, g in s['gear'].items())), tuple(sorted(need.items())),
               s['path'].startswith('sets.buff'))
        if key in done:
            r = done[key]
        else:
            r = done[key] = _either_copy(s['gear'], cands, lambda cs: pld.judge(s['path'], s['gear'], job, sub, cs, counts, items, _IDLE_DATA, need=need, idle_hp=ihp))
        tip = pld.advice(r['n_best'], r['focus'], ihp)
        if stats is not None:
            stats.setdefault('judged', []).append({'set': s['path'], 'focus': r['focus'], 'now': pld.words(r['n_now'], r['focus']), 'best': pld.words(r['n_best'], r['focus']), 'tip': tip})
        gain = (r['val'] - r['now']) / r['now'] * 100 if r['now'] else (100 if r['val'] > 0 else 0)
        fix = bool(need) and r.get('short_now', 0) > r['short']          # (it gets the numbers he set, even if something else costs)
        if r['changes'] and (gain >= 1 or fix):
            changes = dict(r['changes'])        # ({name, augments} when he has two different copies: the name alone lets GearSwap pick the wrong one)
            out.append({'set': s['path'], 'ws': 'Tank: ' + s['path'][len('sets.'):], 'kind': 'pld', 'now': r['now'], 'best': r['val'], 'gain': round(gain, 1), 'unit': 'pld',
                        'now_text': pld.words(r['n_now'], r['focus']), 'best_text': pld.words(r['n_best'], r['focus']), 'changes': changes,
                        'notes': r['notes'] + ([tip] if tip else []) + ([f"short of what you set by {r['short']}"] if r['short'] else []), 'dt_fix': fix})
    return out


def _owned_cands(loaded, job, bags, items, real=None):
    """(candidates, counts) of what's in the inventory and wardrobes, for the item-text judges. real: checks.load_augments(character)."""
    global _IDLE_DATA
    import healing
    if _IDLE_DATA is None:
        _IDLE_DATA = healing.ItemData()
    counts, seen = {}, set()
    for b, c in (bags or {}).items():
        if not b.startswith('_') and b in checks.EQUIP_BAGS:
            for iid, n in c.items():
                it = items.by_id.get(iid)
                if it:
                    counts[it['en']] = counts.get(it['en'], 0) + n
                    seen.add(iid)
    owned = [items.by_id[i] for i in seen if not (job in checks.JOBS and items.by_id[i]['jobs'] and not items.by_id[i]['jobs'] & (1 << checks.JOBS[job]))]
    healing.NATION = (bags or {}).get('_nation')
    return healing.candidates(owned, _IDLE_DATA, healing.known_augments([loaded]), real), counts


def _either_copy(gear, cands, judge):
    """judge(his gear) of one set. A set that only says "Telchine Gloves" while he has two different pairs: GearSwap leaves on whichever pair is
    already worn (after a Fast Cast precast, the Fast Cast pair), so the set is judged with the other pair too and the worse of the two counts
    (2026-12-29). Writing the pair with its augments then settles it."""
    r = judge(cands)
    plain = {str(g['name']).lower() for g in gear.values() if not g.get('augments')}
    if any(c.get('copies', 1) > 1 and (c['name'].lower() in plain or str(c.get('enl')).lower() in plain) for c in cands):
        r2 = judge(list(reversed(cands)))
        if r2['changes'] and r2['val'] - r2['now'] > r['val'] - r['now']:
            return r2
    return r


def job_upgrades(loaded, job, sub, bags, items, targets=None, stats=None, only=None, ideas=True, progress=None, real=None):
    """Every other set of the job (job_sets.py: fast cast, enhancing, enfeebling, songs, rolls, Quick Draw, TH, Blood Pacts, Ready, BLU skill / cures,
    ability sets ...), judged by what that set is for. The same kind of entries as pld_upgrades; kind 'jobset'."""
    import job_sets
    import pet_moves
    import real as real_results
    cands, counts = _owned_cands(loaded, job, bags, items, real)
    every = job_sets.all_candidates(job, items, _IDLE_DATA) if ideas and job in checks.JOBS else None
    out, done = [], {}
    rows = job_sets.checked_sets(loaded, job)
    for i, s in enumerate(rows):
        if only and s['path'] != only:
            continue
        if progress and i % 10 == 0:
            progress(f'job sets {i + 1} of {len(rows)}')
        target = (targets or {}).get(s['path']) or {}
        need = need_of(target, sird=True)
        # ('tpeat' in the path is part of the key: a TPEat luopan set keeps its TP weapons, an idle.Pet one doesn't, so two luopan sets
        # with the same gear but different purposes - e.g. TPEat.Pet = set_combine(sets.idle.Pet, {}) - must each be judged on their own)
        key = (job_sets.focus_for(s['path'], job), job_sets.ability_of(s['path']), real_results.spell_of(s['path']), job_sets.song_of(s['path'], job_sets.focus_for(s['path'], job)),
               str(pet_moves.move_for(s['path'], job_sets.focus_for(s['path'], job))), tuple(sorted((k, g['name'], tuple(g.get('augments') or ())) for k, g in s['gear'].items())),
               tuple(sorted(need.items())), 'tpeat' in s['path'].lower())
        try:
            if key in done:
                r = done[key]
            else:
                r = done[key] = _either_copy(s['gear'], cands, lambda cs: job_sets.judge(s['path'], s['gear'], job, sub, cs, counts, items, _IDLE_DATA, need=need, ideas=every))
        except Exception as e:                              # (one odd set never stops the check-up)
            if stats is not None:
                stats.setdefault('errors', []).append(f"{s['path']}: {e}")
            continue
        tip = job_sets.tip(r['n_best'], r['focus'])
        idea = job_sets.ideas_text(r.get('ideas'))
        if stats is not None:
            stats.setdefault('judged', []).append({'set': s['path'], 'focus': r['focus'], 'now': job_sets.say(r['n_now'], r['focus']),
                                                   'best': job_sets.say(r['n_best'], r['focus']), 'tip': tip, 'ideas': idea,
                                                   'notes': list(r.get('notes') or ())})
        # (better at what the set is for, not only in damage taken: an ability set with no gear for the ability stays as it is)
        m0, m1 = r.get('main_now', r['now']), r.get('main_best', r['val'])
        gain = (m1 - m0) / abs(m0) * 100 if m0 else (100 if m1 > 0 else 0)
        if r['val'] <= r['now']:
            gain = 0
        fix = bool(need) and r.get('short_now', 0) > r['short']
        if r['changes'] and (gain >= 1 or fix):
            changes = dict(r['changes'])        # ({name, augments} when he has two different copies: the name alone lets GearSwap pick the wrong one)
            out.append({'set': s['path'], 'ws': f"{r['focus']}: " + s['path'][len('sets.'):], 'kind': 'jobset', 'now': r['now'], 'best': r['val'], 'gain': round(gain, 1),
                        'unit': 'jobset', 'focus': r['focus'], 'now_text': job_sets.say(r['n_now'], r['focus']), 'best_text': job_sets.say(r['n_best'], r['focus']),
                        'changes': changes, 'notes': r['notes'] + ([tip] if tip else []) + ([idea] if idea else []) +
                        ([f"short of what you set by {r['short']}"] if r['short'] else []), 'dt_fix': fix})
    return out


def replan(character, path, set_path, sub, target):
    """One set again with his numbers, quickly: a PLD's tank set (pld.py) or an idle set (idle.py). Returns its upgrades ([] = nothing better), or None for a
    set wsdist judges (weapon skills, TP: the next Check now uses his numbers)."""
    import idle
    import pld
    job = checks.job_of(path)
    loaded = gs_loader.load(path)
    items = checks.Items()
    bags = checks.load_bags(character) or {}
    real = checks.load_augments(character)
    tg = {set_path: target} if target else {}
    if pld.takes(set_path, job):
        return pld_upgrades(loaded, job, sub, bags, items, targets=tg, only=set_path, real=real)
    if idle.is_idle(set_path):
        return [u for u in idle_upgrades(loaded, job, sub, bags, items, targets=tg, real=real) if u['set'] == set_path]
    import job_sets
    if job_sets.takes(set_path, job):
        return job_upgrades(loaded, job, sub, bags, items, targets=tg, only=set_path, real=real)
    return None


def fight_check(character, path, sub='WAR', buffs=None, folder=None, progress=None, most=6):
    """The Doctor against his recorded fights (real_fights.gaps) for one GearSwap file: (lines, how far off wsdist is on average or None).
    Where wsdist knows the monster and the file has a set for the weapon skill, its expected average is worked out with that set."""
    import real_fights
    import set_name
    folder = folder or GS_DATA
    job = checks.job_of(path)
    found = real_fights.gaps(real_fights.read(character, folder), job, most)
    if not found:
        return ['No real fights recorded for this job yet. Turn on "Record my real damage" in Add features, fight, then come back.'], None
    sim = {}
    try:
        import wsdist_runner as W
        known_mobs, known_ws = set(W.enemies()), W.ws_list()
        loaded = gs_loader.load(path)
        items = checks.Items()
        bags = checks.load_bags(character) or {}
        owned_ids = set()
        for b, c in bags.items():
            if not b.startswith('_') and b in checks.EQUIP_BAGS:
                owned_ids |= set(c)
        index = W.gear_index()
        names = set_name.FileInfo(loaded, index)
        weapons = [(s['path'], s['gear']) for s in loaded.sets if s['path'].startswith('sets.weapons')]
        by_ws = {}
        for s in loaded.sets:
            w = ws_of(s['path'], known_ws)
            if w and (w not in by_ws or s['path'].count('.') < by_ws[w]['path'].count('.')):
                by_ws[w] = s
        for g in found:
            if g['mob'] not in known_mobs:
                continue
            for w in g['ws']:
                s = by_ws.get(w['name'])
                if not s:
                    continue
                if progress:
                    progress(f"wsdist: {w['name']} on {g['mob']}")
                try:
                    gear = with_weapons(s['gear'], {'main': w['weapon']} if w['weapon'] else None)
                    plan = plan_set(names, s['path'], gear, job, sub, owned_ids, items, index, buffs, w['name'], weapons,
                                    melee=melee_context(loaded, job, sub, weapons))
                    if plan['error'] or 'main' not in plan['cur']:
                        continue
                    sim[(g['mob'], w['name'])] = W.set_damage(job, sub, w['name'], plan['cur'], tp=max(1000, int(w['tp']) or 1000), enemy_name=g['mob'], buffs=plan['spec'])
                except Exception:
                    continue
    except Exception:
        pass
    lines, off = real_fights.gap_lines(found, sim)
    unknown = [g['mob'] for g in found if g['ws'] and not any((g['mob'], w['name']) in sim for w in g['ws'])]
    if unknown:
        lines.append(f"No expected damage for: {', '.join(unknown[:4])} (wsdist doesn't know the monster, or the file has no set for the weapon skill).")
    return lines, off


DT_LEVELS = (0, 30, 40, 50)


def dt_choices(job, sub, what, owned, cur, tp=1000, enemy='Apex Toad', metric='time', spec=None, wsd=None, levels=DT_LEVELS, progress=None):
    """Damage and survival in one answer (PLAN.md E4, 2026-11-14): the best set from his gear at each level of damage taken, so he picks the trade.
    what: a weapon skill name or 'tp'. Returns [{'dt': level asked, 'value' (damage, or what the TP metric measures), 'best': {wsdist slot: entry},
    'has': (physical, magic) "% less" the set really has, 'met': it reaches the level, 'loss': % worse than the free set (0 for the first)}]."""
    import wsdist_runner as W
    out = []
    lower_better = what == 'tp' and metric == 'time'
    for lv in levels:
        if progress:
            progress(f"wsdist: {'no limit' if not lv else f'{lv} % damage taken'}")
        req = (-float(lv), -float(lv)) if lv else None
        info = {}
        if what == 'tp':
            best, val, now = W.best_tp_set(job, sub, owned, cur, ws_tp=tp, enemy_name=enemy, metric=metric, req=req, info=info, buffs=spec, ws_damage=wsd,
                                           keep_dt=False)
        else:
            best, val, now = W.best_ws_set(job, sub, what, owned, cur, tp=tp, enemy_name=enemy, req=req, info=info, buffs=spec)
        has = info.get('best') or (0, 0)
        has = (round(-has[0]), round(-has[1]))
        out.append({'dt': lv, 'value': val, 'now': now, 'best': best, 'has': has, 'met': not lv or (has[0] >= lv - 0.5 and has[1] >= lv - 0.5),
                    'dt_now': info.get('now')})
    free = out[0]['value'] if out else 0
    for r in out:
        if not free:
            r['loss'] = 0.0
        elif lower_better:
            r['loss'] = round((r['value'] - free) / free * 100, 1)
        else:
            r['loss'] = round((free - r['value']) / free * 100, 1)
    return out


def dt_choice_words(r, what, metric='time'):
    """One plain line for a choice: '40 % damage taken: 31,200 damage (4.1 % less)'."""
    if what == 'tp':
        num = f"{r['value']:.2f} s to a weapon skill" if metric == 'time' else f"{r['value']:,.0f}"
        worse = 'slower' if metric == 'time' else 'less'
    else:
        num, worse = f"{r['value']:,.0f} damage", 'less'
    head = 'No limit' if not r['dt'] else f"{r['dt']} % damage taken"
    tail = '' if not r['dt'] else (f" ({r['loss']:.1f} % {worse})" if r['loss'] > 0.05 else ' (costs nothing)')
    short = '' if r['met'] else f" - your gear only reaches {r['has'][0]} % / {r['has'][1]} %"
    p, m = r['has']
    if p >= 0 and m >= 0:
        has = f"the set has {p} % physical / {m} % magic"
    elif p == m:                                   # (no limit: damage taken + gear such as Ratri's can be in the set, 2026-12-18)
        has = f"you take {-p} % more damage in this set"
    else:
        has = 'you take ' + ' / '.join(f'{v} % less {k}' if v >= 0 else f'{-v} % more {k}' for v, k in ((p, 'physical'), (m, 'magic'))) \
            + ' damage in this set'
    return f"{head}: {num}{tail}; {has}{short}"


def is_tp_set(path):
    """A TP (engaged / melee) set: sets.engaged..., or sets.TP... as some files name them."""
    import fixer
    parts = fixer._path_parts(path)
    return len(parts) >= 2 and parts[1].lower() in ('engaged', 'tp')


def tp_order(rows, names):
    """The TP sets in the order to check them: first the plainest set of each weapon, then each weapon with each mode (Acc, Mid,
    damage taken, Aftermath, Haste), then the rest, fewest modes first. rows: [set]. Returns (the order, how many of them are the
    first two: the ones that cover every weapon and mode)."""
    plain = sorted(rows, key=lambda s: (len(names.read(s['path'])['modes']), s['path'].count('.'), len(s['path'])))
    first, seen = [], set()
    for s in plain:
        r = names.read(s['path'])
        if names.label(r) not in seen:
            seen.add(names.label(r))
            first.append(s)
    second = []
    for s in plain:
        r = names.read(s['path'])
        for mode in r['modes']:
            if (names.label(r), mode) not in seen:
                seen.add((names.label(r), mode))
                if s not in first and s not in second:
                    second.append(s)
    return first + second + [s for s in plain if s not in first and s not in second], len(first) + len(second)


def tp_upgrades(loaded, job, sub, owned_ids, items, index, progress=None, ws_tp=1000, enemy='Apex Toad', metric='time',
                limit=None, targets=None, buffs=None, seconds=300, stats=None):
    """[{set, ws: 'TP: <set>', kind: 'tp', now, best, gain, unit, changes, notes}] for TP sets with a better owned set
    (his question 2026-10-30: "it seems to do for weaponskills, but does not do anything for calculating TP").
    One set per weapon and mode first (tp_order), then more up to 40 sets, or `limit` sets; about `seconds` of wsdist at most (it runs
    without numba here); sets with the same gear and conditions cost nothing. stats (a dict) gets 'total', 'checked', 'not_checked'
    {why: n}, 'stopped' (out of time), 'judged'."""
    import set_name
    import rema
    import wsdist_runner as W
    weapons, main_ws = tp_weapons(loaded, job, owned_ids, items)
    names = set_name.FileInfo(loaded, index)
    melee = melee_context(loaded, job, sub, weapons)
    if melee:                                   # (every off hand the file names: a Bard's dual wield sets prefer one of them)
        names.gsd_subs = {set_name.norm(g['name']) for s in loaded.sets for g in [_gear_slot(s['gear'], ('sub',))] if g}
    import pup
    # (a PUP's sets for the automaton aren't about the master's speed: pet_upgrades)
    import pld
    # (a COR's engaged.Ranged is worn while shooting, not swinging: Gear Optimization judges it for damage taken)
    tps = sorted((s for s in loaded.sets if is_tp_set(s['path']) and not pup.is_pet_set(s['path'], job) and not pld.takes(s['path'], job)
                  and not (job in ('COR', 'RNG') and s['path'].split('.')[:3] == ['sets', 'engaged', 'Ranged'])),
                 key=lambda s: (s['path'].count('.'), len(s['path'])))
    stats = stats if stats is not None else {}
    stats.update(total=len(tps), checked=0, same=0, not_checked={}, stopped=False)
    out = []
    wanted = [s for s in tps if (targets or {}).get(s['path'])]       # (sets he gave damage taken for: always checked)
    # what can't be checked at all: said once for each reason, and it doesn't use up the limit
    rows, cant = [], {}
    for s in tps:
        r = names.read(s['path'])
        target = (targets or {}).get(s['path'])
        if r['reraise'] and not target:
            cant.setdefault('it\'s for Reraise, not for speed', []).append(s)
            continue
        _g, _why, err = _tp_weapon(r, with_weapons(s['gear'], target), job, sub, owned_ids, items, index, names, weapons)
        if err:
            cant.setdefault(err, []).append(s)
        else:
            rows.append(s)
    for why, group in cant.items():
        stats['not_checked'][why] = len(group)
        out.append({'set': group[0]['path'], 'ws': 'TP: ' + group[0]['path'][len('sets.'):], 'kind': 'tp',
                    'error': f"{why}: {len(group)} TP set{'s' if len(group) != 1 else ''} not checked"})
    order, cover = tp_order(rows, names)
    limit = max(cover, 40) if limit is None else limit
    todo = order[:limit] + [s for s in wanted if s not in order[:limit] and s in rows]
    worth, done = {}, {}
    started = time.time()
    for s in todo:
        if s not in wanted and time.time() - started > seconds:
            stats['stopped'] = True
            break
        label = 'TP: ' + s['path'][len('sets.'):]
        if progress:
            progress(f'wsdist: {label}')
        try:
            plan = plan_set(names, s['path'], with_weapons(s['gear'], (targets or {}).get(s['path'])), job, sub, owned_ids, items, index,
                            buffs, None, weapons, main_ws, melee=melee)
            if plan['error']:
                out.append({'set': s['path'], 'ws': label, 'kind': 'tp', 'error': plan['error']})
                continue
            owned, cur, notes, spec = plan['owned'], plan['cur'], plan['notes'], plan['spec']
            if 'main' not in cur:
                out.append({'set': s['path'], 'ws': label, 'kind': 'tp', 'error': 'no weapon in this set or a weapon set to test it with'})
                continue
            req = W.dt_requirement((targets or {}).get(s['path']))
            key = (tuple(sorted((k, e['Name2']) for k, e in cur.items() if e)), req, spec.get('aftermath'), spec.get('set_haste'),
                   bool(spec.get('keep_accuracy')), W.dt_named(s['path']))
            if key in done:                                            # (the same gear for the same conditions: the same answer)
                best, val, now, info, kept = done[key]
                stats['same'] += 1
            else:
                info = {}
                wsd = (tp_ws_damage(loaded, job, sub, cur, owned_ids, items, index, ws_tp, enemy, spec, worth)
                       if metric == 'dps' or rema.family((cur.get('main') or {}).get('Name')) else None)   # (only "damage a second" uses it)
                best, val, now = W.best_tp_set(job, sub, owned, cur, ws_tp=ws_tp, enemy_name=enemy, metric=metric, req=req, info=info,
                                               buffs=spec, ws_damage=wsd, path=s['path'])
                kept = getattr(W.best_tp_set, 'kept_dt', (0, 0))
                done[key] = (best, val, now, info, kept)
            stats['checked'] += 1
            stats.setdefault('judged', []).append(_judged(s, plan, info))
            kp, km = info.get('asked') or kept
            if req:
                notes = notes + [f'damage taken as you asked (physical {kp:.0f}%, magic {km:.0f}%)']
            elif kp < 0 or km < 0:
                notes = notes + [f'damage taken kept as it is now (physical {kp:.0f}%, magic {km:.0f}%)']
        except Exception as e:
            out.append({'set': s['path'], 'ws': label, 'kind': 'tp', 'error': f'wsdist could not simulate it: {e}'})
            continue
        hn = hit_note(info, enemy)                                      # (#23: when accuracy still counts)
        out += _tp_entry(W, s, label, cur, best, val, now, notes + _am_notes(info) + dt_plus_note(info) + ([hn] if hn else []), items,
                         info.get('metric', metric), info, req)
    return out


def tp_weapons(loaded, job=None, owned_ids=None, items=None):
    """The weapons to test a file's TP sets with: its weapon sets (and sets that name a weapon), and the weapon skill
    the file uses most - for a TP set with no weapon at all (a COR's Savage Blade sets -> a sword, the strongest one
    owned, the same rule the weapon skill sets use).
    A Bard (2026-11-28): never the weapons of her idle, song, fast cast or ability sets (Daybreak, Carnwenhan + Genbu's Shield, a staff);
    the owned weapons of the file's weapon state (state.WeaponSet) come after its melee sets; with a Savage Blade set, Naegling / Kaja
    Sword first, and Savage Blade is the file's weapon skill."""
    import rema
    import wsdist_runner as W
    job = (job or checks.job_of(getattr(loaded, 'path', '') or '') or '').upper()
    weapons = _Sources((s['path'], s['gear']) for s in loaded.sets if s['path'].startswith('sets.weapons'))
    known = W.ws_list()
    weapons.state = state_weapons(loaded)
    links = []                  # (#2: the weapons of the file's weapon skill sets, for a dual wield TP set that names none - _dw_sources)
    for s0 in loaded.sets:
        w0 = ws_of(s0['path'], known)
        lw = w0 and rema.ws_weapon(w0)
        if lw and all(lw != x[1] for x in links):
            links.append((w0, lw, bool(rema.needs_weapon(w0))))
    links.sort(key=lambda x: not x[2])      # (a weapon skill only its weapon does - Mythic, Empyrean, Relic... - before an Aeonic's)
    weapons.links = links
    if job in SONG_WEAPON_JOBS:
        weapons += [(s['path'], s['gear']) for s in loaded.sets if not s['path'].startswith('sets.weapons') and _gear_slot(s['gear'], ('main',))
                    and not NOT_MELEE.match(s['path'])]
        if owned_ids is not None and items is not None:
            weapons += [(f'state.WeaponSet ({n})', {'main': {'name': n, 'augments': [], 'bag': None}}) for n in state_weapons(loaded)
                        if _owns(n, owned_ids, items)]
        if melee_bard(loaded, job):
            only = W.WS_LEARNED['Savage Blade'][1]
            weapons.sort(key=lambda w: (_gear_slot(w[1], ('main',)) or {}).get('name') not in only)
            return weapons, 'Savage Blade'
    else:
        weapons += [(s['path'], s['gear']) for s in loaded.sets if not s['path'].startswith('sets.weapons') and 'main' in s['gear']]
    kinds = {}
    for s0 in loaded.sets:
        w0 = ws_of(s0['path'], known)
        if w0 and W.ws_skill(w0) not in ('Archery', 'Marksmanship'):
            kinds.setdefault(W.ws_skill(w0), w0)
            kinds[W.ws_skill(w0) + '#n'] = kinds.get(W.ws_skill(w0) + '#n', 0) + 1
    main_ws = None
    best_n = 0
    for k, v in kinds.items():
        if k.endswith('#n') and v > best_n:
            best_n, main_ws = v, kinds[k[:-2]]
    return weapons, main_ws


def am_missing(loaded, job, sub, owned_ids, items, index, prefer=None):
    """The Aftermath sets this file could have for the Ultimate Weapons he owns: ({'path', 'base', 'weapon', 'family'} to make, the weapons that
    have one). A weapon with its own sets gets <its set>.AM3 (.AM for a Relic), as his DRK file names them; a file with no weapon sets gets one
    sets.engaged.AM3 (sets.TP.AM3 if it calls them that), for his strongest. Aeonic: nothing wsdist can count. A set is only made beside one that exists, so the file's rules still work."""
    import rema
    import set_name
    names = set_name.FileInfo(loaded, index)
    paths = [s['path'] for s in loaded.sets if is_tp_set(s['path'])]
    bases = {}
    for p in sorted(paths, key=lambda x: (x.count('.'), len(x))):
        r = names.read(p)
        if r['weapon'] and not r['modes'] and not r['form']:
            bases.setdefault(r['weapon'], p)
    ultimate = [e for e in _best_owned(tuple(set(set_name.KINDS.values())), job, owned_ids, items, index, names)
                if rema.family(e['Name']) not in (None, 'Aeonic')]
    # the one his file uses comes first: named in a set's main hand, then with a weapon skill set (his BLU: Tizona, though Almace hits harder on paper)
    ws_paths = ' '.join(s['path'] for s in loaded.sets if '.WS' in s['path'] or 'WS[' in s['path'])
    in_hand = [g['name'].lower() for s in loaded.sets for k, g in s['gear'].items() if k.lower() == 'main']
    ultimate.sort(key=lambda e: (e['Name'].lower() != (prefer or '').lower(), -in_hand.count(e['Name'].lower()),
                                 (rema.linked_ws(e['Name']) or '') not in ws_paths))
    plain = any(names.read(p)['am'] is not None and not names.label(names.read(p)) for p in paths)
    # the set the rest are like: sets.engaged, or sets.TP.Standard in a file with its own modes
    usual = [p for p in paths if not names.label(names.read(p)) and not any(m in names.read(p)['modes'] for m in ('Acc', 'Mid', 'DT', 'Haste', 'AM'))
             and not names.read(p)['reraise']]
    usual.sort(key=lambda p: (p.count('.'), not re.search(r'standard|normal|melee', p, re.I), len(p)))
    out, have, one = [], [], False
    for e in ultimate:
        w, fam = e['Name'], rema.family(e['Name'])
        token = 'AM' if fam == 'Relic' else 'AM3'
        if w in names.with_am:
            have.append(w)
        elif w in bases:
            out.append({'path': f'{bases[w]}.{token}', 'base': bases[w], 'weapon': w, 'family': fam})
        elif w in names.named:
            continue                                                  # (its sets all have modes in their names: his to name)
        elif plain:
            have.append(w)
        elif usual and not one:
            one = True
            import fixer
            out.append({'path': f'sets.{fixer._path_parts(usual[0])[1]}.{token}', 'base': usual[0], 'weapon': w, 'family': fam})
    return out, have


def am_build(loaded, m, job, sub, owned_ids, items, index, buffs=None, ws_tp=1000, enemy='Apex Toad', metric='time'):
    """One missing Aftermath set (am_missing) from his gear: m plus 'gear' {slot: item}, 'now', 'best', 'unit', 'notes'. What wsdist doesn't know stays."""
    import gs_loader as G
    import set_name
    import wsdist_runner as W
    names = set_name.FileInfo(loaded, index)
    base = next(s['gear'] for s in loaded.sets if s['path'] == m['base'])
    weapons, main_ws = tp_weapons(loaded, job, owned_ids, items)
    # (#2: the main hand is the weapon this set is for, not one the set names: a dual wield job gets an off hand too, unless the set names one)
    plan = plan_set(names, m['path'], with_weapons(base, {'main': m['weapon']}), job, sub, owned_ids, items, index,
                    dict(buffs or {}, aftermath='auto'), None, weapons, main_ws, melee=melee_context(loaded, job, sub, weapons),
                    weapon_given=not any(k.lower() == 'sub' for k in base))
    if plan['error']:
        raise ValueError(plan['error'])
    info = {}
    wsd = tp_ws_damage(loaded, job, sub, plan['cur'], owned_ids, items, index, ws_tp, enemy, plan['spec'], {})
    best, val, now = W.best_tp_set(job, sub, plan['owned'], plan['cur'], ws_tp=ws_tp, enemy_name=enemy, metric=metric, info=info,
                                   buffs=plan['spec'], ws_damage=wsd, path=m['path'])
    gear = {}
    for key, g in base.items():                                       # (what wsdist doesn't know: as in the set it's made from)
        slot = G.SLOTS.get(key.lower())
        if slot and slot not in ('main', 'sub', 'range') and W.SLOT_MAP.get(slot) not in plan['cur']:
            gear[slot] = g['name']
    for slot, e in best.items():
        gs = W.GS_SLOT.get(slot)
        if gs and gs not in ('main', 'sub', 'range') and e and e.get('Name') != 'Empty':
            gear[gs] = gs_item(e, items)
    notes = [n.replace('(the set itself has it', "(the weapon this set is for") for n in plan['notes']]
    notes = notes + _rank_notes(W, [e for slot, e in best.items() if W.GS_SLOT.get(slot) in gear], notes)
    return dict(m, gear=gear, now=now, best=val, unit=info.get('metric', metric), notes=notes + _am_notes(info) + dt_plus_note(info))


def plan_tp(job, sub, gear, weapons, main_ws, owned_ids, items, index, file_range=False, keep_range=None, off=None):
    """wsdist_runner.plan_ws for a TP set: any weapon from the weapon sets, else the file's main weapon skill's. off: the off hands for a
    set that names none (plan_ws; a dual wield TP set - _dw_sources)."""
    import wsdist_runner as W
    owned, cur, notes, _ = W.plan_ws(job, sub, None, gear, weapons, owned_ids, items, index, file_range=file_range, keep_range=keep_range,
                                     off=off)
    if 'main' not in cur and main_ws:
        owned, cur, notes, _ = W.plan_ws(job, sub, main_ws, gear, weapons, owned_ids, items, index, file_range=file_range,
                                         keep_range=keep_range, off=off)
    return owned, cur, notes


def _am_notes(info):
    """The Aftermath it was judged with, and the time to a weapon skill when it was judged by damage."""
    out = [info['aftermath']] if info.get('aftermath') else []
    if info.get('abilities'):
        out.append(info['abilities'])
    if info.get('accuracy') is not None:
        out.append(f"accuracy kept at {info['accuracy']:.0f} or more")
    if info.get('time'):
        out.append(f"time to a weapon skill: {info['time'][0]:.1f} s -> {info['time'][1]:.1f} s")
    return out


def dt_plus_note(info):
    """The best set makes him take more damage than with no damage taken gear at all (S2, 2026-12-18: with no damage taken asked, gear
    such as Ratri's can win for its damage): said in plain words, with the pieces."""
    p, m = (info or {}).get('best') or (0, 0)
    if p < 0.5 and m < 0.5:                        # (nothing that shows as a whole %)
        return []
    if round(p) == round(m):
        more = f'{p:.0f} % more damage'
    else:
        more = 'more damage (' + ', '.join(x for x in (f'physical +{p:.0f} %' if p > 0 else '', f'magic +{m:.0f} %' if m > 0 else '') if x) + ')'
    who = (info or {}).get('dt_plus') or []
    return [f"you take {more} in this set" + (f" ({', '.join(who[:3])})" if who else '')]


def tp_checked_text(f):
    """For the app: 'TP sets: 30 of 91 checked...'; '' for a file without TP sets or an older report."""
    nukes = ''
    if f.get('magic_checked', 0) < f.get('magic_total', 0):
        nukes = f"Nuke sets: {f['magic_checked']} of {f['magic_total']} checked (stopped at the time limit; Build a set judges any of them)"
    if not f.get('tp_total'):
        return '.  '.join(x for x in (nukes, f.get('pld_coverage', ''), f.get('job_coverage', '')) if x)
    text = f"TP sets: {f.get('tp_checked', 0)} of {f['tp_total']} checked, one per weapon and mode first"
    if f.get('tp_stopped'):
        text += ' (stopped at the time limit)'
    if f.get('tp_not_checked'):
        text += '; not checked: ' + ', '.join(f'{n} ({why})' for why, n in f['tp_not_checked'].items())
    if f.get('pld_coverage'):
        text = f['pld_coverage'] + '.  ' + text
    if nukes:
        text = text + '.  ' + nukes
    if f.get('job_coverage'):
        text = text + '.  ' + f['job_coverage']
    return text


def _cover(W, changes, best, cur):
    """A piece that covers another slot (Onca Suit: no leg gear, his report 2026-12-03; a hooded cloak: no head): that slot goes empty, or
    GearSwap would try to wear both."""
    for e in (best or {}).values():
        for b in W.covers(e):
            gs = W.GS_SLOT.get(b)
            if gs and (cur.get(b) and cur[b].get('Name') not in (None, 'Empty') or gs in changes):
                changes[gs] = 'empty'
    return changes


def _rank_notes(W, picked, notes):
    """'judged at your rank' for the pieces a suggestion brings in that wsdist lists only at higher ranks (his Gazu Bracelets +1 at rank
    0), unless a note already names them (plan_ws: the set's own) - IN6, 2026-12-19."""
    w = W.rank_words([e for e in picked if e and e.get('Name2') in W.RANK_BUILT and not any(e['Name2'] in n for n in notes)])
    return [w] if w else []


def _no_double_written(W, changes, best, cur):
    """A slot the suggestion leaves Empty keeps what the set has there. When that is the ring / earring the suggestion puts in the other
    slot, and he can't wear two, that slot is written empty instead (TP1, 2026-12-19: the last check on a set, wsdist_runner._no_double,
    may pick nothing for one side)."""
    for p1, p2 in (('ear1', 'ear2'), ('ring1', 'ring2')):
        def worn(p):
            if p in changes:
                return None if changes[p] == 'empty' else W._name(best.get(W.SLOT_MAP[p]))
            return (cur.get(W.SLOT_MAP[p]) or {}).get('Name')
        a = worn(p1)
        if a and a != 'Empty' and a == worn(p2) and not W.two_ok(a):
            for p in (p1, p2):
                if p not in changes and W._name(best.get(W.SLOT_MAP[p])) == 'Empty':
                    changes[p] = 'empty'
    return changes


def _tp_entry(W, s, label, cur, best, val, now, notes, items, metric, info, req):
    """The upgrade entry for one TP set ([] when nothing better was found)."""
    out = []
    changes = {}
    for slot, gs in W.GS_SLOT.items():
        if slot in ('main', 'sub', 'ranged'):
            continue
        a = cur.get(slot, {}).get('Name2') if cur.get(slot) else None
        b = best[slot]['Name2'] if best.get(slot) and best[slot]['Name'] != 'Empty' else None
        if b and a != b:
            changes[gs] = gs_item(best[slot], items)
    for p1, p2 in (('ear1', 'ear2'), ('ring1', 'ring2')):
        w1, w2 = W.SLOT_MAP[p1], W.SLOT_MAP[p2]
        cp_ = [cur.get(w1, {}).get('Name') if cur.get(w1) else None, cur.get(w2, {}).get('Name') if cur.get(w2) else None]
        bp_ = [best[w1]['Name'] if best[w1]['Name'] != 'Empty' else None, best[w2]['Name'] if best[w2]['Name'] != 'Empty' else None]
        if _pairs_same(cp_, bp_):
            changes.pop(p1, None)
            changes.pop(p2, None)
    _no_double_written(W, changes, best, cur)
    _cover(W, changes, best, cur)
    notes = notes + _rank_notes(W, [best[sl] for sl in best if W.GS_SLOT.get(sl) in changes], notes)
    if metric == 'time':
        gain = (now - val) / now * 100 if now else 0          # faster to the weapon skill
        unit = 's'
    else:
        gain = (val - now) / now * 100 if now else 0
        unit = 'dps' if metric == 'dps' else ''
    dtf = _dt_fields(info, req)
    dt_fix = bool(req) and not dtf.get('dt_was_met') and changes
    if changes and (gain >= 1 or dt_fix):
        out.append(dict({'set': s['path'], 'ws': label, 'kind': 'tp', 'now': round(now, 2 if unit == 's' else 0),
                         'best': round(val, 2 if unit == 's' else 0), 'gain': round(gain, 1), 'unit': unit, 'changes': changes,
                         'notes': notes + ([meva_note(dtf)] if dtf.get('meva_asked') else []), 'dt_fix': bool(dt_fix)}, **dtf))
    return out


_EMPTY_SET = re.compile(r'^\s*(sets\.engaged[\w.\[\]\'"]*)\s*=\s*\{\s*\}', re.M)
_EMPTY_COMBINE = re.compile(r'^\s*(sets\.engaged[\w.\[\]\'"]*)\s*=\s*set_combine\(\s*(sets\.engaged[\w.\[\]\'"]*)\s*,\s*\{\s*\}\s*\)', re.M)


def empty_engaged(loaded):
    """The engaged sets the file writes empty: sets.engaged.DW.MaxHaste = {}, and one made from it with nothing added (set_combine(that, {})).
    GearSwap puts on nothing for them, so the melee gear is whatever was on last (gs_loader leaves empty tables out of its list)."""
    text = re.sub(r'--\[\[.*?\]\]|--[^\n]*', '', _source(loaded), flags=re.S)
    has_gear = {s['path'] for s in loaded.sets if s['gear']}
    empty = [m.group(1) for m in _EMPTY_SET.finditer(text)]
    for m in _EMPTY_COMBINE.finditer(text):
        if m.group(2) in empty and m.group(1) not in empty:
            empty.append(m.group(1))
    return [p for p in empty if p not in has_gear]


_HASTE_GROUPS = ('MaxHaste', 'MaxHastePlus', 'HighHaste', 'MidHaste', 'LowHaste')


def _code(loaded):
    """The file's source without its comments."""
    return re.sub(r'--\[\[.*?\]\]|--[^\n]*', '', _source(loaded), flags=re.S)


def gearinfo_off(loaded):
    """A file whose dual wield sets only go on through the GearInfo addon and that never loads it (a Bard's file, 2026-11-28): DW = true is set
    only by its gearinfo() command handler, the haste groups are picked only 'if DW == true', and send_command('lua l gearinfo') is commented
    out. Then DW stays false, CombatForm never becomes DW and no MaxHaste / HighHaste group is picked."""
    code = _code(loaded)
    return bool(re.search(r'\bDW\s*==\s*true', code) and re.search(r'function\s+gearinfo\b', code)) \
        and not re.search(r'lua\s+l(?:oad)?\s+gearinfo', code, re.I)


def melee_mode(loaded):
    """The file has its own Melee mode (state.MeleeMode): customize_melee_set lays sets.engaged.Melee over the engaged set."""
    return bool(re.search(r'state\.MeleeMode\s*=', _code(loaded)))


def melee_warnings(loaded, job, weapons=(), sub=None):
    """A Bard file with melee sets (engaged sets or a Savage Blade set): what costs her TP while she fights, engaged sets left empty,
    and dual wield sets the sub job can't use. [{'title', 'detail', 'sets'} (+ 'picked' for an empty set the file's code selects)].
    Changing main or sub sets TP to 0 (BG Wiki, Tactical Points); one instrument for another keeps it, but range="empty" loses it."""
    if (job or '').upper() not in SONG_WEAPON_JOBS:
        return []
    melee_sets = [s for s in loaded.sets if is_tp_set(s['path']) and s['gear']]
    if not (melee_sets or melee_bard(loaded, job)):
        return []
    out = []
    pair = next(((_gear_slot(g, ('main',)), _gear_slot(g, ('sub',))) for _w, g in weapons if _gear_slot(g, ('main',))), (None, None))
    held = tuple((x or {}).get('name', '').lower() for x in pair)
    swaps = []
    for s in loaded.sets:
        if not NOT_MELEE.match(s['path']):
            continue
        m, sb = _gear_slot(s['gear'], ('main',)), _gear_slot(s['gear'], ('sub',))
        if (m and m['name'].lower() != held[0]) or (sb and sb['name'].lower() != held[1]):
            swaps.append(s['path'])
    if swaps:
        lock = re.search(r'disable\s*\(\s*[\'"]main', _source(loaded))
        how = ("turn on the file's own weapon lock (or melee mode) before you fight - it starts off; it locks main and sub only, so "
               "instruments still swap" if lock else
               "lock main and sub while you fight (Add features: Weapon lock, main and sub only), or take main / sub out of these sets")
        out.append({'title': f'{len(swaps)} song / fast cast / idle sets change your weapons',
                    'detail': f"Changing main or sub sets your TP to 0, so as a melee Bard each of these costs all your TP: "
                              f"{', '.join(swaps[:5])}{' ...' if len(swaps) > 5 else ''}. To keep it, {how}. Swapping one instrument for "
                              f"another keeps TP; never range=\"empty\".", 'sets': swaps})
    empties = [s['path'] for s in loaded.sets
               if any(k.lower() in ('range', 'ranged') and g.get('name', '').lower() == 'empty' for k, g in s['gear'].items())]
    if empties:
        out.append({'title': f'{len(empties)} set(s) take your instrument off (range="empty")',
                    'detail': f"Taking the instrument off costs all your TP: {', '.join(empties[:5])}. Leave the range slot out of the set instead.",
                    'sets': empties})
    text = _source(loaded)
    no_gi, mm = gearinfo_off(loaded), melee_mode(loaded)
    for p in empty_engaged(loaded):
        key = re.split(r'[.\[\]\'"]+', p.rstrip('.]\'"'))[-1]
        # (picked: the file's own code names that key - classes.CustomMeleeGroups:append('MaxHaste') at capped magic haste on /NIN)
        picked = bool(key) and re.search(r'[\'"]' + re.escape(key) + r'[\'"]', text) is not None
        # (only with GearInfo, which the file doesn't load: never picked now - a note, not a problem)
        unused = picked and no_gi and (re.search(r'\bDW\b', p) is not None or key in _HASTE_GROUPS)
        if unused:
            picked = False
        out.append({'title': f'{p[len("sets."):]} is empty', 'picked': picked,
                    'detail': (f"{p} = {{}} and your file picks it ('{key}'): then GearSwap puts on no TP gear, so you fight in whatever "
                               f"was on last (song gear). Fill it, or make it the same as the set next to it." if picked else
                               f"{p} = {{}}: your file only picks it when GearInfo is loaded, and it isn't, so it never goes on now. Fill it "
                               f"(or make it the same as the set next to it) before you load GearInfo." if unused else
                               f"{p} = {{}}: it adds nothing when it goes on (a placeholder)."),
                    'sets': [p]})
    dw_sets = [s['path'] for s in melee_sets if re.search(r'\bDW\b', s['path'])]
    if dw_sets and no_gi:
        # (#47: 'lua l gearinfo' commented out, DW = false: the DW sets are judged, but GearSwap never wears them)
        out.append({'title': f"GearInfo isn't loaded: {len(dw_sets)} DW set(s) never go on",
                    'detail': "Your file only uses its DW sets (and their MaxHaste / HighHaste groups) when the GearInfo addon says how much "
                              "Dual Wield you need, but send_command('lua l gearinfo') is commented out, so DW stays false and GearSwap never "
                              "wears them, even on /NIN. " + ("In Melee mode that's fine: it picks sets.engaged.Melee by sub job. " if mm else "")
                              + "To use them, take the -- off that line (load GearInfo)" + (", or fight in Melee mode." if mm else "."),
                    'sets': dw_sets, 'gearinfo': True})
    if dw_sets and sub and (sub or '').upper() not in DW_SUB:
        out.append({'title': f'{len(dw_sets)} dual wield set(s) not checked on /{sub.upper()}',
                    'detail': f"{job}/{sub.upper()} can't dual wield, so the DW sets and the off hand weren't judged, and weapon skills are "
                              f"judged with no off hand weapon. A melee Bard dual wields on /NIN: set {job}'s sub job to NIN in Settings.",
                    'sets': dw_sets})
    return out


_SET_ASSIGN = re.compile(r'^[ \t]*(sets\.[\w.\[\]\'" ]*?)\s*=(?!=)', re.M)
_GEAR_FUNC = re.compile(r'^function\s+(?:init_gear_sets|get_sets)\s*\(', re.M)


def twice_written(loaded):
    """[(set, times)] for sets the file's gear function writes more than once: only the last one counts in game (a Bard's file wrote
    sets.midcast.Etude six times; the last used Daurdabla)."""
    code = _code(loaded)
    counts = {}
    for m in _GEAR_FUNC.finditer(code):               # (Mote: get_sets() only includes; the sets are in init_gear_sets())
        end = re.search(r'^function\s', code[m.end():], re.M)
        body = code[m.end():m.end() + end.start()] if end else code[m.end():]
        for a in _SET_ASSIGN.finditer(body):
            p = re.sub(r'\s+', '', a.group(1)).replace("'", '"')
            counts[p] = counts.get(p, 0) + 1
    return [(p, n) for p, n in counts.items() if n > 1]


# the song set notes (job_sets.bard_notes) about the instrument: shown even when the set has no gear upgrade
_SONG_NOTE = ('would make this song stronger or longer than', 'gives no extra song', 'no instrument named')


def song_warnings(loaded, job, judged=()):
    """A Bard file: what its song sets' notes say about the instrument (2026-11-28, #48: 'your Gjallarhorn would make this song stronger or
    longer than Daurdabla' on Etude was worked out but dropped, as Etude had no gear upgrade), and sets written more than once.
    The same shape as melee_warnings."""
    if (job or '').upper() not in SONG_WEAPON_JOBS:
        return []
    out = []
    twice = twice_written(loaded)
    if twice:
        out.append({'title': f'{len(twice)} set(s) are written more than once',
                    'detail': 'Only the last one counts in game, so the others do nothing: '
                              + ', '.join(f'{p} ({n} times)' for p, n in twice[:6]) + (' ...' if len(twice) > 6 else '')
                              + '. Keep the one you want and delete the rest.', 'sets': [p for p, _n in twice]})
    lines = [(j['set'], n) for j in judged or () for n in j.get('notes') or () if any(w in n for w in _SONG_NOTE)]
    if lines:
        sets = list(dict.fromkeys(p for p, _n in lines))
        out.append({'title': f'{len(sets)} song set(s) could use another instrument',
                    'detail': ' '.join(f'{p}: {n}.' for p, n in lines[:5]) + (' ...' if len(lines) > 5 else ''), 'sets': sets})
    return out


def checkup(character, files=None, wsdist=True, progress=None, sub='WAR', tp=1500, enemy='Apex Toad', tp_sets=True,
            ws_tp=1000, tp_metric='time', targets=None, buffs='none', buffs_custom=None, aftermath='auto'):
    """(sub: one sub job for every file, or {job: sub}; tp / enemy: what wsdist simulates against; targets: {file name:
    {set path: {'dt', 'pdt', 'mdt'}}} - the damage taken he set for those sets; buffs: 'none' / 'solo' / 'party' /
    'custom' with his own in buffs_custom - what's up while the sets are judged, saved in the report; aftermath: 'auto' =
    what each Ultimate Weapon is kept at (rema.py), or a level)"""
    """The whole check-up; saves and returns the report."""
    import wsdist_runner as W
    spec = W.buff_spec(buffs, buffs_custom, aftermath, who=character)       # (his own party presets: his other characters' Songs + ...)
    items = checks.Items()
    bags = checks.load_bags(character)
    import real as real_results
    real_results.ENEMY = enemy                      # (what a spell does is worked out against the monster he picked)
    real = checks.load_augments(character)          # (augments on his gear, as Steward saved them: the item-text judges use them)
    report = {'character': character, 'time': int(time.time()), 'bags_time': bags.get('_time') if bags else None,
              'bags_from': bags.get('_source') if bags else None,
              'tp': tp, 'enemy': enemy, 'tp_sets': tp_sets, 'ws_tp': ws_tp, 'tp_metric': tp_metric, 'buffs': buffs,
              'buffs_text': W.buff_text(buffs, spec), 'buffs_spec': spec, 'aftermath': aftermath,
              'aftermath_text': W.AM_TEXT.get(aftermath, ''), 'files': []}
    import gsd_enemies
    report['enemy_meva'] = list(gsd_enemies.meva(enemy))          # (#9: the monster's Magic Evasion used, and where it comes from)
    owned_ids = set()
    if bags:
        for b, c in bags.items():
            if not b.startswith('_') and b in checks.EQUIP_BAGS:
                owned_ids |= set(c)
    index = None
    if wsdist and bags:
        if progress:
            progress('loading wsdist')
        index = W.gear_index()
    for path in files or files_for(character):
        if progress:
            progress('reading ' + os.path.basename(path))
        loaded = gs_loader.load(path)
        job = checks.job_of(path)
        entry = {'file': os.path.basename(path), 'path': path, 'job': job, 'sets': len(loaded.sets),
                 'problems': checks.check(loaded, items, bags, job), 'upgrades': [],
                 'sha': __import__('fixer').file_sha(path)}          # (what the file was when read: Apply refuses to write over a later change)
        why = checks.file_name_problem(path, character)
        if why:                                   # (Gearswap Lab's file-name check, 2026-12-22: MyBard_PUPrrrrrrrrr.lua)
            entry['problems'].insert(0, {'kind': 'filename', 'item': os.path.basename(path), 'slot': '', 'sets': [], 'fix': None,
                                         'detail': why})
        import job_rules
        if job == 'PLD' and not loaded.error:            # (the guide's HP order: GearSwap puts the highest priority on first)
            import pld
            try:
                order = pld.hp_order(loaded, open(path, encoding='utf-8', errors='replace').read())
            except Exception:
                order = {}
            if order:
                entry['hp_order'] = order
        if not loaded.error:                  # (a set GearSwap never uses: its name isn't the real spell / ability / weapon skill - his "SavageBlade")
            import job_guides
            try:
                for old, new, wrong, real_ in job_guides.name_fixes(loaded):
                    entry['problems'].append({'kind': 'setname', 'item': wrong, 'slot': '', 'sets': [old], 'fix': real_,
                                              'edit': job_guides.rename_edits([(old, new, wrong, real_)])[0],
                                              'detail': f'is not a real name, so GearSwap never uses this set. Rename: {new[5:]}'})
            except Exception:
                pass
        try:                                  # (a wrong set or lock an older version saved with a feature, 2026-12-29)
            import features
            for x in features.saved_faults(open(path, encoding='utf-8', errors='replace').read(), [s['path'] for s in loaded.sets]):
                entry['problems'].append(dict(x, kind='feature', slot='', sets=[]))
        except Exception:
            pass
        if not loaded.error:
            # (his GEO files 2026-12-24: a handbell set whose ammo takes the bell off - fix ammo="empty"; and GSD-library modes with no set
            # behind them - IdleMode DT, HybridMode DT, a pet job's sets.idle.<mode>.Pet - so pressing the mode, or Auto, changes nothing)
            try:
                import mode_checks         # (inside the try too: if this module ever fails to load, the rest of the check-up still runs)
                entry['problems'] += mode_checks.bell_problems(loaded, path)
                entry['problems'] += mode_checks.problems(path, loaded, job)
            except Exception:
                pass
        try:                                  # (a Rune Fencer's sets, 2026-12-31: run_checks.py, from the RUN guides)
            import run_checks
            entry['problems'] += run_checks.problems(loaded, job, items, bags=bags)
        except Exception:
            pass
        try:                                  # (his DRK file 2026-12-26: Lehko's Ring in both ring slots of 37 sets, one owned)
            import twice
            entry['problems'] += twice.problems(loaded, job, checks.plain(bags), items)
        except Exception:
            pass
        if job_rules.nuke_set_missing(loaded, job):
            entry['problems'].append({'kind': 'noset', 'item': 'sets.midcast["Elemental Magic"]', 'slot': '', 'sets': [], 'fix': None,
                                      'detail': "no nuke set: every nuke goes off in the Fast Cast gear put on to start the cast. "
                                                "Make one (INT, Magic Attack Bonus, Magic Accuracy): Build a set can fill it from your gear"})
        for p in job_rules.ammo_problems(loaded, items, job, owned_ids):
            inst = p.get('what') == 'instrument'
            entry['problems'].append({'kind': 'ammo', 'item': p['item'], 'slot': 'ammo', 'sets': p['sets'], 'fix': p['fix'], 'what': p.get('what', 'gun'),
                                      'detail': "Ammo takes your instrument off, so songs can't use it. Fix: no ammo in this set" if inst else
                                      f"Not a bullet: it takes your gun off. Put back: {p['fix'] or 'a bullet'}"})
        # (no sub saved for the job: a Bard is judged on /NIN, the melee Bard's sub job - her DW sets are checked)
        js = (sub.get(job, DEFAULT_SUB.get(job, 'WAR')) if isinstance(sub, dict) else sub) if job else sub
        if job in SONG_WEAPON_JOBS and not loaded.error:
            # a melee Bard: sets that cost her TP, engaged sets left empty, DW sets her sub job can't use (shown in 'melee'; an empty
            # engaged set the file's own code picks is a problem: she fights in whatever was on last)
            try:
                held = tp_weapons(loaded, job, owned_ids, items)[0]
            except Exception:                     # (wsdist missing: the warnings don't need its weapon skill list)
                held = []
            entry['melee'] = melee_warnings(loaded, job, held, js) + song_warnings(loaded, job)
            for w in entry['melee']:
                if w.get('picked'):
                    entry['problems'].append({'kind': 'broken', 'item': w['sets'][0], 'slot': '', 'sets': w['sets'], 'fix': None,
                                              'detail': w['detail']})
        if index is not None and job and not loaded.error:
            tg = (targets or {}).get(os.path.basename(path)) or {}
            ws_stats, tp_stats = {}, {}
            entry['upgrades'] = ws_upgrades(loaded, job, js, owned_ids, items, index, progress=progress, tp=tp, enemy=enemy,
                                            targets=tg, buffs=spec, stats=ws_stats)
            if tp_sets or any(is_tp_set(k) for k in tg):
                entry['upgrades'] += tp_upgrades(loaded, job, js, owned_ids, items, index, progress=progress, ws_tp=ws_tp,
                                                 enemy=enemy, metric=tp_metric, targets=tg, buffs=spec, stats=tp_stats)
                entry.update(tp_total=tp_stats['total'], tp_checked=tp_stats['checked'], tp_not_checked=tp_stats['not_checked'],
                             tp_stopped=tp_stats['stopped'])
            if job == 'BLU':                     # (#25: wsdist assumes its own endgame BLU spells until Steward saves his)
                import blu_traits
                if not blu_traits.spells_read():
                    entry['blu_note'] = blu_traits.NOT_READ_NOTE
            if job in ('BLM', 'SCH', 'BLU', 'RDM', 'GEO', 'DRK', 'NIN'):
                mstats = {}
                entry['upgrades'] += magic_upgrades(loaded, job, js, owned_ids, items, index, progress=progress, enemy=enemy, targets=tg,
                                                    buffs=spec, stats=mstats)
                entry['magic_judged'] = mstats.get('judged', [])
                entry.update(magic_total=mstats.get('total', 0), magic_checked=mstats.get('checked', 0))
            idle_stats = {}
            entry['upgrades'] += idle_upgrades(loaded, job, js, bags, items, targets=tg, stats=idle_stats, real=real)
            if job == 'PLD':
                pld_stats = {}
                if progress:
                    progress('the PLD guide: tank sets')
                entry['upgrades'] += pld_upgrades(loaded, job, js, bags, items, targets=tg, stats=pld_stats, real=real)
                entry['pld_judged'] = pld_stats.get('judged', [])
                import pld
                entry['pld_coverage'] = pld.coverage_text(pld.coverage(loaded), len(entry['pld_judged']))
            job_stats = {}
            if progress:
                progress('job sets: what each set is for')
            entry['upgrades'] += job_upgrades(loaded, job, js, bags, items, targets=tg, stats=job_stats, progress=progress, real=real)
            entry['job_judged'] = job_stats.get('judged', [])
            if job in SONG_WEAPON_JOBS:
                # (the song sets' instrument notes, also for a set with no gear upgrade: shown with the melee notes)
                entry.setdefault('melee', []).extend(w for w in song_warnings(loaded, job, entry['job_judged']) if 'instrument' in w['title'])
            import job_sets
            entry['job_coverage'] = job_sets.coverage_text(job_sets.coverage(loaded, job), len(entry['job_judged']))
            if job == 'PUP':
                pet_stats = {}
                entry['upgrades'] += pet_upgrades(loaded, job, js, bags, items, targets=tg, stats=pet_stats, real=real)
                entry['pet_judged'] = pet_stats.get('judged', [])
            entry['judged'] = ws_stats.get('judged', []) + tp_stats.get('judged', [])
            entry['idle_judged'] = idle_stats.get('judged', [])
            entry['sub'] = js
        report['files'].append(entry)
    os.makedirs(DATA, exist_ok=True)
    json.dump(report, open(os.path.join(DATA, f'report_{character}.json'), 'w', encoding='utf-8'), indent=1)
    snapshot(character, items, bags)
    return report


def last_report(character):
    p = os.path.join(DATA, f'report_{character}.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


if __name__ == '__main__':
    import sys
    if len(sys.argv) < 2:
        sys.exit('usage: python doctor.py <character> [file ...]')
    who = sys.argv[1]
    only = sys.argv[2:] or None
    t = time.time()
    r = checkup(who, files=[os.path.join(GS_DATA, f) for f in only] if only else None, progress=lambda m: print(' ..', m))
    print(f'{who}: {len(r["files"])} files in {time.time() - t:.0f} s')
    for f in r['files']:
        kinds = {}
        for p in f['problems']:
            kinds[p['kind']] = kinds.get(p['kind'], 0) + 1
        print(f"  {f['file']}: {f['sets']} sets, problems {kinds}, upgrades {len(f['upgrades'])}")
        if tp_checked_text(f):
            print('     ', tp_checked_text(f))
        for w in f.get('melee') or ():
            print('      melee:', w['title'])
        for u in f['upgrades']:
            if 'error' in u:
                print('     ', u['ws'], '-', u['error'])
            else:
                print(f"      {u['ws']}: {u['now']} -> {u['best']} (+{u['gain']}%) {u['changes']}")
