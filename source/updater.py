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
          '        ws_atk_modifier = getattr(player, "abilities", {}).get("Naegling buffs", 13) / 100 # (GearSwap Doctor: the buffs that are up)\n'),
         # the monster's magic damage taken (Apex Toad "Magic DT%" -25 = takes 25 % less; BG Wiki Magic Damage, TMDA): wsdist's spells
         # multiply by (1 + it/100), but Quick Draw and the magic weapon skills (and the magic half of hybrid ones) by (1 - it/100):
         # x1.25 instead of x0.75 (math audit #7, 2026-12-18: Sanguine Blade shown 1.67x too high)
         ('actions.py',
          '        magic_multiplier = resist_state*magic_attack_ratio*element_magic_attack_bonus*dayweather_bonus*(1-enemy_mdt/100)',
          "        # (GearSwap Doctor: the monster's magic damage taken counts the same way as for spells: -25 % = x0.75)\n"
          '        magic_multiplier = resist_state*magic_attack_ratio*element_magic_attack_bonus*dayweather_bonus*(1+enemy_mdt/100)'),
         ('actions.py',
          '        magic_multiplier = resist_state*magic_attack_ratio*element_magic_attack_bonus*dayweather_bonus*klimaform_bonus*(1-enemy_mdt/100)',
          "        # (GearSwap Doctor: the monster's magic damage taken counts the same way as for spells: -25 % = x0.75)\n"
          '        magic_multiplier = resist_state*magic_attack_ratio*element_magic_attack_bonus*dayweather_bonus*klimaform_bonus*(1+enemy_mdt/100)'),
         # a BLU's own Blue Magic skill (424 + master level) and a GEO's Dark Magic skill (373 + master level) went to misspelled
         # stats nothing reads: a BLU had 52 skill (math audit #9)
         ('create_player.py',
          '"Blue Magci Skill":424,},\n',
          '"Blue Magic Skill":424,}, # (GearSwap Doctor: was "Blue Magci Skill")\n'),
         ('create_player.py',
          '"Dark Skill":373,},\n',
          '"Dark Magic Skill":373,}, # (GearSwap Doctor: was "Dark Skill")\n'),
         # black magic base damage, V and M per dINT band: BG Wiki Magic Damage's numbers where wsdist's table has typos (page read in
         # full 2026-12-18, math audit #16): tier IV fire / ice / thunder M at dINT 0-49 and Thunder IV at 300, tier V wind / fire /
         # ice / thunder at 50, tier VI at 200, and the -ja row from dINT 100 on (wsdist skipped its 100-199 band)
         ('get_dint_m_v.py',
          '    v,m = mv[tier][element][window]\n',
          "    # (GearSwap Doctor: BG Wiki Magic Damage's V and M where the table above has typos)\n"
          '    _gsd_bg = {("IV","fire"):{"0":[520,4.2]}, ("IV","ice"):{"0":[560,3.9]}, ("IV","thunder"):{"0":[600,3.6],"300":[1425,1.0]},\n'
          '               ("V","wind"):{"50":[1010,4.5]}, ("V","fire"):{"50":[1040,4.24]}, ("V","ice"):{"50":[1070,4.0]}, ("V","thunder"):{"50":[1100,3.74]},\n'
          '               ("VI","water"):{"200":[2120,3.9]}, ("VI","wind"):{"200":[2140,3.8]}, ("VI","fire"):{"200":[2160,3.7]},\n'
          '               ("VI","ice"):{"200":[2180,3.6]}, ("VI","thunder"):{"200":[2200,3.5]},\n'
          '               ("ja","earth"):{"100":[1300,4.0],"200":[1700,3.0],"300":[2000,2.0],"400":[2200,1.0]},\n'
          '               ("ja","water"):{"100":[1317,3.95],"200":[1712,2.98],"300":[2010,2.0],"400":[2210,1.0]},\n'
          '               ("ja","wind"):{"100":[1335,3.9],"200":[1725,2.96],"300":[2021,2.0],"400":[2221,1.0]},\n'
          '               ("ja","fire"):{"100":[1352,3.85],"200":[1737,2.94],"300":[2031,2.0],"400":[2231,1.0]},\n'
          '               ("ja","ice"):{"100":[1370,3.8],"200":[1750,2.92],"300":[2042,2.0],"400":[2242,1.0]},\n'
          '               ("ja","thunder"):{"100":[1387,3.75],"200":[1762,2.9],"300":[2052,2.0],"400":[2252,1.0]}}\n'
          '    mv[tier][element].update(_gsd_bg.get((tier, element), {}))\n'
          '    v,m = mv[tier][element][window]\n'),
         # the search starts from the set it's handed (math audit #14, 2026-12-19): build_set put random gear in every slot, so the set
         # GearSwap Doctor hands in was lost, the damage taken fix above never fired, and a damage taken search took 3-10 times longer.
         # Kept only with the damage taken asked and at most 1 more (from 2 past, one round ends on slower sets than wsdist's own rounds)
         # and with gear besides the weapons. Random gear, as wsdist meant, otherwise and when the runner marks abilities["GSD random
         # start"] (dt_start filled the set). Measurements: cluster U2's reports (MATH_AUDIT.md #14)
         ('wsdist.py',
          '    for slot in starting_gearset:\n'
          '\n'
          "        # Unequip gear you can't wear if it's already equipped, even if the slot is \"frozen\"\n"
          '        if main_job.lower() not in starting_gearset[slot]["Jobs"]:\n'
          '            starting_gearset[slot] = Empty\n'
          '\n'
          '        frozen_slot = (len(check_gear[slot]) == 0)\n'
          '        if not frozen_slot:\n'
          '            starting_gearset[slot] = np.random.choice(check_gear[slot])\n',
          "    # (GearSwap Doctor: a starting set with gear in it is where the search starts - math audit #14. Random gear, as in wsdist's own\n"
          '    #  search, for a set with no gear but weapons, one the caller marks "GSD random start", or one 2 % or more past a damage taken limit: one\n'
          "    #  round from there can't trade the extra damage taken back for damage as well as wsdist's own rounds do)\n"
          '    _gsd_keep = not abilities.get("GSD random start") and any(_g["Name"] != "Empty" and main_job.lower() in _g["Jobs"] for _s, _g in starting_gearset.items() if _s not in ("main", "sub", "ranged") and len(check_gear.get(_s, [])) > 0)\n'
          '    if _gsd_keep and (pdt_requirement < 0 or mdt_requirement < 0):\n'
          '        try:\n'
          '            _gsd_k = create_player(main_job, sub_job, master_level, {_s: (_g if main_job.lower() in _g["Jobs"] else Empty) for _s, _g in starting_gearset.items()}, buffs, abilities).stats\n'
          '            _gsd_keep = not ((pdt_requirement < 0 and max(-50, _gsd_k.get("PDT",0) + _gsd_k.get("DT",0)) + _gsd_k.get("PDT2",0) + _gsd_k.get("DT2",0) <= pdt_requirement - 2)\n'
          '                             or (mdt_requirement < 0 and max(-50, _gsd_k.get("MDT",0) + _gsd_k.get("DT",0)) + _gsd_k.get("MDT2",0) + _gsd_k.get("DT2",0) <= mdt_requirement - 2))\n'
          '        except Exception:\n'
          '            _gsd_keep = False\n'
          '    for slot in starting_gearset:\n'
          '\n'
          "        # Unequip gear you can't wear if it's already equipped, even if the slot is \"frozen\"\n"
          '        if main_job.lower() not in starting_gearset[slot]["Jobs"]:\n'
          '            starting_gearset[slot] = Empty\n'
          '\n'
          '        frozen_slot = (len(check_gear[slot]) == 0)\n'
          '        if not frozen_slot:\n'
          '            if not _gsd_keep:\n'
          '                starting_gearset[slot] = np.random.choice(check_gear[slot])\n'),
         # ...and that set is scored first (#14, S5): each round started from best_metric 0.0001, so the first swap tried replaced the set
         # even when it was worse. It is scored only when the search itself would take it: the round's damage taken and the checks every
         # swap gets (one weapon in both hands, ammo the ranged weapon can't fire, a hood with a head piece, Balder Earring +1 with a JSE
         # earring, ...; a set from his file can break them, and it would then be the score to beat). Only a first round can be (later
         # rounds tighten the limit past the set they start from), and only a start the fix above kept: random gear goes on as wsdist's own
         # search, number for number (the same set from the same random order). With the damage taken asked, the first pass makes only the best swap of
         # all (next fix): the first one found decided the set (his BLU TP set at 30 % took 4.047 s per 1,000 TP in 3 of 5 tries instead of
         # the 4.020 s wsdist's own slow search finds)
         ('wsdist.py',
          '        best_metric = 0.0001 # Metric used to find the best set. This part of the code exclusively looks for "highest number".\n',
          '        best_metric = 0.0001 # Metric used to find the best set. This part of the code exclusively looks for "highest number".\n'
          "        # (GearSwap Doctor: the set the round starts from is scored first, so the first swap tried can't replace a better one - math audit #14)\n"
          '        _gsd_bf = []\n'
          '        try:\n'
          '            _gsd_s = create_player(main_job, sub_job, master_level, best_set, buffs, abilities)\n'
          '            _gsd_sp = max(-50, _gsd_s.stats.get("PDT",0) + _gsd_s.stats.get("DT",0)) + _gsd_s.stats.get("PDT2",0) + _gsd_s.stats.get("DT2",0)\n'
          '            _gsd_sm = max(-50, _gsd_s.stats.get("MDT",0) + _gsd_s.stats.get("DT",0)) + _gsd_s.stats.get("MDT2",0) + _gsd_s.stats.get("DT2",0)\n'
          '            # (only a set the search itself would take: the checks every swap gets below)\n'
          '            _gsd_t = best_set\n'
          '            _gsd_ty = {_k: _gsd_t[_k].get("Type", "None") for _k in ("sub", "ranged", "ammo")}\n'
          '            _gsd_mk, _gsd_rk = _gsd_t["main"].get("Skill Type", "None"), _gsd_t["ranged"].get("Skill Type", "None")\n'
          '            _gsd_e = (_gsd_t["ear1"]["Name"], _gsd_t["ear2"]["Name"])\n'
          '            _gsd_bad = ((_gsd_t["ring1"]==_gsd_t["ring2"] and _gsd_t["ring1"]["Name"]!="Empty") or (_gsd_t["ear1"]==_gsd_t["ear2"] and _gsd_t["ear1"]["Name"]!="Empty")\n'
          '                        or (_gsd_t["main"]==_gsd_t["sub"] and _gsd_t["main"]["Name"]!="Empty")\n'
          '                        or (_gsd_mk in ["Axe", "Club", "Dagger", "Sword", "Katana"] and _gsd_ty["sub"]=="Grip")\n'
          '                        or (_gsd_mk in ["Great Sword", "Great Katana", "Great Axe", "Polearm", "Scythe", "Staff"] and _gsd_ty["sub"] in ["Weapon", "Shield"])\n'
          '                        or (_gsd_mk=="Hand-to-Hand" and _gsd_t["sub"]["Name"]!="Empty")\n'
          '                        or (_gsd_ty["ranged"] in ["Gun", "Bow", "Crossbow"] and _gsd_ty["ammo"] not in [{"Gun": "Bullet", "Bow": "Arrow", "Crossbow": "Bolt"}[_gsd_ty["ranged"]], "None"])\n'
          '                        or (_gsd_ty["ammo"] in ["Bullet", "Arrow", "Bolt"] and _gsd_ty["ranged"]!={"Bullet": "Gun", "Arrow": "Bow", "Bolt": "Crossbow"}[_gsd_ty["ammo"]])\n'
          '                        or (_gsd_ty["ranged"]=="Instrument" and _gsd_ty["ammo"]!="None")\n'
          '                        or (main_job not in ["nin", "dnc", "thf", "blu"] and sub_job not in ["nin", "dnc"] and _gsd_ty["sub"]=="Weapon")\n'
          '                        or ("Balder Earring +1" in _gsd_e and (_gsd_e[0] in jse_ears or _gsd_e[1] in jse_ears))\n'
          '                        or (_gsd_t["body"]["Name"] in ["Cohort Cloak", "Cohort Cloak +1", "Crepuscular Cloak", "Twilight Cloak"] and _gsd_t["head"]["Name"]!="Empty")\n'
          '                        or any(_gsd_t.get(_s, {}).get("Name", "Empty")!="Empty" for _g in _gsd_t.values() for _i, _s in enumerate(("head", "hands", "legs", "feet")) if int(_g.get("GSD blocks", 0)) & (1 << _i))\n'
          '                        or (action_type=="spell cast" and spell_name=="Impact" and _gsd_t["body"]["Name"] not in ["Crepuscular Cloak", "Twilight Cloak"])\n'
          '                        or (action_type=="spell cast" and spell_name=="Ranged Attack" and (_gsd_ty["ranged"] not in ["Gun", "Bow", "Crossbow"] or _gsd_ty["ammo"] not in ["Bullet", "Arrow", "Bolt"]))\n'
          '                        or (action_type=="weapon skill" and ((ws_name in restricted_ws and restricted_ws[ws_name] not in (_gsd_t["main"]["Name"], _gsd_t["ranged"]["Name"]))\n'
          '                            or (ws_name not in ws_dict.get(_gsd_mk, []) and ws_name not in ws_dict.get(_gsd_rk, []))\n'
          '                            or (ws_name in ws_dict.get("Archery", []) and (_gsd_rk!="Archery" or _gsd_ty["ammo"]!="Arrow"))\n'
          '                            or (ws_name in ws_dict.get("Marksmanship", []) and (_gsd_rk!="Marksmanship" or _gsd_ty["ammo"] not in ["Bolt", "Bullet"])))))\n'
          "            # (and only a start that was kept: random gear goes on as in wsdist's own search)\n"
          '            if locals().get("_gsd_keep", True) and not _gsd_bad and _gsd_sp <= pdt_thresh_temp and _gsd_sm <= mdt_thresh_temp and action_type in ("weapon skill", "spell cast", "attack round"):\n'
          '                if action_type == "weapon skill":\n'
          '                    _gsd_out = average_ws(_gsd_s, enemy, ws_name, min_tp, ws_type, input_metric)\n'
          '                elif action_type == "spell cast":\n'
          '                    _gsd_out = cast_spell(_gsd_s, enemy, spell_name, spell_type, input_metric)\n'
          '                else:\n'
          '                    _gsd_out = average_attack_round(_gsd_s, enemy, 0, min_tp, input_metric)\n'
          '                invert = _gsd_out[1][-1]\n'
          '                decimals, nondecimals = (3 if action_type == "attack round" else 1), 8\n'
          '                best_metric, best_output = max(0.0001, _gsd_out[0]**invert), _gsd_out[1]\n'
          '                if (pdt_thresh < 0 or mdt_thresh < 0) and pdt_thresh_temp <= pdt_thresh and mdt_thresh_temp <= mdt_thresh:\n'
          '                    _gsd_bf = [best_metric, None, None, None, None, None]  # (the damage taken asked: the best first swap, next fix)\n'
          "        except Exception:  # (then the round runs as wsdist's own)\n"
          '            pass\n'),
         # the best first swap (#14): in the first pass from a start with the damage taken asked, every swap is tried against the start and
         # only the best one is made, at the end of the pass (locals().get: without the fix above this one changes nothing)
         ('wsdist.py',
          '                            if (metric > best_metric):\n'
          '                                if item1==item2:\n'
          '                                    print(f"[{slot1:<15s}]: [{best_set[slot1][\'Name2\']} ->  {item1[\'Name2\']}   [{best_metric**invert:>{nondecimals}.{decimals}f} -> {metric**invert:>{nondecimals}.{decimals}f}]") if verbose_swaps else None\n'
          '                                    best_set[slot1] = item1\n'
          '                                else:\n'
          '                                    print(f"[{slot1:<6s} & {slot2:<6s}]: [{best_set[slot1][\'Name2\']} & {best_set[slot2][\'Name2\']}] -> [{item1[\'Name2\']} & {item2[\'Name2\']}] [{best_metric**invert:>{nondecimals}.{decimals}f} -> {metric**invert:>{nondecimals}.{decimals}f}]") if verbose_swaps else None\n'
          '                                    best_metric = metric\n'
          '                                    best_set[slot1] = item1\n'
          '                                    best_set[slot2] = item2\n'
          '                                best_metric = metric\n'
          '                                best_output = output\n'
          '    \n'
          '                            elif (item1==item2):\n'
          '                                try:\n'
          '                                    if (best_metric%metric / best_metric < (float(next_best_percent)/100)) and (slot1 not in ["main","sub","ranged","back"]):\n'
          '                                        swaps[slot1].append([item1["Name2"],metric**invert])\n'
          '                                except:\n'
          '                                    # print(f"Error on \\"{item1[\'Name2\']}\\" - Metric = {metric}  - Best Metric = {best_metric}")\n'
          '                                    pass\n'
          '\n'
          '            if best_set==converged_set: # If no improvement is found after one full iteration.\n',
          '                            if metric > best_metric and locals().get("_gsd_bf"):  # (GearSwap Doctor: the first pass only remembers the best swap - math audit #14)\n'
          '                                if metric > _gsd_bf[0]:\n'
          '                                    _gsd_bf[:] = [metric, slot1, item1, slot2, item2, output]\n'
          '                            elif (metric > best_metric):\n'
          '                                if item1==item2:\n'
          '                                    print(f"[{slot1:<15s}]: [{best_set[slot1][\'Name2\']} ->  {item1[\'Name2\']}   [{best_metric**invert:>{nondecimals}.{decimals}f} -> {metric**invert:>{nondecimals}.{decimals}f}]") if verbose_swaps else None\n'
          '                                    best_set[slot1] = item1\n'
          '                                else:\n'
          '                                    print(f"[{slot1:<6s} & {slot2:<6s}]: [{best_set[slot1][\'Name2\']} & {best_set[slot2][\'Name2\']}] -> [{item1[\'Name2\']} & {item2[\'Name2\']}] [{best_metric**invert:>{nondecimals}.{decimals}f} -> {metric**invert:>{nondecimals}.{decimals}f}]") if verbose_swaps else None\n'
          '                                    best_metric = metric\n'
          '                                    best_set[slot1] = item1\n'
          '                                    best_set[slot2] = item2\n'
          '                                best_metric = metric\n'
          '                                best_output = output\n'
          '    \n'
          '                            elif (item1==item2):\n'
          '                                try:\n'
          '                                    if (best_metric%metric / best_metric < (float(next_best_percent)/100)) and (slot1 not in ["main","sub","ranged","back"]):\n'
          '                                        swaps[slot1].append([item1["Name2"],metric**invert])\n'
          '                                except:\n'
          '                                    # print(f"Error on \\"{item1[\'Name2\']}\\" - Metric = {metric}  - Best Metric = {best_metric}")\n'
          '                                    pass\n'
          '\n'
          '            if locals().get("_gsd_bf"):  # (GearSwap Doctor: ...and makes it at the end of the pass)\n'
          '                if _gsd_bf[1] is not None:\n'
          '                    best_metric, _gsd_s1, _gsd_i1, _gsd_s2, _gsd_i2, best_output = _gsd_bf\n'
          '                    best_set[_gsd_s1] = _gsd_i1\n'
          '                    best_set[_gsd_s2] = _gsd_i2\n'
          '                _gsd_bf = []\n'
          '            if best_set==converged_set: # If no improvement is found after one full iteration.\n'),
         # crits and the average pDIF (math audit #4 and #17, 2026-12-20, BG Wiki PDIF and Critical Hit Rate read in full): a crit adds 1 to the
         # attack ratio once and has its own cap, the non-crit cap + 1 (times PDL gear); wsdist also added a second +1 after the cap, capped
         # crits at the non-crit cap and put crit damage on every hit (Chant du Cygne shown about 20 % too high, PDL overrated, Attack
         # underrated). The average of the random pDIF pick is the exact average of the capped pick, not the middle of the range capped (PDL
         # gear was worth nothing until the middle reached the cap). The average pDIF carries its crit part (GsdPdif.crit_part) over to
         # get_avg_phys_damage, which puts crit damage on that part only; ranged: the same averaging, crits x1.25 past the cap (BG)
         ('get_pdif.py',
          'from numba import njit\n',
          'from numba import njit\n'
          '\n'
          '# (GearSwap Doctor - math audit #4 / #17, BG Wiki PDIF: helpers for the average pDIF further down)\n'
          'class GsdPdif(float):\n'
          '    """An average pDIF (a plain number) that also carries its crit part (.crit_part), so get_avg_phys_damage can put crit damage\n'
          '    on the crit hits only."""\n'
          '\n'
          '\n'
          'def _gsd_pdif(normal, crit):\n'
          '    p = GsdPdif(normal + crit)\n'
          '    p.crit_part = crit\n'
          '    return p\n'
          '\n'
          '\n'
          '@njit\n'
          'def _gsd_qlims_melee(wratio):\n'
          "    # BG Wiki PDIF's lower and upper limits of qRatio for a melee hit (the same tables as in get_pdif_melee)\n"
          '    if wratio < 0.5:\n'
          '        upper_qlim = wratio + 0.5\n'
          '    elif wratio < 0.7:\n'
          '        upper_qlim = 1.0\n'
          '    elif wratio < 1.2:\n'
          '        upper_qlim = wratio + 0.3\n'
          '    elif wratio < 1.5:\n'
          '        upper_qlim = 1.25*wratio\n'
          '    else:\n'
          '        upper_qlim = wratio + 0.375\n'
          '    if wratio < 0.38:\n'
          '        lower_qlim = 0.0\n'
          '    elif wratio < 1.25:\n'
          '        lower_qlim = (1176./1024.)*wratio - (448./1024.)\n'
          '    elif wratio < 1.51:\n'
          '        lower_qlim = 1.0\n'
          '    elif wratio < 2.44:\n'
          '        lower_qlim = (1176./1024.)*wratio - (755./1024.)\n'
          '    else:\n'
          '        lower_qlim = wratio - 0.375\n'
          '    return(lower_qlim, upper_qlim)\n'
          '\n'
          '\n'
          '@njit\n'
          'def _gsd_capped_avg(lower_qlim, upper_qlim, pdif_cap):\n'
          '    # The average of a random pick between the limits that is then held between 0 and the cap (math audit #17). wsdist took the\n'
          '    # middle of the range and capped that: PDL gear was worth nothing until the middle reached the cap.\n'
          "    if upper_qlim < lower_qlim: # (a ranged pick past ratio 3: BG's lower limit is above the upper one there)\n"
          '        lower_qlim, upper_qlim = upper_qlim, lower_qlim\n'
          '    if upper_qlim == lower_qlim:\n'
          '        return(min(max(lower_qlim, 0.0), pdif_cap))\n'
          '    lo = max(lower_qlim, 0.0)\n'
          '    hi = min(upper_qlim, pdif_cap)\n'
          '    total = 0.5*(hi*hi - lo*lo) if hi > lo else 0.0\n'
          '    if upper_qlim > pdif_cap:\n'
          '        total += pdif_cap*(upper_qlim - max(lower_qlim, pdif_cap))\n'
          '    return(total/(upper_qlim - lower_qlim))\n'),
         ('get_pdif.py',
          '    qratio = random.uniform(lower_qlim, upper_qlim) # Randomly pick a value between the lower and upper limits.\n',
          '    qratio = random.uniform(lower_qlim, upper_qlim) # Randomly pick a value between the lower and upper limits.\n'
          '    if crit: # (GearSwap Doctor: a crit has its own cap, the non-crit cap + 1, times PDL gear - BG Wiki PDIF, math audit #4)\n'
          '        pdif_cap = (pdif_base_cap+1.0+pdl_trait)*(1+pdl_gear)\n'),
         ('get_pdif.py',
          '    # Add 1.0 to PDIF value if crit.\n'
          '    if crit:\n'
          '        pdif += 1.0\n',
          "    # (GearSwap Doctor: no second +1 for a crit after the cap: a crit's +1 is the one in wratio - BG Wiki PDIF, math audit #4)\n"),
         ('get_pdif.py',
          '    crit_rate = 1.0 if crit_rate > 1.0 else crit_rate # Limit crit rate to 100%\n'
          '    wratio = cratio + 1.0*crit_rate\n'
          '\n'
          '    # qRatio stuff taken from BG\n'
          '    if wratio >= 0.0 and wratio < 0.5:\n'
          '        upper_qlim = wratio + 0.5\n'
          '    elif wratio >= 0.5 and wratio < 0.7:\n'
          '        upper_qlim = 1\n'
          '    elif wratio >= 0.7 and wratio < 1.2:\n'
          '        upper_qlim = wratio + 0.3\n'
          '    elif wratio >= 1.2 and wratio < 1.5:\n'
          '        upper_qlim = 1.25*wratio\n'
          '    elif wratio >= 1.5:\n'
          '        upper_qlim = wratio + 0.375\n'
          '\n'
          '    if wratio >= 0.0 and wratio < 0.38:\n'
          '        lower_qlim = 0\n'
          '    elif wratio >= 0.38 and wratio < 1.25:\n'
          '        lower_qlim = (1176./1024.)*wratio - (448./1024.)\n'
          '    elif wratio >= 1.25 and wratio < 1.51:\n'
          '        lower_qlim = 1\n'
          '    elif wratio >= 1.51 and wratio < 2.44:\n'
          '        lower_qlim = (1176./1024.)*wratio - (755./1024.)\n'
          '    elif wratio >= 2.44:\n'
          '        lower_qlim = wratio - 0.375\n'
          '\n'
          '    qratio = 0.5*(upper_qlim+lower_qlim)\n'
          '\n'
          '    # Limit PDIF to between 0 and cap.\n'
          '    if qratio <= 0:\n'
          '        pdif = 0\n'
          '    elif qratio >= pdif_cap:\n'
          '        pdif = pdif_cap\n'
          '    else:\n'
          '        pdif = qratio\n'
          '\n'
          '    # Add 1.0 to PDIF value if crit.\n'
          '    pdif += 1.0*crit_rate\n'
          '    # Average multiplier to final PDIF value\n'
          '    pdif *= 1.025\n'
          '\n'
          '    return(pdif)\n',
          '    crit_rate = 1.0 if crit_rate > 1.0 else crit_rate # Limit crit rate to 100%\n'
          '    # (GearSwap Doctor, BG Wiki PDIF - math audit #4 / #17: a crit adds 1 to the ratio once, has its own cap (the non-crit cap + 1,\n'
          '    # times PDL gear) and gets no second +1 after it; each average is the exact average of the capped random pick. Hands back the\n'
          '    # non-crit and the crit part (each x 1.025, the average random multiplier), so crit damage goes on the crit part only)\n'
          '    lower_qlim, upper_qlim = _gsd_qlims_melee(cratio)\n'
          '    normal = _gsd_capped_avg(lower_qlim, upper_qlim, pdif_cap)\n'
          '    lower_qlim, upper_qlim = _gsd_qlims_melee(cratio + 1.0)\n'
          '    crit_avg = _gsd_capped_avg(lower_qlim, upper_qlim, (pdif_base_cap+1.0+pdl_trait)*(1+pdl_gear))\n'
          '    return((1-crit_rate)*normal*1.025, crit_rate*crit_avg*1.025)\n'
          '\n'
          '\n'
          '_gsd_avg_pdif_melee = get_avg_pdif_melee # (GearSwap Doctor: the one above, which hands back both parts - math audit #4)\n'
          'def get_avg_pdif_melee(player_attack, wpn_type_skill, pdl_trait, pdl_gear=0, enemy_defense=1300, crit_rate=0):\n'
          '    # The average pDIF of a melee hit, crits included (a number), with its crit part (.crit_part) for get_avg_phys_damage\n'
          '    return(_gsd_pdif(*_gsd_avg_pdif_melee(player_attack, wpn_type_skill, pdl_trait, pdl_gear, enemy_defense, crit_rate)))\n'),
         ('get_pdif.py',
          '    qratio = 0.5*(lower_qlim+upper_qlim)\n'
          '\n'
          '    pdif_cap = (pdif_base_cap+pdl_trait)*(1+pdl_gear)\n'
          '    if qratio <= 0:\n'
          '        pdif = 0\n'
          '    elif qratio >= pdif_cap:\n'
          '        pdif = pdif_cap\n'
          '    else:\n'
          '        pdif = qratio\n'
          '\n'
          "    crit_rate = 1.0 if crit_rate > 1.0 else crit_rate # Limit crit rate to 100% so we don't over-multiply\n"
          '    pdif *= (1+0.25*crit_rate)\n'
          '\n'
          '    return(pdif)\n',
          '    # (GearSwap Doctor, BG Wiki PDIF - math audit #17 / #4: the exact average of the capped random pick; a ranged crit is x1.25,\n'
          '    # past the cap. Hands back the non-crit and the crit part, so crit damage goes on the crit part only)\n'
          '    pdif_cap = (pdif_base_cap+pdl_trait)*(1+pdl_gear)\n'
          '    pdif = _gsd_capped_avg(lower_qlim, upper_qlim, pdif_cap)\n'
          "    crit_rate = 1.0 if crit_rate > 1.0 else crit_rate # Limit crit rate to 100% so we don't over-multiply\n"
          '    return((1-crit_rate)*pdif, crit_rate*1.25*pdif)\n'
          '\n'
          '\n'
          '_gsd_avg_pdif_ranged = get_avg_pdif_ranged # (GearSwap Doctor: the one above, which hands back both parts - math audit #4)\n'
          'def get_avg_pdif_ranged(player_ranged_attack, wpn_type_skill, pdl_trait, pdl_gear, enemy_defense=1300, crit_rate=0):\n'
          '    # The average pDIF of a ranged hit, crits included (a number), with its crit part (.crit_part) for get_avg_phys_damage\n'
          '    return(_gsd_pdif(*_gsd_avg_pdif_ranged(player_ranged_attack, wpn_type_skill, pdl_trait, pdl_gear, enemy_defense, crit_rate)))\n'),
         ('get_phys_damage.py',
          '    phys = int(  ((wpn_dmg + fstr_wpn + wsc)*ftp  * (1+wsd)*(1+ws_bonus)*(1+ws_trait)) + sneak_attack_bonus + trick_attack_bonus + climactic_flourish_bonus + striking_flourish_bonus + ternary_flourish_bonus) * pdif * (1 + min(crit_rate,1.0)*min(crit_dmg,1.0))\n'
          '    return(phys)\n',
          '    phys = int(  ((wpn_dmg + fstr_wpn + wsc)*ftp  * (1+wsd)*(1+ws_bonus)*(1+ws_trait)) + sneak_attack_bonus + trick_attack_bonus + climactic_flourish_bonus + striking_flourish_bonus + ternary_flourish_bonus) * pdif * (1 + min(crit_rate,1.0)*min(crit_dmg,1.0))\n'
          '    return(phys)\n'
          '\n'
          '\n'
          '_gsd_avg_phys_damage = get_avg_phys_damage\n'
          'def get_avg_phys_damage(wpn_dmg, fstr_wpn, wsc, pdif, ftp, crit_rate, crit_dmg, wsd, ws_bonus, ws_trait, sneak_attack_bonus=0, trick_attack_bonus=0, climactic_flourish_bonus=0, striking_flourish_bonus=0, ternary_flourish_bonus=0):\n'
          '    # (GearSwap Doctor - math audit #4: crit damage multiplies the crit hits only. get_avg_pdif_melee / _ranged hand their crit part\n'
          "    # over with the average pDIF; with a plain number (no crit part) wsdist's own sum above is used)\n"
          '    crit_part = getattr(pdif, "crit_part", None)\n'
          '    if crit_part is None:\n'
          '        return(_gsd_avg_phys_damage(wpn_dmg, fstr_wpn, wsc, pdif, ftp, crit_rate, crit_dmg, wsd, ws_bonus, ws_trait, sneak_attack_bonus, trick_attack_bonus, climactic_flourish_bonus, striking_flourish_bonus, ternary_flourish_bonus))\n'
          '    return(_gsd_avg_phys_damage(wpn_dmg, fstr_wpn, wsc, float(pdif) + crit_part*min(crit_dmg, 1.0), ftp, 0.0, crit_dmg, wsd, ws_bonus, ws_trait, sneak_attack_bonus, trick_attack_bonus, climactic_flourish_bonus, striking_flourish_bonus, ternary_flourish_bonus))\n')]

