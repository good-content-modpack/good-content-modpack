// priority: -100
// Override the standalone geology recipes only in the pack. Keep the item IDs
// for saved stacks, and never retag whole deposits as conventional metal ores.
ServerEvents.tags('item', event => {
    ;['tin_quartz','black_shale','embercrown'].forEach(family => {
        const tag = 'kubejs:geology_payment/' + family
        event.add(tag, ['ore_deposits:' + family, 'ore_deposits:deepslate_' + family])
        event.add(tag, new RegExp('^excavated_variants:.+_' + family + '$'))
    })
    event.add('ore_deposits:radioactive_forms/uranium/final_forms', 'fallout_wastelands_:uranium_nugget')
    event.add('ore_deposits:radioactive_forms/thorium/final_forms', 'kubejs:thorium_nugget')
    if (Platform.isLoaded('fission_reactors')) {
        var nuclear = JSON.parse(String(JsonIO.readString('kubejs/config/ore_products.json'))).nuclear_nuggets
        Object.keys(nuclear).forEach(m => event.add('ore_deposits:radioactive_forms/' + m + '/final_forms', nuclear[m]))
    }
})
ServerEvents.recipes(event => {
    const geo = 'ore_deposits:'
    const products = JSON.parse(String(JsonIO.readString('kubejs/config/ore_products.json')))
    const nugget = products.nuggets
    if (Platform.isLoaded('fission_reactors')) Object.keys(products.nuclear_nuggets).forEach(m => {
        nugget[m] = products.nuclear_nuggets[m]
    })
    function product(key) {
        const id = nugget[key] || products.minerals[key]
        if (!id || !Item.exists(id)) throw new Error('Missing ore product: ' + key + ' (' + id + ')')
        return id
    }
    // Only old saves supply these inputs. Preserve the previous 40 mB of
    // recoverable metal; tungsten was a single non-melting carbide payment.
    Object.keys(nugget).forEach(metal => {
        event.shapeless((metal === 'tungsten' ? '1x ' : '4x ') + product(metal), [geo + metal + '_concentrate'])
            .id('kubejs:geology/recover/' + metal)
    })
    Object.keys(products.families).forEach(family => {
        const split = products.families[family]
        const primary = product(split.primary)
        const feed = geo + 'crushed_' + family
        const secondaries = new Set()
        ;['string', 'andesite', 'zinc', 'brass'].forEach(mesh => {
            ;['dry', 'wet'].forEach(state => {
                const id = geo + 'compat/createsifter/sifting/' + family + '/' + mesh + '_' + state
                // Each row lists the guaranteed secondary and two independent bonuses.
                const row = split[mesh][state].map(product)
                if (row.length !== 3 || new Set([primary].concat(row)).size !== 4 || secondaries.has(row[0])) {
                    throw new Error('Invalid or duplicate sift output: ' + id)
                }
                secondaries.add(row[0])
                const recipe = {
                    type: 'createsifter:sifting', processingTime: 500,
                    ingredients: [{item: feed}, {item: 'createsifter:' + mesh + '_mesh'}],
                    results: [{item: primary}, {item: row[0]}, {item: row[1], chance: 0.10}, {item: row[2], chance: 0.05}]
                }
                if (state === 'wet') recipe.waterlogged = true
                event.remove({id: id})
                event.custom(recipe).id(id)
            })
        })
        ;['create/rinsing', 'pneumaticcraft/separation', 'bloodmagic/separation',
            family === 'tin_quartz' ? 'hexerei/diamond_assay' : 'hexerei/separation'].forEach(route => {
            event.remove({id: geo + 'compat/' + route + '/' + family})
        })
        event.shapeless(feed, [geo + 'rinsed_' + family]).id('kubejs:geology/recover/' + family)
    })

    // Adapt only the named slot. Clone the loaded recipe so pack-edited costs,
    // ritual fields, quantities and all pre-existing payment choices survive.
    function adapt(id, change) {
        event.forEachRecipe({id: id}, r => {
            if (r.removed) return
            const staged = []
            try {
                r.serialize()
                const data = JSON.parse(String(r.json))
                const alternates = change(data) || []
                ;[[id,data]].concat(alternates).forEach(row => {
                    const built = event.custom(row[1])
                    if (!built || built.json === null) throw new Error('serializer rejected ' + row[0])
                    staged.push(built)
                    built.id(row[0])
                })
                event.remove({id: id})
            } catch (error) {
                staged.forEach(built => { built.removed = true })
                console.warn('[family-splits] kept ' + id + ': ' + error)
            }
        })
    }
    function matches(slot, selectors) {
        if (Array.isArray(slot)) return slot.some(entry => matches(entry,selectors))
        return slot && !slot.type && !slot.nbt && (selectors.indexOf(slot.item) >= 0 || selectors.indexOf(slot.tag) >= 0)
    }
    function plus(original, items) {
        return [].concat(original).concat(items.filter(item => !matches(original,[item.replace(/^#/,'')]))
            .map(item => item.charAt(0) === '#' ? {tag: item.slice(1)} : {item: item}))
    }
    function uniqueSlot(slots, selectors, description) {
        if (!slots || typeof slots !== 'object') throw new Error('missing recipe slots for ' + description)
        const keys = Object.keys(slots).filter(key => matches(slots[key],selectors))
        if (keys.length !== 1) throw new Error('missing or ambiguous geology payment for ' + description)
        return keys[0]
    }
    const tin = geo + 'ore_chunk_tin_quartz'
    // Keep the old 160 mB raw-silver payment within the crafting grid: 90 +
    // 7 x 10. The raw melt returns at most 120 mB, not a stock multiplier.
    event.shapeless('occultism:raw_silver', ['#forge:ingots/silver'].concat(Array(7).fill(nugget.silver)))
        .id('kubejs:geology/raw_silver_assay')
    adapt('occultism:ritual/summon_foliot_crusher', d => {
        if (!Array.isArray(d.ingredients)) throw new Error('missing Foliot ritual ingredients')
        const metals = ['iron','gold','copper']
        const slots = metals.map(metal => uniqueSlot(d.ingredients,['forge:raw_materials/' + metal,'minecraft:raw_' + metal],'Foliot ' + metal))
        if (new Set(slots).size !== metals.length) throw new Error('different Foliot payments share a slot')
        d.ingredients[slots[0]] = plus(d.ingredients[slots[0]], [tin])
        d.ingredients[slots[2]] = plus(d.ingredients[slots[2]], [geo + 'ore_chunk_copper_bloom'])
        // A separate four-nugget branch changes one gold bowl, not any other
        // co-located option in the original raw-gold bill.
        const alternate = JSON.parse(JSON.stringify(d))
        alternate.ingredients.splice(Number(slots[1]), 1, {item:nugget.gold}, {item:nugget.gold}, {item:nugget.gold}, {item:nugget.gold})
        return [['kubejs:geology/foliot_crusher_nuggets',alternate]]
    })
    function adaptKey(id, selectors, items) {
        adapt(id, d => {
            const key = uniqueSlot(d.key, selectors, id)
            d.key[key] = plus(d.key[key], items)
        })
    }
    adaptKey('goety:empty_focus_craft2', ['forge:raw_materials/iron', 'minecraft:raw_iron'], [tin])
    adapt('twilightforest:material/raw_ironwood', d => {
        if (!Array.isArray(d.ingredients)) throw new Error('missing raw ironwood ingredients')
        const slot = uniqueSlot(d.ingredients, ['minecraft:raw_iron','forge:raw_materials/iron'], 'raw ironwood')
        d.ingredients[slot] = plus(d.ingredients[slot], [tin])
    })
    adaptKey('prettypipes:tag_filter_modifier', ['minecraft:iron_ore','forge:ores/iron'], ['#kubejs:geology_payment/tin_quartz'])
    adaptKey('twilightforest:carminite_reactor', ['minecraft:redstone_ore','forge:ores/redstone'], ['#kubejs:geology_payment/black_shale'])
    adaptKey('rats:upgrades/idol_upgrade', ['minecraft:raw_gold_block','forge:storage_blocks/raw_gold'], ['minecraft:gold_block'])
})
