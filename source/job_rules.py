"""
GearSwap Doctor: what a job needs left alone. His report 2026-11-01: "the gearswap for cor ... the gun keeps unequipping".

The Doctor did that. wsdist knows a gun only takes bullets ("Do not equip an ammo incompatible with your ranged weapon"), but his sets name no gun, so it saw an empty range slot and offered Ginsen,
Floestone and Oshasha's Treatise. Those put in the ammo slot take the gun off. So: a job that keeps something in the range slot never gets ammo that doesn't go with it.

  COR, RNG   always: they keep a gun, bow or crossbow on whether a set names it or not
  any job    a set (or the file) that puts something in the range slot, like a BRD's instrument
  PUP        always (his report 2026-11-22: "the melee set is still using ammo slot instead of animator"): ammo in a set takes the animator off;
             BG Wiki's PUP sets never pair ammo with one. The Doctor never adds or changes a PUP's ammo (Repair's oil is his own to set).
  BRD        always (his report 2026-11-27: "it constantly removes the instrument in different sets so that the casting can't happen"):
             an instrument sits in the range slot, so any ammo takes it off (Impatiens / Staunch Tathlum in his fast cast and song sets).
             The Doctor never adds or changes a BRD's ammo, and the check-up flags ammo already in a BRD set (fix: ammo="empty").
Not a GEO's set with no bell in it: those use stat ammo on purpose.
Which ammo is which comes from the game's own data (res\\items.lua ammo_type).
"""
import os

RANGED_JOBS = ('COR', 'RNG')
KEEPS_RANGE = RANGED_JOBS + ('PUP', 'BRD')        # (no new ammo for these: it takes off what they keep in the range slot)
MATCHING = ('Bullet', 'Arrow', 'Bolt')
RANGE_KEYS = ('range', 'ranged')


def _keys(gear):
    return {str(k).lower() for k in (gear or {})}


def sets_range(gear):
    """Does this set name something for the range slot?"""
    return any(g.get('name', '').lower() not in ('', 'empty', 'none') for k, g in (gear or {}).items() if str(k).lower() in RANGE_KEYS)


def file_uses_range(loaded):
    return any(sets_range(s['gear']) for s in loaded.sets)


def lock_ammo(job, gear=None, file_range=False):
    """The ammo slot is left as it is for this set: nothing new goes in."""
    if (job or '').upper() in KEEPS_RANGE or file_range:
        return True
    return sets_range(gear)


def takes_gun_off(name, items):
    """True for ammo that isn't a bullet, arrow or bolt (known item only)."""
    found = items.find(name) if name else []
    if not found or name.lower() in ('empty', 'none'):
        return False
    return not found[0].get('ammo_type')


def best_bullet(loaded, items, owned_ids=None):
    """What to put back: the bullet this file uses most, else one he owns."""
    count = {}
    for s in loaded.sets:
        for k, g in s['gear'].items():
            if str(k).lower() == 'ammo':
                f = items.find(g['name'])
                if f and f[0].get('ammo_type'):
                    count[f[0]['en']] = count.get(f[0]['en'], 0) + 1
    if count:
        return max(sorted(count), key=lambda n: count[n])
    for iid in sorted(owned_ids or ()):
        it = items.by_id.get(iid)
        if it and it.get('ammo_type') in MATCHING:
            return it['en']
    return None


def ammo_problems(loaded, items, job, owned_ids=None):
    """[{'item', 'sets', 'fix'}]: ammo that takes off what this job keeps in the range slot, by item."""
    out = {}
    if (job or '').upper() == 'BRD':                  # (a Bard's instrument: any ammo takes it off; empty is the fix)
        for s in loaded.sets:
            for k, g in s['gear'].items():
                if str(k).lower() == 'ammo' and g.get('name', '').lower() not in ('', 'empty', 'none'):
                    p = out.setdefault(g['name'], {'item': g['name'], 'sets': [], 'fix': 'empty', 'what': 'instrument'})
                    p['sets'].append(s['path'])
        return list(out.values())
    if (job or '').upper() not in RANGED_JOBS:
        return []
    fix = best_bullet(loaded, items, owned_ids)
    for s in loaded.sets:
        for k, g in s['gear'].items():
            if str(k).lower() == 'ammo' and takes_gun_off(g['name'], items):
                p = out.setdefault(g['name'], {'item': g['name'], 'sets': [], 'fix': fix, 'what': 'gun'})
                p['sets'].append(s['path'])
    return list(out.values())


AMMO_FIX = 'ammo_fix'            # (the 4th part of a 'slots' edit that puts the right bullet back where a set's ammo took the gun off)