# Conserve TP: a proc saves a random whole 10 to 200 TP (BG Wiki Conserve TP), 105 on average; wsdist's average-damage path counted 95
# (its own simulation draws 10-200). Integration 2026-12-20.
FIXES.append(('actions.py',
              '            tp_return += 95 * min(1,player.stats.get("Conserve TP",0)/100)\n',
              '            tp_return += 105 * min(1,player.stats.get("Conserve TP",0)/100) # (GearSwap Doctor: 10-200 TP averages 105)\n'))

# Magic weapon skills (2026-12-29): wsdist's magic accuracy for them had no combat skill at all, so against a monster with a Magic Evasion a
# Leaden Salute landed at 1/8 every time. LandSandBoat (scripts/globals/weaponskills.lua, combat/basic/magic_hit_rate.lua): the weapon's
# combat skill counts, as a spell's magic skill does; an item level weapon's own skill doesn't (its Magic Accuracy skill does, main hand only).
# The stat compared: the one the weapon skill's damage compares (BG Wiki's pages: MND for Omniscience / Garland of Bliss, AGI for Leaden
# Salute / Trueflight / Wildfire, CHR for Primal Rend), INT for the rest. Not published anywhere for landing: at most +-30.
FIXES.append(('actions.py',
              '        magic_accuracy += dstat_macc \n',
              '        _gsd_st = {"Omniscience": ("MND", "MND"), "Garland of Bliss": ("MND", "MND"), "Leaden Salute": ("AGI", "INT"), "Trueflight": ("AGI", "INT"),\n'
              '                   "Wildfire": ("AGI", "INT"), "Primal Rend": ("CHR", "INT")}.get(ws_name) # (GearSwap Doctor: the stat its damage compares)\n'
              '        if _gsd_st:\n'
              '            dstat_macc = get_dstat_macc(player.stats[_gsd_st[0]], enemy.stats[_gsd_st[1]])\n'
              '        _gsd_sk = str(player.gearset["ranged" if ws_type == "ranged" else "main"].get("Skill Type", "None")) + " Skill"\n'
              '        magic_accuracy += player.stats.get(_gsd_sk, 0) # (GearSwap Doctor: the combat skill, without an item level gun\'s own)\n'
              '        if ws_type == "ranged":\n'
              '            magic_accuracy -= player.gearset["ranged"].get(_gsd_sk, 0) + player.gearset["ammo"].get(_gsd_sk, 0)\n'
              '        magic_accuracy += dstat_macc \n'))
