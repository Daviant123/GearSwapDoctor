"""
GearSwap Doctor: changes to a GearSwap file, only the ones he approved, always with a backup first.

  rename(src, old, new)               a misspelled / old item name -> the real one, everywhere in the file
  set_slots(src, set_path, changes)   in one set: these slots get these items (a set made with set_combine(base, {..})
                                      gets them in its own {..}, so the shared base set and the other sets built on it
                                      are left alone)
  set_setting(src, key, value)        one key of the file's gsd_settings = {...} (the GSD library's switches); None takes it out
  apply(path, edits)                  backup -> edit -> load the result again; anything that would stop the file
                                      loading is undone and the file is left as it was
"""
import datetime
import hashlib
import os
import re
import shutil

import gs_loader

HERE = os.path.dirname(os.path.abspath(__file__))
import paths  # noqa: E402
BACKUPS = paths.BACKUPS
SLOT_KEYS = {'main': ['main'], 'sub': ['sub'], 'range': ['range', 'ranged'], 'ammo': ['ammo'], 'head': ['head'],
             'neck': ['neck'], 'ear1': ['ear1', 'left_ear', 'lear'], 'ear2': ['ear2', 'right_ear', 'rear'],
             'body': ['body'], 'hands': ['hands'], 'ring1': ['ring1', 'left_ring', 'lring'],
             'ring2': ['ring2', 'right_ring', 'rring'], 'back': ['back'], 'waist': ['waist'], 'legs': ['legs'],
             'feet': ['feet']}


class EditError(Exception):
    pass


class StaleError(EditError):
    """The file changed after the check-up read it (he edited it, or another program did): the suggestions may be out of date."""
    pass


WRITES = {}           # {file: {fingerprint before: fingerprint after}} - every change the Doctor itself wrote, this session
PUT_BACK = '_putback'     # (a backup made just before a backup is put back: Undo skips it, so Undo keeps stepping back)
NOTE_END = '.changes.txt'          # (beside each backed-up file: what the Doctor changed in it, for the Backups tab)


def file_sha(path):
    """A fingerprint of the file as it is on disk now (None when it can't be read)."""
    try:
        return hashlib.sha1(open(path, 'rb').read()).hexdigest()
    except OSError:
        return None


def backup_files(folder):
    """The GearSwap files kept in one backup folder (not the notes beside them)."""
    try:
        return sorted(f for f in os.listdir(folder) if not f.endswith(NOTE_END))
    except OSError:
        return []


def backup_note(folder, name):
    """What the Doctor wrote down about the change that made this backup ('' for backups from before notes were kept)."""
    try:
        return open(os.path.join(folder, name + NOTE_END), encoding='utf-8').read().strip()
    except OSError:
        return ''


def own_change(path, sha):
    """Follow the Doctor's own writes from this fingerprint: the fingerprint the file has after them (sha itself if none)."""
    chain = WRITES.get(os.path.normcase(os.path.abspath(path)), {})
    seen = set()
    while sha in chain and sha not in seen:
        seen.add(sha)
        sha = chain[sha]
    return sha


def write_safely(path, text, newline):
    """Write beside the file, then swap it in: GearSwap (or the game reloading) never reads a half-written file. The change is
    remembered as the Doctor's own (WRITES), so Apply doesn't ask about it as if someone else had changed the file."""
    before = file_sha(path)
    tmp = path + '.doctor-new'
    with open(tmp, 'w', encoding='utf-8', newline=newline) as f:
        f.write(text)
    try:
        os.replace(tmp, path)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    if before:
        WRITES.setdefault(os.path.normcase(os.path.abspath(path)), {})[before] = file_sha(path)


