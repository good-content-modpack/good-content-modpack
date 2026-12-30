// Better RPG Progression owns both Still Beating Heart recipes. Other Blood Magic LP
// throughput tools are pushed deeper.

ServerEvents.recipes(function (event) {
    if (!Platform.isLoaded('bloodmagic')) return

    event.remove({ id: 'bloodmagic:blood_altar' })
    event.shaped('bloodmagic:altar', [
        'BWB',
        ' X ',
        'CCC'
    ], {
        B: 'minecraft:bone',
        W: 'minecraft:bowl',
        X: 'minecraft:bone_block',
        C: '#forge:cobblestone'
    }).id('kubejs:bloodmagic/heart_bound_blood_altar')

    if (event.recipes.bloodmagic && event.recipes.bloodmagic.altar) {
        event.remove({ id: 'bloodmagic:altar/daggerofsacrifice' })
        // One altar entry: the craftable two-diamond longsword or a legacy vanilla sword.
        event.recipes.bloodmagic
            .altar('bloodmagic:daggerofsacrifice', Ingredient.of(['epicfight:diamond_longsword', 'minecraft:diamond_sword']))
            .upgradeLevel(3) // Blood Magic indexes altar tiers from zero: Tier IV.
            .altarSyphon(120000)
            .consumptionRate(80)
            .drainRate(80)
            .id('kubejs:bloodmagic/deep_dagger_of_sacrifice')
    }

    // Keep the brass conversion; the former iron slot requires a Tier III slate.
    event.replaceInput({ id: 'bloodmagic:sacrificial_dagger' }, '#forge:ingots/iron', 'bloodmagic:infusedslate')
    // The dagger retains its execution function and world-axiom recipe, not mob LP.
    // The native altar guard covers existing equipment. Do not sell useless upgrades.
    // ARC can also revert a stored upgraded rune into a basic sacrifice rune.
    event.remove({ id: 'bloodmagic:arc/reversion/sac' })
    event.remove({ output: 'bloodmagic:sacrificerune' })
    event.remove({ output: 'bloodmagic:sacrificerune2' })
    event.replaceInput({ id: 'bloodmagic:blood_rune_self_sacrifice' }, 'bloodmagic:reinforcedslate', 'bloodmagic:infusedslate')
    event.replaceInput({ id: 'bloodmagic:blood_rune_self_sac_2' }, 'bloodmagic:etherealslate', 'bloodmagic:demonslate')
})
