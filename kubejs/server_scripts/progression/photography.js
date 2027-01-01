// priority: -100014
// Replace both original recipes and queued bronze-stock rewrites. Keep Exposure's
// recipe IDs, film tags and native frame transfer (including its Create spout hook).
ServerEvents.recipes(event => {
    const recipes = new Map()
    function item(id) { return { item: id } }
    function assembly(id, pattern, materials, count) {
        const key = {}
        Object.keys(materials).forEach(symbol => { key[symbol] = item(materials[symbol]) })
        return { type: 'create:mechanical_crafting', acceptMirrored: false, pattern: pattern,
            key: key, result: { item: 'exposure:' + id, count: count } }
    }
    recipes.set('exposure:camera', assembly('camera', [' BS ', 'PMGP', ' BBB'], {
        B: 'create:brass_sheet', S: 'minecraft:stone_button', P: 'create:iron_sheet',
        M: 'create:precision_mechanism', G: 'minecraft:glass_pane'
    }, 1))
    recipes.set('exposure:lightroom', assembly('lightroom', [' BGB ', ' PTRP', ' BCB '], {
        B: 'create:iron_sheet', G: 'minecraft:glass_pane', P: 'create:brass_sheet',
        T: 'minecraft:redstone_torch', R: 'create:polished_rose_quartz', C: 'create:brass_casing'
    }, 1))

    // Color requires a polished optical filter. No recipe consumes another roll:
    // doing so would also accept a player's exposed film and destroy its frames.
    // Rhino needs a fresh function scope for the const bindings of each variant.
    const variants = [false, true]
    variants.forEach(color => {
        variants.forEach(fast => {
            const film = (fast ? 'high_sensitivity_' : '') + (color ? 'color' : 'black_and_white') + '_film'
            variants.forEach(plastic => {
                const materials = { S: 'occultism:silver_dust', H: 'kubejs:bronze_nugget',
                    F: plastic ? 'pneumaticcraft:plastic' : 'minecraft:dried_kelp',
                    A: fast ? 'minecraft:prismarine_crystals' : 'minecraft:bone_meal' }
                const pattern = ['HSH', 'FFF', ' A ']
                if (color) {
                    materials.Q = 'create:polished_rose_quartz'
                    materials.L = 'minecraft:lapis_lazuli'
                    pattern.push('LQL')
                }
                recipes.set((plastic ? 'kubejs:photography/plastic_' : 'exposure:') + film,
                    assembly(film, pattern, materials, plastic ? 4 : 1))
            })
            if (!color) return // Keep native water development for monochrome.
            const roll = item('exposure:' + film)
            // Three baths, as in Exposure: rinse, acidic stop bath, final wash.
            // All steps must be spouts for Exposure to carry the images through.
            const sequence = ['minecraft:water', 'water_collection:lemon_juice', 'minecraft:water'].map(fluid => ({
                type: 'create:filling', ingredients: [roll, { fluid: fluid, amount: 250, nbt: {} }], results: [roll]
            }))
            recipes.set('create:sequenced_assembly/' + film + '_developing', {
                type: 'create:sequenced_assembly', ingredient: roll, transitionalItem: roll,
                loops: 1, sequence: sequence, results: [item('exposure:developed_color_film')]
            })
        })
    })
    // One lemon presses into 250 mB. The native serializer returns the water bottles.
    function water() {
        return ['minecraft:water', 'water'].map(id => ({ type: 'forge:partial_nbt',
            item: 'minecraft:potion', nbt: '{Potion:"' + id + '"}' }))
    }
    recipes.set('exposure:color_film_developing', {
        type: 'exposure:film_developing', film: { tag: 'exposure:color_film_rolls' },
        ingredients: [water(), item('fruitsdelight:lemon'), water()], result: item('exposure:developed_color_film')
    })
    function retire(recipe) {
        if (recipes.has(String(recipe.getId()))) recipe.removed = true
    }
    event.forEachRecipe({ mod: 'exposure' }, retire)
    event.forEachRecipe({ type: 'create:sequenced_assembly' }, retire)
    if (event.addedRecipes) event.addedRecipes.forEach(retire)
    recipes.forEach((recipe, id) => event.custom(recipe).id(id))
})
