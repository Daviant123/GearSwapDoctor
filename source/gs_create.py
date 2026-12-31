"""
GearSwap Doctor: a brand new GearSwap file, with recommended sets built from the gear a character owns (his request 2026-10-31: "add a create gearswap ... a new tab and a full suite").

Set names are the common ones (his 64 files that loaded, and Mote's): sets.precast.FC, sets.precast.WS[...], sets.midcast.Cure, sets.engaged, sets.idle, sets.defense.PDT...
so every other tab of the Doctor can work on the result. Two ways to run them:
  Standalone  all the rules are in the file itself: nothing else needed
  Mote        uses Mote-Include, which comes with GearSwap: what most shared files build on
  GSD library uses GSD-Include, GearSwap Doctor's own library (gsd_library installs it next to the file)
Recommended weapon skills are BG Wiki's All Jobs Gear Sets pages. Who judges a set: wsdist (weapon skills, TP), healing.py, idle.py, pup.py, and points here for what none of them cover
(points are my judgement; caps are the game's). It never overwrites a file.
"""
import os
import re

import checks
import fixer
import healing
import idle
import pld
import pup
import rema

ALL_JOBS = list(checks.JOBS)
MAGES = ('WHM', 'BLM', 'GEO', 'SCH', 'SMN', 'BRD')
DW_MAIN, DW_SUB = ('NIN', 'DNC', 'THF', 'BLU'), ('NIN', 'DNC')
SHIELD_JOBS = ('PLD', 'WAR', 'RDM', 'BLU', 'BST', 'DRK', 'THF', 'BRD', 'NIN', 'RUN', 'WHM', 'GEO', 'SCH')
ONE_HANDED = ('Sword', 'Dagger', 'Axe', 'Club', 'Katana')
RANGED_WS = ('Archery', 'Marksmanship')
# a Bard who fights (BG Wiki, 2026-11-28): Savage Blade only with Naegling or Kaja Sword in the main hand; changing main or sub sets TP to 0,
# changing one instrument for another keeps it. Fencer (TP Bonus) only single-wield: a shield is fine, a second weapon isn't.
BRD_SB_MAINS = ('Naegling', 'Kaja Sword')
BRD_MELEE_MAINS = BRD_SB_MAINS + ('Tauret', 'Twashtar')
BRD_MELEE = BRD_MELEE_MAINS + ('Centovente', "Gleti's Knife", 'Blurred Knife +1', 'Kaja Knife')    # (one of these ticked: she fights)
BRD_OFF = ('Centovente', "Gleti's Knife", 'Blurred Knife +1', 'Kali')       # off hand with /NIN or /DNC: TP Bonus +1000 first
BRD_SHIELDS = ('Genmei Shield',)                                              # off hand with no Dual Wield
BRD_INSTRUMENTS = ('Linos',)                                                  # what stays in the range slot while she fights


def keeps_weapons(job):
    """Sets built for this job leave main / sub alone: any job that fights, and a Bard (Carnwenhan's song duration, a melee Bard's TP),
    as job_sets.judge and healing.hints do."""
    return job not in MAGES or job == 'BRD'

# bg-wiki.com/ffxi/All_Jobs_Gear_Sets/<job>, 2026-10-31
WS = {
    'WAR': ['Upheaval', "Ukko's Fury", "King's Justice", 'Metatron Torment', 'Raging Rush', 'Savage Blade', 'Decimation', 'Mistral Axe', 'Cloudsplitter', 'Disaster', 'Fimbulvetr', 'Scourge', 'Resolution', 'Impulse Drive', 'Stardiver', 'Judgment'],
    'MNK': ['Victory Smite', "Ascetic's Fury", 'Maru Kala', 'Shijin Spiral', 'Final Heaven', 'Dragon Blow', 'Howling Fist', 'Asuran Fists', 'Dragon Kick', 'Tornado Kick', 'Raging Fists'],
    'WHM': ['Black Halo', 'Randgrith', 'Mystic Boon', 'Hexa Strike', 'Realmrazer', 'Seraph Strike'],
    'BLM': ['Vidohunir', 'Cataclysm', 'Earth Crusher', 'Retribution', 'Shattersoul', 'Gate of Tartarus', 'Spiral Hell', 'Cross Reaper'],
    'RDM': ['Savage Blade', 'Chant du Cygne', 'Death Blossom', 'Knights of Round', 'Imperator', 'Requiescat', 'Sanguine Blade', 'Seraph Blade', 'Red Lotus Blade', 'Mercy Stroke', 'Ruthless Stroke', 'Evisceration', 'Black Halo', 'Aeolian Edge'],
    'THF': ["Rudra's Storm", 'Ruthless Stroke', 'Mandalic Stab', 'Evisceration', 'Mercy Stroke', 'Exenterator', 'Shark Bite', 'Savage Blade', 'Aeolian Edge'],
    'PLD': ['Savage Blade', 'Imperator', 'Knights of Round', 'Chant du Cygne', 'Requiescat', 'Torcleaver', 'Fimbulvetr'],
    'DRK': ['Catastrophe', 'Origin', 'Entropy', 'Quietus', 'Cross Reaper', 'Insurgency', 'Torcleaver', 'Fimbulvetr', 'Scourge', 'Resolution', 'Judgment'],
    'BST': ['Blitz', 'Decimation', 'Mistral Axe', 'Onslaught', 'Calamity', 'Rampage', 'Ruinator', 'Bora Axe', 'Primal Rend', 'Cloudsplitter'],
    'BRD': ['Mordant Rime', 'Ruthless Stroke', "Rudra's Storm", 'Mercy Stroke', 'Evisceration', 'Aeolian Edge', 'Savage Blade'],
    'RNG': ['Terminus', 'Coronach', 'Last Stand', 'Hot Shot', 'Trueflight', 'Wildfire', 'Sarv', "Jishnu's Radiance", 'Flaming Arrow', 'Namas Arrow', 'Apex Arrow', 'Savage Blade', 'Aeolian Edge'],
    'SMN': ['Garland of Bliss', 'Shattersoul', 'Retribution', 'Gate of Tartarus'],
    'SAM': ['Tachi: Fudo', 'Tachi: Mumei', 'Tachi: Shoha', 'Tachi: Kaiten', 'Tachi: Jinpu', 'Tachi: Koki', 'Tachi: Rana', 'Namas Arrow', 'Impulse Drive'],
    'NIN': ['Blade: Shun', 'Blade: Ten', 'Blade: Metsu', 'Zesho Meppo', 'Blade: Ku', 'Blade: Hi', 'Blade: Kamu', 'Savage Blade', 'Blade: Chi', 'Blade: Teki', 'Blade: To', 'Blade: Ei', 'Aeolian Edge', 'Evisceration', 'Asuran Fists'],
    # (every polearm weapon skill wsdist knows, the main picks first - his report 2026-11-29: "i cant see all the ws for polearm";
    # Leg Sweep, Vorpal Thrust and Skewer aren't in wsdist, so they can't be judged)
    'DRG': ['Diarmuid', 'Stardiver', "Camlann's Torment", 'Drakesbane', 'Impulse Drive', 'Geirskogul', 'Sonic Thrust', 'Wheeling Thrust',
            'Penta Thrust', 'Raiden Thrust', 'Thunder Thrust', 'Double Thrust', 'Savage Blade'],
    'BLU': ['Expiacion', 'Chant du Cygne', 'Requiescat', 'Imperator', 'Savage Blade', 'Sanguine Blade', 'Red Lotus Blade'],
    'COR': ['Terminus', 'Last Stand', 'Hot Shot', 'Leaden Salute', 'Wildfire', 'Savage Blade', 'Evisceration', 'Aeolian Edge'],
    'PUP': ['Stringing Pummel', 'Maru Kala', 'Victory Smite', 'Shijin Spiral', 'Howling Fist', 'Dragon Blow', 'Asuran Fists'],
    'DNC': ['Ruthless Stroke', "Rudra's Storm", 'Pyrrhic Kleos', 'Evisceration', 'Exenterator', 'Shark Bite', 'Aeolian Edge'],
    'SCH': ['Omniscience', 'Cataclysm'],
    'GEO': ['Black Halo', 'Exudation'],
    'RUN': ['Dimidiation', 'Fimbulvetr', 'Resolution'],
}
RX = [(k, re.compile(rx)) for k, rx in [
    ('INT', r'\bINT ?\+(\d+)'), ('AGI', r'\bAGI ?\+(\d+)'), ('STR', r'\bSTR ?\+(\d+)'), ('DEX', r'\bDEX ?\+(\d+)'), ('matk', r'(?<!Elemental )"Magic Atk\. Bonus" ?\+(\d+)|"Mag\. ?Atk\. ?Bns\." ?\+(\d+)'),
    ('mdmg', r'Magic Damage ?\+(\d+)'), ('macc', r'Magic Accuracy ?\+(\d+)|Mag\. ?Acc\. ?\+(\d+)'), ('mbb', r'Magic burst damage ?\+(\d+)'), ('mbb2', r'Magic burst damage II ?\+(\d+)'),
    ('acc', r'(?<![a-z] )\bAccuracy ?\+(\d+)'), ('att', r'(?<![a-z] )\bAttack ?\+(\d+)'), ('racc', r'Ranged Accuracy ?\+(\d+)'), ('ratt', r'Ranged Attack ?\+(\d+)'), ('stp', r'"Store TP" ?\+(\d+)'),
    ('enh_skill', r'Enhancing magic skill ?\+(\d+)'), ('enh_dur', r'Enhancing magic (?:effect )?duration ?\+(\d+)'), ('enf_skill', r'Enfeebling magic skill ?\+(\d+)'), ('dark_skill', r'Dark magic skill ?\+(\d+)'),
    ('div_skill', r'Divine magic skill ?\+(\d+)'), ('ele_skill', r'Elemental magic skill ?\+(\d+)'), ('nin_skill', r'Ninjutsu skill ?\+(\d+)'), ('nin_dmg', r'Ninjutsu damage ?\+(\d+)'), ('blue_skill', r'Blue magic skill ?\+(\d+)'),
    ('sing', r'Singing skill ?\+(\d+)'), ('instr', r'(?:String|Wind) instrument skill ?\+(\d+)'), ('songs', r'All songs ?\+(\d+)'), ('song_dur', r'Song (?:effect )?duration ?\+(\d+)'), ('song_fast', r'Song spellcasting time ?-(\d+)'),
    ('geo_skill', r'Geomancy skill ?\+(\d+)'), ('geomancy', r'\bGeomancy ?\+(\d+)'), ('bell', r'Handbell skill ?\+(\d+)'), ('indi_dur', r'"?Indicolure"? (?:spell |effect )?duration ?\+(\d+)'), ('smn_skill', r'Summoning magic skill ?\+(\d+)'),
    ('bp1', r'"?Blood Pact"? (?:ability delay|ab\. ?del\.|recast time|recast delay) ?-(\d+)'), ('bp2', r'"?Blood Pact"? (?:ability delay|ab\. ?del\.|recast time|recast delay) II ?-(\d+)'), ('th', r'"Treasure Hunter" ?\+(\d+)'), ('roll', r'"Phantom Roll" ?\+ ?(\d+)(?! *%)|(?<!")Phantom Roll ?\+(\d+)'),
    ('qd', r'"Quick Draw" ?\+(\d+)'), ('snap', r'"Snapshot" ?\+(\d+)'), ('rapid', r'"Rapid Shot" ?\+(\d+)'), ('trueshot', r'"True Shot" ?\+(\d+)'), ('recycle', r'"Recycle" ?\+(\d+)'), ('drain', r'"Drain" and "Aspir" potency ?\+(\d+)'),
    ('dual', r'"Dual Wield" ?\+(\d+)'),
]]
AV_RX = re.compile(r'(?:Avatar|Pet):')
BP_DMG_RX = re.compile(r'"?Blood Pact"? (?:ability )?(?:damage|Dmg\.?) ?\+ ?(\d+)', re.I)


