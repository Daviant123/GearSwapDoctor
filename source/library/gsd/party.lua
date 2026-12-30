-- GSD-Include party: a status line about your other characters, in each window's box (2026-12-30).
--
-- Each of your characters' GearSwap tells the others (your own game windows on this PC, through Windower's IPC: not a game packet)
-- its name, job, TP, HP %, MP %, mode, the buffs it is missing (when the watch module is there) and a few things ready to use (when the
-- recasts module is there). Every box then shows the others in one or two lines, like
--     Party: Alpha RDM TP 1450 | Beta BRD TP 300 HP 82% no Haste
-- Display only: it never presses anything. A character that stops talking for 10 s (logged off, file unloaded) leaves the line.
-- Sends at most every 2 s and only when something changed (plus a short "still here" every 5 s so the others keep showing it).
-- Off by default (Vanguard Control already shows HP / TP on the desktop): gsd_settings.party_line = true turns it on,
-- //gs c partyline turns it on / off for now. gsd_settings.party_line = false: off.

gsd.party = {others = {}, last_msg = nil, last_send = -99, last_beat = -99, last_clean = 0, dirty = false}
local P = gsd.party
local TAG = 'gsd1'
local SEND_GAP, BEAT, STALE = 2, 5, 10            -- (seconds)

local function now() return os.clock() end

