-- Geomancer (GSD-Include). Sets this uses, besides the usual ones (BG Wiki Category:Geomancy, FFXIAH Bubble Trouble):
--   sets.precast.FC.Geomancy                    casting geomancy (the handbell stays in)
--   sets.midcast.Geomancy                       Geo- spells: Geomancy + Handbell skill to 900, Geomancy + (Idris, Bagua Charm)
--   sets.midcast.Geomancy.Indi                  Indi- spells: the same skill plus Indi duration
--   sets.midcast.Geomancy.DW / .Indi.DW         the same while fighting with your weapons locked (no main / sub in them)
--   sets.buff.Entrust (.DW)                     an Indi- spell under Entrust (skill and duration; Geomancy + does nothing for it)
--   sets.buff['Blaze of Glory']                 a Geo- spell under Blaze of Glory
--   sets.idle.Pet                               a luopan out: its damage taken and Pet: Regen (your damage taken too)
-- A set with a handbell in it always gets an empty ammo slot (the two can't be worn together); gsd_settings.keep_handbell = true keeps
-- the bell in all the time, luopan or not, through other spells and weapon skills too (their ammo would take it off).
--   sets.midcast['Elemental Magic'].HighTierNuke / .LowTierNuke   (as Selindrile names them)
-- Every Geo- / Indi- cast wears a handbell (its Geomancy + and Handbell skill make the bubble stronger): the one the set names when
-- you have it, else the best one you have (Dunna, Nepote Bell, Filiae Bell, Eminent Bell, Matre Bell); the ammo slot is emptied for it.
-- Indi- countdown: a finished Indi- spell shows a Timers countdown (the old one goes); an Entrusted one gets its own, with the
-- target's name. gsd_settings.indi_duration = <seconds> when your gear makes it last longer than 180; gsd_settings.timers = false: none.
gsd.job = {
    buffs = {'Entrust', 'Bolster', 'Blaze of Glory', 'Ecliptic Attrition', 'Theurgic Focus', 'Collimated Fervor'},
    modes = {CastingMode = {'Normal', 'Resistant'}, IdleMode = {'Normal', 'DT', 'Refresh'}},
}

local LOW_TIER = {Stone = true, Water = true, Aero = true, Fire = true, Blizzard = true, Thunder = true}

function gsd.job.spell_map(spell, map)
    if spell.skill == 'Geomancy' then
        if spell.english:find('^Indi%-') then return 'Indi' end
        if spell.english:find('^Geo%-') then return 'Geo' end
    elseif spell.skill == 'Elemental Magic' then
        local base, tier = spell.english:match('^(%a+) ?([IVX]*)$')
        if base and LOW_TIER[base] and (tier == '' or tier == 'I' or tier == 'II') then return 'LowTierNuke' end
        if base and (LOW_TIER[base] or base:find('ga$') or base:find('ja$') or base:find('ra$')) then return 'HighTierNuke' end
    end
    return map
end

local BELLS = {'Dunna', 'Nepote Bell', 'Filiae Bell', 'Eminent Bell', 'Matre Bell'}
local BAGS = {'inventory', 'wardrobe', 'wardrobe2', 'wardrobe3', 'wardrobe4', 'wardrobe5', 'wardrobe6', 'wardrobe7', 'wardrobe8'}

local function owned(name)
    local seen = false
    for _, b in ipairs(BAGS) do
        local bag = type(player) == 'table' and player[b]
        if type(bag) == 'table' then
            seen = true
            if bag[name] then return true end
        end
    end
    return not seen                                    -- (GearSwap hasn't read your bags: trust the set)
end
local function is_bell(name)
    if type(name) ~= 'string' then return false end
    for _, b in ipairs(BELLS) do if b:lower() == name:lower() then return true end end
    return false
end

-- the handbell for this cast: the set's own when you have it, else your best one; nil when you have none
function gsd.job.handbell(set)
    local want = type(set) == 'table' and (set.range or set.ranged)
    local name = type(want) == 'table' and want.name or want
    if is_bell(name) and owned(name) then return name end   -- (by name only: augment text in the set could stop GearSwap matching it)
    for _, b in ipairs(BELLS) do if owned(b) then return b end end
    return nil
end

local function wear_bell(set)
    local bell = gsd.job.handbell(set)
    if bell then equip({range = bell, ammo = empty or 'empty'}) end   -- (ammo and a handbell can't both be worn)
end

-- Every idle / fighting set that puts a handbell in the range slot also empties the ammo slot (2026-12-24, his report: "geo still seems
-- to not equip handbell ... it keeps trying to do staunch tathlum"). A set like sets.idle.Pet names the bell but no ammo, so the
-- Staunch Tathlum from the plain idle set stayed in, and the game can't wear both: the bell was refused.
-- gsd_settings.keep_handbell = true: the handbell stays in even with no luopan out (your best one; the ammo stays empty).
function gsd.job.last(s)
    local r = type(s) == 'table' and (s.range or s.ranged)
    local name = type(r) == 'table' and r.name or r
    if not is_bell(name) and (gsd.settings or {}).keep_handbell then
        local bell = gsd.job.handbell(nil)
        if bell then s = set_combine(s, {range = bell}) name = bell end
    end
    if is_bell(name) and s.ammo ~= (empty or 'empty') then
        s = set_combine(s, {ammo = empty or 'empty'})
    end
    return s
end

local function keep_bell() return (gsd.settings or {}).keep_handbell and true or false end

-- GearSwap Doctor's features (gsd-features.lua) dress you after the library: its heal sets / TH / defense swaps can carry ammo. Afterwards
-- the bell goes back in for a Geo- / Indi- cast, with a luopan out while idle, and always with keep_handbell.
function gsd.job.after_features(spell)
    if spell then
        if spell.skill == 'Geomancy' or keep_bell() then wear_bell(nil) end
    elseif keep_bell() or (pet and pet.isvalid) then
        wear_bell(nil)
    end
end

function gsd.job.post_precast(spell, map, ev)
    if spell.skill ~= 'Geomancy' then
        if keep_bell() then wear_bell(nil) end       -- (keep_handbell: other casts keep it too - their ammo would take it off)
        return
    end
    local fc = sets.precast and sets.precast.FC
    wear_bell(type(fc) == 'table' and fc.Geomancy)
end

local function locked()
    return state.Weapons and state.Weapons.value ~= 'None'
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.skill ~= 'Geomancy' then
        if keep_bell() then wear_bell(nil) end
        return
    end
    local g = sets.midcast.Geomancy
    if type(g) ~= 'table' then wear_bell(nil) return end
    if map == 'Indi' then
        local s = g.Indi
        if s and locked() and s.DW then s = s.DW end
        if s then equip(s) end
        if gsd.buff('Entrust') and sets.buff.Entrust then
            equip(locked() and sets.buff.Entrust.DW or sets.buff.Entrust)
        end
    else
        if locked() and g.DW then equip(g.DW) end
        if gsd.buff('Blaze of Glory') and sets.buff['Blaze of Glory'] then equip(sets.buff['Blaze of Glory']) end
    end
    local s = map == 'Indi' and type(g.Indi) == 'table' and g.Indi or g
    if locked() and type(s.DW) == 'table' then s = s.DW end
    wear_bell(s)
end

------------------------------------------------------------------------------------------------ Indi- countdown
local indi_now, indi_at = nil, 0                       -- (the countdown on screen for your own Indi-, and when it was cast)

function gsd.job.aftercast(spell, map, ev)
    if spell.interrupted or not (spell.english or ''):find('^Indi%-') then return end
    local secs = tonumber((gsd.settings or {}).indi_duration) or 180
    local t = spell.target
    local me = not t or t.type == 'SELF' or (player and t.name == player.name)
    if me then
        if indi_now then gsd.timer_del(indi_now) end   -- (a new Indi- replaces the old one)
        indi_now, indi_at = spell.english, os.clock()
        gsd.timer(indi_now, secs)
    else
        local name = ('%s (%s)'):format(spell.english, t.name or '?')   -- (Entrust: on a party member, yours keeps going)
        gsd.timer_del(name)
        gsd.timer(name, secs)
    end
end

-- your Indi- wore off (Colure Active gone): its countdown goes too. (Not right after a new cast: the old bubble's end can arrive late.)
function gsd.job.buff_change(buff, gain)
    if gain or (buff or ''):lower() ~= 'colure active' or not indi_now then return end
    if os.clock() - indi_at < 3 then return end
    gsd.timer_del(indi_now)
    indi_now = nil
end