# ---------- reading Lua text: skip strings and comments ----------
def _skip(src, i):
    """If a string or comment starts at i, the index just after it; else None."""
    c = src[i]
    if src.startswith('--', i):
        m = re.match(r'--\[(=*)\[', src[i:])
        if m:
            end = src.find(']' + m.group(1) + ']', i)
            return len(src) if end < 0 else end + len(m.group(1)) + 2
        end = src.find('\n', i)
        return len(src) if end < 0 else end
    if c in '"\'':
        j = i + 1
        while j < len(src) and src[j] != c:
            j += 2 if src[j] == '\\' else 1
        return j + 1
    if c == '[':
        m = re.match(r'\[(=*)\[', src[i:])
        if m:
            end = src.find(']' + m.group(1) + ']', i)
            return len(src) if end < 0 else end + len(m.group(1)) + 2
    return None


def _match(src, i, open_c, close_c):
    """Index of the bracket closing the one at i."""
    depth = 0
    j = i
    while j < len(src):
        s = _skip(src, j)
        if s is not None:
            j = s
            continue
        if src[j] == open_c:
            depth += 1
        elif src[j] == close_c:
            depth -= 1
            if depth == 0:
                return j
        j += 1
    raise EditError('unbalanced ' + open_c + close_c)


def _code_positions(src):
    """A mask of which characters are code (not inside a string or comment)."""
    mask = bytearray(len(src))
    j = 0
    while j < len(src):
        s = _skip(src, j)
        if s is not None:
            j = s
            continue
        mask[j] = 1
        j += 1
    return mask


# ---------- finding a set ----------
def _path_parts(path):
    """'sets.precast.WS["Savage Blade"]' -> ['sets', 'precast', 'WS', 'Savage Blade']"""
    parts = []
    for m in re.finditer(r'\.?([A-Za-z_][A-Za-z0-9_]*)|\[\s*"((?:[^"\\]|\\.)*)"\s*\]', path):
        parts.append(m.group(1) if m.group(1) is not None else m.group(2).replace('\\"', '"'))
    return parts


def _path_regex(path):
    parts = _path_parts(path)
    rx = re.escape(parts[0])
    for p in parts[1:]:
        q = re.escape(p)
        alt = r'\[\s*["\']' + q + r'["\']\s*\]'
        if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', p):
            alt = r'(?:\s*\.\s*' + q + '|' + alt + ')'
        else:
            alt = r'\s*' + alt
        rx += alt
    return re.compile(rx + r'\s*=(?!=)\s*')


def find_set(src, path):
    """(start, end) of the table to edit for this set: its own {..} - the last one if it's made more than once."""
    mask = _code_positions(src)
    hits = [m for m in _path_regex(path).finditer(src) if mask[m.start()]]
    if not hits:
        raise EditError(f'{path} not found in the file')
    m = hits[-1]
    i = m.end()
    if src.startswith('{', i):
        return i, _match(src, i, '{', '}')
    if src.startswith('set_combine', i):
        p = src.index('(', i)
        close = _match(src, p, '(', ')')
        # the last table literal among set_combine's arguments
        last = None
        j = p + 1
        while j < close:
            s = _skip(src, j)
            if s is not None:
                j = s
                continue
            if src[j] == '{':
                e = _match(src, j, '{', '}')
                last = (j, e)
                j = e + 1
                continue
            if src[j] == '(':
                j = _match(src, j, '(', ')') + 1
                continue
            j += 1
        if last:
            return last
        raise EditError(f'{path} is made from other sets only - nothing of its own to change')
    raise EditError(f'{path} is copied from another set - change that set instead')


def _value_end(src, i):
    """End (exclusive) of the Lua value starting at i: a string or a {..} table, or a bare word (true, empty, gear.x ...)."""
    if src[i] in '"\'':
        return _skip(src, i)
    if src[i] == '{':
        return _match(src, i, '{', '}') + 1
    # A bare value stops at the next comma or brace, and also at ; (Lua's other separator) and at a -- comment: else a last key
    # written "timers = false -- note" read as "false -- note", and "false; hud = false" swallowed the next key (review 2026-12-24).
    # A single minus (a negative number) is still part of the value. The spaces before a comment are left out too.
    m = re.match(r'(?:[^,;}\n-]|-(?!-))+', src[i:])
    return i + (len(m.group(0).rstrip()) if m else 0)


