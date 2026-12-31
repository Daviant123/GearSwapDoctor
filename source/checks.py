"""
GearSwap Doctor: what's wrong with the gear in a GearSwap file.

  unknown    the name isn't an item at all (a typo, or an old name) - with the closest real item names
  slot       the item can't go in that slot (a ring in an earring slot ...)
  job        the job this file is for can't wear it
  missing    the character doesn't have it anywhere
  stored     the character has it, but not in the inventory or a Mog Wardrobe - GearSwap can't equip it from there
  broken     a set is used but never made / the file doesn't load (from gs_loader)

The character's bags come from Steward's saved copy (addons/Steward/data/chars/<Name>.lua, kept up to date by
Steward whenever the bags change). Reads only.
"""
import difflib
import os
import re

import lupa

import paths

HERE = os.path.dirname(os.path.abspath(__file__))
WINDOWER = paths.WINDOWER or os.path.normpath(os.path.join(HERE, '..', '..', '..'))

JOBS = {'WAR': 1, 'MNK': 2, 'WHM': 3, 'BLM': 4, 'RDM': 5, 'THF': 6, 'PLD': 7, 'DRK': 8, 'BST': 9, 'BRD': 10, 'RNG': 11,
        'SAM': 12, 'NIN': 13, 'DRG': 14, 'SMN': 15, 'BLU': 16, 'COR': 17, 'PUP': 18, 'DNC': 19, 'SCH': 20, 'GEO': 21,
        'RUN': 22}
# the game's slot numbers; an earring / ring may go in either of its two slots
SLOT_BITS = {'main': [0], 'sub': [1], 'range': [2], 'ammo': [3], 'head': [4], 'body': [5], 'hands': [6], 'legs': [7],
             'feet': [8], 'neck': [9], 'waist': [10], 'ear1': [11, 12], 'ear2': [11, 12], 'ring1': [13, 14],
             'ring2': [13, 14], 'back': [15]}
EQUIP_BAGS = {'inventory', 'wardrobe', 'wardrobe2', 'wardrobe3', 'wardrobe4', 'wardrobe5', 'wardrobe6', 'wardrobe7',
              'wardrobe8',
              'stored'}       # (not a real bag: load_bags adds it with USE_STORED on, everything he has put away - 2.80.0)
STORED = 'stored'
# "Use my stored gear too" (his ask 2026-12-31): sets are also built from what is in the Mog House, Satchel / Sack / Case and on Porter slips.
# Off by default: GearSwap can't put those pieces on until he takes them out (take_out lists them).
USE_STORED = False
SKIP_NAMES = {'empty', '', 'none', 'remove'}


_SIDES = None


def ear_sides():
    """{item id: 'ear2' / 'ear1'}: earrings whose text is all "Right ear:" / "Left ear:" (JSE earrings: Azimuth Earring +1 gives its
    Geomancy skill only in the right ear - his GEO sets had it in the left, 2026-12-07)."""
    global _SIDES
    if _SIDES is None:
        _SIDES = {}
        path = os.path.join(WINDOWER or '', 'res', 'item_descriptions.lua')
        if os.path.exists(path):
            pat = re.compile(r'\s*\[(\d+)\] = \{id=\d+,en="(Right|Left) ear:')
            for line in open(path, encoding='utf-8', errors='replace'):
                m = pat.match(line)
                if m:
                    _SIDES[int(m.group(1))] = 'ear2' if m.group(2) == 'Right' else 'ear1'
    return _SIDES


class Items:
    """The game's item list (Windower's res/items.lua): names -> ids, slots, jobs."""
    def __init__(self, path=None):
        path = path or os.path.join(WINDOWER, 'res', 'items.lua')
        self.by_id = {}
        self.by_name = {}
        pat = re.compile(r'^\s*\[(\d+)\] = \{(.*)\},?\s*$')
        for line in open(path, encoding='utf-8'):
            m = pat.match(line)
            if not m:
                continue
            body = m.group(2)
            cat = re.search(r'category="(\w+)"', body)
            if not cat or cat.group(1) not in ('Armor', 'Weapon'):
                continue
            en = re.search(r'(?:^|,)en="([^"]*)"', body)
            enl = re.search(r'(?:^|,)enl="([^"]*)"', body)
            if not en:
                continue
            iid, en, enl, rest = int(m.group(1)), en.group(1), enl.group(1) if enl else en.group(1), body
            f = dict(re.findall(r'(\w+)=(\d+)', rest))
            at = re.search(r'ammo_type="(\w+)"', body)
            it = {'id': iid, 'en': en, 'enl': enl, 'jobs': int(f.get('jobs', 0)), 'slots': int(f.get('slots', 0)),
                  'level': int(f.get('level', 0)), 'ammo_type': at.group(1) if at else None}
            self.by_id[iid] = it
            for n in (en.lower(), enl.lower()):
                self.by_name.setdefault(n, []).append(it)
        self.names = sorted({it['en'] for it in self.by_id.values()})

    def find(self, name):
        return self.by_name.get(name.lower(), [])

    def close(self, name, n=3):
        """The closest real item names (searching the long names too: "Hashishin Vasmak +3" -> "Hashi. Basmak +3")."""
        if not hasattr(self, '_low'):
            self._low = {}
            for it in self.by_id.values():
                self._low.setdefault(it['en'].lower(), it['en'])
                self._low.setdefault(it['enl'].lower(), it['en'])
        out = []
        for m in difflib.get_close_matches(name.lower(), list(self._low), n=n * 2, cutoff=0.75):
            if self._low[m] not in out:
                out.append(self._low[m])
        return out[:n]


