const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const root = resolve(__dirname, '../../..')
const script = readFileSync(resolve(root,'kubejs/server_scripts/progression/industrial_fabrication.js'),'utf8')
const computerDoc = JSON.parse(readFileSync(resolve(root,'kubejs/data/oc2r/recipes/computer.json'),'utf8'))
const item = item => ({item})
const cond = modid => ({type:'forge:mod_loaded',modid})
const conditional = (...recipes) => ({type:'forge:conditional',recipes})
const branch = (conditions,recipe) => ({conditions,recipe})
const craft = (out, ...inputs) => ({type:'minecraft:crafting_shapeless',ingredients:inputs.map(item),result:item(out)})
const pressure = (out, input) => ({type:'pneumaticcraft:pressure_chamber',inputs:[{type:'pneumaticcraft:stacked_item',item:input,count:2}],results:[item(out)]})
const row = (id, data) => ({getId:()=>id,serialize(){},removed:false,json:JSON.stringify(data)})

function fixture(native, queued=[], {fetchComputer=()=>computerDoc, reject=()=>false}={}) {
    const installed = [], logs = []
    let reads = 0
    const event = {forEachRecipe(_,check){native.forEach(check)},addedRecipes:queued,custom(data) {
        const stable = JSON.parse(JSON.stringify(data))
        if (reject(stable)) return {json:null,id(){assert.fail('must not admit an errored serializer')}}
        const built = {removed:false,id(id){this.name=id},data:stable}
        installed.push(built)
        return built
    }}
    vm.runInNewContext(script,{
        ServerEvents:{recipes:fn=>fn(event)}, console:{error: message=>logs.push(message)},
        JsonIO:{readString: path=>{reads++;assert(path.endsWith('/oc2r/recipes/computer.json'));return JSON.stringify(fetchComputer())}}
    })
    return {installed,logs,reads,live:()=>installed.filter(recipe=>!recipe.removed)}
}

function enabled(condition, mods) {
    if (condition.type==='forge:mod_loaded') return mods.includes(condition.modid)
    if (condition.type==='forge:not') return !enabled(condition.value,mods)
    if (condition.type==='forge:and') return condition.values.every(rule=>enabled(rule,mods))
    return assert.fail('unexpected condition '+condition.type)
}
function active(data, mods) {
    return data.recipes.find(entry=>entry.conditions.every(rule=>enabled(rule,mods)))?.recipe
}

test('parallel conditional routes retain the primary and cannot skip an earlier matching branch', () => {
    const id = 'kubejs:electrical_control/electrical_machine_block'
    const native = row(id,conditional(
        branch([cond('first'),cond('also_first')],pressure('test:first','test:first_cost')),
        branch([cond('later')],pressure('test:second','test:later_cost')),
        branch([],pressure('test:second','test:fallback_cost'))))
    const result = fixture([native])
    assert(!native.removed)
    assert(!result.live().some(built=>built.name === id))
    const first = result.live().filter(built=>built.name === 'kubejs:industry/mechanical/test/first')
    const second = result.live().filter(built=>built.name === 'kubejs:industry/mechanical/test/second')
    assert.equal(first.length,1)
    assert.equal(second.length,1)
    assert.equal(second[0].data.recipes.length,2)
    assert.equal(active(second[0].data,['first','also_first','later']),undefined)
    assert.equal(active(second[0].data,['later']).key.A.item,'test:later_cost')
    assert.equal(active(second[0].data,[]).key.A.item,'test:fallback_cost')
    assert.equal(active(first[0].data,['first','also_first']).key.A.item,'test:first_cost')
})

test('wrapped retirement marks every live source instance without emitting placeholder recipes', () => {
    const id = 'ae2:network/cells/view_cell'
    const original = row(id,craft('ae2:view_cell','minecraft:stick'))
    const queued = row(id,conditional(branch([cond('alternate')],craft('ae2:view_cell','minecraft:oak_planks')),
        branch([],craft('ae2:view_cell','minecraft:stone'))))
    const result = fixture([original],[queued])
    assert(original.removed && queued.removed)
    assert.deepEqual(result.installed,[])
    assert.deepEqual(result.logs,[])
})

test('malformed factory contract blocks only acceptors and is read only for this installed route', () => {
    const unrelated = () => row('kubejs:thermal_pressure/pressure_seal',craft('kubejs:pressure_seal','minecraft:paper'))
    assert.equal(fixture([unrelated()],[],{fetchComputer:()=>assert.fail('irrelevant factory was read')}).reads,0)
    const acceptorId = 'kubejs:meteor_logistics/ae2_energy_acceptor'
    const acceptor = () => row(acceptorId,craft('ae2:energy_acceptor','oc2r:computer','minecraft:gold_ingot'))
    for (const data of [null,{type:'forge:conditional',recipes:[]},craft('oc2r:computer','minecraft:paper')]) {
        const earlier = acceptor(), active = acceptor(), seal = unrelated()
        const result = fixture([earlier,seal],[active],{fetchComputer:()=>data})
        assert(earlier.removed && active.removed && seal.removed)
        assert(!result.live().some(built=>built.name===acceptorId))
        assert(result.logs.some(line=>line.includes('blocked unsafe '+acceptorId)))
    }
    const primary = acceptor()
    const valid = fixture([primary])
    assert.equal(valid.live().length,1)
    assert(primary.removed)
    assert.deepEqual(valid.live()[0].data.key.A,{type:'forge:nbt',item:'oc2r:computer',nbt:computerDoc.recipes[0].recipe.result.nbt})
})