def _lua_str(name):
    """An item as Lua: "Name", or { name="Name", augments={'...','...'} } when it's one augmented copy (a dict)."""
    if isinstance(name, dict):
        aug = ','.join("'" + str(a).replace('\\', '\\\\').replace("'", "\\'") + "'" for a in name.get('augments') or [])
        return '{ name=' + _lua_str(name['name']) + (', augments={' + aug + ',}' if aug else '') + ' }'
    return '"' + name.replace('\\', '\\\\').replace('"', '\\"') + '"'


def item_text(v):
    """An item as words, for the lists he sees."""
    if isinstance(v, dict):
        return v['name'] + (' (' + ', '.join(str(a) for a in v.get('augments') or []) + ')' if v.get('augments') else '')
    return str(v)


def set_slots(src, path, changes):
    """changes: {gearswap slot: item name ('empty' to clear)}. Returns the new text."""
    start, end = find_set(src, path)
    body = src[start:end + 1]
    mask = _code_positions(body)
    for slot, name in changes.items():
        keys = SLOT_KEYS.get(slot, [slot])
        rx = re.compile(r'(?<![A-Za-z0-9_])(' + '|'.join(keys) + r')\s*=\s*', re.I)
        hit = None
        for m in rx.finditer(body):
            if mask[m.start()] and _depth(body, m.start()) == 1:
                hit = m
        if hit:
            vs = hit.end()
            ve = _value_end(body, vs)
            body = body[:vs] + _lua_str(name) + body[ve:]
        else:
            body = '{' + keys[0] + '=' + _lua_str(name) + (',' if body[1:].strip()[:1] not in ('}', '') else '') + body[1:]
        mask = _code_positions(body)
    return src[:start] + body + src[end + 1:]


def set_priority(src, path, prio):
    """prio: {slot key as written: number}. Each of those pieces in the set's own {..} gets priority=number (GearSwap equips the highest first);
    "Name" becomes { name="Name", priority=n }. A piece named through a variable (gear.x) is left as it is."""
    start, end = find_set(src, path)
    body = src[start:end + 1]
    for key, n in prio.items():
        mask = _code_positions(body)
        rx = re.compile(r'(?<![A-Za-z0-9_])' + re.escape(key) + r'\s*=\s*')
        hit = None
        for m in rx.finditer(body):
            if mask[m.start()] and _depth(body, m.start()) == 1:
                hit = m
        if not hit:
            continue
        vs = hit.end()
        ve = _value_end(body, vs)
        val = body[vs:ve]
        if val[:1] in '"\'':
            new = '{ name=' + val + ', priority=' + str(int(n)) + ' }'
        elif val[:1] == '{':
            vmask = _code_positions(val)
            old = [m for m in re.finditer(r'(?<![A-Za-z0-9_])priority\s*=\s*-?\d+', val) if vmask[m.start()] and _depth(val, m.start()) == 1]
            if old:
                new = val[:old[-1].start()] + 'priority=' + str(int(n)) + val[old[-1].end():]
            else:
                inner = val[1:-1].rstrip()
                new = '{' + inner + ('' if inner.endswith(',') or not inner.strip() else ',') + ' priority=' + str(int(n)) + ' }'
        else:
            continue
        body = body[:vs] + new + body[ve:]
    return src[:start] + body + src[end + 1:]


def _statement_end(src, path):
    "(end of the line where this set's statement ends, its indent); None when the file doesn't make it."
    mask = _code_positions(src)
    hits = [m for m in _path_regex(path).finditer(src) if mask[m.start()]]
    if not hits:
        return None
    m = hits[-1]
    i = m.end()
    if src.startswith('{', i):
        end = _match(src, i, '{', '}') + 1
    elif src.startswith('set_combine', i):
        end = _match(src, src.index('(', i), '(', ')') + 1
    else:
        end = i
    nl = src.find('\n', end)
    line_start = src.rfind('\n', 0, m.start()) + 1
    return (len(src) if nl < 0 else nl), re.match(r'[ \t]*', src[line_start:]).group(0)


