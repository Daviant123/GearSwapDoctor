-- GSD-Include sets: which set goes on for each action, and GearSwap's event hooks.
--
-- Order a set is looked for (the usual GearSwap naming, so other tools read it too):
--   precast:  sets.precast.FC (spells) / .JA / .WS / .RA / .<ability type> (Waltz, Step, CorsairRoll ...), then by the action's own name,
--             its kind (gsd.spell_map: Cure, Curaga, Utsusemi, Minuet ...), its skill, its type; then the mode (CastingMode,
--             WeaponskillMode, RangedMode).
--   midcast:  sets.midcast (.RA for shots), then the same names, then CastingMode / RangedMode.
--   idle:     sets.idle [.Weak (weakened) or .Town] [.<IdleMode>] [.Pet [.Engaged]]  then defense, kiting, the job's and your own changes.
--   engaged:  sets.engaged [.DW] [.<weapon>] [.<OffenseMode>] [.<HybridMode>] [.<haste tier>]  then the same.
--     <weapon>: the Weapons mode's name; else the weapon in your hand (sets.engaged.Liberator, sets.engaged["Agwu's Claymore"]), else its kind
--     (sets.engaged.Scythe, .GreatSword ...). A weapon's sets with no set for the mode you picked (Acc, DT ...) step aside for the plain
--     one that has it, so a damage taken mode never loses its set. gsd_settings.weapon_sets = false: only the Weapons mode counts.
-- A set that isn't there is skipped: the one above it is used.
--   Spells: sets.midcast.FastRecast (when you have one) goes on under the midcast set, so a slot that set leaves empty gets your recast
--     gear, not the precast fast cast piece (Mote's way; gsd_settings.fast_recast_base = false: not).
--   Weakened (after a raise): sets.idle.Weak (gsd_settings.weak_idle = false: not).
--   GearSwap's "Unknown Interrupt" aftercast is a false one: it changes nothing (gsd_settings.interrupt_filter = false: it re-dresses).
--   A press that can't go off changes no gear (ready.lua: gsd_settings.press_guard = false: off).
--   Spells others cast on you, and Reives: received.lua.
--   Changing your sub job: the job's and your sub_job_change(new, old) run, the macro book for that sub (gsd_settings.macro.by_sub), the
--     weapons lock is checked again and the keys bound again (gsd_settings.subjob_refresh = false: only the hooks).
--   //gs c stop precast | midcast | pet_midcast: gear stays as it is after that step, to look at it (//gs c stop off: back to normal).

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
    if gsd.fire then gsd.fire('worn') end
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
    if ok then return s2, base end
    s2, ok = step(base, map)
    return s2, ok and base or nil
end

-- the casting mode's set under it; when a spell's own / kind set has none (HighTierNuke with no .Proc), the one under its skill
-- (sets.midcast['Elemental Magic'].Proc): Proc / Occult Acumen / Resistant then work for every spell of that skill
local function mode_step(s, base, mode)
    local s2, ok = step(s, mode)
    if ok or not base or mode == 'Normal' then return s2 end
    local b2, ok2 = step(base, mode)           -- (the trail shows '... HighTierNuke Proc': the Proc set came from the skill)
    if ok2 then return b2 end
    return s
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
    local base
    s, base = named(s, spell, map)
    if spell.action_type == 'Magic' then
        s = mode_step(s, base, state.CastingMode.value)
        local fc = p.FC
        local g = type(fc) == 'table' and fc.Grimoire
        if type(g) == 'table' and (s == fc or s == fc[state.CastingMode.value]) and (gsd.settings or {}).grimoire ~= false
            and (spell.type == 'WhiteMagic' and (gsd.buff('Light Arts') or gsd.buff('Addendum: White'))
                 or spell.type == 'BlackMagic' and (gsd.buff('Dark Arts') or gsd.buff('Addendum: Black'))) then
            s = g                                   -- (Scholar: white magic under Light Arts, black under Dark Arts: sets.precast.FC.Grimoire)
            gsd.trail = {'sets', 'precast', 'FC', 'Grimoire'}
        end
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
    if (map == 'Aspir' or spell.english == 'Aspir') and type(s) == 'table' and not s.Aspir and not s[spell.english] and s.Drain then map = 'Drain' end   -- (Aspir: the Drain set, as most files link them)
    local base
    s, base = named(s, spell, map)
    if s == sets.midcast then return nil end       -- (nothing for it: what precast put on stays)
    if spell.action_type == 'Magic' then s = mode_step(s, base, state.CastingMode.value)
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
    local weak = (gsd.settings or {}).weak_idle ~= false and gsd.buff('Weakness')
    local ok = false
    if weak then s, ok = step(s, 'Weak') end            -- (weakened: your refresh / regen / DT set, as Mote's idle scope)
    if not ok and gsd.in_town() then s = step(s, 'Town') end
    s = step(s, state.IdleMode.value)
    if pet and pet.isvalid then
        local p, ok = step(s, 'Pet')
        if not ok then p, ok = step(s, 'Avatar') end    -- (a Summoner's avatar: sets.idle.Avatar / sets.idle.PDT.Avatar, by the idle mode)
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

-- The weapon's own fighting sets (his report 2026-12-26: his DRK file has sets for each weapon and only the Weapons mode ever picked one)
local KINDS = {[1] = 'HandToHand', [2] = 'Dagger', [3] = 'Sword', [4] = 'GreatSword', [5] = 'Axe', [6] = 'GreatAxe', [7] = 'Scythe', [8] = 'Polearm',
               [9] = 'Katana', [10] = 'GreatKatana', [11] = 'Club', [12] = 'Staff'}
local kind_cache = {}
local function weapon_kind(name)
    if kind_cache[name] == nil then
        kind_cache[name] = false
        local items = gearswap and gearswap.res and gearswap.res.items
        if type(items) == 'table' then
            for _, it in pairs(items) do
                if it.en == name or it.enl == name then kind_cache[name] = KINDS[it.skill or 0] or false break end
            end
        end
    end
    return kind_cache[name] or nil
end

local function has_gear(s)
    for _, v in pairs(s) do
        if type(v) == 'string' or type(v) == 'table' and type(v.name) == 'string' then return true end
    end
    return false
end

-- the weapon's set for the modes picked now has gear, and has every mode the plain sets have
local function weapon_fits(plain, own)
    for _, mode in ipairs({'OffenseMode', 'HybridMode'}) do
        local v = state[mode] and state[mode].value
        local p, o = v and plain[v], v and own[v]
        if type(p) == 'table' and type(o) ~= 'table' then return false end
        plain = type(p) == 'table' and p or plain
        own = type(o) == 'table' and o or own
    end
    return has_gear(own)
end

local function weapon_step(s)
    if state.Weapons and state.Weapons.value ~= 'None' then
        local s2, ok = step(s, state.Weapons.value)
        if ok then return s2 end
    end
    if (gsd.settings or {}).weapon_sets == false or type(s) ~= 'table' then return s end
    local main = s.main or player and player.equipment and player.equipment.main     -- (a set that names its weapon puts that one on)
    if type(main) == 'table' then main = main.name end
    if type(main) ~= 'string' or main == '' or main == 'empty' then return s end
    for _, name in ipairs({main, (main:gsub('[^%w]', '')), weapon_kind(main)}) do
        if type(s[name]) == 'table' and weapon_fits(s, s[name]) then return (step(s, name)) end
    end
    return s
end

function gsd.melee_set()
    gsd.trail = {'sets', 'engaged'}
    local s = sets.engaged or {}
    if gsd.dual_wield then s = step(s, 'DW') end
    s = weapon_step(s)
    s = step(s, state.OffenseMode.value)
    s = step(s, state.HybridMode.value)
    if gsd.haste_tier then s = step(s, gsd.haste_tier) end
    local alone = gsd.job.pet_not_fighting and gsd.call(gsd.job.pet_not_fighting)      -- (a healer automaton: you're the one hitting)
    if pet and pet.isvalid and not alone then s = step(s, 'Pet') end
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
    if gsd.stop then return end                     -- (//gs c stop: you're looking at a set)
    equip(gsd.status_set())
    worn()
end

------------------------------------------------------------------------------------------------ GearSwap's hooks
local function run(hook, spell, map, ev)
    gsd.call(gsd.job[hook], spell, map, ev)
    local u = _G and _G['user_' .. hook] or nil
    if type(u) == 'function' then gsd.call(u, spell, map, ev) end
end

-- A spell, ability, weapon skill or item pressed while a spell is still being cast: the game refuses it ("Unable to cast spells at this
-- time"), but GearSwap had already dressed for it, so the spell being cast finished in that gear (his report 2026-12-25: Valor Minuet V
-- lasted 3 minutes, Minuet IV 5 - a second press during the song put the fast cast set on). Such a press is dropped before any swap.
-- (Both checks: GearSwap's own midaction and the cast's length plus a little, so a lost aftercast can never block you for long.)
-- gsd_settings.busy_guard = false: off.
local function busy(spell)
    local c = gsd.casting
    if not c or (gsd.settings or {}).busy_guard == false then return false end
    if os.clock() > c.ends or not (midaction and midaction()) then gsd.casting = nil return false end
    local now = os.clock()
    if now - (gsd.busy_said or 0) > 3 then
        gsd.busy_said = now
        gsd.say(('still casting %s: %s ignored'):format(c.name, spell.english or spell.name or '?'))
    end
    return true
end

function precast(spell)
    if busy(spell) then cancel_spell() return end
    gsd.call(gsd.care_seen, spell)
    local map = gsd.spell_map(spell)
    local ev = {cancel = false, handled = false}
    -- can't go off (asleep, silenced, on recast, no MP ...: ready.lua): stopped before any gear changes. A Curing Waltz picks its tier first,
    -- each tier has its own recast.
    local waltz = spell.type == 'Waltz' and (spell.english or ''):find('^Curing Waltz') and (gsd.settings or {}).auto_waltz ~= false
    if gsd.step_down and gsd.step_down(spell) then return end   -- (a nuke on recast / short of MP: the next tier down that's ready, qol.lua)
    local why = gsd.not_able(spell) or not waltz and gsd.not_ready(spell)
    if why then gsd.stopped(spell, why) cancel_spell() return end
    gsd.shared_precast(spell, map, ev)
    if waltz and not ev.cancel then
        why = gsd.not_ready(spell)
        if why then gsd.stopped(spell, why) cancel_spell() return end
    end
    if not ev.cancel then run('precast', spell, map, ev) end
    if not ev.cancel then gsd.cancel_conflicts(spell, ev) end      -- (Sneak / Stoneskin / shadows: only once nothing else stops the action)
    if ev.cancel then cancel_spell() return end
    if not ev.handled then equip(gsd.precast_set(spell, map)) worn() end
    run('post_precast', spell, map, ev)
    if not ev.hold then gsd.shared_post_precast(spell, map) end   -- (ev.hold: SMN's Astral Conduit - no swaps at all)
    if not ev.hold then gsd.impact_cloak(spell) end
end

function midcast(spell)
    if spell.action_type == 'Magic' then                -- (for busy(): until aftercast, or the full cast time + 1.5 s at most)
        gsd.casting = {name = spell.english or spell.name or '?', ends = os.clock() + (tonumber(spell.cast_time) or 8) + 1.5}
    end
    if gsd.stop == 'precast' then return end
    local map = gsd.spell_map(spell)
    local ev = {cancel = false, handled = false}
    run('midcast', spell, map, ev)
    if not ev.handled then
        local s = gsd.midcast_set(spell, map)
        local fr = sets.midcast and sets.midcast.FastRecast
        if spell.action_type == 'Magic' and type(fr) == 'table' and (gsd.settings or {}).fast_recast_base ~= false then
            if s then s = set_combine(fr, s)
            else s = fr gsd.trail = {'sets', 'midcast', 'FastRecast'} end
        end
        -- a cure on yourself: sets.Self_Healing over it (Mote's name; Cure received gear), before the job's own gear (Rapture ...)
        if s and sets.Self_Healing and (map == 'Cure' or map == 'Curaga') and spell.target and spell.target.type == 'SELF' then
            s = set_combine(s, sets.Self_Healing)
            gsd.trail[#gsd.trail + 1] = '(Self_Healing)'
        end
        if s then equip(s) worn() end
    end
    run('post_midcast', spell, map, ev)
    if not ev.hold then
        gsd.shared_post_midcast(spell, map)
        gsd.call(gsd.job.post_shared_midcast, spell, map)
        gsd.impact_cloak(spell)
    end
end

-- Impact needs the Twilight / Crepuscular Cloak on for the whole cast, and the cloak takes the head slot too: a hat from any set
-- (element gear, magic burst, Ebullience, a fast cast set) would pull the cloak off. Last word on Impact: the cloak you own (the one
-- the set names if you have it), head empty.
local CLOAKS = {'Crepuscular Cloak', 'Twilight Cloak'}
local CLOAK_BAGS = {'inventory', 'wardrobe', 'wardrobe2', 'wardrobe3', 'wardrobe4', 'wardrobe5', 'wardrobe6', 'wardrobe7', 'wardrobe8'}
local function have(name)
    local seen = false
    for _, b in ipairs(CLOAK_BAGS) do
        local bag = type(player) == 'table' and player[b]
        if type(bag) == 'table' then
            seen = true
            if bag[name] then return true end
        end
    end
    return not seen and nil or false               -- (nil: bags not read)
end
gsd.have = have
function gsd.impact_cloak(spell)
    if spell.english ~= 'Impact' or (gsd.settings or {}).impact_cloak == false then return end
    local eq = player and player.equipment or {}
    local body = type(eq.body) == 'table' and eq.body.name or eq.body
    local want
    local named_body = sets.midcast and type(sets.midcast.Impact) == 'table' and sets.midcast.Impact.body
    named_body = type(named_body) == 'table' and named_body.name or named_body
    for _, c in ipairs(CLOAKS) do
        if c == named_body and have(c) ~= false then want = c end
    end
    if not want then
        for _, c in ipairs(CLOAKS) do if have(c) then want = c break end end
    end
    if not want and (body == 'Twilight Cloak' or body == 'Crepuscular Cloak') then want = body end
    if not want then return end                     -- (no cloak: the game says so, nothing to keep)
    equip({head = 'empty', body = want})
end

function aftercast(spell)
    if not (spell.english == 'Unknown Interrupt' or spell.name == 'Unknown Interrupt') then gsd.casting = nil end
    if gsd.stop then return end                     -- (//gs c stop ...: what that step put on stays on to be looked at)
    if (spell.english == 'Unknown Interrupt' or spell.name == 'Unknown Interrupt') and (gsd.settings or {}).interrupt_filter ~= false then
        return                                      -- (GearSwap's false interrupt: the action is still going)
    end
    local map = gsd.spell_map(spell)
    local ev = {cancel = false, handled = false}
    run('aftercast', spell, map, ev)
    if not ev.handled and not (pet_midaction and pet_midaction()) then equip(gsd.status_set()) worn() end
end

function pet_midcast(spell)
    if gsd.stop == 'precast' or gsd.stop == 'midcast' then return end
    local map = gsd.spell_map(spell)
    local ev = {cancel = false, handled = false}
    run('pet_midcast', spell, map, ev)
    if not ev.handled then
        local s = gsd.pet_midcast_set(spell, map)
        if s then equip(s) worn() end
    end
end

function pet_aftercast(spell)
    if gsd.stop then return end
    equip(gsd.status_set())
    worn()
end

function status_change(new, old)
    gsd.update_haste()
    gsd.fire('status', new, old)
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

function buff_change(buff, gain, details)
    if state.Buff[buff] ~= nil then state.Buff[buff] = gain end
    gsd.shared_buff_change(buff, gain, details)
    gsd.call(gsd.extras_buff_change, buff, gain)
    gsd.call(gsd.qol_buff_change, buff, gain)
    gsd.fire('buff', buff, gain)
    gsd.call(gsd.job.buff_change, buff, gain)
    if type(user_buff_change) == 'function' then gsd.call(user_buff_change, buff, gain) end
end

-- a buff you already have put on again (a second weapon skill under Aftermath): GearSwap calls this, not buff_change
function buff_refresh(name, details)
    gsd.call(gsd.shared_buff_change, name, true, details)
end

function sub_job_change(new, old)
    if (gsd.settings or {}).subjob_refresh ~= false then
        gsd.set_macro()                             -- (gsd_settings.macro.by_sub: that sub job's book)
        if state.Weapons and state.Weapons.value ~= 'None' then gsd.apply_weapons() end   -- (a DW weapon set without /NIN or /DNC is freed)
        gsd.unbind_keys()
        gsd.bind_keys()
    end
    gsd.call(gsd.job.sub_job_change, new, old)
    if type(user_sub_job_change) == 'function' then gsd.call(user_sub_job_change, new, old) end
    gsd.update_haste()
    gsd.equip_status()
    gsd.call(gsd.hud_update)
end

-- Target pickers (off until you change them: core.lua gsd.target_modes). Only a macro target like <t> / <stpc> is changed, never <me>,
-- <lastst> or a name; a player spell sent at <t> keeps <t> (Mote's auto_change_target).
function pretarget(spell)
    local pc = state.PCTargetMode and state.PCTargetMode.value or 'default'
    local npc = state.SelectNPCTargets and state.SelectNPCTargets.value or false
    if pc == 'default' and not npc then return end
    local raw = spell.target and spell.target.raw
    if type(raw) ~= 'string' or raw:sub(1, 1) ~= '<' or raw == '<me>' or raw == '<lastst>' then return end
    local tg = spell.targets or {}
    local new
    if (tg.Self or tg.Player or tg.Party or tg.Ally or tg.NPC) and pc ~= 'default' then
        if raw ~= '<t>' then
            if pc == 'stal' then new = tg.Ally and '<stal>' or tg.Party and '<stpt>' or nil
            elseif pc == 'stpt' then new = (tg.Ally or tg.Party) and '<stpt>' or nil
            elseif pc == 'stpc' then new = (tg.Player or tg.Party or tg.Ally or tg.NPC) and '<stpc>' or nil end
        end
    elseif tg.Enemy and npc then
        new = '<stnpc>'
    end
    if new and new ~= raw and type(change_target) == 'function' then change_target(new) end
end

function file_unload()
    gsd.fire('unload')
    gsd.unbind_keys()
    gsd.call(gsd.hud_stop)
    gsd.call(gsd.job.unload)
    if type(user_unload) == 'function' then gsd.call(user_unload) end
end
