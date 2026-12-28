const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const scripts = resolve(__dirname, '../../../kubejs/server_scripts')
function load(context, name) {
    const file = resolve(scripts, name + '.js')
    return vm.runInContext(readFileSync(file, 'utf8'), context, {filename: file})
}

const mobilityIds = [
    'rehooked/wood_chain_post_seared', 'rehooked/wood_hook_post_seared', 'rehooked/iron_hook_post_create',
    'rehooked/diamond_chain_post_brass', 'rehooked/diamond_hook_post_brass', 'rehooked/blaze_hook_post_electricity',
    'rehooked/ender_hook_post_meteor', 'rehooked/red_hook_post_ae2', 'create_sa/brass_drone_post_ae2'
].map(id => 'kubejs:' + id)
function mobility({missingItem, missingTag, create = true} = {}) {
    const recipes = new Map(), removed = [], logs = []
    const context = vm.createContext({
        global: {}, Item: {exists: id => id !== missingItem}, Platform: {isLoaded: id => id === 'create' && create},
        Ingredient: {of: tag => ({itemIds: tag === missingTag ? [] : ['test:member']})},
        ServerEvents: {recipes(fn) { fn({
            remove: ({output}) => removed.push(output),
            shaped() { assert.fail('mechanical-only gate installed a hand-grid recipe') },
            custom: data => ({id: id => { assert.equal(recipes.has(id), false); recipes.set(id, data) }})
        }) }},
        console: {warn: message => logs.push(message)}
    })
    load(context, 'utility/10_recipe_surface_helpers')
    load(context, 'utility/hooks_drones_gates')
    return {recipes, removed, logs}
}

test('every authored mobility route requires mechanical crafting, even a 3x3 bill', () => {
    const {recipes, removed} = mobility()
    assert.deepEqual([...recipes.keys()], mobilityIds)
    assert.equal(removed.length, mobilityIds.length)
    for (const data of recipes.values()) {
        assert.equal(data.type, 'create:mechanical_crafting')
        assert.equal(data.acceptMirrored, false)
        assert.equal(data.pattern.length, 3)
        assert(removed.includes(data.result.item))
    }
    assert.equal(recipes.get(mobilityIds[0]).key.S.tag, 'forge:rods/wooden')
})

test('missing mobility items, empty tags and missing serializer never delete original routes', () => {
    const noSoap = mobility({missingItem: 'starter_hooks:soap_on_a_rope'})
    assert(!noSoap.removed.includes('rehooked:iron_hook'))
    assert(!noSoap.recipes.has(mobilityIds[2]))
    assert(noSoap.recipes.has(mobilityIds[8]))
    assert(noSoap.logs.some(line => line.includes(mobilityIds[2]) && line.includes('soap_on_a_rope')))
    const noRods = mobility({missingTag: '#forge:rods/wooden'})
    assert(!noRods.removed.includes('rehooked:wood_hook'))
    assert(!noRods.recipes.has(mobilityIds[0]))
    assert.equal(mobility({create: false}).removed.length, 0)
})

test('load-dependent raw stock loot only rewrites available source and destination pairs', () => {
    for (const geology of [false, true]) for (const reactor of [false, true]) for (const source of [false, true]) {
        const routes = new Map()
        const registry = new Set(['minecraft:iron_ingot','kubejs:bronze_ingot','minecraft:raw_iron','minecraft:raw_gold','minecraft:gold_nugget'])
        if (geology) registry.add('ore_deposits:small_ore_chunk_tin_quartz')
        if (reactor) registry.add('fission_reactors:uranium_ingot')
        if (source) registry.add('alexscaves:uranium')
        const context = vm.createContext({Item: {exists: id => registry.has(id)}, LootJS: {modifiers(fn) {
            fn({addLootTableModifier(pattern) {
                assert(pattern.test('minecraft:chests/simple_dungeon'))
                assert(!pattern.test('minecraft:empty'))
                return {replaceLoot(from, to, preserve) { assert(preserve); routes.set(from, to) }}
            }})
        }}})
        load(context, 'policy/ore_raw_material_loot')
        assert.equal(routes.get('minecraft:iron_ingot'), 'kubejs:bronze_ingot')
        assert.equal(routes.get('minecraft:raw_gold'), 'minecraft:gold_nugget')
        assert.equal(routes.has('minecraft:raw_iron'), geology)
        assert.equal(routes.has('alexscaves:uranium'), source && reactor)
        assert.equal(routes.size, 2 + Number(geology) + Number(source && reactor))
    }
})

test('generic metal tag cannot raise the tier of known early deposits', () => {
    const exempt = ['ore_deposits:copper_bloom','ore_deposits:deepslate_coal_measures','excavated_variants:andesite_black_shale']
    const other = ['ore_deposits:tin_quartz','minecraft:gold_ore','test:tagged_metal']
    const input = {'forge:ores/gold': exempt.concat(other.slice(1)), 'minecraft:mineable/pickaxe': exempt.concat(other)}
    const added = []
    const context = vm.createContext({
        ServerEvents: {tags(type, callback) { if (type === 'block') callback({get: tag => ({
            getObjectIds: () => input[tag] || [], add: id => { assert.equal(tag,'minecraft:needs_iron_tool'); added.push(id) }
        })}) }},
        Java: {loadClass: name => name.endsWith('ModifiedOreBlock') ? class ModifiedOre {} : {BLOCKS: {getEntries: () => []}}}
    })
    load(context, 'policy/ore_deposits_tag_policy')
    assert.deepEqual(added, other)
})
