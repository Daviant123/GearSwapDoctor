-- GSD-Include received: gear for what others cast on you, and the Reive necks (2026-12-30).
--
-- Somebody starts a spell on you (their cast bar begins): your set for getting it goes on, and comes off when it lands or is interrupted
-- (Selindrile's Sel-Stahp does the same). Only the slots the set names change; your weapons and ammo never do.
--   sets.Cure_Received       a cure on you while you're under 75 % HP (gsd_settings.received_hp changes the 75): Cure potency received, up to 30 %
--   sets.Phalanx_Received    Phalanx II on you: "Phalanx" received + gear (each point is 1 less damage from every hit, for the whole spell)
--   sets.Refresh_Received    Refresh on you: gear that makes it last longer
--   sets.Sheltered           Protect / Shell on you (Sheltered Ring)
-- An area spell (Curaga, Protectra, Shellra) counts when it is cast on somebody of your party within 10 yalms of you.
-- Not while a defense mode is on, under Doom, or in the middle of your own action. gsd_settings.received = false: off.
--
-- In a Reive (the Reive Mark on you): sets.Reive goes on if your file has it, else the best Reive neck you own (Ygnas's Resolve +1: Regain
-- and weapon skill damage, on weapon skills too; Adoulin's Refuge +1; Arciela's Grace +1). gsd_settings.reive = false: off.

local BEGIN, STOP = 24931, 28787
local GROUPS = {                                   -- (spell names as res/spells.lua has them)
    Cure = {'^Cure', '^Full Cure$', '^Magic Fruit$', '^Plenilune Embrace$', '^Wild Carrot$'},
    Curaga = {'^Cura', '^White Wind$', '^Healing Breeze$'},
    Phalanx = {'^Phalanx II$'},
    Refresh = {'^Refresh'},
    Protect = {'^Protect I*V?$', '^Protect$', '^Shell I*V?$', '^Shell$'},
    Protectra = {'^Protectra', '^Shellra'},
}
local SET = {Cure = 'Cure_Received', Curaga = 'Cure_Received', Phalanx = 'Phalanx_Received', Refresh = 'Refresh_Received',
             Protect = 'Sheltered', Protectra = 'Sheltered'}
local AREA = {Curaga = true, Protectra = true}
local WEAPONS = {main = true, sub = true, range = true, ranged = true, ammo = true}

function gsd.received_kind(name)
    for kind, list in pairs(GROUPS) do
        for _, p in ipairs(list) do if (name or ''):find(p) then return kind end end
    end
    return nil
end

local function without_weapons(s)
    local out = {}
    for k, v in pairs(s) do if not WEAPONS[k] then out[k] = v end end
    return out
end

-- A slot your normal set doesn't name (an idle set without feet, say) would keep the piece put on here: what you wore there is remembered
-- (gsd.lent[who][slot]) and goes back on afterwards.
local SAME = {left_ear = 'ear1', learring = 'ear1', lear = 'ear1', right_ear = 'ear2', rearring = 'ear2', rear = 'ear2',
              left_ring = 'ring1', lring = 'ring1', right_ring = 'ring2', rring = 'ring2', ranged = 'range'}
local LONG = {ear1 = 'left_ear', ear2 = 'right_ear', ring1 = 'left_ring', ring2 = 'right_ring'}
gsd.lent = {received = {}, reive = {}}

local function lend(who, s, extra)
    local named = {}
    for k in pairs(s) do named[SAME[k] or k] = true end
    local eq = player and player.equipment or {}
    local lent = gsd.lent[who]
    lent.until_ = nil
    for k in pairs(extra) do
        local slot = SAME[k] or k
        if not named[slot] and lent[slot] == nil then lent[slot] = eq[slot] or eq[LONG[slot] or slot] end
    end
    return set_combine(s, extra)
end

-- (given back for two seconds, not once: the first set worked out may not be the one that is sent)
local function give_back(who, s)
    local lent = gsd.lent[who]
    if next(lent) == nil then return s end
    lent.until_ = lent.until_ or os.clock() + 2
    if os.clock() > lent.until_ then gsd.lent[who] = {} return s end
    local old = {}
    for slot, name in pairs(lent) do if slot ~= 'until_' then old[slot] = name == 'empty' and empty or name end end
    return set_combine(old, s)
end

local function on_me(kind, target_id, me)
    if target_id == me.id then return true end
    if not AREA[kind] then return false end
    local mob = windower.ffxi.get_mob_by_id and windower.ffxi.get_mob_by_id(target_id)
    return mob and mob.in_party and (tonumber(mob.distance) or 9999) <= 100 or false        -- (distance is squared: 10 yalms)
end

local function redress() send_command('gs c update') end

function gsd.receive_action(act)
    if type(act) ~= 'table' or (act.category ~= 8 and act.category ~= 4) then return end
    local r = gsd.receiving
    if act.category == 4 or act.param == STOP then                -- (it landed, or was interrupted)
        if r and r.actor == act.actor_id then gsd.receiving = nil redress() end
        return
    end
    if act.param ~= BEGIN or (gsd.settings or {}).received == false or gsd.stop then return end
    local me = windower.ffxi.get_player and windower.ffxi.get_player()
    if not me or act.actor_id == me.id or (me.status ~= 0 and me.status ~= 1) then return end
    local t = act.targets and act.targets[1]
    local id = t and t.actions and t.actions[1] and t.actions[1].param
    local res = gearswap and gearswap.res
    local spell = id and res and res.spells and res.spells[id]
    if not spell then return end
    local kind = gsd.received_kind(spell.en or spell.english)
    local set = kind and sets[SET[kind]]
    if type(set) ~= 'table' or not on_me(kind, t.id, me) then return end
    if SET[kind] == 'Cure_Received' then
        local hpp = me.vitals and tonumber(me.vitals.hpp) or 100
        if hpp >= (tonumber((gsd.settings or {}).received_hp) or 75) then return end
    end
    if state.DefenseMode.value ~= 'None' or gsd.buff('Doom') then return end
    if midaction and midaction() or pet_midaction and pet_midaction() then return end
    gsd.receiving = {actor = act.actor_id, name = spell.en or spell.english, set = without_weapons(set),
                     ends = os.clock() + (tonumber(spell.cast_time) or 5) + 2}
    redress()
end

-- (each frame: a cast whose end was never seen - too far away, lost - comes off by itself)
function gsd.receive_tick()
    if gsd.receiving and os.clock() > gsd.receiving.ends then gsd.receiving = nil redress() end
end

function gsd.receive_step(s)
    local r = gsd.receiving
    if not r or os.clock() > r.ends then return give_back('received', s) end
    gsd.trail[#gsd.trail + 1] = '(receiving ' .. r.name .. ')'
    return lend('received', s, r.set)
end

------------------------------------------------------------------------------------------------ Reives
local NECKS = {"Ygnas's Resolve +1", "Adoulin's Refuge +1", "Arciela's Grace +1", "Ygnas's Resolve", "Arciela's Grace", "Adoulin's Refuge"}
local SAFE = "Adoulin's Refuge +1"                 -- (damage taken -8 %: stays on under a defense mode too)

local function neck_of(s) return type(s.neck) == 'table' and s.neck.name or s.neck end

function gsd.reive_set()
    if (gsd.settings or {}).reive == false or not gsd.buff('Reive Mark') then return nil end
    if type(sets.Reive) == 'table' then return sets.Reive end
    for _, n in ipairs(NECKS) do if gsd.have(n) then return {neck = n} end end
    return nil
end

function gsd.reive_step(s)
    local r = gsd.reive_set()
    if not r or state.DefenseMode.value ~= 'None' and neck_of(r) ~= SAFE then return give_back('reive', s) end
    gsd.trail[#gsd.trail + 1] = '(Reive)'
    return lend('reive', s, r)
end

-- weapon skills: only the neck that adds weapon skill damage (+25 %)
function gsd.reive_ws()
    local r = gsd.reive_set()
    if r and neck_of(r) == "Ygnas's Resolve +1" then equip({neck = r.neck}) end
end

function gsd.receive_start()
    if windower and windower.raw_register_event and not gsd.receive_event then
        gsd.receive_event = windower.raw_register_event('action', function(act) pcall(gsd.receive_action, act) end)
    end
end
