const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const raw = path => readFileSync(resolve(__dirname, '../../../kubejs', path), 'utf8')
const catalogue = JSON.parse(raw('config/tcon_edps_catalogue.json'))
const categories = ['cross_mod_fixes:combat_first', 'cross_mod_fixes:adaptive_tools']

test('authored melee capability fallback is exactly the frozen non-ranged cohort', () => {
    const tag = JSON.parse(raw('data/cross_mod_fixes/tags/items/authored_melee.json'))
    const ids = catalogue.weapons.concat(catalogue.tools).filter(row => row.model !== 'ranged').map(row => row.item).sort()
    assert.equal(tag.replace, true)
    assert.deepEqual(tag.values, ids)
    assert.equal(require('node:crypto').createHash('sha256').update(ids.join('\n') + '\n').digest('hex'),
        catalogue.reach_normalization.frozen_melee_roster_sha256)
    for (const id of ids) {
        const [ns, item] = id.split(':')
        assert.ok(JSON.parse(raw(`data/${ns}/capabilities/weapons/${item}.json`)).type, id)
    }
})

test('grounded reach report covers the frozen roster without changing the native scale', () => {
    const report = require('node:child_process').execFileSync('python3',
        [resolve(__dirname, '../../../scripts/tcon_reach.py')], {encoding: 'utf8'})
    const rows = report.trim().split('\n').slice(1).map(line => line.split(','))
    assert.equal(rows.length, 39)
    assert.equal(rows[0][2], '120.000000')
    assert.equal(rows.at(-1)[2], '80.000000')
    assert.equal(rows.find(row => row[0] === 'tconstruct:sword')[2], '100.000000')
    for (let i = 1; i < rows.length; ++i) {
        assert.ok(+rows[i][1] >= +rows[i-1][1])
        assert.ok(+rows[i][2] <= +rows[i-1][2])
        if (rows[i][1] === rows[i-1][1]) assert.equal(rows[i][2], rows[i-1][2])
    }
    assert.equal(catalogue.reference.global_scale, 0.9)
})

test('grounded corrections reproduce the frozen solve including native armor and separate attack budgets', () => {
    const candidate = JSON.parse(readFileSync(resolve(__dirname, '../../..', catalogue.reach_normalization.table), 'utf8'))
    const generated = require('node:child_process').execFileSync('python3',
        [resolve(__dirname, '../../../scripts/tcon_reach.py'), '--json'], {encoding:'utf8'})
    assert.deepEqual(JSON.parse(generated), candidate)
    const canon = catalogue.armor_canon
    function afterArmor(hit, pierce) {
        return Object.keys(canon.weights).reduce((sum, key) => {
            const armor = Math.max(0, canon.armor[key] - pierce)
            return sum + canon.weights[key] * hit * (1 - Math.max(armor / 5, armor - hit / 2) / 25)
        }, 0)
    }
    for (const weapon of catalogue.tools.concat(catalogue.weapons)) {
        const row = candidate[weapon.item]
        if (weapon.model === 'ranged') { assert.equal(row, undefined); continue }
        const pierce = weapon.model === 'pierce' ? (weapon.item === 'tconstruct:vein_hammer' ? 2 : 1) : 0
        const bypass = weapon.model === 'legacy_piercing' ? weapon.multiplier : 0
        const target = 1 + 5 * 1.6 * row.tier / (100 * row.speed)
        assert.ok(Math.abs(afterArmor(row.primary, pierce) + bypass - afterArmor(target, 0)) < 1e-6, weapon.item)
        assert.ok(Math.abs(row.base + (row.base === 1 ? 7.56 : row.base - 1) * row.toolDelta - row.primary) < 1e-6)
        if (weapon.alternate) {
            const [ns, id] = weapon.item.split(':')
            const definition = JSON.parse(raw(`data/${ns}/tinkering/tool_definitions/${id}.json`))
            assert.equal(definition.modules.find(m => m.type === 'tconstruct:multiply_stats').multipliers['tconstruct:attack_damage'], weapon.multiplier)
        }
    }
})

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
