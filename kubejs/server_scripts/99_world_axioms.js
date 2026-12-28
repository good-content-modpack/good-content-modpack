// priority: -10000
// Add narrow counterparts AFTER ordinary progression scripts. Only the exact
// deep-dagger recipe's tier is changed (native first-input dispatch requires it).
// Supervisor materializes this projection
// only after validating the effective lineage snapshot, before server startup.
var BC_WORLD_AXIOM_IDS = ('iron_law eternal_engine alloy_testament captive_hearth ' +
    'ark seed_covenant patient_hive familiars_name cartographers_memory font_atlas prospectors_eye celestial_almanac ' +
    'communal_archive fortified_beginnings founders_exchange ' +
    'sacrificial_tradition spirit_awakening chalk_covenant patient_alchemist ' +
    'shaped_horizon turning_year deep_compact chosen_omen').split(' ')

function bcWorldAxiomSelection() {
    try {
        // read() returns a Java Map/List bridge in pinned KubeJS. Parse the
        // public string API so all strict predicates see native JS JSON types.
        var projection = JSON.parse(JsonIO.readString('kubejs/config/world_axioms_runtime.json'))
        if (projection == null) return []
        var keys = ['schema', 'lineage', 'generation', 'transaction', 'selected', 'configuration', 'build_sha256']
        if (typeof projection !== 'object' || Array.isArray(projection) || Object.keys(projection).length !== keys.length ||
            !keys.every(function (key) { return Object.prototype.hasOwnProperty.call(projection, key) })) {
            throw new Error('invalid projection field set')
        }
        if (projection.schema !== 'world_axioms_runtime_v1') throw new Error('invalid projection schema')
        if (typeof projection.lineage !== 'string' || !projection.lineage.trim()) throw new Error('invalid projection lineage')
        if (typeof projection.transaction !== 'string') throw new Error('invalid projection transaction type')
        if (typeof projection.generation !== 'number' || !isFinite(projection.generation) ||
            Math.floor(projection.generation) !== projection.generation || projection.generation < 0)
            throw new Error('invalid projection generation')
        if (!Array.isArray(projection.selected) || !projection.configuration ||
            typeof projection.configuration !== 'object' || Array.isArray(projection.configuration)) {
            throw new Error('invalid projection selection or configuration')
        }
        // A neutral projection intentionally has no transaction/build and may never enable a perk.
        if (projection.generation === 0) {
            if (projection.transaction !== '') throw new Error('invalid neutral projection transaction')
            if (projection.selected.length !== 0) throw new Error('invalid neutral projection selected')
            if (projection.build_sha256 !== '') throw new Error('invalid neutral projection build_sha256')
            if (Object.keys(projection.configuration).length !== 0)
                throw new Error('invalid neutral projection configuration')
            return []
        }
        // A paid projection still requires its nonempty transaction identity.
        if (!/^[a-z0-9][a-z0-9_-]{0,63}$/.test(projection.lineage) || !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(projection.transaction)) {
            throw new Error('invalid active projection identity')
        }
        if (typeof projection.build_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(projection.build_sha256)) {
            throw new Error('invalid active projection digest')
        }
        var selected = []
        projection.selected.forEach(function (id) {
            if (typeof id !== 'string' || BC_WORLD_AXIOM_IDS.indexOf(id) < 0 || selected.indexOf(id) >= 0)
                throw new Error('unknown or duplicate axiom')
            selected.push(id)
        })
        if (selected.length > Math.min(24, projection.generation)) throw new Error('projection over budget')
        Object.keys(projection.configuration).forEach(function (axis) {
            var config = projection.configuration[axis]
            if (selected.indexOf(axis) < 0 || !config || typeof config !== 'object' || Array.isArray(config) ||
                !Object.keys(config).every(function (key) { return typeof config[key] === 'string' })) {
                throw new Error('invalid active configuration for ' + axis)
            }
        })
        return selected
    } catch (error) {
        console.error('[world_axioms] fail closed: ' + error)
        return []
    }
}

