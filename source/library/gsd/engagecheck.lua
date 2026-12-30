-- GSD-Include engage check: when you start a fight, a quick look for common slip-ups. If it finds any, one red chat line and a red line
-- on the box for 10 seconds (once each time you engage). It only warns: it changes nothing.
--   Treasure Hunter switched on by hand in content where it does nothing (Sortie, Odyssey, Omen, Ambuscade) or on a monster you listed
--   Kiting switched on by hand (your fighting gear stays off)
--   gear swaps stopped with //gs c stop
--   slots left locked (//gs disable ..., not your weapons, a warp ring or Doom gear)
--   a dual wield weapon set while your sub job can't dual wield
--   damage taken off in content (Defense None and Damage taken on its first value, with no content set of its own)
-- Switches: gsd_settings.engage_check = false: off.  gsd_settings.engage_check_nms = {'Arch Dynamis Lord', ...}: monsters where
--           Treasure Hunter on by hand is warned about too.

local E = {until_at = 0, line = nil, warned = false}
gsd.engage_state = E
local function now() return os.clock() end
local function S() return gsd.settings or {} end

-- Treasure Hunter does nothing for the drops here (the content's own rewards)
local NO_TH = {Sortie = true, Odyssey = true, Omen = true, Ambuscade = true}
-- GearSwap's slot numbers (gearswap.disable_table is read by them)
local SLOTS = {[0] = 'main', 'sub', 'range', 'ammo', 'head', 'body', 'hands', 'legs', 'feet', 'neck', 'waist', 'ear1', 'ear2', 'ring1',
               'ring2', 'back'}
local DOOM_SLOTS = {neck = true, ring1 = true, ring2 = true, waist = true}

local function is_engaged(v) return v == 'Engaged' or v == 1 end

local function target_name()
    if not (windower and windower.ffxi and windower.ffxi.get_mob_by_target) then return nil end
    local ok, t = pcall(windower.ffxi.get_mob_by_target, 't')
    return ok and type(t) == 'table' and t.name or nil
end

local function listed_nm(name)
    if not name then return false end
    if type(gsd.is_nm) == 'function' then
        local ok, v = pcall(gsd.is_nm, name)
        if ok and v then return true end
    end
    for _, n in ipairs(type(S().engage_check_nms) == 'table' and S().engage_check_nms or {}) do
        if tostring(n):lower() == name:lower() then return true end
    end
    return false
end

-- slots locked that shouldn't be: not the weapons, not the ranged lock, not a warp ring held, not Doom gear
local function locked_slots()
    local dt = type(gearswap) == 'table' and gearswap.disable_table
    if type(dt) ~= 'table' then return {} end
    local out = {}
    for i = 0, 15 do
        local sl = SLOTS[i]
        local skip = sl == 'main' or sl == 'sub'
            or (sl == 'range' and (gsd.ranged_locked or (state.Weapons and state.Weapons.value ~= 'None')))
            or (gsd.held and gsd.held[sl])
            or (DOOM_SLOTS[sl] and gsd.buff('Doom'))
        if not skip and dt[i] then out[#out + 1] = sl end
    end
    return out
end

local function dt_off(content)
    if content == 'None' then return false end
    if type(sets.engaged) == 'table' and type(sets.engaged[content]) == 'table' then return false end   -- (its own content set has the DT)
    local d, h = state.DefenseMode, state.HybridMode
    if type(d) == 'table' and d.value ~= 'None' then return false end
    if type(h) == 'table' then
        if h.auto then return false end                                   -- (Auto puts DT on in content)
        if h.list and h.value ~= h.list[1] then return false end
    end
    return true
end

-- what's wrong now: a list of short texts
function gsd.engage_issues()
    local out = {}
    local content = gsd.content_now and gsd.content_now() or 'None'
    local th = state.TH
    if type(th) == 'table' and th.value == true and not th.auto then
        local tn = target_name()
        if NO_TH[content] then out[#out + 1] = 'Treasure Hunter on in ' .. content .. ' (does nothing here)'
        elseif listed_nm(tn) then out[#out + 1] = 'Treasure Hunter on against ' .. tn end
    end
    if gsd.kiting_by_hand and gsd.kiting_by_hand() then out[#out + 1] = 'Kiting is on (Alt+F10)' end
    if gsd.stop then out[#out + 1] = 'gear swaps stopped (//gs c stop off)' end
    local locked = locked_slots()
    if #locked > 0 then out[#out + 1] = 'locked: ' .. table.concat(locked, ', ') .. ' (//gs enable all)' end
    if gsd.weapons_dw and gsd.weapons_dw() and gsd.can_dual_wield and not gsd.can_dual_wield() then
        out[#out + 1] = (state.Weapons and tostring(state.Weapons.value) or 'weapons') .. ' needs /NIN or /DNC'
    end
    if dt_off(content) then out[#out + 1] = 'damage taken off in ' .. content end
    return out
end

function gsd.engage_check()
    if S().engage_check == false then return end
    local issues = gsd.engage_issues()
    if #issues == 0 then return end
    add_to_chat(167, 'GSD engage check: ' .. table.concat(issues, '; '))
    E.line = table.concat(issues, '; ')
    E.until_at = now() + 10
    gsd.call(gsd.hud_update)
end

gsd.on('status', function(new, old)
    if not is_engaged(new) then E.warned = false return end
    if is_engaged(old) or E.warned then return end
    E.warned = true                                   -- (once per engage)
    gsd.engage_check()
end)

gsd.on('tick', function()
    if E.line and now() >= E.until_at then
        E.line = nil
        gsd.call(gsd.hud_update)
    end
end)

gsd.on('hud', function()
    if E.line then return '\\cs(255,90,90)Check: ' .. E.line .. '\\cr' end
end)

table.insert(gsd.help_lines, 'Engage check: a red warning when you start a fight with Kiting / TH on by hand, swaps stopped, slots locked,')
table.insert(gsd.help_lines, '  a DW weapon set without /NIN or /DNC, or DT off in content (gsd_settings.engage_check = false: off)')
