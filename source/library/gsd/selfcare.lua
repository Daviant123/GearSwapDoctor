-- GSD-Include: Auto Sublimation and Auto Refresh, two lines on the on-screen box (his ask 2026-12-05: "build in an auto use sublimation
-- and all that entails, and an auto refresh into this part. sublimation should be used on its own without monitoring. if the caster is
-- below 70% mp it gets used until it recharges. refresh should cast on self, and have the option to add other people to the refresh list").
--   Sublimation (Scholar, main or sub): started whenever it isn't charging, and its MP taken once it's full and your MP is under 70%;
--     then it waits for its recast and starts again. Click its line (or //gs c sublimation) to turn it off / on.
--   Refresh (Red Mage, main or sub at 41+): your best Refresh on yourself whenever it's not on you, then on the people in your Refresh
--     list when theirs runs out (they must be in your party / alliance and in range). Click its line (or //gs c refresh) to turn it off / on.
--     //gs c refresh add <name> (no name: your target) | remove <name> | list | every <seconds> (how long theirs lasts, 150 at first)
-- Normal game commands only (/ja, /ma), one at a time: never while you cast, run or have Kiting on, never in town, not under Invisible /
-- Sneak, not while asleep / silenced / amnesia. Something that doesn't go off is left alone for a while. Kept per character.

gsd.care = {sub = true, refresh = true, others = {}, every = 150, last = {}, next = 0, sent = nil, skip = {}}

local REFRESHES = {{'Refresh III', 894, 99}, {'Refresh II', 473, 82}, {'Refresh', 109, 41}}   -- (Red Mage levels)
local REFRESH_IDS = {[109] = true, [473] = true, [894] = true}
local SUBLIMATION = 234                     -- (job ability and recast id)
local BUFF = {refresh = 43, sub_on = 187, sub_full = 188}
local SUB_MPP = 70

local function care_file()
    return (windower and windower.addon_path or '') .. 'data/gsd/care_' .. (player and player.name or 'unknown') .. '.lua'
end

function gsd.care_load()
    local f = io and io.open(care_file(), 'r')
    if not f then return end
    local src = tostring(f:read('*a'))
    f:close()
    gsd.care.sub = not src:match('sub%s*=%s*false')
    gsd.care.refresh = not src:match('refresh%s*=%s*false')
    gsd.care.every = tonumber(src:match('every%s*=%s*(%d+)')) or 150
    gsd.care.others = {}
    local list = src:match('others%s*=%s*{([^}]*)}')
    for n in (list or ''):gmatch('"([^"]+)"') do gsd.care.others[#gsd.care.others + 1] = n end
end

function gsd.care_save()
    if not io then return end
    local f = io.open(care_file(), 'w')
    if not f then return end
    local q = {}
    for i, n in ipairs(gsd.care.others) do q[i] = '"' .. n:gsub('"', '') .. '"' end
    f:write(string.format('return {sub = %s, refresh = %s, every = %d, others = {%s}}\n', tostring(gsd.care.sub), tostring(gsd.care.refresh),
        gsd.care.every, table.concat(q, ', ')))
    f:close()
end

------------------------------------------------------------------------------------------------ what you can use
local function me() return windower and windower.ffxi and windower.ffxi.get_player and windower.ffxi.get_player() end

local function has(p, id)
    for _, b in pairs(p and p.buffs or {}) do if b == id then return true end end
    return false
end

local function lv(p, job)
    local m = (p.main_job == job) and (p.main_job_level or 99) or 0
    local s = (p.sub_job == job) and (p.sub_job_level or 0) or 0
    return math.max(m, s)
end

function gsd.can_sublimation(p)
    p = p or me()
    return p ~= nil and lv(p, 'SCH') >= 35
end

-- your best Refresh: learned, and the job for it (Refresh: Red Mage 41, main or sub; Refresh II / III: Red Mage main 82 / 99)
function gsd.refresh_spell(p)
    p = p or me()
    if not p then return nil end
    local known = windower.ffxi.get_spells and windower.ffxi.get_spells() or nil
    for _, r in ipairs(REFRESHES) do
        local ok_lv
        if r[2] == 109 then ok_lv = lv(p, 'RDM') >= r[3]
        else ok_lv = p.main_job == 'RDM' and (p.main_job_level or 99) >= r[3] end
        if ok_lv and (type(known) ~= 'table' or known[r[2]]) then return r[1], r[2] end
    end
    return nil
end

------------------------------------------------------------------------------------------------ the people in your Refresh list
local KEYS = {'p0', 'p1', 'p2', 'p3', 'p4', 'p5', 'a10', 'a11', 'a12', 'a13', 'a14', 'a15', 'a20', 'a21', 'a22', 'a23', 'a24', 'a25'}
local function member(name)
    local party = windower.ffxi.get_party and windower.ffxi.get_party()
    if type(party) ~= 'table' then return nil end
    for _, k in ipairs(KEYS) do
        local m = party[k]
        if type(m) == 'table' and m.name and m.name:lower() == name:lower() then return m end
    end
end

local function in_reach(m)
    return m and (m.hpp or 0) > 0 and type(m.mob) == 'table' and (m.mob.distance or 9999) <= 20.5 ^ 2
end

------------------------------------------------------------------------------------------------ the check, every second
local function blocked(p)
    if p.status ~= 0 and p.status ~= 1 then return true end                -- (resting, dead, on a chocobo, in a cutscene)
    if midaction and midaction() then return true end
    if gsd.in_town and gsd.in_town() then return true end
    if gsd.hold_auto and gsd.hold_auto() then return true end                  -- (running, Kiting on, Sneak / Invisible: core.lua)
    for _, b in ipairs({'sleep', 'petrification', 'stun', 'terror', 'charm'}) do if gsd.buff(b) then return true end end
    return false
end

local function send(cmd, name, now, wait)
    send_command(cmd)
    gsd.care.next = now + wait
    gsd.care.sent = {name = name, t = now}
end

local last_pos
function gsd.care_tick(p, now)
    local c = gsd.care
    if not (c.sub or c.refresh) or not p or not p.vitals then return end
    local mob = windower.ffxi.get_mob_by_target and windower.ffxi.get_mob_by_target('me')
    local moving = mob and last_pos and ((mob.x - last_pos[1]) ^ 2 + (mob.y - last_pos[2]) ^ 2) > 0.04
    last_pos = mob and {mob.x, mob.y} or nil
    if c.sent and now - c.sent.t > 6 then                  -- (sent, never went off: leave it alone for a while)
        c.skip[c.sent.name] = now + 30
        c.sent = nil
    end
    if now < c.next or moving or blocked(p) then return end
    local function free(name) return not (c.skip[name] and c.skip[name] > now) end

    -- Sublimation: charging all the time; its MP taken when it's full and you're under 70%
    if c.sub and gsd.can_sublimation(p) and free('Sublimation') and not (gsd.buff('Amnesia') or gsd.buff('Impairment')) then
        local r = windower.ffxi.get_ability_recasts and windower.ffxi.get_ability_recasts() or {}
        if (r[SUBLIMATION] or 0) == 0 then
            local charging, full = has(p, BUFF.sub_on), has(p, BUFF.sub_full)
            local refreshed = has(p, BUFF.refresh)          -- (Sublimation won't start charging under Refresh: it was sent again and again)
            if (not charging and not full and not refreshed) or (full and (p.vitals.mpp or 100) < SUB_MPP) then
                send('input /ja "Sublimation" <me>', 'Sublimation', now, 2)
                return
            end
        end
    end

    -- Refresh: you first, then your list
    if c.refresh and not (gsd.buff('Silence') or gsd.buff('Mute') or gsd.buff('Omerta')) then
        local spell, id = gsd.refresh_spell(p)
        if not spell then return end
        local recasts = windower.ffxi.get_spell_recasts and windower.ffxi.get_spell_recasts() or {}
        if (recasts[id] or 0) > 0 then return end
        local cost = ({[109] = 40, [473] = 60, [894] = 80})[id]
        if (p.vitals.mp or 0) < cost then return end
        if not has(p, BUFF.refresh) and free('me') then
            send('input /ma "' .. spell .. '" <me>', 'me', now, 6)
            return
        end
        for _, n in ipairs(c.others) do
            local m = member(n)
            if in_reach(m) and free(n:lower()) and now - (c.last[n:lower()] or -9999) >= c.every then
                send('input /ma "' .. spell .. '" ' .. m.name, n:lower(), now, 6)
                return
            end
        end
    end
end

-- a Refresh of yours landed (yours by hand too): its time starts now
local function on_action(a)
    if type(a) ~= 'table' or a.category ~= 4 or not REFRESH_IDS[a.param] then return end
    local p = me()
    if not p or a.actor_id ~= p.id then return end
    for _, t in ipairs(a.targets or {}) do
        local mob = windower.ffxi.get_mob_by_id and windower.ffxi.get_mob_by_id(t.id)
        if mob and mob.name then
            local key = mob.name == p.name and 'me' or mob.name:lower()
            gsd.care.last[key] = os.clock()
            if gsd.care.sent and gsd.care.sent.name == key then gsd.care.sent = nil end
        end
    end
end

-- what we sent went off (GearSwap's precast saw it)
function gsd.care_seen(spell)
    local s = gsd.care.sent
    if not s or not spell then return end
    if spell.english == 'Sublimation' and s.name == 'Sublimation' then gsd.care.sent = nil
    elseif REFRESH_IDS[spell.id or 0] or (spell.english or ''):match('^Refresh') then gsd.care.sent = nil end
end

------------------------------------------------------------------------------------------------ commands and the box
local function say_state()
    local who = #gsd.care.others > 0 and (' (me, ' .. table.concat(gsd.care.others, ', ') .. ')') or ' (me)'
    gsd.say('Sublimation ' .. (gsd.care.sub and 'ON' or 'off') .. ', Refresh ' .. (gsd.care.refresh and 'ON' or 'off') .. who
        .. ', theirs every ' .. gsd.care.every .. ' s')
end

local function onoff(v, cur)
    v = (v or ''):lower()
    if v == 'on' then return true elseif v == 'off' then return false end
    return not cur
end

-- //gs c sublimation [on|off] | //gs c refresh [on|off|add <name>|remove <name>|list|every <s>]; true when it was one of these
function gsd.care_command(args)
    local c = (args[1] or ''):lower()
    local w = (args[2] or ''):lower()
    if c == 'sublimation' or c == 'sub' then
        gsd.care.sub = onoff(w, gsd.care.sub)
        gsd.care.skip = {}
        gsd.say('Auto Sublimation ' .. (gsd.care.sub and 'ON' or 'off'))
    elseif c == 'refresh' then
        if w == 'add' then
            local n = args[3]
            if not n or n == '<t>' then
                local t = windower.ffxi.get_mob_by_target and windower.ffxi.get_mob_by_target('t')
                n = t and t.spawn_type ~= 16 and t.name or nil
            end
            if not n then gsd.say('refresh add <name> (or target the player first)') return true end
            n = n:sub(1, 1):upper() .. n:sub(2)
            for _, o in ipairs(gsd.care.others) do if o:lower() == n:lower() then gsd.say(n .. ' is already in your Refresh list') return true end end
            gsd.care.others[#gsd.care.others + 1] = n
            gsd.say(n .. ' added to your Refresh list')
        elseif w == 'remove' or w == 'del' then
            local n = (args[3] or ''):lower()
            for i = #gsd.care.others, 1, -1 do if gsd.care.others[i]:lower() == n then table.remove(gsd.care.others, i) end end
            gsd.say((args[3] or '?') .. ' is out of your Refresh list')
        elseif w == 'list' then
            say_state()
            return true
        elseif w == 'every' then
            local s = tonumber(args[3])
            if not s or s < 30 then gsd.say('refresh every <seconds> (30 or more)') return true end
            gsd.care.every = math.floor(s)
            gsd.say('Refresh on your list every ' .. gsd.care.every .. ' s')
        else
            gsd.care.refresh = onoff(w, gsd.care.refresh)
            gsd.care.skip = {}
            gsd.say('Auto Refresh ' .. (gsd.care.refresh and 'ON' or 'off'))
        end
    else
        return false
    end
    gsd.care_save()
    gsd.call(gsd.hud_update)
    return true
end

-- the box's lines: only what this job can use
function gsd.care_lines()
    local p = me()
    local out = {}
    if p and gsd.can_sublimation(p) then out[#out + 1] = {care = 'sublimation', label = 'Sublimation'} end
    if p and gsd.refresh_spell(p) then out[#out + 1] = {care = 'refresh', label = 'Refresh'} end
    return out
end

function gsd.care_text(which)
    if which == 'sublimation' then return gsd.care.sub and 'Auto (ON)' or 'off' end
    if not gsd.care.refresh then return 'off' end
    local who = #gsd.care.others > 0 and ('me + ' .. table.concat(gsd.care.others, ', ')) or 'me'
    if #who > 24 then who = 'me + ' .. #gsd.care.others .. ' more' end
    return 'Auto (' .. who .. ')'
end

------------------------------------------------------------------------------------------------ start
local t0 = 0
local function prerender()
    local now = os.clock()
    if now - t0 < 1 then return end
    t0 = now
    gsd.call(gsd.care_tick, me(), now)
end

function gsd.care_start()
    gsd.care_load()
    if (gsd.settings or {}).auto_care == false then gsd.care.sub, gsd.care.refresh = false, false end
    if windower and windower.register_event and not gsd.care.events then
        gsd.care.events = {windower.register_event('prerender', prerender), windower.register_event('action', on_action)}
    end
end