function gsd.party_on()
    if P.on ~= nil then return P.on end             -- (//gs c partyline picked it by hand)
    return (gsd.settings or {}).party_line == true
end

local function clean(s)                            -- (no separators inside a field)
    return (tostring(s or ''):gsub('[|\n]', ' '))
end

-- a list or a string from another module, as one short text ("Haste,Refresh")
local function short_list(v, most)
    if type(v) == 'string' then return v end
    if type(v) ~= 'table' then return '' end
    local out = {}
    for _, x in ipairs(v) do
        if #out >= most then break end
        if type(x) == 'table' then x = x.name or x.english or x[1] end
        if x ~= nil then out[#out + 1] = tostring(x) end
    end
    return table.concat(out, ',')
end

local function optional(fn, most)
    if type(fn) ~= 'function' then return '' end
    local ok, v = pcall(fn)
    if not ok then return '' end
    return short_list(v, most)
end

-- this character's line, or nil while the game hasn't given us a name yet
function gsd.party_message()
    if not player or not player.name or player.name == '' then return nil end
    local mpp = ''
    if (tonumber(player.max_mp) or 1) > 0 and player.mpp then mpp = tostring(math.floor(tonumber(player.mpp) or 0)) end
    local mode = ''
    local om = state and state.OffenseMode
    if type(om) == 'table' and om.value ~= nil and om.value ~= 'Normal' then mode = tostring(om.value) end
    local f = {TAG, player.name, player.main_job or '', math.floor(tonumber(player.tp) or 0),
               math.floor(tonumber(player.hpp) or 100), mpp, mode,
               optional(gsd.watch_missing, 3), optional(gsd.recasts_ready, 2)}
    for i = 2, #f do f[i] = clean(f[i]) end
    return table.concat(f, '|')
end

local function send(msg)
    if windower and type(windower.send_ipc_message) == 'function' then pcall(windower.send_ipc_message, msg) end
end

-- a line from another window (anything not ours is ignored)
function gsd.party_receive(msg)
    if type(msg) ~= 'string' or msg:sub(1, #TAG + 1) ~= TAG .. '|' then return end
    local f = {}
    for part in (msg .. '|'):gmatch('([^|]*)|') do f[#f + 1] = part end
    local name = f[2]
    if not name or name == '' or (player and name == player.name) then return end
    if f[3] == 'bye' then
        if P.others[name] then P.others[name] = nil P.dirty = true end
        return
    end
    P.others[name] = {name = name, job = f[3] or '', tp = tonumber(f[4]), hpp = tonumber(f[5]), mpp = tonumber(f[6]),
                      mode = f[7] or '', missing = f[8] or '', ready = f[9] or '', at = now()}
    P.dirty = true
end

local function one(o)
    local t = o.name .. ' ' .. o.job .. ' TP ' .. tostring(o.tp or 0)
    if o.mode ~= '' then t = t .. ' ' .. o.mode end
    if o.hpp and o.hpp < 100 then t = t .. ' HP ' .. o.hpp .. '%' end
    if o.mpp and o.mpp < 100 then t = t .. ' MP ' .. o.mpp .. '%' end
    if o.missing ~= '' then t = t .. ' no ' .. o.missing end
    if o.ready ~= '' then t = t .. ' ' .. o.ready .. ' ready' end
    return t
end

-- the box's lines (one or two), or nil when there is nobody to show
function gsd.party_text()
    if not gsd.party_on() then return nil end
    local names = {}
    local t = now()
    for name, o in pairs(P.others) do
        if t - (o.at or 0) <= STALE then names[#names + 1] = name end
    end
    if #names == 0 then return nil end
    table.sort(names)
    local lines, cur = {}, 'Party: '
    for _, name in ipairs(names) do
        local seg = one(P.others[name])
        if cur == 'Party: ' then cur = cur .. seg
        elseif #cur + 3 + #seg <= 78 then cur = cur .. ' | ' .. seg
        else lines[#lines + 1] = cur cur = '       ' .. seg end
    end
    lines[#lines + 1] = cur
    for i = 1, #lines do if #lines[i] > 78 then lines[i] = lines[i]:sub(1, 75) .. '...' end end
    if #lines > 2 then lines = {lines[1], (#lines[2] > 74 and lines[2]:sub(1, 74) or lines[2]) .. ' ...'} end
    return table.concat(lines, '\n')
end

-- about 4 times a second: send when changed (2 s apart at most), a still-here every 5 s, drop the silent ones
function gsd.party_tick()
    if not gsd.party_on() then return end
    local t = now()
    if t - P.last_send >= SEND_GAP then
        local msg = gsd.party_message()
        if msg and (msg ~= P.last_msg or t - P.last_beat >= BEAT) then
            send(msg)
            P.last_msg, P.last_send, P.last_beat = msg, t, t
        end
    end
    if t - P.last_clean >= 1 then
        P.last_clean = t
        for name, o in pairs(P.others) do
            if t - (o.at or 0) > STALE then P.others[name] = nil P.dirty = true end
        end
    end
    if P.dirty then
        P.dirty = false
        if type(gsd.hud_update) == 'function' then pcall(gsd.hud_update) end
    end
end

local function bye()
    if player and player.name then send(TAG .. '|' .. clean(player.name) .. '|bye') end
end

gsd.on('start', function()
    if windower and type(windower.register_event) == 'function' and not P.event then
        P.event = windower.register_event('ipc message', function(msg) pcall(gsd.party_receive, msg) end)
    end
end)
gsd.on('tick', gsd.party_tick)
gsd.on('hud', gsd.party_text)
gsd.on('unload', function() if gsd.party_on() then bye() end end)
gsd.on('command', function(args)
    if not args or tostring(args[1] or ''):lower() ~= 'partyline' then return nil end
    local a = tostring(args[2] or ''):lower()
    if a == 'on' then P.on = true elseif a == 'off' then P.on = false else P.on = not gsd.party_on() end
    if P.on then
        P.last_send, P.last_msg = -99, nil         -- (tell the others right away)
    else
        bye()
    end
    P.dirty = true
    gsd.say('party line ' .. (P.on and 'on: your other windows show here' or 'off'))
    return true
end)

table.insert(gsd.help_lines, '  //gs c partyline [on|off]: your other characters (TP, HP, MP, missing buffs) in the box; display only')
table.insert(gsd.help_lines, '    (gsd_settings.party_line = true: on at load; off by default)')
