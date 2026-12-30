-- GSD-Include core: modes, state, the spell kinds sets are named by, and start-up.

------------------------------------------------------------------------------------------------ hooks for the extra modules
-- A module (gsd/verify.lua, gsd/watch.lua ...) adds itself with gsd.on(kind, fn); the library calls gsd.fire(kind, ...) at that moment.
-- Each call is protected: one module's error never stops the others or the swap. Kinds:
--   sets (your sets were just made, before the library reads them)   start (end of loading)   unload (file unloaded)
--   worn (the library just equipped a set; gsd.now_set names it)     status (new, old)        buff (name, gain)
--   action (act: the game's action event, read only)                 tick (about 4 times a second)   zone (a few s after zoning)
--   command (args) -> true when it was yours                         hud () -> extra text lines for the box (or nil)
--   help: gsd.help_lines (a list) gets your //gs c help lines
gsd.ext = {}
gsd.help_lines = {}
function gsd.on(kind, fn)
    gsd.ext[kind] = gsd.ext[kind] or {}
    table.insert(gsd.ext[kind], fn)
end
function gsd.fire(kind, ...)
    local first
    for _, fn in ipairs(gsd.ext[kind] or {}) do
        local ok, v = pcall(fn, ...)
        if not ok then
            gsd.ext_errors = gsd.ext_errors or {}
            local k = kind .. tostring(fn)
            if not gsd.ext_errors[k] then gsd.ext_errors[k] = true add_to_chat(167, 'GSD (' .. kind .. '): ' .. tostring(v)) end
        elseif v ~= nil and first == nil then first = v end
    end
    return first
end

------------------------------------------------------------------------------------------------ modes
-- A mode: a list of values (or on / off). state.OffenseMode.value, :cycle(), :cycleback(), :set(v), :reset(), :toggle(), :options(...).
local Mode = {}
Mode.__index = Mode

function gsd.mode(values, description)
    local m = setmetatable({description = description or '', boolean = false}, Mode)
    if type(values) == 'boolean' then
        m.boolean, m.value, m.default = true, values, values
    else
        m.list = {}
        for _, v in ipairs(values or {}) do m.list[#m.list + 1] = v end
        if #m.list == 0 then m.list[1] = 'Normal' end
        m.index = 1
        m.value = m.list[1]
        m.default = m.list[1]
    end
    m.current = m.value
    return m
end

function Mode:_set_index(i)
    self.index = i
    self.value = self.list[i]
    self.current = self.value
end
function Mode:options(...)
    local l = {...}
    if #l == 0 then return end
    self.list, self.boolean = l, false
    self:_set_index(1)
    self.default = l[1]
end
-- Auto (auto.lua): a mode that can be Auto has it as one more choice: Auto -> first value -> ... -> last value -> Auto
-- (Auto -> F9 -> Normal -> Acc -> Auto; every value can be picked by hand, whatever Auto had picked). On / off: Auto -> on -> off -> Auto.
-- While it's Auto, .value is what Auto picked for now, so everything that reads .value works as before.
function Mode:cycle()
    if self.can_auto then
        if self.auto then
            self.auto = false
            if self.boolean then self.value = true self.current = true return true end
            self:_set_index(1)
            return self.value
        end
        if (self.boolean and not self.value) or (not self.boolean and self.index == #self.list) then self.auto = true return self.value end
    end
    if self.boolean then self.value = not self.value self.current = self.value return self.value end
    self:_set_index(self.index % #self.list + 1)
    return self.value
end
function Mode:cycleback()
    if self.can_auto then
        if self.auto then
            self.auto = false
            if self.boolean then self.value = false self.current = false return false end
            self:_set_index(#self.list)
            return self.value
        end
        if (self.boolean and self.value) or (not self.boolean and self.index == 1) then self.auto = true return self.value end
    end
    if self.boolean then self.value = not self.value self.current = self.value return self.value end
    self:_set_index((self.index - 2) % #self.list + 1)
    return self.value
end
function Mode:toggle()
    if not self.boolean then return self:cycle() end
    self.auto = false
    self.value = not self.value
    self.current = self.value
    return self.value
end
function Mode:set(v)
    if self.can_auto and tostring(v):lower() == 'auto' then self.auto = true return 'Auto' end
    self.auto = false
    if self.boolean then
        if v == 'on' or v == 'true' or v == true then self.value = true
        elseif v == 'off' or v == 'false' or v == false then self.value = false end
        self.current = self.value
        return self.value
    end
    for i, x in ipairs(self.list) do
        if tostring(x):lower() == tostring(v):lower() then self:_set_index(i) return self.value end
    end
    return nil                                     -- (not one of its values: unchanged)
end
function Mode:reset()
    if self.can_auto then self.auto = self.auto_default end
    if self.boolean then self.value = self.default self.current = self.value return end
    self:_set_index(1)
end
function Mode:contains(v)
    if self.can_auto and v == 'Auto' then return true end
    if self.boolean then return false end
    for _, x in ipairs(self.list) do if x == v then return true end end
    return false
end
function Mode:text()
    local t
    if self.boolean then t = self.value and 'on' or 'off' else t = tostring(self.value) end
    if self.auto then return 'Auto (' .. t .. ')' end
    return t
end
-- this mode can be Auto (on: it starts on Auto)
function Mode:allow_auto(on)
    self.can_auto, self.auto, self.auto_default = true, on and true or false, on and true or false
end

------------------------------------------------------------------------------------------------ helpers
-- call the job's or the player's hook if it exists (a hook that errors is reported once a minute, never stops the swap)
local warned = {}
function gsd.call(f, ...)
    if type(f) ~= 'function' then return nil end
    local ok, a, b = pcall(f, ...)
    if not ok then
        local now = os.clock()
        if not warned[a] or now - warned[a] > 60 then
            warned[a] = now
            add_to_chat(167, 'GSD: a rule failed: ' .. tostring(a))
        end
        return nil
    end
    return a, b
end

function gsd.say(msg) add_to_chat(122, 'GSD: ' .. msg) end

-- buffs by name, any case (GearSwap's buffactive takes either; this works whatever the version)
function gsd.buff(name)
    if not buffactive then return false end
    return buffactive[name] or buffactive[name:lower()] or false
end

------------------------------------------------------------------------------------------------ spell kinds
-- What a spell is called for set names, after its own name: Cure IV -> 'Cure', Curaga II -> 'Curaga', Utsusemi: Ni -> 'Utsusemi'.
local SONGS = {'Minuet', 'Minne', 'March', 'Madrigal', 'Prelude', 'Mambo', 'Mazurka', 'Etude', 'Ballad', 'Paeon', 'Carol', 'Lullaby',
               'Threnody', 'Elegy', 'Requiem', 'Finale', 'Nocturne', 'Hymnus', 'Scherzo', 'Virelai', 'Dirge', 'Sirvente', 'Aria', 'Fantasia',
               'Operetta', 'Capriccio', 'Round', 'Gavotte', 'Pastoral', 'Bolero'}
local NIN_NUKES = {Katon = true, Suiton = true, Raiton = true, Doton = true, Huton = true, Hyoton = true}
local NIN_ENF = {Kurayami = true, Hojo = true, Jubaku = true, Aisha = true, Yurin = true, Dokumori = true}
local ELEM_ENF = {Burn = true, Frost = true, Choke = true, Rasp = true, Shock = true, Drown = true}
local MND_ENF = {Paralyze = true, Slow = true, Addle = true, Silence = true, Distract = true, Frazzle = true}
local INT_ENF = {Blind = true, Gravity = true, Sleep = true, Sleepga = true, Bind = true, Break = true, Breakga = true, Dispel = true,
                 Dispelga = true, Poison = true, Poisonga = true}
local REMOVAL = {Poisona = true, Paralyna = true, Silena = true, Blindna = true, Cursna = true, Stona = true, Viruna = true, Erase = true}
local BAR_ELEM = {fire = true, blizzard = true, aero = true, stone = true, thunder = true, water = true,
                  fira = true, blizzara = true, aera = true, stonra = true, thundra = true, watera = true}

local function family(name)
    return (name:gsub(' [IVX]+$', ''))             -- Cure IV -> Cure, Regen V -> Regen
end

function gsd.default_map(spell)
    local n = spell.english or spell.name or ''
    local fam = family(n)
    if fam == 'Cure' or fam == 'Full Cure' then return 'Cure' end
    if fam == 'Curaga' or fam == 'Cura' then return 'Curaga' end
    if REMOVAL[fam] then return 'StatusRemoval' end
    if fam:find('^Bar') then
        local rest = fam:sub(4):lower()
        return BAR_ELEM[rest] and 'BarElement' or 'BarStatus'
    end
    if fam:find('^Absorb%-') then return 'Absorb' end
    if fam:find('helix$') then return 'Helix' end
    if fam:find('storm$') and spell.skill == 'Enhancing Magic' then return 'Storm' end
    if ELEM_ENF[fam] then return 'ElementalEnfeeble' end
    if fam:find(' Maneuver$') then return 'Maneuver' end
    local nin = n:match('^(%a+):')
    if nin == 'Utsusemi' then return 'Utsusemi' end
    if nin and NIN_NUKES[nin] then return 'ElementalNinjutsu' end
    if nin and NIN_ENF[nin] then return 'EnfeeblingNinjutsu' end
    if spell.type == 'BardSong' then
        for _, s in ipairs(SONGS) do if n:find(s) then return s end end
    end
    if spell.skill == 'Enfeebling Magic' then          -- (what the spell's potency / accuracy rises with: MND or INT; BG Wiki)
        if MND_ENF[fam] then return 'MndEnfeebles' end
        if INT_ENF[fam] then return 'IntEnfeebles' end
    end
    if fam:find('^Raise') or fam == 'Arise' then return 'Raise' end
    if fam:find('^Reraise') then return 'Reraise' end
    if fam:find('^Teleport') or fam:find('^Recall') then return 'Teleport' end
    if fam ~= n then return fam end                -- Protect III -> Protect, Regen IV -> Regen, Drain II -> Drain ...
    return nil
end

function gsd.spell_map(spell)
    local m = gsd.default_map(spell)
    local j = gsd.job and gsd.job.spell_map and gsd.call(gsd.job.spell_map, spell, m)
    local u = type(user_spell_map) == 'function' and gsd.call(user_spell_map, spell, j or m)
    return u or j or m
end

------------------------------------------------------------------------------------------------ places
-- towns: sets.idle.Town (when you have one) goes on here
gsd.towns = {}
for _, z in ipairs({'Bastok Markets', 'Bastok Mines', 'Port Bastok', 'Metalworks', "Southern San d'Oria", "Northern San d'Oria",
    "Port San d'Oria", "Chateau d'Oraguille", 'Windurst Woods', 'Windurst Waters', 'Windurst Walls', 'Port Windurst', 'Heavens Tower',
    "Ru'Lude Gardens", 'Upper Jeuno', 'Lower Jeuno', 'Port Jeuno', 'Selbina', 'Mhaura', 'Kazham', 'Norg', 'Rabao', 'Tavnazian Safehold',
    'Aht Urhgan Whitegate', 'Al Zahbi', 'Nashmau', 'Western Adoulin', 'Eastern Adoulin', 'Celennia Memorial Library', 'Mog Garden',
    'Bastok Markets [S]', 'Windurst Waters [S]', "Southern San d'Oria [S]", 'Leafallia', 'Chocobo Circuit'}) do
    gsd.towns[z] = true
end
-- no automatic casting (Auto Sublimation / Refresh, and GearSwap Doctor's Auto tank / buff / healer / maneuvers / puppet) while you
-- run, while Kiting is on, or under Sneak / Invisible (his ask 2026-12-05: "if the character is running or in kiting then the auto
-- things dont cast , or if sneak and invisible are on"). Returns why, or nil.
function gsd.hold_auto()
    if gsd.moving then return 'running' end
    if state and type(state.Kiting) == 'table' and state.Kiting.value then return 'kiting' end
    if gsd.buff and (gsd.buff('Sneak') or gsd.buff('Invisible')) then return 'sneak / invisible' end
    return nil
end
-- Kiting switched on by hand (not by Auto while you run): it holds the auto actions until you switch it back, so the box says it
-- (his report 2026-12-30: a Puppetmaster's maneuvers stopped for a whole fight, the box still said ON; Kiting had been clicked on)
function gsd.kiting_by_hand()
    local k = state and state.Kiting
    return type(k) == 'table' and k.value == true and not k.auto
end
function gsd.in_town() return world and gsd.towns[world.area or ''] or false end

------------------------------------------------------------------------------------------------ start-up
local DEFAULT_MODES = {
    OffenseMode = {'Normal', 'Acc'}, HybridMode = {'Normal', 'DT'}, WeaponskillMode = {'Normal', 'Acc'},
    CastingMode = {'Normal', 'Resistant'}, IdleMode = {'Normal', 'DT', 'Refresh'}, RangedMode = {'Normal', 'Acc'},
    RestingMode = {'Normal'}, DefenseMode = {'None', 'Physical', 'Magical'}, PhysicalDefenseMode = {'PDT'},
    MagicalDefenseMode = {'MDT', 'MEVA'},
}
local DESCRIPTIONS = {OffenseMode = 'Fight', HybridMode = 'Damage taken', WeaponskillMode = 'Weapon skill', CastingMode = 'Casting',
    IdleMode = 'Idle', RangedMode = 'Ranged', RestingMode = 'Resting', DefenseMode = 'Defense', PhysicalDefenseMode = 'Physical defense',
    MagicalDefenseMode = 'Magic defense', Weapons = 'Weapons', Kiting = 'Kiting', MagicBurst = 'Magic burst', TH = 'Treasure Hunter'}

-- The macro book and page: gsd_settings.macro = {book = 1, page = 1, by_sub = {NIN = {2, 1}, DNC = {book = 2, page = 3}}} (by_sub: a book /
-- page for that sub job; it changes with your sub job too)
function gsd.set_macro()
    local mb = gsd.settings.macro
    if type(mb) ~= 'table' then return end
    local book, page = mb.book, mb.page
    local by = type(mb.by_sub) == 'table' and player and mb.by_sub[player.sub_job or ''] or nil
    if type(by) == 'table' then book, page = by.book or by[1] or book, by.page or by[2] or page end
    if book then pcall(set_macro_page, page or 1, book) end
end

-- Target pickers (Mote's PCTargetMode / SelectNPCTargets, used by pretarget in sets.lua): off until you change one, so they stay out of
-- the box. //gs c set PCTargetMode stpt (or stal / stpc): a <stpt> ... <t> stays <t>; //gs c toggle SelectNPCTargets: <t> becomes <stnpc>.
gsd.TARGET_MODES = {PCTargetMode = true, SelectNPCTargets = true}
function gsd.target_modes()
    if not state.PCTargetMode then state.PCTargetMode = gsd.mode({'default', 'stpt', 'stal', 'stpc'}, 'Player target') end
    if not state.SelectNPCTargets then state.SelectNPCTargets = gsd.mode(false, 'Pick monster target') end
end

function gsd.start()
    state = state or {}
    sets = sets or {}
    for _, k in ipairs({'precast', 'midcast', 'idle', 'resting', 'engaged', 'defense', 'buff', 'weapons'}) do sets[k] = sets[k] or {} end
    for _, k in ipairs({'FC', 'JA', 'WS', 'RA'}) do sets.precast[k] = sets.precast[k] or {} end
    for _, k in ipairs({'RA', 'Pet'}) do sets.midcast[k] = sets.midcast[k] or {} end
    gsd.settings = type(gsd_settings) == 'table' and gsd_settings or {}

    -- the job's own rules
    gsd.job = {}
    local job = player and player.main_job and player.main_job:lower() or ''
    if job ~= '' then
        local ok = pcall(include, 'gsd/jobs/' .. job .. '.lua')
        if not ok then gsd.job = {} end
    end
    local jm = gsd.job.modes or {}

    -- modes: the defaults, the job's, then the file's own (gsd_settings.modes)
    for name, values in pairs(DEFAULT_MODES) do
        local v = (gsd.settings.modes or {})[name] or jm[name] or values
        state[name] = gsd.mode(v, DESCRIPTIONS[name] or name)
    end
    for name, values in pairs(gsd.settings.modes or {}) do
        if not state[name] then state[name] = gsd.mode(values, DESCRIPTIONS[name] or name) end
    end
    state.Kiting = gsd.mode(false, 'Kiting')
    state.MagicBurst = gsd.mode(false, 'Magic burst')
    state.TH = gsd.mode(gsd.job.th == true, 'Treasure Hunter')
    for name in pairs(gsd.TARGET_MODES) do if (gsd.settings.modes or {})[name] ~= nil then gsd.target_modes() end end
    gsd.content_start()                             -- (state.Content: content.lua)
    state.Buff = {}
    for _, b in ipairs(gsd.job.buffs or {}) do state.Buff[b] = gsd.buff(b) and true or false end
    gsd.call(gsd.qol_setup)                         -- (state.Element, its key, the ranged lock key: qol.lua)
    gsd.call(gsd.job.setup)                         -- (the job's own modes: state.SongMode ...)
    gsd.call(user_setup)

    -- your sets for every job first (<Name>-Globals.lua, <Name>-Items.lua: as Mote and Selindrile load them), then this job's
    if player and player.name then
        pcall(include, player.name .. '-Globals.lua')
        pcall(include, player.name .. '-Items.lua')
    end
    if type(init_gear_sets) == 'function' then
        local ok, err = pcall(init_gear_sets)
        if not ok then add_to_chat(167, 'GSD: your sets have an error: ' .. tostring(err)) end
    end
    gsd.fire('sets')                                -- (the extra modules: stand-in pieces picked before anything reads the sets)
    gsd.after_sets()                                -- (weapons list from sets.weapons: rules.lua)

    -- your own extra rules
    if player and player.name and player.main_job then
        pcall(include, player.name .. '_' .. player.main_job .. '_rules.lua')
    end

    gsd.bind_keys()
    gsd.set_macro()
    if type(gsd_features) == 'table' and not gsd_feat then                          -- (GearSwap Doctor's features, on top, if the file hasn't read them)
        local lib = gsd
        pcall(include, 'gsd-features.lua')
        if gsd ~= lib then gsd_feat, gsd = gsd, lib end   -- (the features file names its own table gsd too: it's kept as gsd_feat)
    end
    if type(gsd_feat) == 'table' and gsd_feat.hud_lines then gsd.on('hud', gsd_feat.hud_lines) end   -- (its haste / accuracy lines in the box)
    gsd.call(gsd.auto_start)                        -- (Auto for every mode: auto.lua)
    gsd.call(gsd.care_start)                        -- (Auto Sublimation / Refresh: selfcare.lua)
    gsd.call(gsd.qol_start)                         -- (Remedy, the gear check: qol.lua)
    gsd.call(gsd.extras_start)                      -- (your modes from last time, lockstyle, movement gear: extras.lua)
    gsd.update_haste()
    gsd.call(gsd.hud_start)                         -- (the on-screen box: hud.lua)
    gsd.fire('start')
end
