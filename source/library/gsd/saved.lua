-- GSD-Include saved: save what you are wearing into a set, without opening the .lua (2026-12-30).
--
-- Put the new piece on by hand, then:
--   //gs c diff Idle              slot by slot, what the set names and what you wear (augments too, when the game gives them)
--   //gs c saveset Idle           the before / after list; //gs c saveset confirm within 60 s saves it
--   //gs c saveset Idle all       ...also the slots the set leaves free (weapons only if the set already names them)
--   //gs c saveset list           what you have saved          //gs c saveset clear Idle (or clear all): back to the job file's pieces
-- Set names: Idle, Engaged, idle.DT, engaged.Acc, precast.WS["Savage Blade"], sets.midcast.Cure ... (any case).
-- The change goes to data\<Name>_<JOB>_saved.lua (one file a character and job; the old one is copied to data\gsd\backup first) and on
-- itself at once. At every load it is put back on top of your sets. Your job file is never written: GearSwap Doctor can merge the
-- change into it properly after your click. A set made from this one with set_combine in your file (idle.DT from idle) keeps the old piece.
-- gsd_settings.saveset = false: off (no diff / saveset, and the saved file is not read).

local SLOTS = {'main', 'sub', 'range', 'ammo', 'head', 'neck', 'ear1', 'ear2', 'body', 'hands', 'ring1', 'ring2', 'back', 'waist',
               'legs', 'feet'}
local ALIASES = {ear1 = {'left_ear', 'lear'}, ear2 = {'right_ear', 'rear'}, ring1 = {'left_ring', 'lring'},
                 ring2 = {'right_ring', 'rring'}, range = {'ranged'}}
local GAME_KEY = {ear1 = 'left_ear', ear2 = 'right_ear', ring1 = 'left_ring', ring2 = 'right_ring'}   -- (names in get_items().equipment)
local WEAPONS = {main = true, sub = true, range = true, ammo = true}
local WAIT = 60

local function on() return (gsd.settings or {}).saveset ~= false end

------------------------------------------------------------------------------------------------ files
local function who() return (player and player.name or 'unknown'), (player and player.main_job or 'JOB') end
local function base() return (windower and windower.addon_path or '') .. 'data/' end
function gsd.saved_file()
    local n, j = who()
    return base() .. n .. '_' .. j .. '_saved.lua'
end

local function read_file(path)
    if not io then return nil end
    local f = io.open(path, 'r')
    if not f then return nil end
    local src = f:read('*a')
    f:close()
    return src
end

-- the saved file as a table: ['sets.idle'] = {head = 'Nyame Helm', ring1 = {name = ..., augments = {...}}}
local function load_data()
    local src = read_file(gsd.saved_file())
    if not src or src == '' then return {}, nil end
    local chunk = loadstring(src)
    if not chunk then return {}, src end
    local ok, t = pcall(chunk)
    if not ok or type(t) ~= 'table' then return {}, src end
    return t, src
end

local function ensure_dir(path)
    if windower and windower.dir_exists and windower.create_dir then
        if not windower.dir_exists(path) then pcall(windower.create_dir, path) end
    elseif windower and windower.create_dir then
        pcall(windower.create_dir, path)
    end
end