def _findall_bags(character):
    """{bag: {item id: count}} from the findAll addon's saved copy (addons/findAll/data/<Name>.lua), which most players
    have - for the stand-alone GearSwap Doctor on PCs without Steward."""
    path = os.path.join(WINDOWER, 'addons', 'findAll', 'data', character + '.lua')
    if not os.path.exists(path):
        return None
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    try:
        t = L.execute(open(path, encoding='utf-8', errors='replace').read())
    except Exception:
        return None
    out = {}
    if t is None:
        return out
    for bag, items in t.items():
        if lupa.lua_type(items) != 'table':
            continue
        b = str(bag).replace(' ', '')
        content = {}
        for k, v in items.items():
            try:
                content[int(k)] = int(v)
            except (TypeError, ValueError):
                pass
        out[b] = content
    out['_time'] = int(os.path.getmtime(path))
    out['_source'] = 'findAll'
    return out


STALE_AFTER = 3 * 86400     # (as the "Your bags were saved ... ago" card)


def newer_findall(character, path, t=None):
    """findAll's copy when it was saved more than 3 days after the Steward (or xigear) file at path, else None (2026-12-26). Somebody who
    stopped using Steward kept its old file, and it won over findAll's fresh list for good. While Steward is loaded its file is never that
    far behind. The files' own dates are compared, so a Windower folder copied to another PC doesn't make an old findAll file look new."""
    fa = os.path.join(WINDOWER, 'addons', 'findAll', 'data', character + '.lua')
    try:
        saved = max(os.path.getmtime(path), float((t.time if t is not None else 0) or 0))
        if os.path.getmtime(fa) - saved <= STALE_AFTER:
            return None
    except (OSError, TypeError, ValueError):
        return None
    bags = _findall_bags(character)
    return bags if bags and any(bags.get(b) for b in EQUIP_BAGS) else None      # (an empty or unreadable copy never wins)


def source_words(source):
    """'saved by findAll' for a bags' _source; just 'saved' when it isn't known (a check-up made before 2.68.0)."""
    return {'Steward': 'saved by Steward', 'findAll': 'saved by findAll', 'xigear': 'from your xigear export'}.get(source, 'saved')


def load_bags(character, steward_chars=None):
    """_load_bags, and what is put away: '_slips' [(item id, 'slip 15')]; with USE_STORED on also the bag 'stored', whose copies and augments then
    count like the ones he can wear (LAST_COUNTS, LAST_AUGS). plain(bags) leaves it out again."""
    global LAST_AUGS, LAST_WORN_AUGS, LAST_WORN, LAST_STORED_AUGS, LAST_STORED
    LAST_STORED_AUGS = {}
    out = _load_bags(character, steward_chars)
    LAST_WORN_AUGS, LAST_WORN = LAST_AUGS, dict(LAST_COUNTS)
    if not out:
        return out
    if not LAST_STORED:                       # (findAll's copy: its slips are bags called "slip 15")
        for bag, content in out.items():
            if _away_bag(bag):
                for iid in content:
                    LAST_STORED.setdefault(iid, []).append(_away_word(bag))
    out['_slips'] = [(iid, w) for iid, where in LAST_STORED.items() for w in where if w.startswith('slip ')]
    if not USE_STORED:
        return out
    away = {}
    for bag, content in out.items():
        if _away_bag(bag):
            for iid, n in content.items():
                away[iid] = away.get(iid, 0) + int(n)
    for iid, w in out['_slips']:
        away.setdefault(iid, 1)
    out[STORED] = away
    for iid, n in away.items():
        LAST_COUNTS[iid] = LAST_COUNTS.get(iid, 0) + n
    LAST_AUGS = {iid: list(c) for iid, c in LAST_WORN_AUGS.items()}
    for iid, copies in LAST_STORED_AUGS.items():
        have = LAST_AUGS.setdefault(iid, [])
        have.extend(a for _w, a in copies if a not in have)
    LAST_UNREAD.update(LAST_STORED_UNREAD)
    return out


def _away_bag(bag):
    return bag in BAG_NAMES or re.fullmatch(r'slip\d+', str(bag)) is not None


def _away_word(bag):
    return BAG_NAMES.get(bag) or re.sub(r'slip0*(\d+)', r'slip \1', str(bag))


def plain(bags):
    """The bags as they are, without 'stored': for what is about where a piece is, not what he owns."""
    return {b: c for b, c in bags.items() if b != STORED} if bags else bags


