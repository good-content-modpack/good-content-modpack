const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const kube = resolve(__dirname, '../../../kubejs')
const schema = 'startup_scripts/policy/00_crafting_policy_schema.js'
const startup = 'startup_scripts/policy/crafting_policy_contract.js'
const report = 'server_scripts/zz_crafting_policy_report.js'
const crafting = 'kubejs/config/crafting_policy.json'
const quarantine = 'kubejs/config/quarantined_items.json'
const baseline = path => JSON.parse(readFileSync(resolve(kube,path.replace('kubejs/','')), 'utf8'))

function fixture() {
    const overrides = new Map(), logs = [], global = {}, serverEvents = []
    const context = vm.createContext({global, JsonIO:{readString: path => JSON.stringify(overrides.has(path) ? overrides.get(path) : baseline(path))},
        console:Object.fromEntries(['warn','info','error'].map(level=>[level,message=>logs.push([level,message])])),
        Platform:{getList:()=>({toArray:()=>['minecraft','bc_heat_fixture']})},
        ServerEvents:{recipes: fn => serverEvents.push(fn)}
    })
    const run = path => vm.runInContext(readFileSync(resolve(kube,path), 'utf8'), context, {filename:path})
    run(schema)
    return {run,global,overrides,logs,serverEvents}
}

test('malformed quarantine and crafting family config cannot replace the last complete enforcement rules', () => {
    const originalQ = baseline(quarantine), originalC = baseline(crafting)
    const unknownOptional = 'not_installed:valid_item'
    for (const value of [null,{schema:'wrong',items:[unknownOptional]},{...originalQ,items:[true]},
            {...originalQ,items:['INVALID item']}]) {
        const f = fixture()
        f.overrides.set(quarantine,value)
        assert.throws(f.global.bcEnforcedCraftingRules, /quarantined_items\.json/)
        f.overrides.set(quarantine,{...originalQ,items:[...originalQ.items,unknownOptional]})
        const valid = f.global.bcEnforcedCraftingRules()
        assert(valid.quarantine.items.includes(unknownOptional))
        f.overrides.set(quarantine,value)
        assert.equal(f.global.bcEnforcedCraftingRules(),valid)
        assert(f.logs.some(([level,message])=>level==='error' && message.includes('retained last complete')))
    }
    for (const value of [null,{...originalC,families:undefined},{...originalC,families:[]},
        {...originalC,families:[{...originalC.families[0],selectors:[{exact_id:'test:ok',namespace:'test'}]}]},
        {...originalC,families:[{...originalC.families[0],selectors:[{namespace:'contains space'}]}]}]) {
        const f = fixture()
        f.overrides.set(crafting,value)
        assert.throws(f.global.bcEnforcedCraftingRules, /crafting_policy\.json/)
    }
})

test('loaded namespace classification requires reviewed role and support states', () => {
    for (const namespaces of [undefined, null, [], true]) {
        const f = fixture()
        f.overrides.set(crafting, {...baseline(crafting), namespaces})
        assert.throws(() => f.run(startup), /crafting_policy\.json: expected namespaces/)
        assert.equal(f.logs.length, 0)
    }
    for (const row of [{primary_role:true,support_state:'full'},{primary_role:'infrastructure',support_state:'   '},
        {primary_role:'made_up',support_state:'not_applicable'},{primary_role:'infrastructure',support_state:'NOT_APPLICABLE'}]) {
        const f = fixture()
        const cfg = baseline(crafting)
        cfg.namespaces.bc_heat_fixture = row
        f.overrides.set(crafting,cfg)
        assert.throws(() => f.run(startup), /unclassified loaded namespaces: bc_heat_fixture/)
    }
    const ready = fixture()
    const cfg = baseline(crafting)
    cfg.namespaces.bc_heat_fixture = {primary_role:'infrastructure',support_state:'not_applicable'}
    ready.overrides.set(crafting,cfg)
    ready.run(startup)
    assert(ready.logs.some(([level,message]) => level==='info' && message.includes('classified all 2')))
})

