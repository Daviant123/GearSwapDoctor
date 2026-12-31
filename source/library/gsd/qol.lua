-- GSD-Include quality of life, round 3 (his ask 2026-12-30: "what are the next things to add to the gsd library to improve the qol" -> "all").
-- Normal game commands only; each has an off switch in gsd_settings.
--   Step down a tier     a nuke, -ga, helix or Ninjutsu nuke on recast or short of MP: the next lower tier that is ready goes off
--                        instead (Stone V -> Stone IV), with a chat line. step_down = false: off.
--   One macro a kind     //gs c nuke | ga | ja | helix | storm | ninjutsu [target]: the best tier you know, is ready and you have MP for,
--                        of the element you picked (state.Element; Win+F11 on nuking jobs, //gs c cycle Element). After a skillchain on
--                        your target the element changes to one that bursts it (burst_element = false: not).
--   Obi on heals         Hachirin-no-Obi (sets.Obi) for cures, Drain and Aspir on their element's day / in its weather (BG: weather and day
--                        count for them too). obi_heals = false: off.
--   Food reminder        a chat line when your food wears off. food_warn = false: off.
--   Remedy               paralyzed, standing or fighting, nothing else going on, a Remedy in your inventory: it's used (once every 10 s at
--                        most). remedy = false: off.
--   Gear check           a few seconds after loading: one chat line with the pieces your sets name that sit in a safe, storage, locker,
--                        satchel, sack or case (GearSwap can't put them on from there). //gs c gearcheck any time. gear_check = false: off.
--   Ranged lock          //gs c lock ranged (Win+F12 on COR / RNG) keeps your gun, bow or instrument where it is; again (or unlock) frees it.

local S = function() return gsd.settings or {} end
local function now() return os.clock() end

------------------------------------------------------------------------------------------------ spells by name
local byname
local function res_spells()
    local r = type(gearswap) == 'table' and gearswap.res or rawget(_G, 'res')
    return r and r.spells
end
function gsd.spell_named(name)
    if not byname then
        byname = {}
        local sp = res_spells()
        if type(sp) == 'table' then
            for id, s in pairs(sp) do
                if type(s) == 'table' and s.english then byname[s.english:lower()] = s end
            end
        end
    end
    return byname[(name or ''):lower()]
end

-- can you cast it now: known, your level, off recast, MP for it. Returns true, or false and why.
function gsd.castable(name)
    local s = gsd.spell_named(name)
    if not s then return false, 'unknown spell' end
    local ok, known = pcall(windower.ffxi.get_spells)
    if ok and type(known) == 'table' and not known[s.id] then return false, 'not learned' end
    if player and type(s.levels) == 'table' then
        local m, sb = player.main_job_id, player.sub_job_id
        local lm = m and s.levels[m]
        local ls = sb and s.levels[sb]
        local mine = (lm and lm <= (player.main_job_level or 99)) or (ls and ls <= (player.sub_job_level or 49))
        if not mine then return false, 'not your job or level' end
    end
    local rc = windower.ffxi.get_spell_recasts and windower.ffxi.get_spell_recasts() or {}
    local left = tonumber(rc[s.recast_id or s.id]) or 0
    if left > 42 then return false, 'not ready' end            -- (sixtieths of a second: 0.7 s, as the press guard)
    if player and tonumber(player.mp) then
        local need = gsd.mp_needed({mp_cost = s.mp_cost, type = s.type})
        if player.mp < need then return false, 'not enough MP' end
    end
    return true
end

------------------------------------------------------------------------------------------------ tiers
local ROMAN = {'', 'II', 'III', 'IV', 'V', 'VI'}
local NIN_TIER = {'Ichi', 'Ni', 'San'}
local NIN_NUKE = {Katon = true, Hyoton = true, Huton = true, Doton = true, Raiton = true, Suiton = true}
local NUKE_BASE = {Fire = true, Blizzard = true, Aero = true, Stone = true, Thunder = true, Water = true,
                   Firaga = true, Blizzaga = true, Aeroga = true, Stonega = true, Thundaga = true, Waterga = true}

-- the lower tiers of a damage spell, highest first (nil: not one that steps down)
function gsd.lower_tiers(name)
    name = name or ''
    local base, sfx = name:match('^(%a+): (%a+)$')
    if base and NIN_NUKE[base] then
        local out, at = {}, nil
        for i, t in ipairs(NIN_TIER) do if t == sfx then at = i end end
        if not at then return nil end
        for i = at - 1, 1, -1 do out[#out + 1] = base .. ': ' .. NIN_TIER[i] end
        return out
    end
    local b, r = name:match('^(%a+) ([IVX]+)$')
    b, r = b or name, r or ''
    if not (NUKE_BASE[b] or b:find('helix$')) then return nil end
    local at
    for i, t in ipairs(ROMAN) do if t == r then at = i end end
    if not at then return nil end
    local out = {}
    for i = at - 1, 1, -1 do out[#out + 1] = (ROMAN[i] == '' and b or (b .. ' ' .. ROMAN[i])) end
    return out
end

local stepped = {}
-- in precast, before the press guard: a damage spell that can't go off now becomes the next tier down that can. true = handled.
function gsd.step_down(spell)
    if S().step_down == false or spell.action_type ~= 'Magic' or gsd.not_able(spell) then return false end
    local why = gsd.not_ready(spell)
    if not why then return false end
    local lower = gsd.lower_tiers(spell.english)
    if not lower or #lower == 0 then return false end
    if stepped[spell.english] and now() - stepped[spell.english] < 1 then return false end   -- (no loop)
    for _, n in ipairs(lower) do
        if gsd.castable(n) then
            stepped[n] = now()
            gsd.say(('%s %s: %s instead'):format(spell.english, why:match('^[^(]+'):gsub('%s+$', ''), n))
            local t = spell.target and spell.target.raw
            if not t or t == '' or tonumber(t) then t = '<t>' end
            cancel_spell()
            send_command(('input /ma "%s" %s'):format(n, t))
            return true
        end
    end
    return false
end

------------------------------------------------------------------------------------------------ one macro a kind
gsd.ELEMENTS = {'Fire', 'Ice', 'Wind', 'Earth', 'Lightning', 'Water', 'Light', 'Dark'}
local KIND = {
    nuke = {Fire = 'Fire', Ice = 'Blizzard', Wind = 'Aero', Earth = 'Stone', Lightning = 'Thunder', Water = 'Water'},
    ga = {Fire = 'Firaga', Ice = 'Blizzaga', Wind = 'Aeroga', Earth = 'Stonega', Lightning = 'Thundaga', Water = 'Waterga'},
    ja = {Fire = 'Firaja', Ice = 'Blizzaja', Wind = 'Aeroja', Earth = 'Stoneja', Lightning = 'Thundaja', Water = 'Waterja'},
    helix = {Fire = 'Pyrohelix', Ice = 'Cryohelix', Wind = 'Anemohelix', Earth = 'Geohelix', Lightning = 'Ionohelix', Water = 'Hydrohelix',
             Light = 'Luminohelix', Dark = 'Noctohelix'},
    storm = {Fire = 'Firestorm', Ice = 'Hailstorm', Wind = 'Windstorm', Earth = 'Sandstorm', Lightning = 'Thunderstorm', Water = 'Rainstorm',
             Light = 'Aurorastorm', Dark = 'Voidstorm'},
    ninjutsu = {Fire = 'Katon', Ice = 'Hyoton', Wind = 'Huton', Earth = 'Doton', Lightning = 'Raiton', Water = 'Suiton'},
}
gsd.KIND = KIND

local function tiers_of(kind, base)
    if kind == 'ninjutsu' then return {base .. ': San', base .. ': Ni', base .. ': Ichi'} end
    if kind == 'ja' then return {base} end
    local out = {}
    for i = #ROMAN, 1, -1 do out[#out + 1] = ROMAN[i] == '' and base or (base .. ' ' .. ROMAN[i]) end
    return out
end

function gsd.cast_kind(kind, target)
    kind = (kind or ''):lower()
    local el = state.Element and state.Element.value or 'Fire'
    local base = KIND[kind] and KIND[kind][el]
    if not base then gsd.say(('no %s spell for %s (//gs c cycle Element)'):format(kind, el)) return end
    local last
    for _, n in ipairs(tiers_of(kind, base)) do
        if gsd.spell_named(n) then
            local ok, why = gsd.castable(n)
            if ok then
                local t = target or (kind == 'storm' and '<me>' or '<t>')
                send_command(('input /ma "%s" %s'):format(n, t))
                return n
            end
            if why ~= 'not learned' and why ~= 'not your job or level' then last = n .. ': ' .. why end
        end
    end
    gsd.say(('%s %s: nothing ready%s'):format(el, kind, last and (' (' .. last .. ')') or ''))
end

-- skillchain message -> what bursts it (BG Wiki Skillchain page)
local SC = {[288] = {'Fire', 'Wind', 'Lightning', 'Light'}, [289] = {'Ice', 'Earth', 'Water', 'Dark'}, [290] = {'Earth', 'Dark'},
            [291] = {'Lightning', 'Wind'}, [292] = {'Ice', 'Water'}, [293] = {'Fire', 'Light'}, [294] = {'Dark'}, [295] = {'Fire'},
            [296] = {'Ice'}, [297] = {'Water'}, [298] = {'Light'}, [299] = {'Earth'}, [300] = {'Wind'}, [301] = {'Lightning'}}
for i = 288, 301 do SC[i + 97] = SC[i] end                 -- (385-398: the same skillchains, when they heal)
SC[767], SC[769] = SC[288], SC[288]                        -- (Radiance: as Light)
SC[768], SC[770] = SC[289], SC[289]                        -- (Umbra: as Darkness)
gsd.SC_ELEMENTS = SC

function gsd.burst_element(msg, target_id)
    if S().burst_element == false or not state.Element then return end
    local els = SC[msg or 0]
    if not els then return end
    local ok, t = pcall(windower.ffxi.get_mob_by_target, 't')
    if not ok or type(t) ~= 'table' or t.id ~= target_id then return end
    for _, e in ipairs(els) do if e == state.Element.value then return end end   -- (yours bursts it already)
    local pick
    for _, e in ipairs(els) do
        if e ~= 'Light' and e ~= 'Dark' then pick = e break end                 -- (a plain nuke exists for it)
    end
    pick = pick or els[1]
    state.Element:set(pick)
    -- (no chat line: the HUD box shows the new element)
    gsd.call(gsd.hud_update)
end

------------------------------------------------------------------------------------------------ obi on heals
local HEAL_MAPS = {Cure = true, Curaga = true, CureSolace = true, Drain = true, Aspir = true}
function gsd.heal_obi(spell, map)
    if S().obi_heals == false or not (HEAL_MAPS[map or ''] or (map or ''):find('^Cure')) then return end
    gsd.element_waist(spell, map, true)
end

------------------------------------------------------------------------------------------------ food, Remedy
function gsd.qol_buff_change(buff, gain)
    if gain or S().food_warn == false then return end
    if (buff or ''):lower() == 'food' then add_to_chat(167, 'GSD: your food wore off') end
end

local last_remedy, next_tick = -99, 0
local function have_in_inventory(name)
    local inv = player and player.inventory
    local it = type(inv) == 'table' and inv[name]
    return it and (type(it) ~= 'table' or (tonumber(it.count) or 1) > 0)
end
function gsd.remedy_tick()
    local t = now()
    if t < next_tick then return end
    next_tick = t + 1
    if S().remedy == false or not gsd.buff('paralysis') or t - last_remedy < 10 then return end
    if not player or (player.status ~= 'Idle' and player.status ~= 'Engaged') or (midaction and midaction()) or gsd.moving then return end
    if gsd.not_able({action_type = 'Item'}) or gsd.buff('Medicine') then return end      -- (asleep ...; Medicine: no items)
    if not have_in_inventory('Remedy') then return end
    last_remedy = t
    gsd.say('paralyzed: Remedy')
    send_command('input /item "Remedy" <me>')
end

------------------------------------------------------------------------------------------------ gear check
local EQUIP_BAGS = {'inventory', 'wardrobe', 'wardrobe2', 'wardrobe3', 'wardrobe4', 'wardrobe5', 'wardrobe6', 'wardrobe7', 'wardrobe8'}
local AWAY = {{'safe', 'safe'}, {'safe2', 'safe 2'}, {'storage', 'storage'}, {'locker', 'locker'}, {'satchel', 'satchel'},
              {'sack', 'sack'}, {'case', 'case'}}

local function item_names()
    local r = type(gearswap) == 'table' and gearswap.res or rawget(_G, 'res')
    local idx = {}
    if r and type(r.items) == 'table' then
        for _, it in pairs(r.items) do
            if type(it) == 'table' and it.english then
                idx[it.english:lower()] = it.english
                if it.english_log then idx[it.english_log:lower()] = it.english end
            end
        end
    end
    return idx
end

local function in_bag(bag, name)
    local b = player and player[bag]
    return type(b) == 'table' and b[name] ~= nil
end

-- for the extra modules: where an item is. Returns 'wear' (inventory / wardrobes: GearSwap can put it on), a far bag's name ('safe',
-- 'storage' ...) or nil (in none of your bags). Names as in the sets; the game's long names work too.
local names_cache
function gsd.item_names() names_cache = names_cache or item_names() return names_cache end
function gsd.where_is(name)
    if type(name) == 'table' then name = name.name end
    if type(name) ~= 'string' or name == '' or name == 'empty' then return nil end
    local en = gsd.item_names()[name:lower()] or name
    for _, b in ipairs(EQUIP_BAGS) do if in_bag(b, en) or in_bag(b, name) then return 'wear' end end
    for _, a in ipairs(AWAY) do if in_bag(a[1], en) or in_bag(a[1], name) then return a[2] end end
    return nil
end
gsd.EQUIP_BAGS, gsd.FAR_BAGS = EQUIP_BAGS, AWAY

function gsd.gear_check(quiet)
    if quiet and S().gear_check == false then return end
    local seen = false
    for _, b in ipairs(EQUIP_BAGS) do if type(player and player[b]) == 'table' and next(player[b]) then seen = true end end
    if not seen then if not quiet then gsd.say("gear check: your bags aren't read yet") end return end
    local idx = item_names()
    local names, done = {}, {}
    local function walk(t, depth)
        if type(t) ~= 'table' or depth > 8 or done[t] then return end
        done[t] = true
        for k, v in pairs(t) do
            if type(k) == 'string' and gsd.SLOT_KEYS[k] then
                local n = type(v) == 'table' and v.name or v
                if type(n) == 'string' and n ~= '' and n ~= 'empty' then names[n] = true end
            elseif type(v) == 'table' then
                walk(v, depth + 1)
            end
        end
    end
    walk(sets, 0)
    local away, gone = {}, 0
    for n in pairs(names) do
        local en = idx[n:lower()] or n
        local here = false
        for _, b in ipairs(EQUIP_BAGS) do if in_bag(b, en) then here = true break end end
        if not here then
            local where
            for _, a in ipairs(AWAY) do if in_bag(a[1], en) then where = a[2] break end end
            if where then away[where] = away[where] or {} table.insert(away[where], en) else gone = gone + 1 end
        end
    end
    local parts = {}
    for _, a in ipairs(AWAY) do
        local l = away[a[2]]
        if l then table.sort(l) parts[#parts + 1] = 'in your ' .. a[2] .. ': ' .. table.concat(l, ', ') end
    end
    if #parts > 0 then
        add_to_chat(167, 'GSD gear check: ' .. table.concat(parts, '; ') .. ' (move them to a wardrobe to wear them)')
    elseif not quiet then
        gsd.say('gear check: every piece your sets name you own is in your inventory or wardrobes')
    end
    if gone > 0 and not quiet then gsd.say(gone .. ' piece(s) your sets name are in none of your bags') end
end
gsd.SLOT_KEYS = {main = true, sub = true, range = true, ranged = true, ammo = true, head = true, neck = true, ear1 = true, ear2 = true,
                 left_ear = true, right_ear = true, lear = true, rear = true, body = true, hands = true, ring1 = true, ring2 = true,
                 left_ring = true, right_ring = true, lring = true, rring = true, back = true, waist = true, legs = true, feet = true}

------------------------------------------------------------------------------------------------ ranged lock
function gsd.lock_ranged(on)
    if on == nil then on = not gsd.ranged_locked end
    gsd.ranged_locked = on
    if on then disable('range') gsd.say('ranged weapon locked (//gs c lock ranged again: free)')
    else enable('range') gsd.say('ranged weapon free') end
end

------------------------------------------------------------------------------------------------ commands, keys, start
function gsd.qol_command(args)
    local c = (args[1] or ''):lower()
    if KIND[c] then gsd.cast_kind(c, args[2]) return true end
    if c == 'gearcheck' then gsd.gear_check((args[2] or ''):lower() == 'quiet') return true end
    return false
end

local NUKERS = {BLM = true, SCH = true, RDM = true, GEO = true, NIN = true, DRK = true}
function gsd.qol_setup()
    state.Element = gsd.mode(gsd.ELEMENTS, 'Element')
    local job = player and player.main_job
    if job and NUKERS[job] then table.insert(gsd.keys, {'@f11', 'cycle Element'}) end
    if job == 'COR' or job == 'RNG' then table.insert(gsd.keys, {'@f12', 'lock ranged'}) end
end

local last_tick = 0
function gsd.qol_start()
    if windower and windower.register_event and not gsd.qol_event then
        gsd.qol_event = windower.register_event('prerender', function()
            pcall(gsd.remedy_tick)
            local t = os.clock()
            if t - last_tick >= 0.25 then last_tick = t gsd.fire('tick') end    -- (the extra modules' tick)
        end)
    end
    if S().gear_check ~= false then send_command('wait 8; gs c gearcheck quiet') end
end