# ... and they never miss (BG Wiki Elemental Weapon Skill), so their TP comes back whole; a ranged one's from the gun, not the main hand
FIXES.append(('actions.py',
              '            tp_return = get_tp(magic_hit_rate, mdelay, stp)\n',
              '            tp_return = get_tp(1.0, magic_delay, stp) # (GearSwap Doctor: never misses; the weapon used)\n'))
# Ninjutsu: INT against the monster's INT counts for landing too - nuking.py's own notes say so, the ninjutsu part never added it
FIXES.append(('actions.py',
              '        magic_accuracy += player.stats.get("Ninjutsu Magic Accuracy",0) + player.stats.get("Ninjutsu Skill",0)\n',
              '        magic_accuracy += player.stats.get("Ninjutsu Magic Accuracy",0) + player.stats.get("Ninjutsu Skill",0) \\\n'
              '            + get_dstat_macc(player.stats["INT"], enemy.stats["INT"]) # (GearSwap Doctor)\n'))
# Scholar (BG Wiki Ebullience, Helix, Dark Arts, read 2026-12-29). Ebullience's +40 magic damage (job points) went to a stat called "Magic damage",
# which nothing reads. A helix gets +16 damage from Dark Arts, and its merits are +10 % of its damage, not Magic Atk. Bonus +10.
FIXES.append(('create_player.py',
              '                self.stats["Magic damage"] = self.stats.get("Magic Damage",0) + 40 # We deal with the damage bonus from Ebullience',
              '                self.stats["Magic Damage"] = self.stats.get("Magic Damage",0) + 40 # We deal with the damage bonus from Ebullience'))