def add_new_set(src, new_path, gear, anchors):
    """A set the file doesn't have yet (sets.midcast.Cursna): after the last set beside it, else after the set it goes under,
    else after one of the file's other sets (anchors: the file's sets). Tables it needs that the file doesn't make get a
    harmless line first: sets.midcast = sets.midcast or {}."""
    mask = _code_positions(src)
    if any(mask[m.start()] for m in _path_regex(new_path).finditer(src)):
        raise EditError(f'{new_path} is in the file already')
    parts = _path_parts(new_path)
    parents = ['.'.join(parts[:i]) for i in range(2, len(parts))]
    spots = []
    if parents:
        for a in anchors:
            if a.startswith(parents[-1] + '.') or a.startswith(parents[-1] + '['):
                s = _statement_end(src, a)
                if s:
                    spots.append(s)
    for p in reversed(parents):
        if not spots:
            s = _statement_end(src, p)
            if s:
                spots.append(s)
    if not spots:
        for a in anchors:
            s = _statement_end(src, a)
            if s:
                spots.append(s)
    if not spots:
        raise EditError(f"no place for {new_path} in the file: it doesn't make any sets itself")
    end, indent = max(spots, key=lambda x: x[0])
    lines = [f'{indent}{p} = {p} or {{}}' for p in parents if not any(mask[m.start()] for m in _path_regex(p).finditer(src))]
    order = [s for s in SLOT_KEYS if s in gear]
    lines.append(indent + new_path + ' = {' + ', '.join(f'{s}={_lua_str(gear[s])}' for s in order) + '}')
    return src[:end] + '\n' + '\n'.join(lines) + src[end:]


def add_set(src, after, new_path, gear):
    """A new set (new_path = {gear}) on the line after the set it was made from (after), with the same indent."""
    mask = _code_positions(src)
    if any(mask[m.start()] for m in _path_regex(new_path).finditer(src)):
        raise EditError(f'{new_path} is in the file already')
    hits = [m for m in _path_regex(after).finditer(src) if mask[m.start()]]
    if not hits:
        raise EditError(f'{after} not found in the file')
    m = hits[-1]
    i = m.end()
    if src.startswith('{', i):
        end = _match(src, i, '{', '}') + 1
    elif src.startswith('set_combine', i):
        end = _match(src, src.index('(', i), '(', ')') + 1
    else:
        nl = src.find('\n', i)
        end = len(src) if nl < 0 else nl
    line_start = src.rfind('\n', 0, m.start()) + 1
    indent = re.match(r'[ \t]*', src[line_start:]).group(0)
    nl = src.find('\n', end)
    end = len(src) if nl < 0 else nl
    order = [s for s in SLOT_KEYS if s in gear]
    body = ', '.join(f'{s}={_lua_str(gear[s])}' for s in order)
    return src[:end] + '\n' + indent + new_path + ' = {' + body + '}' + src[end:]


def _depth(body, pos):
    """Brace depth at pos inside a table text that starts with '{'."""
    d = 0
    j = 0
    while j < pos:
        s = _skip(body, j)
        if s is not None:
            j = s
            continue
        if body[j] == '{':
            d += 1
        elif body[j] == '}':
            d -= 1
        j += 1
    return d


def rename(src, old, new):
    """Every "old" item name (as a quoted name) -> new."""
    rx = re.compile(r'(["\'])' + re.escape(old) + r'\1')
    out, n = rx.subn(lambda m: _lua_str(new), src)
    if n == 0:
        raise EditError(f'"{old}" not found in the file')
    return out


