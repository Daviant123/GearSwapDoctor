-- Geomancer (GSD-Include). Sets this uses, besides the usual ones (BG Wiki Category:Geomancy, FFXIAH Bubble Trouble):
--   sets.precast.FC.Geomancy                    casting geomancy (the handbell stays in)
--   sets.midcast.Geomancy                       Geo- spells: Geomancy + Handbell skill to 900, Geomancy + (Idris, Bagua Charm)
--   sets.midcast.Geomancy.Indi                  Indi- spells: the same skill plus Indi duration
--   sets.midcast.Geomancy.DW / .Indi.DW         the same while fighting with your weapons locked (no main / sub in them)
--   sets.buff.Entrust (.DW)                     an Indi- spell under Entrust (skill and duration; Geomancy + does nothing for it)
--   sets.buff['Blaze of Glory']                 a Geo- spell under Blaze of Glory
--   sets.idle.Pet                               a luopan out: its damage taken and Pet: Regen (your damage taken too)
--   sets.midcast['Elemental Magic'].HighTierNuke / .LowTierNuke   (as Selindrile names them)
-- Every Geo- / Indi- cast wears a handbell (its Geomancy + and Handbell skill make the bubble stronger): the one the set names when
-- you have it, else the best one you have (Dunna, Nepote Bell, Filiae Bell, Eminent Bell, Matre Bell); the ammo slot is emptied for it.
gsd.job = {
    buffs = {'Entrust', 'Bolster', 'Blaze of Glory', 'Ecliptic Attrition', 'Theurgic Focus', 'Collimated Fervor'},
    modes = {CastingMode = {'Normal', 'Resistant'}, IdleMode = {'Normal', 'DT', 'Refresh'}},
}

local LOW_TIER = {Stone = true, Water = true, Aero = true, Fire = true, Blizzard = true, Thunder = true}

function gsd.job.spell_map(spell, map)
    if spell.skill == 'Geomancy' then
        if spell.english:find('^Indi%-') then return 'Indi' end
        if spell.english:find('^Geo%-') then return 'Geo' end
    elseif spell.skill == 'Elemental Magic' then
        local base, tier = spell.english:match('^(%a+) ?([IVX]*)$')
        if base and LOW_TIER[base] and (tier == '' or tier == 'I' or tier == 'II') then return 'LowTierNuke' end
        if base and (LOW_TIER[base] or base:find('ga$') or base:find('ja$') or base:find('ra$')) then return 'HighTierNuke' end
    end
    return map
end

local BELLS = {'Dunna', 'Nepote Bell', 'Filiae Bell', 'Eminent Bell', 'Matre Bell'}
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
    return not seen                                    -- (GearSwap hasn't read your bags: trust the set)
end
local function is_bell(name)
    if type(name) ~= 'string' then return false end
    for _, b in ipairs(BELLS) do if b:lower() == name:lower() then return true end end
    return false
end

-- the handbell for this cast: the set's own when you have it, else your best one; nil when you have none
function gsd.job.handbell(set)
    local want = type(set) == 'table' and (set.range or set.ranged)
    local name = type(want) == 'table' and want.name or want
    if is_bell(name) and owned(name) then return name end   -- (by name only: augment text in the set could stop GearSwap matching it)
    for _, b in ipairs(BELLS) do if owned(b) then return b end end
    return nil
end

local function wear_bell(set)
    local bell = gsd.job.handbell(set)
    if bell then equip({range = bell, ammo = empty or 'empty'}) end   -- (ammo and a handbell can't both be worn)
end

function gsd.job.post_precast(spell, map, ev)
    if spell.skill ~= 'Geomancy' then return end
    local fc = sets.precast and sets.precast.FC
    wear_bell(type(fc) == 'table' and fc.Geomancy)
end

local function locked()
    return state.Weapons and state.Weapons.value ~= 'None'
end

function gsd.job.post_midcast(spell, map, ev)
    if spell.skill ~= 'Geomancy' then return end
    local g = sets.midcast.Geomancy
    if type(g) ~= 'table' then wear_bell(nil) return end
    if map == 'Indi' then
        local s = g.Indi
        if s and locked() and s.DW then s = s.DW end
        if s then equip(s) end
        if gsd.buff('Entrust') and sets.buff.Entrust then
            equip(locked() and sets.buff.Entrust.DW or sets.buff.Entrust)
        end
    else
        if locked() and g.DW then equip(g.DW) end
        if gsd.buff('Blaze of Glory') and sets.buff['Blaze of Glory'] then equip(sets.buff['Blaze of Glory']) end
    end
    local s = map == 'Indi' and type(g.Indi) == 'table' and g.Indi or g
    if locked() and type(s.DW) == 'table' then s = s.DW end
    wear_bell(s)
end