FIXES.append(('actions.py',
              '                magic_attack += player.stats.get("Helix Magic Attack",0)\n',
              '                gsd_helix = 1 + player.stats.get("Helix Magic Attack",0)/100 # (GearSwap Doctor: BG Wiki Helix, the merits are % damage)\n'))
FIXES.append(('actions.py',
              '            base_damage = int(v + magic_damage_stat + (dINT-window)*m) # Black Magic uses (dINT-window)*m.',
              '            if tier=="helix":\n'
              '                v += 16*(player.main_job=="sch") # (GearSwap Doctor: Dark Arts, BG Wiki)\n'
              '            base_damage = int(v + magic_damage_stat + (dINT-window)*m) # Black Magic uses (dINT-window)*m.'))
FIXES.append(('actions.py',
              '        # print("base",damage)\n        damage = int(damage * element_magic_attack_bonus)\n        # print("orph",damage)\n        damage = int(damage * affinity)\n        # print("affinity",damage)\n        damage = int(damage * resist_state)\n        # print("res1",damage)\n        damage = int(damage * resist_rank_resist_state)\n',
              '        # print("base",damage)\n        if tier=="helix":\n            damage = int(damage * gsd_helix)\n        damage = int(damage * element_magic_attack_bonus)\n        # print("orph",damage)\n        damage = int(damage * affinity)\n        # print("affinity",damage)\n        damage = int(damage * resist_state)\n        # print("res1",damage)\n        damage = int(damage * resist_rank_resist_state)\n'))
