-- GSD-Include Auto: every mode can be "Auto", and then it picks its value from what is happening in the game. Normal game info only
-- (what the game shows you: hits, misses, resists, skillchains, your HP / MP, who is hitting you); it never sends anything.
--
--   Fight (OffenseMode)       missing a lot (under 85% of your last swings) -> one step more accuracy (Acc, then HighAcc ...);
--                             hitting almost everything again (97%+) -> one step back down
--   Ranged (RangedMode)       the same, from your ranged shots
--   Weapon skill              Acc when Fight's Auto is on an accuracy step; Normal when it isn't
--   Damage taken (Hybrid)     DT while a monster is hitting you, your HP is under 60%, or you're in Sortie / Odyssey ... content
--   Idle                      DT when you were hit lately, your HP is under 75% or you're in content; Refresh when your MP is
--                             under 70%; Regen when your HP isn't full; else Normal (town: Normal)
--   Casting                   Resistant after your target resisted you (for that target, 90 s); SIRD while you're being hit
--   Defense                   your HP under 35% while being hit: Physical (melee / TP moves) or Magical (spells); off again over 70%
--   Magic burst               on for 9 s after a skillchain closes on your target
--   Treasure Hunter           on until you have hit (or cast on) your target once: then your TH is on it, so your normal gear goes back
--   Kiting                    on while you run and aren't fighting
-- Clicking a mode in the box goes Auto -> each value -> Auto. gsd_settings.auto = false: nothing starts on Auto (you can still pick it);
-- gsd_settings.auto = {DefenseMode = false, ...}: those don't start on Auto.

gsd.auto = {swings = {}, shots = {}, hit_at = -100, hit_kind = 'physical', resisted = {}, sc_at = -100, sc_target = nil, tagged = {},
            off_i = 1, rng_i = 1, off_changed = -100, rng_changed = -100, def_auto = false, last_tick = -100}
local A = gsd.auto

local AUTO_MODES = {'OffenseMode', 'HybridMode', 'WeaponskillMode', 'RangedMode', 'CastingMode', 'IdleMode', 'DefenseMode', 'MagicBurst',
                    'TH', 'Kiting'}

-- action messages (the numbers the game uses for its battle lines)
local MELEE_HIT = {[1] = true, [67] = true}
local MELEE_MISS = {[15] = true, [63] = true}
local SHOT_HIT = {[352] = true, [353] = true, [576] = true, [577] = true}
local SHOT_MISS = {[354] = true}
local RESIST = {[85] = true, [284] = true, [655] = true, [656] = true}
local SKILLCHAIN = {[767] = true, [768] = true, [769] = true, [770] = true}
for i = 288, 302 do SKILLCHAIN[i] = true end
for i = 385, 399 do SKILLCHAIN[i] = true end