def parse(text):
    """{stat: value} for what isn't in healing.parse_text: the master's part of an item's text or an augment."""
    own = healing.own(text)
    out = {}
    for k, rx in RX:
        n = sum(int(y) for x in rx.findall(own) for y in (x if isinstance(x, tuple) else (x,)) if y)
        if n:
            out[k] = n
    # an Avatar's part: SMN, and any pet that isn't an automaton (Pet: is read by pup.parse too; the names don't clash)
    text = pup.everyday(text)
    for m in AV_RX.finditer(text):
        rest = text[m.end():]
        c = re.search(r'\bSet:|Latent effect|Unity Ranking:|Wyvern:|Automaton:|Enchantment:|Aftermath', rest)
        part = rest[:c.start()] if c else rest
        nxt = AV_RX.search(part)                     # ("Pet: Mag. Acc.+19 Pet: "Mag.Atk.Bns."+30": each part once, not counted again)
        if nxt:
            part = part[:nxt.start()]
        for k, rx in pup.PET_RX:
            n = sum(int(x) for x in rx.findall(part))
            if n:
                out['ava_' + k] = out.get('ava_' + k, 0) + n
    # Blood Pact damage, wherever the text puts it: Avatar: "Blood Pact" damage +10, an augment's Blood Pact Dmg.+8,
    # Epitaph's "Blood Pact" ability damage +16 (2026-12-12: the Avatar: ones were missed, so no SMN piece got credit for it)
    n = sum(int(x) for x in BP_DMG_RX.findall(text))
    if n:
        out['bp_dmg'] = n
    # Epitaph, Sancus Sachet: "Avatar: Lv. 119" - the avatar fights at level 119 instead of 99 (BG Wiki Avatar): 20 levels
    m = re.search(r'Avatar: Lv\. ?(1\d\d)\b', text)
    if m and int(m.group(1)) > 99:
        out['ava_lvl'] = out.get('ava_lvl', 0) + int(m.group(1)) - 99
    return out


# points per stat, and caps. Magic burst gear stops at 40 % (BG Wiki), Blood Pact delay at 15 each.
CAPS = {'mbb': 40, 'bp1': 15, 'bp2': 15, 'fast': 80, 'haste': 26}
POINTS = {
    'nuke': {'matk': 3, 'mdmg': 1.5, 'INT': 1.5, 'macc': 0.8, 'ele_skill': 0.5, 'conserve': 0.3},
    'burst': {'mbb': 12, 'mbb2': 16, 'matk': 3, 'mdmg': 1.5, 'INT': 1.5, 'macc': 0.8, 'ele_skill': 0.5},
    'enfeeble': {'macc': 1.5, 'enf_skill': 1.2, 'MND': 1.2, 'INT': 0.8},
    'enhancing': {'enh_dur': 8, 'enh_skill': 2, 'conserve': 0.5, 'MND': 0.2},
    # (Stoneskin and status removal sets are made by job_sets' real formulas - how='job' in plan_magic, math audit #13 / #15; these points
    #  follow them: a main-job caster is at the 350 cap with no gear, so Stoneskin+ gear; gear haste counts in full, Fast Cast at half)
    'stoneskin': {'ss': 2, 'sird': 1.5, 'dt': 1, 'pdt': 0.5, 'mdt': 0.5, 'enh_dur': 0.3, 'conserve': 0.2},
    'aquaveil': {'sird': 5, 'enh_skill': 0.5},
    # -na spells and Erase: nothing in gear makes them work better, so they want to be ready again soon (BG Wiki: Fast Cast and gear
    # haste cut the recast; gear haste stops at 26 %), then cost less
    'statusremoval': {'fast': 2, 'haste': 4, 'conserve': 0.3},
    'dark': {'drain': 6, 'dark_skill': 2, 'macc': 1, 'INT': 0.8},
    'divine': {'div_skill': 2, 'MND': 1.5, 'macc': 1, 'matk': 2, 'mdmg': 1},
    'ninjutsu': {'nin_dmg': 1, 'nin_skill': 2, 'matk': 3, 'mdmg': 1.5, 'INT': 1, 'macc': 1},
    'bluemagic': {'matk': 3, 'mdmg': 1.5, 'INT': 1, 'MND': 0.3, 'macc': 0.8, 'blue_skill': 1},
    'helix': {'matk': 3, 'mdmg': 1.5, 'INT': 1.5, 'macc': 0.8},
    # physical / breath blue magic: wsdist has neither (BG Wiki: STR is safe for every physical spell, DEX second, they need
    # accuracy; breath damage is a share of your HP)
    'bluephys': {'STR': 1, 'DEX': 0.7, 'acc': 0.6, 'att': 0.4, 'blue_skill': 0.3},
    'bluebreath': {'HP': 1, 'macc': 0.1},
    'songs': {'songs': 95, 'song_dur': 6, 'sing': 0.2, 'instr': 0.2},        # (potency first, then duration: job_sets 'Songs: buff')
    'songcast': {'song_fast': 6, 'fast': 5},
    'geomancy': {'geomancy': 30, 'geo_skill': 2, 'bell': 2, 'indi_dur': 2, 'conserve': 1},
    'summon': {'smn_skill': 2, 'perp': 10, 'bp1': 5, 'bp2': 5, 'MP': 0.02},
    'bpcast': {'bp1': 20, 'bp2': 20, 'smn_skill': 0.2},
    # (Blood Pact damage: physical pacts as job_sets weighs it; magic pacts 1 BP damage = about 2.5 pet Magic Atk. Bonus (FFXIAH, Frod's list))
    'bpphys': {'ava_att': 2, 'ava_acc': 1.5, 'ava_lvl': 40, 'ava_da': 6, 'ava_crit': 4, 'bp_dmg': 3, 'smn_skill': 0.5},
    'bpmagic': {'ava_matk': 3, 'ava_macc': 1.5, 'ava_lvl': 40, 'bp_dmg': 7.5, 'smn_skill': 0.5},
    'bpward': {'smn_skill': 3, 'ava_lvl': 10, 'MP': 0.01},
    'bpdebuff': {'ava_macc': 3, 'smn_skill': 2, 'ava_lvl': 40},
    'ready': {'pet_att': 2, 'pet_acc': 1.5, 'pet_lvl': 40, 'pet_da': 5, 'pet_haste': 3, 'pet_matk': 1},
    'waltz': {},
    'roll': {'roll': 30, 'fast': 0.1},
    'quickdraw': {'qd': 2, 'matk': 3, 'mdmg': 1.5, 'macc': 1, 'AGI': 0.5},
    'rapreshot': {'snap': 6, 'rapid': 4},
    'rangedtp': {'ratt': 1, 'racc': 1.2, 'AGI': 0.8, 'stp': 2, 'recycle': 1, 'trueshot': 3},
    'rangedws': {'ratt': 1.2, 'racc': 0.8, 'AGI': 1, 'STR': 0.5},
    'magicws': {'matk': 3, 'mdmg': 1.5, 'AGI': 0.8, 'INT': 0.8, 'macc': 0.5},
    'enmity': {'enmity': 5, 'dt': 2, 'pdt': 1, 'HP': 0.02, 'sird': 0.5},
    'th': {'th': 40, 'dt': 0.5},
    'accuracy': {'acc': 1, 'DEX': 0.75},
}


