-- Bard (GSD-Include). Sets this uses, besides the usual ones:
--   sets.precast.FC.BardSong            casting songs (Song spellcasting time + Fast Cast, one 80 % cap)
--   sets.midcast.SongEnhancing          buff songs: duration and All songs + (Minuet, March, Madrigal ... their own sets go on top:
--                                       sets.midcast.March, .Minuet, .Ballad, .Paeon ...)
--   sets.midcast.SongEnfeeble           enemy songs: magic accuracy, CHR, skill (Lullaby, Elegy, Threnody ...)
--   sets.midcast.SongPlaceholder        dummy songs (Song mode Placeholder, Ctrl+`): the harp, no duration gear, so they're overwritten
--   sets.MeleeWeapons                   Melee mode (Alt+M): these weapons go on and stay locked; songs keep your TP
-- Rules (BG Wiki / the Bard guides): Honor March only with Marsyas, Aria of Passion only with Loughnashade; Horde Lullaby with the harp
-- (Lullaby mode Harp) for range, else Gjallarhorn; a song on one other player gets Pianissimo first; in Melee mode, under Nightingale or
-- Troubadour, buff songs put Carnwenhan in hand (+50 % duration) until both wear off.
gsd.job = {
    buffs = {'Pianissimo', 'Troubadour', 'Nightingale', 'Soul Voice', 'Marcato', 'Clarion Call', 'Tenuto'},
    modes = {CastingMode = {'Normal', 'Resistant'}, IdleMode = {'Normal', 'DT', 'Refresh'}},
    keys = {{'^`', 'cycle SongMode'}, {'!`', 'cycle LullabyMode'}, {'!m', 'toggle MeleeMode'}},
}

function gsd.job.setup()
    state.SongMode = gsd.mode({'None', 'Placeholder'}, 'Song mode')
    state.LullabyMode = gsd.mode({'Harp', 'Horn'}, 'Lullaby instrument')
    state.MeleeMode = gsd.mode(false, 'Melee mode')
end

local function enemy_song(spell)
    local t = spell.targets
    if type(t) == 'table' then return t.Enemy == true or (t.contains and t:contains('Enemy')) or false end
    return spell.target and spell.target.type == 'MONSTER'
end

local function nitro() return gsd.buff('Nightingale') or gsd.buff('Troubadour') end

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

function gsd.job.post_precast(spell, map, ev)
    -- Melee mode + NiTro: buff songs get Carnwenhan (+50 % duration); enemy songs and dummies (Paeon / Placeholder) never swap
    if spell.type == 'BardSong' and state.MeleeMode.value and nitro() and not enemy_song(spell) and map ~= 'Paeon'
            and state.SongMode.value ~= 'Placeholder' and player.equipment.main ~= 'Carnwenhan' then
        enable('main')
        equip({main = 'Carnwenhan'})
        disable('main')
        gsd.job.nitro_swap = true
    end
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
    if spell.english == 'Honor March' then equip({range = 'Marsyas'}) end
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
        if value then gsd.job.melee_weapons() gsd.say('Melee mode: weapons locked, songs keep your TP')
        else enable('main', 'sub') gsd.say('Melee mode off: song weapons back') end
    end
end
