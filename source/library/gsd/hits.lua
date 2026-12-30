-- GSD-Include hits: "what hit me" and a death recap, with the set you were wearing (2026-12-30).
--
-- Every hit a monster lands on you (melee, TP moves, spells) is kept for about 15 s, with the set you had on and your damage taken /
-- defense modes. When you die, or when you type //gs c hits, the last 6 show in chat, e.g.
--   -1,820 Hurricane Wing (TP move, Vulture), in sets.engaged.Normal, DT mode off
-- A TP move or spell that hits you 3 times while you are in a set without damage taken gets a hint: //gs c alert add <move>.
-- Each death's recap is kept in data/gsd/hits_<Name>.txt (the last 5), for GearSwap Doctor to read. Read only: it sends nothing.
-- Switch (gsd_settings): recap = false: off.

gsd.hits = {list = {}, count = {}, hinted = {}, deaths = nil}
local H = gsd.hits

local KEEP_FOR, SHOW, HINT_AT = 15, 6, 3
local MELEE_HIT = {[1] = 'melee', [67] = 'critical hit'}
local DAMAGE = {[2] = true, [185] = true, [187] = true, [227] = true, [252] = true, [264] = true}   -- (takes damage, drained, magic burst)

local function on() return (gsd.settings or {}).recap ~= false end
local function now() return os.clock() end
local function res()
    local r = type(gearswap) == 'table' and gearswap.res or rawget(_G, 'res')
    return type(r) == 'table' and r or nil
end
local function my_id()
    if player and player.id then return player.id end
    local f = windower and windower.ffxi and windower.ffxi.get_player
    local p = f and f()
    return p and p.id
end
local function mob(id)
    local f = windower and windower.ffxi and windower.ffxi.get_mob_by_id
    return f and id and f(id) or nil
end
local function mode(name)
    local m = state and state[name]
    if type(m) ~= 'table' or m.value == nil then return nil end
    return tostring(m.value)
end
local function comma(n)
    local s = tostring(math.floor(n))
    while true do
        local k
        s, k = s:gsub('^(%d+)(%d%d%d)', '%1,%2')
        if k == 0 then return s end
    end
end

