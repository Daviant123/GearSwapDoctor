"""
GearSwap Doctor: sub job sets for all of a character's files in one go (2026-12-31, "retroactively go in and add the subjobs to current gsd gearswaps").

find() lists the files and what each is missing, build() makes one file's sets; writing them is sets_add. No windows here, nothing is written here.
"""
import os

import checks
import doctor
import gs_create
import gs_loader
import sets_add
import subjobs


# why a file can't be filled as it is; both kinds can be moved to the GSD library first ('convert' in find()'s rows)
OLD_GEAR = 'an old gear list, not a job file: click to move it to the GSD library'
OWN_RULES = 'has its own rules: click to move it to the GSD library'


def files(who, folder=None, jobs=None):
    """[(path, job, style, why not)]: one file per job, the one named <Name>_<JOB>.lua first (it's the one GearSwap loads)."""
    out = []
    for job in jobs or gs_create.ALL_JOBS:
        have = gs_create.existing(who, job, folder)
        if not have:
            continue
        path = next((p for p in have if os.path.basename(p).lower() == f'{who}_{job}.lua'.lower()), None)
        if not path:                              # (Name_Rdm_Gear.lua: a list of sets, not a file GearSwap loads for the job by that name)
            out.append((have[0], job, None, OLD_GEAR))
            continue
        try:
            style = sets_add.style_of(path)
        except OSError as e:
            out.append((path, job, None, str(e)))
            continue
        out.append((path, job, style, None if style else OWN_RULES))
    return out


def find(who, folder, ids, items, W, main_sub, tick=None, jobs=None):
    """[{'path','job','style','why','convert','recs','weapons','on'}]: recs = the sets the file lacks that a sub job brings. main_sub(job) -> the usual sub job."""
    index, out = W.gear_index(), []
    entries = gs_create.weapon_entries(ids, items, index, W)
    for path, job, style, why in files(who, folder, jobs):
        if tick:
            tick(path)
        row = {'path': path, 'job': job, 'style': style, 'why': why, 'convert': why in (OLD_GEAR, OWN_RULES), 'recs': [], 'weapons': [], 'on': False, 'sub': main_sub(job)}
        out.append(row)
        if why:
            continue
        ld = gs_loader.load(path)
        if ld.error:
            row['why'] = f"doesn't load: {ld.error}"
            continue
        weapons = gs_create.owned_weapons(job, entries, index)
        row['weapons'] = weapons
        recs = subjobs.plan(job, subjobs.ALL, weapons[:3], W, style=style, main_sub=row['sub'], owned=weapons)
        row['recs'] = [r for r in subjobs.missing(recs, [s['path'] for s in ld.sets]) if r['on']]
        row['on'] = bool(row['recs'])
    return out


def context(who, job, sub, main, off, skill, items, data, loaded, buffs, enemy, W):
    """What gs_create.build_one needs: the character's gear for this job, and the fight."""
    import features
    import healing
    bags = checks.load_bags(who) or {}
    ids = set()
    for b, c in bags.items():
        if not b.startswith('_') and b in checks.EQUIP_BAGS:
            ids |= set(c)
    snap = {b: {items.by_id[i]['en']: n for i, n in c.items() if i in items.by_id} for b, c in bags.items() if not b.startswith('_')}
    healing.NATION = bags.get('_nation')
    cands = healing.candidates(features.owned_items(items, snap, job), data, healing.known_augments(loaded), checks.load_augments(who))
    counts = {}
    for b, c in snap.items():
        if b in checks.EQUIP_BAGS:
            for n, k in c.items():
                counts[n] = counts.get(n, 0) + k
    return {'job': job, 'sub': sub, 'main': main, 'off': off, 'main_skill': skill, 'cands': cands, 'counts': counts, 'items': items, 'data': data,
            'owned_ids': ids, 'index': W.gear_index(), 'buffs': buffs, 'enemy': enemy, 'W': W}


def build(row, ctx, step=None, stop=None):
    """One file's sets: ({set: gear}, {set: note}), or None when stop() said so half way."""
    built, notes = {}, {}
    for i, r in enumerate(row['recs']):
        if stop and stop():
            return None
        if step:
            step(i, r)
        try:
            gear, note = gs_create.build_one(r, ctx)
        except Exception as e:
            gear, note = {}, f'could not build it: {e}'
        notes[r['path']] = note
        if gear:
            built[r['path']] = gear
    return built, notes


def main_weapon(row):
    e = row['weapons'][0] if row['weapons'] else {}
    return e.get('Name'), e.get('Skill Type')
