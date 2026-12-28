const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const raw = path => readFileSync(resolve(__dirname, '../../../kubejs', path), 'utf8')
const catalogue = JSON.parse(raw('config/tcon_edps_catalogue.json'))
const categories = ['cross_mod_fixes:combat_first', 'cross_mod_fixes:adaptive_tools']

test('combat tags validate both lists and every ID before admitting any classification', () => {
    function load(data, adds) {
        vm.runInNewContext(raw('server_scripts/policy/combat_first.js'), {
            JsonIO:{readString:()=>JSON.stringify(data)}, ServerEvents:{tags(kind, fn) {
                assert.equal(kind, 'item'); fn({add:(tag,id)=>adds.push([tag,id])})
            }}
        })
    }
    const tags = []
    load(catalogue, tags)
    assert.deepEqual(tags, [...catalogue.weapons.map(row=>[categories[0],row.item]), ...catalogue.tools.map(row=>[categories[1],row.item])])
    for (const bad of [
        {...catalogue, tools:undefined}, {...catalogue, schema:'foreign'},
        {...catalogue, tools:[...catalogue.tools,{item:'bad:path//part'}]},
        {...catalogue, tools:[...catalogue.tools,catalogue.weapons[0]]},
        {...catalogue, weapons:[...catalogue.weapons,catalogue.weapons[0]]}
    ]) {
        const writes = []
        assert.throws(()=>load(bad,writes), /combat-classification/)
        assert.deepEqual(writes, [])
    }
})

test('Forge fallback reads synchronized membership on every supported event, not startup JSON', () => {
    const handlers = new Map()
    const names = ['net.minecraftforge.event.entity.player.PlayerInteractEvent$LeftClickBlock',
        'net.minecraftforge.event.level.BlockEvent$BreakEvent']
    const registry = Symbol('ITEM')
    const stubs = {
        'net.minecraft.tags.TagKey':{create(key, id) { assert.equal(key, registry); return String(id) }},
        'net.minecraft.core.registries.Registries':{ITEM:registry},
        'net.minecraft.resources.ResourceLocation':class {
            constructor(ns, id) { this.name = ns + ':' + id }
            toString() { return this.name }
        }
    }
    const source = raw('startup_scripts/policy/tcon_weapon_mining.js')
    vm.runInNewContext(source, {Platform:{isLoaded:()=>true}}) // no fallback registration/dependencies
    vm.runInNewContext(source, {Platform:{isLoaded:()=>false}, Java:{loadClass:name=>stubs[name]},
        ForgeEvents:{onEvent:(name,fn)=>handlers.set(name,fn)}})
    assert.deepEqual([...handlers.keys()], names)
    const memberships = new Set()
    const stack = {is(tag) { assert.equal(tag, categories[0]); return memberships.has(tag) }}
    function canceled(handler, action) {
        let canceled = false
        handlers.get(handler)({getAction:()=>action, getItemStack:()=>stack,
            getPlayer:()=>({getMainHandItem:()=>stack}), setCanceled: value=>{ canceled = value }})
        return canceled
    }
    for (const active of [false, true, false]) {
        if (active) memberships.add(categories[0]); else memberships.clear()
        assert.equal(canceled(names[0], 'START'), active)
        assert.equal(canceled(names[1]), active)
        assert.equal(canceled(names[0], 'ABORT'), false)
    }
})

test('the same pack locomotive ID resolves its exact Nether bill in either parts mode', () => {
    const locomotive = 'littlelogistics:steam_locomotive'
    const datapack = JSON.parse(raw('data/littlelogistics/recipes/steam_locomotive.json'))
    assert.equal(datapack.type, 'forge:conditional')
    for (const parts of [false, true]) {
        function active(condition) {
            if (condition.type === 'forge:not') return !active(condition.value)
            assert.deepEqual(condition, {type:'forge:mod_loaded', modid:'machine_parts'})
            return parts
        }
        const matching = datapack.recipes.filter(row=>row.conditions.every(active))
        assert.equal(matching.length, 1)
        const recipe = matching[0].recipe
        assert.equal(recipe.type, parts ? 'machine_parts:part_variant' : 'minecraft:crafting_shaped')
        assert.deepEqual(recipe.pattern, [parts ? ' GH' : ' G ', 'BFB', 'RCR'])
        assert.deepEqual(recipe.key, {G:{item:'minecraft:gold_ingot'}, B:{item:'minecraft:blaze_rod'}, F:{item:'minecraft:furnace'},
            R:{item:'minecraft:rail'}, C:{item:'littlelogistics:seater_car'}, ...(parts ? {H:{item:'tconstruct:tough_handle'}} : {})})
        assert.deepEqual(recipe.result, {item:locomotive, ...(parts ? {} : {count:1})})
        const removed = [], installed = []
        function add(output) {return {id:id=>installed.push({id,output})}}
        vm.runInNewContext(raw('server_scripts/progression/86_dimension_transport.js'), {
            Platform:{isLoaded:mod=>mod === 'machine_parts' && parts}, ServerEvents:{recipes:fn=>fn({
                remove: selector=>removed.push(selector), shaped:add, shapeless:add
            })}
        })
        // No broad output filter that could delete another datapack's locomotive route.
        assert(!removed.some(filter=>filter.output === locomotive || filter.id === locomotive))
        assert(!installed.some(row=>row.output === locomotive || row.id === locomotive))
        assert(installed.some(row=>row.id === 'littlelogistics:seater_car'))
    }
})
