"""
GearSwap Doctor: keeping wsdist current (github.com/IzaKastra/wsdist_beta, Kastra's simulator).

  check()   asks GitHub for the newest change to wsdist (read only, nothing downloaded) - once a day from the app
  update()  downloads the newest source files (not the .exe), then merges them with this copy: the local additions
            (his Blue Magic spells, the shield fix) are kept - a three-way merge (git merge-file) of
            wsdist_upstream (the version last downloaded) -> wsdist (ours) and the new download (theirs).
            A file that can't be merged cleanly keeps our version and is listed.
"""
import json
import os
import shutil
import subprocess
import time
import urllib.request

import paths

HERE = os.path.dirname(os.path.abspath(__file__))
OURS = paths.WSDIST
BASE = paths.WSDIST_BASE
STATE = os.path.join(paths.DATA, 'wsdist_version.json')


def installed():
    """Is wsdist here? (The stand-alone exe downloads it from Kastra's GitHub on first use.)"""
    return os.path.exists(os.path.join(OURS, 'wsdist.py'))


# Small fixes GearSwap Doctor needs in wsdist, made on this PC to the downloaded files (wsdist itself isn't shipped):
#   get_pdif.py - a shield or grip in the sub slot left pdif_base_cap unset ("referenced before assignment")
FIXES = [('get_pdif.py',
          'elif wpn_type_skill=="Scythe":\n        pdif_base_cap = 4.0\n',
          'elif wpn_type_skill=="Scythe":\n        pdif_base_cap = 4.0\n    else:\n'
          '        pdif_base_cap = 3.25 # (GearSwap Doctor: a shield / grip in the sub slot)\n'),
         # a damage taken target: wsdist starts from its best set with no limit and tightens the limit 1 % per round (each
         # round a full search - over 10 minutes for 50 %). GearSwap Doctor hands it a starting set that already has the
         # damage taken asked; then keep that limit from the first round (one search, as fast as without a limit).
         ('wsdist.py',
          '    pdt_thresh_temp = 200 # How much PDT the current new set must have to be accepted. The starting values are high to ensure that the code enters the loop to begin with.\n'
          '    mdt_thresh_temp = 200\n',
          '    pdt_thresh_temp = 200 # How much PDT the current new set must have to be accepted. The starting values are high to ensure that the code enters the loop to begin with.\n'
          '    mdt_thresh_temp = 200\n'
          '    # (GearSwap Doctor: a starting set that already has the damage taken asked keeps it from the first round)\n'
          '    _gsd_p0 = create_player(main_job, sub_job, master_level, starting_gearset, buffs, abilities)\n'
          '    _gsd_p = max(-50, _gsd_p0.stats.get("PDT",0) + _gsd_p0.stats.get("DT",0)) + _gsd_p0.stats.get("PDT2",0) + _gsd_p0.stats.get("DT2",0)\n'
          '    _gsd_m = max(-50, _gsd_p0.stats.get("MDT",0) + _gsd_p0.stats.get("DT",0)) + _gsd_p0.stats.get("MDT2",0) + _gsd_p0.stats.get("DT2",0)\n'
          '    if (pdt_thresh < 0 or mdt_thresh < 0) and _gsd_p <= pdt_thresh and _gsd_m <= mdt_thresh:\n'
          '        pdt_thresh_temp, mdt_thresh_temp = pdt_thresh, mdt_thresh\n'),
         # a blue magic spell: wsdist's own maths has it (cast_spell's "Blue Magic"), but build_set calls every spell that isn't a
         # Quick Draw, a ranged attack or Ninjutsu "Elemental Magic", which has no blue spells (his request 2026-11-07)
         ('wsdist.py',
          '        spell_type = "Ninjutsu"\n    else:\n        spell_type = "Elemental Magic"\n',
          '        spell_type = "Ninjutsu"\n    elif spell_name in globals().get("blu_spell_data", {}):  # (GearSwap Doctor: blue magic, magic.BLUE)\n        spell_type = "Blue Magic"\n'
          '    else:\n        spell_type = "Elemental Magic"\n'),
         # the Kaja weapons (gsd_gear.py): the same weapon skill bonus as their upgrades (BG Wiki, his report 2026-11-07)
         ('weapon_bonus.py',
          '        "Gokotai": {"Blade: Ku": 0.6},\n',
          '        "Gokotai": {"Blade: Ku": 0.6},\n'
          '        "Kaja Katana": {"Blade: Ku": 0.6}, "Kaja Knife": {"Evisceration": 0.5}, "Kaja Lance": {"Impulse Drive": 0.4},  # (GearSwap Doctor)\n'),
         # gear that covers another slot: wsdist only knows the hooded cloaks. A piece GearSwap Doctor read from the game carries the slots it
         # covers ("GSD blocks", a number: head 1, hands 2, legs 4, feet 8; Onca Suit "Cannot equip leggear", his report 2026-12-03), and a set with something in them is refused
         ('wsdist.py',
          '                            if (test_set["body"]["Name"] in ["Cohort Cloak","Cohort Cloak +1","Crepuscular Cloak","Twilight Cloak"]) and (test_set["head"]["Name"]!="Empty"):\n',
          '                            if ((test_set["body"]["Name"] in ["Cohort Cloak","Cohort Cloak +1","Crepuscular Cloak","Twilight Cloak"]) and (test_set["head"]["Name"]!="Empty")) or any(test_set.get(_s, {}).get("Name", "Empty")!="Empty" for _g in test_set.values() for _i, _s in enumerate(("head", "hands", "legs", "feet")) if int(_g.get("GSD blocks", 0)) & (1 << _i)): # (GearSwap Doctor: Onca Suit and the like)\n'),
         # Naegling's weapon skill Attack +1 % per buff on you: wsdist always assumes 13 buffs. GearSwap Doctor counts them from the buffs
         # he picked (wsdist_runner.buff_count, abilities["Naegling buffs"]); without that count wsdist's 13 stays (2026-11-28)
         ('weaponskill_info.py',
          '        ws_atk_modifier = 0.13\n',
          '        ws_atk_modifier = getattr(player, "abilities", {}).get("Naegling buffs", 13) / 100 # (GearSwap Doctor: the buffs that are up)\n')]


