// One chunk, one pass. Leave core and host recipes untouched.
ServerEvents.recipes(event => {
    const geo = 'ore_deposits:'
    const products = JSON.parse(String(JsonIO.readString('kubejs/config/ore_products.json')))
    Object.keys(products.families).forEach(family => {
        const chunk = {item: geo + 'ore_chunk_' + family}
        const feed = geo + 'crushed_' + family
        const basic = 2, advanced = 4
        // Preserve native recipe settings and all secondary Ars rolls.
        ;['kaleidoscope_cookery/millstone/ore_chunks/', 'ars_nouveau/separation/'].forEach(path => {
            const id = geo + 'compat/' + path + family
            event.forEachRecipe({id: id}, recipe => {
                if (recipe.removed) return
                try {
                    recipe.serialize()
                    const data = JSON.parse(String(recipe.json))
                    const ars = path.startsWith('ars_nouveau/')
                    if (!data || data.type !== (ars ? 'ars_nouveau:crush' : 'kaleidoscope_cookery:millstone')) {
                        throw new Error('unexpected crusher serializer')
                    }
                    if (ars) {
                        const edges = Array.isArray(data.output) ? data.output.filter(edge => edge && edge.item === feed) : []
                        if (edges.length !== 1 || (edges[0].chance !== undefined && edges[0].chance !== 1)) {
                            throw new Error('expected one guaranteed crushed-feed output')
                        }
                        edges[0].count = advanced
                    } else {
                        if (!data.result || data.result.item !== feed) throw new Error('unexpected millstone output')
                        data.result.count = basic
                    }
                    const staged = event.custom(data)
                    if (!staged || staged.json === null) throw new Error('serializer rejected the recipe')
                    staged.id(id)
                    event.remove({id: id})
                } catch (error) {
                    console.warn('[ore-crushing] kept ' + id + ': ' + error)
                }
            })
        })
        ;['milling', 'crushing'].forEach(method => {
            const id = geo + 'compat/create/' + method + '/ore_chunks/' + family
            event.remove({id: id})
            event.custom({type: 'create:' + method, ingredients: [chunk], processingTime: 400,
                results: [{item: feed, count: method === 'milling' ? basic : advanced}]}).id(id)
        })
        // Tier filtering is native to Occultism. Never change the global spirit
        // multipliers, which would change every other mod's crushing recipes.
        event.remove({id: geo + 'compat/occultism/separation/' + family})
        ;[1, 2].forEach(tier => {
            event.custom({type: 'occultism:crushing', ingredient: chunk, crushing_time: 200,
                min_tier: tier, max_tier: tier === 1 ? 1 : 4, ignore_crushing_multiplier: true,
                result: {item: feed, count: tier === 1 ? basic : advanced}}).id('kubejs:geology/spirit_' + tier + '/' + family)
        })
        event.custom({type: 'hexerei:pestle_and_mortar', ingredients: [chunk], grindingTime: 300,
            output: {item: feed, count: basic}}).id('kubejs:geology/mortar/' + family)

        // Pulverize works on placed blocks, not inventory items. Only process
        // the two native hosts for which the exact replacement is known.
        ;['stone', 'deepslate'].forEach(host => {
            const ore = (host === 'stone' ? '' : 'deepslate_') + family
            event.custom({type: 'goety:pulverize', ingredient: [{item: geo + ore}],
                block_result: 'minecraft:' + host, item_result: {item: feed, count: basic}})
                .id('kubejs:geology/pulverize/' + ore)
        })
    })
})