def value(gear, kind):
    t = healing.totals(gear)
    v = 0
    for k, pts in POINTS.get(kind, {}).items():
        n = t.get(k, 0)
        if k in CAPS:
            n = min(n, CAPS[k])
        v += pts * n
    return round(v, 3)


def plan_magic(job, sub):
    """(path, what, kind, how). how: 'points' or healing's kinds."""
    out = []
    def add(path, what, kind, how='points'):
        out.append({'path': path, 'title': what, 'kind': kind, 'how': how, 'group': 'Magic'})
    healer = job in ('WHM', 'RDM', 'SCH', 'GEO', 'PLD', 'RUN', 'BLU', 'BRD', 'DRK', 'NIN') or sub in ('WHM', 'RDM', 'SCH')
    if job in ('WHM', 'RDM', 'SCH', 'PLD', 'RUN', 'BLU', 'GEO', 'BRD') or sub in ('WHM', 'RDM', 'SCH'):
        add('sets.midcast.Cure', 'Cure', 'cure', 'healing')
    if job in ('WHM', 'SCH', 'RDM'):
        add('sets.midcast.Curaga', 'Curaga', 'curaga', 'healing')
    if job in ('WHM', 'SCH') or sub == 'WHM':
        add('sets.midcast.Cursna', 'Cursna', 'cursna', 'healing')
    if job in ('WHM', 'SCH', 'RDM') or sub in ('WHM', 'SCH', 'RDM'):
        add('sets.midcast.StatusRemoval', 'Status removal: -na spells and Erase (ready again soon)', 'statusremoval', 'job')
    if job in ('WHM', 'SCH'):
        add('sets.midcast.Regen', 'Regen', 'regen', 'healing')
    if job in ('WHM', 'RDM', 'SCH', 'RUN', 'PLD') or sub in ('WHM', 'RDM', 'SCH'):
        add('sets.midcast["Enhancing Magic"]', 'Enhancing magic: duration and skill', 'enhancing')
        add('sets.midcast.Stoneskin', 'Stoneskin', 'stoneskin', 'job')
    if job in ('WHM', 'RDM', 'SCH', 'NIN', 'RUN', 'PLD', 'BLU'):
        add('sets.midcast.Aquaveil', 'Aquaveil: spells not interrupted', 'aquaveil') if job in ('WHM', 'RDM', 'SCH', 'RUN') else None
    if job in ('WHM', 'RDM', 'SCH', 'BLM', 'GEO', 'DRK', 'BRD'):
        add('sets.midcast["Enfeebling Magic"]', 'Enfeebling magic', 'enfeeble')
    if job in ('BLM', 'RDM', 'SCH', 'GEO', 'DRK', 'WHM'):
        add('sets.midcast["Elemental Magic"]', 'Nukes', 'nuke', 'magic')
    if job in ('BLM', 'RDM', 'SCH', 'GEO'):
        add('sets.magic_burst', 'Magic burst: //gs c burst', 'burst', 'magic')
    if job == 'SCH':
        add('sets.midcast.Helix', 'Helix', 'helix', 'magic')
    if job in ('BLM', 'SCH', 'DRK', 'GEO', 'RDM'):
        add('sets.midcast["Dark Magic"]', 'Dark magic: Drain, Aspir', 'dark')
    if job == 'WHM':
        add('sets.midcast["Divine Magic"]', 'Divine magic: Banish, Holy', 'divine')
    if job == 'NIN':
        add('sets.midcast.Ninjutsu', 'Ninjutsu', 'ninjutsu')
    if job == 'BLU':
        add('sets.midcast["Blue Magic"]', 'Blue magic: magical spells', 'bluemagic', 'magic')
    if job == 'BRD':
        add('sets.precast.BardSong', 'Starting a song', 'songcast')
        add('sets.midcast.BardSong', 'Songs', 'songs')
    if job == 'GEO':
        add('sets.midcast.Geomancy', 'Geomancy', 'geomancy')
    if job == 'SMN':
        add('sets.midcast["Summoning Magic"]', 'Summoning, and with an avatar out', 'summon')
        # (2026-12-12: BloodPactWard is the wards' set - buffs and debuffs - not magic pacts; the library and the file below pick these four)
        add('sets.precast.BloodPactRage', 'Starting a Blood Pact (delay)', 'bpcast')
        add('sets.midcast.Pet.PhysicalBloodPact', 'Physical Blood Pacts: Predator Claws, Volt Strike, Rush ...', 'bpphys')
        add('sets.midcast.Pet.MagicalBloodPact', 'Magic Blood Pacts: Meteor Strike, Flaming Crush, Thunderstorm ...', 'bpmagic')
        add('sets.midcast.Pet.BloodPactWard', 'Wards (buffs): Summoning skill', 'bpward')
        add('sets.midcast.Pet.DebuffBloodPact', 'Debuff wards: avatar magic accuracy', 'bpdebuff')
    return out


def what_for(path, job):
    """What a set the complete file names is for, in words (it said "used by the file's rules" for all of them)."""
    import job_sets
    try:
        f = job_sets.focus_for(path, job)
    except Exception:
        f = None
    last = fixer._path_parts(path)[-1]
    if f and f != 'Ability':
        return f if last.lower() in f.lower() else f'{last}: {f[0].lower() + f[1:]}'
    return f"while {last} is up" if path.startswith('sets.buff') else last


def _item_bits(c, slot):
    return healing.fits(c, slot)


def owned_weapons(job, entries, index_entry):
    """[wsdist entry] of owned weapons this job can use, Ultimate Weapons first, then the strongest. entries: the owned item ids' wsdist entries."""
    found = {}
    for e in entries:
        if e.get('Type') == 'Weapon' and e.get('Skill Type') and job.lower() in e['Jobs'] and e['Skill Type'] not in RANGED_WS:
            found.setdefault(e['Name'], e)
    # (a Bard: her fighting weapons right after the Ultimate ones, so Naegling is among the three ticked at first, not a staff)
    rank = (lambda e: 0 if e['Name'] in BRD_MELEE_MAINS else 1 if e['Name'] in BRD_MELEE else 2) if job == 'BRD' else (lambda e: 0)
    return sorted(found.values(), key=lambda e: (rema.family(e['Name']) is None, rank(e), -e.get('DMG', 0), e['Name']))


def weapon_entries(owned_ids, items, index, W):
    out = []
    for iid in owned_ids:
        it = items.by_id.get(iid)
        ents = it and W.entries_for(it['en'], items, index)
        if ents:
            out.append(W.pick_variant(ents))
    return out


def sub_for(main, weapons, job, sub, grips, shields=None):
    """What goes with a weapon: a second one if the job can dual wield, a shield when it's a tank, a grip for a two-handed one.
    shields: owned shield names; a Bard with no Dual Wield gets the first of BRD_SHIELDS among them."""
    if main.get('Skill Type') in ONE_HANDED:
        if job in DW_MAIN or sub in DW_SUB:
            others = [e for e in weapons if e['Name'] != main['Name'] and e.get('Skill Type') in ONE_HANDED]
            if job == 'BRD':                        # (a Bard's off hand: Centovente or a TP knife before Carnwenhan)
                others.sort(key=lambda e: BRD_OFF.index(e['Name']) if e['Name'] in BRD_OFF else len(BRD_OFF))
            return others[0]['Name'] if others else None
        if job == 'BRD' and shields:
            return next((s for s in BRD_SHIELDS if s in shields), None)
        return None
    if main.get('Skill Type') == 'Hand-to-Hand':
        return None
    return grips[0] if grips else None


def recommended_ws(job, weapons, W):
    """The job's weapon skills from BG Wiki: (name, why). The ones the ticked weapons can do come first; the rest are there too, for a weapon
    he may get later (his ask 2026-11-30: "all the weapon skills that the job could use should be there preemptively"): GearSwap only
    uses a set when that weapon skill is used, so a spare one costs nothing."""
    if W is None:
        return []                                       # (no wsdist: no weapon skill sets)
    known = W.ws_list()
    kinds = {e['Skill Type'] for e in weapons}
    names = {e['Name'].lower() for e in weapons}
    now, later = [], []
    for ws in WS.get(job, []):
        if ws not in known:
            continue
        skill = W.ws_skill(ws)
        linked = rema.ws_weapon(ws)
        if job == 'BRD' and ws == 'Savage Blade':
            # (only with Naegling or Kaja Sword in the main hand; it goes first: a fighting Bard's main weapon skill)
            sb = next((n for n in BRD_SB_MAINS if n.lower() in names), None)
            if sb:
                now.insert(0, (ws, f'its own weapon: {sb}'))
            else:
                later.append((ws, 'for later: with Naegling or Kaja Sword'))
            continue
        if linked and rema.needs_weapon(ws) and linked.lower() not in names:
            later.append((ws, f'for later: needs {linked}'))
        elif skill not in kinds and skill not in RANGED_WS:
            later.append((ws, f'for later: no {skill} ticked'))
        else:
            now.append((ws, f'its own weapon: {linked}' if linked else f'your {skill}'))
    return now + later


