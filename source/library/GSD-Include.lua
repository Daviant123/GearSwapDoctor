--[[
GSD-Include: GearSwap Doctor's GearSwap library (GSD_LIBRARY_PROMPT.md, step 1, 2026-11-29).

A job file is short - its sets and a few settings:

    function get_sets()
        include('GSD-Include.lua')
    end
    gsd_settings = { modes = { OffenseMode = {'Normal', 'Acc'} }, macro = {book = 1, page = 1} }   -- (optional)
    function init_gear_sets()
        sets.idle = { ... }
        ...
    end

The library does the rest: which set goes on for every action, modes and keys, the job's own rules (gsd\jobs\<job>.lua), the shared
rules (dual wield tier from your haste, obi, magic burst, Treasure Hunter, Doom, sleep, low MP refresh, Utsusemi, buffs that block the
new one cancelled first, presses that can't go off stopped before any swap, gear for spells cast on you, Reive necks, Curing Waltz tier, Fast Recast under spells, a Weak idle set, Weakness / Aftermath countdowns; each has an off
switch in gsd_settings, listed by //gs c help), and, if the file has
a gsd_features table, GearSwap Doctor's features on top. Your own extra rules can go in <Name>_<JOB>_rules.lua (optional): user_precast,
user_midcast, user_aftercast, user_idle(set), user_melee(set), user_buff_change, user_command(args).

Written for GearSwap Doctor; set names follow the usual GearSwap style (Mote's order), so other tools and players read them too.
Updated by GearSwap Doctor: don't edit it - your files are the job file and the _rules file.
]]

GSD_VERSION = 18

if type(gsd) == 'table' and gsd.install and gsd.cfg then gsd_feat, gsd = gsd, nil end   -- (the Doctor's features file was read first: it keeps its own table)
gsd = gsd or {}
gsd.version = GSD_VERSION

include('gsd/core.lua')
include('gsd/sets.lua')
include('gsd/rules.lua')
include('gsd/ready.lua')
include('gsd/received.lua')
include('gsd/commands.lua')
include('gsd/content.lua')
include('gsd/hud.lua')
include('gsd/extras.lua')
include('gsd/auto.lua')
include('gsd/selfcare.lua')
include('gsd/qol.lua')
include('gsd/verify.lua')
include('gsd/preview.lua')
include('gsd/standin.lua')
include('gsd/stock.lua')
include('gsd/watch.lua')
include('gsd/engagecheck.lua')
include('gsd/recasts.lua')
include('gsd/loadout.lua')
include('gsd/saved.lua')
include('gsd/alerts.lua')
include('gsd/hits.lua')
include('gsd/report.lua')
include('gsd/resists.lua')
include('gsd/party.lua')

gsd.start()
