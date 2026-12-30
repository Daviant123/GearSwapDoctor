-- GSD-Include resist memory: remembers which of your spells a monster resisted or was immune to, by the monster's name. When you target
-- that kind of monster again, the box shows a line like "Resists        Sleep: IMMUNE, Gravity resisted 3/4", and Casting's Auto starts
-- on Resistant for it (auto.lua). Reads the game's battle lines only; it never sends anything.
--   Saved for each character in data/gsd/resists_<Name>.lua; the line adds up what all your characters' files remember.
--   //gs c resists                 what your target (or the last one) has resisted, and how many monsters are remembered
--   //gs c resists clear [name]    forget this character's memory (or one monster's)
-- Switches (gsd_settings): resists = false (or resist_memory = false): all off.  resist_auto = false: Casting's Auto isn't told.

local S = function() return gsd.settings or {} end
local function on() return S().resists ~= false and S().resist_memory ~= false end
local function now() return os.time() end           -- (real seconds)

-- res action_messages: resisted (85, 284, Immunobreak 653 / 654), completely resists = immune (655, 656), no effect (75)
local RESIST = {[85] = true, [284] = true, [653] = true, [654] = true}
local IMMUNE = {[655] = true, [656] = true}
local NO_EFFECT = {[75] = true}

gsd.resists = {mine = {}, others = {}, dirty = false, saved_at = 0, read_at = -1000, tick_at = 0, tid = false, tname = nil, line = '',
               who = nil}
local RS = gsd.resists

local function me() return player and player.name end
local function folder() return (windower and windower.addon_path or '') .. 'data/gsd/' end
local function file_of(who) return folder() .. 'resists_' .. tostring(who) .. '.lua' end
local function clean(s) return (tostring(s or ''):gsub('["\\\r\n]', '')) end

local function my_id()
    if player and player.id then return player.id end
    local f = windower and windower.ffxi and windower.ffxi.get_player
    local p = f and f()
    return p and p.id
end
local function monster(id)
    local f = windower and windower.ffxi and windower.ffxi.get_mob_by_id
    local m = f and f(id)
    if type(m) == 'table' and m.is_npc and (m.spawn_type == nil or m.spawn_type == 16) and m.name then return m end
    return nil
end
local function spell_name(id)
    local r = type(gearswap) == 'table' and gearswap.res or rawget(_G, 'res')
    local s = r and r.spells and r.spells[id]
    return s and (s.english or s.en) or nil
end

------------------------------------------------------------------------------------------------ the files
local function read(path)
    local f = io and io.open(path, 'r')
    if not f then return nil end
    local src = tostring(f:read('*a'))
    f:close()
    local t = {}
    for mob, sp, n, r, i, nf in src:gmatch('{"([^"\n]*)", "([^"\n]*)", (%d+), (%d+), (%d+), (%d+)}') do
        t[mob] = t[mob] or {}
        t[mob][sp] = {n = tonumber(n), r = tonumber(r), i = tonumber(i), nf = tonumber(nf)}
    end
    return t
end

