-- Corsair (GSD-Include). Ranged mode: Alt+F9; Luzaf's Ring on / off: Ctrl+`. Sets this uses, besides the usual ones:
--   sets.precast.CorsairRoll [['Chaos Roll'] ...]   rolls (Phantom Roll +, duration); Double-Up uses it too
--   sets.precast.LuzafRing         rolls with Luzaf's Ring (double the area) while LuzafRing is on
--   sets.precast.CorsairShot       Quick Draw damage shots (the obi goes on when the day / weather helps)
--   sets.precast.CorsairShot.Debuff    Light Shot / Dark Shot (magic accuracy)
--   sets.precast.RA [.Flurry1 / .Flurry2], sets.midcast.RA [.Acc], sets.buff['Triple Shot'] [.Crit]
--                                  (Mote names work too: sets.buff.Tripleshot / TripleShot, and TripleshotCrit in Crit mode)
--   sets.precast.WS['Leaden Salute' / 'Last Stand' / 'Wildfire' / 'Savage Blade' ...]
--   sets.Obi                       Leaden Salute, Wildfire, Aeolian Edge, Quick Draw on their element's day / in its weather (Hot Shot: both, or double weather)
--   sets.Orpheus                   the same when the monster is close (Orpheus's Sash; optional): whichever adds more
-- After each roll: what it boosts and its lucky / unlucky numbers (gsd_settings.roll_info = false: not).
-- Bullets (gsd_settings.ammo_check = false turns these off):
--   gsd_settings.ammo = {ra = 'Chrono Bullet', ws = 'Chrono Bullet', mws = 'Living Bullet', qd = 'Hauksbok Bullet', warn = 15,
--                        keep = {'Animikii Bullet'}}   (all optional)
--   ra / ws / mws / qd: the bullet put on for shots, ranged weapon skills, magic weapon skills (Leaden Salute, Wildfire, Hot Shot) and
--   Quick Draw. A shot or Quick Draw is stopped when you have none of its bullet left, with a warning once at <warn> or fewer (15).
--   The Quick Draw bullet, Hauksbok and Animikii Bullets and the keep list are never fired by a shot or weapon skill (they cost a lot).
gsd.job = {
    buffs = {'Triple Shot', 'Snake Eye', 'Crooked Cards', 'Flurry'},
    modes = {RangedMode = {'Normal', 'Acc'}, OffenseMode = {'Normal', 'Acc'}},
    keys = {{'^`', 'toggle LuzafRing'}},
}

function gsd.job.setup()
    state.LuzafRing = gsd.mode(true, "Luzaf's Ring")
    gsd.job.watch_refusals()
end

function gsd.job.spell_map(spell, map)
    if spell.english == 'Double-Up' then return 'CorsairRoll' end
    return map
end

function gsd.job.precast(spell, map, ev)
    gsd.job.ammo_check(spell, map, ev)
    if ev.cancel then return end
    -- Double-Up is a job ability: give it the roll set
    if spell.english == 'Double-Up' and sets.precast.CorsairRoll then
        equip(sets.precast.CorsairRoll) ev.handled = true
    end
end

function gsd.job.post_precast(spell, map, ev)
    gsd.job.wear_bullet(spell)
    if (spell.type == 'CorsairRoll' or spell.english == 'Double-Up') then
        if state.LuzafRing.value and sets.precast.LuzafRing then equip(sets.precast.LuzafRing) end
    elseif spell.type == 'CorsairShot' then
        if (spell.english == 'Light Shot' or spell.english == 'Dark Shot') and type(sets.precast.CorsairShot) == 'table'
                and sets.precast.CorsairShot.Debuff then
            equip(sets.precast.CorsairShot.Debuff)
        else
            gsd.element_waist(spell)
        end
    elseif spell.action_type == 'Ranged Attack' then
        local f = buffactive and (buffactive[581] and 'Flurry2' or buffactive[265] and 'Flurry1')
        if f and type(sets.precast.RA) == 'table' and sets.precast.RA[f] then equip(sets.precast.RA[f]) end
    end
end

function gsd.job.post_midcast(spell, map, ev)
    gsd.job.wear_bullet(spell)
    if spell.action_type == 'Ranged Attack' and gsd.buff('Triple Shot') then
        local ts = gsd.job.triple_shot_set()
        if ts then equip(ts) end
    end
end

-- the Triple Shot set: sets.buff['Triple Shot'] (or Mote's Tripleshot / TripleShot); in Crit ranged mode its .Crit
-- (or Mote's TripleshotCrit) when there is one
function gsd.job.triple_shot_set()
    local b = sets.buff or {}
    local ts = b['Triple Shot'] or b.Tripleshot or b.TripleShot
    local crit = state.RangedMode and state.RangedMode.value == 'Crit'
    if crit then
        local c = (type(ts) == 'table' and ts.Crit) or b.TripleshotCrit or b.TripleShotCrit
        if c then return c end
    end
    return ts
end

------------------------------------------------------------------------------------------------ roll info
-- {lucky, unlucky, what it boosts} (BG Wiki Phantom Roll pages; names as res/job_abilities.lua spells them)
local ROLLS = {
    ["Fighter's Roll"] = {5, 9, 'Double Attack'}, ["Monk's Roll"] = {3, 7, 'Subtle Blow'}, ["Healer's Roll"] = {3, 7, 'Cure potency received'},
    ["Wizard's Roll"] = {5, 9, 'Magic Attack'}, ["Warlock's Roll"] = {4, 8, 'Magic Accuracy'}, ["Rogue's Roll"] = {5, 9, 'Critical hit rate'},
    ["Gallant's Roll"] = {3, 7, 'Defense'}, ['Chaos Roll'] = {4, 8, 'Attack'}, ['Beast Roll'] = {4, 8, 'Pet Attack'},
    ['Choral Roll'] = {2, 6, 'Spell interruption down'}, ["Hunter's Roll"] = {4, 8, 'Accuracy'}, ['Samurai Roll'] = {2, 6, 'Store TP'},
    ['Ninja Roll'] = {4, 8, 'Evasion'}, ['Drachen Roll'] = {4, 8, 'Pet Accuracy'}, ["Evoker's Roll"] = {5, 9, 'Refresh'},
    ["Magus's Roll"] = {2, 6, 'Magic Defense'}, ["Corsair's Roll"] = {5, 9, 'Experience points'}, ['Puppet Roll'] = {3, 7, 'Pet magic attack / accuracy'},
    ["Dancer's Roll"] = {3, 7, 'Regen'}, ["Scholar's Roll"] = {2, 6, 'Conserve MP'}, ["Bolter's Roll"] = {3, 9, 'Movement speed'},
    ["Caster's Roll"] = {2, 7, 'Fast Cast'}, ["Courser's Roll"] = {3, 9, 'Snapshot'}, ["Blitzer's Roll"] = {4, 9, 'Attack delay down'},
    ["Tactician's Roll"] = {5, 8, 'Regain'}, ["Allies' Roll"] = {3, 10, 'Skillchain damage'}, ["Miser's Roll"] = {5, 7, 'Save TP'},
    ["Companion's Roll"] = {2, 10, 'Pet Regain and Regen'}, ["Avenger's Roll"] = {4, 8, 'Counter'},
    ["Naturalist's Roll"] = {3, 7, 'Enhancing magic duration'}, ["Runeist's Roll"] = {4, 8, 'Magic Evasion'},
}
gsd.job.rolls = ROLLS

local function luzaf_on()
    local eq = player and player.equipment or {}
    for _, k in ipairs({'ring1', 'ring2', 'left_ring', 'right_ring'}) do
        local v = eq[k]
        if (type(v) == 'table' and v.name or v) == "Luzaf's Ring" then return true end
    end
    return false
end

function gsd.job.aftercast(spell, map, ev)
    if spell.interrupted or spell.type ~= 'CorsairRoll' or (gsd.settings or {}).roll_info == false then return end
    local r = ROLLS[spell.english or '']
    if not r then return end
    gsd.say(('%s: %s. Lucky %d, unlucky %d. Range %s'):format(spell.english, r[3], r[1], r[2],
        luzaf_on() and "16' (Luzaf's Ring)" or "8'"))
end

------------------------------------------------------------------------------------------------ bullets
local BAGS = {'inventory', 'wardrobe', 'wardrobe2', 'wardrobe3', 'wardrobe4', 'wardrobe5', 'wardrobe6', 'wardrobe7', 'wardrobe8'}
local PRICEY = {['Hauksbok Bullet'] = true, ['Animikii Bullet'] = true}   -- (never shot by accident: they're hard to get)
local MAGIC_WS = {['Leaden Salute'] = true, Wildfire = true, ['Hot Shot'] = true}

-- how many you carry where a gun can use them (inventory and wardrobes); nil when GearSwap hasn't read your bags
local function count(name)
    local seen, n = false, 0
    for _, b in ipairs(BAGS) do
        local bag = type(player) == 'table' and player[b]
        if type(bag) == 'table' then
            seen = true
            local it = bag[name]
            if type(it) == 'table' then n = n + (tonumber(it.count) or 1) elseif it then n = n + 1 end
        end
    end
    return seen and n or nil
end

local warned = {}
local function bullet_for(spell)
    local a = (gsd.settings or {}).ammo
    a = type(a) == 'table' and a or {}
    if spell.type == 'CorsairShot' then return a.qd, 'qd' end
    if spell.action_type == 'Ranged Attack' then return a.ra, 'ra' end
    if spell.type == 'WeaponSkill' and spell.skill == 'Marksmanship' then
        if MAGIC_WS[spell.english] then return a.mws or a.ws, 'ws' end
        return a.ws or a.ra, 'ws'
    end
    return nil, nil
end

-- the bullet a set names (nil when it names none)
local function set_ammo(s)
    local v = type(s) == 'table' and s.ammo
    return type(v) == 'table' and v.name or v
end

function gsd.job.ammo_check(spell, map, ev)
    if (gsd.settings or {}).ammo_check == false then return end
    local want, kind = bullet_for(spell)
    if not kind then return end
    local a = type((gsd.settings or {}).ammo) == 'table' and gsd.settings.ammo or {}
    local eq = player and player.equipment or {}
    -- (the bullet that will be in the slot: the setting's, else the shot's / weapon skill's set's, else the one worn now)
    local b = want or (kind == 'ra' and set_ammo(gsd.midcast_set(spell, map))) or set_ammo(gsd.precast_set(spell, map))
        or (type(eq.ammo) == 'table' and eq.ammo.name or eq.ammo)
    if not b or b == '' or b == 'empty' then return end
    if kind ~= 'qd' then                               -- (Quick Draw doesn't use the bullet up; a shot does)
        local keep = (PRICEY[b] and b ~= want) or b == a.qd
        for _, k in ipairs(a.keep or {}) do if k == b then keep = true end end
        if keep then
            gsd.say(spell.english .. ' stopped: it would fire your ' .. b)
            ev.cancel = true
            return
        end
    end
    local n = count(b)
    if n == nil then return end
    if n == 0 then
        add_to_chat(167, 'GSD: no ' .. b .. ' left: ' .. spell.english .. ' stopped')
        ev.cancel = true
        return
    end
    local warn = tonumber(a.warn) or 15
    if n <= warn then
        if not warned[b] then warned[b] = true add_to_chat(167, ('GSD: only %d %s left'):format(n, b)) end
    else
        warned[b] = nil
    end
end

-- the bullet from gsd_settings.ammo goes on over the set's own (precast and again at midcast, so the set doesn't swap it)
function gsd.job.wear_bullet(spell)
    if (gsd.settings or {}).ammo_check == false then return end
    local want = bullet_for(spell)
    if want then equip({ammo = want}) end
end

------------------------------------------------------------------------------------------------ refused shots
-- "You do not have an appropriate ranged weapon equipped": the game checks the gun and bullet slots before GearSwap's
-- swap for the shot arrives, so an empty bullet slot (a stack used up) refuses every shot. GSD then says what the two
-- slots really hold and puts the shot bullet on with a plain /equip (gsd_settings.refused_shot = false: not).
local function slot_item(eq, slot)
    local idx = eq[slot]
    if not idx or idx == 0 then return nil end
    local ok, it = pcall(windower.ffxi.get_items, eq[slot .. '_bag'] or 0, idx)
    if not ok or type(it) ~= 'table' or not it.id or it.id == 0 then return nil end
    local items = type(gearswap) == 'table' and gearswap.res and gearswap.res.items or (res and res.items) or {}
    local r = items[it.id]
    return r and (r.english or r.en) or ('item ' .. it.id), tonumber(it.count) or 1
end

function gsd.job.shot_refused()
    if (gsd.settings or {}).refused_shot == false then return end
    local now = os.clock()
    if now - (gsd.job.refused_at or -99) < 3 then return end
    gsd.job.refused_at = now
    local ok, eq = pcall(windower.ffxi.get_items, 'equipment')
    if not ok or type(eq) ~= 'table' then return end
    local gun = slot_item(eq, 'range')
    local bullet, n = slot_item(eq, 'ammo')
    gsd.say(('the game refused the shot. Gun slot: %s. Bullet slot: %s'):format(gun or 'empty',
        bullet and (bullet .. ' x' .. n) or 'empty'))
    local a = type((gsd.settings or {}).ammo) == 'table' and gsd.settings.ammo or {}
    local want = a.ra or set_ammo(sets.midcast and sets.midcast.RA) or set_ammo(sets.precast and sets.precast.RA)
    if not gun then
        gsd.say('put your gun on (or pick a weapon set: Ctrl+F8)')
    elseif want and bullet ~= want then
        if (count(want) or 1) > 0 then
            gsd.say('putting on ' .. want)
            send_command('input /equip ammo "' .. want .. '"')
        else
            gsd.say('no ' .. want .. ' left in your inventory or wardrobes')
        end
    end
end

function gsd.job.watch_refusals()
    if gsd.job.refusal_event or not (windower and windower.register_event) then return end
    gsd.job.refusal_event = windower.register_event('incoming text', function(original)
        if type(original) == 'string' and original:find('appropriate ranged weapon', 1, true) then
            pcall(gsd.job.shot_refused)
        end
    end)
end
