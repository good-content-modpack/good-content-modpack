// priority: -100006
// After assembly_lines and metal_stock: the live blanks, deployments and melts
// are separate recipes. Only the listed IDs and loose input metals are in scope.
ServerEvents.recipes(event => {
    const path = 'kubejs/config/brass_inputs.json'
    const policy = JSON.parse(String(JsonIO.readString(path)))
    const declared = new Set(), inputs = new Set(['iron','gold','copper','ae2:metal_ingots'])
    if (!policy || !Array.isArray(policy.groups) || !policy.groups.length) throw new Error(path + ': missing groups')
    policy.groups.forEach((group,index) => {
        if (!group || !Array.isArray(group.inputs) || !group.inputs.length || group.inputs.some(input => !inputs.has(input)) ||
            new Set(group.inputs).size !== group.inputs.length || !Array.isArray(group.recipes) || !group.recipes.length) {
            throw new Error(path + ': malformed group ' + index)
        }
        group.recipes.forEach(id => {
            if (typeof id !== 'string' || !/^[a-z0-9_.-]+:[a-z0-9_./-]+$/.test(id) || declared.has(id)) {
                throw new Error(path + ': invalid or duplicate target in group ' + index + ': ' + id)
            }
            declared.add(id)
        })
    })
    const queued = new Map(), plans = new Map(), links = []
    // The pinned KubeJS exact-ID filter sees original recipes only. Prefer the
    // last live replacement, including those produced by earlier scripts.
    if (event.addedRecipes) event.addedRecipes.forEach(r => {
        if (r.removed) return
        const id = String(r.getId())
        if (!queued.has(id)) queued.set(id,[])
        queued.get(id).push(r)
    })

    function edit(id, change) {
        const rows = []
        event.forEachRecipe({id: id}, r => { if (!r.removed) rows.push(r) })
        ;(queued.get(id) || []).forEach(r => { if (!rows.includes(r)) rows.push(r) })
        if (!rows.length) return
        const recipe = rows[rows.length-1], extra = []
        try {
            recipe.serialize()
            const data = JSON.parse(String(recipe.json))
            if (data.type === 'unknown') data.type = String(recipe.getType())
            if (!change(data,(variant,body) => extra.push([variant,body]))) throw new Error('input no longer matches')
            plans.set(id,{rows:rows,results:[[id,data]].concat(extra)})
        } catch (error) {
            plans.set(id,null)
            console.warn('[brass] kept ' + id + ': ' + error)
        }
    }

    function bind(recovery, paymentGroups) { links.push({recovery:recovery,groups:paymentGroups}) }
    function install(ids) {
        const staged = [], distinct = new Set()
        try {
            ids.forEach(id => plans.get(id).results.forEach(row => {
                if (distinct.has(row[0])) throw new Error('duplicate brass route ' + row[0])
                distinct.add(row[0])
                const recipe = event.custom(row[1])
                if (!recipe || recipe.json === null) throw new Error('serializer rejected ' + row[0])
                staged.push(recipe)
                recipe.id(row[0])
            }))
            ids.forEach(id => plans.get(id).rows.forEach(recipe => { recipe.removed = true }))
        } catch (error) {
            staged.forEach(recipe => { recipe.removed = true })
            console.warn('[brass] kept linked sources ' + ids.join(', ') + ': ' + error)
        }
    }

    // Keep output stacks, NBT, predicates, tool parts, settings and counts intact.
    // An ingredient may be nested in a counted stack, a ritual or a deployment.
    function replaceInputs(data, replacements) {
        let changed = false
        function visit(value) {
            if (Array.isArray(value)) {
                value.forEach(visit)
            } else if (value && typeof value === 'object') {
                if (typeof value.tag === 'string' && replacements.has('#' + value.tag)) {
                    value.tag = 'forge:ingots/brass'
                    changed = true
                } else if (typeof value.item === 'string' && replacements.has(value.item)) {
                    value.item = 'create:brass_ingot'
                    changed = true
                }
                Object.keys(value).forEach(k => {
                    if (k !== 'nbt' && k !== 'conditions') visit(value[k])
                })
            }
        }
        Object.keys(data).forEach(k => {
            if (/^(key|ingredients?|inputs?\d*|pedestalItems|extra_items|activation_item|repairMaterial|additives)$/.test(k)) visit(data[k])
        })
        if (data.sequence) data.sequence.forEach(step => {
            if (step.type === 'create:deploying') visit(step.ingredients[1])
        })
        return changed
    }

    // Once the metal no longer selects the product, use orientation instead.
    // Preserve the vanilla clock and piston layouts, including Skyroot pistons.
    function distinguish(id, data) {
        if (id.startsWith('ae2:network/cells/fluid_') || id === 'supplementaries:turn_table' ||
                id === 'oc2r:network_tunnel_module') {
            data.pattern.reverse()
        } else if (id === 'supplementaries:altimeter') {
            const rim = data.pattern[0].charAt(1)
            data.pattern = [rim + ' ' + rim, ' ' + data.pattern[1].charAt(1) + ' ', rim + ' ' + rim]
        } else if (id === 'malum:cornered_weave' || id === 'malum:dreaded_weave') {
            data.type = 'minecraft:crafting_shaped'
            data.pattern = id === 'malum:cornered_weave' ? ['SB'] : ['S', 'B']
            data.key = {S: {item: 'malum:esoteric_spool'}, B: {item: 'create:brass_ingot'}}
            delete data.ingredients
        } else if (id === 'bloodmagic:soulforge/input_routing_node') {
            // Soul Forge order is not a selector. The output node still pays dust.
            data.input2 = {item: 'minecraft:redstone_torch'}
        }
    }

    policy.groups.forEach(group => {
        const replacements = new Set()
        group.inputs.forEach(input => {
            const metal = String(input)
            if (metal === 'ae2:metal_ingots') {
                replacements.add('#ae2:metal_ingots')
            } else {
                replacements.add('#forge:ingots/' + metal)
                replacements.add('minecraft:' + metal + '_ingot')
                replacements.add(metal + '_ingot')
            }
        })
        group.recipes.forEach(name => {
            const id = String(name)
            function convert(data) {
                if (data.type === 'forge:conditional') {
                    return Array.isArray(data.recipes) && data.recipes.length > 0 && data.recipes.every(branch =>
                        branch && Array.isArray(branch.conditions) && convert(branch.recipe))
                }
                if (!replaceInputs(data, replacements)) return false
                distinguish(id, data)
                return true
            }
            edit(id, convert)
        })
    })

    // Both alternate shield layouts must pay for the recoverable brass, too.
    ;['skyroot', 'wood'].forEach(wood => edit('aether:' + wood + '_zanite_vanilla_shield', data => {
        data.key.B = {item: 'create:brass_ingot'}
        data.pattern[2] = 'B' + data.pattern[2].slice(1)
        return true
    }))

    // Follow the pack's brass stock heat. Retain native damage scaling, melt
    // times and all unrelated fluid returns (including glass and amethyst).
    const melting = 'tconstruct:smeltery/melting/'
    function brassMelt(data) {
        let changed = false
        ;[data.result].concat(data.byproducts || []).forEach(fluid => {
            if (/^forge:molten_(iron|gold|copper)$/.test(fluid.tag)) {
                fluid.tag = 'forge:molten_brass'
                changed = true
            }
        })
        if (changed) data.temperature = Math.max(950, data.temperature)
        return changed
    }
    const directMelts = {
        'metal/iron/cauldron': ['minecraft:cauldron'], 'metal/iron/crossbow': ['minecraft:crossbow'],
        'metal/iron/tripwire': ['minecraft:tripwire_hook','aether:skyroot_tripwire_hook'],
        'metal/gold/clock': ['minecraft:clock'], 'metal/gold/powered_rail': ['minecraft:powered_rail'],
        'amethyst/spyglass': ['minecraft:spyglass'],
        'metal/cobalt/scorched_duct': ['tconstruct:smeltery/scorched/duct','tconstruct:smeltery/scorched/duct_retextured'],
        'metal/cobalt/seared_duct': ['tconstruct:smeltery/seared/duct','tconstruct:smeltery/seared/duct_retextured'],
        'scorched/lantern': ['tconstruct:smeltery/scorched/lantern'], 'seared/lantern': ['tconstruct:smeltery/seared/lantern'],
        'seared/seared_casting_tank': ['tconstruct:smeltery/seared/seared_casting_tank']
    }
    Object.keys(directMelts).forEach(key => {
        const id = melting + key
        edit(id,brassMelt)
        bind(id,[directMelts[key]])
    })

    // Shared melts also accept untouched items such as furnaces, bars and
    // stonecutters. Split those entries rather than changing an entire tag.
    function split(path, items, payments) {
        const id = melting + 'metal/' + path
        edit(id, (data,add) => {
            const part = JSON.parse(JSON.stringify(data))
            if (!brassMelt(part)) return false
            const selected = items.map(item => ({item: item}))
            part.ingredient = selected.length === 1 ? selected[0] : selected
            if (path === 'iron/nugget_3') {
                // Nether batch: 6 ingots (540 mB) for 32 rails. 32 * 16 = 512 mB.
                part.result.amount = 16
            }
            if (Array.isArray(data.ingredient)) {
                var rest = data.ingredient.filter(entry => items.indexOf(entry.item) === -1)
                if (!rest.length || data.ingredient.length - rest.length !== items.length) return false
                data.ingredient = rest.length === 1 ? rest[0] : rest
            } else {
                // The shield shares a tag with iron tools, not a literal item array.
                data.ingredient = {type: 'forge:difference', base: data.ingredient, subtracted: part.ingredient}
            }
            add('kubejs:brass/recovery/' + path,part)
            return true
        })
        bind(id,payments)
    }
    split('iron/ingot_1', ['minecraft:activator_rail', 'minecraft:detector_rail', 'minecraft:piston', 'minecraft:sticky_piston'],
        [['minecraft:activator_rail'],['minecraft:detector_rail'],['minecraft:piston','aether:skyroot_piston']])
    split('iron/ingot_2', ['minecraft:smithing_table'], [['minecraft:smithing_table','aether:skyroot_smithing_table']])
    split('iron/ingot_5', ['minecraft:hopper', 'minecraft:minecart'], [['minecraft:hopper','quark:tweaks/crafting/utility/misc/easy_hopper'],['minecraft:minecart']])
    split('iron/nugget_3', ['minecraft:rail'], [['minecraft:rail','kubejs:fonts/nether/rail_batch']])
    split('iron/shovel', ['minecraft:shield'], [['minecraft:shield','aether:skyroot_iron_vanilla_shield',
        'aether:skyroot_zanite_vanilla_shield','aether:wood_zanite_vanilla_shield']])
    split('copper/smeltery_io', ['tconstruct:seared_chute'], [['tconstruct:smeltery/seared/chute','tconstruct:smeltery/seared/chute_retextured']])
    // Brush is the sole member in the pinned pack. Do not redirect future tools.
    edit(melting + 'metal/copper/shovel', data => {
        data.ingredient = {item: 'minecraft:brush'}
        return brassMelt(data)
    })
    edit('tconstruct:smeltery/casting/metal/gold/clock', data => {
        data.fluid.tag = 'forge:molten_brass'
        return true
    })
    edit('tconstruct:tables/recycling/crossbow', data => {
        data.results['tconstruct:ingot'].tag = 'forge:ingots/brass'
        return true
    })
    bind(melting + 'metal/copper/shovel', [['minecraft:brush']])
    bind('tconstruct:smeltery/casting/metal/gold/clock', [['minecraft:clock']])
    bind('tconstruct:tables/recycling/crossbow', [['minecraft:crossbow']])

    // A missing optional recipe does not invalidate a paid alternative. A live
    // mismatched recipe does: no linked acquisition/recovery can be published
    // independently or turn an old input bill into brass.
    const components = []
    links.forEach(link => {
        if (!plans.has(link.recovery)) return
        const keys = new Set([link.recovery])
        link.groups.forEach(group => group.forEach(id => keys.add(id)))
        const matches = components.filter(component => Array.from(keys).some(key => component.keys.has(key)))
        const component = {keys:keys,links:[link]}
        matches.forEach(previous => {
            previous.keys.forEach(key => component.keys.add(key))
            component.links = component.links.concat(previous.links)
            components.splice(components.indexOf(previous),1)
        })
        components.push(component)
    })
    const linked = new Set()
    components.forEach(component => {
        component.keys.forEach(key => linked.add(key))
        const unsafe = component.links.some(link => !plans.get(link.recovery) || link.groups.some(ids =>
            !ids.some(id => plans.get(id)) || ids.some(id => plans.has(id) && !plans.get(id))))
        if (unsafe) {
            console.warn('[brass] kept acquisition/recovery group with unproven payment: ' + component.links.map(link => link.recovery).join(', '))
            return
        }
        install(Array.from(component.keys).filter(key => plans.get(key)))
    })
    plans.forEach((plan,id) => { if (plan && !linked.has(id)) install([id]) })
})