ServerEvents.recipes(function (event) {
    var selected = bcWorldAxiomSelection()
    function has(id) { return selected.indexOf(id) >= 0 }
    function custom(id, recipe) { event.custom(recipe).id('kubejs:world_axioms/' + id) }
    function effectiveRecipe(axiom, mods, recipeId, apply) {
        var missing = mods.filter(function (mod) { return !Platform.isLoaded(mod) })
        if (missing.length) {
            console.info('[world_axioms] ' + axiom + ': optional integration unavailable: ' + missing.join(', '))
            return
        }
        var matches = []
        if (event.addedRecipes) event.addedRecipes.forEach(function (recipe) {
            if (!recipe.removed && String(recipe.getId()) === recipeId) matches.push(recipe)
        })
        if (!matches.length) event.forEachRecipe({ id: recipeId }, function (recipe) {
            if (!recipe.removed) matches.push(recipe)
        })
        if (matches.length !== 1) {
            console.error('[world_axioms] ' + axiom + ': expected one live ' + recipeId + '; found ' + matches.length)
            return
        }
        try { apply(matches[0]) }
        catch (error) { console.error('[world_axioms] ' + axiom + ': failed to apply ' + recipeId + ': ' + error) }
    }
    function cauldron(id, output, count, inputs, heated) {
        var recipe = {
            type: 'hexerei:mixingcauldron',
            liquid: { fluid: 'minecraft:water' },
            ingredients: inputs.map(function (item) { return { item: item } }),
            output: { item: output, count: count },
            liquidOutput: { fluid: 'minecraft:water' },
            fluidLevelsConsumed: 250
        }
        if (heated) recipe.heatRequirement = 'heated'
        custom(id, recipe)
    }
    if (has('iron_law')) {
        event.shapeless('4x kubejs:lineage_refractory_mix', [
            '#kubejs:geology_payment/embercrown', 'ore_deposits:black_shale',
            '#kubejs:ordinary_sand', '#kubejs:ordinary_sand', 'minecraft:gravel', 'minecraft:gravel'
        ]).id('kubejs:world_axioms/iron_law/refractory_mix')
        event.smelting('tconstruct:seared_brick', 'kubejs:lineage_refractory_mix')
            .id('kubejs:world_axioms/iron_law/smelting')
        event.blasting('tconstruct:seared_brick', 'kubejs:lineage_refractory_mix')
            .id('kubejs:world_axioms/iron_law/blasting')
    }
    if (has('eternal_engine')) {
        var wheelParts = Platform.isLoaded('machine_parts')
        if (wheelParts) {
            // Keep the binding visible in the hand-crafted water wheel; seven
            // planks of any species still form its frame without a receipt.
            event.custom({ type: 'minecraft:crafting_shaped', pattern: ['PPP', 'PAP', 'PPB'],
                key: { P: { tag: 'minecraft:planks' }, A: { item: 'create:andesite_alloy' },
                    B: { item: 'tconstruct:tool_binding' } },
                result: { item: 'create:water_wheel' }
            }).id('kubejs:world_axioms/eternal_engine/small_water_wheel')
        } else {
            event.shaped('create:water_wheel', ['PPP', 'PAP', 'PPP'], {
                P: '#minecraft:planks', A: 'create:andesite_alloy'
            }).id('kubejs:world_axioms/eternal_engine/small_water_wheel')
        }
    }
    if (has('alloy_testament')) {
        // Pinned casting reads one output item, not a count. Approved physical
        // batch preserves native copper90 + zinc90 -> brass180 using ONE billet,
        // then remelting to 180 mB to cast TWO ingots. The zinc cast is consumed.
        custom('alloy_testament/brass_billet', {
            type: 'tconstruct:casting_basin', cast: { item: 'create:zinc_ingot' }, cast_consumed: true,
            fluid: { tag: 'forge:molten_copper', amount: 90 },
            result: 'kubejs:brass_billet', cooling_time: 60
        })
        custom('alloy_testament/remelt_billet', {
            type: 'tconstruct:melting', ingredient: {item: 'kubejs:brass_billet'},
            result: {fluid: 'tconstruct:molten_brass', amount: 180}, temperature: 950, time: 120
        })
    }
    if (has('captive_hearth')) {
        if (Platform.isLoaded('machine_parts')) {
            // Fit the rated plate directly into the eight-brick/furnace shape,
            // replacing one brick rather than hiding the entire native bill.
            event.custom({ type: 'machine_parts:part_variant', pattern: ['BBB', 'BFB', 'BBP'],
                key: { B: { item: 'minecraft:brick' }, F: { item: 'minecraft:furnace' },
                    P: { item: 'tconstruct:large_plate' } },
                result: { item: 'heat_pipes:thermal_firebox' },
                function: 'machine_parts:industrialheat/thermal', parts: [{ role: 'thermal_surface', slot: 8 }]
            }).id('kubejs:world_axioms/captive_hearth/firebox')
        } else {
            event.shaped('heat_pipes:thermal_firebox', ['BBB', 'BFB', 'BBB'], {
                B: 'minecraft:brick', F: 'minecraft:furnace'
            }).id('kubejs:world_axioms/captive_hearth/firebox')
        }
    }
    if (has('sacrificial_tradition')) {
        // Native registrar selects FIRST matching sword before checking tier.
        // An additive duplicate is ambiguous. Approved correction changes ONLY
        // this effective recipe's zero-based tier field, retaining all costs.
        effectiveRecipe('sacrificial_tradition', ['bloodmagic'], 'kubejs:bloodmagic/deep_dagger_of_sacrifice', function (original) {
            original.serialize()
            original.merge({ upgradeLevel: 1 })
        })
    }
    if (has('spirit_awakening')) {
        effectiveRecipe('spirit_awakening', ['malum', 'bloodmagic', 'ore_deposits'], 'malum:spirit_altar', function (original) {
            // Flush prior KubeJS replaceInput changes before copying effective JSON.
            // Clone rather than weaken the ordinary recipe or hardcode its other costs.
            original.serialize()
            var recipe = JSON.parse(original.json.toString())
            var replaced = 0
            function replaceSlate(value) {
                if (value == null || typeof value !== 'object') return
                if (value.item === 'bloodmagic:blankslate') {
                    value.item = 'malum:wicked_spirit'
                    replaced++
                }
                Object.keys(value).forEach(function (key) { replaceSlate(value[key]) })
            }
            replaceSlate(recipe.key)
            replaceSlate(recipe.ingredients)
            if (replaced === 0) {
                console.error('[world_axioms] spirit_awakening: effective altar has no initial slate; counterpart omitted')
                return
            }
            // Pinned native altar has no stone key: the old pack's stone->shale
            // replacement was a no-op. Approved correction: add ONE shale in an
            // unused corner, keeping four planks, one soulstone and two spirits.
            var hasShale = Object.keys(recipe.key || {}).some(function (key) {
                return recipe.key[key].item === 'ore_deposits:black_shale'
            })
            if (!hasShale) {
                if (!recipe.pattern || !recipe.key || recipe.key.B || recipe.pattern[0].charAt(0) !== ' ') {
                    console.error('[world_axioms] spirit_awakening: no safe shale corner; counterpart omitted')
                    return
                }
                recipe.key.B = { item: 'ore_deposits:black_shale' }
                recipe.pattern[0] = 'B' + recipe.pattern[0].substring(1)
            }
            custom('spirit_awakening/altar', recipe)
        })
    }
    if (has('chalk_covenant')) {
        cauldron('chalk_covenant/white_impure', 'occultism:chalk_white_impure', 1, [
            'occultism:burnt_otherstone', 'occultism:otherworld_ashes',
            'ore_deposits:black_shale', 'minecraft:amethyst_shard',
            'malum:sacred_spirit', 'malum:wicked_spirit'
        ], true)
    }
    if (has('patient_alchemist')) {
        event.shapeless('kubejs:amethyst_preparation', [
            'minecraft:redstone', 'minecraft:redstone',
            'minecraft:glowstone_dust', 'minecraft:glowstone_dust',
            'minecraft:amethyst_shard', 'minecraft:amethyst_shard'
        ]).id('kubejs:world_axioms/patient_alchemist/preparation')
        cauldron('patient_alchemist/moon_dust', 'hexerei:moon_dust', 4, [
            'kubejs:amethyst_preparation', 'aether:ambrosium_shard', 'aether:ambrosium_shard',
            'aether:zanite_gemstone', 'aether:zanite_gemstone'
        ], false)
    }
})
