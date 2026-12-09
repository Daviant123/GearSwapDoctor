"""
GearSwap Doctor: read an xigear export file (XIGEAR_COMPARISON.md 4.4, 2026-12-09).

For players who use xi-gear (github.com/RenewedKeys/xigear, BSD licence) and not Steward: `//xigear export` writes
xigear_<Name>_<date>_<time>.json. This turns it into the same saved-bags file Steward writes (bags, slips, augments with
ranks, and the profile: job levels, job points, merits, master levels, race, a BLU's spells), kept in the Doctor's own data
folder (data\\imported_chars\\<Name>.lua). checks.load_bags reads it when that character has no Steward file.
Offline: nothing is sent anywhere, no account.
"""
import json
import os
import re
import time

import checks

# xigear's bag names are Windower's; Steward's saved file uses the same (wardrobe, wardrobe2 ... wardrobe8)
JOBS = ('WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG', 'SMN', 'BLU', 'COR', 'PUP',
        'DNC', 'SCH', 'GEO', 'RUN')


def folder(data_dir):
    return os.path.join(data_dir, 'imported_chars')


def read(path):
    """The export as a dict, or raises ValueError with words he can read."""
    try:
        d = json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError) as e:
        raise ValueError(f"That file can't be read as an xigear export ({e}).")
    if not isinstance(d, dict) or not d.get('character') or not isinstance(d.get('items'), list):
        raise ValueError("That isn't an xigear export: it has no character name or item list. Use //xigear export in game.")
    return d


def _lua_str(s):
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ') + '"'


def _lua(v, ind=''):
    if isinstance(v, dict):
        if not v:
            return '{}'
        parts = []
        for k, x in v.items():
            key = f'[{k}]' if isinstance(k, int) else (k if re.match(r'^[A-Za-z_]\w*$', str(k)) else f'[{_lua_str(k)}]')
            parts.append(f'{ind}  {key} = {_lua(x, ind + "  ")},')
        return '{\n' + '\n'.join(parts) + f'\n{ind}}}'
    if isinstance(v, (list, tuple)):
        return '{' + ', '.join(_lua(x, ind) for x in v) + '}'
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return str(int(v)) if float(v).is_integer() else str(v)
    return _lua_str(v)


def convert(d):
    """{bags, slips, augs, profile, time} in Steward's form from an xigear export."""
    bags, augs = {}, {}
    for it in d.get('items') or []:
        try:
            bag, iid = str(it['bag']), int(it['id'])
        except (KeyError, TypeError, ValueError):
            continue
        b = bags.setdefault(bag, {})
        b[iid] = b.get(iid, 0) + int(it.get('count') or 1)
        a = [str(x) for x in (it.get('augments') or [])]
        if it.get('rank') is not None and not any(x.lower().startswith('rank') for x in a):
            a.append(f"Rank: {int(it['rank'])}")
        if a:
            augs.setdefault(bag, {}).setdefault(iid, []).append(a)
    slips = {}
    for s in d.get('slips') or []:
        try:
            slips.setdefault(int(s['slip']), []).append(int(s['id']))
        except (KeyError, TypeError, ValueError):
            continue
    ml = d.get('master_levels') or None
    blu = ((d.get('jobs') or {}).get('BLU') or {}).get('blue_spells')
    profile = {'levels': {str(k): int(v) for k, v in (d.get('job_levels') or {}).items()},
               'jp': {str(k): int(v) for k, v in (d.get('job_points') or {}).items()},
               'merits': {str(k): int(v) for k, v in (d.get('merits') or {}).items() if isinstance(v, (int, float))},
               'race': d.get('race') or None}
    if ml:
        profile['ml'] = {str(k): int(v) for k, v in ml.items()}
    if blu:
        profile['blu'] = [int(x) for x in blu]
    return {'bags': bags, 'slips': slips, 'augs': augs, 'profile': profile, 'time': int(time.time())}


def to_lua(c):
    """Steward's saved-file text: lists as Lua arrays keyed 1.. (augs: bag -> item -> copy -> augment)."""
    augs = {bag: {iid: {i + 1: {j + 1: a for j, a in enumerate(copy)} for i, copy in enumerate(copies)} for iid, copies in items.items()}
            for bag, items in c['augs'].items()}
    slips = {sid: {i + 1: iid for i, iid in enumerate(ids)} for sid, ids in c['slips'].items()}
    pr = dict(c['profile'])
    if pr.get('blu'):
        pr['blu'] = {i + 1: x for i, x in enumerate(pr['blu'])}
    if pr.get('race') is None:
        pr.pop('race', None)
    t = {'time': c['time'], 'source': 'xigear export', 'bags': c['bags'], 'slips': slips, 'augs': augs, 'profile': pr}
    return '-- GearSwap Doctor: imported from an xigear export (not Steward)\nreturn ' + _lua(t) + '\n'


def save(path, data_dir):
    """Reads the export and writes data\\imported_chars\\<Name>.lua. Returns (name, words about what was read)."""
    d = read(path)
    c = convert(d)
    name = re.sub(r'[^A-Za-z]', '', str(d['character'])) or 'Unknown'
    os.makedirs(folder(data_dir), exist_ok=True)
    open(os.path.join(folder(data_dir), name + '.lua'), 'w', encoding='utf-8').write(to_lua(c))
    n_items = sum(sum(b.values()) for b in c['bags'].values())
    ranked = sum(1 for b in c['augs'].values() for copies in b.values() for a in copies if any(x.startswith('Rank:') for x in a))
    words = (f"{name}: {n_items} items in {len(c['bags'])} bags, {sum(len(v) for v in c['slips'].values())} on Porter slips, "
             f"{ranked} ranked pieces" + (', master levels' if c['profile'].get('ml') else '')
             + (f", {len(c['profile']['blu'])} blue spells set" if c['profile'].get('blu') else ''))
    return name, words