def _stand_in_weapon(job, ws, W, index):
    """A weapon to judge a weapon skill set with when he has none for it: the weapon skill's own (Ukko's Fury: Ukonvasara), else the
    strongest ordinary (not relic / mythic / empyrean / ...) one of its kind this job can use."""
    linked = rema.ws_weapon(ws)
    if linked and index.get(linked.lower()):
        return linked
    skill = W.ws_skill(ws)
    best = None
    for ents in index.values():
        for e in ents:
            if e.get('Skill Type') != skill or e.get('Type') != 'Weapon' or job.lower() not in (e.get('Jobs') or ()):
                continue
            if rema.family(e['Name']):
                continue
            if best is None or (e.get('DMG', 0), e['Name']) > (best.get('DMG', 0), best['Name']):
                best = e
    return best and best['Name']


def ability_names(res_folder):
    """Job abilities by name, from Windower's res folder."""
    try:
        text = open(os.path.join(res_folder, 'job_abilities.lua'), encoding='utf-8', errors='replace').read()
    except OSError:
        return set()
    return set(re.findall(r'\ben="([^"]+)"', text))


_ABIL_RX = re.compile(r'(?:Enhances|Increases|Augments) "([^"]+)"|"([^"]+)"(?: ability)?(?: effect| duration| delay)? ?[+\-]\d')


def ability_sets(cands, data, names, items=None, job=None):
    """{ability: {slot: candidate}} for gear whose text names one of the job's abilities (Souleater, Blood Weapon...). Only gear made for this job, at most two jobs: a ring many jobs
    can wear may name another job's ability (WAR: Phantom Roll)."""
    out = {}
    skip = {'Fast Cast', 'Regen', 'Refresh', 'Store TP', 'Double Attack', 'Triple Attack', 'Quick Draw', 'Treasure Hunter', 'Snapshot', 'Rapid Shot'}
    for c in cands:
        if items is not None and bin((items.by_id.get(c['id']) or {}).get('jobs') or 0).count('1') > 2:
            continue
        text = data.text.get(c['id'], '')
        m = healing.CUT_RX.search(text)
        text = text[:m.start()] if m else text
        for a, b in _ABIL_RX.findall(text):
            ab = a or b
            if ab in names and ab not in skip:
                for slot in healing.SLOTS:
                    if slot not in ('main', 'sub') and healing.fits(c, slot):
                        out.setdefault(ab, {}).setdefault(slot, c)
                        break
    return out


def plan(job, sub, weapons, W, ws_list=None, style=None):
    """The sets to make: [{'path', 'title', 'how', 'group', ...}], in the order they're built. style 'Mote': also every set the complete
    Mote file names (gs_mote.catalogue: buffs, abilities, Doom, Treasure Hunter, dual wield tiers ...), each made from his gear."""
    sub = sub or ''
    recs = []
    melee = job not in MAGES or (job == 'BRD' and any(e.get('Name') in BRD_MELEE for e in weapons))   # (a Bard with Naegling... ticked fights)
    add = lambda **k: recs.append(k)  # noqa: E731
    add(path='sets.idle', title='Standing around: damage taken first', how='idle', group='Idle and safety', on=True)
    add(path='sets.idle.Town', title='In town: fast', how='idle', group='Idle and safety', on=True)
    add(path='sets.defense.PDT', title='Physical damage key', how='idle', group='Idle and safety', on=True)
    add(path='sets.defense.MDT', title='Magic damage key', how='idle', group='Idle and safety', on=True)
    add(path='sets.resting', title='/heal: Refresh and Regen', how='idle', group='Idle and safety', on=job in MAGES)
    add(path='sets.Kiting', title='Your fastest item, for running', how='kiting', group='Idle and safety', on=True)
    add(path='sets.precast.FC', title='Fast cast', how='healing', kind='precast', group='Magic', on=True)
    for r in plan_magic(job, sub):
        recs.append(dict(r, on=True))
    if weapons:
        add(path='sets.engaged', title='Fighting', how='tp', group='Fighting', on=melee)
        add(path='sets.engaged.Acc', title='Fighting: more accuracy', how='tp_acc', group='Fighting', on=melee)
        add(path='sets.engaged.PDT', title='Fighting: damage taken', how='tp_dt', group='Fighting', on=melee)
    if weapons:
        add(path='sets.precast.WS', title='Any other weapon skill', how='ws', ws=None, group='Weapon skills', on=True)
    for ws, why in (ws_list if ws_list is not None else recommended_ws(job, weapons, W)):   # (every one, weapons ticked or not)
        add(path=f'sets.precast.WS["{ws}"]', title=f'{ws}: {why}', how='ws', ws=ws, group='Weapon skills', on=True)
    if job == 'THF':
        add(path='sets.TreasureHunter', title='Treasure Hunter', how='points', kind='th', group='Fighting', on=True)
    if job in ('DNC',) or sub == 'DNC':
        add(path='sets.precast.Waltz', title='Curing Waltz', how='healing', kind='waltz', group='Abilities', on=True)
    if job == 'RUN':
        add(path='sets.precast.JA.Enmity', title='Enmity: Provoke, Flash, Sentinel...', how='points', kind='enmity', group='Abilities', on=True)
    if job == 'PLD':
        recs = pld_plan(recs, sub, weapons)
    if job == 'COR':
        add(path='sets.precast.CorsairRoll', title='Phantom Roll', how='points', kind='roll', group='Abilities', on=True)
        add(path='sets.precast.CorsairShot', title='Quick Draw', how='points', kind='quickdraw', group='Abilities', on=True)
    if job in ('COR', 'RNG'):
        add(path='sets.precast.RA', title='Starting a shot: Snapshot, Rapid Shot', how='points', kind='rapreshot', group='Abilities', on=True)
        add(path='sets.midcast.RA', title='Shooting', how='points', kind='rangedtp', group='Abilities', on=True)
    if job == 'BST':
        add(path='sets.midcast.Pet.Ready', title='Ready moves', how='points', kind='ready', group='Pet', on=True)
    if style == 'GSD library':
        # content sets: GSD-Include wears them by itself in that zone (library\gsd\content.lua); Sortie and Odyssey ticked to start with
        import content_targets
        for name in content_targets.LIBRARY_CONTENT:
            t = content_targets.library_target(name, job)
            on = name in ('Sortie', 'Odyssey')
            add(path=f'sets.idle.{name}', title=f"{name}: standing ({t['dt']} % damage taken, {t['meva']} Magic Evasion)", how='content_idle',
                need=t, group='Content sets (go on by themselves in that zone)', on=on)
            if weapons:
                add(path=f'sets.engaged.{name}', title=f"{name}: fighting ({t['dt']} % damage taken, {t['meva']} Magic Evasion)", how='content_tp',
                    need=t, group='Content sets (go on by themselves in that zone)', on=on and melee)
    if style in ('Mote', 'GSD library'):          # (the library names its sets as Mote does: the same complete list)
        import gs_mote
        have = {r['path'] for r in recs}
        for p, what in gs_mote.catalogue(job, sub):
            if p not in have:
                grp = 'Abilities' if '.JA[' in p else 'Complete file: buffs, special, modes'
                # (each made by the builder that judges that kind of set: idle / defense by idle.py, fighting and weapon skills by wsdist,
                # the rest - abilities, buffs, songs, Doom, Treasure Hunter ... - by job_sets from the set's name)
                if p.startswith(('sets.idle', 'sets.defense')):
                    how = 'idle'
                elif p.startswith('sets.engaged'):
                    how = 'tp_dt' if p.endswith(('.Tank', '.PDT')) else 'tp'
                    if not weapons:
                        continue
                elif p == 'sets.precast.WS.Acc':
                    how = 'ws'
                    if not weapons:
                        continue
                else:
                    how = 'job'
                add(path=p, title=what or what_for(p, job), how=how, ws=None, group=grp, on=True)
    if job == 'PUP':
        for p, t in (('sets.engaged.Pet', 'You and the automaton'), ('sets.idle.Pet', 'Automaton waiting'), ('sets.idle.Pet.Engaged', 'Automaton fighting'), ('sets.idle.Pet.Engaged.Tank', 'Automaton tanking'),
                     ('sets.idle.Pet.Engaged.Nuke', 'Automaton casting'), ('sets.midcast.Pet.PetWSGear', 'Automaton weapon skills')):
            add(path=p, title=t, how='pup', group='Pet', on=True)
    return recs


# a Paladin's sets: the FFXIAH PLD guide's list (pld.py judges them). Flash, Palisade, Provoke and Atonement get the enmity set (render: pld_copies).
PLD_SETS = [
    ('sets.idle', 'Standing around: damage taken, enmity kept when hit, HP', 'Tank, standing', 'Idle and safety'),
    ('sets.defense.PDT', 'Physical damage key', 'Tank, standing', 'Idle and safety'),
    ('sets.defense.MDT', 'Magic damage key: Magic Evasion, Magic Def. Bonus', 'Tank, magic', 'Idle and safety'),
    ('sets.precast.FC', 'Fast cast, keeping your HP', 'Fast cast', 'Magic'),
    ('sets.midcast.Cure', 'Cure: not interrupted, potency', 'Cure others', 'Magic'),
    ('sets.midcast.Phalanx', 'Phalanx: Phalanx gear and Enhancing skill', 'Phalanx', 'Magic'),
    ('sets.midcast["Enhancing Magic"]', 'Reprisal, Crusade, Protect...: not interrupted', 'Spell, not interrupted', 'Magic'),
    ('sets.midcast["Enlight II"]', 'Enlight II: Divine skill, not interrupted', 'Enlight', 'Magic'),
    ('sets.precast.JA.Enmity', 'Full enmity: Flash, Provoke, Palisade, Atonement...', 'Enmity', 'Abilities'),
]