def _stored_augs(t):
    """LAST_STORED_AUGS / LAST_STORED_UNREAD: the augments of the copies he has put away."""
    global LAST_STORED_AUGS
    LAST_STORED_AUGS = {}
    LAST_STORED_UNREAD.clear()
    for bag, items in (t.augs.items() if t is not None and t.augs is not None else ()):
        if not _away_bag(str(bag)) or not items:
            continue
        for iid, copies in items.items():
            for c in copies.values():
                a = [str(x) for x in c.values()]
                if a and all(x.startswith('Raw:') for x in a):
                    LAST_STORED_UNREAD.add(int(iid))
                elif a:
                    LAST_STORED_AUGS.setdefault(int(iid), []).append((_away_word(str(bag)), a))


def _has_augs(copy, goal):
    want = [_same_augment(a) for a in goal if a and str(a) != 'none']
    mine = [_same_augment(a) for a in copy]
    return all(w in mine for w in want)


_NAME_IDS = {}


def ids_of(name):
    """Every item id with this name (an Ultimate Weapon has one per stage)."""
    if not _NAME_IDS:
        for n, its in Items().by_name.items():
            _NAME_IDS[n] = sorted({it['id'] for it in its})
    return _NAME_IDS.get((name or '').lower(), [])


def stored_only(name, augments=None):
    """He owns this piece (this augmented copy of it) but has it put away."""
    ids = ids_of(name)
    if not any(i in LAST_STORED for i in ids):
        return False
    if not any(LAST_WORN.get(i) for i in ids):
        return True
    copies = [c for i in ids for c in LAST_WORN_AUGS.get(i, [])]
    return bool(augments and copies and not any(_has_augs(c, augments) for c in copies)
                and any(_has_augs(a, augments) for i in ids for _w, a in LAST_STORED_AUGS.get(i, [])))


def take_out(sets, items):
    """{item name: ['Mog Safe', 'slip 15']} - what these sets ([{slot: name or {'name', 'augments'}}]) name that he owns but can't wear yet. For
    the character load_bags read last. A second ring he has put away counts, and so does the copy with the set's augments."""
    out = {}
    for gear in sets:
        need = {}
        for g in gear.values():
            name = g.get('name') if isinstance(g, dict) else g
            if not name or name.lower() in SKIP_NAMES:
                continue
            need[name.lower()] = need.get(name.lower(), 0) + 1
            ids = {it['id'] for it in items.find(name)}          # (listed twice when its short and long names are the same)
            places = [w for i in ids for w in LAST_STORED.get(i, [])]
            if not places:
                continue
            worn = sum(LAST_WORN.get(i, 0) for i in ids)
            goal = (g.get('augments') if isinstance(g, dict) else None) or []
            if worn >= need[name.lower()]:
                copies = [c for i in ids for c in LAST_WORN_AUGS.get(i, [])]
                match = [w for i in ids for w, a in LAST_STORED_AUGS.get(i, []) if _has_augs(a, goal)]
                if not goal or not copies or any(_has_augs(c, goal) for c in copies) or not match:
                    continue
                places = match
            out[items.find(name)[0]['en']] = sorted(set(places))
    return out


