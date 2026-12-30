-- GSD-Include ready: an action that can't go off is stopped before any gear changes (2026-12-30, as Selindrile's check_recast / check_cost /
-- check_silence do). GearSwap dresses for every press, so one on recast put your fast cast gear on for nothing - in the middle of a fight that is
-- your damage taken or your TP gear gone for a moment. A stopped press sends nothing and changes nothing; the chat says why.
--   asleep, petrified, stunned, terrorized, charmed: nothing goes off      silenced / muted: no magic      amnesia: no abilities or weapon skills
--   under 1000 TP: no weapon skill      still on recast      not enough MP
-- gsd_settings.press_guard = false: off.

local HELD = {{'sleep', 'asleep'}, {'Lullaby', 'asleep'}, {'petrification', 'petrified'}, {'stun', 'stunned'}, {'terror', 'terrorized'},
              {'charm', 'charmed'}}
-- Charges share one timer that keeps counting while you still have some left (Ready, Quick Draw, stratagems): never judged by it.
local CHARGES = {[102] = true, [195] = true, [231] = true, [255] = true}
local EARLY = 0.7                                  -- (seconds: a press this close to ready goes through, the server is ahead of the shown timer)

local function off() return (gsd.settings or {}).press_guard == false end

local function clock(s)
    s = math.ceil(s)
    return ('%d:%02d'):format(math.floor(s / 60), s % 60)
end

-- what state you're in: asleep, silenced, amnesia, no TP. Returns why, or nil.
function gsd.not_able(spell)
    if off() or not spell then return nil end
    for _, h in ipairs(HELD) do if gsd.buff(h[1]) then return "you're " .. h[2] end end
    if spell.action_type == 'Magic' then
        if gsd.buff('silence') then return "you're silenced" end
        if gsd.buff('mute') then return "you're muted" end
    elseif spell.action_type == 'Ability' or spell.type == 'WeaponSkill' then
        if gsd.buff('amnesia') then return 'you have amnesia' end       -- (impairment stops only some of them: left to the game)
    end
    if spell.type == 'WeaponSkill' and player and tonumber(player.tp) and player.tp < 1000 then return player.tp .. ' TP' end
    return nil
end

-- the MP a spell takes now (BG Wiki: your Arts' own magic -10 %, the other's +10 %, Penury / Parsimony half, Manafont / Manawell none)
function gsd.mp_needed(spell)
    local cost = tonumber(spell.mp_cost) or 0
    if cost <= 0 or gsd.buff('Manafont') or gsd.buff('Manawell') then return 0 end
    local white, black = spell.type == 'WhiteMagic', spell.type == 'BlackMagic'
    if white and gsd.buff('Penury') or black and gsd.buff('Parsimony') then return math.floor(cost * 0.5) end
    local light = gsd.buff('Light Arts') or gsd.buff('Addendum: White')
    local dark = gsd.buff('Dark Arts') or gsd.buff('Addendum: Black')
    if white and light or black and dark then return math.floor(cost * 0.9) end
    if white and dark or black and light then return math.floor(cost * 1.1) end
    return cost
end

-- recast and MP. Returns why, or nil.
function gsd.not_ready(spell)
    if off() or not spell then return nil end
    local magic = spell.action_type == 'Magic'
    if magic and not gsd.buff('Chainspell')
        or spell.action_type == 'Ability' and spell.type ~= 'WeaponSkill' and not CHARGES[spell.recast_id or -1]
            and not (tostring(spell.type):find('^BloodPact') and (gsd.buff('Astral Conduit') or gsd.buff('Apogee'))) then
        local left = gsd.recast_left(spell)
        if magic then left = left / 60 end          -- (the game counts spells in sixtieths of a second)
        if left > EARLY then return 'not ready (' .. clock(left) .. ')' end
    end
    if magic and player and tonumber(player.mp) then
        local need = gsd.mp_needed(spell)
        if player.mp < need then return ('not enough MP (%d of %d)'):format(player.mp, need) end
    end
    return nil
end

-- say it once: the same press again within 2 seconds stays quiet
local said = {}
function gsd.stopped(spell, why)
    local n = spell.english or spell.name or '?'
    local key, t = n .. why:sub(1, 6), os.clock()
    if not said[key] or t - said[key] > 2 then
        said[key] = t
        add_to_chat(123, ('GSD: %s: %s'):format(n, why))
    end
end