test('mechanical bills require real slots and accept the 26-symbol width-bounded maximum', () => {
    const id = 'oc2r:circuit_board'
    for (const entries of [[],Array.from({length:27},()=>item('test:plate')), [{}], [null], [[]]]) {
        const original = row(id,{...craft('oc2r:circuit_board'),ingredients:entries})
        const result = fixture([original])
        assert.equal(original.removed,false)
        assert.deepEqual(result.installed,[])
        assert(result.logs.some(line=>line.includes(id)))
    }
    const original = row(id,craft('oc2r:circuit_board',...Array(26).fill('test:plate')))
    const result = fixture([original])
    assert(original.removed)
    assert.deepEqual(result.live()[0].data.pattern, ['ABC','DEF','GHI','JKL','MNO','PQR','STU','VWX','YZ '])
})

test('fitted recipes preserve multiple exact roles but reject invalid slot maps before retirement', () => {
    const id = 'kubejs:transport/precision_factory/rail_beetle/steam_drive'
    const valid = {type:'machine_parts:part_variant', function:'machine_parts:rail_beetle/steam_drive',
        pattern:['X Y',' Y '],key:{X:item('test:axle'),Y:item('test:wheel')},result:item('test:engine'),
        parts:[{role:'drive',slot:0},{role:'wheel',slot:2}]}
    for (const invalid of [
        {...valid, pattern:['X Y',' Y']}, {...valid, parts:[]}, {...valid, parts:[null]},
        {...valid, parts:[{role:'drive',slot:1}]}, {...valid, parts:[{role:'drive',slot:'0'}]},
        {...valid, parts:[{role:'drive',slot:0},{role:'wheel',slot:0}]},
        {...valid, parts:[{role:'drive',slot:0},{role:'drive',slot:2}]}, {...valid,key:{X:item('test:axle')}}
    ]) {
        const original = row(id,invalid)
        const result = fixture([original])
        assert.equal(original.removed,false)
        assert.deepEqual(result.live(),[])
        assert(result.logs.some(line=>line.includes(id)))
    }
    const original = row(id,valid), result = fixture([original])
    assert(original.removed)
    const data = result.live()[0].data
    assert.deepEqual(data.parts,[{role:'drive',slot:10},{role:'wheel',slot:0}])
    assert.equal(data.pattern.join('')[0],'Y')
    assert.equal(data.pattern.join('')[10],'X')
    assert.deepEqual(data.key,valid.key)
    assert.equal(data.function,valid.function)
})

test('counted native chamber predicates cannot be simplified into a cheaper parallel bill', () => {
    const id = 'kubejs:electrical_control/electrical_machine_block'
    const basic = {type:'pneumaticcraft:stacked_item',item:'test:plate',count:3}
    for (const unsupported of [
        {...basic, nbt:{required:1}}, {...basic, type:'forge:nbt'}, {type:'forge:difference',base:basic},
        {...basic, tag:'test:plate'}, {...basic,count:0}, {...basic,count:2.5}, {...basic,count:1e12}
    ]) {
        const original = row(id,{...pressure('test:result','test:plate'),inputs:[basic,unsupported]})
        const result = fixture([original])
        assert.equal(original.removed,false)
        assert.deepEqual(result.installed,[])
        assert(result.logs.some(line=>line.includes(id)))
    }
    const original = row(id,{...pressure('test:result','test:plate'),inputs:[basic]})
    const result = fixture([original])
    assert.equal(original.removed,false) // Parallel conversion deliberately preserves the chamber original.
    assert.deepEqual(result.live()[0].data.pattern,['ABC'])
    assert.deepEqual(Object.values(result.live()[0].data.key),Array(3).fill(item('test:plate')))
})

test('serializer refusal rolls back staged parallel outputs before keeping the original bill', () => {
    const id = 'creatingspace:crafting/machines/oxygen_sealer'
    const old = row(id,craft('creatingspace:oxygen_sealer','minecraft:paper','minecraft:stone'))
    const duplicate = row(id,craft('creatingspace:oxygen_sealer','test:newer','minecraft:stone'))
    const independent = row('kubejs:thermal_pressure/pressure_seal',craft('kubejs:pressure_seal','minecraft:paper'))
    const result = fixture([old,independent],[duplicate],{reject:data=>data.type==='create:mechanical_crafting'})
    assert(!old.removed && !duplicate.removed)
    assert(independent.removed)
    assert(result.installed.some(built=>built.name.startsWith('kubejs:industry/pressure/') && built.removed))
    assert.deepEqual(result.live().map(built=>built.name),[independent.getId()])
    assert(result.logs.some(line=>line.includes(id)))
})