def _load_bags(character, steward_chars=None):
    """{bag: {item id: count}} from Steward's saved copy (or findAll's), or None when there isn't one.
    LAST_PROFILE / LAST_AUGS / LAST_STORED / LAST_RANKED / LAST_UNREAD / LAST_COUNTS start empty for each character (2026-12-19, lane S's
    #25: a character with no Steward file - findAll's copy, none, no bags in it, or a file that can't be read - kept the previous
    character's profile, Blue Mage spells, merits, master levels, augments and ranks). LAST_RAW_AWARE too."""
    global LAST_AUGS, LAST_RANKED, LAST_PROFILE, LAST_STORED, LAST_COUNTS, LAST_RAW_AWARE, LAST_STORED_AUGS
    LAST_PROFILE, LAST_AUGS, LAST_STORED, LAST_RANKED, LAST_COUNTS, LAST_RAW_AWARE = {}, {}, {}, False, {}, False
    LAST_UNREAD.clear()
    LAST_STORED_UNREAD.clear()
    folder = steward_chars or os.path.join(WINDOWER, 'addons', 'Steward', 'data', 'chars')
    path = os.path.join(folder, character + '.lua')
    if not os.path.exists(path) and not steward_chars:
        # (no Steward file: an xigear export he imported on My gear, 2026-12-09 - xigear_import.py writes it in Steward's form)
        path = os.path.join(paths.DATA, 'imported_chars', character + '.lua')
    if not os.path.exists(path):
        out = None if steward_chars else _findall_bags(character)
        _count_copies(out)
        return out
    L = lupa.LuaRuntime(unpack_returned_tuples=True)
    t = L.execute(open(path, encoding='utf-8').read())
    out = {}
    fresh = None if steward_chars else newer_findall(character, path, t)
    if fresh is None and (t is None or t.bags is None):
        _count_copies(out)
        return out
    if fresh is not None:
        # (an old Steward file: what he owns comes from findAll; levels, merits, nation and the augments of gear he still has - which
        # findAll doesn't save - from the old file. LAST_RANKED / LAST_RAW_AWARE stay off: new gear with no saved rank isn't rank 0)
        _count_copies(fresh)
        if t is not None:
            fresh['_old_file'] = int(t.time or 0) or int(os.path.getmtime(path))
            fresh['_old_from'] = 'xigear' if str(t.source or '') == 'xigear export' else 'Steward'
            if t.nation is not None:
                fresh['_nation'] = NATIONS.get(int(t.nation))
            try:
                LAST_PROFILE = _profile_of(t)
            except Exception:
                LAST_PROFILE = {}
            try:
                LAST_AUGS = {iid: a for iid, a in _augs_of(t, all_bags=True).items() if iid in LAST_COUNTS}
            except Exception:
                LAST_AUGS = {}
        return fresh
    for bag, items in t.bags.items():
        out[str(bag)] = {int(k): int(v) for k, v in items.items()} if items else {}
    _count_copies(out)
    out['_time'] = int(t.time or 0)
    out['_source'] = 'xigear' if str(t.source or '') == 'xigear export' else 'Steward'
    if t.nation is not None:                   # (Steward 1.2.2+: 0 San d'Oria, 1 Bastok, 2 Windurst)
        out['_nation'] = NATIONS.get(int(t.nation))
    try:                                       # (Steward 1.2.3+: levels, job points, merits, master levels, race, Mastery Rank, a BLU's spells)
        LAST_PROFILE = _profile_of(t)
    except Exception:
        LAST_PROFILE = {}
    try:                                       # (gear put away: Mog House bags, Satchel/Sack/Case, Porter slips - owned, but not wearable now)
        LAST_STORED = _stored_of(t)
    except Exception:
        LAST_STORED = {}
    try:
        _stored_augs(t)
    except Exception:
        LAST_STORED_AUGS = {}
    try:                                       # (the augments in the same file: wsdist_runner picks a weapon's rank by them, "Path: A" -> Tizona R15)
        LAST_AUGS = _augs_of(t)
    except Exception:
        LAST_AUGS = {}
    # (Steward 1.2.1+ saves an Odyssey piece's rank: then a ranked piece with nothing saved is rank 0, not the best rank)
    LAST_RANKED = any(str(a).startswith('Rank:') for copies in LAST_AUGS.values() for c in copies for a in c)
    # (... but only a Steward 1.2.3+ file says so for sure: 1.2.3 is the first that reads Odyssey / Unity ranks from the item's bytes and
    # writes "Raw: ..." for data it can't read - and the first that saves the profile. 1.2.1 / 1.2.2 saved a rank only where Windower could
    # read one (Ultimate weapons), and an xigear import has no Raw lines: there a maxed Gazu Bracelets +1 has nothing saved too - 2026-12-19)
    LAST_RAW_AWARE = t.profile is not None and str(t.source or '') != 'xigear export'
    return out


def _count_copies(bags):
    """LAST_COUNTS: how many of each item he has where GearSwap can equip it (inventory + wardrobes)."""
    global LAST_COUNTS
    LAST_COUNTS = {}
    for bag, content in (bags or {}).items():
        if bag in EQUIP_BAGS:
            for iid, n in (content or {}).items():
                LAST_COUNTS[iid] = LAST_COUNTS.get(iid, 0) + int(n)


# {item id: [[augment, ...], ...]} of the character whose bags were read last (load_bags). wsdist_runner.plan_ws reads it: plan_ws is
# always called right after load_bags for the same character, and has no character of its own.
LAST_AUGS = {}
# {item id: copies in the inventory and wardrobes} of the same character (2026-12-18, TP1/S1: two of the same ring or earring in one set only
# when he has two - wsdist_runner.two_ok)
LAST_COUNTS = {}
LAST_RANKED = False
# the same file marks the gear whose rank it couldn't read (Steward 1.2.3+; not an older Steward or an xigear import): only then is a ranked
# piece with nothing saved rank 0 for sure (wsdist_runner._copies)
LAST_RAW_AWARE = False
LAST_PROFILE = {}
LAST_STORED = {}
# the same for the copies he can wear now / has put away, whatever USE_STORED says: {id: count}, {id: [augments]}, {id: [(where, augments)]}
LAST_WORN, LAST_WORN_AUGS, LAST_STORED_AUGS, LAST_STORED_UNREAD = {}, {}, {}, set()
LAST_UNREAD = set()        # (item ids whose rank Steward couldn't read)
BAG_NAMES = {'safe': 'Mog Safe', 'safe2': 'Mog Safe 2', 'storage': 'Storage', 'locker': 'Mog Locker', 'satchel': 'Mog Satchel',
             'sack': 'Mog Sack', 'case': 'Mog Case'}