-- a copy of the old file in data\gsd\backup (false when it couldn't be made: then nothing is written)
local function backup(src)
    if not src then return true end
    ensure_dir(base() .. 'gsd')
    ensure_dir(base() .. 'gsd/backup')
    local n, j = who()
    local path = base() .. 'gsd/backup/' .. n .. '_' .. j .. '_saved_' .. os.date('%Y%m%d_%H%M%S') .. '.lua'
    local f = io.open(path, 'w')
    if not f then return false end
    f:write(src)
    f:close()
    return true
end

local function lua_value(v)
    if type(v) == 'table' then
        local augs = {}
        for _, a in ipairs(v.augments or {}) do augs[#augs + 1] = string.format('%q', tostring(a)) end
        if #augs == 0 then return string.format('%q', tostring(v.name)) end
        return string.format('{name = %q, augments = {%s}}', tostring(v.name), table.concat(augs, ', '))
    end
    return string.format('%q', tostring(v))
end

local function write_data(data, old_src)
    if not io then return false, 'no file access' end
    if not backup(old_src) then return false, "couldn't make the backup copy" end
    local paths = {}
    for p in pairs(data) do paths[#paths + 1] = p end
    table.sort(paths)
    local out = {'-- GSD saved sets: what you saved with //gs c saveset (made by the library; your job file is not changed).',
                 '-- Put on top of your sets at every load. //gs c saveset clear <set> (or delete this file) goes back to the job file.',
                 'return {'}
    for _, p in ipairs(paths) do
        out[#out + 1] = string.format('    [%q] = {', p)
        for _, s in ipairs(SLOTS) do
            if data[p][s] ~= nil then out[#out + 1] = '        ' .. s .. ' = ' .. lua_value(data[p][s]) .. ',' end
        end
        out[#out + 1] = '    },'
    end
    out[#out + 1] = '}'
    local f = io.open(gsd.saved_file(), 'w')
    if not f then return false, "couldn't write " .. gsd.saved_file() end
    f:write(table.concat(out, '\n') .. '\n')
    f:close()
    return true
end

------------------------------------------------------------------------------------------------ set names
local function trim(s) return (tostring(s or ''):gsub('^%s+', ''):gsub('%s+$', '')) end

-- 'precast.WS["Savage Blade"]' -> {'precast', 'WS', 'Savage Blade'}; nil when it can't be read
function gsd.path_keys(text)
    text = trim(text)
    if text:lower():match('^sets%s*[%.%[]') then text = text:gsub('^%a+%s*%.?', '') end   -- (sets.idle / sets['idle'] -> idle)
    local keys, i = {}, 1
    while i <= #text do
        local c = text:sub(i, i)
        if c == '.' or c == ' ' then
            i = i + 1
        elseif c == '[' then
            local q = text:sub(i + 1, i + 1)
            if q == '"' or q == "'" then
                local j = text:find(q .. ']', i + 2, true)
                if not j then return nil end
                keys[#keys + 1] = text:sub(i + 2, j - 1)
                i = j + 2
            else
                local j = text:find(']', i, true)
                if not j then return nil end
                local k = trim(text:sub(i + 1, j - 1))
                keys[#keys + 1] = tonumber(k) or k
                i = j + 1
            end
        else
            local j = text:find('[%.%[]', i)
            local k = trim(text:sub(i, (j or #text + 1) - 1))
            if k ~= '' then keys[#keys + 1] = k end
            i = j or #text + 1
        end
    end
    if #keys == 0 then return nil end
    return keys
end

local function key_name(keys)
    local out = 'sets'
    for _, k in ipairs(keys) do
        if type(k) == 'string' and k:match('^[%a_][%w_]*$') then out = out .. '.' .. k
        elseif type(k) == 'number' then out = out .. '[' .. k .. ']'
        else out = out .. '["' .. tostring(k) .. '"]' end
    end
    return out
end

-- one step down: the exact key, else the same name in another case
local function child(t, k)
    if type(t) ~= 'table' then return nil end
    if type(t[k]) == 'table' then return t[k], k end
    if type(k) == 'string' then
        local lk = k:lower()
        for k2, v in pairs(t) do
            if type(k2) == 'string' and k2:lower() == lk and type(v) == 'table' then return v, k2 end
        end
    end
    return nil
end

-- the set a name points at: set (or nil), its real keys, its parent and last key (to make a new set there)
function gsd.find_set(text)
    local keys = gsd.path_keys(text)
    if not keys or type(sets) ~= 'table' then return nil end
    local t, real = sets, {}
    for i, k in ipairs(keys) do
        local nxt, rk = child(t, k)
        if not nxt then
            if i == #keys then return nil, keys, real, t, k end
            return nil, keys, nil
        end
        real[#real + 1] = rk
        t = nxt
    end
    return t, keys, real
end

------------------------------------------------------------------------------------------------ slots
local function slot_get(s, slot)
    if s[slot] ~= nil then return s[slot] end
    for _, a in ipairs(ALIASES[slot] or {}) do if s[a] ~= nil then return s[a] end end
    return nil
end

local function slot_put(s, slot, v)
    for _, a in ipairs(ALIASES[slot] or {}) do s[a] = nil end
    s[slot] = v
end

local function name_of(v)
    if type(v) == 'table' then return v.name end
    return v
end

local function norm(n)
    if type(n) ~= 'string' or n == '' then return 'empty' end
    local idx = gsd.item_names and gsd.item_names() or {}
    return (idx[n:lower()] or n):lower()
end

local function augs_of(v)
    if type(v) ~= 'table' or type(v.augments) ~= 'table' or #v.augments == 0 then return nil end
    return v.augments
end

local function same(set_v, worn_v)
    if norm(name_of(set_v)) ~= norm(name_of(worn_v)) then return false end
    local a, b = augs_of(set_v), augs_of(worn_v)
    if a and b then
        if #a ~= #b then return false end
        for i = 1, #a do if tostring(a[i]):lower() ~= tostring(b[i]):lower() then return false end end
    end
    return true
end

local function show(v)
    if v == nil then return '(not in the set)' end
    local n = name_of(v)
    if type(n) ~= 'string' or n == '' then n = 'empty' end
    local a = augs_of(v)
    if a then
        local t = table.concat(a, ', ')
        if #t > 40 then t = t:sub(1, 38) .. '..' end
        n = n .. ' [' .. t .. ']'
    end
    return n
end

-- what you wear now, slot by slot (with augments when the game's item data is there; else the names GearSwap knows)
function gsd.worn_gear()
    local out = {}
    local ok, items = false, nil
    if windower and windower.ffxi and windower.ffxi.get_items then ok, items = pcall(windower.ffxi.get_items) end
    local eq = ok and type(items) == 'table' and items.equipment or nil
    local res_items = type(gearswap) == 'table' and gearswap.res and gearswap.res.items or nil
    local ext = type(gearswap) == 'table' and gearswap.extdata or rawget(_G, 'extdata')
    if type(eq) == 'table' and type(res_items) == 'table' then
        for _, s in ipairs(SLOTS) do
            local k = GAME_KEY[s] or s
            local idx, bag = eq[k], eq[k .. '_bag']
            local v = 'empty'
            if idx and idx ~= 0 and bag then
                local ok2, it = pcall(windower.ffxi.get_items, bag, idx)
                local r = ok2 and type(it) == 'table' and res_items[it.id]
                if r and r.english then
                    v = r.english
                    if ext and type(ext.decode) == 'function' and it.extdata then
                        local ok3, d = pcall(ext.decode, it)
                        local augs = {}
                        if ok3 and type(d) == 'table' and type(d.augments) == 'table' then
                            for _, a in ipairs(d.augments) do
                                if type(a) == 'string' and a ~= '' and a:lower() ~= 'none' then augs[#augs + 1] = a end
                            end
                        end
                        if #augs > 0 then v = {name = r.english, augments = augs} end
                    end
                end
            end
            out[s] = v
        end
        return out
    end
    local pe = player and player.equipment
    if type(pe) ~= 'table' then return nil end
    for _, s in ipairs(SLOTS) do
        local v = pe[s] or pe[GAME_KEY[s] or s]
        if s == 'range' and v == nil then v = pe.ranged end
        out[s] = (type(v) == 'string' and v ~= '') and v or 'empty'
    end
    return out
end

-- the slots where the set and what you wear differ: {slot, set value, worn value}; free = slots the set leaves free
local function differences(s, worn)
    local diff, free = {}, {}
    for _, slot in ipairs(SLOTS) do
        local sv, wv = slot_get(s, slot), worn[slot]
        if sv == nil then
            if wv ~= 'empty' then free[#free + 1] = {slot, nil, wv} end
        elseif not same(sv, wv) then
            diff[#diff + 1] = {slot, sv, wv}
        end
    end
    return diff, free
end

------------------------------------------------------------------------------------------------ putting the changes on the sets
gsd.saved_orig = gsd.saved_orig or {}     -- (the job file's pieces, to give them back on clear: [path][slot] = value or false)

-- a new set's last name, spelled as the library looks it up (sets.engaged.acc -> sets.engaged.Acc: set names are exact)
local KNOWN = {'Town', 'Weak', 'DW', 'Pet', 'FastRecast', 'Self_Healing', 'Kiting', 'Refresh', 'DT', 'PDT', 'MDT', 'Acc', 'Normal'}
local function spelled(k)
    if type(k) ~= 'string' then return k end
    local lk = k:lower()
    for _, m in pairs(state or {}) do
        if type(m) == 'table' and type(m.list) == 'table' then
            for _, v in ipairs(m.list) do if type(v) == 'string' and v:lower() == lk then return v end end
        end
    end
    for _, v in ipairs(KNOWN) do if v:lower() == lk then return v end end
    return k
end

-- is this set table reachable under another name too (sets.engaged.DT = sets.engaged.Hybrid)? Then it gets its own copy first.
local function shared(target)
    local seen, n = {}, 0
    local function walk(t, depth)
        if depth > 8 or seen[t] then return end
        seen[t] = true
        for _, v in pairs(t) do
            if type(v) == 'table' then
                if v == target then n = n + 1 end
                walk(v, depth + 1)
            end
        end
    end
    if type(sets) == 'table' then walk(sets, 0) end
    return n > 1
end

local function apply(path, changes)
    local s, keys, real, parent, last = gsd.find_set(path)
    if s and real and #real > 0 and shared(s) then
        local up = sets
        for i = 1, #real - 1 do up = up[real[i]] end
        local copy = {}
        for k, v in pairs(s) do copy[k] = v end
        setmetatable(copy, getmetatable(s))
        up[real[#real]] = copy
        s = copy
    end
    if not s and parent and last ~= nil then
        s = {}
        last = spelled(last)
        parent[last] = s
        gsd.saved_orig[path] = gsd.saved_orig[path] or {}
        gsd.saved_orig[path].__made = true
    end
    if not s then return false end
    gsd.saved_orig[path] = gsd.saved_orig[path] or {}
    local orig = gsd.saved_orig[path]
    for slot, v in pairs(changes) do
        if orig[slot] == nil then
            local old = slot_get(s, slot)
            if old == nil then old = false end              -- (false: the set left this slot free)
            orig[slot] = old
        end
        slot_put(s, slot, v)
    end
    return true
end

-- at load (the 'sets' hook: right after your init_gear_sets): the saved changes go on top
function gsd.saved_load()
    if not on() then return end
    gsd.saved_orig = {}
    local data = load_data()
    local n = 0
    for path, changes in pairs(data) do
        if type(path) == 'string' and type(changes) == 'table' then
            local clean = {}
            for _, slot in ipairs(SLOTS) do if changes[slot] ~= nil then clean[slot] = changes[slot] end end
            if apply(path, clean) then n = n + 1 end
        end
    end
    gsd.saved_count = n
end

------------------------------------------------------------------------------------------------ commands
local function say_rows(rows)
    for _, d in ipairs(rows) do gsd.say(('  %-6s %s -> %s'):format(d[1] .. ':', show(d[2]), show(d[3]))) end
end

function gsd.saved_diff(text)
    local s, keys = gsd.find_set(text)
    if not keys then gsd.say('diff: which set? (//gs c diff Idle, engaged.Acc, precast.WS["Savage Blade"])') return end
    if not s then gsd.say('diff: there is no set ' .. key_name(keys)) return end
    local worn = gsd.worn_gear()
    if not worn then gsd.say("diff: your gear isn't read yet") return end
    local diff, free = differences(s, worn)
    local name = key_name(keys)
    local _, _, real = gsd.find_set(text)
    if real then name = key_name(real) end
    if #diff == 0 then
        gsd.say('diff ' .. name .. ': you wear every piece it names')
    else
        gsd.say('diff ' .. name .. ': ' .. #diff .. ' slot(s) differ (set -> worn)')
        say_rows(diff)
    end
    if #free > 0 then
        local l = {}
        for _, d in ipairs(free) do l[#l + 1] = d[1] end
        gsd.say('  the set leaves free: ' .. table.concat(l, ', '))
    end
end

function gsd.saved_plan(text, all)
    local s, keys, real, parent = gsd.find_set(text)
    if not keys then gsd.say('saveset: which set? (//gs c saveset Idle)') return end
    if not s and not parent then gsd.say('saveset: there is no set ' .. key_name(keys)) return end
    local worn = gsd.worn_gear()
    if not worn then gsd.say("saveset: your gear isn't read yet") return end
    local rows, changes = {}, {}
    if s then
        local diff, free = differences(s, worn)
        for _, d in ipairs(diff) do rows[#rows + 1] = d end
        if all then for _, d in ipairs(free) do if not WEAPONS[d[1]] then rows[#rows + 1] = d end end end
        if not all and #free > 0 then
            local n = 0
            for _, d in ipairs(free) do if not WEAPONS[d[1]] then n = n + 1 end end
            if n > 0 then gsd.say('  (' .. n .. ' slot(s) the set leaves free are not saved: //gs c saveset ' .. trim(text) .. ' all adds them)') end
        end
    else                                                  -- (a new set: every piece you wear but the weapons)
        for _, slot in ipairs(SLOTS) do
            if not WEAPONS[slot] and worn[slot] ~= 'empty' then rows[#rows + 1] = {slot, nil, worn[slot]} end
        end
    end
    local path = s and key_name(real) or key_name(keys)
    if #rows == 0 then gsd.pending_save = nil gsd.say('saveset ' .. path .. ': nothing to save, you wear what it names') return end
    for _, d in ipairs(rows) do changes[d[1]] = d[3] end
    gsd.pending_save = {path = path, changes = changes, t = os.time()}
    gsd.say('saveset ' .. path .. (s and '' or ' (a new set)') .. ': ' .. #rows .. ' slot(s) change (before -> after)')
    say_rows(rows)
    local n, j = who()
    gsd.say('//gs c saveset confirm within ' .. WAIT .. ' s saves it (to ' .. n .. '_' .. j .. '_saved.lua; your job file is not changed)')
end

function gsd.saved_confirm()
    local p = gsd.pending_save
    gsd.pending_save = nil
    if not p then gsd.say('saveset: nothing waiting (//gs c saveset <set> first)') return end
    if os.time() - p.t > WAIT then gsd.say('saveset: more than ' .. WAIT .. ' s went by, nothing saved (ask again)') return end
    local data, src = load_data()
    data[p.path] = type(data[p.path]) == 'table' and data[p.path] or {}
    for slot, v in pairs(p.changes) do data[p.path][slot] = v end
    local ok, err = write_data(data, src)
    if not ok then add_to_chat(167, 'GSD saveset: not saved: ' .. tostring(err)) return end
    apply(p.path, p.changes)
    local n = 0
    for _ in pairs(p.changes) do n = n + 1 end
    gsd.say('saved: ' .. p.path .. ', ' .. n .. ' slot(s); it stays after a reload (//gs c saveset clear to undo)')
end

function gsd.saved_list()
    local data = load_data()
    local paths = {}
    for k in pairs(data) do paths[#paths + 1] = k end
    table.sort(paths)
    if #paths == 0 then gsd.say('saveset: nothing saved for this job') return end
    gsd.say('saved over your job file (' .. gsd.saved_file():match('[^/\\]+$') .. '):')
    for _, p in ipairs(paths) do
        local l = {}
        for _, s in ipairs(SLOTS) do if data[p][s] ~= nil then l[#l + 1] = s .. ' ' .. show(data[p][s]) end end
        gsd.say('  ' .. p .. ': ' .. table.concat(l, ', '))
    end
end

-- give a set the job file's pieces back
local function restore(path)
    local orig = gsd.saved_orig[path]
    if not orig then return end
    local s, _, _, parent, last = gsd.find_set(path)
    if orig.__made then
        local _, keys = gsd.find_set(path)
        local up = sets
        for i = 1, #keys - 1 do up = child(up, keys[i]) if not up then break end end
        if up then local _, rk = child(up, keys[#keys]) if rk ~= nil then up[rk] = nil end end
    elseif s then
        for slot, v in pairs(orig) do if slot ~= '__made' then slot_put(s, slot, v ~= false and v or nil) end end
    end
    gsd.saved_orig[path] = nil
end

function gsd.saved_clear(text)
    local data, src = load_data()
    local gone = {}
    if trim(text):lower() == 'all' then
        for p in pairs(data) do gone[#gone + 1] = p end
    else
        local keys = gsd.path_keys(text)
        if not keys then gsd.say('saveset clear: which set? (//gs c saveset clear Idle, or clear all)') return end
        local _, _, real = gsd.find_set(text)
        local want = {key_name(keys):lower(), real and key_name(real):lower() or ''}
        for p in pairs(data) do
            local pl = p:lower()
            if pl == want[1] or pl == want[2] then gone[#gone + 1] = p end
        end
    end
    if #gone == 0 then gsd.say('saveset clear: nothing saved for ' .. trim(text)) return end
    for _, p in ipairs(gone) do data[p] = nil end
    local ok, err = write_data(data, src)
    if not ok then add_to_chat(167, 'GSD saveset: not cleared: ' .. tostring(err)) return end
    for _, p in ipairs(gone) do restore(p) end
    gsd.say('cleared: ' .. table.concat(gone, ', ') .. ' (back to the job file\'s pieces)')
end

gsd.on('command', function(args)
    local c = (args[1] or ''):lower()
    if c ~= 'diff' and c ~= 'saveset' then return nil end
    if not on() then gsd.say(c .. ' is off (gsd_settings.saveset = false)') return true end
    local rest = table.concat(args, ' ', 2)
    if c == 'diff' then gsd.saved_diff(rest) return true end
    local sub = (args[2] or ''):lower()
    if sub == 'confirm' then gsd.saved_confirm()
    elseif sub == 'list' then gsd.saved_list()
    elseif sub == 'clear' then gsd.saved_clear(table.concat(args, ' ', 3))
    elseif sub == '' then gsd.say('saveset: which set? (//gs c saveset Idle)')
    else
        local all = false
        if #args > 2 and args[#args]:lower() == 'all' then all = true rest = table.concat(args, ' ', 2, #args - 1) end
        gsd.saved_plan(rest, all)
    end
    return true
end)

gsd.on('sets', function() gsd.saved_load() end)

table.insert(gsd.help_lines, '//gs c diff <set>: what the set names vs what you wear (Idle, engaged.Acc, precast.WS["Savage Blade"])')
table.insert(gsd.help_lines, '//gs c saveset <set> [all]: save what you wear into it (then saveset confirm) | saveset list | clear <set>/all')
table.insert(gsd.help_lines, '  (saved to data\\<Name>_<JOB>_saved.lua, never your job file; gsd_settings.saveset = false: off)')