local function now() return os.time() end          -- (real seconds: os.clock is the game's CPU time)
local function my_id()
    if player and player.id then return player.id end
    local p = windower and windower.ffxi and windower.ffxi.get_player and windower.ffxi.get_player()
    return p and p.id
end
local function target()
    local f = windower and windower.ffxi and windower.ffxi.get_mob_by_target
    if not f then return nil end
    return f('t') or f('bt')
end
local function is_monster(id)
    local f = windower and windower.ffxi and windower.ffxi.get_mob_by_id
    local m = f and f(id)
    return m and m.is_npc and m.spawn_type == 16
end
local function push(list, v)
    list[#list + 1] = {v, now()}
    if #list > 24 then table.remove(list, 1) end
end
local function rate(list)
    local hits, n, t = 0, 0, now()
    for _, s in ipairs(list) do
        if t - s[2] < 90 then n = n + 1 if s[1] then hits = hits + 1 end end
    end
    return n, n > 0 and hits / n or 1
end

------------------------------------------------------------------------------------------------ what happens in the game
function gsd.auto_action(act)
    if type(act) ~= 'table' then return end
    local me = my_id()
    local t = now()
    for _, tg in ipairs(act.targets or {}) do
        for _, a in ipairs(tg.actions or {}) do
            if SKILLCHAIN[a.add_effect_message or 0] then
                A.sc_at, A.sc_target = t, tg.id
                if gsd.burst_element then pcall(gsd.burst_element, a.add_effect_message, tg.id) end   -- (qol.lua: the element that bursts it)
            end
            if act.actor_id == me then
                if act.category == 1 then
                    if MELEE_HIT[a.message] then push(A.swings, true) elseif MELEE_MISS[a.message] then push(A.swings, false) end
                elseif act.category == 2 then
                    if SHOT_HIT[a.message] then push(A.shots, true) elseif SHOT_MISS[a.message] then push(A.shots, false) end
                elseif act.category == 4 and RESIST[a.message] then
                    A.resisted[tg.id] = t
                end
                if act.category == 1 or act.category == 2 or act.category == 3 or act.category == 4 or act.category == 6 then
                    A.tagged[tg.id] = true
                end
            elseif tg.id == me and act.actor_id ~= me and (act.category == 1 or act.category == 4 or act.category == 11)
                and is_monster(act.actor_id) then
                A.hit_at = t
                A.hit_kind = act.category == 4 and 'magic' or 'physical'
            end
        end
    end
end

function gsd.auto_zoned()
    A.swings, A.shots, A.resisted, A.tagged = {}, {}, {}, {}
    A.off_i, A.rng_i, A.hit_at, A.sc_at, A.def_auto = 1, 1, -100, -100, false
end

------------------------------------------------------------------------------------------------ what each mode picks
local function find(m, ...)
    for _, want in ipairs({...}) do
        for _, v in ipairs(m.list or {}) do if tostring(v):lower() == want:lower() then return v end end
    end
    for _, want in ipairs({...}) do
        for _, v in ipairs(m.list or {}) do if tostring(v):lower():find(want:lower(), 1, true) then return v end end
    end
    return nil
end
local function acc_steps(m)
    local out = {m.list[1]}
    for i = 2, #m.list do if tostring(m.list[i]):lower():find('acc') then out[#out + 1] = m.list[i] end end
    return out
end
local function in_content() return gsd.content_now and gsd.content_now() ~= 'None' end
local function hp() return player and player.hpp or 100 end
local function mp() return player and player.mpp or 100 end
local function has_mp() return player and (player.max_mp or player.mp or 0) > 0 end
local function hit_lately(s) return now() - A.hit_at < (s or 10) end

local function steps(m, list, i_key, changed_key)
    local tiers = acc_steps(m)
    local n, r = rate(list)
    local t = now()
    local i = math.min(A[i_key], #tiers)
    if t - A[changed_key] > 8 then
        if n >= 8 and r < 0.85 and i < #tiers then
            i, A[changed_key] = i + 1, t
            for k in pairs(list) do list[k] = nil end      -- (judge the new step by its own swings)
        elseif n >= 12 and r >= 0.97 and i > 1 then
            i, A[changed_key] = i - 1, t
            for k in pairs(list) do list[k] = nil end
        end
    end
    A[i_key] = i
    return tiers[i]
end

local PICK = {}
PICK.OffenseMode = function(m) return steps(m, A.swings, 'off_i', 'off_changed') end
PICK.RangedMode = function(m) return steps(m, A.shots, 'rng_i', 'rng_changed') end
PICK.WeaponskillMode = function(m)
    local off = state.OffenseMode
    if off and off.value ~= off.list[1] then return find(m, off.value, 'Acc') or m.list[1] end
    return m.list[1]
end
PICK.HybridMode = function(m)
    if hit_lately() or hp() < 60 or in_content() then return find(m, 'DT', 'PDT', 'Hybrid') or m.list[1] end
    local j = gsd.job and gsd.job.auto_hybrid
    return j and j(m) or m.list[1]                    -- (the job's own idea: a Puppetmaster with a healer automaton fights in melee gear)
end
PICK.IdleMode = function(m)
    if gsd.in_town() then return m.list[1] end
    if hit_lately() or hp() < 75 or in_content() then
        local v = find(m, 'DT', 'PDT')
        if v then return v end
    end
    if has_mp() and mp() < 70 then
        local v = find(m, 'Refresh')
        if v then return v end
    end
    if hp() < 100 then
        local v = find(m, 'Regen')
        if v then return v end
    end
    return m.list[1]
end
PICK.CastingMode = function(m)
    if hit_lately(6) then
        local v = find(m, 'SIRD')
        if v then return v end
    end
    local tg = target()
    if tg and A.resisted[tg.id] and now() - A.resisted[tg.id] < 90 then return find(m, 'Resistant', 'Acc') or m.list[1] end
    return m.list[1]
end
PICK.DefenseMode = function(m)
    local cur = m.value
    if cur == 'None' or not A.def_auto then
        if hp() < 35 and hit_lately(5) then
            local want = A.hit_kind == 'magic' and 'Magical' or 'Physical'
            local kind = want == 'Magical' and state.MagicalDefenseMode or state.PhysicalDefenseMode
            if kind and sets.defense and sets.defense[kind.value] then A.def_auto = true return want end
        end
        return 'None'
    end
    if hp() > 70 or not hit_lately(15) then A.def_auto = false return 'None' end
    return cur
end
PICK.MagicBurst = function()
    local tg = target()
    return now() - A.sc_at < 9 and (not tg or not A.sc_target or tg.id == A.sc_target)
end
PICK.TH = function()
    if not sets.TreasureHunter then return false end
    local tg = target()
    return tg ~= nil and tg.is_npc and tg.spawn_type == 16 and not A.tagged[tg.id] or false
end
PICK.Kiting = function() return gsd.moving and player and player.status == 'Idle' or false end

------------------------------------------------------------------------------------------------ every half second
function gsd.auto_tick(t)
    t = t or os.clock()
    if t - A.last_tick < 0.5 then return end
    A.last_tick = t
    local changed = false
    for _, name in ipairs(AUTO_MODES) do
        local m = state[name]
        if type(m) == 'table' and m.auto and PICK[name] then
            local ok, v = pcall(PICK[name], m)
            if ok and v ~= nil and v ~= m.value then
                if m.boolean then
                    m.value = v and true or false
                    m.current = m.value
                elseif m:contains(v) then
                    for i, x in ipairs(m.list) do if x == v then m:_set_index(i) end end
                end
                changed = true
            end
        end
    end
    if changed then
        gsd.update_haste()
        gsd.equip_status()                              -- (not in the middle of an action: aftercast puts it on then)
        gsd.call(gsd.hud_update)
    end
    return changed
end

function gsd.auto_start()
    local cfg = (gsd.settings or {}).auto
    for _, name in ipairs(AUTO_MODES) do
        local m = state[name]
        if type(m) == 'table' and getmetatable(m) and m.allow_auto then
            local on = cfg ~= false and not (type(cfg) == 'table' and cfg[name] == false)
            if name == 'Kiting' and (gsd.settings or {}).auto_move == false then on = false end
            if name == 'TH' and gsd.job.th == false then on = false end
            m:allow_auto(on)
        end
    end
    if windower and windower.register_event and not gsd.auto_events then
        gsd.auto_events = {
            windower.register_event('action', function(act) pcall(gsd.auto_action, act) gsd.fire('action', act) end),
            windower.register_event('prerender', function() pcall(gsd.auto_tick) end),
        }
    end
end
