-- GSD-Include shared rules: every job gets these (each only acts when the set it uses exists in the file).

------------------------------------------------------------------------------------------------ dual wield and haste
-- Magic haste from the buffs up now (BG Wiki): Haste 15 / Haste II 30 (the same buff: counted as 30, the usual one), Geo- / Indi-Haste
-- ~30, Embrava 25, Mighty Guard 15, March ~15 each; capped at 43.75 %. It picks sets.engaged.DW.<tier> when you dual wield.
local DW_JOBS = {NIN = true, DNC = true, THF = true, BLU = true}
local DW_SUBS = {NIN = true, DNC = true}

function gsd.magic_haste()
    local h = 0
    if gsd.buff('Haste') then h = h + 30 end
    if buffactive and buffactive[580] then h = h + 30 end        -- (Geo- / Indi-Haste)
    local march = buffactive and (buffactive.March or buffactive.march)
    if march then h = h + 15 * ((tonumber(march) or 1) >= 2 and 2 or 1) end
    if gsd.buff('Embrava') then h = h + 25 end
    if gsd.buff('Mighty Guard') then h = h + 15 end
    return math.min(h, 43.75)
end

function gsd.can_dual_wield()
    if not player then return false end
    return (DW_JOBS[player.main_job or ''] or DW_SUBS[player.sub_job or '']) and true or false
end

function gsd.update_haste()
    local sub = player and player.equipment and player.equipment.sub
    local weapon_in_sub = sub and sub ~= 'empty' and sub ~= '' and not gsd.is_shield(sub)
    gsd.dual_wield = gsd.can_dual_wield() and (weapon_in_sub or gsd.weapons_dw()) and sets.engaged and sets.engaged.DW and true or false
    local h = gsd.magic_haste()
    gsd.haste_tier = nil
    if gsd.dual_wield then
        if h >= 43 then gsd.haste_tier = 'MaxHaste'
        elseif h >= 35 then gsd.haste_tier = 'HighHaste'
        elseif h >= 30 then gsd.haste_tier = 'MidHaste'
        elseif h >= 15 then gsd.haste_tier = 'LowHaste' end
    end
end

