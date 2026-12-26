-- Ranger (GSD-Include). Ranged mode: Alt+F9. Sets this uses, besides the usual ones:
--   sets.precast.RA                     starting a shot: Snapshot / Rapid Shot (Snapshot caps at 70 % with 5/5 merits, 60 from gear)
--   sets.precast.RA.Flurry1 / .Flurry2  the same under Flurry / Flurry II (they cut the delay: less Snapshot needed)
--   sets.midcast.RA [.Acc]              the shot (Ranged mode Acc)
--   sets.buff.Barrage / sets.buff['Double Shot']   the shot under Barrage / Double Shot
--   sets.precast.WS['Last Stand' / 'Trueflight' / 'Wildfire' / 'Jishnu's Radiance' / 'Coronach' / 'Apex Arrow' ...]
--   sets.precast.JA['Eagle Eye Shot' / 'Sharpshot' / 'Barrage' / 'Velocity Shot' / 'Unlimited Shot' / 'Double Shot' / 'Decoy Shot' ...]
-- Ammo (gsd_settings.ammo_check = false turns these off):
--   gsd_settings.ammo = {ra = 'Chrono Arrow', ws = 'Chrono Arrow', mws = 'Chrono Arrow', us = 'Hauksbok Arrow', warn = 15,
--                        keep = {"Yoichi's Arrow"}}   (all optional)
--   ra / ws / mws: the ammo put on for shots, ranged weapon skills and magic ones (Trueflight, Wildfire). us: your Unlimited Shot ammo,
--   put on while Unlimited Shot is up (it isn't used up then) and never fired without it. A shot is stopped when you have none of its
--   ammo left, with a warning once at <warn> or fewer (15). Hauksbok Arrows / Bullets, Animikii Bullets and the keep list are never
--   fired without Unlimited Shot.
gsd.job = {
    buffs = {'Barrage', 'Double Shot', 'Unlimited Shot', 'Velocity Shot', 'Camouflage', 'Decoy Shot', 'Hover Shot', 'Flurry'},
    modes = {RangedMode = {'Normal', 'Acc'}, OffenseMode = {'Normal', 'Acc'}},
}

function gsd.job.precast(spell, map, ev)
    gsd.job.ammo_check(spell, map, ev)
end

function gsd.job.post_precast(spell, map, ev)
    gsd.job.wear_ammo(spell)
    if spell.action_type ~= 'Ranged Attack' then return end
    local f = buffactive and (buffactive[581] and 'Flurry2' or buffactive[265] and 'Flurry1')
    if f and type(sets.precast.RA) == 'table' and sets.precast.RA[f] then equip(sets.precast.RA[f]) end
end

function gsd.job.post_midcast(spell, map, ev)
    gsd.job.wear_ammo(spell)
    if spell.action_type ~= 'Ranged Attack' then return end
    if gsd.buff('Barrage') and sets.buff.Barrage then equip(sets.buff.Barrage) end
    if gsd.buff('Double Shot') and sets.buff['Double Shot'] then equip(sets.buff['Double Shot']) end
end

------------------------------------------------------------------------------------------------ ammo
local BAGS = {'inventory', 'wardrobe', 'wardrobe2', 'wardrobe3', 'wardrobe4', 'wardrobe5', 'wardrobe6', 'wardrobe7', 'wardrobe8'}
local PRICEY = {['Hauksbok Arrow'] = true, ['Hauksbok Bullet'] = true, ['Animikii Bullet'] = true}   -- (hard to get: never wasted)
local MAGIC_WS = {Trueflight = true, Wildfire = true}

-- how many you carry where a bow / gun can use them (inventory and wardrobes); nil when GearSwap hasn't read your bags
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

local function settings_ammo()
    local a = (gsd.settings or {}).ammo
    return type(a) == 'table' and a or {}
end

local function set_ammo(s)
    local v = type(s) == 'table' and s.ammo
    return type(v) == 'table' and v.name or v
end

-- the ammo gsd_settings.ammo picks for this action, and its kind ('ra' / 'ws'); nil kind = it shoots nothing
local function ammo_for(spell)
    local a = settings_ammo()
    local ws = spell.type == 'WeaponSkill' and (spell.skill == 'Archery' or spell.skill == 'Marksmanship')
    if spell.action_type ~= 'Ranged Attack' and not ws then return nil, nil end
    if a.us and gsd.buff('Unlimited Shot') and count(a.us) ~= 0 then return a.us, 'us' end
    if ws then return (MAGIC_WS[spell.english] and a.mws) or a.ws or a.ra, 'ws' end
    return a.ra, 'ra'
end

local warned = {}
function gsd.job.ammo_check(spell, map, ev)
    if (gsd.settings or {}).ammo_check == false then return end
    local want, kind = ammo_for(spell)
    if not kind then return end
    local a = settings_ammo()
    local eq = player and player.equipment or {}
    local b = want or (kind == 'ra' and set_ammo(gsd.midcast_set(spell, map))) or set_ammo(gsd.precast_set(spell, map))
        or (type(eq.ammo) == 'table' and eq.ammo.name or eq.ammo)
    if not b or b == '' or b == 'empty' then return end
    if not gsd.buff('Unlimited Shot') then              -- (under Unlimited Shot the shot uses nothing up)
        local keep = (PRICEY[b] and b ~= want) or b == a.us
        for _, k in ipairs(a.keep or {}) do if k == b then keep = true end end
        if keep then
            gsd.say(spell.english .. ' stopped: it would use up your ' .. b .. ' (Unlimited Shot is not up)')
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

-- the ammo from gsd_settings.ammo goes on over the set's own (precast and again at midcast, so the set doesn't swap it)
function gsd.job.wear_ammo(spell)
    if (gsd.settings or {}).ammo_check == false then return end
    local want = ammo_for(spell)
    if want then equip({ammo = want}) end
end