def pld_plan(recs, sub, weapons):
    """The plan of a PLD file: the guide's sets in place of the plain idle / fast cast / cure ones, an ability set for each PLD ability, and the
    damage-taken fighting set as a tank set."""
    mine = {p for p, _t, _f, _g in PLD_SETS}
    out = [r for r in recs if r['path'] not in mine and r['path'] != 'sets.midcast.Stoneskin']
    for r in out:
        if r['path'] == 'sets.engaged.PDT':
            r.update(how='pld', focus='Tank, fighting', title='Fighting as the tank: damage taken, enmity, HP')
    for p, t, f, g in PLD_SETS:
        out.append({'path': p, 'title': t, 'how': 'pld', 'focus': f, 'group': g, 'on': True})
    if sub == 'BLU':
        out.append({'path': 'sets.midcast["Blue Magic"]', 'title': 'Blue magic (Geist Wall, Sheep Song...): enmity, not interrupted', 'how': 'pld',
                    'focus': 'Enmity, not interrupted', 'group': 'Magic', 'on': True})
    for a in pld.JA_GEAR:
        out.append({'path': f'sets.precast.JA["{a}"]', 'title': f'{a}: the enmity set with what boosts it', 'how': 'pld',
                    'focus': 'Chivalry' if a == 'Chivalry' else 'Ability: ' + a, 'group': 'Abilities', 'on': True})
    out.append({'path': 'sets.buff.Doom', 'title': 'Doomed: Cursna received, Holy Water', 'how': 'pld', 'focus': 'Doom', 'group': 'Idle and safety', 'on': True})
    return out


def pld_copies(built, sub, weapons):
    """The guide's sets that are the enmity set as it is: Flash, Palisade, Majesty, Provoke (/WAR), Atonement (with Burtgang)."""
    base = built.get('sets.precast.JA.Enmity')
    if not base:
        return built
    out = dict(built)
    copies = ['sets.midcast.Flash', 'sets.precast.JA.Palisade', 'sets.precast.JA.Majesty']
    if sub in ('WAR', 'ALL'):
        copies.append('sets.precast.JA.Provoke')
    if any((w.get('main') or '').lower() == 'burtgang' for w in weapons):
        copies.append('sets.precast.WS["Atonement"]')
    for p in copies:
        out.setdefault(p, dict(base))
    return out


def _names(gear):
    return {s: healing.gs_name(c) for s, c in gear.items() if c}


def gs_slots(best, W, items):
    """wsdist's set as {gs slot: name}, without weapons."""
    import doctor
    out = {}
    for slot, e in best.items():
        gs = W.GS_SLOT.get(slot)
        if gs and gs not in ('main', 'sub', 'range') and e and e.get('Name') != 'Empty':
            out[gs] = doctor.gs_item(e, items)
    return out


def _owned(name, ctx):
    return any(it['id'] in ctx['owned_ids'] and it['en'].lower() == name.lower() for it in ctx['items'].find(name))


def _first_owned(names, ctx, but=None):
    return next((n for n in names if n != but and _owned(n, ctx)), None)


def _brd_hands(main, ctx):
    """A fighting Bard's main and off hand, as wsdist gear: with /NIN or /DNC a knife from BRD_OFF, with no Dual Wield a shield (Fencer)."""
    gear = {'main': {'name': main, 'augments': [], 'bag': None}}
    off = _first_owned(BRD_OFF, ctx, but=main) if ctx['sub'] in DW_SUB else _first_owned(BRD_SHIELDS, ctx)
    if off:
        gear['sub'] = {'name': off, 'augments': [], 'bag': None}
    return gear


def _brd_instrument(ctx):
    """The instrument a fighting Bard keeps in the range slot (her Linos, the copy with the most melee stats), or None."""
    got = [c for c in ctx['cands'] if c['name'] in BRD_INSTRUMENTS]
    melee = lambda c: sum(c['stats'].get(k, 0) for k in ('acc', 'att', 'stp', 'STR', 'DEX', 'da', 'ta', 'qa', 'wsd'))  # noqa: E731
    return max(got, key=melee) if got else None


def _brd_ws_gear(ws, use, gear, ctx):
    """(weapon skill, wsdist gear, why not) for a Bard: Savage Blade only with Naegling or Kaja Sword in the main hand (her plain WS set too,
    when she has one); any other weapon skill with a weapon of its own kind, not whatever was ticked first."""
    W = ctx['W']
    sb = _first_owned(BRD_SB_MAINS, ctx)
    if ws is None and sb:
        use = 'Savage Blade'
    if use == 'Savage Blade':
        if not sb:
            return use, gear, 'Savage Blade needs Naegling or Kaja Sword in the main hand'
        return use, _brd_hands(sb, ctx), None
    skill = W.ws_skill(use)
    main = (gear.get('main') or {}).get('name')
    ents = main and W.entries_for(main, ctx['items'], ctx['index'])
    if ents and W.pick_variant(ents).get('Skill Type') == skill:
        return use, gear, None
    weapons = owned_weapons('BRD', weapon_entries(ctx['owned_ids'], ctx['items'], ctx['index'], W), ctx['index'])
    pick = next((e['Name'] for e in weapons if e.get('Skill Type') == skill), None)
    return use, (_brd_hands(pick, ctx) if pick else {}), None


def _brd_tp_gear(gear, ctx):
    """A Bard's fighting sets are judged with her fighting weapon (Naegling...), not Carnwenhan or a staff ticked first."""
    main = (gear.get('main') or {}).get('name')
    if main in BRD_MELEE_MAINS:
        return gear if 'sub' in gear else _brd_hands(main, ctx)
    pick = _first_owned(BRD_MELEE_MAINS, ctx)
    return _brd_hands(pick, ctx) if pick else gear


def _dt_more(info):
    """'you take 5 % more damage in this set (Ratri ...)' when a created weapon skill / TP set has damage taken + gear (S2 / #12)."""
    try:
        import doctor
        return doctor.dt_plus_note(info)
    except Exception:
        return []


