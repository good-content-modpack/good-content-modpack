// priority: -100004
// Run after pack recipe edits so removed routes stay removed and live ingredient
// rewrites are paid. Do not convert other mods' recipes for the same outputs.
ServerEvents.recipes(event => {
    const ids = new Set(['kubejs:dragon_ecology/mechanical_elytra', 'kubejs:precision_factory/quark_crafter',
        'kubejs:thermal_pressure/airtight_machine_block', 'kubejs:powered_works/refinement/crushing_wheels'])
    ;['oc2r', 'complicated_bees', 'powergrid', 'trackwork', 'vs_clockwork'].forEach(mod => {
        const prefix = ['vs_clockwork', 'powergrid'].includes(mod) ? 'mechanical_crafting/' : ''
        global.lineOutputs[mod].split(' ').forEach(name => ids.add(mod + ':' + prefix + name))
    })
    global.lineOutputs.prettypipes.split(' ').forEach(name => ids.add('kubejs:meteor_logistics/high_' + name))
    const lines = {}
    function collect(recipe) {
        if (recipe.removed) return
        const id = String(recipe.getId())
        if (!ids.has(id) && !id.startsWith('kubejs:create/mechanical_crafting/protection_pixel/')) return
        try {
            recipe.serialize()
            const data = JSON.parse(String(recipe.json))
            // Custom mechanical serializers can transfer part data. A static Create
            // output would silently discard it; never replace those here.
            if (data.type !== 'create:mechanical_crafting') return
            lines[id] = { recipe: recipe, data: data }
        } catch (error) {
            console.warn('[assembly-lines] kept ' + id + ': ' + error)
        }
    }
    event.forEachRecipe({ type: 'create:mechanical_crafting' }, collect)
    if (event.addedRecipes) event.addedRecipes.forEach(collect)
    Object.keys(lines).forEach(id => {
        const line = lines[id], data = line.data
        let blankRecipe = null
        try {
            if (!Array.isArray(data.pattern) || !data.pattern.every(row => typeof row === 'string') ||
                !data.key || !data.result || typeof data.result.item !== 'string') throw new Error('invalid mechanical bill')
            const parts = []
            data.pattern.join('').split('').forEach(symbol => {
                if (symbol !== ' ') parts.push(data.key[symbol])
            })
            if (parts.length < 2 || parts.some(part => !part || typeof part !== 'object')) throw new Error('missing assembly ingredient')
            const blank = 'kubejs:unfinished_' + data.result.item.replace(':', '_')
            if (!Item.exists(blank)) throw new Error('missing assembly blank ' + blank)
            const work = { item: blank }
            // Cutting one original ingredient selects this build without a new fee.
            blankRecipe = event.custom({ type: 'minecraft:stonecutting', ingredient: parts.shift(), result: blank, count: 1 })
            if (!blankRecipe || blankRecipe.json === null) throw new Error('blank serializer rejected the recipe')
            blankRecipe.id('kubejs:assembly_blanks/' + data.result.item.replace(':', '/'))
            const assembly = event.custom({ type: 'create:sequenced_assembly', ingredient: work, transitionalItem: work,
                sequence: parts.map(part => ({ type: 'create:deploying', ingredients: [work, part], results: [work] })),
                results: [data.result], loops: 1 })
            if (!assembly || assembly.json === null) throw new Error('assembly serializer rejected the recipe')
            assembly.id(id)
            line.recipe.removed = true
        } catch (error) {
            if (blankRecipe) blankRecipe.removed = true
            console.warn('[assembly-lines] kept ' + id + ': ' + error)
        }
    })
})