def rename_key(src, old, new):
    """A set name written run together after a dot (sets.precast.WS.SavageBlade) -> its real name in brackets (sets.precast.WS["Savage Blade"]),
    everywhere a set path names it."""
    rx = re.compile(r'(\bsets(?:\.[A-Za-z_]\w*|\[[^\]\n]+\])*)\.' + re.escape(old) + r'\b')
    out, n = rx.subn(lambda m: m.group(1) + '[' + _lua_str(new) + ']', src)
    if n == 0:
        raise EditError(f'"{old}" not found in the file')
    return out


# ---------- the GSD library's switches: the file's own gsd_settings = {...} table ----------
# (2026-12-24: the job page's "Library switches..." window changes them with a click, so he never has to edit Lua for them)
_SETTINGS_RX = re.compile(r'^[ \t]*gsd_settings[ \t]*=(?!=)[ \t]*', re.M)
_KEY_RX = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


_LOCAL_SETTINGS_RX = re.compile(r'\blocal[ \t]+gsd_settings\b')
_LATER_SET_RX = re.compile(r'(?<![A-Za-z0-9_.])gsd_settings[ \t]*(?:\.[ \t]*[A-Za-z_]\w*|\[[^\]\n]*\])[ \t]*=(?!=)')


def settings_table(src):
    """(start, end) of the {..} of the file's top-level gsd_settings = {...}, or None when the file has none. (A line that starts with
    gsd_settings = is top level in every file the Doctor or the converter writes.)
    EditError for a hand-written file whose switches can't be read or changed safely here (review 2026-12-24), so the window says so
    instead of showing the defaults and writing an edit that does nothing:
      - local gsd_settings = {...}: the library never sees a local table, and adding a second, global one would be confusing;
      - gsd_settings.timers = true (or gsd_settings['timers'] = ...) on a later line: it would win over what the window writes;
      - ['timers'] = true keys inside the table, which the window can't read;
      - the table made twice (the second one replaces the first in Lua)."""
    mask = _code_positions(src)
    if any(mask[m.start()] for m in _LOCAL_SETTINGS_RX.finditer(src)):
        raise EditError('gsd_settings is a local table in this file, so the library never reads it. Take out the word "local" first.')
    if any(mask[m.start()] for m in _LATER_SET_RX.finditer(src)):
        raise EditError('this file also sets switches on lines like gsd_settings.x = ..., which would win over a change here. '
                        'Move them into the gsd_settings = {...} table first.')
    found = []
    for m in _SETTINGS_RX.finditer(src):
        i = m.end()
        name_at = m.start() + len(m.group(0)) - len(m.group(0).lstrip())       # (where the word gsd_settings starts)
        if mask[name_at] and src.startswith('{', i):
            found.append((i, _match(src, i, '{', '}')))
    if len(found) > 1:
        raise EditError('gsd_settings = {...} is made more than once in this file (only the last one counts). Keep one table first.')
    if not found:
        return None
    body = src[found[0][0]:found[0][1] + 1]
    bmask = _code_positions(body)
    if any(bmask[m.start()] and _depth(body, m.start()) == 1 for m in re.finditer(r'\[', body)):
        raise EditError("gsd_settings has keys written as ['name'] = ...; write them as name = ... first.")
    return found[0]


def _setting_hits(body, key):
    """The places key = ... is written at the top level of the table text body (which starts with '{')."""
    mask = _code_positions(body)
    rx = re.compile(r'(?<![A-Za-z0-9_.])' + re.escape(key) + r'\s*=(?!=)\s*')
    return [m for m in rx.finditer(body) if mask[m.start()] and _depth(body, m.start()) == 1]


def _last_code(body):
    """Index of the last character of the table's last value (a string's closing quote counts; a comment after it doesn't), None if empty."""
    last = None
    j = 1
    while j < len(body) - 1:
        s = _skip(body, j)
        if s is not None:
            if not body.startswith('--', j):
                last = s - 1
            j = s
            continue
        if not body[j].isspace():
            last = j
        j += 1
    return last