test('report separates unreadable and missing-input cases from clean complete scans', () => {
    const f = fixture()
    f.run(report)
    const [callback] = f.serverEvents
    const native = {getId:()=> 'test:unreadable', json:'{', serialize(){}}
    const good = {getId:()=> 'test:later', json:'{"type":"minecraft:crafting_shapeless","ingredients":[{"item":"minecraft:stone"}],"result":"minecraft:dragon_egg"}', serialize(){}}
    callback({forEachRecipe(_,fn){fn(native)},addedRecipes:[good]})
    assert(f.logs.some(([,message])=>message.includes('INCOMPLETE; 1 unreadable, 1 scanned')))
    assert(f.logs.some(([,message])=>message.includes('test:later: vanilla_dragon_boss: minecraft:dragon_egg')))
    assert(!f.logs.some(([,message])=>message.includes('test:later: quarantine:')))
    assert(!f.logs.some(([,message])=>message.includes('exact findings')))
    f.logs.length = 0
    f.overrides.set(crafting,null)
    callback({forEachRecipe(){assert.fail('scanned without policy')}})
    assert.deepEqual(f.logs.map(([level])=>level),['warn'])
    assert(f.logs[0][1].includes('INCOMPLETE; invalid policy'))
})

test('recipe diagnostics distinguish consumed stacks, products, predicates and tags', () => {
    const f = fixture()
    f.run(report)
    const [callback] = f.serverEvents
    const dragon = 'minecraft:dragon_breath'
    const plain = {type:'minecraft:crafting_shapeless', ingredients:[{item:'minecraft:stone'}],result:{item:dragon}}
    const recipes = {
        product: plain,
        both: {...plain, ingredients:[{item:dragon}]},
        nested: {type:'forge:conditional',recipes:[{conditions:[{type:'forge:item_exists',item:dragon}],recipe:{...plain,
            ingredients:[{type:'forge:nbt',item:'minecraft:stone',nbt:{note:dragon}},{tag:dragon}],
            result:{item:'minecraft:stick', nbt:{label:dragon}}}}]},
        unknown: {type:'test:unknown', recipePayload:{item:dragon}}
    }
    callback({forEachRecipe(_,fn){Object.entries(recipes).forEach(([name,data])=>fn({getId:()=> 'test:' + name,
        json:JSON.stringify(data),serialize(){}}))}})
    const lines=f.logs.map(([,text])=>text)
    assert.equal(lines.filter(line=>line.includes('leak: test:product: vanilla_dragon_boss: '+dragon)).length,1)
    assert(!lines.some(line=>line.includes('consumer: test:product')))
    assert(lines.some(line=>line.includes('family-consumer: test:both: vanilla_dragon_boss: '+dragon)))
    assert(lines.some(line=>line.includes('leak: test:both: vanilla_dragon_boss: '+dragon)))
    assert(!lines.some(line=>line.includes('test:nested') || line.includes('test:unknown') || line.includes('quarantine: '+dragon)))
    assert(lines.some(line=>line.includes('1 with unknown recipe roles')))
})

test('active World Axiom reload checks its entire projection before unlocking recipes', () => {
    const path = resolve(kube,'server_scripts/99_world_axioms.js')
    const valid = {schema:'world_axioms_runtime_v1',lineage:'lineage-unit',generation:1, transaction:'tx-unit',selected:['iron_law'],
        configuration:{},build_sha256:'a'.repeat(64)}
    let raw = valid, callback
    const installed = [], errors = []
    const build = () => ({id: id=>installed.push(id)})
    vm.runInNewContext(readFileSync(path,'utf8'),{JsonIO:{readString:()=>JSON.stringify(raw)},
        ServerEvents:{recipes: fn=>callback=fn}, console:{error:message=>errors.push(message)}})
    const event = {shapeless:build,smelting:build,blasting:build}
    callback(event)
    assert(installed.includes('kubejs:world_axioms/iron_law/refractory_mix'))
    for (const candidate of [{...valid,configuration:undefined},{...valid,configuration:[]},
        {...valid,configuration:{deep_compact:{band:'deep'}}},{...valid,build_sha256:undefined},
        {...valid,build_sha256:123},{...valid,escape:true},{...valid,transaction:'not a valid identity'}]) {
        raw = candidate
        installed.length = 0
        errors.length = 0
        callback(event)
        assert.deepEqual(installed, [])
        assert(errors[0].includes('fail closed'))
    }
})