def build_one(rec, ctx):
    """One set's gear ({slot: name or {name, augments}}) and a line about it. ctx: job, sub, main (name), off, cands, counts, items, data, owned_ids, index, buffs, enemy, W."""
    how = rec['how']
    if rec.get('same'):                     # (Provoke, Sentinel, Animated Flourish: one set for all three, worked out once)
        done = ctx.setdefault('_same', {})
        if rec['same'] not in done:
            done[rec['same']] = build_one({k: v for k, v in rec.items() if k != 'same'}, ctx)
        return dict(done[rec['same']][0]), done[rec['same']][1]
    if rec.get('subs') is not None:         # (a set a sub job brings is judged with that sub, a dual wield one with its own two weapons: subjobs.py)
        ctx = dict(ctx, **{k: rec[k] for k in ('sub', 'main', 'off', 'main_skill') if k in rec})
        if rec.get('gun') and not any(c.get('skill') in (25, 26) and healing.fits(c, 'range') for c in ctx['cands']):
            return {}, 'no gun or bow this job can shoot in your bags'
    job, sub = ctx['job'], ctx['sub']
    items, data, cands, counts = ctx['items'], ctx['data'], ctx['cands'], ctx['counts']
    keep_weapons = keeps_weapons(job)
    if rec.get('subs') and rec['path'].startswith(('sets.precast.', 'sets.buff.')):
        keep_weapons = True                 # (a new weapon sets TP to 0: a mage's Waltz, Step or Flourish would have none left to use)
    wield = {}
    if ctx.get('main') and keep_weapons:
        found = items.find(ctx['main'])
        if found:
            wield['main'] = healing.candidate(found[0], data)
    fixed = bool(wield) or job == 'BRD' or bool(rec.get('subs')) and keep_weapons     # (a Bard with no weapon ticked still keeps hers: no staff in fast cast / song sets)
    if how == 'content_idle':
        r = idle.judge(rec['path'], {}, job, sub, cands, counts, items, data, need=dict(rec['need']), focus='Damage taken',
                       keep_weapons=keep_weapons)
        return _names({s: c for s, c in r['best'].items()}), idle.words(r['n_best'], r['base'])
    if how == 'idle':
        r = idle.judge(rec['path'], {}, job, sub, cands, counts, items, data, keep_weapons=keep_weapons)
        return _names({s: c for s, c in r['best'].items()}), idle.words(r['n_best'], r['base'])
    if how == 'kiting':
        best = None
        for c in cands:
            mv = c['stats'].get('move', 0)
            if mv and (best is None or mv > best['stats']['move']) and any(healing.fits(c, s) for s in ('legs', 'feet', 'ring1')):
                best = c
        if not best:
            return {}, 'no movement speed gear in your bags'
        slot = next(s for s in ('legs', 'feet', 'ring1') if healing.fits(best, s))
        return {slot: healing.gs_name(best)}, f"Movement {best['stats']['move']} %"
    if how == 'healing':
        kind = rec['kind']
        base = healing.defaults(job, sub)
        spell = healing.spell_for_set(kind, rec['path'], job, sub)
        best, val, _ = healing.build(kind, cands, wield, base, job, sub, spell=spell, keep_weapons=fixed, counts=counts)
        label = spell if spell in healing.BLUE else healing.KINDS[kind]['title']       # (a Blue Mage's cure set: Magic Fruit's HP, math audit #10)
        return _names({s: c for s, c in best.items() if s not in ('main', 'sub') or not fixed}), f"{label}: {healing.fmt_value(kind, val)}"
    if how == 'job':
        # (a set the complete Mote file names: job_sets judges it by its name - an ability, a buff, Doom, Treasure Hunter ...; empty when
        # none of his gear does anything for it, and then the file doesn't write it: Mote uses the set above it)
        import job_sets
        try:
            r = job_sets.judge(rec['path'], {}, job, sub, cands, counts, items, data, build=True, keep=keep_weapons, focus=rec.get('focus'))
        except Exception as e:
            return {}, f'not made: {e}'
        best = {s: c for s, c in (r.get('best') or {}).items() if s not in ('main', 'sub') or not keep_weapons}
        if not best or rec.get('subs') and r.get('main_best', 1) <= 0:       # (a sub job's: damage taken gear alone is not a set for it)
            return {}, 'none of your gear does anything for it'
        out = _names(best)
        import luopan
        if luopan.is_bell(best.get('range')):       # (a luopan set's handbell: ammo would knock it off, so the written set empties the ammo slot)
            out['ammo'] = 'empty'
        note = job_sets.words(r['n_best'], r['focus'])
        if rec.get('subs'):                         # (it said "nothing for Provoke": there is no gear for it, only enmity)
            note = re.sub(r', nothing for [^,;]+$', '', note)
            hk = job_sets.FOCUS[r['focus']].get('healing')
            if hk:
                note = f"{healing.fmt_value(hk, r['val'])}, {note}"
        return out, note
    if how == 'pup':
        r = pup.judge(rec['path'], {}, job, sub, cands, counts, items, data)
        return _names(r['best']), pup.words(r['n_best'], r['focus'])
    if how == 'pld':
        r = pld.judge(rec['path'], {}, job, sub, cands, counts, items, data, focus=rec.get('focus'))
        if rec.get('focus', '').startswith('Ability') and not r['n_best']['ja']:
            return {}, f"none of your gear boosts {r['n_best']['ability']}: the enmity set is used"
        return _names(r['best']), pld.words(r['n_best'], r['focus'])
    if how == 'magic' and ctx.get('W') is not None:
        # a nuke set: wsdist's spell maths (magic.py) - the job's strongest spell, a burst for the burst set, a SCH's storm / Klimaform
        import magic
        W = ctx['W']
        spell = {'nuke': magic.DEFAULT_SPELL.get(job, 'Thunder V'), 'burst': magic.DEFAULT_SPELL.get(job, 'Thunder V'),
                 'helix': 'Noctohelix II', 'bluemagic': magic.BLUE_DEFAULT}[rec['kind']]
        opts = magic.default_options(job, spell, rec['kind'] == 'burst')
        gear = {}
        if ctx.get('main') and job not in MAGES:
            gear['main'] = {'name': ctx['main'], 'augments': [], 'bag': None}
            if ctx.get('off'):
                gear['sub'] = {'name': ctx['off'], 'augments': [], 'bag': None}
        owned, cur, _n = magic.plan(job, sub, gear, [], ctx['owned_ids'], items, ctx['index'], free=job in MAGES)
        best, dmg, _ = magic.best_set(job, sub, spell, owned, cur, enemy_name=ctx['enemy'], buffs=ctx['buffs'], opts=opts,
                                      path=rec.get('path'))          # (the new set's name: its seed and damage taken rule - #12 / #18)
        out = {}
        for slot, e in best.items():
            gs = W.GS_SLOT.get(slot)
            if gs and gs != 'range' and e and e.get('Name') != 'Empty' and (gs not in ('main', 'sub') or job in MAGES):
                import doctor
                out[gs] = doctor.gs_item(e, items)
        if (lambda v: v.get('name') if isinstance(v, dict) else v)(out.get('body')) in magic.HOODED:
            out.pop('head', None)
        for e in best.values():                    # (Onca Suit: no leg gear with it, his report 2026-12-03)
            for b in W.covers(e):
                out.pop(W.GS_SLOT.get(b), None)
        return out, f"{magic.words(spell, opts)}: {dmg:,.0f} a cast"
    if how in ('points', 'magic'):
        pool = [c for c in cands if any(c['stats'].get(k) for k in POINTS.get(rec['kind'], {}))]
        best, val, _ = healing.build('points', pool, wield, {}, job, sub, spell=rec['kind'], keep_weapons=fixed, counts=counts)
        return _names({s: c for s, c in best.items() if s not in ('main', 'sub') or not fixed}), f'{val:.0f} points'
    W = ctx['W']
    index, own, buffs, enemy = ctx['index'], ctx['owned_ids'], ctx['buffs'], ctx['enemy']
    gear = {}
    if ctx.get('main'):
        gear['main'] = {'name': ctx['main'], 'augments': [], 'bag': None}
    if ctx.get('off'):
        gear['sub'] = {'name': ctx['off'], 'augments': [], 'bag': None}
    if how == 'ws':
        ws = rec.get('ws')
        skill = W.ws_skill(ws) if ws else None
        if skill in RANGED_WS:
            kind = 'magicws' if ws in ('Leaden Salute', 'Wildfire', 'Trueflight', 'Hot Shot') else 'rangedws'
            pool = [c for c in cands if any(c['stats'].get(k) for k in POINTS[kind])]
            best, val, _ = healing.build('points', pool, wield, {}, job, sub, spell=kind, keep_weapons=fixed, counts=counts)
            return (_names({s: c for s, c in best.items() if s not in ('main', 'sub') or not fixed}),
                    ('for later: ' if 'for later' in rec.get('title', '') else '') + f'{val:.0f} points: wsdist does not check ranged yet')
        use = ws or next((w for w in WS.get(job, []) if W.ws_skill(w) == (ctx.get('main_skill') or skill)), None) or 'Savage Blade'
        linked = rema.ws_weapon(use)
        later = bool(ws) and job != 'BRD' and (skill != ctx.get('main_skill') or bool(linked and rema.needs_weapon(use)
                                                                                    and (ctx.get('main') or '').lower() != linked.lower()))
        if later:
            gear = {}                                   # (not the ticked weapon: it can't do this one; his own of its kind, else a stand-in)
        if job == 'BRD':
            use, gear, why = _brd_ws_gear(ws, use, gear, ctx)
            if why:
                return {}, why
        g = dict(gear)
        if linked and items.find(linked) and any(i['id'] in own for i in items.find(linked)):
            g = {'main': {'name': linked, 'augments': [], 'bag': None}}
            if job == 'BRD':                            # (Mordant Rime: Carnwenhan, with her off hand)
                g = _brd_hands(linked, ctx)
        inst = _brd_instrument(ctx) if job == 'BRD' else None
        if inst:                                        # (judged with the Linos she fights with; the set names it, so it stays on)
            g['range'] = {'name': inst['name'], 'augments': list(inst['augments']), 'bag': None}
        stand_in = None
        if later and linked and rema.needs_weapon(use) and 'main' not in g and index.get(linked.lower()):
            stand_in = linked                           # (Ukko's Fury only with Ukonvasara: judged with it, for the day he has it)
            g = {'main': {'name': linked, 'augments': [], 'bag': None}}
        owned, cur, _n, _s = W.plan_ws(job, sub, use, g, [], own, items, index)
        if 'main' not in cur:
            # none of that weapon in his bags yet: judged with a stand-in of its kind, the set names no weapon (his own goes in when he has one)
            stand_in = _stand_in_weapon(job, use, W, index)
            if not stand_in:
                return {}, f'no weapon for {use} in your bags'
            owned, cur, _n, _s = W.plan_ws(job, sub, use, {'main': {'name': stand_in, 'augments': [], 'bag': None}}, [], own, items, index)
            if 'main' not in cur:
                return {}, f'no weapon for {use} in your bags'
        info = {}
        best, dmg, _ = W.best_ws_set(job, sub, use, owned, cur, tp=ctx.get('tp', 1500), enemy_name=enemy, buffs=buffs, info=info,
                                     path=rec.get('path'))       # (the new set's name: a set named for damage taken keeps 0 / 0 - #12, #18)
        more = ''.join('; ' + x for x in _dt_more(info))
        out = gs_slots(best, W, items)
        if inst:
            out['range'] = healing.gs_name(inst)
        if stand_in or later:
            for s in ('main', 'sub'):                   # (the set names no weapon: the one in your hands stays)
                out.pop(s, None)
        if stand_in:
            return out, f"{use}: for later, judged with a {stand_in} (you have no weapon for it yet){more}"
        if later:
            return out, f"{use}: for later, {dmg:,.0f} with your {cur['main']['Name2']}{more}"
        return out, f"{use}: {dmg:,.0f} with {cur['main']['Name2']}{more}"
    inst = None
    if job == 'BRD':
        gear = _brd_tp_gear(gear, ctx)
        inst = _brd_instrument(ctx)
        if inst:
            gear['range'] = {'name': inst['name'], 'augments': list(inst['augments']), 'bag': None}
    owned, cur, _n, _s = W.plan_ws(job, sub, None, gear, [], own, items, index)
    if 'main' not in cur:
        return {}, 'no weapon picked'
    spec = dict(buffs or {})
    req = None
    if how == 'tp_dt':
        req = W.dt_requirement({'dt': 40})
    if how == 'content_tp':
        req = W.dt_requirement(dict(rec['need']))
    if how == 'tp_acc':
        spec['keep_accuracy'] = True
        accgear = healing.build('points', [c for c in cands if c['stats'].get('acc')], wield, {}, job, sub, spell='accuracy', keep_weapons=fixed, counts=counts)[0]
        for s, c in accgear.items():
            ents = W.entries_for(c['name'], items, index)
            wslot = W.SLOT_MAP.get(s)
            if ents and wslot and s not in ('main', 'sub'):
                cur = dict(cur, **{wslot: W.pick_variant(ents, c.get('augments'))})
    info = {}
    best, val, _ = W.best_tp_set(job, sub, owned, cur, enemy_name=enemy, req=req, info=info, buffs=spec,
                                 path=rec.get('path'))           # (the new set's name: no damage taken limit unless it is named for it - #12)
    word = {'time': f'{val:.1f} s to a weapon skill', 'dps': f'{val:,.0f} damage a second', 'damage': f'{val:,.0f} a round'}.get(info.get('metric', 'time'))
    word += ''.join('; ' + x for x in _dt_more(info))
    out = gs_slots(best, W, items)
    if inst:
        out['range'] = healing.gs_name(inst)
    return out, f"{word} with {cur['main']['Name2']}"


