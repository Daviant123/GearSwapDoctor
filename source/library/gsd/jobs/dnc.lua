-- Dancer (GSD-Include). Sets this uses, besides the usual ones (Waltz, Samba, Jig, Step, Flourish1-3 are ability types: the library
-- finds sets.precast.Waltz, sets.precast.Step ... by themselves):
--   sets.precast.Waltz ['Healing Waltz'], sets.precast.Samba, sets.precast.Jig, sets.precast.Step, sets.precast.Flourish1/2/3
--   sets.buff['Climactic Flourish']   weapon skills under Climactic Flourish (crit damage)
--   sets.buff['Saber Dance']          fighting under Saber Dance;  sets.buff['Fan Dance'] too
--   sets.precast.JA.Trance / ['No Foot Rise'] / ['Grand Pas'] ...
-- //gs c step: your main step on <t> (mode MainStep); with AltStep mode on (UseAltStep), main and alt steps take turns (as Kinematics'
--   DNC file does).
gsd.job = {
    buffs = {'Climactic Flourish', 'Building Flourish', 'Saber Dance', 'Fan Dance', 'Presto', 'Striking Flourish', 'Ternary Flourish'},
    help = {'//gs c step: your main step on <t> (//gs c cycle MainStep); //gs c toggle UseAltStep: main and alt step take turns',
            '  (//gs c cycle AltStep picks the alt step)'},
}

local STEPS = {'Box Step', 'Quickstep', 'Feather Step', 'Stutter Step'}   -- (res/job_abilities.lua names)

function gsd.job.setup()
    state.MainStep = gsd.mode(STEPS, 'Main step')
    state.AltStep = gsd.mode({'Quickstep', 'Feather Step', 'Stutter Step', 'Box Step'}, 'Alt step')
    state.UseAltStep = gsd.mode(false, 'Alternate steps')
end

local alt_next = false
function gsd.job.command(args)
    if (args[1] or ''):lower() ~= 'step' then return end
    local s = state.MainStep.value
    if state.UseAltStep.value then
        if alt_next then s = state.AltStep.value end
        alt_next = not alt_next
    end
    send_command('input /ja "' .. s .. '" <t>')
    return true
end

function gsd.job.post_precast(spell, map, ev)
    if spell.type == 'WeaponSkill' and gsd.buff('Climactic Flourish') and sets.buff['Climactic Flourish'] then
        equip(sets.buff['Climactic Flourish'])
    end
end

function gsd.job.melee(s)
    if gsd.buff('Saber Dance') and sets.buff['Saber Dance'] then s = set_combine(s, sets.buff['Saber Dance']) end
    if gsd.buff('Fan Dance') and sets.buff['Fan Dance'] then s = set_combine(s, sets.buff['Fan Dance']) end
    return s
end
