-- GSD-Include buff watch: one short red line on the box while a buff you keep up all fight is missing ("No food", "No Reraise",
-- "Haste down", "Cocoon down", "Utsusemi 0"). It clears by itself once the buff is back. It only reminds you: it never casts anything.
--   When it shows    while you fight, in content (Sortie, Odyssey ...) or in a party - never in town.
--   What it watches  food, Reraise (only in content), Haste / Protect / Shell (only in a party) and the job's own buffs (BLU Cocoon,
--                    PLD Phalanx, NIN Utsusemi ...: the list below). A job's rules file can give its own list (watch = {...}).
--   //gs c ready     the whole checklist before a pull, and how many Remedies, Echo Drops and Holy Waters you carry.
-- Switches: gsd_settings.watch = false: off.  gsd_settings.watch = {'Food', 'Haste', 'Cocoon'}: your own list instead of the job's.
--           A list entry can also be {label = 'Arts', buffs = {'Light Arts', 'Dark Arts'}, when = 'party'} (when: 'content', 'party' or
--           nil = always; buffs: any of them counts).

local W = {line = nil, next_at = 0}
gsd.watch_state = W
local function now() return os.clock() end
local function S() return gsd.settings or {} end

-- what a name means: the buff(s) the game shows for it, and when it matters (nil: always)
local KNOWN = {
    Food = {buffs = {'Food'}},
    Reraise = {buffs = {'Reraise'}, when = 'content'},
    Haste = {buffs = {'Haste'}, when = 'party'},
    Protect = {buffs = {'Protect'}, when = 'party'},
    Shell = {buffs = {'Shell'}, when = 'party'},
    Refresh = {buffs = {'Refresh'}},
    Phalanx = {buffs = {'Phalanx'}},
    Cocoon = {buffs = {'Defense Boost'}},                 -- (Cocoon shows as Defense Boost)
    Crusade = {buffs = {'Enmity Boost'}},
    Temper = {buffs = {'Multi Strikes'}},
    Composure = {buffs = {'Composure'}},
    Hasso = {buffs = {'Hasso', 'Seigan'}},                -- (Seigan when you tank: either one counts)
    Arts = {buffs = {'Light Arts', 'Dark Arts', 'Addendum: White', 'Addendum: Black'}},
    Afflatus = {buffs = {'Afflatus Solace', 'Afflatus Misery'}},
    Utsusemi = {shadows = true},
}

-- each job's short list: only buffs you keep up the whole fight
local COMMON = {'Food', 'Reraise', 'Haste', 'Protect', 'Shell'}
local JOBS = {
    BLU = {'Refresh', 'Cocoon'},
    PLD = {'Phalanx', 'Crusade', {name = 'Utsusemi', sub = 'NIN'}},
    RUN = {'Phalanx', 'Temper', 'Crusade', {name = 'Utsusemi', sub = 'NIN'}},
    NIN = {'Utsusemi'},
    RDM = {'Composure', 'Refresh', 'Phalanx'},
    SAM = {'Hasso'},
    SCH = {'Arts'},
    WHM = {'Afflatus'},
}

