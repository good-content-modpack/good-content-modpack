// priority: -100009
// Choose brass exceptions before stock_identity replaces ordinary iron solids.
// Equipment IDs, NBT, and Create's sheet stay native.
ServerEvents.recipes(event => {
    const brassTier = /^(adpother:iron_(filter_frame|respirator|vacuum_bag|vacuum_tube)|dawnoftimebuilder:(cast_iron_tea(cup|pot)_(decorated|gray|green)|iron_(column|fancy_lantern|portcullis))|quark:(automation\/crafting\/iron_(button|rod)|building\/crafting\/(rusty_)?iron_plate)|sophisticatedbackpacks:iron_backpack(_from_copper)?|sophisticatedstorage:((basic|copper)_to_iron_tier_.*|(double_|limited_)?iron_(barrel|chest|shulker_box|tank).*))$/
    const relic = /^(aether:iron_(ring|pendant|gloves)|armoroftheages:iron_plate_armor_(head|chest|legs|feet)|fallout_wastelands_:tire_ironcraft(_2)?|kubejs:metal_stock\/melt\/aether\/iron_(ring|pendant))$/
    const retired = /^(createdeco:.*iron_|epicfight:(melting\/)?iron_(dagger|greatsword|longsword|tachi)$|framedblocks:(framing_saw\/)?framed_iron_|quark:building\/crafting\/iron_ladder$|fallout_wastelands_:steelcompositecraft$|kubejs:metal_stock\/melt\/fallout_wastelands_\/steel_composite$)/
    const obsolete = /^tconstruct:(smeltery\/casting\/metal\/steel\/|tools\/materials\/(steel\/|casting\/(iron|steel)$|melting\/(iron|steel)$)|smeltery\/melting\/metal\/iron\/(ore_.*|raw|raw_block)$)/
    const brass = {
        'forge:ingots/iron':'forge:ingots/brass', 'forge:nuggets/iron':'forge:nuggets/brass',
        'forge:storage_blocks/iron':'forge:storage_blocks/brass',
        'minecraft:iron_ingot':'create:brass_ingot', 'minecraft:iron_nugget':'create:brass_nugget',
        'minecraft:iron_block':'create:brass_block'
    }
    const steel = {
        'forge:ingots/steel':'forge:ingots/bronze', 'forge:nuggets/steel':'forge:nuggets/bronze',
        'forge:storage_blocks/steel':'forge:storage_blocks/bronze',
        'fallout_wastelands_:steelnugget':'kubejs:bronze_nugget',
        'fallout_wastelands_:steel_ingot':'kubejs:bronze_ingot', 'tconstruct:steel_ingot':'kubejs:bronze_ingot'
    }
    const fluids = {
        'forge:molten_iron':'forge:molten_bronze', 'forge:molten_steel':'forge:molten_bronze',
        'tconstruct:molten_iron':'tconstruct:molten_bronze', 'tconstruct:molten_steel':'tconstruct:molten_bronze'
    }
    // Only rewrite ingredient leaves, not output IDs, NBT, predicates or conditions.
    function swap(node, rules) {
        if (!node || typeof node !== 'object') return false
        let changed = false
        Object.keys(node).forEach(key => {
            if (key === 'nbt' || key === 'conditions' || key === 'forge:conditions') return
            const v = node[key]
            const lookup = rules === brass && key === 'item' && typeof v === 'string' && /^[a-z0-9_./-]+$/.test(v)
                ? 'minecraft:' + v : v
            if ((key === 'tag' || key === 'item' || key === 'fluid') && typeof lookup === 'string' && typeof rules[lookup] === 'string') {
                node[key] = rules[lookup]
                changed = true
            } else if (swap(v, rules)) changed = true
        })
        return changed
    }
    // Keep the standalone reactor's IDs and cooling rules. In the pack the iron
    // sheet is bronze, and lead/aluminum are cast as exact Fallout items.
    const nuclear = /^fission_reactors:(fabrication\/((fission_reactor|heat_exchanger|turbine)_casing|steel_turbine_rotor_blade|lead_steel_reflector|californium_source|(lead|aluminum)_fission_(heat_sink|coolant_heater))|mixing\/(thermoconducting_alloy|enderium_blend|lead_nak|aluminum_nak)|compacting\/radiation_lining)$/
    function update(id, d) {
        if (!d || typeof d !== 'object') throw new Error('invalid recipe leaf')
        if (d.type === 'forge:conditional') {
            if (!Array.isArray(d.recipes) || !d.recipes.length) throw new Error('missing conditional branches')
            var branchesChanged = false
            d.recipes.forEach(branch => {
                if (!branch || !Array.isArray(branch.conditions)) throw new Error('invalid conditional branch')
                if (update(id, branch.recipe)) branchesChanged = true
            })
            return branchesChanged
        }
        if (nuclear.test(id)) {
            // Rhino redeclares captured block-scoped constants on the next recipe.
            var stockInputs = d.key || d.ingredients
            if (!stockInputs || typeof stockInputs !== 'object' || !Object.keys(stockInputs).length) {
                throw new Error('missing nuclear ingredients')
            }
            var changed = swap(stockInputs, steel)
            var replaceFallout = function (node) {
                if (Array.isArray(node)) { node.forEach(replaceFallout); return }
                if (!node || typeof node !== 'object') throw new Error('invalid nuclear ingredient')
                var tag = node.tag
                if (tag === 'forge:ingots/lead' || tag === 'forge:ingots/aluminum') {
                    if (node.type !== undefined || node.nbt !== undefined || node.item !== undefined)
                        throw new Error('unexpected typed nuclear ingredient')
                    node.item = 'fallout_wastelands_:' + tag.split('/')[1] + '_ingot'
                    delete node.tag
                    changed = true
                }
                ;['ingredient', 'ingredients', 'children', 'base', 'subtracted'].forEach(function (key) {
                    if (Object.prototype.hasOwnProperty.call(node, key)) replaceFallout(node[key])
                })
            }
            Object.keys(stockInputs).forEach(key => replaceFallout(stockInputs[key]))
            return changed
        }
        if (brassTier.test(id) || id.startsWith('fallout_wastelands_:')) {
            var inputs = brassTier.test(id) ? brass : steel
            var inputsChanged = false
            ;['key','ingredients','ingredient','input'].forEach(key => { if (swap(d[key], inputs)) inputsChanged = true })
            return inputsChanged
        }
        if (id === 'malum:malum/spirit_crucible/repair/common/steel') return swap(d.repairMaterial, steel)
        if (id === 'tconstruct:smeltery/melting/metal/iron/bucket') {
            // Both recipes yield the same bucket. Never recover bronze from copper.
            return swap(d.result, {'forge:molten_iron':'forge:molten_copper','tconstruct:molten_iron':'tconstruct:molten_copper'})
        }
        if (id.startsWith('kubejs:sifting/migrated_create_splashing_gravel')) {
            d.results = d.results.filter(result => result.item !== 'minecraft:iron_nugget')
            return true
        }
        if (id.startsWith('tconstruct:tools/materials/iron/') && d.material === 'tconstruct:iron') {
            d.material = 'tconstruct:bronze'
            return true
        }
        // Do not let ore bonuses supply finished alloy. Preserve the main metal.
        if (/^(malum:tconstruct\/smeltery\/melting\/iron_node|kubejs:metal_stock\/melt\/(create\/crushed_raw_iron|quark\/raw_iron_bricks|.+\/_?[^/]*iron_ore))$/.test(id)) {
            return swap(d.result, {'tconstruct:molten_iron':'tconstruct:molten_tin','forge:molten_iron':'forge:molten_tin'})
        }
        if (d.byproducts && d.type === 'tconstruct:ore_melting') {
            var kept = d.byproducts.filter(b => !fluids[b.fluid || b.tag])
            if (kept.length !== d.byproducts.length) {
                if (kept.length) d.byproducts = kept
                else delete d.byproducts
                return true
            }
        }
        return swap(d, fluids)
    }
    const pending = new Map()
    function select(r) {
        if (r.removed) return
        const id = String(r.getId())
        if (retired.test(id) || relic.test(id) || obsolete.test(id)) {
            r.removed = true
            return
        }
        if (nuclear.test(id) || brassTier.test(id) || /^(kubejs:sifting\/migrated_create_splashing_gravel|malum:malum\/spirit_crucible\/repair\/common\/steel$|fallout_wastelands_:|tconstruct:(tools\/|melting\/|smeltery\/)|kubejs:metal_stock\/melt\/|epicfight:melting\/|tinkers_things:hematite\/alloy$|malum:tconstruct\/)/.test(id)) pending.set(id, r)
    }
    event.forEachRecipe({}, select)
    if (event.addedRecipes) event.addedRecipes.forEach(select)
    pending.forEach((r,id) => {
        try {
            r.serialize()
            var d = JSON.parse(String(r.json))
            if (d.type === 'unknown') d.type = String(r.getType())
            if (!update(id,d)) return
            var staged = event.custom(d)
            if (!staged || staged.json === null) throw new Error('serializer rejected the recipe')
            staged.id(id)
            r.removed = true
        } catch (error) {
            console.warn('[bronze-workshop] kept ' + id + ': ' + error)
        }
    })
    // An 800 C heater can cast copper but cannot melt tin nuggets. The string
    // handle distinguishes this first lava bucket from TCon's three copper cans.
    event.shaped('minecraft:bucket', [' S ', 'C C', ' C '], {
        S: 'minecraft:string', C: '#forge:ingots/copper'
    }).id('kubejs:hand_workshop/copper_bucket')
})
