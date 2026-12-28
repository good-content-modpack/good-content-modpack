// priority: -100011
// Last pass, after brass exceptions, recycling and queued machine recipes.
// Replace loose stock only. Machine IDs, tool NBT and plate identities stay native.
ServerEvents.tags('item', event => {
    event.add('forge:storage_blocks', 'kubejs:bronze_block')
    if (!Platform.isLoaded('fission_reactors')) return
    event.remove('forge:nuggets/uranium', 'alexscaves:uranium_shard')
    event.remove('forge:storage_blocks/uranium', 'alexscaves:block_of_uranium')
    event.remove('forge:nuggets/thorium', 'kubejs:thorium_nugget')
})
ServerEvents.tags('block', event => {
    event.add('forge:storage_blocks', 'kubejs:bronze_block')
    event.add('minecraft:mineable/pickaxe', 'kubejs:bronze_block')
    event.add('minecraft:needs_stone_tool', 'kubejs:bronze_block')
    if (Platform.isLoaded('fission_reactors')) event.remove('forge:storage_blocks/uranium', 'alexscaves:block_of_uranium')
})
ServerEvents.recipes(event => {
    const nuclear = Platform.isLoaded('fission_reactors')
    const mapping = {
        'minecraft:iron_ingot':'kubejs:bronze_ingot', 'iron_ingot':'kubejs:bronze_ingot',
        'minecraft:iron_nugget':'kubejs:bronze_nugget', 'iron_nugget':'kubejs:bronze_nugget',
        'minecraft:iron_block':'kubejs:bronze_block', 'iron_block':'kubejs:bronze_block',
        'forge:ingots/iron':'forge:ingots/bronze', 'forge:nuggets/iron':'forge:nuggets/bronze',
        'forge:storage_blocks/iron':'forge:storage_blocks/bronze'
    }
    if (nuclear) Object.assign(mapping, {
        'alexscaves:uranium':'fission_reactors:uranium_ingot',
        'alexscaves:uranium_shard':'fission_reactors:uranium_nugget',
        'alexscaves:block_of_uranium':'fission_reactors:uranium_block',
        'tconstruct:molten_uranium':'fission_reactors:molten_uranium',
        'ore_deposits:molten_thorium':'fission_reactors:molten_thorium'
    })
    function visit(node) {
        if (!node || typeof node !== 'object') return false
        let changed = false
        Object.keys(node).forEach(key => {
            if (key === 'nbt' || key === 'conditions' || key === 'forge:conditions' || key === 'type') return
            const value = node[key]
            if (typeof value === 'string' && typeof mapping[value] === 'string') {
                node[key] = mapping[value]
                changed = true
            } else if (visit(value)) changed = true
        })
        return changed
    }
    function applyLeaf(d, id, bronzeMelt, uraniumMelt) {
        if (d.type === 'forge:conditional') {
            if (!Array.isArray(d.recipes) || !d.recipes.length) throw new Error('empty Forge conditional')
            let changed = false
            d.recipes.forEach(branch => {
                if (!branch || !branch.recipe || !Array.isArray(branch.conditions)) throw new Error('invalid Forge branch')
                if (applyLeaf(branch.recipe, id, bronzeMelt, uraniumMelt)) changed = true
            })
            return changed
        }
        let changed = visit(d)
        // Alex's recipes originally use raw uranium as finished solid stock.
        // Do not retag an ingot as raw ore: that would enable ore multiplication.
        if (nuclear && id.startsWith('alexscaves:') && d.key) Object.keys(d.key).forEach(k => {
            if (d.key[k] && d.key[k].tag === 'forge:raw_materials/uranium') {
                d.key[k] = {item:'fission_reactors:uranium_ingot'}
                changed = true
            }
        })
        if (bronzeMelt || uraniumMelt) {
            if (d.type !== 'tconstruct:melting' || !d.result || !Number.isInteger(d.result.amount) || d.result.amount <= 0 ||
                !Number.isFinite(d.temperature)) throw new Error('unexpected melt result or temperature')
            d.temperature = bronzeMelt ? 800 : Math.max(950,d.temperature)
            if (uraniumMelt) {
                delete d.result.tag
                d.result.fluid = 'fission_reactors:molten_uranium'
            }
            changed = true
        }
        return changed
    }
    const edits = new Map()
    const candidate = /iron_(ingot|nugget|block)"|forge:(ingots|nuggets|storage_blocks)\/iron"|alexscaves:(block_of_)?uranium(_shard)?"|molten_(uranium|thorium)"|forge:raw_materials\/uranium"/
    function inspect(r, queued) {
        if (r.removed) return
        const id = String(r.getId())
        // The new Forge tags activate Tinkers' native stock and material recipes.
        // Don't also turn the old iron stock recipes into duplicates.
        if (/^tconstruct:(smeltery\/(casting|melting)\/metal\/iron\/(block|ingot|nugget)(_(gold|sand)_cast)?|tools\/materials\/iron\/(block|ingot|nugget))$/.test(id)) {
            r.removed = true
            return
        }
        const bronzeMelt = /^tconstruct:smeltery\/melting\/metal\/bronze\/(ingot|block|nugget)$/.test(id)
        const uraniumMelt = nuclear && /^tconstruct:smeltery\/melting\/metal\/uranium\/(ingot|block|nugget|dust)$/.test(id)
        if (!queued && !bronzeMelt && !uraniumMelt && !candidate.test(String(r.json))) return
        r.serialize()
        const serialized = String(r.json)
        if (!bronzeMelt && !uraniumMelt && !candidate.test(serialized)) return
        try {
            const d = JSON.parse(serialized)
            if (d.type === 'unknown') d.type = String(r.getType())
            if (applyLeaf(d, id, bronzeMelt, uraniumMelt)) edits.set(id, {recipe:r, data:d})
        } catch (error) {
            console.warn('[stock-identity] kept ' + id + ': ' + error)
        }
    }
    event.forEachRecipe({}, r => inspect(r, false))
    if (event.addedRecipes) event.addedRecipes.forEach(r => inspect(r, true))
    edits.forEach((edit,id) => {
        event.custom(edit.data).id(id)
        edit.recipe.removed = true
    })
})