def apply_fixes(folder=None):
    """Make GearSwap Doctor's small fixes in a wsdist folder (each only once). Returns the files changed."""
    folder = folder or OURS
    done = []
    for name, old, new in FIXES:
        p = os.path.join(folder, name)
        if not os.path.exists(p):
            continue
        raw = open(p, 'rb').read().decode('utf-8', 'replace')
        crlf = chr(13) + chr(10) in raw
        text = raw.replace(chr(13) + chr(10), chr(10))
        i = text.find(old)
        # (already fixed - by this or by hand: the line after it is an else)
        if new in text or i < 0 or (name == 'get_pdif.py' and text[i + len(old):].lstrip(' ').startswith('else')):
            continue
        text = text.replace(old, new)
        open(p, 'w', encoding='utf-8', newline=chr(13) + chr(10) if crlf else chr(10)).write(text)
        done.append(name)
    return done


REPO = 'IzaKastra/wsdist_beta'
SKIP = ('.exe', '.png', '.ico', '.spec')


def _ssl_context():
    """The trusted certificates to check GitHub with: certifi's list (packed into the exe) - the exe's own Python
    couldn't check GitHub's certificate on some PCs ("unable to get issuer certificate", found 2026-10-30)."""
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': 'GearSwap-Doctor'})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as r:
        return r.read()


def state():
    try:
        return json.load(open(STATE, encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _save(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(st, open(STATE, 'w', encoding='utf-8'), indent=1)


def check():
    """{'sha', 'date', 'message', 'newer': bool} for the newest wsdist change on GitHub."""
    c = json.loads(_get(f'https://api.github.com/repos/{REPO}/commits?per_page=1'))[0]
    st = state()
    info = {'sha': c['sha'], 'date': c['commit']['committer']['date'][:10], 'message': c['commit']['message'].splitlines()[0]}
    info['newer'] = info['sha'] != st.get('sha')
    st['checked'] = int(time.time())
    st['latest'] = info
    _save(st)
    return info


def due():
    """A day since the last check?"""
    return time.time() - state().get('checked', 0) > 24 * 3600


def update(log=print):
    """Download the newest wsdist and merge it in. Returns (merged files, files that kept our version)."""
    info = check()
    tree = json.loads(_get(f'https://api.github.com/repos/{REPO}/git/trees/{info["sha"]}'))['tree']
    files = [t['path'] for t in tree if t['type'] == 'blob' and not t['path'].lower().endswith(SKIP)
             and '/' not in t['path'] and not t['path'].startswith('.')]
    new = BASE + '_new'
    shutil.rmtree(new, ignore_errors=True)
    os.makedirs(new)
    os.makedirs(OURS, exist_ok=True)
    for f in files:
        log('downloading ' + f)
        open(os.path.join(new, f), 'wb').write(_get(f'https://raw.githubusercontent.com/{REPO}/{info["sha"]}/{f}', 60))
    merged, kept = [], []
    for f in files:
        theirs, base, ours = os.path.join(new, f), os.path.join(BASE, f), os.path.join(OURS, f)
        if not os.path.exists(ours) or not os.path.exists(base) or not f.endswith('.py'):
            shutil.copy2(theirs, ours)                       # new file, or data (csv / pkl): take theirs
            merged.append(f)
            continue
        if open(ours, 'rb').read() == open(base, 'rb').read():
            shutil.copy2(theirs, ours)                       # no local change: theirs as it is
            merged.append(f)
            continue
        tmp = ours + '.merge'
        shutil.copy2(ours, tmp)
        try:
            r = subprocess.run(['git', 'merge-file', '-q', tmp, base, theirs], capture_output=True)
        except OSError:                                    # (no git on this PC: keep ours)
            r = None
        if r is not None and r.returncode == 0:
            shutil.move(tmp, ours)
            merged.append(f)
        else:
            os.remove(tmp)
            kept.append(f)
    apply_fixes()
    shutil.rmtree(BASE, ignore_errors=True)
    shutil.move(new, BASE)
    st = state()
    st.update({'sha': info['sha'], 'date': info['date'], 'updated': int(time.time())})
    _save(st)
    return merged, kept
