-- GSD-Include sets: which set goes on for each action, and GearSwap's event hooks.
--
-- Order a set is looked for (the usual GearSwap naming, so other tools read it too):
--   precast:  sets.precast.FC (spells) / .JA / .WS / .RA / .<ability type> (Waltz, Step, CorsairRoll ...), then by the action's own name,
--             its kind (gsd.spell_map: Cure, Curaga, Utsusemi, Minuet ...), its skill, its type; then the mode (CastingMode,
--             WeaponskillMode, RangedMode).
--   midcast:  sets.midcast (.RA for shots), then the same names, then CastingMode / RangedMode.
--   idle:     sets.idle [.Town] [.<IdleMode>] [.Pet [.Engaged]]  then defense, kiting, the job's and your own changes.
--   engaged:  sets.engaged [.DW] [.<Weapons>] [.<OffenseMode>] [.<HybridMode>] [.<haste tier>]  then the same.
-- A set that isn't there is skipped: the one above it is used.

gsd.trail = {}                     -- (the names of the last set picked: //gs c show)
gsd.now_set = ''                   -- (the set worn now, as a name: the box shows it on top, his ask 2026-12-02)

-- the trail as the set's name: sets.engaged.Acc (defense PDT), sets.precast.WS["Savage Blade"]
function gsd.trail_name()
    local out = ''
    for i, k in ipairs(gsd.trail) do
        k = tostring(k)
        if i == 1 then out = k
        elseif k:sub(1, 1) == '(' then out = out .. ' ' .. k
        elseif k:match('^[%a_][%w_]*$') then out = out .. '.' .. k
        else out = out .. '["' .. k .. '"]' end
    end
    return out
end

local function worn()
    gsd.now_set = gsd.trail_name()
    if gsd.hud_update then gsd.call(gsd.hud_update) end
end
gsd.worn = worn                      -- (for a job file that equips a set itself: jobs/smn.lua)

local function step(s, key)
    if key ~= nil and type(s) == 'table' and type(s[key]) == 'table' then
        gsd.trail[#gsd.trail + 1] = tostring(key)
        return s[key], true
    end
    return s, false
end

-- the action's own name, then its kind; then its skill / type and those again under it
local function named(s, spell, map)
    local s2, ok = step(s, spell.english)
    if ok then return s2 end
    s2, ok = step(s, map)
    if ok then return s2 end
    local base
    base, ok = step(s, spell.skill)
    if not ok then base, ok = step(s, spell.type) end
    if not ok then return s end
    s2, ok = step(base, spell.english)
    if ok then return s2 end
    s2 = step(base, map)
    return s2
end

local ABILITY_CAT = {JobAbility = 'JA', WeaponSkill = 'WS'}

function gsd.precast_set(spell, map)
    gsd.trail = {'sets', 'precast'}
    local p = sets.precast or {}
    local s
    if spell.action_type == 'Magic' then
        s = step(p, 'FC')
    elseif spell.action_type == 'Ranged Attack' then
        s = step(p, 'RA')
    elseif spell.action_type == 'Item' then
        local ok
        s, ok = step(p, 'Item')
        if not ok then return {} end
    else
        local cat = ABILITY_CAT[spell.type]
        local ok
        if cat then s, ok = step(p, cat)
        else
            s, ok = step(p, spell.type)            -- (Waltz, Step, Samba, CorsairRoll, CorsairShot, BloodPactRage, Rune, Ward ...)
            if not ok then s, ok = step(p, 'JA') end
        end
        if not ok then return {} end
    end
    s = named(s, spell, map)
    if spell.action_type == 'Magic' then s = step(s, state.CastingMode.value)
    elseif spell.type == 'WeaponSkill' then s = step(s, state.WeaponskillMode.value)
    elseif spell.action_type == 'Ranged Attack' then s = step(s, state.RangedMode.value) end
    return s
end

function gsd.midcast_set(spell, map)
    gsd.trail = {'sets', 'midcast'}
    local s = sets.midcast or {}
    if spell.action_type == 'Ranged Attack' then s = step(s, 'RA')
    elseif spell.action_type == 'Item' then
        local ok
        s, ok = step(s, 'Item')
        if not ok then return nil end
    end
    s = named(s, spell, map)
    if s == sets.midcast then return nil end       -- (nothing for it: what precast put on stays)
    if spell.action_type == 'Magic' then s = step(s, state.CastingMode.value)
    elseif spell.action_type == 'Ranged Attack' then s = step(s, state.RangedMode.value) end
    return s
end

function gsd.pet_midcast_set(spell, map)
    gsd.trail = {'sets', 'midcast', 'Pet'}
    local s = sets.midcast and sets.midcast.Pet
    if type(s) ~= 'table' then return nil end
    local s2 = named(s, spell, map)
    if s2 == s then return nil end
    return s2
end

local function defense(s)
    local d = state.DefenseMode.value
    if d == 'Physical' and sets.defense[state.PhysicalDefenseMode.value] then
        gsd.trail[#gsd.trail + 1] = '(defense ' .. state.PhysicalDefenseMode.value .. ')'
        return set_combine(s, sets.defense[state.PhysicalDefenseMode.value])
    elseif d == 'Magical' and sets.defense[state.MagicalDefenseMode.value] then
        gsd.trail[#gsd.trail + 1] = '(defense ' .. state.MagicalDefenseMode.value .. ')'
        return set_combine(s, sets.defense[state.MagicalDefenseMode.value])
    end
    return s
end

local function kiting(s, idle)
    if (state.Kiting.value or idle and gsd.moving and state.Kiting.auto ~= false) and sets.Kiting then
        gsd.trail[#gsd.trail + 1] = '(kiting)'
        return set_combine(s, sets.Kiting)
    end
    return s
end

function gsd.idle_set()
    gsd.trail = {'sets', 'idle'}
    local s = sets.idle or {}
    if gsd.in_town() then s = step(s, 'Town') end
    s = step(s, state.IdleMode.value)
    if pet and pet.isvalid then
        local p, ok = step(s, 'Pet')
        if ok then
            s = p
            if pet.status == 'Engaged' then s = step(s, 'Engaged') end
        end
    end
    for _, g in ipairs(gsd.idle_groups or {}) do s = step(s, g) end
    s = gsd.content_step(s)                         -- (sets.idle.Sortie ... in that content: content.lua)
    s = defense(s)
    s = kiting(s, true)                             -- (running while idle: extras.lua)
    s = gsd.shared_idle(s)
    s = gsd.call(gsd.job.idle, s) or s
    if type(user_idle) == 'function' then s = gsd.call(user_idle, s) or s end
    return gsd.shared_last(s)
end

function gsd.melee_set()
    gsd.trail = {'sets', 'engaged'}
    local s = sets.engaged or {}
    if gsd.dual_wield then s = step(s, 'DW') end
    if state.Weapons and state.Weapons.value ~= 'None' then s = step(s, state.Weapons.value) end
    s = step(s, state.OffenseMode.value)
    s = step(s, state.HybridMode.value)
    if gsd.haste_tier then s = step(s, gsd.haste_tier) end
    if pet and pet.isvalid then s = step(s, 'Pet') end
    s = gsd.content_step(s)
    s = defense(s)
    s = kiting(s)
    s = gsd.shared_melee(s)
    s = gsd.call(gsd.job.melee, s) or s
    if type(user_melee) == 'function' then s = gsd.call(user_melee, s) or s end
    return gsd.shared_last(s)
end

function gsd.resting_set()
    gsd.trail = {'sets', 'resting'}
    return (step(sets.resting or {}, state.RestingMode.value))   -- (one value: step also returns a flag, equip() errors on it)
end

function gsd.status_set()
    local st = player and player.status
    if st == 'Engaged' then return gsd.melee_set() end
    if st == 'Resting' then return gsd.resting_set() end
    return gsd.idle_set()
end

function gsd.equip_status()
    if midaction and midaction() then return end   -- (never in the middle of an action: aftercast does it)
    equip(gsd.status_set())
    worn()
end

------------------------------------------------------------------------------------------------ GearSwap's hooks
local function run(hook, spell, map, ev)
    gsd.call(gsd.job[hook], spell, map, ev)
    local u = _G and _G['user_' .. hook] or nil
    if type(u) == 'function' then gsd.call(u, spell, map, ev) end
end

function precast(spell)
    gsd.call(gsd.care_seen, spell)
    local map = gsd.spell_map(spell)
    local ev = {cancel = false, handled = false}
    gsd.shared_precast(spell, map, ev)
    if not ev.cancel then run('precast', spell, map, ev) end
    if ev.cancel then cancel_spell() return end
    if not ev.handled then equip(gsd.precast_set(spell, map)) worn() end
    run('post_precast', spell, map, ev)
    gsd.shared_post_precast(spell, map)
end

function midcast(spell)
    local map = gsd.spell_map(spell)
    local ev = {cancel = false, handled = false}
    run('midcast', spell, map, ev)
    if not ev.handled then
        local s = gsd.midcast_set(spell, map)
        if s then equip(s) worn() end
    end
    run('post_midcast', spell, map, ev)
    gsd.shared_post_midcast(spell, map)
end

function aftercast(spell)
    local map = gsd.spell_map(spell)
    local ev = {cancel = false, handled = false}
    run('aftercast', spell, map, ev)
    if not ev.handled and not (pet_midaction and pet_midaction()) then equip(gsd.status_set()) worn() end
end

function pet_midcast(spell)
    local map = gsd.spell_map(spell)
    local ev = {cancel = false, handled = false}
    run('pet_midcast', spell, map, ev)
    if not ev.handled then
        local s = gsd.pet_midcast_set(spell, map)
        if s then equip(s) worn() end
    end
end

function pet_aftercast(spell)
    equip(gsd.status_set())
    worn()
end

function status_change(new, old)
    gsd.update_haste()
    gsd.call(gsd.job.status_change, new, old)
    gsd.equip_status()
end

function pet_change(p, gain)
    gsd.call(gsd.job.pet_change, p, gain)
    gsd.equip_status()
end

function pet_status_change(new, old)
    gsd.equip_status()
end

function buff_change(buff, gain)
    if state.Buff[buff] ~= nil then state.Buff[buff] = gain end
    gsd.shared_buff_change(buff, gain)
    gsd.call(gsd.extras_buff_change, buff, gain)
    gsd.call(gsd.job.buff_change, buff, gain)
    if type(user_buff_change) == 'function' then gsd.call(user_buff_change, buff, gain) end
end

function sub_job_change(new, old)
    gsd.update_haste()
    gsd.equip_status()
end

function file_unload()
    gsd.unbind_keys()
    gsd.call(gsd.hud_stop)
    gsd.call(gsd.job.unload)
    if type(user_unload) == 'function' then gsd.call(user_unload) end
end