# Impact's damage (BG Wiki Impact, 2026-12-29: base value 939, multiplier 2.335): wsdist had 1 as a stand-in
FIXES.append(('actions.py',
              '            m, v, window = 0, 0, 0\n            base_damage = 1\n',
              '            m, v, window = 2.335, 939, 0 # (GearSwap Doctor: BG Wiki Impact)\n            base_damage = int(v + magic_damage_stat + dINT*m)\n'))
# Damage types (BG Wiki Damage Type): a Colibri takes 25 % more from daggers and polearms, a Wivre 12.5 % less from swords and axes. The monster's
# own list (gsd_enemies.weapon_types, in enemy.stats['Weapon Types']) multiplies each hand's pDIF by that hand's weapon.
FIXES.append(('actions.py',
              'from blu_spells import blu_spell_data\n',
              'from blu_spells import blu_spell_data\n'
              'import threading as _gsd_threading\n'
              '_gsd_now = _gsd_threading.local()\n\n'
              'def _gsd_types(enemy): # (GearSwap Doctor: what this monster takes from each kind of weapon)\n'
              '    _gsd_now.types = enemy.stats.get("Weapon Types") or {}\n\n'
              'def _gsd_typed(f):\n'
              '    def g(attack, weapon, *a):\n'
              '        out, m = f(attack, weapon, *a), getattr(_gsd_now, "types", {}).get(weapon, 1.0)\n'
              '        if m == 1.0:\n'
              '            return out\n'
              '        if isinstance(out, tuple):\n'
              '            return (out[0]*m,) + tuple(out[1:])\n'
              '        p = type(out)(out*m)\n'
              '        if hasattr(out, "crit_part"): # (its crit share goes with it)\n'
              '            p.crit_part = out.crit_part*m\n'
              '        return p\n'
              '    return g\n\n'
              'get_avg_pdif_melee, get_avg_pdif_ranged = _gsd_typed(get_avg_pdif_melee), _gsd_typed(get_avg_pdif_ranged)\n'
              'get_pdif_melee, get_pdif_ranged = _gsd_typed(get_pdif_melee), _gsd_typed(get_pdif_ranged)\n'))
