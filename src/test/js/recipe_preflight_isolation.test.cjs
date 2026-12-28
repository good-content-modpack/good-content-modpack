const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const scripts = resolve(__dirname, '../../../kubejs/server_scripts')
const run = (file, context) => vm.runInNewContext(readFileSync(resolve(scripts,file+'.js'),'utf8'),context)
const row = (id, data) => ({getId:()=>id,removed:false,serialize(){},json:JSON.stringify(data)})
const item = item => ({item})

function eventFor(rows, queued = []) {
    const installed = new Map(), removed = []
    const custom = value => ({id: id=>installed.set(id,JSON.parse(JSON.stringify(value)))})
    const event = {custom, addedRecipes:queued, remove: selector=>removed.push(selector),
        shaped: (result, pattern, key)=>custom({result,pattern,key}),
        forEachRecipe(filter,fn){
            rows.filter(r => r.getId() === filter.id || (filter.type && JSON.parse(r.json).type === filter.type)).forEach(fn)
        }}
    const logs = []
    return {event,installed,removed,logs, bindings:{ServerEvents:{recipes:fn=>fn(event)},console:{warn: line=>logs.push(line)}}}
}

test('unexpected early tool recipe schema leaves it live while later gates run', () => {
    const old = row('ars_nouveau:efficiency_1',{type:'ars_nouveau:glyph',pedestalItems:[item('minecraft:stone')]})
    const malformed = row('iceandfire:ghost_sword',{ingredients:{item:'iceandfire:dragonbone_sword'}})
    const malformedExtra = row('malum:spirit_infusion/tyrving',{input:item('minecraft:netherite_sword'),extra_items:{}})
    const later = row('wom:diamond_greataxe',{key:{A:item('minecraft:diamond_axe')}})
    const f = eventFor([old,malformed,malformedExtra,later])
    run('compat/reviewed/conventional_tool_inputs',f.bindings)
    assert(!old.removed && !malformed.removed && !malformedExtra.removed)
    assert(later.removed)
    assert.deepEqual([...f.installed.keys()],[later.getId()])
    assert.equal(f.installed.get(later.getId()).key.A.item,'tconstruct:small_axe_head')
    for (const bad of [old,malformed,malformedExtra]) assert(f.logs.some(message=>message.includes(bad.getId())))
    assert.equal(f.logs.length,3)
})

test('crushers identify the guaranteed geological feed by identity, not output order', () => {
    const first = 'ore_deposits:compat/ars_nouveau/separation/tin_quartz'
    const second = 'ore_deposits:compat/ars_nouveau/separation/copper_bloom'
    const alternative = {item:'ars_nouveau:source_gem',count:1,chance:0.02,maxRange:5}
    const cut = {item:'ore_deposits:crushed_tin_quartz',count:2,chance:1,maxRange:1}
    const f = eventFor([row(first,{type:'ars_nouveau:crush',output:[alternative,cut]}),
        row(second,{type:'minecraft:smelting',result:item('minecraft:iron_ingot')})])
    run('processing/ore_crushing',{...f.bindings,JsonIO:{readString:()=>JSON.stringify({families:{tin_quartz:{},copper_bloom:{}}})}})
    assert.deepEqual(f.installed.get(first).output,[alternative,{...cut,count:4}])
    assert(f.removed.some(entry=>entry.id === first))
    assert(!f.removed.some(entry=>entry.id === second))
    assert(f.logs.some(message=>message.includes(second)))
    assert(f.installed.has('kubejs:geology/mortar/copper_bloom'))
})

test('malformed and null drink outputs never suppress valid later queue retirement', () => {
    const broken = row('test:irrelevant',{type:'test:holder',results:{item:'minecraft:rock'}})
    const partial = row('test:null_mixture',{type:'test:holder',results:[null,{item:'minecraft:stone'}]})
    const beer = row('test:beer',{type:'brewinandchewin:fermenting',results:[null,{fluid:'brewinandchewin:beer',amount:250}]})
    const drink = row('water_collection:plant/drink',{type:'create:mixing',result:{fluid:'brewinandchewin:beer'}})
    const f = eventFor([], [broken,partial,beer,drink])
    run('progression/plant_drinks', f.bindings)
    assert.equal(beer.removed,true)
    assert([broken,partial,drink].every(recipe=>!recipe.removed))
    assert(f.logs.some(line=>line.includes(broken.getId())))
})

test('all six Eureka helms pay the same approved handle-only bill in either mode', () => {
    for (const enabled of [false,true]) {
        const f = eventFor([])
        run('transport/10_optional_engineering_roots',{...f.bindings,
            Platform:{isLoaded: id=>id === 'vs_eureka' || (enabled && id === 'machine_parts')}})
        const woods = ['oak','spruce','birch','jungle','acacia','dark_oak']
        assert.equal(f.installed.size,6)
        for (const wood of woods) {
            const name = wood+'_ship_helm'
            assert.deepEqual(f.installed.get('kubejs:transport/hand_workshop/eureka/'+name),{
                result:'vs_eureka:'+name,pattern:[' H ','FBF','P P'],key:{H:'tconstruct:tool_handle',B:'minecraft:barrel',
                    F:'minecraft:'+wood+'_fence',P:'minecraft:'+wood+'_planks'}})
            assert(f.removed.some(row=>row.id === 'vs_eureka:'+name))
        }
    }
})
