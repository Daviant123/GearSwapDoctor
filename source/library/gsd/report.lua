-- GSD-Include fight report: after a fight, a short chat report of your weapon skills by the set that did them ("Savage Blade: WS 38.2k
-- avg x21, WS.Acc 33.0k x9"), how long Haste, Aftermath, Berserk, March ... stayed up while you fought, and the kill time. Lets you see
-- whether a set (or a Doctor suggestion) really helped. Reads the game's battle lines only; it never sends anything.
--   A fight: from Engaged until you are not engaged any more (Idle, dead, zoned). Short fights with no weapon skill aren't counted.
--   //gs c report          the last fight and the totals since loading (every fight's weapon skills, uptime, average kill time)
--   //gs c report clear    start the totals again
-- Switches (gsd_settings): report = false: all off.  report_auto = true: a short report by itself after each fight (off: only //gs c report).
--   report_buffs = {'Haste', 'Aftermath', ...}: the buffs whose uptime is shown (an "Aftermath: Lv.3" counts as Aftermath).
-- (This is the in-game chat report; the Doctor's own fights log, gsd_features.lua -> gsd_fights_<Name>.csv, is a separate thing.)

local S = function() return gsd.settings or {} end
local function on() return S().report ~= false end
local function now() return os.time() end           -- (real seconds)

local DEFAULT_BUFFS = {'Haste', 'Aftermath', 'Berserk', 'March', 'Minuet', 'Madrigal', 'Warcry', 'Aggressor', 'Hasso', 'Last Resort'}
local WS_HIT = {[185] = true, [187] = true, [197] = true}      -- (res action_messages: damage, HP drained, resisted but damage)
local WS_MISS = {[188] = true}
local MIN_FIGHT = 5                                             -- (seconds: shorter fights with no weapon skill are dropped)

gsd.report = {fight = nil, last = nil, pend = nil, seen = nil, last_tick = 0}
local R = gsd.report
local function new_totals() return {fights = 0, secs = 0, ws = {}, up = {}} end
R.session = new_totals()

local function buffs()
    local l = S().report_buffs
    return type(l) == 'table' and l or DEFAULT_BUFFS
end
-- which watched buff a buff name counts as ("Aftermath: Lv.3" -> Aftermath), or nil
local function group_of(name)
    local n = tostring(name or ''):lower()
    for _, g in ipairs(buffs()) do
        local gl = tostring(g):lower()
        if n == gl or n:sub(1, #gl + 1) == gl .. ':' then return g end
    end
    return nil
end

local function my_id()
    if player and player.id then return player.id end
    local f = windower and windower.ffxi and windower.ffxi.get_player
    local p = f and f()
    return p and p.id
end
local function mob_name(id)
    local f = windower and windower.ffxi and (id and windower.ffxi.get_mob_by_id or windower.ffxi.get_mob_by_target)
    local ok, m = pcall(function() return f and f(id or 't') end)
    return ok and type(m) == 'table' and m.name or nil
end
local function ws_name(id)
    local r = type(gearswap) == 'table' and gearswap.res or rawget(_G, 'res')
    local w = r and r.weapon_skills and r.weapon_skills[id]
    return w and (w.english or w.en) or nil
end

------------------------------------------------------------------------------------------------ fights
local function start_fight()
    local f = {start = now(), mob = mob_name(), ws = {}, up = {}, open = {}, count = {}}
    -- buffs already on when the fight starts (a buff can be on more than once: two Marches)
    local seen = {}
    for k, v in pairs(type(buffactive) == 'table' and buffactive or {}) do
        if type(k) == 'string' and v then
            local lk = k:lower()
            seen[lk] = math.max(seen[lk] or 0, tonumber(v) or 1)
        end
    end
    for k, c in pairs(seen) do
        local g = group_of(k)
        if g then f.count[g] = (f.count[g] or 0) + c end
    end
    for g, c in pairs(f.count) do if c > 0 then f.open[g] = f.start end end
    R.fight = f
end

local function add_ws(bucket, ws, set, d)
    bucket[ws] = bucket[ws] or {}
    local s = bucket[ws][set]
    if not s then s = {n = 0, total = 0, miss = 0} bucket[ws][set] = s end
    s.n, s.total, s.miss = s.n + d.n, s.total + d.total, s.miss + d.miss
end

local function end_fight()
    local f = R.fight
    R.fight = nil
    if not f then return end
    local t = now()
    f.secs = math.max(0, t - f.start)
    for g, since in pairs(f.open) do f.up[g] = (f.up[g] or 0) + (t - since) end
    f.open = {}
    local any_ws = next(f.ws) ~= nil
    if f.secs < MIN_FIGHT and not any_ws then return end
    R.last = f
    local s = R.session
    s.fights, s.secs = s.fights + 1, s.secs + f.secs
    for g, secs in pairs(f.up) do s.up[g] = (s.up[g] or 0) + secs end
    for ws, by in pairs(f.ws) do
        for set, d in pairs(by) do if type(d) == 'table' then add_ws(s.ws, ws, set, d) end end
    end
    if S().report_auto == true and (any_ws or f.secs >= 20) then gsd.report_print(true) end   -- (off unless asked: no chat lines after every kill)
end

------------------------------------------------------------------------------------------------ text
local function clock(secs)
    secs = math.floor(secs or 0)
    if secs >= 3600 then return ('%d:%02d:%02d'):format(math.floor(secs / 3600), math.floor(secs % 3600 / 60), secs % 60) end
    return ('%d:%02d'):format(math.floor(secs / 60), secs % 60)
end
local function dmg(v)
    if v >= 1000 then return ('%.1fk'):format(v / 1000) end
    return tostring(math.floor(v + 0.5))
end
-- a set's name, short: sets.precast.WS["Savage Blade"].Acc -> WS.Acc
local function short_set(set, ws)
    local s = tostring(set or '?'):gsub('^sets%.precast%.', '')
    local esc = tostring(ws):gsub('%p', '%%%0')
    s = s:gsub('^WS%["' .. esc .. '"%]', 'WS')
    if #s > 30 then s = s:sub(1, 27) .. '...' end
    return s
end
local function ws_lines(bucket)
    local out, names = {}, {}
    for ws in pairs(bucket) do names[#names + 1] = ws end
    table.sort(names)
    for _, ws in ipairs(names) do
        local parts, sets_ = {}, {}
        for set, d in pairs(bucket[ws]) do if type(d) == 'table' then sets_[#sets_ + 1] = {set, d} end end
        table.sort(sets_, function(a, b) return a[2].n > b[2].n end)
        for i, x in ipairs(sets_) do
            local d = x[2]
            local hits = d.n - d.miss
            local avg = hits > 0 and d.total / hits or 0
            local p = ('%s %s%s x%d'):format(short_set(x[1], ws), dmg(avg), i == 1 and ' avg' or '', d.n)
            if d.miss > 0 then p = p .. (' (%d missed)'):format(d.miss) end
            parts[#parts + 1] = p
        end
        out[#out + 1] = '  ' .. ws .. ': ' .. table.concat(parts, ', ')
    end
    return out
end
local function up_line(up, secs)
    if not secs or secs <= 0 then return nil end
    local parts = {}
    for _, g in ipairs(buffs()) do
        local u = up[g]
        if u and u > 0 then parts[#parts + 1] = ('%s %d%%'):format(g, math.min(100, math.floor(u * 100 / secs + 0.5))) end
    end
    if #parts == 0 then return nil end
    return '  Buffs up: ' .. table.concat(parts, ', ')
end

-- the report in chat; short = only the last fight (after a fight, by itself)
function gsd.report_print(short)
    local f = R.last
    if f then
        add_to_chat(122, ('GSD fight report: %s, kill time %s'):format(f.mob or 'the last fight', clock(f.secs)))
        for _, l in ipairs(ws_lines(f.ws)) do add_to_chat(122, l) end
        local u = up_line(f.up, f.secs)
        if u then add_to_chat(122, u) end
    elseif not short then
        gsd.say('fight report: no fight yet since loading (a fight: from Engaged until you are not engaged)')
    end
    if short then return end
    local s = R.session
    if s.fights == 0 then return end
    add_to_chat(122, ('GSD since loading: %d fight(s), %s engaged, %s a fight on average'):format(s.fights, clock(s.secs),
        clock(s.secs / s.fights)))
    for _, l in ipairs(ws_lines(s.ws)) do add_to_chat(122, l) end
    local u = up_line(s.up, s.secs)
    if u then add_to_chat(122, u) end
end

------------------------------------------------------------------------------------------------ what happens in the game
-- the weapon skill set: the first set worn after rules.lua noted a weapon skill at precast
gsd.on('worn', function()
    if not on() then return end
    local w = gsd.last_ws
    if type(w) ~= 'table' or w == R.seen then return end
    local set = gsd.now_set or ''
    if not set:find('precast') then return end          -- (the weapon skill was stopped before its set went on)
    R.seen = w
    R.pend = {name = w.name, set = set, at = now()}
end)

gsd.on('action', function(act)
    if not on() or type(act) ~= 'table' or act.category ~= 3 then return end
    local me = my_id()
    if not me or act.actor_id ~= me then return end
    local tg = (act.targets or {})[1]
    local a = tg and (tg.actions or {})[1]
    if not a then return end
    local miss = WS_MISS[a.message]
    if not miss and not WS_HIT[a.message] then return end       -- (no effect, a weapon skill on yourself ...)
    local p = R.pend
    local ws = ws_name(act.param) or (p and p.name)
    if not ws then return end
    local set = '(set unknown)'
    if p and p.name == ws and now() - p.at < 15 then set = p.set end
    R.pend = nil
    local d = {n = 1, total = miss and 0 or (tonumber(a.param) or 0), miss = miss and 1 or 0}
    if R.fight then
        add_ws(R.fight.ws, ws, set, d)
        if not R.fight.mob then R.fight.mob = mob_name(tg.id) end
    else
        add_ws(R.session.ws, ws, set, d)                   -- (a weapon skill while not engaged: only in the totals)
    end
end)

gsd.on('buff', function(name, gain)
    local f = R.fight
    if not on() or not f then return end
    local g = group_of(name)
    if not g then return end
    local c = f.count[g] or 0
    if gain then
        c = c + 1
        if c == 1 and not f.open[g] then f.open[g] = now() end
    else
        c = math.max(0, c - 1)
        if c == 0 and f.open[g] then f.up[g] = (f.up[g] or 0) + (now() - f.open[g]) f.open[g] = nil end
    end
    f.count[g] = c
end)

gsd.on('status', function(new, old)
    if not on() then return end
    if new == 'Engaged' then
        if not R.fight then start_fight() end
    elseif R.fight then
        end_fight()
    end
end)

-- (also from the tick: a status change GearSwap didn't pass on, or loading while already engaged)
gsd.on('tick', function()
    if not on() then return end
    local t = os.clock()
    if t - R.last_tick < 1 then return end
    R.last_tick = t
    local st = player and player.status
    if not st then return end
    if st == 'Engaged' and not R.fight then start_fight()
    elseif st ~= 'Engaged' and R.fight then end_fight() end
end)

gsd.on('zone', function() if R.fight then end_fight() end end)

gsd.on('command', function(args)
    if tostring(args[1] or ''):lower() ~= 'report' then return end
    if not on() then gsd.say('the fight report is off (gsd_settings.report = false)') return true end
    if tostring(args[2] or ''):lower() == 'clear' then
        R.session, R.last = new_totals(), nil
        gsd.say('fight report: totals cleared')
        return true
    end
    gsd.report_print(false)
    return true
end)

table.insert(gsd.help_lines, '//gs c report: the last fight (weapon skills by set, buff uptime, kill time) and the totals since loading')
table.insert(gsd.help_lines, '  //gs c report clear: start the totals again (gsd_settings.report = false: off; report_auto = true: a report after each fight)')
