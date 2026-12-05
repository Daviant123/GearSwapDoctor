-- Scholar (GSD-Include). Sets this uses, besides the usual ones (the usual Selindrile / Mote names):
--   sets.midcast.Helix, .Kaustra, .Storm, .Impact, ['Elemental Magic'][.HighTierNuke / .LowTierNuke][.<CastingMode>]
--   sets.midcast.MndEnfeebles / .IntEnfeebles / .ElementalEnfeeble, .Cure, .LightWeatherCure / .LightDayCure, .Regen ...
--   sets.buff.Ebullience / .Klimaform / .Immanence   on nukes (Klimaform only when the weather matches the spell)
--   sets.buff.Perpetuance                             on enhancing magic       sets.buff.Rapture   on cures
--   sets.buff.Celerity / .Alacrity                    casting white / black magic under them (cast time)
--   sets.buff.Penury / .Parsimony                     casting under them (MP)
--   sets.buff.Sublimation                             idle while Sublimation charges
gsd.job = {
    buffs = {'Ebullience', 'Rapture', 'Perpetuance', 'Immanence', 'Klimaform', 'Light Arts', 'Dark Arts', 'Addendum: White',
             'Addendum: Black', 'Sublimation: Activated', 'Celerity', 'Alacrity', 'Penury', 'Parsimony'},
    modes = {CastingMode = {'Normal', 'Resistant'}, IdleMode = {'Normal', 'DT', 'Refresh'}},
}

local LOW_TIER = {Stone = true, Water = true, Aero = true, Fire = true, Blizzard = true, Thunder = true}

function gsd.job.spell_map(spell, map)
    if spell.skill == 'Elemental Magic' and map ~= 'Helix' then
        if spell.english:find('^Kaustra') then return 'Kaustra' end
        local base, tier = spell.english:match('^(%a+) ?([IVX]*)$')
        if base and LOW_TIER[base] and (tier == '' or tier == 'I' or tier == 'II') then return 'LowTierNuke' end
        if base and LOW_TIER[base] then return 'HighTierNuke' end
    end
    return map
end

-- Reraise needs Addendum: White (his ask 2026-12-04: "if i try to cast reraise or type reraise then light arts and addendum white
-- mage both go off to cast it"): a Reraise without it is stopped, and Light Arts (if it isn't up), Addendum: White and the Reraise go
-- off one after the other. //gs c reraise does the same with the best Reraise you know. Normal game commands only.
local RERAISE = {{848, 'Reraise IV'}, {142, 'Reraise III'}, {141, 'Reraise II'}, {135, 'Reraise'}}
local last_rr = -100

local function best_reraise()
    local ok, known = pcall(windower.ffxi.get_spells)
    local r = rawget(_G, 'res')
    local jid = player and player.main_job_id
    for _, s in ipairs(RERAISE) do
        local sp = r and r.spells and r.spells[s[1]]
        local lv = sp and sp.levels and jid and sp.levels[jid]
        if ok and type(known) == 'table' and known[s[1]] and lv and lv <= (player.main_job_level or 99) then return s[2] end
    end
    return 'Reraise'
end

local function now() return os.time() end

function gsd.reraise(name)
    name = name or best_reraise()
    if player.main_job ~= 'SCH' or gsd.buff('Addendum: White') then
        send_command('@input /ma "' .. name .. '" <me>')
        return
    end
    last_rr = now()
    local cmd = ''
    if not gsd.buff('Light Arts') then cmd = 'input /ja "Light Arts" <me>; wait 1.5; ' end
    cmd = cmd .. 'input /ja "Addendum: White" <me>; wait 1.5; input /ma "' .. name .. '" <me>'
    gsd.say(name .. ': ' .. (gsd.buff('Light Arts') and '' or 'Light Arts, ') .. 'Addendum: White first')
    send_command('@' .. cmd)
end

function gsd.job.precast(spell, map, ev)
    if not (spell.english or ''):find('^Reraise') or player.main_job ~= 'SCH' or gsd.buff('Addendum: White') then return end
    if now() - last_rr < 8 then return end               -- (it was just asked for: the game says what's wrong, no loop)
    ev.cancel = true
    gsd.reraise(spell.english)
end

function gsd.job.command(args)
    if (args[1] or ''):lower() == 'reraise' then gsd.reraise() return true end
end

function gsd.job.post_precast(spell, map, ev)
    if spell.action_type ~= 'Magic' then return end
    if spell.type == 'WhiteMagic' and gsd.buff('Celerity') and sets.buff.Celerity then equip(sets.buff.Celerity) end
    if spell.type == 'BlackMagic' and gsd.buff('Alacrity') and sets.buff.Alacrity then equip(sets.buff.Alacrity) end
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.action_type ~= 'Magic' then return end
    if spell.skill == 'Elemental Magic' then
        if gsd.buff('Ebullience') and sets.buff.Ebullience then equip(sets.buff.Ebullience) end
        if gsd.buff('Klimaform') and world and spell.element == world.weather_element and sets.buff.Klimaform then equip(sets.buff.Klimaform) end
        if gsd.buff('Immanence') and sets.buff.Immanence then equip(sets.buff.Immanence) end
    elseif spell.skill == 'Enhancing Magic' and gsd.buff('Perpetuance') and sets.buff.Perpetuance then
        equip(sets.buff.Perpetuance)
    end
    if (map == 'Cure' or map == 'Curaga') then
        if world and world.weather_element == 'Light' and sets.midcast.LightWeatherCure then equip(sets.midcast.LightWeatherCure)
        elseif world and world.day_element == 'Light' and sets.midcast.LightDayCure then equip(sets.midcast.LightDayCure) end
        if gsd.buff('Rapture') and sets.buff.Rapture then equip(sets.buff.Rapture) end
    end
    if spell.type == 'WhiteMagic' and gsd.buff('Penury') and sets.buff.Penury then equip(sets.buff.Penury) end
    if spell.type == 'BlackMagic' and gsd.buff('Parsimony') and sets.buff.Parsimony then equip(sets.buff.Parsimony) end
end

function gsd.job.idle(s)
    if gsd.buff('Sublimation: Activated') and sets.buff.Sublimation then return set_combine(s, sets.buff.Sublimation) end
    return s
end
