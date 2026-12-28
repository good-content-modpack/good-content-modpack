// priority: -100010
// Match the cheapest production route, including reusable molds and chainmail.
ServerEvents.recipes(event => {
    function revise(id, change) {
        event.forEachRecipe({ id: id }, recipe => {
            if (recipe.removed) return
            try {
                recipe.serialize()
                const data = JSON.parse('' + recipe.json)
                change(data)
                const staged = event.custom(data)
                if (!staged || staged.json === null) throw new Error('serializer rejected replacement')
                staged.id(id)
                recipe.removed = true
            } catch (error) {
                console.warn('[recycling] keeping original ' + id + ': ' + error)
            }
        })
    }
    revise('powergrid:cutting/copper_wire_cutting', data => {
        if (data.type !== 'create:cutting' || !Array.isArray(data.results) || data.results.length !== 1 ||
            !data.results[0] || data.results[0].item !== 'powergrid:wire') {
            throw new Error('expected exactly one Power Grid copper wire output')
        }
        data.results[0].count = 2
    })
    const diesel = 'createdieselgenerators:'
    revise(diesel + 'compression_molding/chain', data => {
        // 110 mB bronze without requiring eleven basin inputs.
        data.ingredients = [{ tag: 'forge:ingots/bronze' }, { tag: 'forge:nuggets/bronze' }, { tag: 'forge:nuggets/bronze' }]
    })
    revise(diesel + 'compression_molding/bucket', data => {
        data.ingredients = [{ tag: 'forge:plates/iron' }, { tag: 'forge:plates/iron' }, { tag: 'forge:plates/iron' }]
    })
    // 84 chips -> 21 blocks -> 42 slabs -> 6 composters. Sticks cost one chip.
    ;['composter', 'sticks'].forEach(kind => {
        revise(diesel + 'crushing/wood_chip_' + kind, data => {
            data.results = [{ item: diesel + 'wood_chip', count: kind === 'composter' ? 14 : 1 }]
        })
    })
    revise('goety:silt/cobbled_siltstone_slab_from_cobbled_siltstone_slab_stonecutting', data => {
        data.ingredient = { item: 'goety:cobbled_siltstone' }
    })
})

// Keep damage scaling and legitimate four-unit armor salvage. The fitted Small
// Blade isn't two more diamonds/gold ingots.
ServerEvents.tags('item', event => {
    ;['diamond', 'gold'].forEach(metal => {
        const tag = 'tconstruct:melting/' + metal + '/tools_costing_'
        ;['longsword', 'tachi'].forEach(weapon => {
            const item = 'epicfight:' + (metal === 'gold' ? 'golden' : metal) + '_' + weapon
            event.remove(tag + '4', item)
            event.add(tag + '2', item)
        })
    })
})