-- in damage taken gear? (the set's name, the Damage taken mode or a defense mode says so)
local function dt_on(h)
    local s = tostring(h.set or ''):lower()
    if s:find('dt') or s:find('defense') or s:find('meva') then return true end
    if h.hyb and h.hyb:lower():find('dt') then return true end
    return h.def ~= nil and h.def ~= 'None'
end
local function modes_text(h)
    if h.def and h.def ~= 'None' then return 'defense ' .. h.def end
    if h.hyb and h.hyb:lower():find('dt') then return 'DT mode ' .. h.hyb end
    return 'DT mode off'
end

------------------------------------------------------------------------------------------------ a hit
local function add(h)
    local list = H.list
    list[#list + 1] = h
    while #list > 40 or (list[1] and h.t - list[1].t > KEEP_FOR) do table.remove(list, 1) end   -- (only the last 15 s of hits)
    if h.kind == 'melee' or h.kind == 'critical hit' or dt_on(h) then return end
    local k = h.name:lower()
    H.count[k] = (H.count[k] or 0) + 1
    if H.count[k] >= HINT_AT and not H.hinted[k] and not (gsd.alert_listed and gsd.alert_listed(h.name)) then
        H.hinted[k] = true
        gsd.say(h.name .. ' hit you ' .. H.count[k] .. ' times outside your damage taken gear: add it to your warning list? '
                .. '//gs c alert add ' .. h.name)
    end
end

function gsd.hits_action(act)
    if not on() or type(act) ~= 'table' then return end
    local cat = act.category
    if cat ~= 1 and cat ~= 11 and cat ~= 4 then return end
    local me = my_id()
    if not me or act.actor_id == me then return end
    local mine
    for _, tg in ipairs(act.targets or {}) do if tg.id == me then mine = tg break end end
    if not mine then return end
    local m = mob(act.actor_id)
    if not (m and m.is_npc and m.spawn_type == 16) then return end
    local name, kind
    if cat == 11 or cat == 4 then
        local r = res()
        local list = cat == 11 and r and r.monster_abilities or r and r.spells
        local move = type(list) == 'table' and list[act.param]
        name = move and (move.en or move.english) or ((cat == 11 and 'TP move ' or 'spell ') .. tostring(act.param))
        kind = cat == 11 and 'TP move' or 'magic'
    end
    local t = now()
    for _, a in ipairs(mine.actions or {}) do
        local dmg, k, n = nil, kind, name
        if cat == 1 then
            k = MELEE_HIT[a.message]
            n = k
            dmg = k and tonumber(a.param)
        elseif DAMAGE[a.message] then
            dmg = tonumber(a.param)
        end
        if k and (cat ~= 1 or dmg) then
            add({t = t, name = n, kind = k, dmg = dmg, from = m.name or '?', set = gsd.now_set or '', hyb = mode('HybridMode'),
                 def = mode('DefenseMode')})
        end
    end
end

------------------------------------------------------------------------------------------------ the recap
function gsd.hits_lines()
    local list, out, total = {}, {}, 0
    local t = now()
    for _, h in ipairs(H.list) do if t - h.t <= KEEP_FOR then list[#list + 1] = h end end   -- (older hits aren't what hit you now)
    local first = math.max(1, #list - SHOW + 1)
    for i = first, #list do
        local h = list[i]
        total = total + (h.dmg or 0)
        local amount = h.dmg and ('-' .. comma(h.dmg)) or 'no damage'
        local what = h.name .. ' (' .. h.kind .. ', ' .. h.from .. ')'
        if h.kind == 'melee' or h.kind == 'critical hit' then what = h.kind .. ' (' .. h.from .. ')' end
        out[#out + 1] = amount .. ' ' .. what .. ', in ' .. (h.set ~= '' and h.set or '?') .. ', ' .. modes_text(h)
    end
    return out, total
end

local function log_death(lines)
    if not io then return end
    local who = player and player.name or 'unknown'
    local file = (windower and windower.addon_path or '') .. 'data/gsd/hits_' .. who .. '.txt'
    if not H.deaths then                       -- (first death since loading: the file's deaths first, GearSwap reloads on every job change)
        H.deaths = {}
        local f = io.open(file, 'r')
        if f then
            local cur
            for l in f:lines() do
                local when, area = l:match('^== died (.-) in (.*)$')
                if when then cur = {when = when, area = area, lines = {}} table.insert(H.deaths, cur)
                elseif cur then table.insert(cur.lines, l) end
            end
            f:close()
        end
    end
    table.insert(H.deaths, {when = os.date and os.date('%Y-%m-%d %H:%M:%S') or '?', area = world and world.area or '?', lines = lines})
    while #H.deaths > 5 do table.remove(H.deaths, 1) end
    local f = io.open(file .. '.tmp', 'w')
    if not f then return end
    for _, d in ipairs(H.deaths) do
        f:write('== died ' .. d.when .. ' in ' .. tostring(d.area) .. '\n')
        for _, l in ipairs(d.lines) do f:write(l .. '\n') end
    end
    f:close()
    if not os.rename(file .. '.tmp', file) then os.remove(file) os.rename(file .. '.tmp', file) end
end

function gsd.hits_recap(died)
    local lines, total = gsd.hits_lines()
    if #lines == 0 then
        gsd.say(died and 'you died: no monster hit you in the last 15 s' or 'no monster has hit you lately')
        return
    end
    gsd.say((died and 'you died. ' or '') .. 'Last hits on you (' .. comma(total) .. ' damage):')
    for _, l in ipairs(lines) do gsd.say('  ' .. l) end
    if died then log_death(lines) end
end

gsd.on('action', function(act) gsd.hits_action(act) end)
gsd.on('status', function(new)
    if on() and (new == 'Dead' or new == 'Engaged dead') then gsd.hits_recap(true) H.list = {} end
end)
gsd.on('zone', function() H.count, H.hinted = {}, {} end)
gsd.on('command', function(args)
    local c = tostring(args and args[1] or ''):lower()
    if c ~= 'hits' then return nil end
    if not on() then gsd.say('the hit recap is off (gsd_settings.recap = false)') return true end
    if (args[2] or '') == 'clear' then H.list = {} gsd.say('hit list cleared') return true end
    gsd.hits_recap(false)
    return true
end)

table.insert(gsd.help_lines, '//gs c hits: the last hits monsters landed on you, with the set you wore (also shown when you die)')
table.insert(gsd.help_lines, '  (gsd_settings.recap = false: off; each death is kept in data/gsd/hits_<Name>.txt)')