-- (shields and grips: the game's own data when GearSwap has it)
local shield_cache = {}
function gsd.is_shield(name)
    if not name or name == '' then return false end
    if shield_cache[name] ~= nil then return shield_cache[name] end
    local r = gearswap and gearswap.res and gearswap.res.items
    local yes = false
    if type(r) ~= 'table' or next(r) == nil then
        yes = name:find('Shield') ~= nil or name:find('Grip') ~= nil or name:find('Strap') ~= nil
    else
        for _, it in pairs(r) do
            if it.en == name or it.enl == name then yes = it.shield_size ~= nil or it.skill == nil or it.skill == 0 break end
        end
    end
    shield_cache[name] = yes
    return yes
end

------------------------------------------------------------------------------------------------ weapons
-- Weapons mode: 'None' (sets change them freely) or a weapon set (sets.weapons.<Name>): it goes on and main / sub are locked, so no
-- spell or idle set takes them off (changing a weapon costs all your TP). A set named *DW* or *Dual* needs /NIN or /DNC.
function gsd.weapons_dw()
    local w = state.Weapons and state.Weapons.value
    return w and w ~= 'None' and (tostring(w):find('DW') or tostring(w):find('Dual')) and true or false
end

function gsd.after_sets()
    local names = {'None'}
    local listed = gsd.settings.weapons
    if type(listed) == 'table' then
        for _, n in ipairs(listed) do if sets.weapons[n] then names[#names + 1] = n end end
    else
        local keys = {}
        for n in pairs(sets.weapons or {}) do keys[#keys + 1] = n end
        table.sort(keys)
        for _, n in ipairs(keys) do names[#names + 1] = n end
    end
    state.Weapons = gsd.mode(names, 'Weapons')
    if type(gsd.settings.start_weapons) == 'string' then state.Weapons:set(gsd.settings.start_weapons) end
end

function gsd.apply_weapons()
    local w = state.Weapons.value
    if w == 'None' then
        enable('main', 'sub', 'range')
        return
    end
    if gsd.weapons_dw() and not gsd.can_dual_wield() then
        gsd.say(w .. ' needs /NIN or /DNC: weapons left free')
        state.Weapons:reset()
        enable('main', 'sub', 'range')
        return
    end
    local s = sets.weapons[w]
    enable('main', 'sub', 'range')
    equip(s)
    disable('main', 'sub')
    if s.range or s.ranged then disable('range') end
end

------------------------------------------------------------------------------------------------ shared rules on actions
function gsd.element_bonus(spell)
    return spell.element and world and (spell.element == world.weather_element or spell.element == world.day_element) or false
end

local NUKE_MAPS = {Helix = true, ElementalNinjutsu = true}
local function nuke(spell, map)
    return spell.skill == 'Elemental Magic' or spell.type == 'CorsairShot' or NUKE_MAPS[map or ''] or false
end

function gsd.shared_precast(spell, map, ev)
    -- Utsusemi: Ichi can't overwrite Ni's shadows: they're cancelled just before it lands (BG Wiki Utsusemi)
    if spell.english == 'Utsusemi: Ichi' and (gsd.buff('Copy Image') or gsd.buff('Copy Image (2)') or gsd.buff('Copy Image (3)')) then
        send_command('@wait 1.7; cancel 66; cancel 444; cancel Copy Image; cancel Copy Image (2); cancel Copy Image (3)')
    end
end

function gsd.shared_post_precast(spell, map)
    if state.TH.value and sets.TreasureHunter and spell.target and spell.target.type == 'MONSTER' and spell.type ~= 'WeaponSkill'
        and spell.skill ~= 'Geomancy' then          -- (a Geo- bubble keeps its handbell: a TH ammo would take it off)
        equip(sets.TreasureHunter)                  -- (tags the monster with your Treasure Hunter)
    end
end

function gsd.shared_post_midcast(spell, map)
    if nuke(spell, map) then
        if sets.element and spell.element and sets.element[spell.element] then equip(sets.element[spell.element]) end   -- (gear for one element)
        if state.MagicBurst.value and sets.MagicBurst then equip(sets.MagicBurst) end
        if gsd.element_bonus(spell) and sets.Obi then equip(sets.Obi) end
    end
    if state.TH.value and sets.TreasureHunter and spell.target and spell.target.type == 'MONSTER' and spell.skill == 'Enfeebling Magic' then
        equip(sets.TreasureHunter)
    end
end

function gsd.shared_idle(s)
    if player and (player.mpp or 100) < 51 and sets.latent_refresh and state.IdleMode.value ~= 'DT' then
        s = set_combine(s, sets.latent_refresh)
    end
    return s
end

function gsd.shared_melee(s)
    if state.TH.value and sets.TreasureHunter then s = set_combine(s, sets.TreasureHunter) end
    return s
end

-- rings you use (warp / teleport / experience): while one is on, its slot is held so a swap doesn't take it off before it's used
gsd.no_swap = {['Warp Ring'] = true, ['Dim. Ring (Holla)'] = true, ['Dim. Ring (Dem)'] = true, ['Dim. Ring (Mea)'] = true,
               ['Capacity Ring'] = true, ['Trizek Ring'] = true, ['Echad Ring'] = true, ['Facility Ring'] = true, ['Caliber Ring'] = true,
               ['Emporox\'s Ring'] = true, ['Endorsement Ring'] = true}

function gsd.hold_rings()
    local eq = player and player.equipment or {}
    for _, slot in ipairs({'ring1', 'ring2'}) do
        local worn = eq[slot] or eq[slot == 'ring1' and 'left_ring' or 'right_ring']
        if worn and gsd.no_swap[worn] then disable(slot) gsd.held = gsd.held or {} gsd.held[slot] = true
        elseif gsd.held and gsd.held[slot] then enable(slot) gsd.held[slot] = nil end
    end
end

function gsd.shared_last(s)
    gsd.hold_rings()
    if gsd.buff('Doom') and sets.buff.Doom then s = set_combine(s, sets.buff.Doom) end
    return s
end

local HASTE_BUFFS = {haste = true, march = true, embrava = true, ['mighty guard'] = true, ['geo-haste'] = true, ['indi-haste'] = true}

function gsd.shared_buff_change(buff, gain)
    local b = (buff or ''):lower()
    if b == 'doom' then
        if gain then
            if sets.buff.Doom then equip(sets.buff.Doom) disable('neck', 'ring1', 'ring2', 'waist') end
            add_to_chat(167, 'DOOM: Cursna / Holy Water now')
        else
            enable('neck', 'ring1', 'ring2', 'waist')
            gsd.equip_status()
        end
    elseif b == 'sleep' and gain and sets.buff.Sleep and player and player.status == 'Engaged' then
        equip(sets.buff.Sleep)
    elseif HASTE_BUFFS[b] then
        gsd.update_haste()
        gsd.equip_status()
    end
end

------------------------------------------------------------------------------------------------ keys
-- Every file has the same keys (listed by //gs c help); the job adds its own (gsd.job.keys) and the file can too (gsd_settings.keys).
gsd.keys = {
    {'f9', 'cycle OffenseMode'}, {'^f9', 'cycle HybridMode'}, {'@f9', 'cycle WeaponskillMode'}, {'!f9', 'cycle RangedMode'},
    {'f10', 'set DefenseMode Physical'}, {'^f10', 'cycle PhysicalDefenseMode'}, {'!f10', 'toggle Kiting'},
    {'f11', 'set DefenseMode Magical'}, {'^f11', 'cycle CastingMode'}, {'!f11', 'cycle MagicalDefenseMode'},
    {'f12', 'show'}, {'^f12', 'cycle IdleMode'}, {'!f12', 'reset DefenseMode'},
    {'^f8', 'cycle Weapons'}, {'!f8', 'toggle MagicBurst'}, {'@f8', 'toggle TH'},
}

function gsd.all_keys()
    local out = {}
    for _, k in ipairs(gsd.keys) do out[#out + 1] = k end
    for _, k in ipairs(gsd.job.keys or {}) do out[#out + 1] = k end
    for _, k in ipairs(gsd.settings.keys or {}) do out[#out + 1] = k end
    return out
end

function gsd.bind_keys()
    gsd.bound = {}
    for _, k in ipairs(gsd.all_keys()) do
        send_command('bind ' .. k[1] .. ' gs c ' .. k[2])
        gsd.bound[#gsd.bound + 1] = k[1]
    end
end

function gsd.unbind_keys()
    for _, k in ipairs(gsd.bound or {}) do send_command('unbind ' .. k) end
end