def safe_edits(job, edits, items):
    """A list of edits for a file, with the ammo slot left alone for a COR or RNG (his request 2026-11-21: "make sure the ammo slot isnt getting
    changed"): no new ammo in a set, a new set or an added set - not even another bullet, which a shot or weapon skill would use up. The one
    exception is the check-up's repair (tagged AMMO_FIX): a bullet put back where the set's own ammo would take the gun off."""
    if (job or '').upper() not in KEEPS_RANGE:
        return edits
    out = []
    for e in edits:
        if e[0] == 'slots' and isinstance(e[2], dict) and 'ammo' in e[2]:
            v = e[2]['ammo']
            name = v.get('name') if isinstance(v, dict) else v
            if not (len(e) > 3 and e[3] == AMMO_FIX and not takes_gun_off(name, items)):
                changes = {k: x for k, x in e[2].items() if k != 'ammo'}
                if not changes:
                    continue
                e = (e[0], e[1], changes) + tuple(x for x in e[3:] if x != AMMO_FIX)
        elif e[0] == 'new' and isinstance(e[2], dict) and 'ammo' in e[2]:
            e = (e[0], e[1], {k: x for k, x in e[2].items() if k != 'ammo'}) + tuple(e[3:])
        elif e[0] == 'add' and len(e) > 3 and isinstance(e[3], dict) and 'ammo' in e[3]:
            e = (e[0], e[1], e[2], {k: x for k, x in e[3].items() if k != 'ammo'}) + tuple(e[4:])
        out.append(e)
    return out


def ranged_for(job, entries, items, owned_ids):
    """(what a COR or RNG keeps in the range slot, ammo for it), strongest first, from what he owns. (None, None) for anyone else, or nothing owned."""
    if (job or '').upper() not in RANGED_JOBS:
        return None, None
    kinds = {'Gun': 'Bullet', 'Bow': 'Arrow', 'Crossbow': 'Bolt'}
    guns = [e for e in entries if e.get('Type') in kinds and job.lower() in e['Jobs']]
    if not guns:
        return None, None
    gun = max(guns, key=lambda e: (e.get('DMG', 0), e['Name']))
    want = kinds[gun['Type']]
    ammo = [items.by_id[i] for i in owned_ids if items.by_id.get(i) and items.by_id[i].get('ammo_type') == want]
    return gun['Name'], (sorted(a['en'] for a in ammo)[0] if ammo else None)


# Nuking jobs whose file has no nuke set (his GEO check 2026-12-07, BG Wiki "Compendium of Colure"): MyAlt's and MyBard's GEO
# files had sets for everything but Elemental Magic, so every nuke went off in the Fast Cast gear put on at precast.
NUKE_JOBS = ('BLM', 'GEO', 'SCH', 'RDM')
NUKE_WORDS = ('elemental magic', 'elementalmagic', 'hightiernuke', 'lowtiernuke', 'elementalnuke')


def nuke_set_missing(loaded, job):
    """True for a BLM / GEO / SCH / RDM file with midcast sets but none for Elemental Magic (a stub file with no sets is left alone)."""
    if (job or '').upper() not in NUKE_JOBS or loaded.error:
        return False
    mid = [s['path'].lower().replace('"', '').replace("'", '') for s in loaded.sets if s['path'].startswith('sets.midcast')]
    if not mid:
        return False
    return not any(w in p for p in mid for w in NUKE_WORDS)


# A Geomancer's handbell and ammo can't be worn together (the bell sits in the range slot; ammo takes it off). His GEO files 2026-12-24:
# the luopan sets (sets.idle.Pet, sets.idle.PDT.Pet ...) held Dunna, but the ammo worn from the last set (Staunch Tathlum) kept the bell
# off, so it was fixed by hand with ammo="empty". GearSwap leaves a slot a set doesn't name as it is, so a bell set with no ammo key
# still loses the bell when the plain idle / engaged set (worn most of the time) puts ammo on.
HANDBELLS_KNOWN = ('Dunna', 'Nepote Bell', 'Filiae Bell', 'Eminent Bell', 'Matre Bell')
_handbells = None


def handbells():
    """Every handbell's name, lower case: the game's own data (res\\items.lua, skill 45 = Handbell), plus the known ones if that can't be read."""
    global _handbells
    if _handbells is None:
        names = {n.lower() for n in HANDBELLS_KNOWN}
        try:
            import re
            import checks
            for line in open(os.path.join(checks.WINDOWER, 'res', 'items.lua'), encoding='utf-8'):
                if 'skill=45,' in line:
                    for k in ('en', 'enl'):
                        m = re.search(r'(?:\{|,)' + k + r'="([^"]*)"', line)
                        if m:
                            names.add(m.group(1).lower())
        except Exception:
            pass
        _handbells = names
    return _handbells


def _real(name):
    return (name or '').strip().lower() not in ('', 'empty', 'none')


def bell_ammo_problems(loaded):
    """[{'set', 'item' (the bell), 'ammo' (what the set names, or None)}]: sets with a handbell in the range slot whose ammo would take it off -
    ammo named (not "empty"), or no ammo key while the file's plain idle / engaged set names ammo (that ammo is on most of the time, and
    stays on into the bell set)."""
    if loaded.error:
        return []
    bells = handbells()
    others_ammo = any(str(k).lower() == 'ammo' and _real(g.get('name')) for s in loaded.sets if s['path'] in ('sets.idle', 'sets.engaged')
                      for k, g in s['gear'].items())
    out = []
    for s in loaded.sets:
        bell = next((g['name'] for k, g in s['gear'].items() if str(k).lower() in RANGE_KEYS and (g.get('name') or '').lower() in bells), None)
        if not bell:
            continue
        ammo = next((g.get('name') for k, g in s['gear'].items() if str(k).lower() == 'ammo'), None)
        if ammo is None:
            if others_ammo:
                out.append({'set': s['path'], 'item': bell, 'ammo': None})
        elif _real(ammo):
            out.append({'set': s['path'], 'item': bell, 'ammo': ammo})
    return out
