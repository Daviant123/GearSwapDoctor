"""
GearSwap Doctor: a Rune Fencer's sets (his "do all the vanguard and gsd fixes", 2026-12-31, from the research in
reports\\Rune Fencer play for Vanguard.md: BG Wiki's Community Rune Fencer Guide and Dumo's RUN guide, FFXIAH's Destiny's Device
thread). Check-up problems of kind 'runset', read from the file only (nothing is changed; Build a set fills a set):

  ward set     Vallation / Valiance (or the enmity set the GSD library falls back to) keeps damage taken at -50 %: a player died
               casting Valiance in an ability set with no damage-taken gear (FFXIAH #3661370)
  SIRD         the interruption set reaches 102 % with the 10 % from 5/5 merits
  Fast Cast    the Fast Cast set reaches 80 % from gear; sets.precast.FC.Inspiration for when Vallation / Valiance is up
  enmity       the enmity set's Enmity+ from the item text (+90 is the guides' middle)
  HP floor     a precast / midcast set with far less HP than the idle set cuts your HP every time it goes on ("Fast Cast set HP sets the
               floor", Dumo): 200 HP is the line
  pieces       the piece that boosts each ability in its set (Runeist Coat in Vallation / Valiance, Runeist Mitons in Gambit, Futhark Boots
               in Rayke, Futhark Coat in Liement / Elemental Sforzo, Futhark Mitons in Swordplay, Erilaz Galea in Vivacious Pulse) - only
               pieces he owns; and pieces that do nothing where they are: Evasionist's Cape only in the Embolden ability set, Runeist Bottes
               in the Pflug ability set (they count when the spell / the enemy's action lands, not when the ability is used)
  gear         Platinum Moogle Belt in an idle set ("HP ping pong"), Gelatinous Ring or Null Masque in a magic set
  missing      a Vivacious Pulse set, a Lunge set (both used by the library when they exist)
"""
import re
from string import capwords

KIND = 'runset'
WARD_DT = 50                   # (-50 % each kind of damage taken: the cap)
SIRD_CAP = 102
FC_CAP = 80
ENMITY_MID = 90
HP_FLOOR = 200

# ability -> the pieces that boost it (full names as res/items.lua has them, any +n)
PIECES = {
    'Vallation': ('runeist coat', "ogma's cape"), 'Valiance': ('runeist coat', "ogma's cape"),
    'Gambit': ('runeist mitons',), 'Rayke': ('futhark boots',), 'Liement': ('futhark coat',), 'Elemental Sforzo': ('futhark coat',),
    'Swordplay': ('futhark mitons',), 'Vivacious Pulse': ('erilaz galea',),
}
NO_USE = (('Embolden', "evasionist's cape", "it counts when the boosted spell lands, not when you use Embolden: put it in sets.buff.Embolden"),
          ('Pflug', 'runeist bottes', "Pflug+ counts when the enemy's action lands, not when you use Pflug (Dumo: not worth using)"))


def _parts(path):
    return [p for p in re.split(r"\.|\[\s*[\"']|[\"']\s*\]", path) if p]


def _find(loaded, *paths):
    by = {s['path'].replace("'", '"'): s for s in loaded.sets}
    for p in paths:
        s = by.get(p.replace("'", '"'))
        if s:
            return s
    return None


def _full(name, items):
    f = items.find(name) if name else []
    return (f[0]['enl'] if f else str(name or '')).lower()      # (the long name: "Plat. Mog. Belt" is platinum moogle belt)


def _names(s, items):
    return [_full(g.get('name'), items) for g in s['gear'].values() if str(g.get('name', '')).lower() not in ('', 'empty', 'none')]


def _has(s, items, key):
    return any(n.startswith(key) for n in _names(s, items))


def _owned(key, items, bags):
    if not bags:
        return False
    ids = {it['id'] for it in items.by_id.values() if it['enl'].lower().startswith(key)}
    return any(i in ids and int(n) > 0 for b, c in bags.items() if isinstance(c, dict) for i, n in c.items())


def _numbers(s, items, data):
    import healing
    import pld
    return pld.numbers(healing.set_to_gear(s['gear'], items, data))


def _p(sets_, item, detail, make=None):
    out = {'kind': KIND, 'item': item, 'slot': '', 'sets': sets_, 'fix': None, 'detail': detail}
    if make:
        out['to_make'], out['make'] = [make], 'Make ' + make + ' (Build a set can fill it from your gear)'
        out['sets'] = []
    return out


