"""A set pasted as text (a player's ask 2026-12-07: "a text paste box where I can just copy and paste a gear set I previously have, so I
don't have to scroll through ... each item one by one on that hover box ... or let it import a set that's being exported from the game,
like //gs export"). Reads any GearSwap set text:

    sets.engaged = {
        main="Naegling", left_ear="Telos Earring",
        head={ name="Herculean Helm", augments={'Accuracy+20',}},
    }

and the files //gs export writes (GearSwap/data/export/<Name> <date>.lua, the same shape). Only the slots; one set (the first one if
several were pasted).
"""
import glob
import os
import re

import gs_loader

# slot = "Item"  /  slot = 'Item'  /  slot = { name = "Item", ... }
_PAIR = re.compile(r'''(?<![\w.])(?:\[\s*["'])?([A-Za-z_][A-Za-z0-9_]*)(?:["']\s*\])?\s*=\s*(?:\{\s*name\s*=\s*)?(["'])(.*?)\2''', re.S)
_ORDER = ('main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs',
          'feet')


def _first_set(text):
    """Only the first set when several were pasted: up to the brace that closes the first '{' after '='."""
    eq = text.find('=')
    start = text.find('{', eq if eq >= 0 else 0)          # (set_combine(sets.engaged, { ... }) too)
    if start < 0 or '=' in text[eq + 1:start]:            # (no set around it, just slot = item lines)
        return text
    depth, i = 0, start
    while i < len(text):
        c = text[i]
        if c in '"\'':                                   # (skip quoted text: an augment may hold a brace)
            j = text.find(c, i + 1)
            i = len(text) if j < 0 else j
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return text[:i + 1]
        i += 1
    return text


def parse(text):
    """{slot: item name} with the library's slot names (ear1, ring2 ...), in slot order. Unknown keys (augments, priority ...) are left out."""
    text = re.sub(r'--[^\n]*', '', text or '')          # (Lua comments)
    found = {}
    for key, _q, val in _PAIR.findall(_first_set(text)):
        slot = gs_loader.SLOTS.get(key.lower())
        val = val.strip()
        if slot and val and slot not in found and val.lower() not in ('empty', ''):
            found[slot] = val
    return {s: found[s] for s in _ORDER if s in found}


def latest_export(gs_data, character=None):
    """The newest file //gs export wrote (for this character when given), or None."""
    files = glob.glob(os.path.join(gs_data, 'export', '*.lua'))
    if character:
        mine = [f for f in files if os.path.basename(f).lower().startswith(character.lower() + ' ')]
        files = mine or files
    return max(files, key=os.path.getmtime) if files else None
