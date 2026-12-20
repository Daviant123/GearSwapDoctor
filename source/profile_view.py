"""
GearSwap Doctor: "My character" - what Steward saved about a character (Steward 1.2.3 profile), and what the Doctor does with it (2026-12-09).
Levels, job points, master levels, merits that change the math, race, Mastery Rank, a BLU's set spells and traits.
"""
import checks

JOBS = ['WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF', 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG', 'SMN', 'BLU', 'COR', 'PUP',
        'DNC', 'SCH', 'GEO', 'RUN']
USED = ('critical_hit_rate', 'double_attack_rate', 'triple_attack_rate', 'store_tp_effect', 'zanshin_attack_rate', 'subtle_blow_effect',
        'kick_attack_rate', 'recycle', 'snapshot', 'spell_interruption_rate', 'geomancy', 'handbell', 'cure_cast_time')


def _nice(k):
    return k.replace('_', ' ').capitalize()


def lines(who, profile=None):
    pr = profile if profile is not None else (checks.LAST_PROFILE or {})
    if not pr:
        return [f'{who}: nothing saved yet.',
                'Load Steward 1.2.3 or newer on that character (//lua r steward in game), zone once, and click Check now.']
    out = [who + (f" - {pr['race']}" if pr.get('race') else '') + (f", Mastery Rank {pr['mastery']}" if pr.get('mastery') is not None else ''), '']
    lv, jp, ml = pr.get('levels') or {}, pr.get('jp') or {}, pr.get('ml') or {}
    rows = [j for j in JOBS if lv.get(j)]
    if rows:
        out.append('Job        Level   Job points spent   Master level')
        for j in sorted(rows, key=lambda j: (-int(lv.get(j, 0)), -int(jp.get(j, 0)), j)):
            out.append(f"{j:<10} {lv.get(j, 0):>5}   {jp.get(j, 0):>16}   {ml.get(j, '-') if ml else '-':>12}")
        if not ml:
            out.append('(master levels: zone once with Steward 1.2.3 loaded - until then wsdist uses 20)')
        out.append('')
    m = pr.get('merits') or {}
    if m:
        import merits
        norm = {merits.key(k): (k, v) for k, v in m.items()}
        used = [(norm[merits.key(k)][0], norm[merits.key(k)][1]) for k in USED if merits.key(k) in norm and norm[merits.key(k)][1]]
        out.append('Merits the math uses: ' + (', '.join(f'{_nice(k)} {v}' for k, v in used) or 'none of them'))
        # (math audit #6: Windower saves skill merits as 'sword', 'blue' ... - no '_skill' at the end; merits.is_skill knows both)
        skills = [(k, v) for k, v in m.items() if merits.is_skill(k) and v]
        if skills:
            out.append('Skill merits: ' + skill_words(skills))
        out.append(f'({sum(int(v or 0) for v in m.values())} merits placed in all)')
        out.append('')
    import blu_traits
    if blu_traits.spells_read(pr):               # (#25: only real blue magic counts; junk or an empty list is "not read")
        names = blu_traits.spell_names(pr['blu'])
        out.append(blu_traits.summary(pr))
        out.append('Set spells: ' + ', '.join(sorted(names)))
    elif lv.get('BLU'):
        out.append(blu_traits.NOT_READ_NOTE)
    return out


def _skill_name(k):
    n = str(k).replace('_skill', '').replace(' Skill', '').replace('_', ' ').strip()
    return n.capitalize() + ' skill'


def skill_words(skills):
    """'Sword skill 8, Club skill 6' - or, when most skills share one count, '8 in every skill except Axe skill 1, Katana skill 4'."""
    from collections import Counter
    items = sorted((_skill_name(k), int(v)) for k, v in skills)
    if len(items) >= 10:
        top, n = Counter(v for _k, v in items).most_common(1)[0]
        if n >= len(items) * 0.6:
            rest = [f'{k} {v}' for k, v in items if v != top]
            return f'{top} in {len(items) - len(rest)} skills' + (' (all but: ' + ', '.join(rest) + ')' if rest else '')
    return ', '.join(f'{k} {v}' for k, v in items)
