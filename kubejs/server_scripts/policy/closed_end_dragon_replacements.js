// Repeated vanilla dragon damage drops are disabled; one Quark scale per
// Ender Dragon defeat supplies TConstruct material progression. Elytra duplication
// spends Ice and Fire dragon scales, and cut-feature consumers stay removed.
ServerEvents.recipes(function (event) {
    event.replaceInput({}, 'minecraft:dragon_breath', '#forge:bloods/dragon')
    event.replaceInput({}, 'minecraft:dragon_head', '#forge:skulls/dragon')
    event.replaceInput({}, 'minecraft:dragon_egg', '#forge:eggs/dragon')

    // KubeJS's generic replacement does not traverse several custom recipe
    // serializers. Rebuild only the audited consumers from their own JSON and
    // preserve every field other than the closed vanilla-dragon ingredient.
    var customDragonConsumers = [
        'bloodmagic:flask/flask_lingering',
        'complicated_bees:temp_unit/dragon_breath',
        'goety:blade_of_ender',
        'goety:death_scythe',
        'goety:focus/blasting_focus',
        'goety:focus/flying_focus',
        'goety:focus/rupture_focus',
        'goety:philosophers_stone',
        'goety:ring_of_the_dragon',
        'goety:thrall/summon_blastling_thrall',
        'goety:void_robe',
        'goety:void_staff',
        'occultism:ritual/familiar_fairy',
        'occultism:ritual/possess_shulker',
        'tconstruct:tools/armor/slime_skull/dragon_scale',
        'tconstruct:tools/modifiers/worktable/enchantment_converting/unenchant_book',
        'tconstruct:tools/modifiers/worktable/enchantment_converting/unenchant_tool'
    ]

    var dragonTags = {
        'minecraft:dragon_breath': 'forge:bloods/dragon',
        'minecraft:dragon_head': 'forge:skulls/dragon',
        'minecraft:dragon_egg': 'forge:eggs/dragon'
    }
    function replaceClosedDragonIngredient(value, seen) {
        if (!value || typeof value !== 'object') return
        if (Array.isArray(value)) {
            value.forEach(function (entry) { replaceClosedDragonIngredient(entry, seen) })
            return
        }
        if (Object.prototype.hasOwnProperty.call(dragonTags, value.item)) {
            // NBT-bearing or custom typed predicates cannot simply become tag ingredients.
            if (value.type || value.nbt || value.tag) throw new Error('unexpected typed dragon predicate')
            value.tag = dragonTags[value.item]
            delete value.item
            seen.changed = true
        }
        if (Object.keys(dragonTags).some(function (item) { return dragonTags[item] === value.tag })) seen.present = true
        Object.keys(value).forEach(function (key) {
            if (['conditions', 'forge:conditions', 'nbt', 'result', 'results', 'output', 'outputs'].indexOf(key) < 0) {
                replaceClosedDragonIngredient(value[key], seen)
            }
        })
    }

    customDragonConsumers.forEach(function (id) {
        var found = false
        event.forEachRecipe({ id: id }, function (recipe) {
            if (recipe.removed) return
            found = true
            try {
                recipe.serialize()
                var data = JSON.parse('' + recipe.json)
                var seen = {changed: false, present: false}
                replaceClosedDragonIngredient(data, seen)
                if (!seen.present) throw new Error('expected native dragon ingredient or approved tag')
                if (seen.changed) {
                    event.custom(data).id(id)
                    recipe.removed = true
                }
            } catch (error) {
                console.warn('[closed-end] did not convert ' + id + ': ' + error)
            }
        })
        if (!found && Platform.isLoaded(id.split(':')[0])) console.warn('[closed-end] no active consumer ' + id)
    })

    event.remove({ output: 'minecraft:elytra' })
    // Quark drops one scale when the Ender Dragon's death animation completes.
    // Keep that finite boss reward as TConstruct's scale source while its
    // repeatable explosion-hit drop is disabled in the pack config.
    event.shapeless('tconstruct:dragon_scale', ['quark:dragon_scale'])
        .id('kubejs:dragon_ecology/tconstruct_scale_from_quark')
    event.custom({
        type: 'create:mechanical_crafting',
        pattern: ['ASA', 'PCP', 'ASA'],
        key: {
            A: { item: 'iceandfire:amphithere_feather' },
            S: { item: 'iceandfire:stymphalian_bird_feather' },
            P: { item: 'iceandfire:pixie_wings' },
            C: { item: 'minecraft:phantom_membrane' }
        },
        result: { item: 'minecraft:elytra' },
        acceptMirrored: false
    }).id('kubejs:dragon_ecology/mechanical_elytra')
    event.shaped('minecraft:elytra', ['S S', ' E ', 'S S'], {
        S: '#forge:scales/dragon', E: 'minecraft:elytra'
    }).keepIngredient('minecraft:elytra').id('kubejs:dragon_ecology/quark_elytra_duplication')

    event.remove({ output: 'createdeco:netherite_sheet' })
    event.custom({
        type: 'create:pressing',
        ingredients: [{ item: 'minecraft:netherite_ingot' }],
        results: [{ item: 'createdeco:netherite_sheet' }]
    }).id('kubejs:create_deco/netherite_sheet_restore')
})
