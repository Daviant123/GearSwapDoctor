"""
GSD-Include, GearSwap Doctor's own GearSwap library (GSD_LIBRARY_PROMPT.md): where its files are and how the Doctor installs them.

The library's source is gearcheck\\library (GSD-Include.lua and the gsd\\ folder); the exe carries a copy. install() puts it in GearSwap's
data folder - only when it's missing or older (GSD_VERSION), never over a newer one. Job files and <Name>_<JOB>_rules.lua files are the
player's own and are never touched.
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENTRY = 'GSD-Include.lua'


def folder():
    """The library's source files (the exe's copy when it's the exe)."""
    base = getattr(sys, '_MEIPASS', HERE)
    for f in (os.path.join(base, 'library'), os.path.join(HERE, 'library')):
        if os.path.exists(os.path.join(f, ENTRY)):
            return f
    raise FileNotFoundError('library\\' + ENTRY)


def version_of(text):
    m = re.search(r'GSD_VERSION\s*=\s*(\d+)', text or '')
    return int(m.group(1)) if m else 0


def files(src=None):
    """[(relative path, full path)] of every library file."""
    src = src or folder()
    out = []
    for root, _dirs, names in os.walk(src):
        for n in names:
            if n.endswith('.lua'):
                full = os.path.join(root, n)
                out.append((os.path.relpath(full, src).replace('\\', '/'), full))
    return sorted(out)


def installed_version(gs_data):
    try:
        return version_of(open(os.path.join(gs_data, ENTRY), encoding='utf-8').read())
    except OSError:
        return 0


def install(gs_data=None):
    """Copy the library into GearSwap's data folder when it's missing or older. Returns (installed version, copied files)."""
    import paths
    gs_data = gs_data or paths.gs_data()
    src = folder()
    new = version_of(open(os.path.join(src, ENTRY), encoding='utf-8').read())
    have = installed_version(gs_data)
    if have > new:
        return have, []
    copied = []
    for rel, full in files(src):
        dst = os.path.join(gs_data, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            same = open(dst, encoding='utf-8').read() == open(full, encoding='utf-8').read()
        except OSError:
            same = False
        if not same:
            shutil.copyfile(full, dst)
            copied.append(rel)
    return new, copied
