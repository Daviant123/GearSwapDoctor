"""
GearSwap Doctor: every job's other sets (his request 2026-11-09: "instead of only finding what the best dps is when it does the scan and fixes, i want it to
look at the job and then make the sets best for the individual job by using ffxiah and ffxigi as a guide").

wsdist judges weapon skill, TP and nuke sets by damage; idle.py idle sets; pld.py a Paladin's tank sets; pup.py the automaton. Everything else a job wears
(fast cast, enhancing, enfeebling, songs, rolls, Quick Draw, Snapshot, Treasure Hunter, Blood Pacts, Ready, Geomancy, Blue Magic skill / cures / accuracy,
ability sets, Diffusion / Chain Affinity / Efflux ...) is judged here: what the set is for comes from its name and the job (focus_for), and each kind of set
has its points per stat and the game's caps (FOCUS). Numbers and sources: RESEARCH.md, "Every job's sets". Cures, Cursna, Regen and Waltz use healing.py's
formulas (the same as its Healing tab).
A Geomancer's luopan-out sets (sets.idle.Pet ...) are judged here too, by luopan.py: the luopan's damage taken to its cap, then its Regen, then yours.

The points are my judgement from the guides' orders (BG Wiki's spell / ability pages, FFXIAH's job guides and forum posts): the caps are the game's.
  Fast Cast        gear up to 80 % less what the job has (RDM 38, /RDM 15); song / enhancing / elemental casting time share the cap
  Snapshot         70 % in all; 10 from 5/5 merits, so 60 from gear (RNG, COR). Rapid Shot has no cap.
  Treasure Hunter  THF 8 in all (its traits give 3 at 99, so 5 from gear), other jobs 4 (BG Wiki)
  Phantom Roll     only the highest "Phantom Roll +n" counts (BG Wiki); then duration; Lanun Tricorne's "effects +50" = the job-bonus chance
  Blood Pact delay I and II stop at -15 each (BG Wiki)
  Magic burst      gear stops at 40 % (MBB II goes past it)
  Enhancing        duration first; Temper, Enspells, Barspells and Phalanx get stronger with skill (capped at 500 for most)
  Stoneskin        skill + 3 x MND - 190, at most 350 (a main-job RDM / WHM / SCH is there with no gear); Stoneskin+ gear goes past it, to 475
  Recast           gear haste (26 %) cuts it in full, Fast Cast by half its value (40 % at most): the game multiplies the two
"""
import functools
import math
import os
import re

import checks
import fixer
import healing
import luopan
import magic_skill
import pet_moves

# ------------------------------------------------------------------ what the item text says that the other modules don't read
RX = [(k, re.compile(rx)) for k, rx in [
    ('pr', r'"Phantom Roll" ?\+ ?(\d+)(?! *%)|(?<!")Phantom Roll ?\+(\d+)'), ('pr_dur', r'"Phantom Roll" effect duration ?\+ ?(\d+)'),
    ('pr_job', r'"Phantom Roll" effects \+(\d+)'), ('pr_delay', r'"Phantom Roll" (?:ability )?delay ?-(\d+)'),
    ('enf_eff', r'Enfeebling magic effect ?\+(\d+)'), ('enf_dur', r'Enfeebling magic (?:effect )?duration ?\+(\d+)'), ('macc_skill', r'Magic Accuracy skill ?\+(\d+)'),
    ('cast_enh', r'Enhancing magic (?:spell)?casting time ?-(\d+)'), ('cast_ele', r'Elemental magic (?:spell)?casting time ?-(\d+)'),
    ('cast_dark', r'Dark magic (?:spell)?casting time ?-(\d+)'), ('cast_blue', r'Blue magic (?:spell)?casting time ?-(\d+)'),
    ('cast_enf', r'Enfeebling magic (?:spell)?casting time ?-(\d+)'), ('cast_utsu', r'"?Utsusemi"? (?:spell)?casting time ?-(\d+)'),
    ('cast_ss', r'"?Stoneskin"? (?:spell)?casting time ?-(\d+)'), ('cast_geo', r'Geomancy (?:spell)?casting time ?-(\d+)'),
    ('enh_aug', r'Enh\. Mag\. eff\. dur\. ?\+(\d+)'), ('enf_aug', r'Enf\. Mag\. eff\. dur\. ?\+(\d+)'), ('refresh_pot', r'"Refresh" potency ?\+(\d+)'), ('ss', r'"Stoneskin" ?\+(\d+)'),
    ('crit_dmg', r'Critical hit damage ?\+(\d+)'), ('ready_delay', r'"Ready" (?:ability )?delay ?-(\d+)|Ready recast ?-(\d+)'),
    ('ready_tp', r'"Ready" TP Bonus ?\+(\d+)'), ('song_recast', r'Song recast delay ?-(\d+)'), ('nin_recast', r'Ninjutsu recast delay ?-(\d+)'),
    ('utsu', r'"Utsusemi" ?\+(\d+)'), ('step_acc', r'"Steps?" accuracy ?\+(\d+)'), ('jump_tp', r'Jumps? TP Bonus ?\+(\d+)|"Jump" TP Bonus ?\+(\d+)'),
    ('ds_pot', r'"Dread Spikes" (?:potency|absorption|effect) ?\+(\d+)%'), ('absorbtp', r'"Absorb-TP" (?:effect|absorbed) ?\+(\d+)'),
    ('absorb_pot', r'"Absorb" effect ?\+(\d+)%'),
    # (found unread 2026-12-29, BG Wiki's item pages: Archmage's Sabots +3 "Elemental magic status ailment effects +30" = Burn, Choke ... take 30 more off
    #  the stat and 15 more HP a tick; Vitiation Gloves +3 "Gain magic effect +30" = 30 more of the stat; Piety Pantaloons "Elemental resistance spells")
    ('ele_debuff', r'Elemental magic status (?:ailment effects?|down effect) ?\+(\d+)'), ('gain', r'"?Gain"? magic effects? ?\+(\d+)'),
    ('bar', r'Elemental resistance (?:spells|magic) ?\+(\d+)'), ('dark_dur', r'Dark magic (?:effect )?duration ?\+(\d+)'),
    ('blue_recast', r'Blue magic recast delay ?-(\d+)'),
    ('absorb_dur', r'"Absorb" effect duration ?\+(\d+)'), ('crit', r'Critical hit rate ?\+(\d+)'), ('charm', r'"Charm" ?\+(\d+)'),
    # (gs_create reads both into 'instr'; a song uses only the skill of the instrument held, and Horde Lullaby's reach only String skill)
    # (a Scholar's: "Light Arts"+24 / "Dark Arts"+24 is that much magic skill under the Arts, "Grimoire: Spellcasting time -13%" cuts the cast
    #  after Fast Cast, past its 80 % - BG Wiki Light Arts / Dark Arts, read 2026-12-29; healing.totals and numbers() use them)
    ('tp_bonus', r'(?<!"Ready" )(?<!Jump )(?<!Jumps )(?<!"Jump" )(?:"TP Bonus"|TP Bonus) ?\+(\d+)'),
    # (Dark Elemental "Magic Atk. Bonus"+28, Dark Elemental Magic Attack+15: for darkness only - Death; Occult Acumen: TP from the MP a nuke costs)
    # (stat_words writes it "Dark element bonus:28" before anything reads it)
    ('dark_aff', r'Dark element bonus:(\d+)|Dark Elemental (?:"Magic Atk\. Bonus"|Magic Attack) ?\+(\d+)'), ('occult', r'"Occult Acumen" ?\+(\d+)'),
    ('la_skill', r'"Light Arts" ?\+(\d+)'), ('da_skill', r'"Dark Arts" ?\+(\d+)'), ('grim_cast', r'Grimoire: Spellcasting time ?-(\d+)'),
    ('string', r'String instrument skill ?\+(\d+)'), ('wind', r'Wind instrument skill ?\+(\d+)'),
]]
PERP_RX = re.compile(r'(?<!:)(?<!:\s)(?<!:\s\s)(?:Avatar perpetuation|\bPerpetuation) cost ?-(\d+)')
FAVOR_RX = re.compile(r'"Avatar\'s Favor"(?: effect)? ?\+(\d+)')
JUG_RX = re.compile(r'Summoned Pet: Lv\. ?\+(\d+)')      # (Nukumi Earring, Gleti's Boots: a jug pet's level, not an automaton's)
PERP_CAP = 14                  # (BG Wiki: an avatar costs 15 MP a tick at 99 and never less than 1)
# a word in quotes that is a stat, not an ability (so it doesn't count as "boosts the ability")
NOT_ABILITY = {'fast cast', 'refresh', 'regen', 'store tp', 'double attack', 'triple attack', 'dual wield', 'magic atk. bonus', 'magic def. bonus',
               'treasure hunter', 'snapshot', 'rapid shot', 'subtle blow', 'subtle blow ii', 'cure', 'conserve mp', 'counter', 'recycle', 'zanshin',
               'kick attacks', 'martial arts', 'skillchain bonus', 'occ. quickens spellcasting', 'mag. atk. bns.', 'm. def. b.', 'drain', 'aspir',
               'regain', 'dbl. atk.', 'triple atk.', 'quadruple attack', 'blood pact', 'fencer', 'conserve tp', 'resist', 'stoneskin', 'phalanx',
               'occult acumen', 'magic burst damage', 'save tp', 'quick magic', 'store tp ii'}
QUOTE_RX = re.compile(r'"([^"]{3,40})"(?:[^"+\-\n|]{0,26}?)?(?:\s*([+\-])\s*(\d+))?')


def parse(text):
    """{stat: value}: the job-set stats of an item's text or one augment that healing.parse_text, gs_create.parse and pld.parse don't read."""
    own = healing.own(text)
    out = {}
    for k, rx in RX:
        n = sum(int(y) for x in rx.findall(own) for y in (x if isinstance(x, tuple) else (x,)) if y)
        if n:
            out[k] = n
    for dur, aug in (('enh_dur', 'enh_aug'), ('enf_dur', 'enf_aug')):
        if aug in out:                                      # (an augment's duration counts for the piece as duration; healing.totals multiplies the two)
            out[dur] = out.get(dur, 0) + out[aug]
    if 'Enhances "Aquaveil"' in own or '"Aquaveil" +' in own:
        out['aquaveil'] = 1
    if 'Enhances "Fast Cast" effect' in own and 'fast' not in healing.parse_text(text):      # (90 older pieces give no number: Loquac. Earring ...)
        out['fast'] = 2
    # the wyvern's lines come after "Wyvern:" (cut above): read from the whole text (Dragoon breath sets, his request 2026-11-21)
    for k, rx in WYVERN_RX:
        n = sum(int(y) for x in rx.findall(text) for y in (x if isinstance(x, tuple) else (x,)) if y)
        if n:
            out[k] = n
    # (an avatar's upkeep and Favor: the words often come after the "Avatar:" part, so from the whole text; "Weather: ...", "Latent effect: ..." and one
    #  avatar's own cost - "Carbuncle: Perpetuation cost -1" - don't count)
    for k, rx in (('perp', PERP_RX), ('favor', FAVOR_RX), ('jug_lvl', JUG_RX)):
        n = sum(int(x) for x in rx.findall(text))
        if n:
            out[k] = n
    if 'favor' not in out and 'Enhances "Avatar\'s Favor"' in text:
        out['favor'] = 1
    if "enhances effect of wyvern's breath" in text.lower() or 'increases breath damage' in own.lower():
        out['breath_enh'] = 1
    return out


# Wyvern breath (BG Wiki "Wyvern (Dragoon Pet)", read 2026-11-21): elemental breath = floor(floor(current HP / 6 + 15 + JP x 10) x (1 + Enhances / 256))
# x (1 + Breath+ / 100 + Deep Breathing); Healing Breath also grows with the wyvern's HP. "Enhances Breath" gear tops out at 96/256 (May 2025).
WYVERN_RX = [(k, re.compile(rx)) for k, rx in [
    ('wyv_hp', r'Wyvern: HP ?\+(\d+)(?!\d*%)'), ('wyv_hp_pct', r'Wyvern: HP ?\+(\d+)%'), ('wyv_lvl', r'Wyvern: Lv\. ?\+(\d+)'),
    ('breath_plus', r'(?:Wyvern: )?Breath ?\+(\d+)(?!%)'),
]]
WYVERN_HP = 1640               # (a level 99 wyvern's HP, about: what 1 HP is worth, ~0.06 % breath damage each)


# "Enhances Fast Cast effect" with no number: BG Wiki's values where they differ from the 2 % counted for the rest
FAST_NAMED = {'witful belt': 3, 'swith cape': 3, 'swith cape +1': 4}
# 'Enhances "Stoneskin" effect' with no number: the HP each adds past the cap (BG Wiki Stoneskin, read 2026-12-18; Nodens Gorget's text says +30)
SS_NAMED = {'stone gorget': 30, 'stone mufflers': 30, 'siegel sash': 20, 'haven hose': 20, 'earthcry earring': 10, 'shedir seraweels': 35}


