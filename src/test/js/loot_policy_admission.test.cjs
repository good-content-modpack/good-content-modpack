const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const source = readFileSync(resolve(__dirname,'../../../kubejs/server_scripts/policy/global_loot_progression.js'),'utf8')

function fixture(selectors, ids, failed) {
    const writes = [], removed = [], lookups = []
    let iteratorCalls = 0
    const registry = {keySet: () => ({iterator() {
        iteratorCalls++
        let i = 0
        return {hasNext:()=>i < ids.length,next:()=>ids[i++]}
    }})}
    const modifier = scope => {
        writes.push(scope)
        return {apply(){return this},anyDimension(){return this},removeLoot(id){removed.push(id);return this}}
    }
    let callback
    vm.runInNewContext(source, {global:{bcEnforcedCraftingRules:()=>({quarantine:{items:[]},policy:{families:[
        {disposition:'cut',selectors}, {disposition:'retain',selectors:[{exact_id:'test:leave'}]}
    ]}})}, Java:{loadClass:()=>({ITEM:registry})}, Item:{exists(id) {
        lookups.push(id)
        if (id === failed) throw new Error('registry provider fault')
        return ids.includes(id)
    }}, LootJS:{modifiers: fn=>{callback=fn}}})
    const register = () => callback({addLootTableModifier:modifier,addLootTypeModifier:modifier})
    return {writes, removed, lookups, register, iterations:()=>iteratorCalls}
}

test('exact selectors use direct deduplicated resolution, broad selectors share a single census', () => {
    const inventory = ['test:cut_item', 'test:extra', 'test:leave', 'other:cut_iron', 'other:green']
    const exact = fixture([{exact_id:'test:cut_item'}, {exact_id:'test:cut_item'}, {exact_id:'test:absent'}], inventory)
    exact.register()
    assert.equal(exact.iterations(),0)
    assert.deepEqual(exact.removed,['test:cut_item'])
    assert.equal(exact.lookups.filter(id=>id==='test:cut_item').length,1)
    assert(exact.lookups.includes('test:absent'))
    const mixed = fixture([{namespace:'test', id_prefix:'cut'}, {id_prefix:'cut_'}, {exact_id:'test:extra'},
        {tag:'test:everything'}], inventory)
    mixed.register()
    assert.equal(mixed.iterations(),1)
    assert.deepEqual(mixed.removed,['other:cut_iron','test:cut_item','test:extra'])
})

test('lookup exception is not optional absence and aborts before partial modifier publication', () => {
    const failed = fixture([{exact_id:'test:broken'}], ['test:broken'], 'test:broken')
    assert.throws(failed.register, /item lookup failed for test:broken.*registry provider fault/)
    assert.deepEqual(failed.writes,[])
    assert.deepEqual(failed.removed,[])
})
