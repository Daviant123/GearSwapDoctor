"""
GearSwap Doctor: add weapon sets to a GearSwap file he already has (his ask 2026-12-08: "i need to be able to add weapons here. it only
lets me convert and replace, but if it exists then i cant do it unless i delete the old one, and i dont want to do that").

Create GearSwap's weapon list -> sets.weapons.<Name> = {main=..., sub=...} added to his own file. Nothing else in the file changes:
  - a weapon set the file already has (same name, or the same main and sub) is left as it is
  - the new sets go at the end of init_gear_sets (GSD library, Mote, Selindrile), or of get_sets in a file with no init_gear_sets
  - the lists the file cycles through get the new names too: state.Weapons:options(...) (Mote / Selindrile), GSD_WEAPONS = {...}
    (a standalone file the Doctor made), gsd_settings weapons = {...} (GSD library; with no list it takes every sets.weapons by itself)
  - a backup first (fixer.backup), the file's own line endings kept, and nothing written if the new file doesn't load
"""
import os
import re

import fixer
import gs_loader

EXISTING = re.compile(r'''sets\.weapons(?:\.([A-Za-z_]\w*)|\[\s*["']([^"']+)["']\s*\])\s*=(?!=)''')


def key_for(main):
    k = re.sub(r'[^A-Za-z0-9_]', '', main or '') or 'Weapon'
    return '_' + k if k[0].isdigit() else k


# Windower's item slots / job bits (res/items.lua): main hand = bit 0, sub = bit 1
MAIN_BIT, SUB_BIT = 1 << 0, 1 << 1


def choices(job, owned_ids, items):
    """(mains, subs): every item he owns (in the bags GearSwap can equip from) that this job can hold in the main hand / the sub
    slot, by name. From the game's own item list, so a brand new weapon shows even when wsdist doesn't know it yet.
    (His ask 2026-12-26: "a way to add in main/sub without having to redo the entire gearswap ... sometimes i get new weapons")"""
    import checks
    bit = 1 << checks.JOBS[job] if job in checks.JOBS else 0
    mains, subs = set(), set()
    for iid in owned_ids:
        it = items.by_id.get(iid)
        if not it or (bit and not it['jobs'] & bit):
            continue
        if it['slots'] & MAIN_BIT:
            mains.add(it['en'])
        if it['slots'] & SUB_BIT:
            subs.add(it['en'])
    return sorted(mains), sorted(subs)