def read_settings(src):
    """{key: its value as written ('true', 'false', "'all'", '{...}')} of the top-level keys of gsd_settings; None when there is no table."""
    t = settings_table(src)
    if not t:
        return None
    body = src[t[0]:t[1] + 1]
    mask = _code_positions(body)
    out = {}
    for m in re.finditer(r'(?<![A-Za-z0-9_.])([A-Za-z_][A-Za-z0-9_]*)\s*=(?!=)\s*', body):
        if mask[m.start()] and _depth(body, m.start()) == 1:
            out[m.group(1)] = body[m.end():_value_end(body, m.end())].strip()
    return out


def set_setting(src, key, value):
    """One key of the file's gsd_settings table: value is Lua text ('true', 'false', "'all'"), or None to take the key out (the library
    then uses its default). A file without the table gets one, just above function get_sets() (top-level code runs before GearSwap
    calls get_sets, where the library reads it)."""
    if not _KEY_RX.match(key or ''):
        raise EditError(f'"{key}" is not a setting name')
    t = settings_table(src)
    if not t:
        if value is None:
            raise EditError(f'gsd_settings.{key} is not in the file (it is on the default already)')
        block = 'gsd_settings = {\n    ' + key + ' = ' + value + ',\n}\n\n'
        mask = _code_positions(src)
        spot = next((m.start() for m in re.finditer(r'^function[ \t]+get_sets\b', src, re.M) if mask[m.start()]), None)
        if spot is None:
            return src.rstrip('\n') + '\n\n' + block.rstrip('\n') + '\n'
        return src[:spot] + block + src[spot:]
    start, end = t
    body = src[start:end + 1]
    hits = _setting_hits(body, key)
    if hits:
        if value is not None:
            m = hits[-1]                                 # (Lua keeps the last one written, so that is the one to change)
            vs = m.end()
            ve = _value_end(body, vs)
            body = body[:vs] + value + body[ve:]
        else:
            # Back to the default: EVERY copy goes. A key written twice (hud = false ... hud = true) would otherwise leave the earlier
            # copy in force once the last one is gone (review 2026-12-24). Last first, so the earlier places don't move.
            for m in reversed(hits):
                ve = _value_end(body, m.end())
                ls = body.rfind('\n', 0, m.start()) + 1
                rest = re.match(r'[ \t]*[,;]?[ \t]*(--[^\n]*)?', body[ve:])
                if not body[ls:m.start()].strip() and ve + rest.end() < len(body) and body[ve + rest.end()] == '\n':
                    body = body[:ls] + body[ve + rest.end() + 1:]          # (alone on its line: the whole line goes, its comment too)
                else:
                    cut = re.match(r'[ \t]*[,;]?[ \t]*', body[ve:]).end()     # (; is a separator too)
                    body = body[:m.start()] + body[ve + cut:]
        return src[:start] + body + src[end + 1:]
    if value is None:
        raise EditError(f'gsd_settings.{key} is not in the file (it is on the default already)')
    last = _last_code(body)
    mask = _code_positions(body)
    if '\n' in body:
        keys = [m for m in re.finditer(r'^([ \t]+)[A-Za-z_]', body, re.M) if mask[m.start(1)] and _depth(body, m.start(1)) == 1]
        indent = keys[0].group(1) if keys else '    '
        line_start = body.rfind('\n') + 1
        own_line = not body[line_start:-1].strip()       # (the closing } on a line of its own, as the Doctor writes it)
        close = line_start if own_line else len(body) - 1
        new_line = indent + key + ' = ' + value + ','
        head = body[:close]
        if last is not None and body[last] not in ',;{':
            head = body[:last + 1] + ',' + body[last + 1:close]
        if own_line:
            body = head + new_line + '\n' + body[close:]
        else:
            body = head.rstrip() + '\n' + new_line + '\n}'
    else:
        inner = body[1:-1].strip()
        body = '{' + (inner + ('' if inner.endswith((',', ';')) else ',') + ' ' if inner else '') + key + ' = ' + value + '}'
    return src[:start] + body + src[end + 1:]


