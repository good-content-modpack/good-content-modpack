// priority: -100002
// Validate cooking's native baselines first. Its two overlapping food sources
// are retain-only; apply these exact-ID discriminators afterward.
// Narrow, exact-ID corrections for the recovered content families. This is not
// a runtime clash detector or an allocator. Pattern costs/results are preserved,
// and custom/stateful serializers are deliberately not rewritten by this pass.
var BC_CLASH_PATTERNS = {
    'water_collection:rain_collector': ['###', ' # ', ' # '],
    'hexerei:polished_mahogany_door': ['# #', '# #', '# #'],
    'hexerei:polished_mahogany_fence': ['# #', ' ||', '# #'],
    'hexerei:polished_mahogany_fence_gate': ['||#', '||#'],
    'hexerei:polished_mahogany_pressure_plate': ['# ', ' #'],
    'hexerei:polished_mahogany_sign': ['###', '###', '|  '],
    'hexerei:polished_mahogany_slab': ['#', '#', '#'],
    'hexerei:polished_mahogany_stairs': ['###', '# #', ' # '],
    'hexerei:polished_mahogany_trapdoor': ['###', '#  ', '## '],
    'goety:end/chiseled_end_stone': ['##'],
    'createdeco:andesite_trapdoor': ['mmm', ' m '],
    'immersive_weathering:prismarine_brick_wall': ['SSS', 'S S', ' S '],
    'supplementaries:stone_tile': ['000', ' 0 '],
    'untamedwilds:blocks/candle_from_fat': ['#S'],
    // Dawn of Time 1.5.54 distinguishes both roof supports with a row of slabs.
    'cold_sweat:boiler': ['CCC', 'DDD', 'C C'],
    'vs_eureka:ballast': ['#C#', 'C#C', 'C# '],
    'quark:building/crafting/furnaces/blackstone_furnace': ['# #', '###', '###'],
    'quark:building/crafting/furnaces/deepslate_furnace': ['###', ' ##', '###'],
    'cold_sweat:smokestack': ['CCC', 'C C', ' C '],
    'supplementaries:item_shelf': ['0 ', '00'],
    'createdeco:iron_support': ['b ', 'b ', 'bb'],
    'aether:skyroot_bucket': ['#', '#', '#'],
    'armoroftheages:bamboo_hat': ['I  ', 'III'],
    // createsifter:string_mesh is owned by its conditional recipe JSON: the
    // stateful four-handle Manufacturing route stays untouched, while its
    // stateless eight-stick fallback places string at the top-center discriminator.
    'everythingcopper:copper_bars': ['iii', 'i i', 'i  '],
    'everythingcopper:copper_door': ['iii', ' ii', '  i'],
    'everythingcopper:copper_trapdoor': ['iii', ' i '],
    'dawnoftimebuilder:candlestick': ['io'],
    'dawnoftimebuilder:cobbled_limestone': ['iii', ' i '],
    'dawnoftimebuilder:lattice_glass': ['III', ' I '],
    'dawnoftimebuilder:marble': ['III', ' I '],
    'dawnoftimebuilder:rammed_dirt': ['iii', ' i '],
    'dawnoftimebuilder:sake_cup': ['I', 'I', 'I'],
    'dawnoftimebuilder:sandstone_bricks': ['III', ' I '],
    'dawnoftimebuilder:spruce_low_table': ['III', ' ii'],
    'dawnoftimebuilder:waxed_oak_small_shutters': ['III', 'iIi'],
    'everythingcopper:copper_boots': ['i i', '   ', 'i i'],
    'everythingcopper:copper_chestplate': ['iii', 'iii', 'i i'],
    'everythingcopper:copper_helmet': ['iii', 'ii '],
    'everythingcopper:copper_leggings': ['iii', 'iii', ' i '],
    'fallout_wastelands_:blue_industrial_alloy_walkway_craft': ['a', 'a', 'a'],
    'malum:runewood_boards_wall': ['###', '# #', ' # '],
    'malum:soulwood_boards_wall': ['###', '# #', ' # '],
    'malum:runic_small_tainted_rock_bricks_wall': ['###', '# #', ' # '],
    'malum:runic_small_twisted_rock_bricks_wall': ['###', '# #', ' # '],
    'malum:runic_tainted_rock_bricks_wall': ['###', '# #', ' # '],
    'malum:runic_tainted_rock_tiles_wall': ['###', '# #', ' # '],
    'malum:runic_twisted_rock_bricks_wall': ['###', '# #', ' # '],
    'malum:runic_twisted_rock_tiles_wall': ['###', '# #', ' # '],
    'quark:building/crafting/gold_bars': ['###', '# #', ' # '],
    'the_deep_void:tendrils': ['aa', 'a ']
}