FIXES.append(('actions.py',
              '    enemy_defense = max(1, enemy.stats["Defense"])\n    enemy_evasion = max(1, enemy.stats["Evasion"])\n',
              '    _gsd_types(enemy) # (GearSwap Doctor)\n'
              '    enemy_defense = max(1, enemy.stats["Defense"])\n    enemy_evasion = max(1, enemy.stats["Evasion"])\n'))
FIXES.append(('actions.py',
              '        enemy_evasion = max(1, enemy.stats.get("Evasion", 1))\n',
              '        _gsd_types(enemy) # (GearSwap Doctor)\n        enemy_evasion = max(1, enemy.stats.get("Evasion", 1))\n'))
FIXES.append(('actions.py',
              '    enemy_evasion = enemy.stats["Evasion"]\n',
              '    _gsd_types(enemy) # (GearSwap Doctor: weapon skills)\n    enemy_evasion = enemy.stats["Evasion"]\n'))


HELPERS = ('_gsd_pdif', '_gsd_qlims_melee', '_gsd_capped_avg', '_gsd_types')  # (defined by the first get_pdif.py fix for #4 / #17)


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
        # (a fix that calls one of the Doctor's helpers goes in only once the helpers are there: if a new wsdist moves the helpers'
        # anchor line, wsdist's own maths stays instead of a crash - math audit #4)
        if any(h + '(' in new and 'def ' + h + '(' not in new and 'def ' + h + '(' not in text for h in HELPERS):
            continue
        text = text.replace(old, new)
        open(p, 'w', encoding='utf-8', newline=chr(13) + chr(10) if crlf else chr(10)).write(text)
        if name not in done:  # (each file once, however many of its fixes went in)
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