def existing(character, job, folder=None):
    """His files for this job: the Doctor doesn't make one if he has one."""
    import doctor
    return [p for p in doctor.files_for(character, folder) if checks.job_of(p) == job]


def _lua_item(v, priority=None):
    if priority is not None:                       # (a PLD's HP order: GearSwap puts the highest on first)
        name = v['name'] if isinstance(v, dict) else v
        augs = ', '.join('"' + a.replace('"', '\\"') + '"' for a in (v.get('augments') or [] if isinstance(v, dict) else []))
        return '{name="' + name.replace('"', '\\"') + '"' + (', augments={' + augs + '}' if augs else '') + f', priority={int(priority)}' + '}'
    if isinstance(v, dict):
        augs = ', '.join('"' + a.replace('"', '\\"') + '"' for a in v.get('augments') or [])
        return '{name="' + v['name'].replace('"', '\\"') + '", augments={' + augs + '}}'
    return '"' + v.replace('"', '\\"') + '"'


ORDER = ['main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist', 'legs', 'feet']


def set_lines(built, indent='    ', prios=None):
    """The sets as Lua, parents first; a table a set goes under is made only if nothing has."""
    lines, made = [], set()
    for path in sorted(built, key=lambda p: (len(fixer._path_parts(p)), p)):
        parts = fixer._path_parts(path)
        for i in range(2, len(parts)):
            parent = _path(parts[:i])
            if parent not in built and parent not in made:
                made.add(parent)
                lines.append(f'{indent}{parent} = {parent} or {{}}')
        gear = built[path]
        pr = (prios or {}).get(path) or {}
        items_ = ', '.join(f'{s}={_lua_item(gear[s], pr.get(s))}' for s in ORDER if s in gear)
        lines.append(f'{indent}{path} = {{{items_}}}')
    return lines


def _path(parts):
    out = parts[0]
    for p in parts[1:]:
        out += '.' + p if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', p) else '["' + p + '"]'
    return out


HEAD = '''-- {name}'s {job} GearSwap: made by GearSwap Doctor {version} on {date} from the gear in {name}'s bags ({style}).
-- Everything here is yours to change. The Doctor's other tabs work on it too. In game: //gs c help
'''

MOTE = '''{head}
function get_sets()
    mote_include_version = 2
    include('Mote-Include.lua')
end

function user_setup()
    state.OffenseMode:options('Normal', 'Acc')
    state.HybridMode:options('Normal', 'PDT')
    state.IdleMode:options('Normal', 'PDT')
    state.PhysicalDefenseMode:options('PDT')
    state.MagicalDefenseMode:options('MDT')
    gsd_weapon = 1
    gsd_burst = false
    send_command('bind ^f8 gs c weapon')
end

function file_unload()
    send_command('unbind ^f8')
end

function init_gear_sets()
{sets}
end

-- Keys from Mote: F9 fight mode, Ctrl+F9 damage taken mode, F10 / F11 physical / magic damage set, F12 what's on. Ctrl+F8 next weapon. //gs c burst magic burst on / off.
function job_self_command(cmd, eventArgs)
    if cmd[1] == 'weapon' then
        gsd_weapon = gsd_weapon % #GSD_WEAPONS + 1
        equip(sets.weapons[GSD_WEAPONS[gsd_weapon]])
        add_to_chat(207, 'Weapon: ' .. GSD_WEAPONS[gsd_weapon])
        eventArgs.handled = true
    elseif cmd[1] == 'burst' then
        gsd_burst = not gsd_burst
        add_to_chat(207, 'Magic burst ' .. (gsd_burst and 'ON' or 'off'))
        eventArgs.handled = true
    end
end

function job_post_midcast(spell, action, spellMap, eventArgs)
    if gsd_burst and spell.skill == 'Elemental Magic' and sets.magic_burst then
        equip(sets.magic_burst)
    end
end
'''

GSD = r'''{head}-- Runs on GSD-Include (GearSwap Doctor's own library, put in GearSwap's data folder by the Doctor): every mode, key and job rule
-- is there, and the same set names as Mote. Keys and commands: //gs c help. Your own extra rules can go in {name}_{job}_rules.lua.

function get_sets()
    include('GSD-Include.lua')
end

gsd_settings = {{
    macro = {{book = 1, page = 1}},
}}

function init_gear_sets()
{sets}
end
'''