function bcClashCounts(pattern) {
    var counts = {}
    pattern.forEach(function (row) {
        for (var i = 0; i < row.length; i++) {
            var ch = row.charAt(i)
            if (ch !== ' ') counts[ch] = (counts[ch] || 0) + 1
        }
    })
    return JSON.stringify(Object.keys(counts).sort().map(function (ch) { return [ch, counts[ch]] }))
}

function bcClashRead(recipe) {
    // RecipeJS stores replacements in component values; serialize before reading
    // json or cloning it would silently discard preceding progression gates.
    recipe.serialize()
    var data = JSON.parse(String(recipe.json))
    if (!data || typeof data.type !== 'string') throw new Error('invalid source recipe object')
    return data
}

function bcClashNativeData(recipe, id) {
    var data = bcClashRead(recipe)
    if (data.type !== 'minecraft:crafting_shaped' && data.type !== 'minecraft:crafting_shapeless') {
        throw new Error('[recipe-clash] refusing nonstandard serializer for ' + id + ': ' + data.type)
    }
    return data
}

function bcClashCollect(event, id, transform, reader) {
    var entries = []
    event.forEachRecipe({id:id}, function (recipe) {
        if (recipe.removed) return
        var data = (reader || bcClashNativeData)(recipe,id)
        transform(data)
        if (typeof data.type !== 'string' || !data.type) throw new Error('missing translated serializer')
        entries.push({id:id,data:data})
    })
    return entries
}

function bcClashApply(event, entries) {
    var staged = []
    try {
        entries.forEach(function (entry) {
            var builder = event.custom(entry.data)
            if (!builder || builder.json === null) throw new Error('serializer rejected ' + entry.id)
            staged.push(builder)
            builder.id(entry.id)
        })
        entries.forEach(function (entry) { if (entry.retire !== false) event.remove({id:entry.id}) })
    } catch (error) {
        staged.forEach(function (builder) { builder.removed = true })
        throw error
    }
}

function bcClashRewrite(event, id, transform, reader) {
    try { bcClashApply(event, bcClashCollect(event,id,transform,reader)) }
    catch (error) { console.error('[recipe-clash] incomplete; kept ' + id + ': ' + error) }
}

function bcClashFinish(event, id, base, sticks, expected, count) {
    bcClashRewrite(event, id, function (data) {
        var paid
        if (data.type === 'minecraft:crafting_shaped') {
            if (!Array.isArray(data.pattern) || !data.key || !data.pattern.length ||
                data.pattern.some(function (row) { return typeof row !== 'string' || row.length !== data.pattern[0].length }))
                throw new Error('unexpected finishing grid')
            var symbols = data.pattern.join('').split('').filter(function (symbol) { return symbol !== ' ' })
            if (Object.keys(data.key).length !== new Set(symbols).size) throw new Error('unexpected finishing key')
            paid = symbols.map(function (symbol) { return data.key[symbol] })
        } else if (data.type === 'minecraft:crafting_shapeless') paid = data.ingredients
        var output = data.result
        if (data.type !== expected[0] || !Array.isArray(paid) || paid.length !== expected[2] ||
            !paid.every(function (ingredient) {
                // Almost Unified serializes the single native netherite input as its Forge tag.
                return ingredient && Object.keys(ingredient).length === 1 && (ingredient.item === expected[1] ||
                    (id === 'tconstruct:common/materials/netherite_nugget_from_ingot' && ingredient.tag === 'forge:ingots/netherite'))
            }) || !output || output.item !== expected[3] || (output.count === undefined ? 1 : output.count) !== expected[4] ||
            Object.keys(output).some(function (field) { return field !== 'item' && field !== 'count' })) {
            throw new Error('unexpected finishing source bill or output: ' + JSON.stringify([data.type, paid, output]))
        }
        // Only stateless decorative/material substrates. StrictNBTIngredient's
        // absent nbt field represents a pristine stack; named/state-bearing
        // inputs are not silently erased. No storage/equipment upgrade uses it.
        data.type = 'minecraft:crafting_shapeless'
        data.ingredients = [{ type: 'forge:nbt', item: base }]
        for (var i = 0; i < sticks; i++) data.ingredients.push({ item: 'minecraft:stick' })
        delete data.key
        delete data.pattern
        if (count !== undefined) data.result.count = count
    })
}

