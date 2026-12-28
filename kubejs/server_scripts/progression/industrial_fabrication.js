// priority: -100013
// Use final stock identities and fitted bills, including replacements queued by earlier scripts.
// Only first manufacture changes station. Keep installation, conversion and repair recipes intact.
ServerEvents.recipes(event => {
    const root = 'kubejs:industry/'
    const item = id => ({item: id})
    const targets = new Map()
    function select(prefix, names, action) {
        names.split(' ').forEach(name => targets.set(prefix + name, action))
    }
    const symbolsForGrid = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    const idPattern = /^[a-z0-9_.-]+:[a-z0-9_./-]+$/
    function exactId(value) { return typeof value === 'string' && idPattern.test(value) }
    function ingredient(value) {
        if (Array.isArray(value)) return value.length > 0 && value.every(ingredient)
        return value && typeof value === 'object' &&
            (value.type === undefined ? exactId(value.item) !== exactId(value.tag) : exactId(value.type))
    }
    function grid(ingredients, result) {
        // Three columns and one unique symbol per slot: 26 slots fit the
        // supported Create 9x9 dimensions without aliasing paid inputs.
        if (!Array.isArray(ingredients) || !ingredients.length || ingredients.length > symbolsForGrid.length ||
            !ingredients.every(ingredient) || !result || !exactId(result.item)) throw new Error('Invalid mechanical bill')
        const key = {}, pattern = []
        ingredients.forEach((ingredient, i) => {
            const symbol = symbolsForGrid[i]
            key[symbol] = ingredient
            const row = Math.floor(i / 3)
            pattern[row] = (pattern[row] || '') + symbol
        })
        const last = pattern.length - 1
        while (pattern[last].length < pattern[0].length) pattern[last] += ' '
        return {type: 'create:mechanical_crafting', acceptMirrored: false, pattern: pattern, key: key, result: result}
    }
    function shape(d, limit, requiredWidth) {
        if (!Array.isArray(d.pattern) || !d.pattern.length || d.pattern.length > limit || !d.key ||
            typeof d.key !== 'object' || Array.isArray(d.key) || typeof d.pattern[0] !== 'string') throw new Error('Invalid shaped bill')
        const width = d.pattern[0].length
        if (width === 0 || width > limit || (requiredWidth && width !== requiredWidth) ||
            d.pattern.some(row => typeof row !== 'string' || row.length !== width)) throw new Error('Invalid shaped bill dimensions')
        const symbols = d.pattern.join('').split('')
        const paid = symbols.filter(c => c !== ' ')
        if (!paid.length || new Set(paid).size !== Object.keys(d.key).length || paid.some(c =>
            !Object.prototype.hasOwnProperty.call(d.key, c) || !ingredient(d.key[c]))) throw new Error('Invalid shaped bill keys')
        return symbols
    }
    function inputs(d) {
        if (Array.isArray(d.ingredients)) return d.ingredients.slice()
        return shape(d, 9).filter(c => c !== ' ').map(c => d.key[c])
    }
    function mechanical(d) {
        if (d.function || d.parts) throw new Error('Cannot discard settings for ' + d.result.item)
        if (!d.pattern) return grid(inputs(d), d.result)
        shape(d, 9)
        return {type: 'create:mechanical_crafting', acceptMirrored: false, pattern: d.pattern, key: d.key, result: d.result}
    }
    function compact(d) {
        return {type: 'create:compacting', ingredients: inputs(d), results: [d.result]}
    }
    function generation(d) {
        if (!d.function) return mechanical(d)
        return {type: 'machine_parts:powergrid_mechanical_variant', acceptMirrored: false,
            pattern: d.pattern, key: d.key, result: d.result, function: d.function, parts: d.parts}
    }
    // MechanicalPartVariantRecipe requires three columns and a bound part in the last row.
    // Reposition the paid parts rather than adding filler. Keep nested bindings (e.g. prior engine).
    function fitted(d) {
        if (!d.function) return mechanical(d)
        const symbols = shape(d, 3, 3)
        if (!Array.isArray(d.parts) || !d.parts.length) throw new Error('Missing fitted part bindings')
        const slotsSeen = new Set(), rolesSeen = new Set()
        const parts = d.parts.map(p => {
            if (!p || typeof p.role !== 'string' || !/^[a-z0-9_]+$/.test(p.role) || !Number.isInteger(p.slot) ||
                p.slot < 0 || p.slot >= symbols.length || symbols[p.slot] === ' ' || slotsSeen.has(p.slot) || rolesSeen.has(p.role)) {
                throw new Error('Invalid or duplicate fitted part binding')
            }
            slotsSeen.add(p.slot); rolesSeen.add(p.role)
            return {role: p.role, slot: p.slot}
        })
        const last = parts[0]
        const partKey = symbols[last.slot]
        symbols[last.slot] = ' '
        while (symbols.length < 9) symbols.push(' ')
        // Empty outside rows/columns are trimmed by Create. Spread the original cost over the grid.
        const occupied = []
        symbols.forEach((c, i) => { if (c !== ' ') occupied.push(i) })
        const layout = '            '.split('')
        const slots = [0, 2, 4, 6, 8, 1, 3, 5, 7]
        occupied.forEach((old, i) => { layout[slots[i]] = symbols[old] })
        parts.forEach(p => { p.slot = p === last ? 10 : slots[occupied.indexOf(p.slot)] })
        layout[10] = partKey
        return {type: 'machine_parts:mechanical_part_variant', acceptMirrored: false,
            pattern: layout.join('').match(/.../g), key: d.key, result: d.result, function: d.function, parts: parts}
    }
    function pneumatic(add, id, ingredients, result) {
        add(root + 'pressure/' + id.replace(':', '/'), {type: 'pneumaticcraft:pressure_chamber', pressure: 2,
            inputs: ingredients, results: [result]})
    }
    function reactor(d, id, add) {
        if (d.type !== 'minecraft:crafting_shaped') return
        const parts = inputs(d)
        if (parts.length !== 2) return mechanical(d)
        if (parts[0].item !== undefined && ['create:fluid_valve', 'create:brass_funnel'].includes(parts[1].item)) {
            pneumatic(add, id, parts, d.result)
            return {type: 'create:deploying', ingredients: parts, results: [d.result]}
        }
        throw new Error('Unreviewed reactor fitting: ' + id)
    }
    function flight(d, id, add) {
        const parts = inputs(d)
        if (id.endsWith('/oxygen_sealer')) pneumatic(add, id, parts, d.result)
        if (id.endsWith('/flow_meter')) return grid(parts.concat([item('kubejs:electrical_instrumentation_module')]), d.result)
        if (id.endsWith('/flight_recorder')) return grid(parts.concat([item('kubejs:electrical_control_module')]), d.result)
        return mechanical(d)
    }
    select('kubejs:thermal_pressure/', 'pressure_seal', compact)
    select('powergrid:crafting/', 'generator_clutch copper_coil resistive_coil', generation)
    select('powergrid:crafting/', 'electromagnet capacitor relay', mechanical)
    select('pneumaticcraft:', 'printed_circuit_board', mechanical)
    select('kubejs:meteor_logistics/', 'pipe_batch blank_module', compact)
    select('creatingspace:crafting/machines/', 'clamps oxygen_sealer flow_meter flight_recorder air_liquefier mechanical_electrolyzer catalyst_carrier', flight)
    select('creatingspace:crafting/misc/', 'copper_coil sturdy_propeller', mechanical)
    const grades = 'andesite copper iron brass reinforced_copper copronickel monel inconel hastelloy'
    grades.split(' ').forEach(grade => select('creatingspace:crafting/rocket_ingredients/' + grade + '_', 'rib blisk turbine_shaft', mechanical))

    select('oc2r:', 'cpu_tier_1 cpu_tier_2 cpu_tier_3 cpu_tier_4 flash_memory', mechanical)
    ;['memory_', 'hard_drive_'].forEach(name => select('oc2r:' + name, 'small medium large extra_large', mechanical))
    select('oc2r:', 'raw_silicon_wafer', compact)
    select('oc2r:', 'transistor', d => {
        d.key.C = [item('powergrid:bjt_npn'), item('powergrid:bjt_pnp')]
        return mechanical(d)
    })
    select('oc2r:', 'circuit_board', d => grid(inputs(d).map(i => i.item === 'minecraft:clay_ball' ? item('minecraft:brick') : i), d.result))

    select('create:crafting/kinetics/', 'controls', mechanical)
    select('kubejs:precision_factory/transport_root/', 'track_station', mechanical)
    select('kubejs:transport/precision_factory/trackwork/', 'level_controller', mechanical)
    select('kubejs:transport/precision_factory/rail_beetle/', 'engine_cradle module_frame', mechanical)
    select('kubejs:transport/precision_factory/rail_beetle/', 'steam_drive lifeforce_ram soul_combustor source_impeller spirit_warping_engine', fitted)
    select('kubejs:transport/electrical_control/rail_beetle/', 'flux_traction_motor', fitted)
    select('kubejs:transport/thermal_pressure/rail_beetle/', 'pneumatic_expansion_motor', fitted)
    select('vs_clockwork:crafting/', 'kinetics/brass_propeller_bearing physics/gyro kinetics/sterling_engine pneumatics/gas_engine', fitted)
    select('kubejs:transport/precision_factory/clockwork/', 'brass_propeller_bearing', mechanical)
    select('kubejs:transport/electrical_control/clockwork/', 'gyro', mechanical)
    select('createdieselgenerators:crafting/', 'engine_piston engine_piston_from_rods diesel_engine large_diesel_engine', fitted)
    function beetleUpgrade(d) {
        d.key.A = item('kubejs:brass_machine_block')
        if (d.key.S.item === 'pneumaticcraft:pressure_tube') d.key.S = item('create:fluid_pipe')
        if (d.key.S.item === 'pneumaticcraft:compressed_iron_gear') d.key.S = item('create:large_cogwheel')
        return fitted(d)
    }
    select('kubejs:transport/thermal_pressure/rail_beetle/', 'high_speed_governor_2 brake_manifold_2 adhesion_sanders_2 compound_torque_clutch_2 reinforced_drawgear_2 trestle_erector_2', beetleUpgrade)

    // Duplicate the actual counted chamber bill, not an earlier grid recipe or one slot per stack.
    function conventional(d, id, add) {
        if (d.type !== 'pneumaticcraft:pressure_chamber' || !Array.isArray(d.inputs) || !d.inputs.length ||
            !Array.isArray(d.results) || d.results.length !== 1) throw new Error('Unsupported chamber bill')
        const parts = []
        d.inputs.forEach(i => {
            // Only the reviewed stacked-item codec can be flattened. Typed NBT,
            // nested predicates and ambiguous selectors are not a cheaper bill.
            const count = i && i.count === undefined ? 1 : i && i.count
            if (!i || typeof i !== 'object' || Array.isArray(i) ||
                (i.type !== undefined && i.type !== 'pneumaticcraft:stacked_item') ||
                Object.keys(i).some(key => !['type','item','tag','count'].includes(key)) ||
                (exactId(i.item) === exactId(i.tag)) || (i.item !== undefined && !exactId(i.item)) ||
                (i.tag !== undefined && !exactId(i.tag)) || !Number.isInteger(count) ||
                count < 1 || count > symbolsForGrid.length) throw new Error('Unsupported counted chamber ingredient')
            for (let n = 0; n < count; n++) {
                if (i.item === 'kubejs:airtight_machine_block') parts.push(item('powergrid:conductive_casing'))
                else if (i.item === 'pneumaticcraft:printed_circuit_board') parts.push(item('minecraft:brick'), item('powergrid:wire'))
                else if (i.item === 'minecraft:gold_ingot') parts.push(item('ae2:printed_logic_processor'))
                else if (i.item === 'minecraft:diamond') parts.push(item('ae2:printed_engineering_processor'))
                else parts.push(i.tag ? {tag: i.tag} : item(i.item))
                if (parts.length > symbolsForGrid.length) throw new Error('Invalid mechanical bill: too many chamber slots')
            }
        })
        const output = d.results[0]
        add(root + 'mechanical/' + output.item.replace(':', '/'), grid(parts, output))
        if (id === 'kubejs:aerospace/cryogenic_tank') {
            let liner = parts.filter(i => i.item !== 'minecraft:red_wool')
            liner.push(item('pneumaticcraft:plastic'), item('minecraft:red_wool'))
            add(root + 'plastic/tank_liner', grid(liner, output))
        }
    }
    select('kubejs:electrical_control/', 'electrical_machine_block direct_root/first_stationary_generator', conventional)
    select('kubejs:transition/electrical_control/', 'electrical_control_module electrical_instrumentation_module', conventional)
    select('kubejs:transition/ae2/', 'ae_logic_package', conventional)
    select('kubejs:aerospace/', 'rocket_controls cryogenic_tank', conventional)
    select('kubejs:tech/ae2/', 'controller_meteor_core logic_processor_pressure_palette engineering_processor_meteor_palette', conventional)
    select('kubejs:electrical_control/direct_root/', 'circuit_design_station', (d, id, add) => {
        d.key.M = item('powergrid:integrated_circuit')
        add(root + 'mechanical/morered/soldering_table', grid(inputs(d).concat([item('minecraft:brick')]), d.result))
    })

    // Retain finished-cell installation and cable/block conversions. Never flatten the
    // opposed housing layouts which distinguish the two products after metal rewrites.
    // A commissioned computer may contain players' disks. Match the pack's exact factory
    // flash image (including tag types), not a partial NBT match that permits extra media.
    const acceptorId = 'kubejs:meteor_logistics/ae2_energy_acceptor'
    function factoryComputer() {
        const definition = JSON.parse(String(JsonIO.readString('kubejs/data/oc2r/recipes/computer.json')))
        function image(d) {
            if (d && d.type === 'forge:conditional') {
                if (!Array.isArray(d.recipes) || !d.recipes.length) throw new Error('Empty factory OC2R branch list')
                const images = d.recipes.map(branch => {
                    if (!branch || !Array.isArray(branch.conditions)) throw new Error('Malformed factory OC2R branch')
                    return image(branch.recipe)
                })
                if (images.some(nbt => JSON.stringify(nbt) !== JSON.stringify(images[0]))) throw new Error('Conflicting factory OC2R images')
                return images[0]
            }
            const result = d && d.result, nbt = result && result.nbt
            const slot = "translation{key='gui.oc2r.device_type.flash_memory', args=[]}"
            const group = nbt && nbt.BlockEntityTag && nbt.BlockEntityTag.items && nbt.BlockEntityTag.items[slot]
            const data = group && Array.isArray(group.Items) && group.Items.length === 1 ? group.Items[0] : null
            if (!d || !['minecraft:crafting_shaped','create:mechanical_crafting'].includes(d.type) ||
                !result || result.item !== 'oc2r:computer' || (result.count !== undefined && result.count !== 1) ||
                !data || data.Slot !== 0 || data.Count !== 1 || data.id !== 'oc2r:flash_memory_custom' || group.Size !== 1 ||
                Object.keys(data).length !== 3 || Object.keys(group).length !== 2 || Object.keys(nbt.BlockEntityTag.items).length !== 1 ||
                Object.keys(nbt.BlockEntityTag).length !== 1 || Object.keys(nbt).length !== 1) {
                throw new Error('Invalid factory OC2R flash image')
            }
            return nbt
        }
        return image(definition)
    }
    targets.set(acceptorId, d => {
        const nbt = factoryComputer()
        const bill = inputs(d)
        if (bill.filter(i => i && i.item === 'oc2r:computer').length !== 1) throw new Error('Missing exact factory computer payment')
        return grid(bill.map(i => i.item === 'oc2r:computer' ? {type: 'forge:nbt', item: 'oc2r:computer', nbt: nbt} : i), d.result)
    })
    select('kubejs:extreme_y_rewards/deepslate/', 'spatial_anchor', mechanical)
    select('ae2:materials/', 'annihilationcore formationcore', mechanical)
    select('ae2:network/blocks/', 'energy_dense_energy_cell energy_dense_energy_cell_from_blank crystal_processing_growth_accelerator pattern_providers_interface storage_drive storage_chest interfaces_interface io_port quantum_ring quantum_link spatial_io_pylon spatial_io_port', mechanical)
    select('ae2:network/parts/', 'export_bus import_bus storage_bus tunnels_me terminals terminals_crafting terminals_pattern_access terminals_pattern_encoding monitors_conversion monitors_storage', mechanical)
    select('ae2:network/', 'wireless_part wireless_access_point wireless_booster wireless_terminal wireless_crafting_terminal', mechanical)
    select('ae2:network/crafting/', 'cpu_crafting_unit cpu_crafting_accelerator cpu_crafting_monitor patterns_blank molecular_assembler', mechanical)
    select('ae2:network/cells/', 'item_cell_housing fluid_cell_housing spatial_components spatial_components_0 spatial_components_1', mechanical)
    function retire() { return {retire: true} }
    select('ae2:network/cells/', 'view_cell spatial_storage_cell_2_cubed spatial_storage_cell_16_cubed spatial_storage_cell_128_cubed', retire)
    ;['1k', '4k', '16k', '64k', '256k'].forEach(size => {
        select('ae2:network/crafting/', size + '_cpu_crafting_storage', mechanical)
        select('ae2:network/cells/', 'item_storage_components_cell_' + size + '_part', mechanical)
        select('ae2:network/cells/', 'item_storage_cell_' + size + ' fluid_storage_cell_' + size, retire)
    })

    // Primary recipes retain the exact wrapper. Parallel variants inherit the same
    // effective first-match branch, including preceding branches that emit no variant.
    function convert(d, id, transform, wrapped, add, guards, eligible) {
        if (!d || typeof d.type !== 'string') throw new Error('Missing source recipe type')
        if (d.type === 'forge:conditional') {
            if (!Array.isArray(d.recipes) || !d.recipes.length) throw new Error('Empty conditional recipe')
            let prior = guards.slice(), reachable = eligible
            ;['conditions','forge:conditions'].forEach(key => {
                if (d[key] !== undefined) {
                    if (!Array.isArray(d[key])) throw new Error('Invalid wrapper conditions')
                    prior = prior.concat(d[key])
                }
            })
            const selections = d.recipes.map(branch => {
                if (!branch || !Array.isArray(branch.conditions)) throw new Error('Invalid conditional branch')
                const next = convert(branch.recipe, id, transform, wrapped, add, prior.concat(branch.conditions), reachable)
                if (!branch.conditions.length) reachable = false
                else prior = prior.concat([{type:'forge:not',value:branch.conditions.length === 1 ? branch.conditions[0] :
                    {type:'forge:and',values:branch.conditions}}])
                return next
            })
            if (selections.every(next => next.kind === 'retire')) return {kind:'retire'}
            if (selections.some(next => next.kind === 'retire')) throw new Error('Unsupported conditional retirement mix')
            if (selections.every(next => next.kind === 'keep')) return {kind:'keep'}
            return {kind:'replace',data:Object.assign({},d,{recipes:d.recipes.map((branch,index) =>
                Object.assign({},branch,{recipe:selections[index].data || branch.recipe}))})}
        }
        function preserveConditions(next) {
            ;['conditions','forge:conditions'].forEach(key => { if (d[key]) next[key] = d[key] })
            return next
        }
        const working = JSON.parse(JSON.stringify(d))
        const emitted = new Set()
        const next = transform(working,id,(variant,recipe) => {
            if (emitted.has(variant)) throw new Error('Duplicate parallel recipe ' + variant)
            emitted.add(variant)
            if (eligible) {
                let effective = wrapped ? guards.slice() : null
                if (wrapped) ['conditions','forge:conditions'].forEach(key => {
                    if (d[key] !== undefined) {
                        if (!Array.isArray(d[key])) throw new Error('Invalid parallel leaf conditions')
                        effective = effective.concat(d[key])
                    }
                })
                add(variant,preserveConditions(recipe),effective)
            }
        })
        if (!next) return {kind:'keep'}
        if (next.retire) return {kind:'retire'}
        if (!next.type) throw new Error('Incomplete translated recipe')
        if (next.key && id.startsWith('ae2:')) {
            // Static outputs cannot transfer stored energy. Require fresh, untagged cells.
            Object.keys(next.key).forEach(k => {
                const i = next.key[k]
                if (i.item === 'ae2:energy_cell' || i.item === 'ae2:dense_energy_cell') i.type = 'forge:nbt'
            })
        }
        return {kind:'replace',data:preserveConditions(next)}
    }
    const active = new Map()
    function collect(r) {
        if (r.removed) return
        const id = String(r.getId())
        if (!targets.has(id) && !id.startsWith('fission_reactors:fabrication/')) return
        if (!active.has(id)) active.set(id, [])
        const rows = active.get(id)
        if (!rows.includes(r)) rows.push(r)
    }
    event.forEachRecipe({}, collect)
    if (event.addedRecipes) event.addedRecipes.forEach(collect)
    const publishedIds = new Set()
    active.forEach((rows, id) => {
        const staged = []
        try {
            // Exact-ID queued recipes are authoritative, but every earlier live
            // instance must be retired for a replacement or intentional ban.
            const r = rows[rows.length - 1]
            r.serialize()
            const d = JSON.parse(String(r.json))
            if (d.type === 'unknown') d.type = String(r.getType())
            let transform = targets.get(id) || reactor
            if (transform === beetleUpgrade) transform = (source, key, add) => {
                add(root + 'rail_beetle/' + key.split('/').pop(), beetleUpgrade(source))
            }
            const variants = new Map()
            const decision = convert(d,id,transform,d.type === 'forge:conditional',(variant,data,conditions) => {
                if (!variants.has(variant)) variants.set(variant, [])
                variants.get(variant).push({conditions:conditions,recipe:data})
            },[],true)
            const plan = new Map()
            variants.forEach((branches,key) => {
                plan.set(key,branches[0].conditions === null ? branches[0].recipe : {type:'forge:conditional',recipes:branches})
            })
            if (decision.kind === 'replace') plan.set(id,decision.data)
            plan.forEach((data,key) => {
                if (publishedIds.has(key)) throw new Error('Parallel recipe ID conflicts with an earlier source: ' + key)
            })
            plan.forEach((data,key) => {
                const queued = event.custom(data)
                if (!queued || queued.json === null) throw new Error('Serializer rejected ' + key)
                staged.push(queued)
                queued.id(key)
            })
            plan.forEach((data,key) => publishedIds.add(key))
            if (decision.kind !== 'keep') rows.forEach(recipe => { recipe.removed = true })
        } catch (error) {
            staged.forEach(recipe => { recipe.removed = true })
            if (id === acceptorId) rows.forEach(recipe => { recipe.removed = true })
            console.error('[industrial-fabrication] ' + (id === acceptorId ? 'blocked unsafe ' : 'retained ') + id + ': ' + error)
        }
    })
})
