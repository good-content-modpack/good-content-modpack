// Preserve PowerGrid's native saw work, one wooden slab and two-circuit yield.
// Create cutting has one item input, so pay a real plate when preparing the
// SAME wooden-slab species, then require that marked slab on the native saw.
ServerEvents.recipes(function (event) {
    if (!Platform.isLoaded('powergrid') || !Platform.isLoaded('machine_parts')) return

    var cut = 'powergrid:cutting/empty_circuit_slabs'
    var staged = []
    function stage(id, data) {
        var recipe = event.custom(data)
        if (!recipe || recipe.json === null) throw new Error('Serializer refused ' + id)
        staged.push(recipe)
        recipe.id(id)
    }
    try {
        var ids = Ingredient.of('#minecraft:wooden_slabs').itemIds
        if (!ids || !ids.length) throw new Error('PowerGrid cutting requires the loaded wooden-slab tag')
        if (!Item.exists('tconstruct:large_plate')) throw new Error('PowerGrid cutting requires the loaded large plate')
        var slabs = [], seen = new Set()
        for (var i = 0; i < ids.length; i++) {
            var slab = String(ids[i])
            var match = /^([a-z0-9_.-]+):([a-z0-9_./-]+)$/.exec(slab)
            if (!match || match[1] === '.' || match[1] === '..' || match[2].split('/').some(part => part === '' || part === '.' || part === '..')
                || !Item.exists(slab)) throw new Error('Invalid live PowerGrid slab: ' + slab)
            if (!seen.has(slab)) { seen.add(slab); slabs.push(slab) }
        }
        slabs.sort().forEach(function (slab) {
            // Strict native NBT matches the default untagged slab and survives
            // recipe sync. Refuse other stack data rather than overwriting it.
            stage('kubejs:powergrid_cutting/prepare/' + slab.replace(':', '/'), {
                type: 'minecraft:crafting_shapeless',
                ingredients: [{ type:'forge:nbt', item:slab }, { item:'tconstruct:large_plate' }],
                result: { item:slab, nbt:{ machine_parts:{ empty_circuit_slab:1 } } }
            })
        })
        stage(cut, {
            type: 'create:cutting',
            ingredients: [{ type: 'forge:partial_nbt', items: slabs,
                nbt: { machine_parts: { empty_circuit_slab: 1 } } }],
            processingTime: 50,
            results: [{ item: 'powergrid:empty_circuit', count: 2 }]
        })
    } catch (error) {
        staged.forEach(recipe => { recipe.removed = true })
        event.remove({ id:cut }) // Do not re-enable the unpriced native path.
        throw new Error('[powergrid-cutting] ' + error)
    }
    event.remove({ id:cut })
})