function bcClashCanonical(value) {
    if (Array.isArray(value)) return value.map(bcClashCanonical)
    if (value && typeof value === 'object') {
        var sorted = {}
        Object.keys(value).sort().forEach(function (key) { sorted[key] = bcClashCanonical(value[key]) })
        return sorted
    }
    return value
}

function bcClashShapeFromRoles(data, pattern, roles) {
    if (data.type !== 'minecraft:crafting_shapeless' || !Array.isArray(data.ingredients)) throw new Error('expected a shapeless role bill')
    var remaining = data.ingredients.slice(), keys = {}
    var used = pattern.join('').split('').filter(function (symbol) { return symbol !== ' ' })
    Object.keys(roles).forEach(function (symbol) {
        var allowed = roles[symbol].map(function (entry) { return JSON.stringify(bcClashCanonical(entry)) })
        var expected = used.filter(function (placed) { return placed === symbol }).length
        if (!expected) throw new Error('unused ingredient role ' + symbol)
        for (var i = 0; i < expected; i++) {
            var match = remaining.findIndex(function (entry) { return allowed.indexOf(JSON.stringify(bcClashCanonical(entry))) >= 0 })
            if (match < 0) throw new Error('unmatched ingredient role ' + symbol)
            var chosen = remaining.splice(match, 1)[0]
            if (keys[symbol] && JSON.stringify(bcClashCanonical(keys[symbol])) !== JSON.stringify(bcClashCanonical(chosen)))
                throw new Error('mixed predicates within ingredient role ' + symbol)
            keys[symbol] = chosen
        }
    })
    if (remaining.length || used.some(function (symbol) { return !keys[symbol] })) throw new Error('unexpected extra shapeless ingredients or role')
    data.type = 'minecraft:crafting_shaped'
    data.pattern = pattern
    data.key = keys
    delete data.ingredients
}

function bcClashCoalesce(event, ids) {
    var entries = []
    ids.forEach(function (id) {
        event.forEachRecipe({ id: id }, function (recipe) {
            var data = bcClashNativeData(recipe, id)
            if (!data.result || !data.result.item) throw new Error('[recipe-clash] unexpected duplicate result ' + id)
            var count = data.result.count || 1
            delete data.result.count
            entries.push({ id: id, count: count, semantics: JSON.stringify(bcClashCanonical(data)) })
        })
    })
    if (entries.length !== 2) return  // Never resurrect an absent/previously cut route.
    if (entries[0].semantics !== entries[1].semantics) {
        throw new Error('[recipe-clash] duplicate semantics differ: ' + ids.join(', '))
    }
    entries.sort(function (a, b) { return a.count - b.count || (a.id < b.id ? -1 : 1) })
    event.remove({ id: entries[1].id })
}