function gsd.resists_save()
    RS.dirty = false
    RS.saved_at = now()
    local who = me()
    if not who or not io then return end
    local rows, mobs = {}, {}
    for mob in pairs(RS.mine) do mobs[#mobs + 1] = mob end
    table.sort(mobs)
    for _, mob in ipairs(mobs) do
        local sps = {}
        for sp in pairs(RS.mine[mob]) do sps[#sps + 1] = sp end
        table.sort(sps)
        for _, sp in ipairs(sps) do
            local c = RS.mine[mob][sp]
            rows[#rows + 1] = ('    {"%s", "%s", %d, %d, %d, %d},'):format(clean(mob), clean(sp), c.n, c.r, c.i, c.nf)
        end
    end
    local f = io.open(file_of(who), 'w')
    if not f then return end
    f:write('-- GSD-Include: spells monsters resisted, by monster name: {monster, spell, casts, resisted, immune, no effect}\n'
        .. '-- (made by the library for this character: delete it to forget)\nreturn {\n' .. table.concat(rows, '\n')
        .. (#rows > 0 and '\n' or '') .. '}\n')
    f:close()
end

-- this character's own file, once its name is known
local function load_mine()
    local who = me()
    if not who or RS.who == who then return end
    RS.who = who
    RS.mine = read(file_of(who)) or {}
end

-- the other characters' files: every resists_<Name>.lua in the folder (and your party's names, if the folder can't be listed)
local function read_others()
    RS.read_at = now()
    local who = me()
    local names, seen = {}, {}
    local function add(n) if n and n ~= '' and n ~= who and not seen[n] then seen[n] = true names[#names + 1] = n end end
    local gd = windower and windower.get_dir
    local ok, list = pcall(function() return gd and gd(folder()) end)
    if ok and type(list) == 'table' then
        for _, fname in ipairs(list) do add(tostring(fname):match('^resists_(.+)%.lua$')) end
    end
    local gp = windower and windower.ffxi and windower.ffxi.get_party
    local ok2, party = pcall(function() return gp and gp() end)
    if ok2 and type(party) == 'table' then
        for _, k in ipairs({'p1', 'p2', 'p3', 'p4', 'p5'}) do add(type(party[k]) == 'table' and party[k].name or nil) end
    end
    RS.others = {}
    for _, n in ipairs(names) do RS.others[n] = read(file_of(n)) end
end

------------------------------------------------------------------------------------------------ the line
-- all characters' counts for one monster name: {spell = {n, r, i, nf}}
local function merged(mob)
    local out = {}
    local function add(t)
        for sp, c in pairs((t or {})[mob] or {}) do
            local o = out[sp] or {n = 0, r = 0, i = 0, nf = 0}
            o.n, o.r, o.i, o.nf = o.n + c.n, o.r + c.r, o.i + c.i, o.nf + c.nf
            out[sp] = o
        end
    end
    add(RS.mine)
    for _, t in pairs(RS.others) do add(t) end
    return out
end

-- "Sleep: IMMUNE, Gravity resisted 3/4" for a monster name ('' when nothing worth saying)
function gsd.resists_text(mob)
    if not mob then return '' end
    local items = {}
    for sp, c in pairs(merged(mob)) do
        local landed = c.n - c.r - c.i - c.nf
        if c.i > 0 and landed <= 0 and c.r == 0 then
            items[#items + 1] = {sp .. ': IMMUNE', 2}
        elseif c.r + c.i > 0 then
            items[#items + 1] = {('%s resisted %d/%d'):format(sp, c.r + c.i, c.n), (c.r + c.i) / math.max(1, c.n)}
        elseif c.nf >= 2 and landed <= 0 then
            items[#items + 1] = {sp .. ': no effect', 0}
        end
    end
    table.sort(items, function(a, b) if a[2] ~= b[2] then return a[2] > b[2] end return a[1] < b[1] end)
    local parts = {}
    for i, x in ipairs(items) do parts[i] = x[1] end
    local s = table.concat(parts, ', ')
    if #s > 64 then s = s:sub(1, 61) .. '...' end
    return s
end

-- the target changed (or what it resisted did): the box line, and Casting's Auto on Resistant if it resists a lot
local function refresh(id)
    RS.line = gsd.resists_text(RS.tname)
    if id and RS.tname and S().resist_auto ~= false and gsd.auto and type(gsd.auto.resisted) == 'table' then
        for _, c in pairs(merged(RS.tname)) do
            if c.r >= 2 and c.r / math.max(1, c.n) >= 0.5 then gsd.auto.resisted[id] = now() break end
        end
    end
    if gsd.hud_update then gsd.call(gsd.hud_update) end
end

------------------------------------------------------------------------------------------------ what happens in the game
gsd.on('action', function(act)
    if not on() or type(act) ~= 'table' or act.category ~= 4 then return end
    local id = my_id()
    if not id or act.actor_id ~= id then return end
    local sp = spell_name(act.param)
    if not sp then return end
    load_mine()
    local touched = false
    for _, tg in ipairs(act.targets or {}) do
        local m = monster(tg.id)
        local a = m and (tg.actions or {})[1]
        if a then
            local mob = clean(m.name)
            RS.mine[mob] = RS.mine[mob] or {}
            local c = RS.mine[mob][sp] or {n = 0, r = 0, i = 0, nf = 0}
            c.n = c.n + 1
            if RESIST[a.message] then c.r = c.r + 1
            elseif IMMUNE[a.message] then c.i = c.i + 1
            elseif NO_EFFECT[a.message] then c.nf = c.nf + 1 end
            RS.mine[mob][sp] = c
            RS.dirty = true
            if mob == RS.tname then touched = true end
        end
    end
    if touched then refresh(RS.tid) end
end)

gsd.on('tick', function()
    if not on() then if RS.line ~= '' then RS.line = '' end return end
    local t = os.clock()
    if t - RS.tick_at < 0.5 then return end
    RS.tick_at = t
    load_mine()
    if RS.dirty and now() - RS.saved_at >= 15 then gsd.resists_save() end
    if now() - RS.read_at >= 300 then read_others() end
    local f = windower and windower.ffxi and windower.ffxi.get_mob_by_target
    local m = f and f('t')
    local id = type(m) == 'table' and m.id or nil
    if id == RS.tid then return end
    RS.tid = id
    RS.tname = id and monster(id) and clean(m.name) or nil
    RS.last_name = RS.tname or RS.last_name
    refresh(id)
end)

gsd.on('hud', function()
    if not on() or RS.line == '' then return nil end
    return string.format('%-15s %s', 'Resists', RS.line)
end)

gsd.on('start', function() if on() then load_mine() read_others() end end)
gsd.on('zone', function() if not on() then return end if RS.dirty then gsd.resists_save() end read_others() end)
gsd.on('unload', function() if RS.dirty then gsd.resists_save() end end)

gsd.on('command', function(args)
    if tostring(args[1] or ''):lower() ~= 'resists' then return end
    if not on() then gsd.say('resist memory is off (gsd_settings.resists = false)') return true end
    load_mine()
    if tostring(args[2] or ''):lower() == 'clear' then
        local mob = table.concat(args, ' ', 3)
        if mob ~= '' then
            local hit
            for k in pairs(RS.mine) do if k:lower() == mob:lower() then hit = k end end
            if not hit then gsd.say('resist memory: nothing remembered for ' .. mob .. ' on this character') return true end
            RS.mine[hit] = nil
            gsd.say('resist memory: ' .. hit .. ' forgotten on this character')
        else
            RS.mine = {}
            gsd.say("resist memory: this character's memory cleared (your other characters' files are kept)")
        end
        gsd.resists_save()
        refresh(RS.tid)
        return true
    end
    read_others()
    local n, o = 0, 0
    for _ in pairs(RS.mine) do n = n + 1 end
    local all = {}
    for _, t in pairs(RS.others) do for mob in pairs(t) do all[mob] = true end end
    for _ in pairs(all) do o = o + 1 end
    local mob = RS.tname or RS.last_name
    if mob then
        local s = gsd.resists_text(mob)
        gsd.say(mob .. ': ' .. (s ~= '' and s or 'nothing resisted yet'))
    end
    gsd.say(('resist memory: %d monster(s) on this character, %d in your other characters\' files'):format(n, o))
    return true
end)

table.insert(gsd.help_lines, '//gs c resists: what your target resisted (all your characters remember it) | resists clear [monster]: forget')
table.insert(gsd.help_lines, '  (box line "Resists ..." when you target a monster; gsd_settings.resists = false: off; resist_auto = false:')
table.insert(gsd.help_lines, '  Casting\'s Auto not put on Resistant for monsters that resist you a lot)')