def problems(loaded, job, items, data=None, bags=None):
    """Check-up problems (kind 'runset') for a Rune Fencer's file; [] for any other job."""
    if (job or '').upper() != 'RUN' or loaded.error:
        return []
    if data is None:
        import healing
        data = healing.ItemData()
    out = []
    # ---- the ward set keeps damage taken capped
    ward = _find(loaded, 'sets.precast.JA.Valiance', 'sets.precast.JA.Vallation', 'sets.precast.JA["Valiance"]', 'sets.precast.JA["Vallation"]')
    ward = ward or _find(loaded, 'sets.precast.JA.Enmity', 'sets.Enmity')
    if ward:
        n = _numbers(ward, items, data)
        if n['phys'] < WARD_DT or n['magic'] < WARD_DT:
            out.append(_p([ward['path']], 'Ward set damage taken',
                          f"Vallation / Valiance go on in this set, and it has physical -{n['phys']:.0f} % / magic -{n['magic']:.0f} % damage taken. "
                          f"Keep both at -{WARD_DT} %: a Rune Fencer died casting Valiance in an ability set with no damage-taken gear."))
    # ---- interruption
    sird = _find(loaded, 'sets.midcast.SIRD')
    if sird:
        n = _numbers(sird, items, data)
        if n['sird'] < SIRD_CAP:
            out.append(_p([sird['path']], 'Interruption',
                          f"spells are interrupted {SIRD_CAP - n['sird']:.0f} % of the time: {n['sird']:.0f} % with your merits, {SIRD_CAP} % stops it."))
    # ---- Fast Cast
    fc = _find(loaded, 'sets.precast.FC')
    if fc:
        n = _numbers(fc, items, data)
        if n['fast'] < FC_CAP:
            out.append(dict(_p([fc['path']], 'Fast Cast', f"{n['fast']:.0f} % Fast Cast from gear; the guides cap {FC_CAP} % from gear alone "
                                                          "(Inspiration and Futhark Trousers add more, but only while Vallation / Valiance is up)."), level='info'))
        if not _find(loaded, 'sets.precast.FC.Inspiration'):
            out.append(dict(_p([], 'Inspiration Fast Cast set',
                               "worn instead of your Fast Cast set while Vallation or Valiance is up (Inspiration merits give Fast Cast then, "
                               "+12 % each with Futhark Trousers): the slots it frees can hold damage taken or HP.", make='sets.precast.FC.Inspiration'), level='info'))
    # ---- enmity
    enm = _find(loaded, 'sets.precast.JA.Enmity', 'sets.Enmity', 'sets.midcast.Enmity')
    if enm:
        n = _numbers(enm, items, data)
        if n['enmity'] < ENMITY_MID:
            out.append(dict(_p([enm['path']], 'Enmity', f"Enmity +{n['enmity']:.0f} from the item text; the guides' sets have +{ENMITY_MID} (middle) "
                                                       "to +121 (high), damage taken still capped."), level='info'))
    # ---- HP floor: swap sets far below the idle set
    idle = _find(loaded, 'sets.idle')
    if idle:
        ihp = _numbers(idle, items, data)['hp']
        low = []
        for s in loaded.sets:
            p = _parts(s['path'])
            # (Fast Cast and spell sets: weapon skill / Lunge sets are for damage and go on for a moment)
            if len(p) > 2 and ((p[1] == 'precast' and p[2] == 'FC') or p[1] == 'midcast') and s['gear']:
                hp = _numbers(s, items, data)['hp']
                if ihp - hp > HP_FLOOR:
                    low.append(s['path'])
        if low:
            out.append(dict(_p(low[:12], 'HP drops',
                               f"these sets have over {HP_FLOOR} HP less than your idle set (+{ihp:.0f}): every time one goes on, your HP is cut to its max "
                               "and doesn't come back when the max goes up again. \"Fast Cast set HP sets the floor for the other sets\" (Dumo)."), level='info'))
    # ---- the piece that boosts each ability, and pieces that do nothing where they are
    for ab, keys in PIECES.items():
        s = _find(loaded, f'sets.precast.JA.{ab}', f'sets.precast.JA["{ab}"]')
        if not s:
            continue
        miss = [k for k in keys if not _has(s, items, k) and _owned(k, items, bags)]
        if miss:
            out.append(dict(_p([s['path']], f'{ab} set', f"you own {' and '.join(capwords(m) for m in miss)}, which boosts {ab}, but this set doesn't wear it."), level='info'))
    for ab, key, why in NO_USE:
        s = _find(loaded, f'sets.precast.JA.{ab}', f'sets.precast.JA["{ab}"]')
        if s and _has(s, items, key):
            elsewhere = any(_has(x, items, key) for x in loaded.sets if x is not s)
            if not elsewhere or ab == 'Pflug':
                out.append(dict(_p([s['path']], f'{capwords(key)} in the {ab} set', f'does nothing there: {why}.'), level='info'))
    # ---- gear that works against the set
    for s in loaded.sets:
        p = [x.lower() for x in _parts(s['path'])]
        names = _names(s, items)
        if len(p) > 1 and p[1] == 'idle' and any(n.startswith('platinum moogle belt') for n in names):
            out.append(dict(_p([s['path']], 'Platinum Moogle Belt in idle',
                               '"will ALWAYS make your HP ping pong" (its HP +10 % comes and goes with your HP): keep it out of idle sets.'), level='info'))
        if any(w in ('mdt', 'magic', 'meva', 'magical') for w in p):
            bad = [n for n in names if n.startswith('gelatinous ring') or n.startswith('null masque')]
            if bad:
                out.append(dict(_p([s['path']], 'Magic set', f"{', '.join(capwords(b) for b in bad)}: Gelatinous Ring raises magic damage taken and Null Masque "
                                                             "loses Magic Evasion; both work against a magic set (Dumo)."), level='info'))
    # ---- sets the library uses when they exist
    if not _find(loaded, 'sets.precast.JA["Vivacious Pulse"]', 'sets.precast.JA.VivaciousPulse'):
        out.append(dict(_p([], 'Vivacious Pulse set', 'Vivacious Pulse heals more with Divine magic skill and Erilaz Galea; with no set it goes on in the '
                                                       'enmity set.', make='sets.precast.JA["Vivacious Pulse"]'), level='info'))
    if not _find(loaded, 'sets.precast.JA.Lunge'):
        out.append(dict(_p([], 'Lunge set', 'Lunge and Swipe are magic damage (they can magic burst): Magic Atk. Bonus, magic accuracy, Orpheus\'s Sash.',
                           make='sets.precast.JA.Lunge'), level='info'))
    return out
