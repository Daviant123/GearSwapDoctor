-- Bard (GSD-Include). Sets this uses, besides the usual ones:
--   sets.precast.FC.BardSong            casting songs (Song spellcasting time + Fast Cast, one 80 % cap)
--   sets.midcast.SongEnhancing          buff songs: duration and All songs + (Minuet, March, Madrigal ... their own sets go on top:
--                                       sets.midcast.March, .Minuet, .Ballad, .Paeon ...)
--   sets.midcast.SongEnfeeble           enemy songs: magic accuracy, CHR, skill (Lullaby, Elegy, Threnody ...)
--   sets.midcast.SongPlaceholder        dummy songs (Song mode Placeholder, Ctrl+`): the harp, no duration gear, so they're overwritten
--   sets.MeleeWeapons                   Melee mode (Alt+M): these weapons go on and stay locked (buff songs still swap, below)
-- Rules (BG Wiki / the Bard guides): Honor March only with Marsyas, Aria of Passion only with Loughnashade; Horde Lullaby with the harp
-- (Lullaby mode Harp) for range, else Gjallarhorn; a song on one other player gets Pianissimo first.
-- Song weapon (his ask 2026-12-25: "use carnwhen whenever a buff song is cast, regardless of if the lock is on"): every buff song puts
-- Carnwenhan in hand (+50 % duration), even with your weapons locked (Weapons mode, Melee mode, //gs c lock, the Doctor's weapon lock)
-- and even while fighting. Changing the main weapon costs your TP. Enemy songs and dummies (Paeon, Song mode Placeholder) keep what's
-- in hand. After the song a locked weapon goes back on and stays locked; in Melee mode under Nightingale / Troubadour Carnwenhan stays
-- until both wear off (a chain of songs). gsd_settings.song_weapon = 'Name': another weapon; false: never swap. Only if you own it.
-- Song mode (Ctrl+`): Placeholder = a dummy song in the harp, no duration gear; FullLength = your full buff song set, but in the extra-song
-- harp (gsd_settings.extra_harp, Daurdabla by default) for the extra song. FullLength goes back to None after one song (as Kinematics'
-- ExtraSongsMode does); Placeholder stays for the next dummy. gsd_settings.song_reset = 'all': both reset, false: neither.
-- Song countdowns (Windower's Timers plugin; gsd_settings.timers = false: none): each buff song you sing gets one, by target. When a
-- new song would make more than you can hold (gsd_settings.song_slots, 2; +1 under Clarion Call, + gsd_settings.harp_slots (Daurdabla 2,
-- Terpander 1) with the extra harp in hand), the oldest countdown goes. Length: gsd_settings.song_duration (your song length with your gear, 120 s if not
-- set), doubled under Troubadour.
gsd.job = {
    buffs = {'Pianissimo', 'Troubadour', 'Nightingale', 'Soul Voice', 'Marcato', 'Clarion Call', 'Tenuto'},
    modes = {CastingMode = {'Normal', 'Resistant'}, IdleMode = {'Normal', 'DT', 'Refresh'}},
    keys = {{'^`', 'cycle SongMode'}, {'!`', 'cycle LullabyMode'}, {'!m', 'toggle MeleeMode'}},
    help = {'Song mode (Ctrl+`): Placeholder = dummy songs (stays on), FullLength = one full song in the extra harp, then None',
            '  (gsd_settings.song_reset = false / \'all\'). Buff songs get countdowns (gsd_settings.song_duration, song_slots)'},
}

function gsd.job.setup()
    state.SongMode = gsd.mode({'None', 'Placeholder', 'FullLength'}, 'Song mode')
    state.LullabyMode = gsd.mode({'Harp', 'Horn'}, 'Lullaby instrument')
    state.MeleeMode = gsd.mode(false, 'Melee mode')
end

local function enemy_song(spell)
    local t = spell.targets
    if type(t) == 'table' then return t.Enemy == true or (t.contains and t:contains('Enemy')) or false end
    return spell.target and spell.target.type == 'MONSTER'
end

local function nitro() return gsd.buff('Nightingale') or gsd.buff('Troubadour') end
local function extra_harp() return (gsd.settings or {}).extra_harp or 'Daurdabla' end

function gsd.job.precast(spell, map, ev)
    if spell.type ~= 'BardSong' then return end
    -- a song on one other party member: Pianissimo first (when it's ready), then the song
    if not gsd.buff('Pianissimo') and spell.target and spell.target.type == 'PLAYER' and not spell.target.charmed
            and player and spell.target.name ~= player.name then
        local r = windower.ffxi.get_ability_recasts()
        if r and (r[112] or 0) < 2 then
            send_command('@input /ja "Pianissimo" <me>; wait 1.5; input /ma "' .. spell.english .. '" ' .. spell.target.name)
            ev.cancel = true
        end
    end
end

local BAGS = {'inventory', 'wardrobe', 'wardrobe2', 'wardrobe3', 'wardrobe4', 'wardrobe5', 'wardrobe6', 'wardrobe7', 'wardrobe8'}
local function owned(name)
    local seen = false
    for _, b in ipairs(BAGS) do
        local bag = type(player) == 'table' and player[b]
        if type(bag) == 'table' then
            seen = true
            if bag[name] then return true end
        end
    end
    return not seen                                    -- (GearSwap hasn't read your bags: trust the setting)
end

local function song_weapon()
    local w = (gsd.settings or {}).song_weapon
    if w == false or w == '' then return nil end
    w = type(w) == 'string' and w or 'Carnwenhan'
    return owned(w) and w or nil
end

local function buff_song(spell, map)
    return spell.type == 'BardSong' and not enemy_song(spell) and map ~= 'Paeon' and state.SongMode.value ~= 'Placeholder'
end

-- the main slot is locked (GearSwap's own disable list: whoever locked it)
local function main_locked()
    local t = type(gearswap) == 'table' and gearswap.disable_table
    return type(t) == 'table' and t[0] == true
end

local function worn(slot)
    local v = player and player.equipment and player.equipment[slot]
    return type(v) == 'table' and v.name or v
end

-- Carnwenhan in hand for this buff song; a locked weapon is remembered and the slot locked again (so no set takes Carnwenhan off)
local function song_weapon_on(spell, map)
    local w = song_weapon()
    if not w or not buff_song(spell, map) then return end
    local locked = main_locked()
    local cur = worn('main')
    if locked and not gsd.job.song_lock and type(cur) == 'string' and cur:lower() ~= w:lower() then
        gsd.job.song_lock = {main = cur}
    end
    enable('main')
    equip({main = w})
    if locked then disable('main') end
end

-- after the song: the locked weapon back, locked again (Melee mode under NiTro: Carnwenhan stays until both wear off)
local function song_weapon_off()
    local rec = gsd.job.song_lock
    if not rec then return end
    if state.MeleeMode.value and nitro() then gsd.job.nitro_swap = true return end
    gsd.job.song_lock = nil
    if not main_locked() then return end               -- (unlocked meanwhile: your usual sets take over)
    enable('main')
    equip({main = rec.main})
    disable('main')
end

function gsd.job.post_precast(spell, map, ev)
    song_weapon_on(spell, map)
end

function gsd.job.midcast(spell, map, ev)
    if spell.type ~= 'BardSong' then return end
    local cls = enemy_song(spell) and 'SongEnfeeble' or (state.SongMode.value == 'Placeholder' and 'SongPlaceholder') or 'SongEnhancing'
    if sets.midcast[cls] then equip(sets.midcast[cls]) end
    local own = sets.midcast[spell.english] or (map and sets.midcast[map])
    if own and cls ~= 'SongPlaceholder' then equip(own) end
    ev.handled = true
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.type ~= 'BardSong' then return end
    song_weapon_on(spell, map)                          -- (again: a buff song set naming another main can't take it off)
    if state.SongMode.value == 'FullLength' and not enemy_song(spell) then equip({range = extra_harp()}) end
    if spell.english == 'Honor March' then equip({range = 'Marsyas'}) end      -- (these two can't be sung without their instrument)
    if spell.english == 'Aria of Passion' then equip({range = 'Loughnashade'}) end
    if map == 'Lullaby' then
        local harp = state.LullabyMode.value == 'Harp' and spell.english:find('Horde')
        equip({range = harp and 'Daurdabla' or 'Gjallarhorn'})
    end
end

function gsd.job.buff_change(buff, gain)
    local b = (buff or ''):lower()
    if not gain and (b == 'nightingale' or b == 'troubadour') and gsd.job.nitro_swap then
        local other = b == 'nightingale' and gsd.buff('Troubadour') or b == 'troubadour' and gsd.buff('Nightingale')
        if not other then
            gsd.job.nitro_swap = false
            gsd.job.song_lock = nil
            if state.MeleeMode.value then gsd.job.melee_weapons() gsd.say('NiTro over: your weapons back on') end
        end
    end
end

function gsd.job.melee_weapons()
    enable('main', 'sub')
    -- (sets.MeleeWeaponsSingle: a shield instead of the off-hand weapon when the sub job can't dual wield)
    local w = (not gsd.can_dual_wield() and sets.MeleeWeaponsSingle) or sets.MeleeWeapons
    if w then equip(w) end
    disable('main', 'sub')
end

-- Melee mode: sets.engaged.Melee (.DT with damage taken mode DT, .DNC on /DNC) instead of the usual fighting set
function gsd.job.melee(s)
    local m = state.MeleeMode and state.MeleeMode.value and sets.engaged.Melee
    if not m then return s end
    if state.HybridMode.value == 'DT' and m.DT then return m.DT end
    if player and player.sub_job == 'DNC' and m.DNC then return m.DNC end
    return m
end

function gsd.job.state_change(name, value)
    if name == 'MeleeMode' then
        gsd.job.song_lock = nil
        if value then gsd.job.melee_weapons() gsd.say('Melee mode: weapons locked (buff songs still put Carnwenhan in hand)')
        else enable('main', 'sub') gsd.say('Melee mode off: song weapons back') end
    end
end

------------------------------------------------------------------------------------------------ after a song
local songs = {}                                       -- {target ('' = you and your party): {{label, ends}, ...}}

local function song_slots()
    local st = gsd.settings or {}
    local n = tonumber(st.song_slots) or 2
    if gsd.buff('Clarion Call') then n = n + 1 end
    local r = player and player.equipment and player.equipment.range
    r = type(r) == 'table' and r.name or r
    -- (the finished Daurdabla holds 2 more songs, Terpander 1)
    if r == extra_harp() or r == 'Daurdabla' or r == 'Terpander' then n = n + (tonumber(st.harp_slots) or (r == 'Terpander' and 1 or 2)) end
    return n
end

local function song_timer(spell)
    if (gsd.settings or {}).timers == false then return end
    local t = spell.target
    local who = (not t or t.type == 'SELF' or (player and t.name == player.name)) and '' or (t.name or '?')
    local label = who == '' and spell.english or ('%s (%s)'):format(spell.english, who)
    local secs = tonumber((gsd.settings or {}).song_duration) or 120
    if state.SongMode.value == 'Placeholder' then secs = 120 end   -- (a dummy has no duration gear)
    if gsd.buff('Troubadour') then secs = secs * 2 end
    local now = os.time()
    local list = songs[who] or {}
    songs[who] = list
    for i = #list, 1, -1 do if list[i].ends <= now then table.remove(list, i) end end
    -- (the list is in the order they were sung: the same song again moves to the end, a new one pushes the oldest off when full)
    for i = #list, 1, -1 do
        if list[i].label == label then table.remove(list, i) gsd.timer_del(label) end   -- (the old countdown goes, a fresh one starts)
    end
    -- (full: the new song replaces the oldest one only. After an extra-harp song 3 stay up even when the next is sung on the normal
    -- instrument, so never more than one countdown goes per song)
    if #list > 0 and #list >= song_slots() then
        gsd.timer_del(list[1].label)
        table.remove(list, 1)
    end
    list[#list + 1] = {label = label, ends = now + secs}
    gsd.timer(label, secs)
end
gsd.job.songs = songs

function gsd.job.aftercast(spell, map, ev)
    if spell.type ~= 'BardSong' then return end
    song_weapon_off()                                   -- (interrupted too: the locked weapon comes back either way)
    if spell.interrupted then return end
    if not enemy_song(spell) then song_timer(spell) end
    -- FullLength is for one song, then back to None (Placeholder stays: dummy songs come two or three in a row;
    -- gsd_settings.song_reset = 'all' resets it too, false never resets)
    local reset = (gsd.settings or {}).song_reset
    local v = state.SongMode.value
    if reset ~= false and (v == 'FullLength' or (reset == 'all' and v ~= 'None')) then
        state.SongMode:reset()
        gsd.say('Song mode: None again')
        gsd.call(gsd.hud_update)
        gsd.call(gsd.save_modes)
    end
end
