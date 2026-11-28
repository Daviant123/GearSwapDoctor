"""
GearSwap Doctor updates itself from GitHub (his request 2026-11-28: "when users open up the program they can get the
update from github").

When the exe opens it asks GitHub for the latest release (github.com/Daviant123/GearSwapDoctor/releases/latest). If that
version is newer, the app offers it. "Update now" downloads GearSwap.Doctor.exe next to the running exe, checks its
size (and its SHA-256 when GitHub gives one), then swaps it in. Windows lets a running exe be renamed but not
overwritten: the old one becomes "<name>.old.exe", the new one takes its name and starts, and this one closes. The next
start deletes the .old.exe. If the folder can't be written (e.g. Program Files), or on Linux, or when running from the
source code (his own copy, kept by git), it opens the release page instead.

Nothing here runs by itself: the app calls check() at start (it can be turned off in Settings) and apply() only after the
player's click.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request

REPO = 'Daviant123/GearSwapDoctor'
LATEST = f'https://api.github.com/repos/{REPO}/releases/latest'
PAGE = f'https://github.com/{REPO}/releases/latest'
ASSET = 'GearSwap.Doctor.exe'
FROZEN = getattr(sys, 'frozen', False)


def _ssl_context():
    import ssl
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={'User-Agent': 'GearSwap-Doctor', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as r:
        return r.read()


def version_tuple(text):
    """'v2.44.0' / '2.44' -> (2, 44, 0); anything else -> ()"""
    m = re.search(r'(\d+(?:\.\d+)*)', str(text or ''))
    if not m:
        return ()
    parts = [int(p) for p in m.group(1).split('.')]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def newer(latest, current):
    a, b = version_tuple(latest), version_tuple(current)
    return bool(a) and bool(b) and a > b


def parse_release(data):
    """GitHub's release JSON -> {'version', 'notes', 'page', 'url', 'size', 'sha256'} (url None when there's no exe)."""
    rel = json.loads(data) if isinstance(data, (bytes, str)) else data
    out = {'version': rel.get('tag_name') or rel.get('name') or '', 'notes': rel.get('body') or '',
           'page': rel.get('html_url') or PAGE, 'url': None, 'size': None, 'sha256': None}
    for a in rel.get('assets') or []:
        if a.get('name') == ASSET:
            out['url'] = a.get('browser_download_url')
            out['size'] = a.get('size')
            dig = a.get('digest') or ''
            if dig.startswith('sha256:'):
                out['sha256'] = dig.split(':', 1)[1].lower()
    return out


def check(current, fetch=None):
    """The latest release if it's newer than `current`, else None. Never raises (no internet = no update)."""
    try:
        rel = parse_release((fetch or _get)(LATEST))
    except Exception:
        return None
    return rel if newer(rel['version'], current) else None


def can_replace(exe=None):
    """True when this is the Windows exe and its folder can be written, so apply() can swap it."""
    if exe is None:
        if not FROZEN:
            return False       # running from the source code: git updates it, not this
        exe = sys.executable
    if os.name != 'nt' or not os.path.isfile(exe):
        return False
    return os.access(os.path.dirname(os.path.abspath(exe)), os.W_OK)


def old_name(exe):
    base, ext = os.path.splitext(exe)
    return base + '.old' + (ext or '.exe')


def download(rel, exe, fetch=None, log=print):
    """Download the new exe as '<exe>.new' and check it. Returns its path; raises ValueError if it doesn't match."""
    new = exe + '.new'
    data = (fetch or (lambda u: _get(u, timeout=300)))(rel['url'])
    if rel.get('size') and len(data) != rel['size']:
        raise ValueError(f"the download is {len(data):,} bytes, GitHub says {rel['size']:,}")
    if rel.get('sha256') and hashlib.sha256(data).hexdigest() != rel['sha256']:
        raise ValueError("the download doesn't match GitHub's checksum")
    if not data.startswith(b'MZ'):
        raise ValueError('the download is not a Windows program')
    with open(new, 'wb') as f:
        f.write(data)
    log(f'downloaded {len(data):,} bytes')
    return new


def swap(exe, new):
    """Old exe -> .old.exe, new -> exe's name. Puts the old one back if the second step fails."""
    old = old_name(exe)
    if os.path.exists(old):
        os.remove(old)
    os.replace(exe, old)
    try:
        os.replace(new, exe)
    except OSError:
        os.replace(old, exe)
        raise
    return old


def apply(rel, exe=None, fetch=None, start=True, log=print):
    """Download, check and swap in the new exe, then start it. Returns 'restart' (close this window now) or
    'page' (couldn't replace it here: the release page should be opened instead)."""
    if not rel.get('url') or not can_replace(exe):
        return 'page'
    exe = exe or sys.executable
    new = download(rel, exe, fetch=fetch, log=log)
    try:
        swap(exe, new)
    except OSError as e:
        log(f"couldn't replace the exe ({e})")
        try:
            os.remove(new)
        except OSError:
            pass
        return 'page'
    if start:
        subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True)
    return 'restart'


def clean_old(exe=None):
    """At start: delete the .old.exe the last update left (it may still be closing: try, don't fail)."""
    exe = exe or sys.executable
    try:
        if FROZEN and os.path.exists(old_name(exe)):
            os.remove(old_name(exe))
    except OSError:
        pass


def short_notes(notes, lines=12):
    """The release notes, shortened for a dialog."""
    text = re.sub(r'\*\*Windows:\*\*.*', '', notes or '', flags=re.S).strip()
    out = text.splitlines()[:lines]
    return '\n'.join(out) + ('\n...' if len(text.splitlines()) > lines else '')
