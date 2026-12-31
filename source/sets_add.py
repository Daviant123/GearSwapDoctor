"""
GearSwap Doctor: add new sets to a GearSwap file he already has (2026-12-31: Create GearSwap's sub job sets, for a job with a file).

Only sets the file does not have. They go at the end of init_gear_sets (or get_sets), under a comment line; nothing that is there changes. A backup
first, the file's own line endings kept, and if the new file doesn't load, or any old set came out different, the old file is put back.
"""
import re

import fixer
import gs_create
import gs_loader
import pld
import subjobs
import weapons_add


def style_of(path):
    """'GSD library' or 'Mote' (both look sets up by the names the Doctor uses; Selindrile's too), or None: a file with its own rules."""
    import gsd_convert
    src = open(path, encoding='utf-8', errors='replace').read()
    if re.search(r'''include\(\s*['"]GSD-Include''', src):
        return 'GSD library'
    return 'Mote' if gsd_convert.style_of(src) in ('mote', 'selindrile') else None


def _sets(loaded):
    return {subjobs.key(s['path']): s['gear'] for s in loaded.sets}


def plan(path, built, job=None):
    """{'text' (None: nothing to add), 'added': [set paths], 'lines', 'path', 'crlf'}"""
    raw = open(path, 'rb').read()
    text = raw.decode('utf-8', errors='replace').replace('\r\n', '\n')
    loaded = gs_loader.load(path)
    if loaded.error:
        raise ValueError(f'the file does not load as it is: {loaded.error}')
    have = _sets(loaded)
    new = {p: g for p, g in built.items() if g and subjobs.key(p) not in have}
    if job == 'BRD':                                 # (any ammo takes a Bard's instrument off)
        new = {p: {s: v for s, v in g.items() if s != 'ammo'} for p, g in new.items()}
    res = {'text': None, 'added': sorted(new), 'lines': [], 'path': path, 'crlf': b'\r\n' in raw}
    if not new:
        return res
    prios = {}
    if job == 'PLD':
        for p, g in new.items():
            pr = pld.priority_for({s: (v if isinstance(v, dict) else {'name': v}) for s, v in g.items()})
            if pr:
                prios[p] = pr
    lines = text.split('\n')
    start = next((i for f in ('init_gear_sets', 'get_sets') for i, l in enumerate(lines) if re.match(r'\s*function\s+' + f + r'\s*\(', l)), None)
    end = weapons_add._block_end(lines, start) if start is not None else None
    if end is None:
        raise ValueError("couldn't find where the file makes its sets (function init_gear_sets or get_sets)")
    res['lines'] = ['    -- sets for your sub jobs, added by GearSwap Doctor'] + gs_create.set_lines(new, prios=prios)
    lines[end:end] = res['lines']
    res['text'] = '\n'.join(lines)
    return res


def write(res):
    """Backup, write, check. Returns the backup's path."""
    path = res['path']
    old = open(path, 'rb').read()
    before = _sets(gs_loader.load(path))
    bak = fixer.backup(path, f"Added {len(res['added'])} sub job sets")
    fixer.write_safely(path, res['text'].replace('\n', '\r\n') if res['crlf'] else res['text'], '')
    ld = gs_loader.load(path)
    after = _sets(ld)
    missing = [p for p in res['added'] if subjobs.key(p) not in after]
    changed = [k for k, g in before.items() if after.get(k) != g]
    if ld.error or missing or changed:
        open(path, 'wb').write(old)
        raise ValueError('the new file did not come out right, so nothing was changed: ' + (ld.error or ', '.join((missing or changed)[:4])))
    return bak