def _profile_of(t):
    """{'levels', 'jp', 'merits', 'ml', 'race', 'mastery', 'blu'} from Steward's saved copy ({} for an older Steward)."""
    pr = t.profile if t is not None else None
    if pr is None:
        return {}
    def d(x):
        return {str(k): int(v) for k, v in x.items()} if x is not None else {}
    return {'levels': d(pr.levels), 'jp': d(pr.jp), 'merits': d(pr.merits), 'ml': d(pr.ml) if pr.ml is not None else None,
            'race': str(pr.race) if pr.race is not None else None, 'mastery': int(pr.mastery) if pr.mastery is not None else None,
            'blu': [int(v) for v in pr.blu.values()] if pr.blu is not None else None}


def _stored_of(t):
    """{item id: ['Mog Safe', 'slip 12', ...]}: where his gear that isn't in the inventory or wardrobes is."""
    out = {}
    if t is None:
        return out
    for bag, items in (t.bags.items() if t.bags is not None else []):
        b = str(bag)
        if b in EQUIP_BAGS or not items:
            continue
        for iid in items.keys():
            out.setdefault(int(iid), []).append(BAG_NAMES.get(b, b))
    if t.slips is not None:
        nums = slip_numbers()
        for sid, ids in t.slips.items():
            for iid in ids.values():
                out.setdefault(int(iid), []).append(f'slip {nums.get(int(sid), sid)}')
    return out


_SLIPS = None


def slip_numbers():
    """{slip item id: its number} from Windower's res/slips.lua (Storage Slip 12 -> 12)."""
    global _SLIPS
    if _SLIPS is None:
        _SLIPS = {}
        try:
            text = open(os.path.join(WINDOWER, 'res', 'slips.lua'), encoding='utf-8').read()
            for n, iid in re.findall(r'\[(\d+)\] = \{id=\d+,en="[^"]*",ja="[^"]*",item_id=(\d+)', text):
                _SLIPS[int(iid)] = int(n)
        except OSError:
            pass
    return _SLIPS


def ml_for(job, default=20):
    """His master level on this job (Steward's profile), else the default (20, what wsdist uses)."""
    ml = (LAST_PROFILE or {}).get('ml')
    if ml and (job or '').upper() in ml:
        return int(ml[(job or '').upper()])
    return default
NATIONS = {0: "San d'Oria", 1: 'Bastok', 2: 'Windurst'}


def _augs_of(t, all_bags=False):
    if not all_bags:
        LAST_UNREAD.clear()
    out = {}
    if t is None or t.augs is None:
        return out
    # (in GearSwap's bag order: inventory, wardrobe, wardrobe 2 ... Lua hands them out in any order, so 'the first copy' was a different one each time, 2026-12-29)
    for bag, items in sorted(t.augs.items(), key=lambda b: (str(b[0]) not in EQUIP_BAGS, str(b[0]))):
        if (str(bag) not in EQUIP_BAGS and not all_bags) or not items:
            continue
        for iid, copies in items.items():
            for c in copies.values():
                a = [str(x) for x in c.values()]
                if a and all(x.startswith('Raw:') for x in a):     # (Steward 1.2.3: data it couldn't read: rank unknown, not augments)
                    if not all_bags:
                        LAST_UNREAD.add(int(iid))
                    continue
                have = out.setdefault(int(iid), [])
                if a and a not in have:
                    have.append(a)
    return out


def load_augments(character, steward_chars=None, all_bags=None):
    """{item id: [[augment, ...], ...]}: the augments on his own gear in the inventory and wardrobes, as Steward saved them (Steward 1.2.0+, 2026-11-13).
    USE_STORED on: of the pieces he has put away too. {} when the saved copy has none (an older Steward, or findAll's copy): then only the augments his GearSwap files name are known."""
    folder = steward_chars or os.path.join(WINDOWER, 'addons', 'Steward', 'data', 'chars')
    path = os.path.join(folder, character + '.lua')
    out = {}
    if not os.path.exists(path):
        return out
    try:
        t = lupa.LuaRuntime(unpack_returned_tuples=True).execute(open(path, encoding='utf-8').read())
    except Exception:
        return out
    return _augs_of(t, USE_STORED if all_bags is None else all_bags)


def job_of(filename):
    """BLU from Name_BLU.lua / Name_Blu_Gear.lua / BLU.lua; None when the name doesn't say."""
    base = os.path.splitext(os.path.basename(filename))[0]
    for part in reversed(re.split(r'[_\-\s]', base)):
        if part.upper() in JOBS:
            return part.upper()
    return None


_EQ = r'''player\s*\.\s*equipment\s*(?:\.\s*[A-Za-z_]\w*|\[\s*["'][A-Za-z_]\w*["']\s*\])'''
_EQ_TEST = re.compile(_EQ + r'''\s*[=~]=\s*(["'])([^"'\n]+)\1|(["'])([^"'\n]+)\3\s*[=~]=\s*''' + _EQ)


def equipment_tests(loaded):
    """The item names the file compares the worn gear with (player.equipment.neck == "Moonbow Whistle"): [(name, line)]."""
    try:
        src = open(loaded.path, encoding='utf-8', errors='replace').read()
    except (OSError, TypeError, AttributeError):
        return []
    out = []
    for m in _EQ_TEST.finditer(src):
        if src.rfind('--', src.rfind('\n', 0, m.start()) + 1, m.start()) >= 0:      # (a commented-out line)
            continue
        out.append((m.group(2) or m.group(4), src.count('\n', 0, m.start()) + 1))
    return out