def _lua(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _have(path, text):
    """The file's weapon sets: names, and (main, sub) pairs."""
    names = {(m.group(1) or m.group(2)) for m in EXISTING.finditer(text)}
    pairs = set()
    try:
        for s in gs_loader.load(path).sets:
            if s['path'].startswith('sets.weapons.') or s['path'].startswith('sets.weapons['):
                g = s['gear']
                pairs.add(((g.get('main') or {}).get('name', '').lower(), (g.get('sub') or {}).get('name', '').lower()))
    except Exception:
        pass
    return names, pairs


def _block_end(lines, start):
    """The line of the 'end' that closes the function starting at lines[start] (an 'end' at the start of a line)."""
    for i in range(start + 1, len(lines)):
        if re.match(r'end\b', lines[i]):
            return i
    return None


def _add_to_list(text, pattern, names):
    """Append names to the first list the pattern finds (group 1: before, 2: the items, 3: the closing)."""
    m = re.search(pattern, text)
    if not m:
        return text, False
    items = m.group(2)
    have = {x.strip().strip('"\'') for x in items.split(',') if x.strip()}
    add = [n for n in names if n not in have]
    if not add:
        return text, True
    sep = ', ' if items.strip() else ''
    q = "'" if "'" in items and '"' not in items else '"'          # (the list's own quotes)
    new = m.group(1) + items.rstrip() + sep + ', '.join(f'{q}{n}{q}' for n in add) + m.group(3)
    return text[:m.start()] + new + text[m.end():], True


def plan(path, weapons):
    """weapons: [{'main', 'sub', 'range'?, 'ammo'?}]. Returns {'text' (None: nothing to add), 'added': [names], 'skipped': [why],
    'lists': [what list got the names]}."""
    raw = open(path, 'rb').read()
    text = raw.decode('utf-8', errors='replace').replace('\r\n', '\n')
    names, pairs = _have(path, text)
    added, skipped, lines_new = [], [], []
    for w in weapons:
        main, sub = w.get('main') or '', w.get('sub') or ''
        key = key_for(w.get('key') or main)
        if (main.lower(), sub.lower()) in pairs:
            skipped.append(f'{main}' + (f' + {sub}' if sub else '') + ': the file has a weapon set with these already')
            continue
        if key in names or key in added:
            n = 2
            while f'{key}{n}' in names or f'{key}{n}' in added:
                n += 1
            key = f'{key}{n}'
        parts = f'main={_lua(main)}' + (f', sub={_lua(sub)}' if sub else '')
        if w.get('range'):
            parts += f', range={_lua(w["range"])}' + (f', ammo={_lua(w["ammo"])}' if w.get('ammo') else '')
        lines_new.append(f'    sets.weapons.{key} = {{{parts}}}')
        added.append(key)
        pairs.add((main.lower(), sub.lower()))
    if not added:
        return {'text': None, 'added': [], 'skipped': skipped, 'lists': [], 'path': path, 'crlf': b'\r\n' in raw}
    lines = text.split('\n')
    start = next((i for i, l in enumerate(lines) if re.match(r'\s*function\s+init_gear_sets\s*\(', l)), None)
    if start is None:
        start = next((i for i, l in enumerate(lines) if re.match(r'\s*function\s+get_sets\s*\(', l)), None)
    end = _block_end(lines, start) if start is not None else None
    if end is None:
        raise ValueError("couldn't find where the file makes its sets (function init_gear_sets or get_sets)")
    block = ['    -- weapons added by GearSwap Doctor', '    sets.weapons = sets.weapons or {}'] + lines_new
    lines[end:end] = block
    out = '\n'.join(lines)
    lists = []
    out, ok = _add_to_list(out, r'(state\.Weapons:options\()([^)]*)(\))', added)
    if ok:
        lists.append('state.Weapons:options')
    out, ok = _add_to_list(out, r'(GSD_WEAPONS\s*=\s*\{)([^}]*)(\})', added)
    if ok:
        lists.append('GSD_WEAPONS')
    g = re.search(r'^gsd_settings\s*=\s*\{', out, re.M)
    if g:                         # (only inside gsd_settings' own braces: gsd_features has a weapons = {on = ...} of its own)
        depth, end_ = 0, None
        for i in range(g.end() - 1, len(out)):
            if out[i] == '{':
                depth += 1
            elif out[i] == '}':
                depth -= 1
                if depth == 0:
                    end_ = i + 1
                    break
        if end_:
            block_ = out[g.start():end_]
            m = re.search(r'(\bweapons\s*=\s*\{)([^{}]*)(\})', block_)
            if m and not re.search(r'\bon\s*=', m.group(2)):
                block2, ok = _add_to_list(block_, r'(\bweapons\s*=\s*\{)([^{}]*)(\})', added)
                if ok:
                    out = out[:g.start()] + block2 + out[end_:]
                    lists.append('gsd_settings weapons')
    return {'text': out, 'added': added, 'skipped': skipped, 'lists': lists, 'path': path, 'crlf': b'\r\n' in raw}


def write(res):
    """Backup, write, and check the new file loads with every added weapon set in it; if not, the old file is put back."""
    path = res['path']
    old = open(path, 'rb').read()
    bak = fixer.backup(path, 'Added weapon sets: ' + ', '.join(res['added']))
    data = res['text'].replace('\n', '\r\n') if res['crlf'] else res['text']
    fixer.write_safely(path, data, '')
    ld = gs_loader.load(path)
    got = {s['path'] for s in ld.sets}
    missing = [k for k in res['added'] if f'sets.weapons.{k}' not in got]
    if ld.error or missing:
        open(path, 'wb').write(old)
        raise ValueError('the new file did not load right, so nothing was changed: ' + (ld.error or ', '.join(missing)))
    return bak
