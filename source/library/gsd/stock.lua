-- GSD-Include stock: a low-stock warning for your consumables (not just ammo).
-- When Shihei, Echo Drops, Holy Water, Remedy, a Reraise item ... runs low: one chat line and a box tag, e.g. "Low: Shihei 12".
-- Counted from your inventory (where items are used from) when you zone and when a fight ends; each item warns at most once in
-- 5 minutes. It never buys anything: restocking stays with you (or Steward). Bullets and arrows: the COR / RNG ammo warning does those.
-- Ninja tools count for NIN main or sub; a Toolbag counts as 99 tools. The usual items only warn once you have carried some
-- (no nagging about things you never use); items you list yourself warn at 0 too.
-- Switches: gsd_settings.stock = false (all off), or your own amounts: gsd_settings.stock = {Shihei = 30, ['Echo Drops'] = 5,
-- Panacea = false} (false: that item off; the others keep the usual amounts). //gs c stock: every watched item and how many you have.

local S = function() return gsd.settings or {} end

-- warn below this many
local ANYONE = {['Echo Drops'] = 3, Remedy = 3, ['Holy Water'] = 3, Panacea = 2, ['Prism Powder'] = 3, ['Silent Oil'] = 3,
                ['Instant Reraise'] = 2, ['Super Reraiser'] = 2, ['Hi-Reraiser'] = 2, Reraiser = 2}
local NINJA = {Shihei = 20, Inoshishinofuda = 10, Chonofuda = 10, Shikanofuda = 10}
local TOOLBAG = {Shihei = 'Toolbag (Shihe)', Inoshishinofuda = 'Toolbag (Ino)', Chonofuda = 'Toolbag (Cho)', Shikanofuda = 'Toolbag (Shika)'}
local QUIET = 300                                   -- (seconds between two warnings for one item)

gsd.stock = {low = {}, said = {}, carried = {}}

local function now() return os.clock() end

local function inv_count(name)
    local b = player and player.inventory
    local it = type(b) == 'table' and b[name]
    if type(it) == 'table' then return tonumber(it.count) or 0 end
    if it then return 1 end
    return 0
end

-- how many you have: loose ones + 99 a toolbag
function gsd.stock_count(name)
    local n = inv_count(name)
    if TOOLBAG[name] then n = n + 99 * inv_count(TOOLBAG[name]) end
    return n
end

-- {name = {limit, mine}} the items watched now (mine: you listed it)
function gsd.stock_list()
    local cfg = S().stock
    if cfg == false then return {} end
    local out = {}
    for n, v in pairs(ANYONE) do out[n] = {v, false} end
    if (player and (player.main_job == 'NIN' or player.sub_job == 'NIN')) then
        for n, v in pairs(NINJA) do out[n] = {v, false} end
    end
    if type(cfg) == 'table' then
        for n, v in pairs(cfg) do
            if type(n) == 'string' then
                if v == false or v == 0 then out[n] = nil
                elseif tonumber(v) then out[n] = {tonumber(v), true} end
            end
        end
    end
    return out
end

local function bags_read()
    local b = player and player.inventory
    return type(b) == 'table' and next(b) ~= nil
end

-- count everything watched; quiet: only the box changes, no chat. Returns the low list {"Shihei 12", ...}.
function gsd.stock_check(quiet)
    if S().stock == false or not bags_read() then
        if #gsd.stock.low > 0 then gsd.stock.low = {} gsd.call(gsd.hud_update) end
        return {}
    end
    local t, low, say = now(), {}, {}
    local before = table.concat(gsd.stock.low, ',')
    for n, e in pairs(gsd.stock_list()) do
        local have = gsd.stock_count(n)
        if have > 0 then gsd.stock.carried[n] = true end
        if have < e[1] and (have > 0 or e[2] or gsd.stock.carried[n]) then
            low[#low + 1] = n .. ' ' .. have
            if not quiet and t - (gsd.stock.said[n] or -QUIET) >= QUIET then
                gsd.stock.said[n] = t
                say[#say + 1] = n .. ' ' .. have
            end
        end
    end
    table.sort(low)
    table.sort(say)
    gsd.stock.low = low
    if #say > 0 then add_to_chat(167, 'GSD: running low: ' .. table.concat(say, ', ') .. ' (time to restock)') end
    if table.concat(low, ',') ~= before then gsd.call(gsd.hud_update) end
    return low
end

gsd.on('zone', function() gsd.stock_check() end)
gsd.on('status', function(new, old)
    if new == 'Idle' and old == 'Engaged' then gsd.stock_check() end    -- (a fight just ended)
end)
gsd.on('start', function() gsd.stock.first = now() + 10 end)              -- (one look once the bags are read)

-- cheap: a first look 10 s after loading, then (only while the box shows something) a quiet look every 30 s to clear it after you restock
gsd.on('tick', function()
    local st, t = gsd.stock, now()
    if st.first and t >= st.first then
        st.first = nil
        if not bags_read() then st.first = t + 10 return end
        gsd.stock_check()
        st.next = t + 30
        return
    end
    if #st.low == 0 or (st.next or 0) > t then return end
    st.next = t + 30
    gsd.stock_check(true)
end)

gsd.on('hud', function()
    if S().stock == false or #gsd.stock.low == 0 then return nil end
    local l = gsd.stock.low
    if #l <= 4 then return 'Low: ' .. table.concat(l, ', ') end
    return 'Low: ' .. table.concat({l[1], l[2], l[3], l[4]}, ', ') .. ' +' .. (#l - 4) .. ' more'   -- (keeps the box narrow)
end)

gsd.on('command', function(args)
    if (args[1] or ''):lower() ~= 'stock' then return nil end
    if S().stock == false then gsd.say('low-stock warning is off (gsd_settings.stock = false)') return true end
    if not bags_read() then gsd.say("stock: your inventory isn't read yet") return true end
    local parts = {}
    for n, e in pairs(gsd.stock_list()) do parts[#parts + 1] = n .. ' ' .. gsd.stock_count(n) .. '/' .. e[1] end
    table.sort(parts)
    gsd.say('stock (have/warn below): ' .. table.concat(parts, ', '))
    gsd.stock_check(true)
    return true
end)

table.insert(gsd.help_lines, '//gs c stock: your consumables (Shihei, Echo Drops, Reraise items ...) and how many you have; warns when one runs low')
table.insert(gsd.help_lines, '  (gsd_settings.stock = false: off; stock = {Shihei = 30, Panacea = false}: your own amounts)')
