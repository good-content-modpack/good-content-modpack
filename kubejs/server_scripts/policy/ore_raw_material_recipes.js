// Keep legacy raw-metal conversion recipes on the authored geological feeds.
// The original ingredients and metal quantities remain the same; only results
// that exposed bypassing raw-ore identities are redirected.
var BC_RAW_METAL_RECIPE_ROUTES = [
    {
        source: 'quark:building/crafting/raw_iron_bricks_revert',
        id: 'kubejs:ore_policy/raw_iron_bricks_to_tin_quartz',
        output: '9x ore_deposits:small_ore_chunk_tin_quartz',
        ingredients: ['quark:raw_iron_bricks']
    },
    {
        source: 'quark:building/crafting/raw_copper_bricks_revert',
        id: 'kubejs:ore_policy/raw_copper_bricks_to_copper_bloom',
        output: '9x ore_deposits:small_ore_chunk_copper_bloom',
        ingredients: ['quark:raw_copper_bricks']
    },
    {
        source: 'quark:building/crafting/raw_gold_bricks_revert',
        id: 'kubejs:ore_policy/raw_gold_bricks_to_gold_nuggets',
        output: '36x minecraft:gold_nugget',
        ingredients: ['quark:raw_gold_bricks']
    },
    {
        source: 'goety:psgold',
        id: 'kubejs:ore_policy/philosophers_stone_gold_nuggets',
        output: '8x minecraft:gold_nugget',
        ingredients: ['#forge:raw_materials/gold', 'goety:philosophers_stone']
    }
]

ServerEvents.recipes(function (event) {
    if (!Platform.isLoaded('ore_deposits')) return

    for (var i = 0; i < BC_RAW_METAL_RECIPE_ROUTES.length; i++) {
        var route = BC_RAW_METAL_RECIPE_ROUTES[i]
        var sources = []
        event.addedRecipes.forEach(function (recipe) {
            if (!recipe.removed && String(recipe.getId()) === route.source) sources.push(recipe)
        })
        if (sources.length === 0) event.forEachRecipe({ id: route.source }, function (recipe) {
            if (!recipe.removed) sources.push(recipe)
        })
        // These are replacements, not standalone recovery recipes. An upstream
        // pack intentionally disabling one should not get a new equivalent ID.
        if (!sources.length) continue
        if (sources.length !== 1) {
            console.warn('[ore-policy] ambiguous live source ' + route.source + '; conversion omitted')
            continue
        }
        var staged = null
        try {
            staged = event.shapeless(route.output, route.ingredients)
            if (!staged || staged.json === null) throw new Error('serializer rejected conversion')
            staged.id(route.id)
            // A staged source at the same ID can shadow an earlier native row.
            // Retire that original too, rather than reviving it after this move.
            event.remove({ id: route.source })
            sources[0].removed = true
        } catch (error) {
            if (staged) staged.removed = true
            console.warn('[ore-policy] unable to convert ' + route.source + ': ' + error)
        }
    }
})
