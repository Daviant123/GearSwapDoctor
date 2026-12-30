-- Puppetmaster (GSD-Include). Automaton mode: Ctrl+` (Melee, Tank, Ranged, Nuke, Heal). Sets this uses, besides the usual ones:
--   sets.idle.Pet / sets.idle.Pet.Engaged [.Melee / .Tank / .Ranged / .Nuke / .Heal]   with the automaton out / fighting
--   sets.engaged.Pet                     you and the automaton both fighting (not with a healer automaton: then sets.engaged)
--   sets.midcast.Pet.PetWSGear           the automaton's weapon skills (it uses them on its own: pet midcast)
--   sets.midcast.Pet.Magic               the automaton's spells
--   sets.precast.JA.Maneuver / .Repair / ['Deus Ex Automata'] / .Overdrive ...;  sets.buff.Overdrive
-- The automaton mode follows the head you put on it (Harlequin: Melee, Valoredge: Tank, Sharpshot: Ranged, Stormwaker / Spiritreaver:
--   Nuke, Soulsoother: Heal; as Kinematics' PUP file does) when it's called; gsd_settings.pup_head_mode = false: you pick it by hand.
-- //gs c maneuver 1-4: that maneuver for the automaton mode (Melee: Fire, Thunder, Wind, Light ...). Your own lists:
--   gsd_settings.maneuvers = {Melee = {'Fire', 'Thunder', 'Wind', 'Light'}, Tank = {...}, ...}
gsd.job = {
    buffs = {'Overdrive'},
    modes = {IdleMode = {'Normal', 'DT', 'PetDT'}, HybridMode = {'Normal', 'DT', 'Pet'}},
    keys = {{'^`', 'cycle PetMode'}},
    help = {'//gs c maneuver 1-4: that maneuver for the automaton mode (gsd_settings.maneuvers = {Melee = {...}} changes them)',
            '  The automaton mode follows its head when it is called (gsd_settings.pup_head_mode = false: by hand)'},
}

-- the head's job (res/items.lua names), and each mode's maneuvers in the order //gs c maneuver 1-4 uses them
local HEAD_MODE = {['Harlequin Head'] = 'Melee', ['Valoredge Head'] = 'Tank', ['Sharpshot Head'] = 'Ranged', ['Stormwaker Head'] = 'Nuke',
                   ['Spiritreaver Head'] = 'Nuke', ['Soulsoother Head'] = 'Heal'}
local MANEUVERS = {Melee = {'Fire', 'Thunder', 'Wind', 'Light'}, Tank = {'Earth', 'Light', 'Fire', 'Dark'},
                   Ranged = {'Wind', 'Fire', 'Thunder', 'Light'}, Nuke = {'Ice', 'Dark', 'Light', 'Earth'},
                   Heal = {'Light', 'Dark', 'Water', 'Earth'}}
gsd.job.head_mode, gsd.job.maneuvers = HEAD_MODE, MANEUVERS

-- the automaton's head: GearSwap's pet.head, else the game's own data (head ids are items 0x2000 + n)
local function head_of(p)
    local h = (type(p) == 'table' and p.head) or (pet and pet.head)
    if h then return h end
    local ok, mj = pcall(function() return windower.ffxi.get_mjob_data() end)
    local items = gearswap and gearswap.res and gearswap.res.items
    if ok and type(mj) == 'table' and mj.head and type(items) == 'table' then
        local it = items[mj.head] or items[0x2000 + mj.head]   -- (GearSwap's own data gives the full item id)
        return it and (it.en or it.english)
    end
end

function gsd.job.mode_from_head(p)
    if (gsd.settings or {}).pup_head_mode == false or not state.PetMode then return end
    local m = HEAD_MODE[head_of(p) or '']
    if m and state.PetMode.value ~= m then
        state.PetMode:set(m)
        gsd.say('Automaton: ' .. m .. ' (its head)')
        gsd.call(gsd.hud_update)
    end
end

function gsd.job.setup()
    state.PetMode = gsd.mode({'Melee', 'Tank', 'Ranged', 'Nuke', 'Heal'}, 'Automaton')
    if pet and pet.isvalid then gsd.job.mode_from_head(pet) end
end

function gsd.job.after_modes()                -- (the saved PetMode is read after setup: the head wins again when the automaton is out)
    if pet and pet.isvalid then gsd.job.mode_from_head(pet) end
end

function gsd.job.pet_change(p, gain)
    if gain then gsd.job.mode_from_head(p) end
end

-- A healer automaton (Soulsoother head) isn't there to hit (2026-12-30): sets.engaged.Pet would only take your melee gear off, so you
-- fight in the plain set, and Damage taken on Auto starts from Normal. Any other head: as before. Damage taken = Pet by hand still works.
function gsd.job.pet_not_fighting()
    return state.PetMode ~= nil and state.PetMode.value == 'Heal'
end

function gsd.job.auto_hybrid(m)
    if not gsd.job.pet_not_fighting() then return nil end
    for _, v in ipairs(m.list or {}) do if v == 'Normal' then return v end end
end

function gsd.job.command(args)
    if (args[1] or ''):lower() ~= 'maneuver' then return end
    local n = tonumber(args[2])
    local mode = state.PetMode.value
    local list = type((gsd.settings or {}).maneuvers) == 'table' and gsd.settings.maneuvers[mode] or MANEUVERS[mode] or {}
    local m = n and list[n]
    if not m then gsd.say('maneuver 1-' .. #list .. ' (automaton mode ' .. tostring(mode) .. ')') return true end
    if not m:find(' Maneuver$') then m = m .. ' Maneuver' end
    send_command('input /ja "' .. m .. '" <me>')
    return true
end

function gsd.job.pet_midcast(spell, map, ev)
    local p = sets.midcast.Pet
    if p[spell.english] then equip(p[spell.english]) ev.handled = true return end
    if spell.type == 'PetMagic' or spell.action_type == 'Magic' or spell.skill == 'Elemental Magic' then
        if p.Magic then equip(p.Magic) ev.handled = true end
    elseif p.PetWSGear then
        equip(p.PetWSGear) ev.handled = true
    end
end

function gsd.job.idle(s)
    if pet and pet.isvalid and pet.status == 'Engaged' and type(sets.idle.Pet) == 'table' and type(sets.idle.Pet.Engaged) == 'table' then
        local m = sets.idle.Pet.Engaged[state.PetMode.value]
        if m then s = set_combine(s, m) end
    end
    if gsd.buff('Overdrive') and sets.buff.Overdrive then s = set_combine(s, sets.buff.Overdrive) end
    return s
end

function gsd.job.melee(s)
    if gsd.buff('Overdrive') and sets.buff.Overdrive then s = set_combine(s, sets.buff.Overdrive) end
    return s
end