def setting_text(key, value):
    """A switch change as words, for the lists he sees."""
    return f'gsd_settings.{key}: back to the default' if value is None else f'gsd_settings.{key} = {value}'


def backup(path, note=None, tag=''):
    """Copy the file into backups/<date_time>/ before it changes; note: what is about to change, kept beside it. tag: PUT_BACK for
    the copy made just before a backup is put back."""
    stamp = datetime.datetime.now().strftime('%Y-%m-%d_%H%M%S')
    folder = os.path.join(BACKUPS, stamp + tag)
    n = 2
    while os.path.exists(os.path.join(folder, os.path.basename(path))):     # (never over an earlier backup made the same second)
        folder = os.path.join(BACKUPS, f'{stamp}-{n}{tag}')
        n += 1
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, os.path.basename(path))
    shutil.copy2(path, dst)
    if note:
        try:
            open(dst + NOTE_END, 'w', encoding='utf-8').write(note if isinstance(note, str) else '\n'.join(note))
        except OSError:
            pass
    return dst


def apply(path, edits, expect=None):
    """edits: [('rename', old, new) | ('slots', set_path, {slot: name}) | ('setting', key, lua value or None)]. Backup first; if the edited file no longer
    loads (or loads with new problems in how sets are built), nothing is written. Returns (backup path, [messages]).
    expect: the file's fingerprint when the check-up read it (file_sha); if the file changed since, StaleError and nothing is
    written (Gearswap Lab's idea, 2026-12-22: never write over changes made after the suggestions were worked out)."""
    raw = open(path, 'rb').read()
    if expect and hashlib.sha1(raw).hexdigest() != expect:
        raise StaleError(os.path.basename(path) + ' was changed after the check-up read it')
    crlf = bytes([13, 10]) in raw                       # (the file's own line endings are kept)
    src = open(path, encoding='utf-8', errors='replace').read()
    before = gs_loader.load(path)
    new = src
    done, failed = [], []
    for e in edits:
        try:
            if e[0] == 'rename':
                new = rename(new, e[1], e[2])
                done.append(f'{e[1]} -> {e[2]}')
            elif e[0] == 'rename_key':
                new = rename_key(new, e[1], e[2])
                done.append(f'{e[1]} -> {e[2]}')
            elif e[0] == 'slots':
                new = set_slots(new, e[1], e[2])
                done.append(f'{e[1]}: ' + ', '.join(f'{k} {item_text(v)}' for k, v in e[2].items()))
            elif e[0] == 'add':
                new = add_set(new, e[1], e[2], e[3])
                done.append(f'new set {e[2]}')
            elif e[0] == 'new':
                new = add_new_set(new, e[1], e[2], e[3])
                done.append(f'new set {e[1]}')
            elif e[0] == 'priority':
                new = set_priority(new, e[1], e[2])
                done.append(f'{e[1]}: HP order')
            elif e[0] == 'feature':                    # ('feature', feature, option, value): one option of the features block
                import features
                new = features.set_option(new, e[1], e[2], e[3])
                done.append(features.edit_text(e))
            elif e[0] == 'setting':                    # ('setting', key, Lua value or None = back to the library's default)
                new = set_setting(new, e[1], e[2])
                done.append(setting_text(e[1], e[2]))
        except EditError as x:
            failed.append(str(x))
    if new == src:
        return None, done, failed
    # check the result before writing it
    tmp = path + '.doctor-check.lua'
    open(tmp, 'w', encoding='utf-8').write(new)
    try:
        after = gs_loader.load(tmp)
    finally:
        os.remove(tmp)
    if after.error and not before.error:
        raise EditError("the changed file wouldn't load (" + after.error + ") - nothing was changed")
    if len(after.broken) > len(before.broken):
        raise EditError('the change would break a set - nothing was changed')
    bk = backup(path, done)
    write_safely(path, new, chr(13) + chr(10) if crlf else chr(10))
    return bk, done, failed
