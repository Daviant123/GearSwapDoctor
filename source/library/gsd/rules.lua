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
    -- GearSwap Doctor's Create names the burst set sets.magic_burst: the same as sets.MagicBurst here (2026-12-28)
    if type(sets.magic_burst) == 'table' and type(sets.MagicBurst) ~= 'table' then sets.MagicBurst = sets.magic_burst end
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

-- Weapon skills whose damage is an element's (magic ones, and those with a magic part): the day / weather and the elemental belts count
gsd.ELEMENT_WS = {}
for _, n in ipairs({'Leaden Salute', 'Wildfire', 'Trueflight', 'Hot Shot', 'Flaming Arrow', 'Aeolian Edge', 'Cyclone', 'Gust Slash',
    'Sanguine Blade', 'Red Lotus Blade', 'Burning Blade', 'Seraph Blade', 'Shining Blade', 'Frostbite', 'Freezebite', 'Herculean Slash',
    'Thunder Thrust', 'Raiden Thrust', 'Blade: Ei', 'Blade: Yu', 'Blade: Teki', 'Blade: To', 'Blade: Chi', 'Tachi: Jinpu', 'Tachi: Koki',
    'Tachi: Goten', 'Tachi: Kagero', 'Dark Harvest', 'Shadow of Death', 'Infernal Scythe', 'Shining Strike', 'Seraph Strike', 'Flash Nova',
    'Rock Crusher', 'Earth Crusher', 'Starburst', 'Sunburst', 'Cataclysm', 'Vidohunir', 'Garland of Bliss', 'Omniscience', 'Primal Rend',
    'Cloudsplitter'}) do gsd.ELEMENT_WS[n] = true end

-- Only partly an element's: their fTP belt (Fotia) beats the obi unless the day and the weather (or double weather) match - simulated on Hot Shot
gsd.HYBRID_WS = {['Hot Shot'] = true, ['Flaming Arrow'] = true, ['Blade: Teki'] = true, ['Blade: To'] = true, ['Blade: Chi'] = true,
    ['Tachi: Jinpu'] = true, ['Tachi: Koki'] = true, ['Tachi: Goten'] = true, ['Tachi: Kagero'] = true}

-- Orpheus's Sash by distance: +15 % at 1.93 yalms or closer, +1 % at 13 or more (BG Wiki gives the two ends; a straight line between)
local function orpheus_bonus(d)
    if type(d) ~= 'number' then return 0 end
    return math.max(1, math.min(15, 15 - 14 * (d - 1.93) / 11.07))
end

-- The belt for an element's damage: sets.Obi on the element's day or in its weather, sets.Orpheus (optional) when the monster is close,
-- whichever adds more. Neither helps: your set's own belt stays. gsd_settings.orpheus_min: the least it must add (%), 4 = about 10 yalms.
function gsd.element_waist(spell, map, heal)
    if not spell.element or not world then return end
    local helix = map == 'Helix' or (spell.english or ''):find('helix') ~= nil   -- (BG: Helix always gets day / weather, no obi needed)
    local b = 0
    if spell.element == world.weather_element then b = (tonumber(world.weather_intensity) or 1) >= 2 and 25 or 10 end
    if spell.element == world.day_element then b = b + 10 end
    if gsd.HYBRID_WS[spell.english] then
        if sets.Obi and b >= 20 then equip(sets.Obi) end
        return
    end
    if heal then                                    -- (cures, Drain, Aspir: the obi only, on its day or in its weather; qol.lua)
        if sets.Obi and b > 0 then equip(sets.Obi) end
        return
    end
    local t = spell.target
    local o = sets.Orpheus and t and t.type == 'MONSTER' and orpheus_bonus(t.distance) or 0
    if o < (tonumber((gsd.settings or {}).orpheus_min) or 4) then o = 0 end
    if helix then b = 0 end
    if sets.Obi and b > 0 and b >= o then equip(sets.Obi)
    elseif o > 0 then equip(sets.Orpheus) end