-- the list in use: yours (gsd_settings.watch), the job rules file's (gsd.job.watch), or the defaults above
local function raw_list()
    local w = S().watch
    if w == false then return nil end
    if type(w) == 'table' then return w end
    if type(gsd.job) == 'table' and type(gsd.job.watch) == 'table' then return gsd.job.watch end
    local out = {}
    for _, n in ipairs(COMMON) do out[#out + 1] = n end
    for _, n in ipairs(JOBS[player and player.main_job or ''] or {}) do out[#out + 1] = n end
    return out
end

-- one entry -> {label, buffs, shadows, when}; nil when it doesn't apply to this sub job
local function entry(e)
    if type(e) == 'string' then
        local k = KNOWN[e] or {buffs = {e}}
        return {label = e, buffs = k.buffs, shadows = k.shadows, when = k.when}
    end
    if type(e) ~= 'table' then return nil end
    if e.sub and (player and player.sub_job) ~= e.sub then return nil end
    local name = e.name or e.label or e[1]
    local k = KNOWN[name or ''] or {}
    local buffs = e.buffs or k.buffs or (name and {name}) or nil
    if not buffs and not k.shadows then return nil end
    return {label = e.label or name or tostring(buffs[1]), buffs = buffs, shadows = e.shadows or k.shadows, when = e.when or k.when}
end

function gsd.watch_list()
    local out = {}
    for _, e in ipairs(raw_list() or {}) do
        local x = entry(e)
        if x then out[#out + 1] = x end
    end
    return out
end

-- shadows up: 0 to 4
function gsd.shadows()
    if gsd.buff('Copy Image (4+)') then return 4 end
    if gsd.buff('Copy Image (3)') then return 3 end
    if gsd.buff('Copy Image (2)') then return 2 end
    if gsd.buff('Copy Image') then return 1 end
    return 0
end

local function have(x)
    if x.shadows then return gsd.shadows() > 0 end
    for _, b in ipairs(x.buffs or {}) do if gsd.buff(b) then return true end end
    return false
end

local function missing_text(x)
    if x.shadows then return x.label .. ' 0' end
    if x.label == 'Food' then return 'No food' end
    if x.label == 'Reraise' then return 'No Reraise' end
    return x.label .. ' down'
end

function gsd.in_party()
    if not (windower and windower.ffxi and windower.ffxi.get_party) then return false end
    local ok, p = pcall(windower.ffxi.get_party)
    return ok and type(p) == 'table' and p.p1 ~= nil or false
end

local function in_content() return gsd.content_now and gsd.content_now() ~= 'None' or false end

-- does it matter here: content-only and party-only entries
local function needed(x, content, party)
    if x.when == 'content' then return content end
    if x.when == 'party' then return party end
    return true
end

-- the red line's text, or nil (nothing missing, or not a place it shows)
function gsd.watch_line()
    if S().watch == false or not player or gsd.in_town() then return nil end
    local content, party = in_content(), gsd.in_party()
    if player.status ~= 'Engaged' and not content and not party then return nil end
    local miss = {}
    for _, x in ipairs(gsd.watch_list()) do
        if needed(x, content, party) and not have(x) then miss[#miss + 1] = missing_text(x) end
    end
    if #miss == 0 then return nil end
    return table.concat(miss, ', ')
end

local function refresh()
    local ok, l = pcall(gsd.watch_line)
    if not ok then l = nil end
    if l ~= W.line then
        W.line = l
        gsd.call(gsd.hud_update)
    end
end

gsd.on('tick', function()
    local t = now()
    if t < W.next_at then return end
    W.next_at = t + 1                                 -- (once a second is plenty)
    refresh()
end)
gsd.on('buff', function() W.next_at = 0 end)          -- (a buff came or went: look again at the next tick)
gsd.on('status', function() W.next_at = 0 end)
gsd.on('zone', function() W.next_at = 0 end)
gsd.on('hud', function()
    if W.line then return '\\cs(255,90,90)Buffs down: ' .. W.line .. '\\cr' end
end)

------------------------------------------------------------------------------------------------ //gs c ready
local function count(name)
    local inv = player and player.inventory
    local it = type(inv) == 'table' and inv[name]
    if not it then return 0 end
    if type(it) == 'table' then return tonumber(it.count) or 1 end
    return tonumber(it) or 1
end

function gsd.ready_check()
    local list = S().watch ~= false and gsd.watch_list() or {}
    local content, party = in_content(), gsd.in_party()
    if #list == 0 then gsd.say('ready: no buffs watched (gsd_settings.watch is off)') end
    local bad = 0
    for _, x in ipairs(list) do
        local need = needed(x, content, party)
        local txt
        if x.shadows then
            local n = gsd.shadows()
            txt = n > 0 and ('OK (' .. n .. ' shadow' .. (n > 1 and 's' or '') .. ')') or 'MISSING'
        else
            txt = have(x) and 'OK' or 'MISSING'
        end
        if txt == 'MISSING' and need then bad = bad + 1 end
        if txt == 'MISSING' and not need then txt = 'missing (not needed here: ' .. (x.when == 'content' and 'only in content' or 'only in a party') .. ')' end
        add_to_chat(txt == 'MISSING' and 167 or 122, ('GSD ready:  %-10s %s'):format(x.label, txt))
    end
    gsd.say(('carrying: Remedy %d, Echo Drops %d, Holy Water %d'):format(count('Remedy'), count('Echo Drops'), count('Holy Water')))
    if #list > 0 then
        if bad == 0 then gsd.say('ready: all set') else add_to_chat(167, 'GSD ready: ' .. bad .. ' missing') end
    end
end

gsd.on('command', function(args)
    if (args[1] or ''):lower() == 'ready' then gsd.ready_check() return true end
end)

table.insert(gsd.help_lines, '//gs c ready: buff checklist before a pull (food, Reraise, Haste, job buffs) and your Remedies / Echo Drops / Holy Water')
table.insert(gsd.help_lines, '  Box line "Buffs down: ..." while a buff you keep up is down (fighting, content or party). gsd_settings.watch = false: off')