ServerEvents.recipes(function (event) {
    // Deliberately untouched: Cold Sweat purity recipes need native water/
    // temperature state copying, not static NBT results.
    // A pristine Cursed Cage costs eight Demon Slates. The ninth stays
    // explicit; never consume a configured cage or a bound focus.
    bcClashRewrite(event, 'goety:focus/sensing_focus', function (data) {
        // The upstream pattern has three different symbols. Earlier gating
        // makes every one a Demon Slate without coalescing the serialized key.
        var fullGrid = Array.isArray(data.pattern) && data.pattern.length === 3 && data.pattern.every(function (row) {
            return typeof row === 'string' && row.length === 3 && row.indexOf(' ') < 0
        })
        var symbols = fullGrid ? new Set(data.pattern.join('').split('')) : new Set()
        if (data.type !== 'minecraft:crafting_shaped' || !fullGrid || !data.key || Object.keys(data.key).length !== symbols.size ||
            !Array.from(symbols).every(function (symbol) {
                var slate = data.key[symbol]
                return slate && Object.keys(slate).length === 1 && slate.item === 'bloodmagic:demonslate'
            }) || !data.result || data.result.item !== 'goety:sensing_focus' || (data.result.count !== undefined && data.result.count !== 1)) {
            throw new Error('expected the exact nine-Demon-Slate sensing focus bill')
        }
        data.pattern = ['C', 'S']
        data.key = { C: { type: 'forge:nbt', item: 'goety:cursed_cage' }, S: { item: 'bloodmagic:demonslate' } }
    })
    ;['powergrid:crafting/pins', 'iceandfire:copper_pile'].forEach(function (id, i) {
        bcClashRewrite(event, id, function (data) {
            data.type = 'minecraft:crafting_shaped'
            data.pattern = i === 0 ? ['N', 'N'] : ['NN']
            data.key = { N: { tag: 'forge:nuggets/copper' } }
            delete data.ingredients
        })
    })
    // Explicit material-equivalent finishing keeps alternate forms reachable
    // even where worldgen/casting prefers the primary form. No global retagging,
    // nine-unit compression profit, or quarantined Fallout steel source.
    ;[
        ['iceandfire_raw_silver_block', 'occultism:raw_silver_block', 'iceandfire:raw_silver_block'],
        ['tconstruct_knightmetal_block', 'twilightforest:knightmetal_block', 'tconstruct:knightmetal_block']
    ].forEach(function (route) {
        if (!Item.exists(route[1]) || !Item.exists(route[2])) return
        event.custom({
            type: 'minecraft:crafting_shapeless',
            ingredients: [{ type: 'forge:nbt', item: route[1] }, { item: 'minecraft:stick' }],
            result: { item: route[2] }
        }).id('kubejs:recipe_clash_finish/' + route[0])
    })

    // Retain native direct compression; alternative cosmetic crates finish
    // the exact primary crate, retaining all nine produce units on round trips.
    ;['beetroot', 'carrot', 'potato'].forEach(function (crop) {
        bcClashFinish(event, 'quark:building/crafting/compressed/' + crop + '_crate', 'farmersdelight:' + crop + '_crate', 1,
            ['minecraft:crafting_shaped', 'minecraft:' + crop, 9, 'quark:' + crop + '_crate', 1])
    })
    bcClashFinish(event, 'quark:building/crafting/compressed/apple_crate', 'fruitsdelight:apple_crate', 1,
        ['minecraft:crafting_shaped', 'minecraft:apple', 9, 'quark:apple_crate', 1])
    bcClashRewrite(event, 'rats:assorted_vegetables', function (data) {
        if (data.type !== 'minecraft:crafting_shapeless' || data.ingredients.length !== 9) {
            throw new Error('[recipe-clash] unexpected assorted vegetables batch')
        }
        // Three independently named crop families, not nine interchangeable
        // slots in one vegetable union. Original nine-vegetable cost remains.
        data.ingredients = []
        ;['carrot', 'potato', 'beetroot'].forEach(function (crop) {
            for (var i = 0; i < 3; i++) data.ingredients.push({ tag: 'forge:crops/' + crop })
        })
    })
    bcClashFinish(event, 'hexerei:polished_mahogany_button', 'hexerei:mahogany_button', 1,
        ['minecraft:crafting_shaped', 'hexerei:polished_mahogany_planks', 1, 'hexerei:polished_mahogany_button', 1])
    bcClashFinish(event, 'dawnoftimebuilder:curved_raked_gravel', 'minecraft:gravel', 1,
        ['minecraft:crafting_shaped', 'minecraft:gravel', 3, 'dawnoftimebuilder:curved_raked_gravel', 3], 1)
    bcClashFinish(event, 'dawnoftimebuilder:straight_raked_gravel', 'minecraft:gravel', 2,
        ['minecraft:crafting_shaped', 'minecraft:gravel', 3, 'dawnoftimebuilder:straight_raked_gravel', 3], 1)
    bcClashFinish(event, 'tconstruct:common/materials/netherite_nugget_from_ingot', 'minecraft:netherite_ingot', 1,
        ['minecraft:crafting_shapeless', 'minecraft:netherite_ingot', 1, 'tconstruct:netherite_nugget', 9])
    // One stick is already occupied by the ordinary torch recipe.
    bcClashFinish(event, 'quark:tweaks/crafting/utility/misc/charcoal_to_black_dye', 'minecraft:charcoal', 2,
        ['minecraft:crafting_shapeless', 'minecraft:charcoal', 1, 'minecraft:black_dye', 1])

    // Identical native serializers, predicates, actions and result state mean
    // the same item's remainder behavior applies to both recipes. Only the
    // count differs; no new wrench, damage or container behavior is invented.
    try { bcClashCoalesce(event, ['fallout_wastelands_:heavycalibercasingcraft', 'fallout_wastelands_:heavycalibercrafting']) }
    catch (error) { console.error('[recipe-clash] incomplete; kept heavy-caliber routes: ' + error) }

    Object.keys(BC_CLASH_PATTERNS).forEach(function (id) {
        bcClashRewrite(event, id, function (data) {
            var pattern = BC_CLASH_PATTERNS[id]
            if (data.type !== 'minecraft:crafting_shaped' || bcClashCounts(data.pattern) !== bcClashCounts(pattern)) {
                throw new Error('[recipe-clash] ingredient-count drift for ' + id)
            }
            data.pattern = pattern
        })
    })

    // The food discriminator is explicit and handmade, not a new machine gate.
    bcClashRewrite(event, 'ubesdelight:minecraft/crafting/leaf_feast', function (data) {
        if (data.type !== 'minecraft:crafting_shapeless' || data.ingredients.length !== 3) {
            throw new Error('[recipe-clash] unexpected leaf feast inputs')
        }
        data.ingredients.push({ item: 'farmersdelight:rice' })
    })

    function exclude(base, subtracted) {
        return { type: 'forge:difference', base: base, subtracted: subtracted }
    }
    bcClashRewrite(event, 'minecraft:charcoal', function (data) {
        if (data.type !== 'minecraft:smelting' || !data.ingredient || data.result !== 'minecraft:charcoal') {
            throw new Error('unexpected charcoal cooking recipe')
        }
        data.ingredient = exclude(data.ingredient, [{ tag: 'malum:runewood_logs' }, { tag: 'malum:soulwood_logs' }])
    },bcClashRead)
    // Charring retains its native one-log smoking/blasting choices and their
    // time/XP. A smoker is four logs around a furnace: no later metal gate.
    // Retire only the superseded competing furnace route. Campfire would lose
    // furnace XP, so it is not a safe substitute merely by retaining JSON fields.
    event.remove({ id: 'dawnoftimebuilder:charred_spruce_log_stripped_from_smelting' })

    bcClashRewrite(event, 'immersive_weathering:cracked_bricks', function (data) {
        if (data.type !== 'minecraft:smelting' || data.result !== 'immersive_weathering:cracked_bricks' ||
                data.cookingtime !== 200 || data.experience !== 0.1) {
            throw new Error('[recipe-clash] unexpected cracked-brick cooking semantics')
        }
        // The retained Create Deco furnace default already pays the same one
        // brick substrate, 200 ticks and 0.1 XP. Finishing does not award XP twice.
        data.type = 'minecraft:crafting_shapeless'
        data.ingredients = [{ type: 'forge:nbt', item: 'createdeco:cracked_red_bricks' }, { item: 'minecraft:stick' }]
        data.result = { item: 'immersive_weathering:cracked_bricks' }
        delete data.ingredient
        delete data.cookingtime
        delete data.experience
    },bcClashRead)

    function splitPlanks(name, aetherTag, wool) {
        const id = 'minecraft:' + name
        const tag = { tag: aetherTag }
        const planks = { tag: 'minecraft:planks' }
        const normal = exclude(planks, tag)
        const aetherPlank = { type: 'forge:intersection', children: [planks, tag] }
        const extras = []
        try {
            var entries = bcClashCollect(event, id, function (data) {
                const keys = wool ? {'#': {item: wool}, X: planks} : {'#': planks}
                const pattern = wool ? ['###', 'XXX'] : ['#', '#']
                if (data.type !== 'minecraft:crafting_shaped' || JSON.stringify(data.pattern) !== JSON.stringify(pattern) ||
                    JSON.stringify(bcClashCanonical(data.key)) !== JSON.stringify(bcClashCanonical(keys)) ||
                    !data.result || data.result.item !== id || (data.result.count === undefined ? 1 : data.result.count) !== (wool ? 1 : 4)) {
                    throw new Error('unexpected native plank recipe shape or bill')
                }
                const alternate = JSON.parse(JSON.stringify(data))
                if (wool) {
                    // Center non-Aether; or center Aether with a non-Aether side.
                    // Standard horizontal mirroring covers either side in the second case.
                    data.pattern = ['###', 'PNP']; data.key = {'#': keys['#'], P: planks, N: normal}
                    alternate.pattern = ['###', 'NAP']; alternate.key = {'#': keys['#'], N: normal, A: aetherPlank, P: planks}
                } else {
                    // Top non-Aether; or top Aether and bottom non-Aether.
                    data.pattern = ['N', 'P']; data.key = {N: normal, P: planks}
                    alternate.pattern = ['A', 'N']; alternate.key = {A: aetherPlank, N: normal}
                }
                extras.push({id:'kubejs:recipe_clash_finish/mixed_plank_' + name, data:alternate, retire:false})
            })
            bcClashApply(event, entries.concat(extras))
        } catch (error) { console.error('[recipe-clash] incomplete; kept ' + id + ': ' + error) }
    }
    if (Platform.isLoaded('aether')) {
        splitPlanks('stick', 'aether:skyroot_stick_crafting', null)
        ;['white', 'orange', 'magenta', 'light_blue', 'yellow', 'lime', 'pink', 'gray',
            'light_gray', 'cyan', 'purple', 'blue', 'brown', 'green', 'red', 'black'].forEach(function (color) {
            splitPlanks(color + '_bed', 'aether:planks_crafting', 'minecraft:' + color + '_wool')
        })
    }
    var tiers = ['', 'copper_', 'iron_', 'gold_', 'diamond_', 'netherite_']
    bcClashRewrite(event, 'minecraft:shulker_box', function (data) {
        data.key['#'] = exclude({ tag: 'forge:chests' }, tiers.map(function (tier) {
            return { item: 'sophisticatedstorage:' + tier + 'chest' }
        }))
    })
    ;['alexscaves:metal_barrel', 'alexscaves:metal_barrel_from_iron'].forEach(function (id) {
        bcClashRewrite(event, id, function (data) {
            data.key.B = exclude({ tag: 'forge:barrels/wooden' }, tiers.map(function (tier) {
                return { item: 'sophisticatedstorage:' + tier + 'barrel' }
            }))
        })
    })
    bcClashRewrite(event, 'goety:dark_altar_stone', function (data) {
        data.key.s = exclude(data.key.s, ['blackstone', 'deepslate', 'highrock', 'ominous_stone'].map(function (family) {
            return { tag: 'goety:full_' + family + '_craft' }
        }))
    })
    bcClashRewrite(event, 'goety:shade/shade_stone_craft', function (data) {
        data.key.s = exclude({ tag: 'forge:stone' }, { tag: 'forge:sandstone' })
    })
    bcClashRewrite(event, 'supplementaries:stone_lamp', function (data) {
        data.key['0'] = exclude({ tag: 'forge:stone' }, [
            { item: 'minecraft:blackstone' }, { item: 'minecraft:deepslate' }
        ])
    })

    // Restore exact source identities after broad upstream/pack material aliases.
    // These are reversible material products, not functional construction uses.
    var identityKeys = {
        'minecraft:slime_block': { '#': { item: 'minecraft:slime_ball' } },
        'tconstruct:common/slime/ender/slimeblock': { '#': { item: 'tconstruct:ender_slime_ball' } },
        'tconstruct:common/slime/ichor/slimeblock': { '#': { item: 'tconstruct:ichor_slime_ball' } },
        'tconstruct:common/slime/sky/slimeblock': { '#': { item: 'tconstruct:sky_slime_ball' } },
        'alexscaves:uranium_from_shard': { N: { item: 'alexscaves:uranium_shard' } },
        'occultism:crafting/raw_silver_block': { p: { item: 'occultism:raw_silver' } },
        'iceandfire:raw_silver_to_raw_silver_block': { '#': { item: 'iceandfire:raw_silver' } },
        // Fallout steel ingots are already quarantined. Do not reopen that
        // material or turn its residual recipes into unreachable new routes.
        'tconstruct:common/materials/steel_block_from_ingots': {
            '#': { item: 'tconstruct:steel_ingot' }, '*': { item: 'tconstruct:steel_ingot' }
        },
        'tconstruct:common/materials/knightmetal_block_from_ingots': {
            '#': { item: 'tconstruct:knightmetal_ingot' }, '*': { item: 'tconstruct:knightmetal_ingot' }
        },
        'twilightforest:compressed_blocks/knightmetal_block': { '#': { item: 'twilightforest:knightmetal_ingot' } }
    }
    Object.keys(identityKeys).forEach(function (id) {
        bcClashRewrite(event, id, function (data) {
            Object.keys(identityKeys[id]).forEach(function (key) {
                if (!data.key || !data.key[key]) throw new Error('[recipe-clash] missing identity key ' + id + '/' + key)
                data.key[key] = identityKeys[id][key]
            })
        })
    })
    var identitySingles = {
        'alexscaves:uranium_from_block': 'alexscaves:block_of_uranium',
        'occultism:crafting/raw_silver_ingot_from_block': 'occultism:raw_silver_block',
        'iceandfire:raw_silver_block_to_raw_silver': 'iceandfire:raw_silver_block',
        'tconstruct:common/materials/steel_nugget_from_ingot': 'tconstruct:steel_ingot',
        'tconstruct:common/materials/knightmetal_ingot_from_block': 'tconstruct:knightmetal_block',
        'twilightforest:compressed_blocks/reversed/knightmetal_block_ingot': 'twilightforest:knightmetal_block'
    }
    Object.keys(identitySingles).forEach(function (id) {
        bcClashRewrite(event, id, function (data) {
            if (data.type !== 'minecraft:crafting_shapeless' || data.ingredients.length !== 1) {
                throw new Error('[recipe-clash] unexpected identity decomposition ' + id)
            }
            data.ingredients = [{ item: identitySingles[id] }]
        })
    })

    // Keep the native fine-wood honeycomb ring. Both exact-family wax batches
    // preserve eight logs/one honeycomb/eight outputs, with the wax applicator
    // at a corner rather than the competing generic recipe's center.
    ;['dawnoftimebuilder:waxed_acacia_log_stripped', 'dawnoftimebuilder:waxed_oak_log_stripped'].forEach(function (id) {
        bcClashRewrite(event, id, function (data) {
            var wood = id.indexOf('acacia') >= 0 ? 'acacia' : 'oak'
            bcClashShapeFromRoles(data, ['HWW', 'WWW', 'WWW'], {
                H:[{item:'minecraft:honeycomb'}], W:[{item:'minecraft:stripped_' + wood + '_log'}]
            })
        })
    })

    // The native cells are ordinary shapeless recipes, not state-copying upgrade
    // serializers. Keep the layouts and exact components; the housing pays proof.
    ;[
        ['arseng:portable_source_cell_64k', ['AB', 'CD'], '64k'],
        ['arseng:portable_source_cell_256k', ['AC', 'DB'], '256k']
    ].forEach(function (cell) {
        bcClashRewrite(event, cell[0], function (data) {
            bcClashShapeFromRoles(data, cell[1], { A:[{item:'ae2:chest'}], B:[{item:'ae2:cell_component_' + cell[2]}],
                C:[{item:'ae2:energy_cell'}], D:[{item:'arseng:source_cell_housing'}] })
        })
    })

    ;['fire', 'ice', 'lightning'].forEach(function (kind) {
        bcClashRewrite(event, 'iceandfire:banners/banner_pattern_' + kind + '_head', function (data) {
            bcClashShapeFromRoles(data, ['S', 'P'], {S:[{item:'iceandfire:dragon_skull_' + kind}], P:[{item:'minecraft:paper'}]})
        })
    })
    bcClashRewrite(event, 'supplementaries:dragon_banne_pattern', function (data) {
        bcClashShapeFromRoles(data, ['PS'], {P:[{item:'minecraft:paper'}],
            S:[{item:'minecraft:dragon_head'}, {tag:'forge:skulls/dragon'}]})
    })

    // Both moss/vine routes are changed together. Keeping either shapeless
    // opponent would still capture every arrangement of the same two inputs.
    try {
        var mossPlan = []
        ;[
            ['createdeco:mossy_red_bricks_from_moss_block', ['AB']],
            ['createdeco:mossy_red_bricks_from_vine', ['AB']],
            ['immersive_weathering:mossy_bricks_from_moss_block', ['A', 'B']],
            ['immersive_weathering:mossy_bricks_from_vine', ['A', 'B']]
        ].forEach(function (mossing) {
            mossPlan = mossPlan.concat(bcClashCollect(event, mossing[0], function (data) {
                var coating = mossing[0].endsWith('_vine') ? 'minecraft:vine' : 'minecraft:moss_block'
                bcClashShapeFromRoles(data, mossing[1], {A:[{item:'minecraft:bricks'}], B:[{item:coating}]})
            }))
        })
        bcClashApply(event, mossPlan)
    } catch (error) { console.error('[recipe-clash] incomplete; kept coupled mossing routes: ' + error) }
})