end

local NUKE_MAPS = {Helix = true, ElementalNinjutsu = true}
local function nuke(spell, map)
    return spell.skill == 'Elemental Magic' or spell.type == 'CorsairShot' or NUKE_MAPS[map or ''] or false
end

-- A second luopan or avatar can't be called while one is out. Casting a Geo- spell with a luopan out, or summoning another avatar or
-- spirit, first uses Full Circle / Release, then casts the spell again (his ask 2026-12-22). gsd_settings.auto_dismiss = false turns it off.
local DISMISS = {geo = {'/ja', 'Full Circle', 243, 2}, smn = {'/pet', 'Release', 172, 1.5}}
local dismissed = {}                                -- {spell name: time}: the recast after the dismiss goes through, even with lag

-- (a chain the library sends itself, like SMN's siphon, lets these casts through without a Full Circle / Release first)
function gsd.dismiss_skip(name, secs)
    dismissed[name] = os.time() + (secs or 0)        -- (secs: a cast that comes later in the chain gets that much longer)
end

function gsd.dismiss_first(spell, ev)
    if (gsd.settings or {}).auto_dismiss == false then return end
    if not (pet and pet.isvalid) then return end
    local d
    if spell.skill == 'Geomancy' and spell.english:find('^Geo%-') then
        d = DISMISS.geo
    elseif spell.type == 'SummonerPact' then
        if pet.name == spell.english then return end    -- (the same avatar again: the game says it's out already)
        d = DISMISS.smn
    end
    if not d then return end
    local t = os.time()
    if dismissed[spell.english] and t - dismissed[spell.english] < 8 then dismissed[spell.english] = nil return end
    local rc = windower.ffxi.get_ability_recasts and windower.ffxi.get_ability_recasts() or {}
    if (rc[d[3]] or 0) > 0 then
        add_to_chat(123, ('GSD: %s is not ready (%d s), so %s can\'t replace your %s yet.'):format(d[2], math.ceil(rc[d[3]]), spell.english,
            pet.name or 'pet'))
        ev.cancel = true
        return
    end
    dismissed[spell.english] = t
    ev.cancel = true
    local target = spell.type == 'SummonerPact' and '<me>' or (spell.target and spell.target.raw) or '<t>'
    add_to_chat(207, ('GSD: %s first, then %s'):format(d[2], spell.english))
    send_command(('input %s "%s" <me>; wait %s; input /ma "%s" %s'):format(d[1], d[2], d[4], spell.english, target))
end

-- Is this action still on recast? (seconds left; 0 = ready). Abilities count in seconds, spells in the game's own units: only "> 0" is used.
function gsd.recast_left(spell)
    local id = spell.recast_id or (spell.action_type == 'Magic' and spell.id) or nil
    if not id or not windower or not windower.ffxi then return 0 end
    local rc
    if spell.action_type == 'Magic' then rc = windower.ffxi.get_spell_recasts and windower.ffxi.get_spell_recasts()
    else rc = windower.ffxi.get_ability_recasts and windower.ffxi.get_ability_recasts() end
    return (type(rc) == 'table' and tonumber(rc[id])) or 0
end

-- Buffs the new action can't overwrite: the old one is cancelled just before it lands (as Mote's cancel_conflicting_buffs does), using
-- "cancel <buff id>", the command of Windower's Cancel addon (it has to be loaded: without it nothing is cancelled). If the action is still on recast it is stopped instead, so the buff isn't
-- thrown away for nothing. Buff ids from res\buffs.lua: Sneak 71, Stoneskin 37, Copy Image 66 / 444 / 445 / 446, Saber Dance 410,
-- Fan Dance 411. gsd_settings.auto_cancel = false turns all of it off (the Utsusemi: Ichi one too).
local function conflict(spell)
    local n, t = spell.english or '', spell.type
    if (n == 'Spectral Jig') and gsd.buff('Sneak') then
        return {cmd = 'cancel 71', delay = 0.2, buff = 'Sneak'}
    elseif n == 'Sneak' and spell.target and spell.target.type == 'SELF' and gsd.buff('Sneak') then
        return {cmd = 'cancel 71', buff = 'Sneak'}
    elseif n == 'Monomi: Ichi' and gsd.buff('Sneak') then
        return {cmd = '@wait 1.7; cancel 71', buff = 'Sneak'}                 -- (Monomi takes 1.5 s to cast)
    elseif n == 'Stoneskin' and gsd.buff('Stoneskin') then
        return {cmd = '@wait 1; cancel 37', buff = 'Stoneskin'}
    elseif n == 'Utsusemi: Ichi' and (gsd.buff('Copy Image') or gsd.buff('Copy Image (2)') or gsd.buff('Copy Image (3)')
        or gsd.buff('Copy Image (4+)')) then
        -- Utsusemi: Ichi can't overwrite Ni's shadows: they're cancelled just before it lands (BG Wiki Utsusemi)
        return {cmd = '@wait 1.7; cancel 66; cancel 444; cancel 445; cancel 446; cancel Copy Image; cancel Copy Image (2); cancel Copy Image (3)',
                buff = 'your shadows'}
    elseif (n == 'Trance' or t == 'Waltz') and gsd.buff('Saber Dance') then
        return {cmd = 'cancel 410', delay = 0.2, buff = 'Saber Dance'}      -- (no waltz while Saber Dance is up)
    elseif t == 'Samba' and gsd.buff('Fan Dance') then
        return {cmd = 'cancel 411', delay = 0.2, buff = 'Fan Dance'}        -- (no samba while Fan Dance is up)
    end
    return nil
end

function gsd.cancel_conflicts(spell, ev)
    if (gsd.settings or {}).auto_cancel == false then return end
    local c = conflict(spell)
    if not c then return end
    if gsd.recast_left(spell) > 0 then
        add_to_chat(123, ('GSD: %s is not ready: %s kept.'):format(spell.english, c.buff))
        ev.cancel = true
        return
    end
    if c.delay and type(cast_delay) == 'function' then pcall(cast_delay, c.delay) end   -- (the cancel lands first)
    send_command(c.cmd)
end

-- One Curing Waltz macro picks the tier (Mote's refine_waltz): by the HP missing (yours exactly; a party or alliance member's from their
-- HP %), your Dancer level (main or sub) and your TP: short on TP it drops a tier (not under Trance), under 200 TP it stops, and a waltz
-- on yourself at (nearly) full HP is stopped. A different tier is sent again as a normal /ja. gsd_settings.auto_waltz = false: off.
local WALTZ = {{'Curing Waltz', 200, 15}, {'Curing Waltz II', 350, 30}, {'Curing Waltz III', 500, 45}, {'Curing Waltz IV', 650, 70},
               {'Curing Waltz V', 800, 87}}                                   -- (name, TP cost, Dancer level)
local MAIN_HP = {200, 600, 1100, 1500}                                        -- (missing HP under these: tier 1, 2, 3, 4; more: 5)
local SUB_HP = {150, 300}
local waltz_sent = {}                                                         -- {tier: time}: the one we sent goes straight through

local function missing_hp(spell)
    local tg = spell.target or {}
    if tg.type == 'SELF' or (player and tg.name == player.name) then
        if not (player and player.max_hp and player.hp) then return nil end
        local miss, hpp = player.max_hp - player.hp, player.hpp or 100
        -- (GearSwap can keep an old, lower max HP, as in Salvage when Max HP Down is lifted: then the HP % knows better)
        if hpp > 0 and hpp <= 95 then miss = math.max(miss, math.floor(player.hp / (hpp / 100) - player.hp)) end
        return miss
    end
    local party = windower and windower.ffxi and windower.ffxi.get_party and windower.ffxi.get_party()
    if type(party) ~= 'table' then return nil end
    for _, k in ipairs({'p0', 'p1', 'p2', 'p3', 'p4', 'p5', 'a10', 'a11', 'a12', 'a13', 'a14', 'a15', 'a20', 'a21', 'a22', 'a23', 'a24', 'a25'}) do
        local m = party[k]
        if type(m) == 'table' and m.name == tg.name and m.hp and m.hpp and m.hpp > 0 then
            return math.floor(m.hp / (m.hpp / 100) - m.hp)
        end
    end
    return nil
end

function gsd.refine_waltz(spell, ev)
    if (gsd.settings or {}).auto_waltz == false or not player then return end
    local n = spell.english or ''
    if not n:find('^Curing Waltz') then return end
    local main = player.main_job == 'DNC'
    if not main and player.sub_job ~= 'DNC' then return end
    local tp = player.tp or 0
    if tp < 200 and not gsd.buff('Trance') then
        gsd.say(('not enough TP for a waltz (%d)'):format(tp))
        ev.cancel = true
        return
    end
    local t = os.time()
    if waltz_sent[n] and t - waltz_sent[n] < 3 then waltz_sent[n] = nil return end   -- (the one we just sent: no second guess, no loop)
    local lvl = main and player.main_job_level or (not main and player.sub_job_level) or nil
    local top = main and 5 or 3
    if lvl then while top > 1 and WALTZ[top][3] > lvl do top = top - 1 end end
    local cur = 1
    for i, w in ipairs(WALTZ) do if w[1] == n then cur = i end end
    local want = cur
    local miss = missing_hp(spell)
    if miss then
        local tg = spell.target or {}
        if miss < 40 and (tg.type == 'SELF' or tg.name == player.name) then   -- (others are still waltzed: it wakes them up)
            gsd.say('your HP is full: no waltz')
            ev.cancel = true
            return
        end
        local steps = main and MAIN_HP or SUB_HP
        want = #steps + 1
        for i, hp in ipairs(steps) do if miss < hp then want = i break end end
    end
    want = math.min(want, top)
    local note
    if tp < WALTZ[want][2] and not gsd.buff('Trance') then
        while want > 1 and WALTZ[want][2] > tp do want = want - 1 end
        note = ('not enough TP (%d): %s'):format(tp, WALTZ[want][1])
    end
    if note then gsd.say(note) end
    if WALTZ[want][1] ~= n then
        waltz_sent[WALTZ[want][1]] = t
        ev.cancel = true
        send_command(('input /ja "%s" %s'):format(WALTZ[want][1], (spell.target and spell.target.raw)
            or ((spell.target or {}).type == 'SELF' and '<me>' or '<t>')))
    end
end

function gsd.shared_precast(spell, map, ev)
    gsd.dismiss_first(spell, ev)
    if ev.cancel then return end
    gsd.refine_waltz(spell, ev)
    if ev.cancel then return end
    -- (the conflicting buffs are cancelled in precast() once the job's and your own rules have run: one of them may still stop it)
    if spell.type == 'WeaponSkill' and player then gsd.last_ws = {name = spell.english, tp = player.tp or 0} end   -- (Aftermath timers)
end

function gsd.shared_post_precast(spell, map)
    if state.TH.value and sets.TreasureHunter and spell.target and spell.target.type == 'MONSTER' and spell.type ~= 'WeaponSkill'
        and spell.skill ~= 'Geomancy' then          -- (a Geo- bubble keeps its handbell: a TH ammo would take it off)
        equip(sets.TreasureHunter)                  -- (tags the monster with your Treasure Hunter)
    end
    if spell.type == 'WeaponSkill' and gsd.ELEMENT_WS[spell.english] and (gsd.settings or {}).ws_obi ~= false then
        gsd.element_waist(spell)                    -- (Leaden Salute on Darksday, in Dark weather or under Voidstorm: sets.Obi)
    end
    if spell.type == 'WeaponSkill' then gsd.reive_ws() end
end

function gsd.shared_post_midcast(spell, map)
    if nuke(spell, map) then
        if sets.element and spell.element and sets.element[spell.element] then equip(sets.element[spell.element]) end   -- (gear for one element)
        if state.MagicBurst.value and sets.MagicBurst then equip(sets.MagicBurst) end
        gsd.element_waist(spell, map)
    elseif gsd.heal_obi then
        gsd.heal_obi(spell, map)                    -- (cures, Drain, Aspir on their day / in their weather: qol.lua)
    end
    if state.TH.value and sets.TreasureHunter and spell.target and spell.target.type == 'MONSTER' and spell.skill == 'Enfeebling Magic' then
        equip(sets.TreasureHunter)
    end
end

function gsd.shared_idle(s)
    -- (Scholar as your sub job: sets.buff.Sublimation, Embla Sash, while it charges; a main Scholar's own rules do it in jobs/sch.lua)
    if player and player.main_job ~= 'SCH' and sets.buff and sets.buff.Sublimation and gsd.buff('Sublimation: Activated') then
        s = set_combine(s, sets.buff.Sublimation)
    end
    if player and (player.mpp or 100) < 51 and sets.latent_refresh and state.IdleMode.value ~= 'DT'
            and state.IdleMode.value ~= 'PDT' then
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
    s = gsd.reive_step(s)                            -- (in a Reive: its neck; then what somebody is casting on you: received.lua)
    s = gsd.receive_step(s)
    if gsd.buff('Doom') and sets.buff.Doom then s = set_combine(s, sets.buff.Doom) end
    if gsd.job.last then s = gsd.call(gsd.job.last, s) or s end      -- (the job's final word: GEO empties the ammo for a handbell)
    return s
end

local HASTE_BUFFS = {haste = true, march = true, embrava = true, ['mighty guard'] = true, ['geo-haste'] = true, ['indi-haste'] = true}

-- Countdowns (Windower's Timers plugin; gsd_settings.timers = false: none): Weakness and Aftermath, from the buff's real time left when
-- GearSwap gives it (buff details), else Weakness 300 s / relic Aftermath 20 s per 1000 TP (Mote's numbers, at today's TP scale).
local AFTERMATH = {['aftermath'] = 'Aftermath', ['aftermath: lv.1'] = 'Aftermath: Lv.1', ['aftermath: lv.2'] = 'Aftermath: Lv.2',
                   ['aftermath: lv.3'] = 'Aftermath: Lv.3'}
local function time_left(details)
    local d = type(details) == 'table' and tonumber(details.duration) or nil
    if d and d > 0 and d < 7200 then return d end
    return nil
end

local function buff_timers(b, gain, details)
    if b == 'weakness' then
        if gain then gsd.timer('Weakness', time_left(details) or 300) else gsd.timer_del('Weakness') end
    elseif AFTERMATH[b] then
        local name = AFTERMATH[b]
        if not gain then gsd.timer_del(name) return end
        for _, other in pairs(AFTERMATH) do if other ~= name then gsd.timer_del(other) end end   -- (a new level replaces the old one)
        local secs = time_left(details)
        if not secs and b == 'aftermath' and gsd.last_ws then secs = math.max(20, math.floor(gsd.last_ws.tp * 0.02)) end
        if secs then gsd.timer(name, secs) end
    end
end

function gsd.shared_buff_change(buff, gain, details)
    local b = (buff or ''):lower()
    buff_timers(b, gain, details)
    if b == 'reive mark' or b:find('^sublimation') and player and player.main_job ~= 'SCH' and not (midaction and midaction()) then
        gsd.equip_status()                          -- (the Reive neck on / off: received.lua)
    elseif b == 'weakness' then
        gsd.equip_status()                          -- (sets.idle.Weak while weakened, the normal idle after: sets.lua)
    elseif b == 'doom' then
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
