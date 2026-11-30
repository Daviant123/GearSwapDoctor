-- Beastmaster (GSD-Include). Sets this uses, besides the usual ones:
--   sets.precast.JA.Ready / sets.precast.JA['Ready']   using a Ready move (Ready recast gear)
--   sets.midcast.Pet.Ready          the pet's physical Ready moves (pet attack, accuracy, TP)
--   sets.midcast.Pet.ReadyMagic     the pet's magic Ready moves (pet magic attack / accuracy)
--   sets.precast.JA.Reward / .Charm / .Familiar / ['Call Beast'] / ['Bestial Loyalty'] / ['Killer Instinct'] / .Spur / ['Feral Howl'] ...
--   sets.idle.Pet / sets.idle.Pet.Engaged / sets.engaged.Pet    with a pet out (idle mode PetDT: the pet's damage taken)
gsd.job = {
    buffs = {'Killer Instinct', 'Unleash'},
    modes = {IdleMode = {'Normal', 'DT', 'PetDT'}, HybridMode = {'Normal', 'DT', 'Pet'}},
}

local MAGIC_READY = {}
for _, n in ipairs({'Fireball', 'Molting Plumage', 'Dust Cloud', 'Venom Shower', 'Charged Whisker', 'Purulent Ooze', 'Corrosive Ooze',
    'Aqua Breath', 'Stink Bomb', 'Nectarous Deluge', 'Nepenthic Plunge', 'Foul Waters', 'Scald Spritz', 'Sand Breath', 'Infected Leech',
    'Gloom Spray', 'Spiral Spin', 'Acid Mist', 'TP Drainkiss', 'Sheep Song', 'Bubble Shower', 'Silence Gas', 'Dark Spore', 'Lamb Chop',
    'Cursed Sphere', 'Venom', 'Mega Scissors', 'Pestilent Plume', 'Mandragora Mist', 'Frogkick', 'Snow Cloud', 'Toxic Spit'}) do
    MAGIC_READY[n] = true
end

function gsd.job.pet_midcast(spell, map, ev)
    local own = sets.midcast.Pet[spell.english]
    if own then equip(own) ev.handled = true return end
    local s = MAGIC_READY[spell.english] and sets.midcast.Pet.ReadyMagic or sets.midcast.Pet.Ready
    if s then equip(s) ev.handled = true end
end