@functools.lru_cache(maxsize=None)          # (asked millions of times while a set is searched, always about the same few hundred names)
def norm(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def quoted(text):
    """{ability (normalised): n} for the abilities an item's own text names: 'Enhances "Diffusion" effect' -> {'diffusion': 1}; '"Chain Affinity"+24' -> 24."""
    cut = healing.CUT_RX.search(text or '')
    own = (text or '')[:cut.start()] if cut else (text or '')
    out = {}
    for name, sign, n in QUOTE_RX.findall(own):
        if name.lower() in NOT_ABILITY:
            continue
        k = norm(name)
        out[k] = max(out.get(k, 0), int(n) if n and sign == '+' else 1)
    return out


def boosts(c, ability):
    """How much an item boosts this ability (0: not at all). 'Samba' gear boosts Haste Samba; 'Step' gear any Step."""
    a = norm(ability)
    if not a:
        return 0
    q = c.get('quoted') or {}
    if a in q:
        return q[a]
    names = (c.get('name') or '').lower(), (c.get('enl') or '').lower()
    for piece, ab in RELIC.items():                 # (a relic whose text doesn't name the ability: its hidden augment does)
        if a in [norm(x) for x in (ab if isinstance(ab, tuple) else (ab,))] and any(n.startswith(piece) for n in names):
            return 1
    for fam in FAMILY:
        if a.endswith(fam) and fam in q:
            return q[fam]
    return 0


# relic pieces that boost an ability with a hidden augment, so their item text doesn't say so (2026-11-10 research: BG Wiki Community Blue Mage Guide,
# Community Corsair Guide). PLD's are in pld.JA_GEAR.
RELIC = {'luhlaza charuqs': 'Diffusion', 'luh. charuqs': 'Diffusion', 'luhlaza bazubands': 'Azure Lore', 'luh. bazubands': 'Azure Lore',
         # (BG Wiki Community Rune Fencer Guide's ability table, Ninja page, 2026-12-29)
         'futhark trousers': ('Valiance', 'Vallation'), 'futhark boots': 'Rayke', 'futhark coat': 'Elemental Sforzo', "evasionist's cape": 'Embolden',
         'mochizuki chainmail': 'Sange', 'mochi. chainmail': 'Sange',
         'lanun bottes': 'Wild Card', 'lanun trews': 'Snake Eye', 'lanun gants': 'Fold'}

FAMILY = ('samba', 'step', 'steps', 'jig', 'jump', 'waltz', 'flourish', 'flourishes', 'maneuver', 'roll', 'rune', 'ward', 'effusion')

# ------------------------------------------------------------------ the game's lists
_SPELLS = _ABILS = None
SKILL = {32: 'divine', 33: 'healing', 34: 'enhancing', 35: 'enfeebling', 36: 'elemental', 37: 'dark', 38: 'summoning', 39: 'ninjutsu', 40: 'singing',
         43: 'blue', 44: 'geomancy'}


def spells():
    """{normalised spell name: (name, skill kind, targets)} from Windower's res\\spells.lua."""
    global _SPELLS
    if _SPELLS is None:
        _SPELLS = {}
        rx = re.compile(r'en="([^"]+)".*?\bskill=(\d+).*?\btargets=(\d+)')
        try:
            for line in open(os.path.join(checks.WINDOWER, 'res', 'spells.lua'), encoding='utf-8'):
                m = rx.search(line)
                if m:
                    _SPELLS.setdefault(norm(m.group(1)), (m.group(1), SKILL.get(int(m.group(2))), int(m.group(3))))
        except OSError:
            pass
    return _SPELLS


def abilities():
    """{normalised name: name} of every job ability (res\\job_abilities.lua)."""
    global _ABILS
    if _ABILS is None:
        _ABILS = {}
        try:
            for n in re.findall(r'\ben="([^"]+)"', open(os.path.join(checks.WINDOWER, 'res', 'job_abilities.lua'), encoding='utf-8').read()):
                _ABILS.setdefault(norm(n), n)
        except OSError:
            pass
    return _ABILS


# ------------------------------------------------------------------ what each kind of set is judged by
# pts: points for one of each stat (after its cap); show: what the words list; how: one line on what matters (from the guides)
_DT = {'phys': 0.3, 'magic': 0.3}
FOCUS = {
    'Fast cast': {'pts': {'fast': 10, 'grim_fast': 10, 'quick': 3, 'phys': 0.2, 'magic': 0.2, 'HP': 0.002, 'MP': 0.002}, 'show': ['fast', 'quick'],
                  'how': 'Fast Cast up to the 80 % cap (with what your job gives), then Quick Magic. Past the cap does nothing.'},
    'Fast cast: songs': {'pts': {'fast': 10, 'grim_fast': 10, 'quick': 2, 'phys': 0.2, 'magic': 0.2}, 'show': ['fast'], 'cast': ('song_fast',),
                         'how': 'Fast Cast + song casting time, one cap of 80 %.'},
    'Fast cast: enhancing': {'pts': {'fast': 10, 'grim_fast': 10, 'quick': 3, 'phys': 0.2, 'magic': 0.2}, 'show': ['fast'], 'cast': ('cast_enh',),
                             'how': 'Fast Cast + enhancing magic casting time, one cap of 80 %.'},
    # (Stoneskin's own casting time - Doyen Pants, Umuthi Hat ... - does nothing for Haste, Refresh or any other enhancing spell, 2026-12-29)
    'Fast cast: Stoneskin': {'pts': {'fast': 10, 'grim_fast': 10, 'quick': 3, 'phys': 0.2, 'magic': 0.2}, 'show': ['fast'], 'cast': ('cast_enh', 'cast_ss'),
                             'how': 'Fast Cast + enhancing magic and Stoneskin casting time, one cap of 80 %.'},
    'Fast cast: elemental': {'pts': {'fast': 10, 'grim_fast': 10, 'quick': 3, 'phys': 0.2, 'magic': 0.2}, 'show': ['fast'], 'cast': ('cast_ele',),
                             'how': 'Fast Cast + elemental casting time, one cap of 80 %. Impact keeps its cloak.'},
    'Fast cast: ninjutsu': {'pts': {'fast': 10, 'quick': 2, 'phys': 0.4, 'magic': 0.4}, 'show': ['fast', 'quick'],
                            'how': 'Fast Cast to 80 %; a mastered Ninja\'s job points take 20 % off ninjutsu casting, so 60 is enough.'},
    'Fast cast: Utsusemi': {'pts': {'fast': 10, 'grim_fast': 10, 'quick': 2, 'phys': 0.5, 'magic': 0.5}, 'show': ['fast', 'phys'], 'cast': ('cast_utsu',),
                            'how': 'Fast Cast + Utsusemi casting time, one cap of 80 %; you are being hit, so damage taken next.'},
    'Fast cast: blue magic': {'pts': {'fast': 10, 'grim_fast': 10, 'quick': 3, 'phys': 0.2, 'magic': 0.2}, 'show': ['fast'], 'cast': ('cast_blue',),
                              'how': 'Fast Cast + blue magic casting time, one cap of 80 %.'},
    'Fast cast: geomancy': {'pts': {'fast': 10, 'grim_fast': 10, 'quick': 3, 'phys': 0.2, 'magic': 0.2}, 'show': ['fast'], 'cast': ('cast_geo',),
                            'how': 'Fast Cast + geomancy casting time, one cap of 80 %.'},
    # (recast sets: Fast Cast and gear haste are scored together as the recast they cut, recast_cut; 'haste' is the points for 1 % of it)
    'Spell recast': {'pts': {'fast': 4, 'haste': 4, 'sird': 0.5, 'conserve': 0.3, 'phys': 0.5, 'magic': 0.5}, 'show': ['fast', 'haste', 'phys'],
                     'how': 'Recast: gear haste cuts it by its full value (26 % at most), Fast Cast by half (it doesn\'t speed the cast in this set); '
                            'then damage taken.'},
    'Spell, not interrupted': {'pts': {'sird': 6, 'phys': 2, 'magic': 2, 'enmity': 0.5, 'HP': 0.02}, 'show': ['sird', 'phys'],
                               'how': 'Spell interruption down (102 % with 5/5 merits means never), then damage taken.'},
    # enhancing (BG Wiki Enhancing_Magic: duration gear multiplies; most skill-based spells stop at 500 skill)
    'Enhancing duration': {'pts': {'enh_dur': 8, 'enh_skill': 0.5, 'conserve': 0.3, 'fast': 0.5, 'MND': 0.05}, 'show': ['enh_dur', 'enh_skill'],
                           'how': 'Enhancing magic duration first (Haste, Flurry, Protect, Shell, Refresh on others ...); skill does nothing for these.'},
    # (sets.buff.ComposureOther: 2 / 3 / 4 / 5 Lethargy pieces make it last 10 / 20 / 35 / 50 % longer, on top of all other duration gear)
    'Enhancing duration: Composure': {'pts': {'enh_dur': 8, 'enh_skill': 0.2, 'conserve': 0.3, 'fast': 0.5, 'MND': 0.05}, 'show': ['enh_dur', 'composure'],
                                      'how': 'Enhancing magic on other people under Composure: 2 / 3 / 4 / 5 Lethargy pieces make it last 10 / 20 / 35 / 50 % '
                                             'longer, multiplied with every other duration piece.'},
    'Enhancing skill': {'pts': {'enh_skill': 3, 'enh_dur': 2, 'conserve': 0.2, 'MND': 0.1, 'gain': 30}, 'show': ['enh_skill', 'enh_dur'],
                        'how': 'Enhancing magic skill (Temper, Enspells, Gain, Barspells get stronger with it, most stop at 500), then duration.'},
    'Barspells': {'pts': {'enh_skill': 3, 'enh_dur': 2, 'MND': 0.1, 'bar': 15}, 'show': ['enh_skill', 'enh_dur'],
                  'how': 'Enhancing magic skill (5 skill = 1 more resistance) and "Elemental resistance spells" gear, then duration.'},
    'Refresh (cast)': {'pts': {'refresh_pot': 40, 'enh_dur': 8, 'enh_skill': 0.2, 'fast': 0.3}, 'show': ['refresh_pot', 'enh_dur'],
                       'how': 'Refresh potency gear first (each +1 is 1 more MP a tick), then enhancing duration.'},
    # (scored as the HP it absorbs, stoneskin(): 'ss' is the points for 1 HP; skill and MND count only below the 350 cap)
    'Stoneskin': {'pts': {'ss': 2, 'enh_skill': 1, 'MND': 2, 'sird': 1.5, 'phys': 0.5, 'magic': 0.5, 'enh_dur': 0.3, 'conserve': 0.2},
                  'show': ['ss', 'sird', 'phys'],
                  'how': 'HP it absorbs: skill + 3 x MND - 190 stops at 350 (a RDM, WHM or SCH is there with no gear); Stoneskin+ gear goes past it '
                         '(475 at most). Then interruption down and damage taken.'},
    'Aquaveil': {'pts': {'aquaveil': 40, 'sird': 5, 'enh_dur': 2, 'enh_skill': 0.2}, 'show': ['aquaveil', 'sird'],
                 'how': 'Aquaveil gear (an extra interruption it blocks), then spell interruption down and duration.'},
    'Phalanx': {'pts': {'phalanx': 30, 'enh_skill': 1, 'enh_dur': 2, 'phys': 0.5, 'magic': 0.5}, 'show': ['phalanx', 'enh_skill', 'enh_dur'],
                'how': 'Phalanx +n gear, then Enhancing skill (1 more a hit about every 28 skill above 300, to 500), then duration.'},
    # enfeebling (BG Wiki: a resisted spell does nothing; magic accuracy first, then skill and the stat the spell uses. Magic Accuracy page:
    #  1 skill = 1 magic accuracy, so where landing counts the skill has magic accuracy's points here since 2.74 - it had half to two thirds)
    'Enfeebling (MND)': {'pts': {'macc': 2, 'enf_skill': 2, 'MND': 1.2, 'enf_eff': 4, 'enf_dur': 2, 'macc_skill': 2}, 'show': ['macc', 'enf_skill', 'MND'],
                         'how': 'Magic accuracy, Enfeebling skill and MND (Slow, Paralyze, Silence, Addle, Distract, Frazzle); enfeebling effect gear next.'},
    'Enfeebling (INT)': {'pts': {'macc': 2, 'enf_skill': 2, 'INT': 1.2, 'enf_eff': 4, 'enf_dur': 2, 'macc_skill': 2}, 'show': ['macc', 'enf_skill', 'INT'],
                         'how': 'Magic accuracy, Enfeebling skill and INT (Blind, Gravity, Sleep, Bind, Break, Poison, Dispel).'},
    'Enfeebling (skill)': {'pts': {'enf_skill': 3, 'macc': 1, 'MND': 0.5, 'enf_eff': 5, 'enf_dur': 1, 'macc_skill': 1}, 'show': ['enf_skill', 'macc'],
                           'how': 'Enfeebling skill first: Distract III, Frazzle III, Poison II and the like get stronger with it.'},
    'Enfeebling (accuracy)': {'pts': {'macc': 3, 'enf_skill': 3, 'MND': 0.6, 'INT': 0.6, 'macc_skill': 3, 'enf_dur': 1}, 'show': ['macc', 'enf_skill'],
                              'how': 'Landing it: magic accuracy and Enfeebling skill (sets for tough monsters, Dia / Bio, Inundation).'},
    'Elemental enfeeble': {'pts': {'macc': 2, 'INT': 1.5, 'ele_skill': 2, 'macc_skill': 2, 'ele_debuff': 4}, 'show': ['macc', 'INT', 'ele_debuff', 'ele_skill'],
                           'how': 'Burn, Choke, Frost ...: "Elemental magic status ailment effects" gear (it lowers the stat by that much more), INT and magic accuracy, Elemental skill.'},
    # (2026-12-29: cast with Elemental Magic skill, and a point of skill lands it like a point of magic accuracy)
    'Impact': {'pts': {'macc': 2.5, 'ele_skill': 2.5, 'macc_skill': 2.5, 'INT': 1}, 'show': ['macc', 'ele_skill', 'INT'],
               'how': 'Impact (its cloak kept): magic accuracy first, it lowers every stat of the monster.'},
    # dark magic
    # (amount = what Dark magic skill gives x (1 + Drain / Aspir potency) x (1 + darkness attack) - nothing else, not INT, not Magic Atk. Bonus:
    #  BG Wiki Category:Drain/Aspir Spell, 2026-12-29; worked out in numbers(). Until then Pixie Hairpin +1 counted for nothing here)
    'Drain and Aspir': {'pts': {'drain': 6, 'dark_skill': 1, 'dark_aff': 6, 'macc': 1, 'INT': 0.3, 'fast': 0.2}, 'show': ['drain', 'dark_skill', 'macc'],
                        'how': 'How much it drains: Dark magic skill x "Drain" and "Aspir" potency x darkness attack (Pixie Hairpin +1, Archon Ring); then magic accuracy.'},
    'Absorb': {'pts': {'macc': 3, 'dark_skill': 3, 'absorb_dur': 2, 'dark_dur': 2, 'absorb_pot': 2, 'INT': 0.4, 'macc_skill': 3}, 'show': ['macc', 'dark_skill', 'absorb_dur'],
               'how': 'Absorb spells: magic accuracy (a resist takes nothing), Dark skill, Absorb duration.'},
    'Stun': {'pts': {'macc': 3, 'dark_skill': 3, 'INT': 0.3, 'fast': 1, 'haste': 1, 'macc_skill': 3}, 'show': ['macc', 'dark_skill', 'fast'],
             'how': 'Stun: magic accuracy and Dark skill; gear haste and Fast Cast (at half) make it ready again sooner.'},
    'Dread Spikes': {'pts': {'ds_absorb': 0.05, 'phys': 1, 'magic': 0.5, 'fast': 0.1}, 'show': ['ds_absorb', 'hp', 'ds_pot'],
                     'how': 'Dread Spikes absorbs up to your max HP when cast x 0.5 x (1 + Dread Spikes potency): Heathen\'s Cuirass +3 +55 %, '
                            'Crepuscular Scythe +50 % (BG Wiki). Max HP and potency first.'},
    'Absorb-TP': {'pts': {'absorbtp': 4, 'macc': 3, 'dark_skill': 3, 'absorb_pot': 2, 'macc_skill': 3, 'INT': 0.3}, 'show': ['absorbtp', 'macc', 'dark_skill'],
                  'how': '"Absorb-TP" effect (Heathen\'s Gauntlets +3 +30 %), then magic accuracy and Dark magic skill.'},
    'Dark magic': {'pts': {'dark_skill': 3, 'macc': 1, 'INT': 0.3, 'dark_dur': 1}, 'show': ['dark_skill', 'macc'], 'how': 'Dark magic skill (Endark, Bio, Dread Spikes ...).'},
    # divine / enmity
    'Flash': {'pts': {'enmity': 4, 'macc': 1.5, 'div_skill': 1, 'phys': 0.5, 'magic': 0.5}, 'show': ['enmity', 'macc'],
              'how': 'Flash for hate: enmity +, magic accuracy so it lands.'},
    'Enmity': {'pts': {'enmity': 5, 'phys': 1.5, 'magic': 1.5, 'HP': 0.02, 'sird': 0.3, 'ja': 60}, 'show': ['enmity', 'phys', 'magic', 'ja'],
               'how': 'Enmity +, then damage taken (you hold hate, so you are hit).'},
    # songs (BG Wiki: All songs +n raises every song; duration %; dummy songs must be short so a real song never gets knocked off - RESEARCH.md "Bard songs")
    # (Singing + instrument skill only counts up to the song's skill cap: song_skill_cap; past it, and for Ballad, it does nothing)
    # (BG Wiki "Obamiwannabuffya" Bard guide: "first maximize potency with Song+/All Song+ gear, then stack song duration in the other slots";
    #  so +1 is worth about 16 % duration: Inyanga Shalwar +2's 17 % beats Fili Rhingrave's Ballad +1, Mousai Seraweels +1's Minne +2
    #  beats it - both as the guide says. CHR and magic accuracy do nothing for a buff song.)
    'Songs: buff': {'pts': {'songs': 95, 'song_one': 95, 'song_dur': 6, 'song_skill_use': 0.3, 'phys': 0.2, 'magic': 0.2},
                    'show': ['songs', 'song_one', 'song_dur', 'song_skill'],
                    'how': 'All songs +n and the song\'s own +n first (each step makes it stronger), then song duration; Singing + instrument skill only '
                           'up to the song\'s cap (about 900 together). The instrument the set names counts (Gjallarhorn All songs +4, Marsyas +50 %, '
                           'Daurdabla +30 %) and so does Carnwenhan (+50 %), but the Doctor never changes the instrument or the ammo slot.'},
    'Songs: enfeeble': {'pts': {'macc': 2, 'CHR': 1.2, 'sing': 1, 'instr': 0.8, 'songs': 8, 'song_one': 8, 'song_dur': 3}, 'show': ['macc', 'CHR', 'sing', 'song_one'],
                        'how': 'Lullaby, Elegy, Threnody, Finale: magic accuracy, CHR and Singing / instrument skill; the song\'s own +n (Lullaby +, '
                               'Threnody +) and All songs +n make it last longer or land better.'},
    # (BG Wiki Horde Lullaby II / Lullaby: only String skill sets the reach - 5 yalms at 405, 6 at 486, 7 at 567, 8 at 648 - and a wind instrument
    #  fixes it at 4; wind skill does nothing here)
    'Songs: Horde Lullaby': {'pts': {'string': 3, 'macc': 1.5, 'CHR': 1, 'sing': 0.5, 'songs': 6, 'song_one': 6, 'song_dur': 1},
                             'show': ['string', 'macc', 'CHR', 'song_one'],
                             'how': 'Horde Lullaby\'s reach grows only with String instrument skill (5 / 6 / 7 / 8 yalms at 405 / 486 / 567 / 648), so String '
                                    'skill first, then magic accuracy and CHR. Sing it with a harp: a horn fixes the reach at 4 yalms.'},
    'Songs: dummy': {'pts': {'fast': 2, 'song_fast': 2, 'phys': 1, 'magic': 1, 'song_dur': -10, 'songs': -2}, 'show': ['song_dur', 'phys'],
                     'how': 'A dummy song is overwritten first: it must be SHORT (no song duration gear), so damage taken and fast cast instead.'},
    # ranged
    'Snapshot': {'pts': {'snap': 6, 'rapid': 3, 'racc': 0.02, 'phys': 0.1}, 'show': ['snap', 'rapid'],
                 'how': 'Snapshot to 70 % (5/5 merits give 10, so 60 from gear), then Rapid Shot (no cap).'},
    'Ranged shots': {'pts': {'racc': 1, 'ratt': 0.5, 'AGI': 0.5, 'stp': 3, 'recycle': 0.5, 'trueshot': 2, 'crit_dmg': 0.3, 'phys': 0.3, 'magic': 0.3},
                     'show': ['racc', 'ratt', 'stp'],
                     'how': 'Shooting for TP: Store TP, ranged accuracy, then attack and AGI, True Shot; your gun / bow and ammo stay.'},
    'Ranged shots: accuracy': {'pts': {'racc': 2, 'ratt': 0.3, 'AGI': 0.6, 'stp': 1.5, 'trueshot': 1, 'phys': 0.2, 'magic': 0.2}, 'show': ['racc', 'stp'],
                               'how': 'Hitting a tough monster: ranged accuracy first, then Store TP.'},
    'Ranged shots: critical': {'pts': {'crit': 6, 'crit_dmg': 3, 'racc': 0.8, 'ratt': 0.5, 'AGI': 0.5, 'stp': 1, 'phys': 0.2, 'magic': 0.2}, 'show': ['crit', 'crit_dmg', 'racc'],
                               'how': 'Critical hit rate and damage (with Triple Shot / Hover Shot crits), then ranged accuracy.'},
    'Phantom Roll': {'pts': {'pr': 30, 'pr_dur': 0.4, 'pr_job': 0.3, 'pr_delay': 1, 'ja': 40, 'phys': 0.2, 'magic': 0.2}, 'show': ['pr', 'pr_dur', 'ja'],
                     'how': 'Only the highest "Phantom Roll +n" counts (BG Wiki), then roll duration; Lanun Tricorne gives the job bonus chance.'},
    'Quick Draw: damage': {'pts': {'qd': 3, 'matk': 3, 'mdmg': 1.5, 'macc': 1, 'AGI': 0.5, 'ja': 20}, 'show': ['qd', 'matk', 'macc'],
                           'how': 'Quick Draw damage and Magic Atk. Bonus (it is a magic shot), then magic accuracy and AGI.'},
    'Quick Draw: accuracy': {'pts': {'macc': 3, 'AGI': 1, 'qd': 0.3, 'ja': 20}, 'show': ['macc', 'AGI'],
                             'how': 'Light / Dark Shot only land: magic accuracy and AGI (BG Wiki: Marksmanship skill does not count).'},
    'Treasure Hunter': {'pts': {'th': 100, 'phys': 0.3, 'magic': 0.3, 'acc': 0.01}, 'show': ['th', 'phys'],
                        'how': 'Treasure Hunter: THF stops at 8 (traits 3 + gear 5), other jobs at 4 from gear (BG Wiki). Only its own slots change.'},
    # pets
    'Blood Pact delay': {'pts': {'bp1': 20, 'bp2': 20, 'smn_skill': 0.1, 'phys': 0.1}, 'show': ['bp1', 'bp2'],
                         'how': 'Blood Pact delay I and II: -15 each at most (BG Wiki).'},
    'Blood Pact: physical': {'pts': {'ava_att': 2, 'ava_acc': 1.5, 'ava_lvl': 40, 'ava_da': 6, 'ava_crit': 4, 'bp_dmg': 3, 'smn_skill': 0.3, 'ava_ta': 9, 'ava_str': 0.5, 'ava_dex': 0.5, 'ava_vit': 0.1, 'ava_racc': 0.1, 'ava_ratt': 0.1, 'ava_dmg': 6, 'ava_tpb': 0.01, 'ava_all': 1}, 'show': ['ava_att', 'ava_acc', 'bp_dmg'],
                             'how': "the pact's damage on your monster: the avatar's level, attack, accuracy, double attack, crits and Blood Pact damage"},
    'Blood Pact: magic': {'pts': {'ava_matk': 3, 'ava_macc': 1.5, 'ava_lvl': 40, 'bp_dmg': 7.5, 'smn_skill': 0.3, 'ava_int': 1, 'ava_mdmg': 0.3, 'ava_mcrit': 1, 'ava_dmg': 6, 'ava_tpb': 0.05, 'ava_all': 1}, 'show': ['ava_matk', 'ava_macc', 'bp_dmg'],
                          'how': "the pact's damage on your monster: the avatar's level, Magic Atk. Bonus, TP Bonus, INT and Blood Pact damage; magic accuracy a little"},
    # (BG Wiki Flaming Crush: two physical hits and one magic hit, so the avatar's attack and its Magic Atk. Bonus both count)
    'Blood Pact: hybrid': {'pts': {'ava_att': 1.2, 'ava_acc': 1.2, 'ava_matk': 1.8, 'ava_macc': 0.8, 'ava_lvl': 40, 'ava_da': 2, 'ava_crit': 2, 'bp_dmg': 5, 'smn_skill': 0.3, 'ava_ta': 9, 'ava_str': 0.5, 'ava_dex': 0.5, 'ava_vit': 0.1, 'ava_racc': 0.1, 'ava_ratt': 0.1, 'ava_dmg': 6, 'ava_tpb': 0.01, 'ava_all': 1, 'ava_int': 1, 'ava_mdmg': 0.3, 'ava_mcrit': 1},
                           'show': ['ava_att', 'ava_acc', 'ava_matk', 'bp_dmg'],
                           'how': 'Flaming Crush: two physical hits and one magic hit, so Blood Pact damage first, then the avatar\'s attack, accuracy and Magic Atk. Bonus.'},
    # (sets.idle.Avatar, sets.idle.PDT.Avatar: what you stand in with an avatar out. It eats 15 MP a tick at 99; every "perpetuation cost -1" and every
    #  Refresh +1 is one MP a tick, and the cost never goes under 1: 14 from gear. The avatar's level is on the ammo: without it the avatar is level 99)
    'Avatar out': {'pts': {'perp': 40, 'refresh': 32, 'favor': 12, 'ava_lvl': 40, 'phys': 5, 'magic': 5, 'regen': 3, 'smn_skill': 0.3, 'move': 0.3, 'meva': 0.05},
                   'show': ['perp', 'refresh', 'favor', 'phys'],
                   'how': 'An avatar costs 15 MP a tick at 99: perpetuation cost down (14 is all that counts) and Refresh first, its level from the ammo and '
                          'Avatar\'s Favor gear, then your own damage taken.'},
    'Avatar out: damage taken': {'pts': {'perp': 12, 'refresh': 8, 'favor': 3, 'ava_lvl': 40, 'phys': 12, 'magic': 12, 'regen': 1, 'smn_skill': 0.1, 'meva': 0.05},
                                 'show': ['phys', 'perp', 'refresh'],
                                 'how': 'Staying alive with an avatar out: your damage taken (50 % is the cap), then perpetuation cost down (14 counts) and Refresh.'},
    'Blood Pact: accuracy': {'pts': {'ava_macc': 3, 'smn_skill': 2, 'ava_lvl': 40}, 'show': ['ava_macc', 'smn_skill'],
                             'how': 'Avatar enfeebling pacts: the avatar\'s magic accuracy and Summoning skill.'},
    'Blood Pact: skill': {'pts': {'smn_skill': 3, 'ava_lvl': 10, 'MP': 0.01}, 'show': ['smn_skill'],
                          'how': 'Ward pacts get stronger and last longer with Summoning skill.'},
    'Ready: physical': {'pts': {'pet_att': 2, 'pet_acc': 1.5, 'pet_lvl': 40, 'pet_da': 5, 'ready_tp': 0.05, 'jug_lvl': 40, 'pet_ta': 7,
                                  'pet_crit': 2, 'pet_str': 0.5, 'pet_dex': 0.5, 'pet_dmg': 6, 'pet_tpb': 0.05, 'pet_all': 1, 'pet_wdmg': 3}, 'show': ['pet_att', 'pet_acc'],
                        'how': "the move's damage on your monster: the pet's level, TP bonus, attack, accuracy and double attack"},
    'Ready: magic': {'pts': {'pet_matk': 3, 'pet_macc': 1.5, 'pet_lvl': 40, 'ready_tp': 0.05, 'jug_lvl': 40, 'pet_int': 0.3, 'pet_mdmg': 0.3, 'pet_mcrit': 1,
                               'pet_dmg': 6, 'pet_tpb': 0.05, 'pet_all': 0.3}, 'show': ['pet_matk', 'pet_macc'],
                     'how': "the move's damage: the pet's TP bonus, Magic Atk. Bonus and INT; magic accuracy a little"},
    'Ready recast': {'pts': {'ready_delay': 20, 'phys': 0.2, 'magic': 0.2}, 'show': ['ready_delay'], 'how': 'Ready / Sic recast down.'},
    # (points = % breath damage, about: 1 wyvern HP = 100 / (HP + 90) %, HP +10 % = that x 164, Breath+ 1 = about 0.5 %, a level = about 9 HP;
    # "Enhances effect of wyvern's breath" gives no number in its text: counted as 8/256, about 3 %, until a page gives the piece's own)
    'Wyvern breath': {'pts': {'wyv_hp': 100 / (WYVERN_HP + 90), 'wyv_hp_pct': WYVERN_HP / (WYVERN_HP + 90), 'wyv_lvl': 900 / (WYVERN_HP + 90),
                              'breath_plus': 0.5, 'breath_enh': 3.1, 'phys': 0.05, 'magic': 0.05},
                      'show': ['wyv_hp', 'wyv_hp_pct', 'breath_plus', 'breath_enh'],
                      'how': ("Wyvern breath (BG Wiki): grows with the wyvern's current HP (HP / 6), \"Enhances breath\" gear (to 96/256) and Breath+. "
                              "Healing Breath heals more with more wyvern HP too. In % breath damage, about.")},
    'Geocolure': {'pts': {'geomancy': 30, 'geo_skill': 2, 'bell': 2, 'conserve': 0.5, 'fast': 0.1}, 'show': ['geomancy', 'geo_skill', 'bell'],
                  'how': 'Geomancy +n (Dunna, Idris) and Geomancy / Handbell skill (Luopan potency grows with it, to 900 in all).'},
    'Indicolure': {'pts': {'geomancy': 30, 'indi_dur': 3, 'geo_skill': 2, 'bell': 2, 'conserve': 0.3}, 'show': ['geomancy', 'indi_dur', 'geo_skill'],
                   'how': 'Geomancy +n and skill like a Geo- spell, plus Indicolure duration.'},
    # (Entrust: an Indi- spell on a party member gets no Geomancy + from gear - BG Wiki Compendium of Colure, 2026-12-07 - so skill
    # and duration only: Gada / Solstice, not Idris)
    'Entrust': {'pts': {'indi_dur': 3, 'geo_skill': 2, 'bell': 2, 'conserve': 0.3}, 'show': ['indi_dur', 'geo_skill', 'bell'],
                'how': 'An Indi- spell given with Entrust: Geomancy + from gear does nothing for it, so skill (to 900) and Indicolure duration.'},
    # ninjutsu
    'Utsusemi': {'pts': {'utsu': 40, 'fast': 1, 'haste': 1, 'nin_recast': 2, 'phys': 1, 'magic': 0.5}, 'show': ['utsu', 'fast', 'phys'],
                 'how': 'Utsusemi +n (one more shadow), then recast: gear haste, and Fast Cast at half its value.'},
    'Ninjutsu enfeeble': {'pts': {'macc': 2.5, 'nin_skill': 2.5, 'INT': 0.3, 'macc_skill': 2.5}, 'show': ['macc', 'nin_skill'],
                          'how': 'Kurayami, Hojo, Aisha, Yurin, Jubaku: magic accuracy and Ninjutsu skill.'},
    'Ninjutsu damage': {'pts': {'matk': 3, 'nin_dmg': 1.5, 'mdmg': 1.5, 'INT': 1, 'macc': 1, 'nin_skill': 1}, 'show': ['matk', 'nin_dmg', 'macc'],
                        'how': 'Katon, Doton, Raiton ...: Magic Atk. Bonus, Ninjutsu damage, INT, magic accuracy; Ninjutsu skill a little.'},
    'Ninjutsu burst': {'pts': {'mbb': 12, 'mbb2': 16, 'matk': 3, 'nin_dmg': 1.5, 'mdmg': 1.5, 'INT': 1, 'macc': 1, 'nin_skill': 1}, 'show': ['mbb', 'matk', 'macc'],
                       'how': 'Magic burst damage first (40 % cap from gear, II past it), then as a nuke.'},
    'Ninjutsu skill': {'pts': {'nin_skill': 3, 'macc': 0.3, 'enmity': 0.5}, 'show': ['nin_skill'],
                       'how': 'Migawari, Gekka, Yain, Kakka, Myoshu: Ninjutsu skill.'},
    # blue magic (wsdist does the damage spells: magic.py)
    'Blue magic: skill': {'pts': {'blue_skill': 3, 'fast': 0.2, 'conserve': 0.2, 'phys': 0.2, 'magic': 0.2}, 'show': ['blue_skill'],
                          'how': 'Diamondhide, Metallic Body, Occultation, Magic Barrier, Barrier Tusk ...: Blue magic skill makes them stronger.'},
    'Blue magic: White Wind': {'pts': {'hp': 0.06, 'potency': 3, 'MND': 0.2, 'enmity_down': 0.5, 'phys': 0.3, 'magic': 0.3}, 'show': ['hp', 'potency'],
                               'how': 'White Wind heals by your max HP (party, AoE): HP first, then Cure potency.'},
    # (Magic Fruit, Wild Carrot ...: healing.py's blue magic formula, below with the cures. Restoral is the one blue cure that uses Blue magic
    #  skill (BG Wiki Restoral: 2 skill = 1 HP, 1 MND = 1.5 HP, 1 VIT = 0.5 HP; no full formula, so points in those ratios), and only on yourself)
    'Blue magic: Restoral': {'pts': {'potency': 6, 'received': 6, 'MND': 1, 'VIT': 0.33, 'blue_skill': 0.33, 'enmity_down': 0.3},
                             'show': ['potency', 'received', 'MND', 'blue_skill'],
                             'how': 'Restoral (on yourself): Cure potency to 50 %, Cure received to 30 %, then MND; Blue magic skill counts here '
                                    '(2 skill = 1 HP), unlike the other blue cures.'},
    'Blue magic: accuracy': {'pts': {'macc': 3, 'blue_skill': 3, 'MND': 0.3, 'INT': 0.3, 'CHR': 0.2, 'macc_skill': 3}, 'show': ['macc', 'blue_skill'],
                             'how': 'Sleep, Stun and other enfeebling blue magic: magic accuracy and Blue magic skill.'},
    'Blue magic: buffs': {'pts': {'conserve': 1, 'fast': 1, 'haste': 1, 'blue_skill': 0.3, 'phys': 1, 'magic': 1}, 'show': ['fast', 'phys'],
                          'how': 'Buff spells (Cocoon, Erratic Flutter, Mighty Guard, Battery Charge ...): duration is fixed, so a short recast (gear haste, '
                                 'Fast Cast at half) and damage taken.'},
    # (Myrkr gives back 20 / 40 / 60 % of your max MP at 1000 / 2000 / 3000 TP and clears status ailments: max MP, and TP Bonus - 100 TP is 2 % of
    #  max MP, which is what about 85 MP of gear gives at 2000 TP. No damage in it at all - BG Wiki Myrkr, 2026-12-29)
    'Myrkr': {'pts': {'MP': 1, 'tp_bonus': 0.85}, 'show': ['MP', 'tp_bonus'],
              'how': 'Myrkr gives back 20 / 40 / 60 % of your max MP at 1000 / 2000 / 3000 TP: max MP first, then TP Bonus. Your weapon stays (a new one loses your TP).'},
    # (Death = (MP x 3 + Magic Damage, 32 at most) x Magic Atk. Bonus x dark affinity x day / weather, and eats all your MP - BG Wiki Death, 2026-12-29:
    #  worked out in numbers(); it can be magic burst. Its other sets keep the MP up: MP lost to a swap is damage lost)
    'Death': {'pts': {'MP': 0.2, 'matk': 1, 'dark_aff': 1, 'mdmg': 0.1, 'mbb': 1, 'mbb2': 1, 'macc': 1.5, 'dark_skill': 1.5}, 'show': ['MP', 'matk', 'dark_aff', 'mbb', 'macc'],
              'how': 'Death hits for 3 x your MP x Magic Atk. Bonus and darkness attack (Pixie Hairpin +1, Archon Ring), more on a magic burst: MP first, then '
                     'Magic Atk. Bonus, burst damage (40 % from gear) and magic accuracy to land it. Magic Damage gear does nothing (32 at most).'},
    'Death: Fast Cast': {'pts': {'fast': 8, 'quick': 6, 'MP': 0.25}, 'show': ['fast', 'MP'], 'cast': ('cast_dark',),
                         'how': 'Fast Cast for Death with your MP kept up: MP lost to a swap is damage lost.'},
    'Death: standing': {'pts': {'MP': 1, 'refresh': 40, 'phys': 3, 'magic': 3}, 'show': ['MP', 'refresh', 'phys'],
                        'how': 'Waiting to cast Death: your biggest MP, Refresh to fill it, then damage taken.'},
    'Death: Drain and Aspir': {'pts': {'drain': 3, 'dark_skill': 1, 'dark_aff': 3, 'macc': 1, 'MP': 0.5}, 'show': ['drain', 'dark_skill', 'MP'],
                               'how': 'Aspir on the way to Death: potency and Dark magic skill without losing max MP.'},
    # (TP from a nuke = its MP cost x (Occult Acumen: the job's + the gear's) / 100 x (1 + Store TP) - BG Wiki Occult Acumen, 2026-12-29)
    'Occult Acumen': {'pts': {'occult': 1.5, 'stp': 1.5, 'macc': 0.1}, 'show': ['occult', 'stp'],
                      'how': 'TP from your nukes: Occult Acumen and Store TP (TP = MP cost x Occult Acumen x Store TP). The damage does not matter. Your weapon stays.'},
    'Conserve MP': {'pts': {'conserve': 6, 'phys': 0.3, 'magic': 0.3}, 'show': ['conserve'], 'how': 'Conserve MP.'},
    # abilities: the pieces that boost it (their text names it), damage taken in the rest
    'Ability': {'pts': {'ja': 60, 'jan': 0.5, 'phys': 0.4, 'magic': 0.4}, 'show': ['ja'],
                'how': 'The gear that boosts the ability (its text names it); the other slots stay as they are.'},
    # (Lunge / Swipe = weapon skill x runes x the ordinary magic multipliers: no Magic Damage and no INT term - BG Wiki Lunge, Swipe, 2026-12-29)
    'Lunge': {'pts': {'matk': 3, 'mbb': 1.5, 'mbb2': 1.5, 'macc': 0.6, 'INT': 0.2, 'ja': 20}, 'show': ['matk', 'macc'],
              'how': 'Lunge / Swipe damage: Magic Atk. Bonus, magic accuracy, then burst damage. Magic Damage gear does nothing for them.'},
    'Vivacious Pulse': {'pts': {'div_skill': 0.6, 'ja': 25, 'phys': 0.3, 'magic': 0.3}, 'show': ['div_skill', 'ja'],
                        'how': 'Vivacious Pulse heals half your Divine magic skill (+20 % from job points) plus half of each rune\'s own stat; Erilaz Galea takes off ailments.'},
    'Steps': {'pts': {'step_acc': 2, 'acc': 1, 'DEX': 0.3, 'ja': 30}, 'show': ['step_acc', 'acc'], 'how': 'Steps land on accuracy: Step accuracy, accuracy, then Step gear.'},
    'Violent Flourish': {'pts': {'macc': 2, 'acc': 0.8, 'CHR': 1, 'ja': 30}, 'show': ['macc', 'CHR'], 'how': 'Violent Flourish (a stun): magic accuracy and CHR.'},
    'Jump': {'pts': {'jump_tp': 0.1, 'acc': 1, 'att': 0.8, 'stp': 2, 'ja': 30, 'VIT': 0.3}, 'show': ['acc', 'att', 'jump_tp'],
             'how': 'A jump is an attack: accuracy, attack, Store TP, jump TP bonus.'},
    'Sneak Attack': {'pts': {'DEX': 1.5, 'crit_dmg': 3, 'att': 0.4, 'ja': 30}, 'show': ['DEX', 'crit_dmg'],
                     'how': 'Sneak Attack is a sure critical hit with DEX added: DEX and critical hit damage.'},
    'Trick Attack': {'pts': {'AGI': 1.5, 'crit_dmg': 3, 'att': 0.4, 'ja': 30}, 'show': ['AGI', 'crit_dmg'],
                     'how': 'Trick Attack adds AGI: AGI and critical hit damage.'},
    'Doom': {'pts': {'holy_water': 6, 'cursna_rec': 6, 'phys': 0.3, 'magic': 0.3}, 'show': ['holy_water', 'cursna_rec'],
             'how': 'Holy Water + and Cursna received + (removing Doom).'},
    'Charm': {'pts': {'charm': 3, 'CHR': 1, 'ja': 30}, 'show': ['charm', 'CHR'], 'how': 'Charm + and CHR.'},
}
# (a Geomancer's luopan-out sets: luopan.py - its damage taken to the cap, then its Regen, then yours)
FOCUS['Luopan'] = luopan.FOCUS_ENTRY
# Vivacious Pulse with three runes of one kind: that rune's stat x 1.5 (BG Wiki Vivacious Pulse, 2026-12-29; Tenebrae has no stat, it gives MP by Divine skill)
RUNE_STAT = {'ignis': 'STR', 'gelus': 'DEX', 'flabra': 'VIT', 'tellus': 'AGI', 'sulpor': 'INT', 'unda': 'MND', 'lux': 'CHR'}
for _s in RUNE_STAT.values():
    _v = FOCUS['Vivacious Pulse']
    FOCUS['Vivacious Pulse: ' + _s] = {'pts': dict(_v['pts'], **{_s: 1.5}), 'show': _v['show'] + [_s], 'how': _v['how']}
for _k, _v in list(FOCUS.items()):
    _v.setdefault('caps', {})

# the cures, Cursna, Regen and Waltz are healing.py's (its formulas): what they're called here -> healing's kind
HEALING = {'Cure': 'cure', 'Curaga': 'curaga', 'Cure (yourself)': 'selfcure', 'Cure received': 'received', 'Fast cast: cures': 'precast',
           'Cursna': 'cursna', 'Regen': 'regen', 'Waltz': 'waltz'}
for _k, _kind in HEALING.items():
    FOCUS[_k] = {'pts': {}, 'show': [], 'caps': {}, 'healing': _kind, 'how': healing.KINDS[_kind]['how']}
# a Blue Mage's cures (math audit #10, 2026-12-19): HP healed by healing.py's blue magic formula (healing.BLUE: Magic Fruit unless the set names
# another), not the white Cure formula and not points
_BLU_HOW = ('HP healed by Magic Fruit (BG Wiki\'s blue magic cure formula): Cure potency to 50 % and potency II to 30 % first, then MND (worth 3 VIT '
            'or 5 Healing skill). Healing skill comes from a /WHM, /RDM, /SCH or /PLD sub and gear; Blue magic skill doesn\'t change it.')
FOCUS['Blue magic: cures'] = {'pts': {}, 'show': [], 'caps': {}, 'healing': 'cure', 'blue': True, 'how': _BLU_HOW}
FOCUS['Blue magic: cures (yourself)'] = {'pts': {}, 'show': [], 'caps': {}, 'healing': 'selfcure', 'blue': True,
                                         'how': _BLU_HOW + ' On yourself "Cure potency received" counts too (to 30 %).'}

LABEL = {'composure': 'Lethargy set under Composure', 'enf_dur': 'enfeebling duration', 'enf_eff': 'enfeebling effect', 'fast': 'Fast Cast', 'quick': 'Quick Magic', 'haste': 'gear haste', 'sird': 'interruption down', 'conserve': 'Conserve MP', 'phys': 'physical damage taken',
         'magic': 'magic damage taken', 'enmity': 'enmity', 'enh_dur': 'enhancing duration', 'enh_skill': 'Enhancing skill', 'refresh_pot': 'Refresh potency',
         'ss': 'Stoneskin', 'MND': 'MND', 'INT': 'INT', 'CHR': 'CHR', 'AGI': 'AGI', 'DEX': 'DEX', 'VIT': 'VIT', 'aquaveil': 'Aquaveil gear', 'phalanx': 'Phalanx',
         'macc': 'magic accuracy', 'enf_skill': 'Enfeebling skill', 'ele_skill': 'Elemental skill', 'drain': 'Drain / Aspir potency', 'dark_skill': 'Dark skill',
         'ele_debuff': 'Burn / Choke ... effect', 'gain': 'Gain spell effect', 'bar': 'Barspell resistance', 'dark_dur': 'Dark magic duration', 'blue_recast': 'Blue magic recast',
         'absorb_dur': 'Absorb duration', 'ds_absorb': 'Dread Spikes absorbs (HP)', 'ds_pot': 'Dread Spikes potency', 'absorbtp': '"Absorb-TP" effect',
         'absorb_pot': '"Absorb" effect', 'hp': 'HP', 'HP': 'HP', 'div_skill': 'Divine skill', 'songs': 'All songs', 'song_one': "the song's own", 'song_dur': 'song duration',
         'sing': 'Singing skill', 'string': 'String instrument skill', 'wind': 'Wind instrument skill', 'snap': 'Snapshot', 'rapid': 'Rapid Shot', 'racc': 'ranged accuracy', 'ratt': 'ranged attack', 'stp': 'Store TP',
         'pr': 'Phantom Roll', 'pr_dur': 'roll duration', 'ja': 'pieces for it', 'qd': 'Quick Draw damage', 'matk': 'Magic Atk. Bonus', 'th': 'Treasure Hunter',
         'perp': 'perpetuation cost down', 'favor': "Avatar's Favor", 'refresh': 'Refresh', 'tp_bonus': 'TP Bonus', 'MP': 'MP', 'dark_aff': 'darkness attack', 'occult': 'Occult Acumen',
         'bp1': 'Blood Pact delay', 'bp2': 'Blood Pact delay II', 'ava_att': 'avatar attack', 'ava_acc': 'avatar accuracy', 'bp_dmg': 'Blood Pact damage',
         'ava_matk': 'avatar Magic Atk. Bonus', 'ava_macc': 'avatar magic accuracy', 'smn_skill': 'Summoning skill', 'pet_att': 'pet attack', 'pet_acc': 'pet accuracy',
         'pet_matk': 'pet Magic Atk. Bonus', 'pet_macc': 'pet magic accuracy', 'ready_delay': 'Ready recast', 'geomancy': 'Geomancy +', 'geo_skill': 'Geomancy skill',
         'bell': 'Handbell skill', 'indi_dur': 'Indicolure duration', 'utsu': 'Utsusemi +', 'nin_skill': 'Ninjutsu skill', 'blue_skill': 'Blue magic skill',
         'potency': 'Cure potency', 'received': 'Cure received', 'step_acc': 'Step accuracy', 'acc': 'accuracy', 'att': 'attack', 'jump_tp': 'jump TP bonus', 'crit_dmg': 'critical hit damage',
         'wyv_hp': 'wyvern HP', 'wyv_hp_pct': 'wyvern HP %', 'wyv_lvl': 'wyvern level', 'breath_plus': 'Breath+', 'breath_enh': '"Enhances breath" pieces',
         'crit': 'critical hit rate', 'holy_water': 'Holy Water', 'cursna_rec': 'Cursna received', 'charm': 'Charm', 'mbb': 'Magic burst damage', 'nin_dmg': 'Ninjutsu damage'}
PCT = {'composure', 'enf_dur', 'ds_pot', 'absorbtp', 'absorb_pot', 'crit', 'fast', 'quick', 'haste', 'sird', 'phys', 'magic', 'enh_dur', 'song_dur', 'snap', 'potency', 'crit_dmg', 'indi_dur',
       'received'}


# ------------------------------------------------------------------ what a set is for
def _words(path):
    return [p.lower() for p in fixer._path_parts(path or '')]


SMALL = ('capacity', 'capacitymantle', 'sheltered', 'organizer', 'reraise', 'learning', 'kiting', 'latent_refresh', 'latent_regen', 'hpdown', 'twilight', 'mp',
         'element', 'weapons', 'dwearrings', 'dwmax', 'wsdaybonus', 'maxtp', 'accmaxtp', 'charm', 'death', 'sleep', 'self_refresh', 'self_waltz', 'recovermp',
         'skillchain', 'naked', 'crafting', 'fishing', 'town', 'luzaf', 'warp', 'buff_sleep')
ENMITY_JA = ('provoke', 'animated flourish', 'vallation', 'valiance', 'pflug', 'swordplay', 'liement', 'battuta', 'gambit', 'rayke', 'one for all', 'embolden',
             'elemental sforzo', 'sentinel', 'palisade', 'warcry', 'yonin', 'sepulcher')
TANK_JOBS = ('RUN', 'PLD')
ROLLS_OTHER = ('random deal', 'snake eye', 'wild card', 'fold', 'double-up', 'cutting cards', 'crooked cards')
SONG_BUFF = ('minuet', 'madrigal', 'march', 'minne', 'paeon', 'ballad', 'etude', 'carol', 'mambo', 'mazurka', 'prelude', 'scherzo', 'aria', 'hymnus',
             'sirvente', 'dirge', 'operetta', 'capriccio', 'gavotte', 'round', 'fantasia', 'songenhancing', 'bardsong', 'honormarch')
# ('foe lullaby', not a bare 'foe': Foe Sirvente is a buff song)
SONG_ENF = ('lullaby', 'elegy', 'threnody', 'requiem', 'finale', 'nocturne', 'virelai', 'songenfeeble', 'songdebuff', 'songstringskill', 'horde',
            'foe lullaby', 'foelullaby')
SONG_HORDE = ('horde', 'songstringskill')          # (sets judged by String skill: Horde Lullaby's reach)
# the debuff song a set is for, so its own "Lullaby"+n / "Threnody"+n pieces count (Horde / Foe Lullaby are Lullaby gear)
ENF_SONG = (('lullaby', 'Lullaby'), ('horde', 'Lullaby'), ('threnody', 'Threnody'), ('elegy', 'Elegy'), ('requiem', 'Requiem'), ('finale', 'Finale'),
            ('nocturne', 'Nocturne'), ('virelai', 'Virelai'))
BLU_SKILL = ('diamondhide', 'metallic body', 'metallicbody', 'occultation', 'magic barrier', 'magicbarrier', 'barrier tusk', 'barriertusk', 'atra. libations',
             'skill', 'skillrecast', 'harden shell', 'pyric bulwark', 'reactor cool')
BLU_CURE = ('cures', 'selfcures', 'magic fruit', 'wild carrot', 'healing breeze', 'white wind', 'plenilune embrace', 'restoral', 'pollen', 'cure')
BLU_ACC = ('magicaccuracy', 'sheep song', 'sheepsong', 'dream flower', 'yawn', 'cruel joke', 'stun', 'absolute terror', 'blank gaze', 'geist wall', 'frightful roar',
           'sudden lunge', 'silent storm', 'soporific', 'actinic burst', 'temporal shift', 'blistering roar', 'tourbillion', 'osmosis', 'infrasonics', 'lowing',
           'chaotic eye', 'sandspray', 'feather tickle', 'reaving wind', 'mortal ray', 'auroral drape', 'jettatura', 'enervation', 'acc')
BLU_BUFF = ('cocoon', 'refueling', 'erratic flutter', 'mighty guard', 'nat. meditation', 'animating wail', 'carcharian verve', 'memento mori', 'battery charge',
            'buff', 'buffs', 'saline coat', 'zephyr mantle', 'warm-up', 'amplification', 'feather barrier', 'orcish counterstance', 'triumphant roar')
SMN_PHYS = ('crescent fang', 'eclipse bite', 'mountain buster', 'rock buster', 'predator claws', 'volt strike', 'chaotic strike', 'spinning dive', 'rush',
            'poison nails', 'punch', 'double punch', 'claw', 'megalith throw', 'double slap', 'tail whip', 'moonlit charge', 'hysteric assault', 'blindside',
            'regal scratch', 'welt', 'roundhouse', 'flaming crush', 'axe kick', 'shock strike', 'barracuda dive', 'physical', 'phys', 'bloodpactrage', 'physicalbp')
SMN_ACC = ('enfeebling magic', 'enfeebling', 'debuff', 'lunar cry', 'mewing lullaby', 'eerie eye', 'sleepga', 'nightmare', 'slowga', 'tidal roar', 'diamond storm',
           'shock squall', 'somnolence', 'ultimate terror', 'pavor nocturnus')
SMN_SKILL = ('ward', 'bloodpactward', 'buff', 'skill', 'healing', 'enhancing magic', 'shining ruby', 'glittering ruby', 'crimson howl', 'hastega', 'earthen ward',
             'ecliptic howl', 'ecliptic growl', 'noctoshield', 'dream shroud', 'perfect defense', 'soothing ruby', 'pacifying ruby', 'heavenward howl')
NIN_ENF = ('kurayami', 'hojo', 'aisha', 'yurin', 'jubaku', 'dokumori', 'enfeebling', 'ninjutsu enfeeble', 'enfeebleninjutsu')
NIN_SKILL = ('migawari', 'gekka', 'yain', 'kakka', 'myoshu', 'tonko', 'monomi')
MND_ENF = ('slow', 'paralyze', 'silence', 'addle', 'distract', 'frazzle', 'mndenfeebles', 'mnd')
INT_ENF = ('blind', 'gravity', 'sleep', 'bind', 'break', 'poison', 'dispel', 'intenfeebles', 'int', 'sleepga', 'breakga', 'dispelga')
SKILL_ENF = ('distract', 'distract ii', 'distract iii', 'frazzle iii', 'poison ii', 'poisonga', 'skill', 'potency', 'enfeeblingskill')
ENH_SKILL = ('temper', 'temper ii', 'enfire', 'enblizzard', 'enaero', 'enstone', 'enthunder', 'enwater', 'enfire ii', 'enblizzard ii', 'enaero ii', 'enstone ii',
             'enthunder ii', 'enwater ii', 'gain-str', 'gain-dex', 'gain-vit', 'gain-agi', 'gain-int', 'gain-mnd', 'gain-chr', 'enspell', 'enspells', 'gainspell',
             'enhancingskill', 'skill')


def _named(path):
    """The names in brackets of a path ('sets.midcast["Sheep Song"]' -> ['Sheep Song'])."""
    return [a or b for a, b in re.findall(r'\["([^"]+)"\]|\[\'([^\']+)\'\]', path or '')]


def _songish(joined, named):
    """A set name for one song (a Bard's FC.Lullaby, FC["Honor March"], FastRecast.Paeon): a song word, or a bracket name the game lists as a song."""
    if any(x in joined for x in SONG_BUFF + SONG_ENF):
        return True
    return any((spells().get(norm(n)) or (None, None))[1] == 'singing' for n in named)


# What the file being checked says about its Bard (checked_sets / coverage read it again for every file):
#   dummy  songs its job_post_midcast sings with the dummy set (every Paeon -> sets.midcast.SongPlaceholder + Daurdabla)
#   melee  it fights: sets.engaged with gear, a Savage Blade / Rudra's / Mordant Rime set, or a weapon lock
FILE = {'dummy': (), 'melee': False}
_DUMMY_RX = re.compile(r'''(?:find\s*\(\s*spell\.(?:name|english)\s*,\s*|spell\.(?:name|english)\s*:\s*(?:find|contains|startswith)\s*\(\s*|'''
                       r'''spell\.(?:name|english)\s*==\s*)['"]([^'"]+)['"]''')
_DUMMY_SET_RX = re.compile(r'equip\s*\(\s*sets\.[\w.\[\]\'"]*(?:SongPlaceholder|[Dd]ummy)')
MELEE_WS = ('savage blade', 'rudra', 'mordant rime', 'evisceration', 'aeolian edge', 'exenterator')


def note_file(loaded):
    """Read what FILE keeps from a loaded file (its source text and its sets)."""
    FILE['dummy'], FILE['melee'] = (), False
    try:
        src = open(loaded.path, encoding='utf-8', errors='replace').read()
    except (OSError, AttributeError, TypeError):
        src = ''
    dummy = set()
    for m in _DUMMY_RX.finditer(src):
        block = re.split(r'\n\s*(?:end|elseif|else)\b', src[m.end():m.end() + 600], maxsplit=1)[0]   # (the lines under that 'if')
        if _DUMMY_SET_RX.search(block):
            dummy.add(m.group(1).lower())
    FILE['dummy'] = tuple(sorted(dummy))
    paths = [(s['path'].lower(), s.get('gear')) for s in getattr(loaded, 'sets', ())]
    FILE['melee'] = (any(p.startswith('sets.engaged') and g for p, g in paths) or any(w in p for p, _ in paths for w in MELEE_WS)
                     or bool(re.search(r"WeaponLock|disable\s*\(\s*['\"]main", src)))
    return FILE


def is_myrkr(path):
    """A Myrkr set (sets.precast.WS.Myrkr): a weapon skill with no damage, so not the simulator's."""
    return bool(re.search(r'\bws\b.*myrkr', (path or '').lower()))


def handled_elsewhere(path, job):
    """A set wsdist, idle.py, pld.py, pup.py or magic.py already judges."""
    import doctor
    import idle
    import magic
    import pld
    import pup
    low = (path or '').lower()
    if not low.startswith('sets.') or low.startswith('sets.weapons'):
        return True
    if is_myrkr(path):
        return False
    if ('.ws' in low or 'ws[' in low or low.startswith('sets.ws')) and '.pet.' not in low:
        return True
    if doctor.is_tp_set(path) or idle.is_idle(path) or pld.takes(path, job) or pup.is_pet_set(path, job):
        return True
    try:
        k = magic.kind_of(path, job)
        if k and k[1] != 'Impact':                       # (Impact is cast to lower the monster's stats, not for its damage)
            return True
    except Exception:
        pass
    return False


ACC_ENF = ('sleep', 'sleepga', 'bind', 'break', 'breakga', 'silence', 'dispel', 'gravity', 'gravity ii')
# (Frazzle and Frazzle II are cast first to make the next spells land: full accuracy. Distract I / II grow with skill as Distract III does)


def _spell_focus(name, job):
    """What a set for one spell is for, from the game's spell list."""
    sp = spells().get(norm(name))
    if not sp:
        return None
    real, skill, targets = sp
    low = real.lower()
    if skill == 'enhancing':
        if low.startswith('stoneskin'):
            return 'Stoneskin'
        if low.startswith('aquaveil'):
            return 'Aquaveil'
        if low.startswith('phalanx'):
            return 'Phalanx'
        if low.startswith('bar'):
            return 'Barspells'
        if low.startswith('refresh'):
            return 'Refresh (cast)'
        if low in ENH_SKILL or low.startswith(('temper', 'gain-', 'boost-')) or re.match(r'en(fire|blizzard|aero|stone|thunder|water)', low):
            return 'Enhancing skill'
        return 'Enhancing duration'
    if skill == 'enfeebling':
        if low in SKILL_ENF:
            return 'Enfeebling (skill)'
        if low.startswith(('dia', 'inundation')) or low in ('frazzle', 'frazzle ii') or low.split(' ')[0] in ACC_ENF:
            return 'Enfeebling (accuracy)'
        if low.split(' ')[0] in MND_ENF:
            return 'Enfeebling (MND)'
        return 'Enfeebling (INT)'
    if skill == 'elemental':
        if low in ('burn', 'choke', 'drown', 'frost', 'rasp', 'shock'):
            return 'Elemental enfeeble'
        if low == 'impact':
            return 'Impact'
        return None
    if skill == 'dark':
        if low.startswith(('drain', 'aspir')):
            return 'Drain and Aspir'
        if low == 'absorb-tp':
            return 'Absorb-TP'
        if low.startswith('absorb'):
            return 'Absorb'
        if low == 'stun':
            return 'Stun'
        if low.startswith('dread spikes'):
            return 'Dread Spikes'
        return 'Dark magic'
    if skill == 'divine':
        return 'Flash' if low == 'flash' else None
    if skill == 'ninjutsu':
        if low.startswith('utsusemi'):
            return 'Utsusemi'
        base = low.split(':')[0]
        if base in NIN_ENF:
            return 'Ninjutsu enfeeble'
        if base in NIN_SKILL:
            return 'Ninjutsu skill'
        return None
    if skill == 'singing':
        if 'horde' in low:
            return 'Songs: Horde Lullaby'
        return 'Songs: enfeeble' if any(x in low for x in SONG_ENF) else 'Songs: buff'
    if skill == 'geomancy':
        return 'Indicolure' if low.startswith('indi-') else 'Geocolure'
    if skill == 'blue':
        if low in BLU_SKILL:
            return 'Blue magic: skill'
        if low == 'white wind':
            return 'Blue magic: White Wind'
        if low == 'restoral':
            return 'Blue magic: Restoral'
        if low in BLU_CURE:
            return 'Blue magic: cures (yourself)' if low == 'pollen' else 'Blue magic: cures'      # (Pollen heals only the caster)
        if low in BLU_BUFF or targets & 1 and not targets & 32:
            return 'Blue magic: buffs'
        return 'Blue magic: accuracy' if low in BLU_ACC else None        # (a damage spell wsdist doesn't know: not judged here)
    if skill == 'healing':
        if low.startswith('curaga'):
            return 'Curaga'
        if low.startswith('cure'):
            return 'Cure'
        if low == 'cursna':
            return 'Cursna'
        if low.startswith('regen'):
            return 'Regen'
        return 'Spell recast'
    return None


def ability_of(path):
    """The ability a JA / buff set is for ('sets.precast.JA["Chain Affinity"]', 'sets.JA.ChainAffinity', 'sets.buff.Diffusion' -> its name), or None."""
    parts = fixer._path_parts(path or '')
    low = [p.lower() for p in parts]
    for i, p in enumerate(low):
        if p in ('ja', 'buff', 'corsairroll', 'flourish1', 'flourish2', 'flourish3', 'samba', 'step', 'jig') and i + 1 < len(parts):
            a = abilities().get(norm(parts[i + 1]))
            if a:
                return a
            if p == 'buff':
                k = norm(parts[i + 1])
                pre = [v for a_, v in abilities().items() if len(a_) >= 5 and k.startswith(a_)]
                return max(pre, key=len) if pre else parts[i + 1]
        if p in ('samba', 'step', 'jig', 'jump') and i == len(low) - 1 and i >= 2:      # (sets.precast.Samba: any Samba)
            return parts[i].capitalize()
        if p.startswith('fold') and i >= 1:                       # (a COR's sets.precast.FoldDoubleBust)
            return 'Fold'
    return None


def is_avatar_set(path, job):
    """A Summoner's standing set for when an avatar or spirit is out (sets.idle.Avatar, sets.idle.PDT.Avatar, sets.idle.Spirit ...). TPEat, Reraise ...: his own."""
    import idle
    w = _words(path)
    return (job or '').upper() == 'SMN' and w[1:2] == ['idle'] and bool(set(w[2:]) & {'avatar', 'spirit', 'pet'}) and not set(w[2:]) & (set(idle.SPECIAL) | {'engaged'})


def is_death_set(path, job):
    """A Black Mage's sets around the spell Death (sets.midcast.Death, sets.precast.FC.Death, sets.idle.Death, sets.midcast.Drain.Death): the focus, or None.
    (sets.buff.Death, sets.Death ... on any job: gear against being killed by one)"""
    w = _words(path)
    if (job or '').upper() != 'BLM' or 'death' not in w[2:]:
        return None
    if w[1] == 'precast' and 'fc' in w:
        return 'Death: Fast Cast'
    if w[1] == 'idle':
        return 'Death: standing'
    if w[1] == 'midcast':
        return 'Death: Drain and Aspir' if set(w) & {'drain', 'aspir'} else 'Death'
    return None


def focus_for(path, job=None):
    """What a set is for (a FOCUS name), or None: the sets wsdist / idle / PLD / PUP / nukes judge, and the add-on sets for one or two items."""
    job = (job or '').upper()
    if luopan.is_luopan_set(path, job):        # (before idle.py's turn: it skips pet sets on purpose, they are judged here)
        return 'Luopan'
    if is_avatar_set(path, job):               # (the same for a Summoner's avatar)
        return 'Avatar out: damage taken' if set(_words(path)) & {'pdt', 'mdt', 'dt', 'meva', 'defense', 'weak'} else 'Avatar out'
    if is_myrkr(path):
        return 'Myrkr'
    if is_death_set(path, job):
        return is_death_set(path, job)
    if _words(path)[1:2] == ['midcast'] and set(_words(path)) & {'occultacumen', 'occult'}:
        return 'Occult Acumen'
    if handled_elsewhere(path, job):
        return None
    w = _words(path)
    rest = w[1:]
    if not rest or any((x in SMALL and not (x == 'sleep' and rest[0] != 'buff')) or x.startswith(('reraise', 'capacity')) for x in rest):
        return None
    joined = ' '.join(rest)
    hk = healing.kind_of(path)
    named = [n.lower() for n in _named(path)]
    ab = ability_of(path)
    if 'treasurehunter' in rest or 'th' in rest or 'treasure' in rest:
        return 'Treasure Hunter'
    if job == 'DRG' and any('breath' in x for x in rest):              # (sets.HealingBreath, sets.precast.JA['Deep Breathing'] is the ability's)
        return 'Wyvern breath' if 'deep breathing' not in named else None
    if rest[0] in ('buff', 'utility') and len(rest) > 1:
        what = rest[1]
        if what == 'doom':
            return 'Doom'
        if what == 'entrust' and job in ('GEO', ''):
            return 'Entrust'
        if what.startswith('composure') and job == 'RDM':          # (Composure + Lethargy pieces: longer enhancing magic on others)
            return 'Enhancing duration: Composure'
        if what in ('sneak attack', 'sneakattack', 'sa'):
            return 'Sneak Attack'
        if what in ('trick attack', 'trickattack', 'ta'):
            return 'Trick Attack'
        if rest[0] == 'utility':
            if what == 'phalanx':
                return 'Phalanx'
            if what == 'stoneskin':
                return 'Stoneskin'
            if what == 'steps':
                return 'Steps'
            return None
        return 'Ability' if ab or abilities().get(norm(what)) else None
    if hk and hk[0] in ('cure', 'selfcure') and (job == 'BLU' or healing.blue_spell_of(path)):
        # (a Blue Mage's sets.midcast.Cures / SelfCures: blue magic's own cure formula, not the white Cure one - math audit #10)
        return 'Blue magic: cures (yourself)' if hk[0] == 'selfcure' else 'Blue magic: cures'
    if hk:
        return {'cure': 'Cure', 'curaga': 'Curaga', 'selfcure': 'Cure (yourself)', 'received': 'Cure received', 'precast': 'Fast cast: cures',
                'cursna': 'Cursna', 'regen': 'Regen', 'waltz': 'Waltz'}[hk[0]]
    if rest[0] in ('enmity',) or (rest[0] == 'bluemagic' and 'enmity' in rest):
        return 'Spell, not interrupted' if 'sird' in rest else 'Enmity'
    if job == 'COR' and any(x.startswith('fold') for x in rest):     # (sets.precast.FoldDoubleBust: Lanun Gants for Fold)
        return 'Ability'
    if rest[0] == 'jump' or (ab and ab.lower().endswith('jump')):
        return 'Jump'
    if rest[0] == 'precast':
        if 'ra' in rest:
            return 'Snapshot'
        if 'corsairroll' in rest or (ab and ab.lower().endswith(' roll')) or (ab or '').lower() == 'phantom roll':
            return 'Phantom Roll'
        if 'corsairshot' in rest:
            return 'Quick Draw: accuracy' if any(x in ('light shot', 'dark shot') for x in named) else 'Quick Draw: damage'
        if rest[1:2] == ['step'] or (ab or '').lower().endswith('step'):
            return 'Steps'
        if 'violent flourish' in named or (ab or '') == 'Violent Flourish':
            return 'Violent Flourish'
        if 'fc' in rest or 'fastcast' in rest:
            if any(x in joined for x in ('song', 'bardsong')) or (job == 'BRD' and _songish(joined, named)):
                return 'Fast cast: songs'      # (FC.Lullaby, FC["Honor March"]: Fast Cast + song casting time, one 80 % cap)
            if 'utsusemi' in joined:
                return 'Fast cast: Utsusemi'
            if 'ninjutsu' in joined:
                return 'Fast cast: ninjutsu'
            if 'stoneskin' in joined:
                return 'Fast cast: Stoneskin'
            if 'enhancing' in joined:
                return 'Fast cast: enhancing'
            if any(x in joined for x in ('elemental', 'impact')):
                return 'Fast cast: elemental'
            if 'blue' in joined:
                return 'Fast cast: blue magic'
            if 'geomancy' in joined:
                return 'Fast cast: geomancy'
            return 'Fast cast'
        if any(x in rest for x in ('bloodpactward', 'bloodpactrage', 'bp')) or 'blood pact' in joined:
            return 'Blood Pact delay'
        if 'ja' in rest or rest[1:2] in (['samba'], ['jig'], ['flourish1'], ['flourish2'], ['flourish3']):
            a = (ab or '').lower()
            if a in ENMITY_JA or (job in TANK_JOBS and a in ('provoke', 'warcry', 'vallation', 'valiance', 'swordplay', 'pflug', 'liement', 'battuta')):
                return 'Enmity'
            if a in ('lunge', 'swipe'):
                return 'Lunge'
            if a == 'vivacious pulse':
                st = next((RUNE_STAT[x] for x in rest if x in RUNE_STAT), None)
                return 'Vivacious Pulse' + (f': {st}' if st else '')
            if a == 'charm' or 'charm' in rest:
                return 'Charm'
            return 'Ability' if ab or len(rest) > 2 else None
        return None
    if rest[0] in ('ja',):
        a = (ab or '').lower()
        if a in ENMITY_JA:
            return 'Enmity'
        return 'Ability' if ab else None
    if rest[0] == 'midcast' or rest[0] == 'bluemagic':
        what = rest[1:]
        wj = ' '.join(what)
        if job in TANK_JOBS and (any(x in what for x in ('foil', 'flash', 'stun', 'jettatura', 'geist wall', 'sheep song', 'blank gaze', 'poisonga', 'banishga',
                                                          'blue magic', 'cocoon')) or 'enmity' in what):
            return 'Spell, not interrupted' if 'sird' in what or 'cocoon' in what else 'Enmity'
        if 'elementalninjutsu' in wj.replace(' ', '') or 'elementalninjutsusan' in what:
            return 'Ninjutsu burst' if 'burst' in what else 'Ninjutsu damage'
        if 'pet' in what or 'avatar' in what:
            if job == 'SMN':
                # (2026-12-12: MagicalBloodPactRage holds "bloodpactrage" and was judged physical; a physical set's .Acc is still physical)
                acc = 'acc' in what
                if any(x in wj for x in SMN_ACC):
                    return 'Blood Pact: accuracy'
                if 'magical' in wj:
                    return 'Blood Pact: accuracy' if acc else 'Blood Pact: magic'
                if any(x in wj for x in SMN_SKILL):
                    return 'Blood Pact: skill'
                if 'flaming crush' in wj:
                    return 'Blood Pact: hybrid'
                if any(x in wj for x in SMN_PHYS):
                    return 'Blood Pact: physical'
                return 'Blood Pact: accuracy' if acc else 'Blood Pact: magic'
            if job == 'BST':
                if 'recast' in wj:
                    return 'Ready recast'
                if 'magic' in wj:
                    return 'Ready: magic'
                return 'Ready: physical'
            return None
        if 'ra' in what:
            return 'Ranged shots: critical' if 'crit' in wj else 'Ranged shots: accuracy' if 'acc' in what else 'Ranged shots'
        if 'corsairshot' in what:
            return 'Quick Draw: accuracy' if any(x in ('light shot', 'dark shot') for x in named) or 'acc' in wj else 'Quick Draw: damage'
        if job == 'BRD' and 'fastrecast' in wj:
            # (sets.midcast.FastRecast = sets.precast.FC: the loader lists FC.BardSong as midcast.FastRecast.BardSong - it is the fast cast set
            #  for songs, never a song's midcast set, so it's judged on Fast Cast + song casting time, not duration)
            return 'Fast cast: songs' if 'song' in wj or _songish(wj, named) else 'Spell recast'
        if 'songplaceholder' in wj or 'dummy' in wj:
            return 'Songs: dummy'
        if job == 'BRD' and any(x in wj for x in FILE['dummy']):     # (a song the file's job_post_midcast sings as a dummy: Paeon)
            return 'Songs: dummy'
        if any(x in wj for x in SONG_HORDE):
            return 'Songs: Horde Lullaby'
        if any(x in wj for x in SONG_ENF):
            return 'Songs: enfeeble'
        if job == 'BRD' and any(x in wj for x in SONG_BUFF):
            return 'Songs: buff'
        if 'fastrecast' in wj:
            return 'Spell recast'
        if 'geomancy' in wj:
            return 'Indicolure' if 'indi' in wj else 'Geocolure'
        for n in named + [x for x in what if x not in ('resistant', 'acc', 'fodder', 'dt', 'sird')]:   # (a set for one spell: the game's list says what kind)
            f = _spell_focus(n, job)
            if f:
                return 'Enfeebling (accuracy)' if f.startswith('Enfeebling') and ('resistant' in what or 'acc' in what) else f
        if 'inundation' in what:
            return 'Enfeebling (accuracy)'
        if what in (['ninjutsu'], ['selfninjutsu']):
            return 'Spell recast'
        if rest[0] == 'bluemagic' or 'blue magic' in wj or job == 'BLU':
            if 'white wind' in wj or 'whitewind' in wj:
                return 'Blue magic: White Wind'
            if 'restoral' in wj:
                return 'Blue magic: Restoral'
            if any(x in wj for x in BLU_CURE):
                return 'Blue magic: cures (yourself)' if 'self' in wj else 'Blue magic: cures'
            if any(x in wj for x in BLU_SKILL):
                return 'Blue magic: skill'
            if any(x in wj for x in BLU_ACC):
                return 'Blue magic: accuracy'
            if 'conservemp' in wj or 'conserve' in wj:
                return 'Conserve MP'
            if 'refresh' in wj:
                return 'Blue magic: buffs'
            if any(x in wj for x in BLU_BUFF):
                return 'Blue magic: buffs'
            if 'blue magic' in wj and len(what) == 1:
                return None
        if 'sird' in what:
            return 'Spell, not interrupted'
        if 'enhancingduration' in wj or 'enhancing magic' in wj or any(x in what for x in ('haste', 'flurry', 'protect', 'shell', 'protectra', 'shellra', 'sneak',
                                                                                             'invisible', 'deodorize', 'composure', 'auspice')):
            return 'Enhancing duration' if 'skill' not in wj else 'Enhancing skill'
        if 'refresh' in what:
            return 'Refresh (cast)'
        if 'stoneskin' in what:
            return 'Stoneskin'
        if 'aquaveil' in what:
            return 'Aquaveil'
        if 'phalanx' in what:
            return 'Phalanx'
        if any(x.startswith('bar') and not x.startswith('bard') for x in what):
            return 'Barspells'
        if any(x in what for x in ('temper', 'enspell', 'enspells', 'gainspell')):
            return 'Enhancing skill'
        if 'elementalenfeeble' in what:
            return 'Elemental enfeeble'
        if 'impact' in what:
            return 'Impact'
        if 'mndenfeebles' in what:
            return 'Enfeebling (accuracy)' if 'resistant' in what or 'acc' in what else 'Enfeebling (MND)'
        if 'intenfeebles' in what:
            return 'Enfeebling (accuracy)' if 'resistant' in what or 'acc' in what else 'Enfeebling (INT)'
        if 'enfeebling magic' in wj:
            return 'Enfeebling (accuracy)'
        if any(x in what for x in ('dia', 'diaga', 'bio')):
            return 'Enfeebling (accuracy)' if 'dia' in what[0] else 'Dark magic'
        if any(x in what for x in ('drain', 'aspir')):
            return 'Drain and Aspir'
        if 'absorb' in what:
            return 'Absorb'
        if 'stun' in what:
            return 'Stun'
        if 'dark magic' in wj or 'endark' in what:
            return 'Dark magic'
        if 'flash' in what:
            return 'Flash'
        if 'enmity' in what:
            return 'Enmity'
        if 'utsusemi' in what:
            return 'Utsusemi'
        if any(x in what for x in NIN_ENF):
            return 'Ninjutsu enfeeble'
        if any(x in what for x in NIN_SKILL):
            return 'Ninjutsu skill'
        if 'statusremoval' in what or 'erase' in what:
            return 'Spell recast'
        if 'conservemp' in what:
            return 'Conserve MP'
        return None
    return None


def takes(path, job):
    return focus_for(path, job) is not None


# ------------------------------------------------------------------ the numbers
def fast_base(job, sub):
    """Fast Cast the job gives (healing.py's numbers: RDM 38 main, 15 sub)."""
    return max(healing.FAST_MAIN.get(job, 0), healing.FAST_SUB.get(sub, 0))


# Recast (BG Wiki Spell Recast and Fast Cast, read 2026-12-18): recast = base x (1 - haste) x (1 - floor(Fast Cast / 2) / 100). Fast Cast stops at
# 80 % with the job's own, so it cuts the recast by 40 % at most; gear haste stops at 26 % as the items list it (25 % in the game). A midcast set
# doesn't change the casting time (the precast set did that), so there 10 % Fast Cast cuts what 5 % gear haste cuts.
RECAST_FOCI = ('Spell recast', 'Stun', 'Utsusemi', 'Blue magic: buffs')


def recast_cut(fast_job, fast_gear, haste_gear):
    """% of a spell's recast that Fast Cast (the job's + the gear's) and gear haste cut together."""
    fc = min(healing.CAP_CAST, fast_job + fast_gear)
    left = (1 - min(26, haste_gear) / 100) * (1 - math.floor(fc / 2) / 100)
    return round(100 * (1 - left), 2)


# Stoneskin (BG Wiki Stoneskin, read 2026-12-18): HP absorbed = Enhancing skill + 3 x MND - 190 (when skill / 3 + MND is 130 or more; from 80 to
# 130 it is 2 x skill / 3 + 2 x MND - 60), at most 350. "Stoneskin +n" gear goes past the cap: 475 HP with every piece.
SS_CAP, SS_MOST = 350, 475
# Enhancing skill with no gear (BG Wiki Category:Enhancing Magic): the main job's own skill (magic_skill.py: cap, merits, gifts,
# master levels; SCH under Light Arts), a sub job's cap at 49. WHM, RDM, SCH learn Stoneskin by 44 (a sub job can cast it), RUN at 55.
SS_SKILL_SUB = {'RDM': 144, 'SCH': 144, 'RUN': 144, 'WHM': 139, 'PLD': 133, 'BLM': 124}
SS_MAIN_JOBS, SS_SUB_JOBS = ('WHM', 'RDM', 'SCH', 'RUN'), ('WHM', 'RDM', 'SCH')


def stoneskin_strength(skill, mnd):
    """HP Stoneskin absorbs from Enhancing skill and MND, before the 350 cap (BG Wiki's formula)."""
    x = skill / 3 + mnd
    if x >= 130:
        return int(skill + 3 * mnd - 190)
    if x >= 80:
        return int(2 * skill / 3 + 2 * mnd - 60)
    return int(x)


def stoneskin(job, sub, t):
    """{'hp': HP absorbed, 'more': HP the gear adds to what the job has with no gear, 'words'} for a set's totals t.
    A job and sub job that can't cast it are judged as /RDM (the usual way to have it)."""
    import real
    if not job:                             # (no job given: a main-job Red Mage, past the cap like every main-job caster)
        job, sub = 'RDM', sub or 'WHM'
    as_sub = sub if job in SS_MAIN_JOBS or sub in SS_SUB_JOBS else 'RDM'
    skill0 = max(magic_skill.base(job, 'enhancing', 0), SS_SKILL_SUB.get(as_sub, 0))
    mnd0 = real.base_mnd(job, as_sub)
    skill, mnd, plus = skill0 + t.get('enh_skill', 0), mnd0 + t.get('MND', 0), t.get('ss', 0)
    raw = stoneskin_strength(skill, mnd)
    hp = min(SS_MOST, min(SS_CAP, raw) + plus)
    naked = min(SS_CAP, stoneskin_strength(skill0, mnd0))
    if raw >= SS_CAP:
        how = f"skill and MND reach the {SS_CAP} cap" + (' by themselves' if naked >= SS_CAP else '')
    else:
        how = f"skill {skill} and MND {mnd} give {raw} of the {SS_CAP} cap"
    past = f"Stoneskin+ +{plus} goes past it" if plus else 'no Stoneskin+ gear to go past it'
    who = f"; as {job}/{as_sub}: {job + '/' + sub if sub else job} can't cast it" if as_sub != sub else ''
    return {'hp': hp, 'more': hp - naked, 'raw': raw,
            'words': f"Stoneskin absorbs {hp} HP of {SS_MOST} ({how}, {past}{who})"}


# real results worked out here (the rest are in real.py): the stats each stands for, whose points it takes the place of
REAL_REPLACES = {'Stoneskin': ('ss', 'enh_skill', 'MND'), 'Recast': ('fast', 'haste'), 'Occult Acumen': ('occult', 'stp'),
                 'Drained': ('drain', 'dark_skill', 'dark_aff'), 'Death': ('MP', 'matk', 'dark_aff', 'mdmg', 'mbb', 'mbb2')}
OCCULT_JOB = {'BLM': 50, 'SCH': 75, 'DRK': 125}      # (the job's own Occult Acumen at 99: TP from 100 MP)
ELEMENTAL_CELERITY = {'BLM': 38, 'GEO': 10}          # (% off elemental magic's casting time, in the 80 % Fast Cast cap, never the recast; BLM 30 + 8 from gifts)
NINJUTSU_CELERITY = {'NIN': 20}                      # (job points: 1 % each off ninjutsu casting time, in the same 80 % cap)
DEATH_MP, DEATH_MAB, DEATH_BURST = 1500, 100, 56      # (a mastered Black Mage with no gear, about: MP, Magic Atk. Bonus, his own Magic Burst bonus)


for _f in ('Blood Pact: physical', 'Blood Pact: magic', 'Blood Pact: hybrid', 'Ready: physical', 'Ready: magic'):
    REAL_REPLACES[_f] = tuple(FOCUS[_f]['pts'])       # (pet_moves.py works the damage out from every stat these count)


def _replaces(name):
    return REAL_REPLACES.get(name) or __import__('real').REPLACES[name]


def th_cap(job, sub):
    """Treasure Hunter from gear that still counts (BG Wiki: THF 8 in all, its traits 3 at 99; others 4; /THF gives 1)."""
    if job == 'THF':
        return 5
    return 3 if sub == 'THF' else 4


SNAP_GEAR_CAP = 60          # (70 % in all, 10 from 5/5 merits)


def _geo_merits():
    """Geomancy + Handbell skill his merits add (merits.py), 0 when they aren't known."""
    try:
        import merits
        return merits.geo_skill()
    except Exception:
        return 0


def _merits_known():
    """True when Steward saved his merits (merits.known() is not None): 'no merits known' is then never said for a 0 (2026-12-19)."""
    try:
        import merits
        return merits.known() is not None
    except Exception:
        return False


def _merit_skill(*names):
    """Skill his merits add to these skills (2 a merit, BG Wiki Merit Points; Windower's keys: singing, string, wind), 0 when they aren't known."""
    try:
        import merits
        m = merits.known()
    except Exception:
        return 0
    return 0 if m is None else 2 * sum(int(m.get(k, 0) or 0) for k in names)


def song_merits(kind=None):
    """Singing + instrument skill his merits add (math audit #6 follow-up, 2026-12-19): Singing and the instrument's own (kind 'string' / 'wind');
    with no instrument known, the larger of the two. 0 when his merits aren't known."""
    if kind:
        return _merit_skill('singing', kind)
    return _merit_skill('singing') + max(_merit_skill('string'), _merit_skill('wind'))


def snap_gear_cap():
    """Snapshot that counts from gear: 70 % less his Snapshot merits (merits.py), 60 when they aren't known."""
    try:
        import merits
        return merits.snap_gear_cap()
    except Exception:
        return SNAP_GEAR_CAP


def flurry_of(path):
    """The Snapshot % a set's name says Flurry gives while it is worn: Flurry 15, Flurry II 30 (RESEARCH.md), else 0."""
    low = (path or '').lower().replace('"', '').replace('[', '.').replace(']', '')
    if 'flurry2' in low or 'flurry ii' in low or 'flurryii' in low:
        return 30
    return 15 if 'flurry' in low else 0


# Bard songs and skill (BG Wiki song pages, read 2026-11-27 - RESEARCH.md "Bard song skill caps"): a buff song's potency grows with Singing +
# instrument skill together until the song's cap, then only "All songs +" and the song's own +n raise it (+10 % of the base a step for
# Minuet / Minne / March / Mambo / Madrigal / Prelude). Skill never changes duration. A Bard at 99 has 373 Singing and 373 Wind / String
# (master levels and job point gifts add more: not counted, as pld.ENH_SKILL), so gear skill is worth something only up to the cap.
GEO_SKILL_BASE = 373 + 373                  # (Geomancy + Handbell skill at 99, no gear or merits: BG Wiki Category:Geomancy; his merits are added: _geo_merits)
GEO_SKILL_CAP = 900                         # (full potency for every Indi- / Geo- spell)
SONG_SKILL_BASE = 373 + 373               # (Singing + instrument skill at 99, no gear; his merits are added: song_merits)
SONG_SKILL_CAPS = {'Ballad': None,        # "Skill has no bearing on potency"
                   'Paeon': 778,          # "Skill cap is 434~778"
                   'Minuet': 900, 'Madrigal': 900, 'Minne': 900, 'Prelude': 900, 'Mambo': 900,   # "Skill cap is < 900"
                   'Carol': 900, 'Etude': 900, 'March': 900}   # (Carol ">=900", Etude ">=475", Victory March ">600": 900 taken)
SONG_SKILL_CAP = 900                      # (a set for every song: BardSong / SongEnhancing)


def song_of(path, focus=None):
    """'Minuet' for sets.midcast.Minuet (a buff song set), else None."""
    if (focus or focus_for(path, 'BRD')) != 'Songs: buff':
        return None
    for x in SONG_BUFF:
        if x in path.lower() and x not in ('songenhancing', 'bardsong', 'honormarch'):
            return x.capitalize()
    return None


def enf_song_of(path):
    """'Lullaby' for sets.midcast.Lullaby / ["Horde Lullaby II"], 'Threnody' for ["Fire Threnody II"] ...: the debuff song a set is for, else None."""
    low = (path or '').lower()
    for word, song in ENF_SONG:
        if word in low:
            return song
    return None


STRING, WIND = 41, 42                   # (an instrument's skill in the game's item list: a harp or a horn)
HORDE_REACH = ((648, 8), (567, 7), (486, 6), (405, 5))     # (String skill -> Horde Lullaby's reach in yalms; BG Wiki Horde_Lullaby_II)
STRING_BASE = 373                       # (a Bard's String skill at 99 with no gear, as SONG_SKILL_BASE: his String merits are added, job points not)


def instrument_kind(gear):
    """'string' for a harp, 'wind' for a horn in the set's range slot, else None."""
    return {STRING: 'string', WIND: 'wind'}.get((gear.get('range') or {}).get('skill'))


def instrument_skill(gear, t):
    """The instrument skill a song in this set uses: a harp's String skill or a horn's Wind skill (pieces with both count once).
    No instrument named: the larger of the two (whatever is held stays)."""
    rng = gear.get('range') or {}
    kind = {STRING: 'string', WIND: 'wind'}.get(rng.get('skill'))
    if kind:
        return t.get(kind, 0)
    if 'string' in t or 'wind' in t:
        return max(t.get('string', 0), t.get('wind', 0))
    return t.get('instr', 0)


def song_skill_cap(song):
    """The combined skill a song stops growing at; None when skill doesn't change it."""
    return SONG_SKILL_CAPS.get(song, SONG_SKILL_CAP) if song else SONG_SKILL_CAP


def skill_stop(path):
    """The Enhancing skill past which the spell a set is named for gets no better (BG Wiki Temper II: 40 % at 700 skill; Gain- and Boost- spells:
    500), or None: Temper and Enspells keep growing, and a set for several spells isn't cut."""
    low = re.sub(r'[^a-z0-9.]', '', (path or '').lower())
    return 700 if 'temperii' in low or 'temper2' in low else 500 if re.search(r'(?:gain|boost)', low) else None


def ctx_for(job, sub, ability=None, song=None, spell=None):
    return {'job': (job or '').upper(), 'sub': (sub or '').upper(), 'ability': ability, 'song': song, 'spell': spell}


# relic pieces that make a merit category stronger (their text doesn't say it; BG Wiki's item pages, read 2026-12-29), counted with HIS merits (0 when they
# aren't known): start of the name, merit, stat, how much for each merit. The durations are 3 seconds a merit: about 2 % of an enfeeble (2 - 3
# minutes), 1.7 % of an enhancing spell (3 minutes).
MERIT_GEAR = (('viti. chapeau', 'vitiation chapeau', 'enfeebling_magic_duration', 'enf_dur', 2, 'Enfeebling'),
              ('viti. gloves', 'vitiation gloves', 'enhancing_magic_duration', 'enh_dur', 1.7, ''),
              ('arch. tonban', "archmage's tonban", 'elemental_magic_debuff_effect', 'ele_debuff', 2, 'Elemental enfeeble'))


def _merit_gear(gear, focus, n):
    import merits
    for short, full, merit, stat, per, only in MERIT_GEAR:
        if stat in (FOCUS.get(focus) or {}).get('pts', {}) and focus.startswith(only) and \
                any(c and (c.get('name') or '').lower().startswith((short, full)) for c in gear.values()):
            n[stat] = round(n.get(stat, 0) + per * (merits.count(merit, default=0) or 0), 1)


def numbers(gear, focus, ctx=None):
    """What a set has, as this kind of set is judged."""
    ctx = ctx or {}
    f = FOCUS.get(focus) or FOCUS['Ability']
    if focus == 'Luopan':                   # (the luopan's part of each piece apart from yours: luopan.retag)
        gear = {s: luopan.retag(c) for s, c in gear.items()}
    t = healing.totals(gear)
    pd, md = healing.dt_totals(t)
    n = dict(t)
    n['phys'], n['magic'] = pd, md
    job, sub = ctx.get('job', ''), ctx.get('sub', '')
    fb = fast_base(job, sub)
    if focus == 'Fast cast: elemental':
        fb = min(healing.CAP_CAST, fb + ELEMENTAL_CELERITY.get(job, 0))
    elif focus in ('Fast cast: Utsusemi', 'Fast cast: ninjutsu'):
        fb = min(healing.CAP_CAST, fb + NINJUTSU_CELERITY.get(job, 0))
    n['fast_job'] = fb
    n['fast'] = t.get('fast', 0) + sum(t.get(k, 0) for k in f.get('cast', ()))
    n['fast_cap'] = max(0, healing.CAP_CAST - fb)
    # (Grimoire casting time cuts what Fast Cast leaves: with 80 % Fast Cast, -13 % is 2.6 % more of the whole cast)
    n['grim_fast'] = round(t.get('grim_cast', 0) * (100 - min(healing.CAP_CAST, fb + n['fast'])) / 100, 2)
    if (focus or '').startswith('Enfeebling'):      # (white enfeebles, MND, are cast under Light Arts; black ones, INT, under Dark Arts)
        la, da = t.get('la_skill', 0), t.get('da_skill', 0)
        n['enf_skill'] = t.get('enf_skill', 0) + (la if 'MND' in focus else da if 'INT' in focus else max(la, da))
    n['haste'] = t.get('haste', 0)
    n['enmity'] = t.get('enmity', 0) + t.get('u_enmity', 0)
    n['enmity_down'] = max(0, -t.get('enmity', 0))
    n['pr'] = max([c['stats'].get('pr', 0) for c in gear.values() if c] + [0])       # (only the highest counts)
    n['th_cap'] = th_cap(job, sub)
    import pld
    n['phalanx'] = t.get('phalanx', 0)
    if t.get('composure') and (focus == 'Enhancing duration: Composure' or ((focus or '').startswith('Enfeebling') and job == 'RDM')):
        # (the Lethargy set, a Red Mage's: his enfeebles count it too, Composure being up)
        k = 'enh_dur' if focus.startswith('Enhancing') else 'enf_dur'
        n[k] = round(100 * ((1 + t.get(k, 0) / 100) * (1 + t['composure'] / 100) - 1))
    _merit_gear(gear, focus or '', n)
    a = ctx.get('ability')
    if a:
        pieces = [boosts(c, a) for c in gear.values() if c]
        n['ja'] = sum(1 for x in pieces if x)
        n['jan'] = sum(x for x in pieces if x > 1)
    else:
        n['ja'] = n['jan'] = 0
    song = ctx.get('song')
    n['song_one'] = sum(boosts(c, song) for c in gear.values() if c) if song else 0
    if (focus or '').startswith('Songs') and t.get('song_fixed'):          # (Miracle Cheer: party songs last 15 minutes, no duration gear counts)
        n['song_dur_lost'], n['song_dur'] = t.get('song_dur', 0), 0
    if focus == 'Songs: Horde Lullaby':
        n['string_total'] = STRING_BASE + _merit_skill('string') + t.get('string', 0)      # (+ his String merits, 2026-12-19)
        rng = gear.get('range') or {}
        n['horde_wind'] = rng.get('skill') == WIND
        n['horde_reach'] = 4 if n['horde_wind'] else next((y for s, y in HORDE_REACH if n['string_total'] >= s), 4)
    if focus == 'Songs: buff':
        cap = song_skill_cap(song)
        # (his Singing / instrument merits are in the base too (2026-12-19): gear skill only counts up to the cap from there - Paeon's 778 is
        #  reached with 8/8 Singing and 8/8 instrument merits and no gear)
        n['song_merits'] = song_merits(instrument_kind(gear))
        bare = SONG_SKILL_BASE + n['song_merits']
        n['song_skill'] = bare + t.get('sing', 0) + instrument_skill(gear, t)
        n['song_skill_cap'] = cap
        n['song_skill_use'] = 0 if cap is None else max(0, min(n['song_skill'], cap) - bare)
    if focus in ('Geocolure', 'Indicolure', 'Entrust'):
        # (BG Wiki Category:Geomancy, 2026-11-29: Geomancy +n doesn't stack - the highest piece counts; Geomancy + Handbell skill reach full
        # potency at 900 combined (746 at level 99 with no gear or merits): skill past it does nothing)
        n['geomancy'] = max([c['stats'].get('geomancy', 0) for c in gear.values() if c] + [0])
        n['geo_total'] = GEO_SKILL_BASE + t.get('geo_skill', 0) + t.get('bell', 0) + _geo_merits()
        over = max(0, n['geo_total'] - GEO_SKILL_CAP)
        n['geo_skill'], n['bell'] = t.get('geo_skill', 0), t.get('bell', 0)
        if over:                                     # (the points past 900 are worth nothing: taken off the bell skill first, then geo)
            cut = min(over, n['bell'])
            n['bell'] -= cut
            n['geo_skill'] -= over - cut
    if focus == 'Luopan':
        n.update(luopan.numbers(gear))
    n['ability'] = a
    n['hp'] = sum(pld.hp_of(c) for c in gear.values() if c)
    n['ds_absorb'] = round((pld.BASE_HP + n['hp']) * 0.5 * (1 + t.get('ds_pot', 0) / 100))
    n['snap_cap'] = snap_gear_cap()
    if ctx.get('flurry'):
        n['flurry'] = ctx['flurry']
        n['snap_cap'] = max(0, snap_gear_cap() - ctx['flurry'])
    # real results where a formula is known (real.py, PLAN.md E1): the points of the stats it stands for are dropped in value()
    import real
    if focus == 'Enhancing skill':
        # (Temper II stops at 40 % Triple Attack = 700 skill, Gain- / Boost- and Barspells at 500: skill past the spell's stop is worth nothing)
        n['skill_total'] = magic_skill.base(job, 'enhancing', 0) + n.get('enh_skill', 0)
        stop = ctx.get('skill_stop')
        if stop != 500:                      # ("Gain magic effect" gear: only for the Gain spells themselves, not Temper or a set for several spells)
            n['gain'] = 0
        if stop and n['skill_total'] > stop:
            n['skill_over'] = min(n['skill_total'] - stop, n.get('enh_skill', 0))
            n['enh_skill'] = n.get('enh_skill', 0) - n['skill_over']
    if focus == 'Phalanx':
        hit = real.phalanx_hit(job, t.get('enh_skill', 0), t.get('phalanx', 0))
        if hit is not None:
            n['real'], n['real_value'] = 'Phalanx', hit
            n['real_words'] = f"Phalanx -{hit} a hit (Enhancing skill {magic_skill.base(job, 'enhancing') + t.get('enh_skill', 0)}, gear +{t.get('phalanx', 0)})"
    elif focus == 'Stoneskin':
        # (the HP the gear adds to what the job absorbs with none: past the 350 cap only Stoneskin+ adds; f['pts']['ss'] points for each HP)
        s = stoneskin(job, sub, t)
        n['ss_hp'] = s['hp']
        n['real'], n['real_value'], n['real_words'], n['real_weight'] = 'Stoneskin', s['more'], s['words'], f['pts']['ss']
    elif focus == 'Occult Acumen':
        rate = OCCULT_JOB.get(job, 0) + t.get('occult', 0)
        n['real'], n['real_value'], n['real_weight'] = 'Occult Acumen', round(rate * (1 + t.get('stp', 0) / 100), 2), 1
        n['real_words'] = f"{n['real_value']:.0f} TP from a 100 MP nuke (Occult Acumen {rate}, Store TP +{t.get('stp', 0)})"
    elif focus in ('Drain and Aspir', 'Death: Drain and Aspir'):
        def amount(skill):
            return skill * 1.5 + 105 if job == 'DRK' else skill * 0.8 if skill >= 300 else skill * 2 / 3 + 40      # (Drain III; Aspir III)
        own = magic_skill.base(job, 'dark', 404 if sub == 'SCH' else 380) or 380
        got = amount(own + t.get('dark_skill', 0)) * (1 + t.get('drain', 0) / 100) * (1 + t.get('dark_aff', 0) / 100)
        n['real'], n['real_value'], n['real_weight'] = 'Drained', round(100 * (got / amount(own) - 1), 2), f['pts']['drain']
        n['real_macc'] = t.get('dark_skill', 0)
        n['real_words'] = (f"up to {got:.0f} {'HP (Drain III)' if job == 'DRK' else 'MP (Aspir III)'} drained (Dark magic skill {own + t.get('dark_skill', 0)}, "
                           f"potency {t.get('drain', 0):+d} %, darkness {t.get('dark_aff', 0):+d} %)")
    elif focus == 'Death':
        dmg = ((DEATH_MP + t.get('MP', 0)) * 3 + min(32, t.get('mdmg', 0))) * (100 + DEATH_MAB + t.get('matk', 0)) / 100 * (1 + t.get('dark_aff', 0) / 100)
        dmg *= 1.35 * (1 + (DEATH_BURST + min(40, t.get('mbb', 0)) + t.get('mbb2', 0)) / 100)
        n['real'], n['real_value'], n['real_weight'] = 'Death', round(dmg / 100, 2), 1
        n['real_words'] = (f"about {round(dmg, -2):,.0f} damage on a burst before the monster's defense (MP {t.get('MP', 0):+d}, Magic Atk. Bonus {t.get('matk', 0):+d}, "
                           f"darkness {t.get('dark_aff', 0):+d} %, burst damage {min(40, t.get('mbb', 0))} % + II {t.get('mbb2', 0)} %)")
    elif focus in pet_moves.FOCI:
        r = pet_moves.result(t, focus, ctx.get('pet'))
        n['real'], n['real_value'], n['real_weight'], n['real_words'], n['pet_level'] = focus, r['value'], 1, r['words'], r['level']
    elif focus in RECAST_FOCI:
        # (the recast the gear cuts, past what the job's own Fast Cast cuts; f['pts']['haste'] points for each %, as 1 % gear haste had)
        cut = recast_cut(fb, t.get('fast', 0), t.get('haste', 0))
        if focus.startswith('Blue magic') and t.get('blue_recast'):     # (Hashishin Bazubands +3 -16 %: a cut of its own, times the others)
            cut = round(100 - (100 - cut) * (1 - t['blue_recast'] / 100), 2)
        n['recast'] = cut
        n['real'], n['real_value'], n['real_weight'] = 'Recast', round(cut - recast_cut(fb, 0, 0), 2), f['pts']['haste']
        n['real_words'] = (f"recast {round(cut, 1):g} % shorter (gear haste {t.get('haste', 0)} % of 26; Fast Cast {t.get('fast', 0)} % of {n['fast_cap']}"
                           + (f", your job gives {fb}" if fb else '') + ', counts half)')
    elif ctx.get('hit'):
        kind, base = ctx['hit']
        h = real.hit(kind, base, gear, t.get('step_acc', 0) if focus == 'Steps' else 0)
        apts = f['pts'].get('racc' if kind == 'ranged' else 'acc', 1)
        # (1 % of hits is 2 accuracy: it weighs what 2 accuracy weighed for this kind of set, until the cap)
        n['real'], n['real_value'], n['real_words'], n['real_weight'] = 'Hit rate', h['value'], h['words'], 2 * apts
    elif ctx.get('spell'):
        e = real.enfeeble(ctx['spell'], t.get('enf_skill', 0), t.get('MND', 0), t.get('enf_eff', 0), job, sub)
        if e:
            n['real'], n['real_value'], n['real_words'] = ctx['spell'], e['value'], e['words']
            # (landing it: the magic accuracy the gear's skill and MND give still counts, as magic accuracy gear does - math audit #24)
            n['real_macc'] = real.landing_macc(ctx['spell'], e)
            if n['real_macc']:
                n['real_words'] += f"; landing it: skill and MND gear add {n['real_macc']:+.0f} magic accuracy"
    return n


def _pts(f, c):
    """(points per stat, extra points) for a set's numbers: a real result takes the place of the stats it is worked out from."""
    if not c.get('real'):
        return f['pts'], 0
    import real
    gone = _replaces(c['real'])
    # (an enfeeble's skill and MND still help it land: their magic accuracy weighs what magic accuracy gear weighs here - real_macc)
    return ({k: p for k, p in f['pts'].items() if k not in gone},
            c.get('real_weight', real.WEIGHT.get(c['real'], 1)) * c['real_value'] + f['pts'].get('macc', 0) * c.get('real_macc', 0))


def capped(n, focus):
    """The numbers after the game's caps."""
    c = dict(n)
    c['fast'] = min(n.get('fast', 0), n.get('fast_cap', 80))
    c['haste'] = min(n.get('haste', 0), 26)
    c['quick'] = min(n.get('quick', 0), healing.CAP_QUICK)
    c['sird'] = min(n.get('sird', 0), 92)
    c['th'] = min(n.get('th', 0), n.get('th_cap', 4))
    c['snap'] = min(n.get('snap', 0), n.get('snap_cap', snap_gear_cap()))
    c['bp1'] = min(n.get('bp1', 0), 15)
    c['perp'] = min(n.get('perp', 0), PERP_CAP)
    c['bp2'] = min(n.get('bp2', 0), 15)
    c['potency'] = min(n.get('potency', 0), healing.CAP_POTENCY)
    c['received'] = min(n.get('received', 0), healing.CAP_RECEIVED)
    c['enmity_down'] = min(n.get('enmity_down', 0), healing.CAP_ENMITY)
    c['aquaveil'] = min(n.get('aquaveil', 0), 1)
    c['mbb'] = min(n.get('mbb', 0), 40)
    if focus == 'Luopan':
        luopan.capped(c)
    return c


def value(gear, focus):
    """The points of a set. focus: a FOCUS name, or (name, ctx)."""
    ctx = None
    if isinstance(focus, tuple):
        focus, ctx = focus
    f = FOCUS.get(focus) or FOCUS['Ability']
    c = capped(numbers(gear, focus, ctx), focus)
    pts, extra = _pts(f, c)
    v = sum(p * c.get(k, 0) for k, p in pts.items()) + extra
    return round(v, 3)


def main_value(gear, focus):
    """The points of only what the set is for (its 'show' stats): a set isn't "better" for damage taken alone when that isn't its job."""
    ctx = None
    if isinstance(focus, tuple):
        focus, ctx = focus
    f = FOCUS.get(focus) or FOCUS['Ability']
    c = capped(numbers(gear, focus, ctx), focus)
    if focus == 'Luopan':                   # (its own scale: PTS puts 100 on each % of luopan damage taken, so a Regen gain never reached 1 % - luopan.py)
        return luopan.main_points(c)
    keys = set(f['show']) | ({'jan'} if 'ja' in f['show'] else set()) | ({'song_one'} if 'songs' in f['show'] else set()) |         ({'song_skill_use'} if 'song_skill' in f['show'] else set())
    if 'phys' in keys:
        keys.add('magic')
    pts, extra = _pts(f, c)
    return round(sum(p * c.get(k, 0) for k, p in pts.items() if k in keys) + extra, 3)


def words(n, focus=None):
    """'Fast Cast 64 % of 80, Quick Magic 2 %': what matters for the set."""
    if focus == 'Luopan':
        return luopan.words(n)
    f = FOCUS.get(focus or '') or FOCUS['Ability']
    out = []
    gone = ()
    if n.get('real'):                       # (the real result first; the stats it is worked out from aren't listed again)
        out.append(n['real_words'])
        gone = _replaces(n['real'])
    for k in f['show']:
        if k in gone:
            continue
        v = n.get(k, 0)
        if k == 'ja':
            if n.get('ability'):
                out.append(f"{v} piece(s) for {n['ability']}" if v else f"nothing for {n['ability']}")
            continue
        if k == 'song_one':
            if v:
                out.append(f"the song's own +{v}")
            continue
        if k == 'string' and 'string_total' in n:
            out.append(f"String instrument skill +{v} (about {n['string_total']} in all: Horde Lullaby reaches {n['horde_reach']} yalms"
                       + (', fixed by the horn' if n.get('horde_wind') else '') + ')')
            continue
        if k == 'song_dur' and n.get('song_fixed'):
            out.append('song duration fixed at 15 minutes (Miracle Cheer)')
            continue
        if k == 'geo_skill' and n.get('geo_total'):
            out.append(f"Geomancy + Handbell skill {n['geo_total']} of {GEO_SKILL_CAP}" + (f" ({_geo_merits()} from merits)" if _merits_known() else " (no merits known)"))
            continue
        if k == 'bell' and n.get('geo_total'):
            continue
        if k == 'song_skill':
            cap = n.get('song_skill_cap')
            out.append((f"Singing + instrument skill {v} (skill doesn't change this song)" if cap is None else f"Singing + instrument skill {v} of {cap}")
                       + (f" ({n['song_merits']} from merits)" if n.get('song_merits') else ''))
            continue
        lab = LABEL.get(k, k)
        if k in ('phys', 'magic'):
            if not any(x.startswith('damage taken') for x in out):
                out.append(f"damage taken {n['phys']} % / {n['magic']} %")
            continue
        if k == 'fast':
            out.append(f"Fast Cast {v} % of {n.get('fast_cap', 80)}" + (f" (your job gives {n['fast_job']})" if n.get('fast_job') else '')
                       + (f", Grimoire casting time -{n['grim_cast']} % on top" if n.get('grim_cast') else ''))
            continue
        if k == 'th':
            out.append(f"Treasure Hunter +{v} of {n.get('th_cap', 4)} from gear")
            continue
        if k == 'snap':
            out.append(f"Snapshot {v} % of {n.get('snap_cap', snap_gear_cap())} from gear" + (f" (Flurry gives {n['flurry']} %)" if n.get('flurry') else ''))
            continue
        if k in ('bp1', 'bp2'):
            out.append(f"{lab} -{v} of 15")
            continue
        if k == 'pr':
            out.append(f"Phantom Roll +{v} (only the highest piece counts)")
            continue
        if k == 'potency':
            out.append(f"Cure potency {v} % of 50")
            continue
        sign = '-' if k in ('ready_delay',) else '+'
        out.append(f"{lab} {sign}{v}{' %' if k in PCT else ''}")
    if not any(k in f['show'] for k in ('phys', 'magic')) and (n.get('phys') or n.get('magic')):
        out.append(f"damage taken {n['phys']} % / {n['magic']} %")
    return ', '.join(out)


def advice(n, focus):
    """A line about the set's numbers against the caps; '' when there's nothing to say."""
    if focus == 'Luopan':
        return luopan.advice(n)
    tips = []
    f = focus or ''
    fz = FOCUS.get(f) or {}
    if 'fast' in fz.get('pts', {}) and fz['pts']['fast'] >= 10:
        if n.get('fast', 0) > n.get('fast_cap', 80):
            tips.append(f"Fast Cast {n['fast']} %: {n['fast'] - n['fast_cap']} % past the cap does nothing - that slot could carry something else")
        elif n.get('fast', 0) < n.get('fast_cap', 80):
            tips.append(f"Fast Cast {n['fast']} % of {n['fast_cap']}: {n['fast_cap'] - n['fast']} % short of the cap")
    if f == 'Treasure Hunter' and n.get('th', 0) < n.get('th_cap', 4):
        tips.append(f"Treasure Hunter +{n.get('th', 0)} from gear: the most that counts is +{n['th_cap']}")
    if f == 'Treasure Hunter' and n.get('th', 0) > n.get('th_cap', 4):
        tips.append(f"Treasure Hunter +{n['th']}: past +{n['th_cap']} does nothing")
    cap_ = n.get('snap_cap', snap_gear_cap())
    if f == 'Snapshot' and n.get('snap', 0) < cap_:
        tips.append(f"Snapshot {n.get('snap', 0)} %: {cap_} % from gear is the cap (with " + ("your merits" if snap_gear_cap() != SNAP_GEAR_CAP else "5/5 merits") + (f" and Flurry's {n['flurry']} %)" if n.get('flurry') else
                                                                                          "); Flurry from a RDM / GEO adds more"))
    if f == 'Snapshot' and n.get('snap', 0) > cap_:
        tips.append(f"Snapshot {n['snap']} %: past {cap_} % from gear does nothing" + (" with Flurry up: the rest could be Rapid Shot" if n.get('flurry') else ''))
    if f.startswith('Blood Pact') and n.get('pet_level') == 99:
        tips.append('nothing in the set gives the avatar its level: Epitaph or a Sancus Sachet in the ammo slot makes it 119, far more damage than any other piece')
    if f == 'Blood Pact delay' and (n.get('bp1', 0) > 15 or n.get('bp2', 0) > 15):
        tips.append('Blood Pact delay past -15 (each kind) does nothing')
    if f == 'Songs: buff' and n.get('song_skill_cap') and n.get('song_skill', 0) > n['song_skill_cap']:
        tips.append(f"Singing + instrument skill {n['song_skill']}: {n['song_skill'] - n['song_skill_cap']} past the song's cap of "
                    f"{n['song_skill_cap']} does nothing - those slots could carry All songs + or song duration")
    if f in ('Geocolure', 'Indicolure', 'Entrust') and n.get('geo_total', 0) > GEO_SKILL_CAP:
        tips.append(f"Geomancy + Handbell skill {n['geo_total']}: {n['geo_total'] - GEO_SKILL_CAP} past 900 does nothing ({str(_geo_merits()) + ' from merits counted' if _merits_known() else 'no merits known'}) - "
                    + ("those slots could carry Indicolure duration" if f in ('Indicolure', 'Entrust') else "those slots could carry Conserve MP or damage taken"))
    if f in ('Geocolure', 'Indicolure', 'Entrust') and n.get('geo_total', 0) < GEO_SKILL_CAP - 40:
        tips.append(f"Geomancy + Handbell skill {n['geo_total']} of 900: Indi- and Geo- spells are weaker under it (Azimuth Hood, Bagua Tunic, "
                    "Geo. Mitaines, Lifestream Cape, Dunna, Incanter's / Melic / Deceiver's Torque, Stikini, Fulla / Gna Earring add skill)")
    if f == 'Songs: dummy' and n.get('song_dur', 0):
        tips.append(f"song duration +{n['song_dur']} %: a dummy song should be short, so a new song overwrites it and not a real one")
    if f == 'Songs: Horde Lullaby' and n.get('horde_wind'):
        tips.append("a horn fixes Horde Lullaby's reach at 4 yalms: a harp (Daurdabla, Blurred Harp +1) reaches further with String skill")
    if f.startswith('Songs') and n.get('song_fixed') and n.get('song_dur_lost') and f != 'Songs: dummy':
        tips.append(f"Miracle Cheer sets the song to 15 minutes: the +{n['song_dur_lost']} % song duration gear does nothing with it, so those slots could carry All songs + or the song's own +")
    if fz.get('pts', {}).get('ja') and n.get('ability') and not n.get('ja'):
        tips.append(f"none of your gear boosts {n['ability']}")
    if f == 'Phantom Roll' and n.get('pr', 0) == 0:
        tips.append('no "Phantom Roll +n" piece: Regal Necklace, Lanun Knife or Rostam make every roll stronger')
    if 'potency' in fz.get('pts', {}) and n.get('potency', 0) > healing.CAP_POTENCY:
        tips.append(f"Cure potency {n['potency']} %: past 50 % is wasted")
    return '; '.join(tips)


# ------------------------------------------------------------------ building a set
def useful(cands, focus, ctx=None):
    """The candidates with anything this kind of set counts."""
    f = FOCUS.get(focus) or FOCUS['Ability']
    keys = set(f['pts']) | set(f.get('cast', ()))
    keys |= {'dt', 'pdt', 'mdt', 'dt2', 'pdt2', 'mdt2'} if ('phys' in keys or 'magic' in keys) else set()
    if 'enmity_down' in keys:
        keys.add('enmity')
    if focus == 'Luopan':                   # (its points are on lu_phys / lu_magic, worked out from each piece's lu_dt / lu_pdt / lu_mdt)
        keys |= set(luopan.POOL_KEYS)
    a = (ctx or {}).get('ability')
    s = (ctx or {}).get('song')
    leth = focus == 'Enhancing duration: Composure'          # (the set bonus is all a Lethargy piece may give here)
    return [c for c in cands if any(c['stats'].get(k) for k in keys) or (leth and c.get('set') == 'lethargy') or (a and boosts(c, a)) or (s and boosts(c, s))]


def _locked(cur, data):
    """Slots that must stay: an item that lets you cast a spell (Twilight / Crepuscular Cloak for Impact, Daybreak for Dispelga), and the head under a cloak."""
    out = set()
    for slot, c in cur.items():
        text = data.text.get(c['id'], '') if data else ''
        if 'Able to cast' in text or 'Enables' in text or c.get('blocks'):
            out.add(slot)
            out |= set(c.get('blocks') or ())
    return out


def _put_cloak(path, cur, cands, data, notes):
    """Impact can only be cast with a Twilight / Crepuscular Cloak on. A set for it that wears another body (or names a cloak he doesn't have)
    gets the one he owns, put in `cur`. True when it had to be put in."""
    if not re.search(r'\bimpact\b', (path or '').lower()) or not data:
        return False
    def casts(c):
        return bool(c) and bool(re.search(r'(?:Able to cast|Enables)[^\n]*\n?[^\n]*Impact', data.text.get(c['id'], '')))
    if casts(cur.get('body')):
        return False
    have = [c for c in cands if healing.fits(c, 'body') and casts(c)]
    if not have:
        notes.append("you have no Twilight or Crepuscular Cloak in your bags: Impact can't be cast without one")
        return False
    best = max(have, key=lambda c: (c['stats'].get('macc', 0), c['id']))
    cur['body'] = best
    for s in best.get('blocks') or ('head',):
        cur.pop(s, None)
    notes.append(f"this set can't cast Impact: it needs your {best['name']} on")
    return True


ONTOP = ('Ability', 'Treasure Hunter', 'Sneak Attack', 'Trick Attack', 'Doom')


SONG_FOCI = ('Songs: buff', 'Songs: enfeeble', 'Songs: Horde Lullaby', 'Songs: dummy', 'Fast cast: songs', 'Fast cast')
NEEDS_INSTRUMENT = (('honor march', 'Marsyas'), ('honormarch', 'Marsyas'), ('aria', 'Loughnashade'))     # (songs only that instrument can sing)


def needed_instrument(path):
    """The only instrument that can sing the song a set's path names (Honor March: Marsyas, Aria of Passion: Loughnashade), or None."""
    for seg in re.split(r'''[.\[\]"']+''', path or ''):
        s = re.sub(r'[\s_]', '', seg.lower())
        for w, inst in NEEDS_INSTRUMENT:
            if s.startswith(w.replace(' ', '')):
                return inst
    return None


def fix_instrument(path, cur, cands, counts, items, data):
    """A Bard set for a song only one instrument sings (Honor March: Marsyas): the set's own instrument can't sing it, so it is judged with
    that instrument (his copy) or with none. Returns the note to show, or None. Changes cur in place (read only: build() never changes range)."""
    need = needed_instrument(path)
    rng = cur.get('range')
    if not need or not rng or rng['name'] == need:
        return None
    mine = [c for c in cands or () if c['name'] == need and healing.fits(c, 'range')]
    if not mine and (not counts or need in counts):
        mine = list(healing.set_to_gear({'range': {'name': need}}, items, data, cands=cands, keep_range=True, newest=True).values())
    if mine:
        cur['range'] = mine[0]
        return (f"{rng['name']} can't sing this song: only {need} can, so the set is judged with your {need} "
                f"(put range=\"{need}\" in the set, or let your file equip it when the song is sung)")
    del cur['range']
    return f"{rng['name']} can't sing this song: only {need} can, and you don't have one, so the set is judged with no instrument"


def _instruments(cands):
    """His instruments (a harp or a horn in the range slot), one per name and augments."""
    seen, out = set(), []
    for c in cands or ():
        key = (c['name'], tuple(c.get('augments') or ()))
        if c.get('skill') in (STRING, WIND) and healing.fits(c, 'range') and key not in seen:
            seen.add(key)
            out.append(c)
    return out


def bard_notes(path, set_gear, cur, focus, ctx, cands, data):
    """A Bard's song and fast cast sets: what the weapons and the instrument in them cost or miss (check-up lines; nothing is changed).
    Game facts (BG Wiki Tactical_Points, Carnwenhan, Singing; FFXIAH Military Parade 2024): changing main / sub sets TP to 0; swapping one
    instrument for another keeps TP, but range="empty" takes it off and loses TP; with no instrument only one song stays up."""
    if focus not in SONG_FOCI:
        return []
    out = []
    keys = {str(k).lower(): g for k, g in set_gear.items()}
    named_w = [g['name'] for k, g in keys.items() if k in ('main', 'sub') and str(g['name']).lower() not in ('empty', 'none', '')]
    if named_w and FILE['melee']:
        out.append(f"this set puts {' / '.join(named_w)} in your hands: changing main / sub sets TP to 0, so fighting with Naegling you lose your TP "
                   "every time it is worn. Lock the weapons (disable main and sub, never range) or take main / sub out of it; songs then run about "
                   "60 s shorter without Carnwenhan's +50 %")
    m, s_ = cur.get('main'), cur.get('sub')
    staff = (m and m.get('two_handed')) or (s_ and not s_.get('shield') and s_.get('skill') == 0)
    low_p = (path or '').lower()
    dummy = focus == 'Songs: dummy' or 'songplaceholder' in low_p or 'dummy' in low_p      # (a dummy wants a short song: losing Carnwenhan is the point)
    if staff and not dummy:
        out.append(f"{(m or s_)['name']} (a staff / grip) takes Carnwenhan out of your hand: its +50 % song duration is lost while it is held, "
                   "and every weapon change costs TP")
    if any(k in ('range', 'ranged') and str(g['name']).lower() == 'empty' for k, g in keys.items()):
        out.append('range="empty" takes the instrument off: TP is lost and only one song can be kept up. Leave the range slot out of the set instead')
    rng = cur.get('range')
    low = (path or '').lower()
    if focus == 'Songs: dummy':
        if not rng:
            out.append('no instrument named: sing dummy songs with the extra-song harp (Daurdabla, Blurred Harp, Terpander, Loughnashade)')
        elif 'additional song effect' not in (data.text.get(rng['id'], '') if data else '').lower():
            out.append(f"{rng['name']} gives no extra song: a dummy song needs the extra-song harp (Daurdabla, Blurred Harp, Terpander, Loughnashade)")
    if focus == 'Songs: buff' and rng and not any(w in low for w, _ in NEEDS_INSTRUMENT):
        spec = (focus, ctx)
        v0 = value(cur, spec)
        best, best_v = None, v0
        for c in _instruments(cands):
            g = dict(cur)
            g['range'] = c
            v = value(g, spec)
            if v > best_v + 1:
                best, best_v = c, v
        if best and best['name'] != rng['name']:
            out.append(f"your {best['name']} would make this song stronger or longer than {rng['name']} (the Doctor never changes the instrument; "
                       "swapping one instrument for another keeps TP). Keep the harp only if this is the extra song it makes room for")
    return out


def judge(path, set_gear, job, sub, cands, counts, items, data, need=None, focus=None, build=True, base=None, ideas=None, keep=None):
    """One set, the same shape as pld.judge / pup.judge. base: healing.defaults(job, sub) for cures (worked out when None).
    ideas: (all candidates for the job) to say which gear he doesn't own would do better."""
    job, sub = (job or '').upper(), (sub or '').upper()
    focus = focus or focus_for(path, job) or 'Ability'
    if focus == 'Luopan':                   # (a luopan-out set: its own builder keeps the handbell and empties the ammo - luopan.py)
        return luopan.judge(path, set_gear, job, sub, cands, counts, items, data, need=need, build=build, ideas=ideas, keep=keep)
    ab = ability_of(path)
    song = song_of(path, focus)
    if not song and focus in ('Songs: enfeeble', 'Songs: Horde Lullaby'):        # (so Lullaby + / Threnody + pieces count)
        song = enf_song_of(path)
    ctx = ctx_for(job, sub, ab if (ab and focus in ('Ability', 'Phantom Roll', 'Steps', 'Violent Flourish', 'Jump', 'Charm', 'Sneak Attack', 'Trick Attack',
                                                      'Quick Draw: damage', 'Quick Draw: accuracy', 'Enmity', 'Lunge')
                                          or focus.startswith('Vivacious')) else None, song)
    if focus == 'Phantom Roll' and ab == 'Phantom Roll':
        ctx['ability'] = None
    if focus == 'Snapshot' and flurry_of(path):              # (sets.precast.RA.Flurry / .Flurry2: a set for when that buff is up)
        ctx['flurry'] = flurry_of(path)
    if focus.startswith('Ranged shots') or focus == 'Steps':                      # (how often it hits the picked monster: real.py)
        import real
        kind = 'ranged' if focus.startswith('Ranged') else 'melee'
        cur0 = healing.set_to_gear(set_gear, items, data, keep_range=(kind == 'ranged'))     # (a shooting set's own gun counts)
        weapons = [(s, cur0[s]['name']) for s in real.WEAPON_SLOTS if cur0.get(s)]
        if kind == 'ranged' and not cur0.get('range'):         # (his shooting sets don't name the gun: his best one stands in)
            guns = [c for c in cands if healing.fits(c, 'range') and c.get('skill') in (25, 26)]
            if guns:
                weapons.append(('range', max(guns, key=lambda c: (c['stats'].get('racc', 0), c['id']))['name']))
        has = any(s_ == ('range' if kind == 'ranged' else 'main') for s_, _ in weapons)      # (no weapon named: nothing to work accuracy out from)
        base = real.acc_base(job, sub, weapons) if has else None
        if base and real.hit(kind, base, cur0)['value'] > 20:        # (at the 20 % floor nothing would count: points lead the way up from there)
            ctx['hit'] = (kind, base)
            notes_hit = [n for s_, n in weapons if s_ == 'range' and not cur0.get('range')]
        else:
            notes_hit = []
    if focus in pet_moves.FOCI:                              # (the pact or Ready move the set is for)
        ctx['pet'] = pet_moves.move_for(path, focus)
        if not ctx['pet']['named']:
            notes_pet = {'Ready: physical': 'a one-hit and a two-hit move', 'Ready: magic': 'Fireball'}.get(focus, ctx['pet']['name'].title())
    if focus == 'Enhancing skill':
        ctx['skill_stop'] = skill_stop(path)
    if focus.startswith('Enfeebling') and focus != 'Enfeebling (accuracy)':      # (a set for one spell whose strength has a formula: real.py)
        import real
        ctx['spell'] = real.spell_of(path)
    # (a Bard: the instrument counts - read only, never changed - and a name with no copy in the bags is its highest-level version)
    brd = job == 'BRD'
    cur = healing.set_to_gear(set_gear, items, data, cands=cands, keep_range=brd, newest=brd)
    notes = [f'judged for: {focus} ({FOCUS[focus]["how"]})']
    if ctx.get('hit') and locals().get('notes_hit'):
        notes.append(f"hit rate worked out with your {notes_hit[0]} (the set doesn't name a gun or bow)")
    if focus in pet_moves.FOCI and not ctx['pet']['named']:
        notes.append(f'a general set: judged on {notes_pet}')
    away = sorted({c['name'] for c in cur.values() if counts and c['name'] not in counts})
    if away:
        cur = {s: c for s, c in cur.items() if c['name'] not in away}
        notes.append(f"not in your inventory or wardrobes, so GearSwap can't wear it: {', '.join(away)}")
    if brd:
        n_inst = fix_instrument(path, cur, cands, counts, items, data)
        if n_inst:
            notes.append(n_inst)
        notes += bard_notes(path, set_gear, cur, focus, ctx, cands, data)
    hk = FOCUS[focus].get('healing')
    import gs_create
    # (a Bard keeps its weapons (his report 2026-11-27): Carnwenhan's song duration +50 % is lost when fast cast puts a staff on)
    keep_weapons = job not in gs_create.MAGES or job == 'BRD' or focus in ONTOP or focus.startswith(('Phantom', 'Quick Draw', 'Ranged', 'Snapshot', 'Steps', 'Jump', 'Myrkr', 'Occult'))
    if keep is not None:                                   # (he picked the weapons the sets are made with: Gear Optimization)
        keep_weapons = keep
    if keep_weapons:
        notes.append('weapons kept: a new weapon throws away TP')
    asked = dict(cur)
    no_cloak = _put_cloak(path, cur, cands, data, notes)
    locked = _locked(cur, data)
    only = None
    if focus in ONTOP:                                      # (worn over your other gear: only its own slots, plus slots where a piece for the ability goes)
        only = set(cur)
        if ctx.get('ability'):
            for c in cands:
                if boosts(c, ctx['ability']):
                    only |= {s for s in healing.SLOTS if healing.fits(c, s)}
        if focus == 'Treasure Hunter':
            only |= {s for c in cands if c['stats'].get('th') for s in healing.SLOTS if healing.fits(c, s)} if not cur else set()
        notes.append('a set worn on top of your other gear: only its own slots (and slots where gear for it goes) change')
    if locked:
        only = (only if only is not None else set(healing.SLOTS)) - locked
        notes.append('kept: ' + ', '.join(sorted(cur[s]['name'] for s in locked if s in cur)) + ' (it lets you cast the spell)')
    if hk:
        base = base or _base(job, sub)
        spell = healing.spell_for_set(hk, path, job, sub)
        if FOCUS[focus].get('blue') and spell not in healing.BLUE:      # (picked as a blue magic cure: its formula, whatever the job)
            spell = 'Magic Fruit'
        v0 = healing.evaluate(hk, cur, base, spell)[0]
        out = {'cur': cur, 'best': cur, 'now': v0, 'val': v0, 'n_now': _hnumbers(hk, cur, base, v0, spell), 'changes': {}, 'focus': focus, 'notes': notes,
               'short': 0, 'keep': keep_weapons, 'ideas': []}
        out['n_best'] = out['n_now']
        if build:
            best, val, now = healing.build(hk, cands, cur, base, job, sub, spell=spell, need=need or None, keep_weapons=keep_weapons, counts=counts,
                                           only_slots=only, solace=job == 'WHM' and hk == 'cure')
            out.update(best=best, val=val, now=now, n_best=_hnumbers(hk, best, base, val, spell), changes=healing.changes(cur, best, keep_weapons),
                       short=healing.shortfall(healing.totals(best), need or None))
        return out
    pool = useful(cands, focus, ctx)
    if {k.lower() for k in set_gear} & {'range', 'ranged'} and 'ammo' not in {k.lower() for k in set_gear}:
        pool = [c for c in pool if not healing.fits(c, 'ammo')]     # (a bow or gun in the range slot: other ammo would take it off, as idle.py does)
    if focus == 'Snapshot' or re.search(r'precast\.RA\b', path):     # (what is shot or thrown goes with the shot: a change of ammo in precast would lose it)
        pool = [c for c in pool if not healing.fits(c, 'ammo')]
    elif focus.startswith('Ranged shots') or re.search(r'midcast\.RA\b', path):     # (whatever a shooting set is judged for: a Ninja's shuriken sits in the ammo slot: an orb there can't be thrown)
        pool = [c for c in pool if not healing.fits(c, 'ammo') or c.get('skill') in (25, 26, 27)]
    spec = (focus, ctx)
    n0 = numbers(cur, focus, ctx)
    v0 = value(cur, spec)
    m0 = main_value(cur, spec)
    out = {'cur': cur, 'best': cur, 'now': v0, 'val': v0, 'n_now': n0, 'n_best': n0, 'changes': {}, 'focus': focus, 'keep': keep_weapons, 'notes': notes, 'short': 0,
           'short_now': healing.shortfall(healing.totals(cur), need or None), 'ideas': [], 'main_now': m0, 'main_best': m0}
    if build:
        best, val, now = healing.build('jobset', pool, cur, {}, job, sub, spell=spec, need=need or None, keep_weapons=keep_weapons, counts=counts, only_slots=only)
        out.update(best=best, val=val, now=now, n_best=numbers(best, focus, ctx), changes=healing.changes(cur, best, keep_weapons),
                   short=healing.shortfall(healing.totals(best), need or None))
        # (a hooded cloak over a head piece the file names but he doesn't own: the name must go too, or it comes off / on when he gets that piece)
        named = {str(k).lower(): str(v.get('name') if isinstance(v, dict) else v) for k, v in set_gear.items()}
        for c in [b for b in best.values() if b] if out['changes'] else ():
            for s in c.get('blocks') or ():
                if named.get(s, 'empty').lower() not in ('', 'empty') and s not in out['changes']:
                    out['changes'][s] = 'empty'
        out['main_best'] = main_value(best, spec)
        if ideas:
            out['ideas'] = upgrade_ideas(out['best'], spec, ideas, counts, only, keep_weapons, job=job)
        if no_cloak:                                        # (without its cloak the set can't cast Impact at all: nothing now)
            out.update(cur=asked, now=0, main_now=0, n_now=numbers(asked, focus, ctx), changes=healing.changes(asked, best, keep_weapons))
    return out


def _hnumbers(kind, gear, base, v, spell):
    t = healing.totals(gear)
    pd, md = healing.dt_totals(t)
    return {'healing': kind, 'lines': healing.describe(kind, t, base, v, spell), 'short': healing.short_note(kind, t, base), 'value': v,
            'unit': healing.fmt_value(kind, v), 'phys': pd, 'magic': md}


_BASES = {}


def _base(job, sub):
    if (job, sub) not in _BASES:
        _BASES[(job, sub)] = healing.defaults(job, sub)
    return _BASES[(job, sub)]


def hwords(n):
    return (n.get('unit', '') + ': ' if n.get('unit') else '') + '; '.join(n.get('lines', [])[:2])


def say(n, focus):
    """words() for any focus (the cures' own words)."""
    return hwords(n) if n.get('healing') else words(n, focus)


def tip(n, focus):
    return n.get('short', '') if n.get('healing') else advice(n, focus)


# ------------------------------------------------------------------ gear he doesn't have (the guides' "best in slot", from the game's item list)
def all_candidates(job, items, data):
    """Every level 99 item this job can wear, as a candidate (its text only: augments aren't known for gear he doesn't own). Read once per job."""
    key = (job, id(items))
    if key in _ALL:
        return _ALL[key]
    bit = 1 << checks.JOBS[job] if job in checks.JOBS else 0
    out = []
    for it in items.by_id.values():
        if it.get('level', 0) != 99 or (bit and it['jobs'] and not it['jobs'] & bit):
            continue
        if not it['slots']:
            continue
        out.append(healing.candidate(it, data))
    _ALL[key] = out
    return out


_ALL = {}


def upgrade_ideas(best, spec, every, counts, only=None, keep_weapons=True, n=3, job=None):
    """[(slot, item name, points more)] - the gear he doesn't own that would do the most for what this set is for (main_value: not damage taken), one piece at
    a time (the set as built, that piece swapped in)."""
    import job_rules
    focus, ctx = spec
    if focus == 'Luopan':
        # (Gear Optimization passes every piece as healing read it: read each again so its luopan part counts - Psycloth Lappas, Isa Belt, Bagua
        #  Sandals +3 had no luopan numbers and were never suggested. A handbell's ammo rule: the ammo slot stays out while a bell is in range.)
        every = [luopan.retag(c) for c in every]
        if luopan.is_bell(best.get('range')):
            only = (set(only) if only is not None else set(healing.SLOTS)) - {'ammo'}
    v0 = main_value(best, spec)
    no_ammo = job_rules.lock_ammo(job) if job else False
    pool = useful([c for c in every if c['name'] not in (counts or {})], focus, ctx)
    found = {}
    for s in healing.SLOTS:
        if (keep_weapons and s in ('main', 'sub')) or (only is not None and s not in only) or (no_ammo and s == 'ammo'):
            continue
        for c in pool:
            if not healing.fits(c, s):
                continue
            if s in ('main', 'sub'):
                continue                                    # (weapons: two-handed / shield rules - left to the set builder)
            if healing.clash(best, s, c):                 # (a cloak with a helm on, a helm under a cloak: can't be worn together)
                continue
            g = dict(best)
            g[s] = c
            d = main_value(g, spec) - v0
            if d > 0.5 and d > found.get(c['name'], ('', 0))[1]:
                found[c['name']] = (s, d)
    top = sorted(found.items(), key=lambda x: -x[1][1])[:n]
    return [(s, name, round(d, 1)) for name, (s, d) in top]


def ideas_text(ideas):
    if not ideas:
        return ''
    return 'gear you don\'t have that would do more: ' + ', '.join(f"{name} ({s})" for s, name, d in ideas)


# ------------------------------------------------------------------ which sets of a file
def checked_sets(loaded, job, limit=None):
    """The sets judged here: one of each focus first, then the rest, plainest first."""
    note_file(loaded)                                       # (what this file's Bard sings as a dummy, whether it fights)
    rows = [s for s in loaded.sets if focus_for(s['path'], job)]
    rows.sort(key=lambda s: (s['path'].count('.'), len(s['path'])))
    first, seen = [], set()
    for s in rows:
        f = focus_for(s['path'], job)
        if f not in seen:
            seen.add(f)
            first.append(s)
    rows = first + [s for s in rows if s not in first]
    return rows[:limit] if limit else rows


def coverage(loaded, job):
    """{focus: n sets} of a file, for the job page's line."""
    note_file(loaded)
    out = {}
    for s in loaded.sets:
        f = focus_for(s['path'], job)
        if f:
            out[f] = out.get(f, 0) + 1
    return out


def coverage_text(cov, judged=None):
    if not cov:
        return ''
    n = sum(cov.values())
    top = ', '.join(f'{k} {v}' for k, v in sorted(cov.items(), key=lambda x: -x[1])[:6])
    return f"Job sets (by what the set is for): {judged if judged is not None else n} of {n} checked ({top}{' ...' if len(cov) > 6 else ''})"