STANDALONE = r'''{head}
-- All the rules are below your sets; nothing else is needed. Same set names as most shared files.
local modes = {{ fight = {{ 'Normal', 'Acc', 'PDT' }}, idle = {{ 'Normal', 'PDT', 'MDT' }} }}
local at = {{ fight = 1, idle = 1, weapon = 1 }}
local burst = false

function get_sets()
{sets}
    send_command('bind f9 gs c fight')
    send_command('bind f10 gs c idle')
    send_command('bind f12 gs c show')
    send_command('bind ^f8 gs c weapon')
end

function file_unload()
    for _, k in ipairs({{ 'f9', 'f10', 'f12', '^f8' }}) do send_command('unbind ' .. k) end
end

local function pick(t, ...)
    for _, k in ipairs({{ ... }}) do
        local s = type(t) == 'table' and k and t[k]
        if type(s) == 'table' then return s end
    end
    return nil
end

-- a tank's abilities that are about hate: the enmity set when they have no set of their own
local enmity_ja = {{}}
for _, n in ipairs({{ 'Provoke', 'Sentinel', 'Palisade', 'Majesty', 'Rampart', 'Shield Bash', 'Invincible', 'Cover', 'Holy Circle', 'Fealty', 'Divine Emblem', 'Intervene',
                     'Sepulcher', 'Warcry', 'Vallation', 'Valiance', 'Pflug', 'Swordplay', 'Liement', 'Battuta', 'Animated Flourish' }}) do enmity_ja[n] = true end

local function has_gear(t)
    return type(t) == 'table' and (rawget(t, 'head') or rawget(t, 'body') or rawget(t, 'legs') or rawget(t, 'feet') or rawget(t, 'hands') or rawget(t, 'neck') or rawget(t, 'waist') or rawget(t, 'back'))
end

-- what you wear between actions
local function rest_set()
    local status = player.status
    local pet_on = type(pet) == 'table' and pet.isvalid == true
    if pet_on and pet.status == 'Engaged' then
        if status == 'Engaged' and sets.engaged and sets.engaged.Pet then return sets.engaged.Pet end
        if sets.idle and sets.idle.Pet and sets.idle.Pet.Engaged then return sets.idle.Pet.Engaged end
    end
    if status == 'Engaged' and has_gear(sets.engaged) then
        local mode = modes.fight[at.fight]
        return (mode ~= 'Normal' and has_gear(sets.engaged[mode])) and sets.engaged[mode] or sets.engaged
    end
    if status == 'Resting' and has_gear(sets.resting) then return sets.resting end
    local mode = modes.idle[at.idle]
    if mode ~= 'Normal' and sets.defense and has_gear(sets.defense[mode]) then return sets.defense[mode] end
    if pet_on and sets.idle and has_gear(sets.idle.Pet) then return sets.idle.Pet end
    if areas_cities and world and areas_cities[world.area] and sets.idle and has_gear(sets.idle.Town) then return sets.idle.Town end
    return sets.idle or {{}}
end

local function spell_map(spell)
    local n = spell.english or ''
    if n:find('^Curaga') then return 'Curaga' end
    if n:find('^Cure') then return 'Cure' end
    if n:find('^Utsusemi') then return 'Utsusemi' end
    local plain = n:gsub(' [IVX]+$', '')
    if ({{ Poisona = 1, Paralyna = 1, Silena = 1, Blindna = 1, Stona = 1, Viruna = 1, Erase = 1, Cursna = 1 }})[plain] then return 'StatusRemoval' end
    for _, e in ipairs({{ 'fir', 'bliz', 'aer', 'ston', 'thun', 'wat' }}) do if n:find('^Bar' .. e) then return 'BarElement' end end
    if n:find('^Absorb') then return 'Absorb' end
    if n:find('helix') then return 'Helix' end
    if n:find('Lullaby') then return 'Lullaby' end
    if ({{ Katon = 1, Suiton = 1, Raiton = 1, Doton = 1, Huton = 1, Hyoton = 1 }})[n:match('^(%a+):') or ''] then return 'ElementalNinjutsu' end
    return plain
end

function precast(spell)
    local t = spell.type
    if spell.action_type == 'Magic' then
        if t == 'BardSong' and sets.precast.BardSong then equip(sets.precast.BardSong)
        elseif sets.precast.FC then equip(sets.precast.FC) end
    elseif t == 'WeaponSkill' then
        equip(pick(sets.precast.WS, spell.english) or sets.precast.WS or {{}})
    elseif spell.action_type == 'Ranged Attack' then
        if sets.precast.RA then equip(sets.precast.RA) end
    elseif t == 'Waltz' then
        if sets.precast.Waltz then equip(sets.precast.Waltz) end
    elseif t == 'CorsairRoll' or t == 'CorsairShot' then
        if sets.precast[t] then equip(sets.precast[t]) end
    elseif t == 'BloodPactRage' or t == 'BloodPactWard' then
        if sets.precast.BloodPactRage then equip(sets.precast.BloodPactRage) end
    elseif t ~= 'JobAbility' and type(sets.precast[t]) == 'table' then       -- (Step, Samba, Jig ...)
        equip(pick(sets.precast[t], spell.english) or sets.precast[t])
    elseif sets.precast.JA then
        local s = pick(sets.precast.JA, spell.english)
        if s then equip(s) elseif sets.precast.JA.Enmity and enmity_ja[spell.english] then equip(sets.precast.JA.Enmity) end
    end
end

function midcast(spell)
    if spell.action_type == 'Ranged Attack' then
        if sets.midcast.RA then equip(sets.midcast.RA) end
        return
    end
    if spell.action_type ~= 'Magic' then return end
    local s = pick(sets.midcast, spell.english, spell_map(spell), spell.skill, spell.type)
    if s then equip(s) end
    if burst and spell.skill == 'Elemental Magic' and sets.magic_burst then equip(sets.magic_burst) end
end

function aftercast(spell)
    equip(rest_set())
end

function status_change(new, old)
    equip(rest_set())
end

function pet_change(p, gain)
    equip(rest_set())
end

function pet_status_change(new, old)
    equip(rest_set())
end

-- Blood Pacts: the pact's own set, else magic / physical, debuff / ward
local function names(t) local o = {{}} for n in t:gmatch('[^,]+') do o[n] = true end return o end
local magic_bp = names('Inferno,Earthen Fury,Tidal Wave,Aerial Blast,Diamond Dust,Judgment Bolt,Searing Light,Howling Moon,Ruinous Omen,'
    .. 'Fire II,Stone II,Water II,Aero II,Blizzard II,Thunder II,Fire IV,Stone IV,Water IV,Aero IV,Blizzard IV,Thunder IV,Thunderspark,'
    .. 'Burning Strike,Meteorite,Nether Blast,Flaming Crush,Meteor Strike,Heavenly Strike,Wind Blade,Geocrush,Grand Fall,Thunderstorm,'
    .. 'Holy Mist,Lunar Bay,Night Terror,Level ? Holy,Conflag Strike,Zantetsuken,Sonic Buffet,Tornado II,Impact')
local debuff_bp = names('Lunar Cry,Mewing Lullaby,Nightmare,Lunar Roar,Slowga,Ultimate Terror,Sleepga,Eerie Eye,Tidal Roar,Diamond Storm,'
    .. 'Shock Squall,Pavor Nocturnus,Somnolence,Bitter Elegy')

function pet_midcast(spell)
    local s = sets.midcast.Pet
    if type(s) ~= 'table' then return end
    local g = s[spell.english]
    if not g and spell.type == 'BloodPactRage' then g = magic_bp[spell.english] and s.MagicalBloodPact or s.PhysicalBloodPact
    elseif not g and spell.type == 'BloodPactWard' then g = debuff_bp[spell.english] and s.DebuffBloodPact or s.BloodPactWard end
    g = g or pick(s, spell.type, 'PetWSGear', 'Ready')
    if g then equip(g) end
end

function pet_aftercast(spell)
    equip(rest_set())
end

function self_command(cmd)
    local w = {{}}
    for x in tostring(cmd):gmatch('%S+') do w[#w + 1] = x end
    local c = w[1]
    if c == 'fight' or c == 'idle' then
        at[c] = at[c] % #modes[c] + 1
        add_to_chat(207, c .. ': ' .. modes[c][at[c]])
        equip(rest_set())
    elseif c == 'weapon' and GSD_WEAPONS and #GSD_WEAPONS > 0 then
        at.weapon = at.weapon % #GSD_WEAPONS + 1
        equip(sets.weapons[GSD_WEAPONS[at.weapon]])
        add_to_chat(207, 'Weapon: ' .. GSD_WEAPONS[at.weapon])
    elseif c == 'burst' then
        burst = not burst
        add_to_chat(207, 'Magic burst ' .. (burst and 'ON' or 'off'))
    elseif c == 'show' then
        add_to_chat(207, 'Fight: ' .. modes.fight[at.fight] .. '  Idle: ' .. modes.idle[at.idle] .. '  Burst: ' .. (burst and 'ON' or 'off'))
    else
        add_to_chat(207, 'F9 fight mode, F10 idle mode, F12 what is on, Ctrl+F8 next weapon, //gs c burst magic burst on / off')
    end
end
'''


def weapon_lines(weapons, indent='    '):
    """[{'name', 'main', 'sub'}] as sets.weapons and the list the commands go through."""
    lines = [f'{indent}sets.weapons = {{}}']
    names = []
    for w in weapons:
        key = re.sub(r'[^A-Za-z0-9_]', '', w.get('key') or w['main']) or 'Weapon'
        parts = f'main="{w["main"]}"' + (f', sub="{w["sub"]}"' if w.get('sub') else '')
        if w.get('range'):                                       # (a COR's gun and its bullet stay together)
            parts += f', range="{w["range"]}"' + (f', ammo="{w["ammo"]}"' if w.get('ammo') else '')
        lines.append(f'{indent}sets.weapons.{key} = {{{parts}}}')
        names.append(key)
    lines.append(f'{indent}GSD_WEAPONS = {{' + ', '.join(f'"{n}"' for n in names) + '}')
    return lines


def render(name, job, style, built, weapons, version, date, sub=None):
    """The whole file. A PLD's sets get the guide's HP order (pld.priority_for): HP pieces go on first."""
    head = HEAD.format(name=name, job=job, version=version, date=date,
                       style={'Mote': 'Mote-Include', 'GSD library': "GSD-Include, GearSwap Doctor's own library"}.get(style, 'no other files needed'))
    # a gun's ammo for what shoots (nothing else in a COR's or RNG's ammo slot: job_rules)
    keep = next((w for w in weapons if w.get('range') and w.get('ammo')), None)
    if (job or '').upper() == 'BRD':                       # (a Bard's instrument comes off with any ammo: job_rules)
        built = {p: {k: v for k, v in g.items() if k != 'ammo'} for p, g in built.items()}
    if keep:
        for p in ('sets.precast.RA', 'sets.midcast.RA', 'sets.precast.CorsairShot'):
            if p in built:
                built = dict(built, **{p: dict(built[p], ammo=keep['ammo'])})
    # (these tables exist in Mote; a standalone file needs them too, whatever was ticked)
    must = ['    sets.precast = sets.precast or {}', '    sets.midcast = sets.midcast or {}']
    prios = None
    if job == 'PLD':
        built = pld_copies(built, sub, weapons)
        prios = {}
        for p, g in built.items():
            pr = pld.priority_for({s: (v if isinstance(v, dict) else {'name': v}) for s, v in g.items()})
            if pr:
                prios[p] = pr
    if style == 'Mote':
        import gs_mote
        built = {p: g for p, g in built.items() if g}           # (a set none of his gear fills isn't written: Mote uses the one above it)
        body = '\n'.join(must + weapon_lines(weapons) + set_lines(built, prios=prios))
        return gs_mote.render(head, job, sub, body)
    if style == 'GSD library':
        built = {p: g for p, g in built.items() if g}           # (a set none of his gear fills isn't written: the one above it is used)
        body = '\n'.join(weapon_lines(weapons) + set_lines(built, prios=prios))
        return GSD.format(head=head, name=name, job=job, sets=body).replace('\r\n', '\n')
    body = '\n'.join(must + weapon_lines(weapons) + set_lines(built, prios=prios))
    return STANDALONE.format(head=head, sets=body).replace('\r\n', '\n')


def path_for(character, job, folder):
    return os.path.join(folder, f'{character}_{job}.lua')


def write(path, text):
    """Never over a file that's there. The new file must load, or nothing is written."""
    import gs_loader
    if os.path.exists(path):
        raise FileExistsError(path)
    tmp = path + '.doctor-check.lua'
    open(tmp, 'w', encoding='utf-8', newline='\n').write(text)
    try:
        loaded = gs_loader.load(tmp)
    finally:
        os.remove(tmp)
    if loaded.error:
        raise ValueError('the new file would not load: ' + str(loaded.error))
    open(path, 'w', encoding='utf-8', newline='\r\n').write(text)
    return loaded
