-- GSD-Include recasts: a small row of countdowns in the on-screen box for the abilities your job cares about, and a 'ready' sound.
--   "Recast: Chain Aff. 0:42  Burst Aff. READY  Efflux 2:10" (red while waiting, green READY). Only abilities / spells you have show.
--   Each job has its own short list below (BLU: Chain Affinity, Burst Affinity, Efflux, Unbridled Learning, Diffusion; COR: Phantom
--   Roll, Random Deal ...). Your own list: gsd_settings.recasts = {'Berserk', 'Warcry', 'Utsusemi: Ni'} (abilities or spells by name).
--   Switches in gsd_settings:
--     recasts = false        no countdown row at all (//gs c recasts off hides it until the next load, on shows it again)
--     chime = false          no sound when one comes back. The sound only plays if you put a .wav file at
--                            Windower\addons\GearSwap\data\gsd\ready.wav (none comes with it; any short .wav works)
--     tp_chime = {1000, 2000, 3000}   a sound when your TP climbs past those (off unless you set it). Plays data\gsd\tp.wav if you put
--                            one there, or else ready.wav.
--   //gs c recasts: every one in chat with its time left.
-- Reads the game's recast timers only (once a second); it never uses an ability for you.

local S = function() return gsd.settings or {} end

-- the abilities each job cares about (names as the game writes them; a name you don't have yet is just left out)
local JOB_LIST = {
    WAR = {'Berserk', 'Warcry', 'Aggressor', 'Restraint'},
    MNK = {'Focus', 'Dodge', 'Chakra', 'Impetus'},
    WHM = {'Divine Seal', 'Devotion', 'Divine Caress'},
    BLM = {'Elemental Seal', 'Mana Wall', 'Cascade'},
    RDM = {'Convert', 'Composure', 'Saboteur'},
    THF = {'Sneak Attack', 'Trick Attack', 'Feint', 'Despoil'},
    PLD = {'Sentinel', 'Rampart', 'Divine Emblem', 'Palisade'},
    DRK = {'Last Resort', 'Souleater', 'Weapon Bash', 'Nether Void'},
    BST = {'Reward', 'Ready', 'Call Beast'},
    BRD = {'Nightingale', 'Troubadour', 'Pianissimo', 'Marcato'},
    RNG = {'Barrage', 'Sharpshot', 'Velocity Shot', 'Double Shot'},
    SAM = {'Meditate', 'Third Eye', 'Sekkanoki', 'Hasso'},
    NIN = {'Utsusemi: San', 'Utsusemi: Ni', 'Yonin', 'Innin'},
    DRG = {'Jump', 'High Jump', 'Spirit Jump', 'Soul Jump'},
    SMN = {'Blood Pact: Rage', 'Blood Pact: Ward', 'Apogee', 'Mana Cede'},
    BLU = {'Chain Affinity', 'Burst Affinity', 'Efflux', 'Unbridled Learning', 'Diffusion'},
    COR = {'Phantom Roll', 'Random Deal', 'Snake Eye', 'Fold'},
    PUP = {'Repair', 'Maintenance', 'Activate', 'Deus Ex Automata'},
    DNC = {'Saber Dance', 'Climactic Flourish', 'Reverse Flourish', 'Presto'},
    SCH = {'Sublimation', 'Enlightenment', 'Modus Veritas'},
    GEO = {'Full Circle', 'Life Cycle', 'Entrust', 'Radial Arcana'},
    RUN = {'Vallation', 'Pflug', 'Valiance', 'Swordplay'},
}

local R = {list = nil, text = '', last = 0, built = 0, ready = {}, hidden = false, tp_last = nil, sound = nil}
gsd.recast_state = R                                -- (for the tests and the curious: what it watches now)

local function on() return S().recasts ~= false and not R.hidden end
local function res() return type(gearswap) == 'table' and gearswap.res or rawget(_G, 'res') end
local function name_of(t) return t and (t.english or t.en or t.name) end

-- "Chain Affinity" -> "Chain Aff." (long names only, so the row stays short)
local function short(n)
    if n:find(':') then return (n:gsub('^Blood Pact', 'BP')) end   -- (Utsusemi: Ni, BP: Rage)
    if #n <= 12 then return n end
    local first, rest = n:match('^(%S+)%s+(.+)$')
    if not first then return n:sub(1, 11) .. '.' end
    local out = {first}
    for w in rest:gmatch('%S+') do out[#out + 1] = #w <= 3 and w or (w:sub(1, 3) .. '.') end
    return table.concat(out, ' ')
end

-- the ids you have now (nil: the game didn't say, then every name counts)
local function have_abilities()
    if not (windower and windower.ffxi and windower.ffxi.get_abilities) then return nil end
    local ok, t = pcall(windower.ffxi.get_abilities)
    if not ok or type(t) ~= 'table' or type(t.job_abilities) ~= 'table' then return nil end
    local have = {}
    for k, v in pairs(t.job_abilities) do if v == true then have[k] = true else have[v] = true end end
    return have
end
local function have_spells()
    if not (windower and windower.ffxi and windower.ffxi.get_spells) then return nil end
    local ok, t = pcall(windower.ffxi.get_spells)
    if ok and type(t) == 'table' then return t end
    return nil
end

-- names -> {label, kind = 'ja' | 'ma', rid}
local function build()
    R.built = os.clock()
    local names = S().recasts
    if type(names) ~= 'table' then names = JOB_LIST[player and player.main_job or ''] or {} end
    local r = res()
    local ja_by = {}
    if r and type(r.job_abilities) == 'table' then
        local want = {}
        for _, n in ipairs(names) do want[tostring(n):lower()] = true end
        for id, a in pairs(r.job_abilities) do
            local n = type(a) == 'table' and name_of(a)
            if n and want[n:lower()] and not ja_by[n:lower()] then ja_by[n:lower()] = a end
        end
    end
    local have, known = have_abilities(), have_spells()
    local list = {}
    for _, n in ipairs(names) do
        n = tostring(n)
        local a = ja_by[n:lower()]
        if a and a.recast_id then
            if not have or have[a.id] then list[#list + 1] = {label = short(name_of(a)), full = name_of(a), kind = 'ja', rid = a.recast_id} end
        else
            local s = gsd.spell_named and gsd.spell_named(n)
            if s and (not known or known[s.id]) then
                list[#list + 1] = {label = short(name_of(s)), full = name_of(s), kind = 'ma', rid = s.recast_id or s.id}
            end
        end
    end
    R.list = list
    return list
end

-- seconds left (abilities come in seconds, spells in sixtieths of a second)
local function left(e, ja, ma)
    if e.kind == 'ja' then return tonumber(ja and ja[e.rid]) or 0 end
    return (tonumber(ma and ma[e.rid]) or 0) / 60
end

local function clock_text(secs)
    secs = math.ceil(secs)
    if secs >= 3600 then return string.format('%d:%02d:%02d', math.floor(secs / 3600), math.floor(secs % 3600 / 60), secs % 60) end
    return string.format('%d:%02d', math.floor(secs / 60), secs % 60)
end

local function sound_file(name)
    local p = (windower and windower.addon_path or '') .. 'data/gsd/' .. name
    local f = io and io.open(p, 'rb')
    if not f then return nil end
    f:close()
    return p
end

local function chime(which)
    if S().chime == false or not (windower and windower.play_sound) then return end
    R.sound = R.sound or {}
    for _, f in ipairs({which, 'ready.wav'}) do
        if R.sound[f] == nil then R.sound[f] = sound_file(f) or false end      -- (looked for once a load)
        if R.sound[f] then pcall(windower.play_sound, R.sound[f]) return end
    end
end

-- the row of text, and a chime for each one that just came back
function gsd.recasts_text()
    if not on() then return '' end
    if not R.list or os.clock() - R.built > 30 then build() end    -- (now and then again: a new sub job, a new ability learned)
    if #R.list == 0 then return '' end
    local ja, ma = {}, {}
    if windower and windower.ffxi then
        if windower.ffxi.get_ability_recasts then local ok, t = pcall(windower.ffxi.get_ability_recasts) if ok and type(t) == 'table' then ja = t end end
        if windower.ffxi.get_spell_recasts then local ok, t = pcall(windower.ffxi.get_spell_recasts) if ok and type(t) == 'table' then ma = t end end
    end
    local parts, lines, back = {}, {}, false
    for i, e in ipairs(R.list) do
        local l = left(e, ja, ma)
        local ready = l <= 0
        if ready and R.ready[e.full] == false then back = true end
        R.ready[e.full] = ready
        parts[#parts + 1] = e.label .. ' ' .. (ready and '\\cs(110,230,110)READY\\cr' or ('\\cs(240,110,110)' .. clock_text(l) .. '\\cr'))
        if #parts == 3 or i == #R.list then
            lines[#lines + 1] = (#lines == 0 and 'Recast: ' or '        ') .. table.concat(parts, '  ')
            parts = {}
        end
    end
    if back then chime('ready.wav') end
    return table.concat(lines, '\n')
end

-- TP chimes: once each time TP climbs past one of the numbers
local function tp_check()
    local marks = S().tp_chime
    if type(marks) ~= 'table' or not player then return end
    local tp = tonumber(player.tp)
    if not tp then return end
    local was = R.tp_last
    R.tp_last = tp
    if not was or tp <= was then return end
    for _, m in ipairs(marks) do
        m = tonumber(m)
        if m and was < m and tp >= m then chime('tp.wav') return end
    end
end

gsd.on('tick', function()
    tp_check()
    if not on() then
        if R.text ~= '' then R.text = '' gsd.call(gsd.hud_update) end
        return
    end
    local t = os.clock()
    if t - R.last < 1 then return end                -- (once a second is plenty)
    R.last = t
    local txt = gsd.recasts_text()
    if txt ~= R.text then
        R.text = txt
        gsd.call(gsd.hud_update)                     -- (only when the row changed)
    end
end)

gsd.on('hud', function()
    if not on() or R.text == '' then return nil end
    return R.text
end)

gsd.on('zone', function() R.list = nil R.ready = {} end)

gsd.on('command', function(args)
    if (args[1] or ''):lower() ~= 'recasts' then return nil end
    local w = (args[2] or ''):lower()
    if w == 'off' then R.hidden = true R.text = '' gsd.call(gsd.hud_update) gsd.say('recast row hidden (//gs c recasts on: back)') return true end
    if w == 'on' then
        R.hidden = false R.last = 0
        if S().recasts == false then gsd.say('the recast row is off in your file (gsd_settings.recasts = false)') return true end
        gsd.say('recast row shown')
        return true
    end
    if S().recasts == false then gsd.say('the recast row is off (gsd_settings.recasts = false)') return true end
    build()
    if #R.list == 0 then gsd.say('no abilities to watch for this job (gsd_settings.recasts = {...} names your own)') return true end
    local ja, ma = {}, {}
    if windower and windower.ffxi then
        ja = windower.ffxi.get_ability_recasts and windower.ffxi.get_ability_recasts() or {}
        ma = windower.ffxi.get_spell_recasts and windower.ffxi.get_spell_recasts() or {}
    end
    for _, e in ipairs(R.list) do
        local l = left(e, ja, ma)
        gsd.say(e.full .. ': ' .. (l <= 0 and 'ready' or clock_text(l)))
    end
    return true
end)

table.insert(gsd.help_lines, '//gs c recasts: your job\'s ability timers in chat | recasts off / on: hide / show the Recast row in the box')
table.insert(gsd.help_lines, '  gsd_settings.recasts = {\'Berserk\', ...} your own list, = false: no row; chime = false: no ready sound (needs')
table.insert(gsd.help_lines, '  data\\gsd\\ready.wav); tp_chime = {1000, 2000, 3000}: a sound at those TP')
