// One separation language for the pack: granular feeds are sifted, while the
// Spout performs direct fluid treatments. Only supported/explicitly retired
// Encased Fan washing routes are removed; unexpected recipes are diagnosed.
;(function () {
    var SKIP_SPLASHING = {
        'createaddition:rolling/ice': true,
        'create_confectionery:sugar_cube': true,
        // This recipe is explicitly retired by underwater_works; do not warn
        // while the migration pass scans the original recipe set.
        'create_aquatic_ambitions:splashing/suspicious_rock': true
    }
    var GRANULAR_INPUTS = {
        'minecraft:gravel': true,
        'minecraft:sand': true,
        'minecraft:red_sand': true,
        'minecraft:soul_sand': true,
        'create:crushed_raw_copper': true,
        'create:crushed_raw_gold': true,
        'create:crushed_raw_iron': true,
        'create:crushed_raw_zinc': true,
        'create:crushed_raw_silver': true,
        'malum:copper_node': true,
        'malum:gold_node': true,
        'malum:iron_node': true,
        'malum:zinc_node': true,
        'malum:crushed_brilliance': true,
        'malum:crushed_soulstone': true,
        'creatingspace:moon_regolith': true
    }
    var PRODUCTS = JSON.parse(String(JsonIO.readString('kubejs/config/ore_products.json')))
    if (!PRODUCTS || !PRODUCTS.nuggets) throw new Error('[ore-processing] missing nuggets in ore_products.json')
    var NUGGETS = Object.assign({}, PRODUCTS.nuggets)
    if (Platform.isLoaded('fission_reactors')) Object.keys(PRODUCTS.nuclear_nuggets).forEach(function (m) {
        NUGGETS[m] = PRODUCTS.nuclear_nuggets[m]
    })
    var SHARED_METALS = ['iron', 'nickel', 'copper', 'gold', 'tin', 'zinc', 'lead',
        'cadmium', 'silver', 'aluminum', 'titanium', 'cobalt', 'osmium', 'uranium', 'thorium']

    var ITEM_ID = /^[a-z0-9_.-]+:[a-z0-9_./-]+$/
    SHARED_METALS.forEach(function (material) {
        if (typeof NUGGETS[material] !== 'string' || !ITEM_ID.test(NUGGETS[material])) {
            throw new Error('[ore-processing] invalid nugget identity for ' + material)
        }
    })
    if (NUGGETS.iron !== 'minecraft:iron_nugget' || NUGGETS.iron === NUGGETS.tin) {
        throw new Error('[ore-processing] iron and tin must retain distinct stock identities')
    }

    var feedField = {'bloodmagic:arc': 'input', 'ars_nouveau:crush': 'input', 'occultism:crushing': 'ingredient'}
    var sharedFeedTags = new Set()
    SHARED_METALS.forEach(function (material) {
        sharedFeedTags.add('forge:raw_materials/' + material)
        sharedFeedTags.add('forge:ores/' + material)
        sharedFeedTags.add('forge:storage_blocks/raw_' + material)
    })
    function targetsSharedFeed(ingredient) {
        // Retire only wholly covered alternatives; a mixed feed can still have
        // an unrelated, legitimate use. Do not inspect metadata or subtraction.
        if (Array.isArray(ingredient)) return ingredient.length > 0 && ingredient.every(targetsSharedFeed)
        if (!ingredient || typeof ingredient !== 'object') return false
        if (ingredient.type === 'forge:difference') return targetsSharedFeed(ingredient.base)
        return Object.keys(ingredient).length === 1 && sharedFeedTags.has(ingredient.tag)
    }

    function possibleInputs(ingredient) {
        if (Array.isArray(ingredient)) {
            if (!ingredient.length) throw new Error('empty ingredient alternatives')
            var ids = []
            ingredient.forEach(function (entry) { ids = ids.concat(possibleInputs(entry)) })
            return ids
        }
        if (!ingredient || typeof ingredient !== 'object') throw new Error('invalid ingredient selector')
        if (typeof ingredient.item === 'string' && ITEM_ID.test(ingredient.item) && !ingredient.tag &&
            (!ingredient.type || ['forge:nbt','forge:partial_nbt'].indexOf(ingredient.type) >= 0)) return [ingredient.item]
        if (!ingredient.type && !ingredient.item && typeof ingredient.tag === 'string' && ITEM_ID.test(ingredient.tag)) {
            var tagItems = Ingredient.of('#' + ingredient.tag).itemIds
            if (!tagItems || !tagItems.length) throw new Error('empty tag ' + ingredient.tag)
            var members = []
            for (var i = 0; i < tagItems.length; i++) members.push(String(tagItems[i]))
            return members
        }
        throw new Error('unrecognized ingredient selector')
    }

    function waterAmount(input) {
        if (input === 'minecraft:magma_block') return 1000
        if (input && input.indexOf('_concrete_powder') >= 0) return 250
        return 100
    }

    function tagHasItems(tag) {
        try {
            var ids = Ingredient.of('#' + tag).itemIds
            return ids && ids.length > 0
        } catch (ignored) { return false }
    }

    function safePath(id) {
        return String(id).replace(/[^a-z0-9_./-]/g, '_').replace(/[:/]/g, '_')
    }

    function canonicalizeLegacyResults(input, results) {
        var crushed = /^create:crushed_raw_(copper|gold|iron|zinc|silver)$/.exec(input)
        var node = /^malum:(copper|gold|iron|zinc)_node$/.exec(input)
        if (input === 'creatingspace:moon_regolith') {
            // Preserve lunar recovery odds on the wet mesh, not a second Al/Co inventory.
            results.forEach(function (r) {
                if (r.item === 'creatingspace:aluminum_nugget') r.item = 'fallout_wastelands_:aluminiumnugget'
                if (r.item === 'creatingspace:cobalt_nugget') r.item = 'tconstruct:cobalt_nugget'
            })
        }
        if (!crushed && !node) return results
        // Keep the old 90/60 mB expected returns on these non-family inputs.
        var metal = (crushed || node)[1]
        var converted = [{item: NUGGETS[metal], count: crushed ? 8 : 4},
            {item: NUGGETS[metal], count: 4, chance: crushed ? 0.25 : 0.5}]
        results.forEach(function (result) {
            if (String(result.item).split(':')[1] !== metal + '_nugget') converted.push(result)
        })
        return converted
    }

    ServerEvents.recipes(function (event) {
        var migratedSifting = 0
        var migratedSpouting = 0
        var skipped = 0
        var unmigrated = 0
        var migrationIds = new Set()

        // Remove bundled and third-party Sifting generation before installing the
        // curated geological recipes shipped by Realistic Ores and these legacy adapters.
        event.remove({ type: 'createsifter:sifting', mod: 'createsifter' })
        ;['createsifter:advanced_brass_mesh', 'createsifter:custom_mesh',
            'createsifter:advanced_custom_mesh'].forEach(function (item) {
            event.remove({ output: item })
        })

        // Do not retire unrelated magnetic components or non-ore alchemy.
        event.remove({id: 'powergrid:magnetization/crushed_raw_iron'})
        ;['iron', 'gold', 'coal'].forEach(function (metal) {
            event.remove({id: 'bloodmagic:alchemytable/sand_' + metal})
        })
        Object.keys(feedField).forEach(function (type) {
            event.forEachRecipe({ type: type }, function (recipe) {
                if (recipe.removed) return
                try {
                    recipe.serialize()
                    var data = JSON.parse(String(recipe.json))
                    if (data.type === type && targetsSharedFeed(data[feedField[type]])) {
                        event.remove({ id: String(recipe.getId()) })
                    }
                } catch (error) {
                    console.warn('[ore-processing] kept unreadable feed recipe ' + recipe.getId() + ': ' + error)
                }
            })
        })

        event.forEachRecipe({ type: 'create:splashing' }, function (recipe) {
            if (recipe.removed) return
            var id = '' + recipe.getId()
            if (SKIP_SPLASHING[id]) {
                event.remove({id:id})
                skipped++
                return
            }
            try {
                recipe.serialize()
                var data = JSON.parse(String(recipe.json))
                if (data.type !== 'create:splashing' || !Array.isArray(data.ingredients) || data.ingredients.length !== 1 ||
                    !Array.isArray(data.results) || !data.results.length || data.results.some(function (r) { return !r || !ITEM_ID.test(r.item) })) {
                    throw new Error('unsupported washing recipe shape')
                }
                var selector = data.ingredients[0]
                var ids = possibleInputs(selector)
                var input = ids[0]
                var isUniform = ids.every(function (candidate) { return candidate === input })
                var results = data.results
                if (isUniform && (input === 'create_confectionery:sugar_cube' || input === 'supplementaries:sugar_cube' ||
                    (input === 'minecraft:ice' && results.length === 1 && results[0].item === 'minecraft:packed_ice'))) {
                    event.remove({id:id})
                    skipped++
                    return
                }
                var target, name
                if (ids.every(function (candidate) { return GRANULAR_INPUTS[candidate] === true })) {
                    results = canonicalizeLegacyResults(input, JSON.parse(JSON.stringify(results)))
                    if (!isUniform && ids.some(function (candidate) {
                        return JSON.stringify(canonicalizeLegacyResults(candidate, JSON.parse(JSON.stringify(data.results)))) !== JSON.stringify(results)
                    })) throw new Error('alternatives require different granular results')
                    target = {type:'createsifter:sifting',ingredients:[selector,{item:'createsifter:brass_mesh'}],
                        processingTime:500,results:results,waterlogged:true}
                    name = 'kubejs:sifting/migrated_' + safePath(id)
                } else {
                    if (ids.some(function (candidate) { return GRANULAR_INPUTS[candidate] || waterAmount(candidate) !== waterAmount(input) }) ||
                        results.length !== 1 || (results[0].chance !== undefined && results[0].chance !== 1)) {
                        throw new Error('alternatives or outputs cannot be represented by one Spout treatment')
                    }
                    delete results[0].chance
                    target = {type:'create:filling',ingredients:[selector,{fluid:'minecraft:water',amount:waterAmount(input)}],results:results}
                    name = 'kubejs:spouting/migrated_' + safePath(id)
                }
                if (data.conditions) target.conditions = data.conditions
                if (data['forge:conditions']) target['forge:conditions'] = data['forge:conditions']
                if (migrationIds.has(name)) throw new Error('migration ID collision: ' + name)
                event.custom(target).id(name)
                migrationIds.add(name)
                recipe.removed = true
                if (target.waterlogged) migratedSifting++
                else migratedSpouting++
            } catch (error) {
                console.warn('[ore-processing] kept unmigrated washing route ' + id + ': ' + error)
                unmigrated++
            }
        })

        // Any conventional raw metal source enters the same canonical economy.
        // The recipes use raw-material tags, so native world sources can vary while
        // their processing result remains stable.
        SHARED_METALS.forEach(function (material) {
            var rawTag = 'forge:raw_materials/' + material
            if (!tagHasItems(rawTag) || !Item.exists(NUGGETS[material])) {
                skipped++
                return
            }
            var raw = { tag: rawTag }
            var portion = { item: NUGGETS[material], count: 4 }
            ;[false, true].forEach(function (wet) {
                var recipe = {
                    type: 'createsifter:sifting',
                    ingredients: [raw, { item: 'createsifter:string_mesh' }],
                    processingTime: 500,
                    results: [portion]
                }
                if (wet) recipe.waterlogged = true
                event.custom(recipe).id('kubejs:sifting/raw_' + material + '_string_' + (wet ? 'wet' : 'dry'))
            })
            // No direct raw-to-metal crusher shortcuts. Ars and Occultism crush
            // geological chunks into feed, preserving the separate mesh choice.
        })

        console.info('[ore-processing] Bulk Washing ' + (unmigrated ? 'migration incomplete (' + unmigrated + ' retained)' : 'disabled') + '; migrated ' + migratedSifting
            + ' granular recipes to waterlogged Sifting and ' + migratedSpouting
            + ' water treatments to Spouting; deleted/skipped ' + skipped)
    })
})()