def _edits(a, b):
    """Typing mistakes between two names: letters changed, added, dropped or swapped (Hybird / Hybrid = 1)."""
    d = [[i + j if not i or not j else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


_LEAF = re.compile(r'^(.*?)(?:\.([A-Za-z_]\w*)|\[\s*["\']([^"\']*)["\']\s*\])$')


def _split_leaf(path):
    m = _LEAF.match(path)
    return (m.group(1), m.group(2) if m.group(2) is not None else m.group(3)) if m else (None, None)


def set_close(path, made):
    """The set the file probably meant, for a set it uses but never makes (sets.engaged.Hybird -> sets.engaged.Hybrid): a set the file
    does make under the same parent whose last name differs only by capitals, or by one typing mistake in a name of 5+ letters (two in
    10+). Not just any similar set: Cure is not Curaga, DW is not DT."""
    if not path.startswith('sets'):
        return None
    parent, leaf = _split_leaf(path)
    if leaf is None:
        return None
    best = None
    for m in made:
        if m == path:
            continue
        mp, ml = _split_leaf(m)
        if ml is None or mp.lower() != parent.lower():
            continue
        if ml.lower() == leaf.lower():
            return m
        n = min(len(ml), len(leaf))
        allowed = 2 if n >= 10 else 1 if n >= 5 else 0
        e = _edits(ml.lower(), leaf.lower())
        if allowed and e <= allowed and (best is None or e < best[0]):
            best = (e, m)
    return best[1] if best else None


# the long job names GearSwap also loads (<Name>_<long job>.lua, from res.jobs)
LONG_JOBS = {n.lower(): j for j, n in (('WAR', 'Warrior'), ('MNK', 'Monk'), ('WHM', 'White Mage'), ('BLM', 'Black Mage'), ('RDM', 'Red Mage'),
                                       ('THF', 'Thief'), ('PLD', 'Paladin'), ('DRK', 'Dark Knight'), ('BST', 'Beastmaster'), ('BRD', 'Bard'),
                                       ('RNG', 'Ranger'), ('SAM', 'Samurai'), ('NIN', 'Ninja'), ('DRG', 'Dragoon'), ('SMN', 'Summoner'),
                                       ('BLU', 'Blue Mage'), ('COR', 'Corsair'), ('PUP', 'Puppetmaster'), ('DNC', 'Dancer'), ('SCH', 'Scholar'),
                                       ('GEO', 'Geomancer'), ('RUN', 'Rune Fencer'))}
LONG_JOBS.update({k.replace(' ', ''): v for k, v in list(LONG_JOBS.items())})


def _job_mark(part, job):
    """True when this part of a file name is the job's mark: the job itself (cor, RDM), or the job in capitals with extra letters or
    numbers after it (PUPrrrr, BLU2). Not an ordinary word that starts with the same letters (Warp, Corsair, Runes)."""
    if part.upper() == job:
        return True
    if not part.upper().startswith(job) or part.lower() in LONG_JOBS:
        return False
    return part[:3].isupper() or not part[3:].isalpha()


# GearSwap loads <Name>_<JOB>.lua (or <Name>-<JOB>.lua, <JOB>.lua); a file named anything else is never loaded by itself
_NAME_PARTS = re.compile(r'[_\-\s]')


def included_elsewhere(path):
    """True when another file in the folder includes this one (include('MyChar_Common') / require): then it isn't meant to load by itself."""
    base = os.path.splitext(os.path.basename(path))[0].lower()
    folder = os.path.dirname(path) or '.'
    try:
        names = [n for n in os.listdir(folder) if n.lower().endswith('.lua') and n.lower() != base + '.lua']
    except OSError:
        return False
    pat = re.compile(r'''(?:include|require|dofile|loadfile)\s*\(?\s*['"][^'"]*?''' + re.escape(base) + r'''(?:\.lua)?['"]''', re.I)
    for n in names:
        try:
            if pat.search(open(os.path.join(folder, n), encoding='utf-8', errors='replace').read()):
                return True
        except OSError:
            pass
    return False


def file_name_problem(path, character=None):
    """Why GearSwap never loads this file, in plain words, or None. GearSwap loads <Name>_<JOB>.lua (or <Name>-<JOB>.lua, <JOB>.lua);
    <Name>_<JOB>_Gear.lua is the usual include. A job file under any other name (MyBard_PUPrrrrrrrrr.lua, Name_BLU_old.lua) is
    never loaded: changes to it never reach the game. Names with no job in them are left alone (globals, helpers)."""
    base = os.path.splitext(os.path.basename(path))[0]
    parts = [x for x in _NAME_PARTS.split(base) if x]
    if not parts:
        return None
    if len(parts) == 1 and parts[0].upper() in JOBS:
        return None
    if len(parts) == 2 and parts[1].upper() in JOBS:
        return None
    if len(parts) == 3 and parts[1].upper() in JOBS and parts[2].lower() == 'gear':
        return None
    rest = re.split(r'[_\-]', base, maxsplit=1)[1].strip().lower() if re.search(r'[_\-]', base) else ''
    if rest in LONG_JOBS or rest.replace(' ', '') in LONG_JOBS:     # (GearSwap also loads Name_Blue Mage.lua)
        return None
    who = character or parts[0]
    guess = next((j for x in parts[1:] for j in JOBS if _job_mark(x, j)), None)
    if not guess or included_elsewhere(path):
        return None
    real = next((os.path.join(os.path.dirname(path), f'{who}{sep}{guess}.lua') for sep in ('_', '-')
                 if os.path.exists(os.path.join(os.path.dirname(path), f'{who}{sep}{guess}.lua'))), None)
    if real:
        return (f"GearSwap never loads this file when you change job: for {guess} it loads {os.path.basename(real)}. This looks like a "
                f"spare copy - changes made here never reach the game (unless you load it yourself with //gs load)")
    return (f"GearSwap never loads this file when you change job: it only looks for {who}_{guess}.lua. If this is your {guess} file, "
            f"rename it to that (fine as it is if you load it yourself with //gs load)")


def closest_name(items, name):
    """The real name for a misspelled one. A short name whose +1 exists ("Mnbw. Whistle", with "Mnbw. Whistle +1" = Moonbow Whistle +1)
    is that item without the +1 (Moonbow Whistle); otherwise the closest name."""
    for plus in (' +1', ' +2', ' +3'):
        for it in items.find(name + plus):
            base = it['enl'][:-len(plus)] if it['enl'].lower().endswith(plus) else None
            for b in items.find(base) if base else []:
                return b['en']
    close = items.close(name)
    return close[0] if close else None


def extra_end_hint(loaded):
    """For "<eof> expected near 'end'" (one 'end' too many): the error names the LAST end, but the culprit is usually an earlier
    'end' at the start of a line that closes a function while gear code still follows (MyChar_Drg_Gear.lua line 847, 2026-11-28).
    Returns ' - probably the "end" on line N ...' or ''."""
    if "<eof> expected near 'end'" not in (loaded.error or ''):
        return ''
    try:
        lines = open(loaded.path, encoding='utf-8', errors='replace').read().splitlines()
    except (OSError, TypeError, AttributeError):
        return ''
    ends = [i for i, l in enumerate(lines) if l.rstrip() == 'end']
    for i in ends[:-1]:
        # code (not a comment or a blank line) after this end, and before the next 'function' at the start of a line
        for l in lines[i + 1:]:
            s = l.strip()
            if not s or s.startswith('--'):
                continue
            if re.match(r'(local\s+)?function\b', l):
                break
            return (f' - probably the "end" on line {i + 1}: it closes the function above it too early, and the lines after it '
                    f'(line {lines.index(l, i + 1) + 1}: {s[:40]}) are left outside. Delete that "end".')
    return ''


def _same_augment(s):
    """An augment as GearSwap compares it (libs/extdata.lua compare_augments): small letters, only letters, numbers, - and , count."""
    return re.sub(r'[^a-z0-9,-]', '', str(s).lower())


def augment_mismatch(ids, goal, augs=None):
    """His copies' augments [[...], ...] when no copy has every augment the set asks for (GearSwap then equips nothing in that slot), else None.
    None too when it can't be known: no augments saved for the item, or a copy Steward couldn't read."""
    want = [_same_augment(a) for a in goal if a and str(a) != 'none']
    if not want or any(str(a).startswith('System:') for a in goal) or any(i in LAST_UNREAD for i in ids):
        return None
    have = []
    for c in (c for i in ids for c in (LAST_AUGS if augs is None else augs).get(i, [])):
        if c not in have:
            have.append(c)
    if not have or any(all(w in [_same_augment(a) for a in c] for w in want) for c in have):
        return None
    return have


def check(loaded, items, bags, job=None):
    """Problems in one loaded file: [{kind, item, slot, sets: [paths], detail, fix}] - one entry per item and problem."""
    from gs_loader import SLOTS
    job = job or job_of(loaded.name)
    problems = {}

    def add(kind, item, slot, path, detail, fix=None):
        key = (kind, item.lower(), slot if kind == 'slot' else '')
        p = problems.setdefault(key, {'kind': kind, 'item': item, 'slot': slot, 'sets': [], 'detail': detail, 'fix': fix})
        if path not in p['sets']:
            p['sets'].append(path)

    if loaded.error:
        add('broken', loaded.name, '', '', "the file doesn't load - GearSwap can't use it: " + loaded.error + extra_end_hint(loaded))
    for w in loaded.warnings:
        add('broken', loaded.name, '', '', 'part of the file stops early: ' + w)
    made = [s['path'] for s in loaded.sets]
    for b in loaded.broken:
        close = set_close(b['path'], made)
        add('broken', b['path'], '', b['path'], f"{b['path']} is used (line {b['line']}) but never made"
            + (f" - did you mean {close}?" if close else ''))

    where = {}
    if bags:
        for bag, content in bags.items():
            if bag.startswith('_') or bag == STORED:
                continue
            for iid, n in content.items():
                where.setdefault(iid, set()).add(bag)
    slips = {}
    for iid, w in (bags or {}).get('_slips') or ():
        slips.setdefault(iid, []).append(w)

    for s in loaded.sets:
        for key, g in s['gear'].items():
            name = g['name']
            if name.lower() in SKIP_NAMES:
                continue
            slot = SLOTS.get(key.lower(), key.lower())
            found = items.find(name)
            if not found:
                close = closest_name(items, name)
                add('unknown', name, slot, s['path'], "isn't an item" + (f" - did you mean {close}?" if close else ''), fix=close)
                continue
            bits = SLOT_BITS.get(slot, [])
            if bits and not any(it['slots'] & (1 << b) for it in found for b in bits):
                add('slot', name, slot, s['path'], f"can't go in the {slot} slot")
            if slot in ('ear1', 'ear2'):
                side = next((ear_sides()[it['id']] for it in found if it['id'] in ear_sides()), None)
                if side and side != slot:
                    add('slot', name, slot, s['path'], f"works only in the {'right' if side == 'ear2' else 'left'} ear ({side}): in {slot} "
                        f"its stats do nothing - swap the two earrings")
            if job and job in JOBS and not any(it['jobs'] & (1 << JOBS[job]) for it in found):
                add('job', name, slot, s['path'], f"{job} can't wear it")
            if bags is not None:
                locs = set()
                for it in found:
                    locs |= where.get(it['id'], set())
                on_slip = sorted({w for it in found for w in slips.get(it['id'], [])})
                if not locs and on_slip:
                    add('stored', name, slot, s['path'], 'is on Porter ' + ', '.join(on_slip) + ' - take it out at a Porter Moogle')
                elif not locs:
                    add('missing', name, slot, s['path'], "isn't in any of the character's bags")
                elif not (locs & EQUIP_BAGS):
                    add('stored', name, slot, s['path'], 'is in ' + ', '.join(sorted(locs)) +
                        " - GearSwap can only equip from the inventory or a Mog Wardrobe")
                elif g.get('augments'):
                    ids = [it['id'] for it in found if it['id'] in where]
                    have = augment_mismatch(ids, g['augments'], LAST_WORN_AUGS if USE_STORED else None)
                    away = sorted({w for i in ids for w, a in LAST_STORED_AUGS.get(i, []) if _has_augs(a, g['augments'])}) if have else []
                    if away:                       # (the copy the set asks for is his, but put away)
                        add('stored', name, slot, s['path'], 'with the augments this set asks for is in ' + ', '.join(away)
                            + ' - GearSwap can only equip from the inventory or a Mog Wardrobe')
                    elif have:
                        # (the fix: the plain name for the one copy he owns, else the copy with most of what the set asked for)
                        want = {_same_augment(a) for a in g['augments']}
                        mine = max(have, key=lambda c: len(want & {_same_augment(a) for a in c}))
                        put = name if len(have) == 1 else {'name': name, 'augments': list(mine)}
                        problems[('augment', name.lower(), slot, s['path'])] = {
                            'kind': 'augment', 'item': name, 'slot': slot, 'sets': [s['path']], 'edit': ('slots', s['path'], {slot: put}),
                            'fix': 'your own copy (' + ', '.join(mine) + ')',
                            'detail': "the set asks for augments your copy doesn't have, so GearSwap leaves the slot as it was. Asked for: "
                                      + ', '.join(str(a) for a in g['augments'] if a and str(a) != 'none') + '. Yours: ' + ' / '.join(', '.join(c) for c in have)}
    # the file's own gear tests (if player.equipment.neck == "Mnbw. Whistle" then ...): the game reports the item's real name, so a
    # misspelled one never matches and that rule never runs (a BRD's Lullaby timer, 2026-11-28)
    for name, line in equipment_tests(loaded):
        if name.lower() in SKIP_NAMES or items.find(name):
            continue
        close = closest_name(items, name)
        add('unknown', name, '', f'a gear test in the file (line {line})',
            "isn't an item, so the file's test for it never matches" + (f" - did you mean {close}?" if close else ''), fix=close)
    order = {'broken': 0, 'unknown': 1, 'slot': 2, 'job': 3, 'missing': 4, 'stored': 5, 'augment': 6}   # ('setname' / 'ammo': doctor.py adds them)
    return sorted(problems.values(), key=lambda p: (order[p['kind']], p['item'].lower()))


if __name__ == '__main__':
    import sys
    import gs_loader
    items = Items()
    for p in sys.argv[1:]:
        who = os.path.basename(p).split('_')[0].split('-')[0]
        bags = load_bags(who)
        r = gs_loader.load(p)
        probs = check(r, items, bags)
        print(f'== {r.name}: {len(r.sets)} sets, {len(probs)} problems')
        for x in probs:
            print(f"  [{x['kind']}] {x['item']} ({x['slot']}) {x['detail']}  - in {len(x['sets'])} set(s)")
