const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const source = name => readFileSync(resolve(__dirname, '../../../kubejs/server_scripts/compat', name + '.js'), 'utf8')

test('each gravel bonus registers and evaluates its own roll', () => {
    const modifiers = []
    vm.runInNewContext(source('retained/check__10_overworld_block_drops'), {LootJS:{modifiers: fn => fn({
        addBlockLootModifier(block) {
            const row = {block, drops: [], chances: []}
            modifiers.push(row)
            return {addLoot(item) { row.drops.push(item); return this }, randomChance(probability) { row.chances.push(probability); return this }}
        }
    })}})
    assert.deepEqual(modifiers, Array.from({length:3}, () => ({block:'minecraft:gravel', drops:['minecraft:gunpowder'], chances:[0.0625]})))
    const values = [0.9, 0.01, 0.2]
    const rewards = modifiers.flatMap(row => row.chances.every(chance => values.shift() < chance) ? row.drops : [])
    assert.deepEqual(rewards, ['minecraft:gunpowder'])
    assert.equal(values.length, 0)
})

test('the wire edit keeps changed result shapes and leaves later recycling revisions independent', () => {
    const wireId = 'powergrid:cutting/copper_wire_cutting'
    const chainId = 'createdieselgenerators:compression_molding/chain'
    for (const results of [[], [{item:'test:byproduct'}, {item:'powergrid:wire',count:4}], [{item:'powergrid:wire',count:4}]]) {
        const wire = {type:'create:cutting', results}
        const chain = {type:'createdieselgenerators:compression_molding', ingredients:[{item:'test:ingot'}]}
        const row = data => ({serialize(){}, json:JSON.stringify(data), removed:false})
        const originals = new Map([[wireId,row(wire)], [chainId,row(chain)]])
        const installed = new Map(), warnings = []
        vm.runInNewContext(source('reviewed/recycling'), {console:{warn:warning=>warnings.push(warning)}, ServerEvents:{tags(){},
            recipes: fn => fn({forEachRecipe({id}, visit) { if (originals.has(id)) visit(originals.get(id)) },
                custom: data => ({id: id => installed.set(id, JSON.parse(JSON.stringify(data)))})})}})
        if (results.length === 1) {
            assert.equal(originals.get(wireId).removed, true)
            assert.deepEqual(installed.get(wireId).results, [{item:'powergrid:wire',count:2}])
            assert.deepEqual(warnings, [])
        } else {
            assert.equal(originals.get(wireId).removed, false)
            assert.equal(installed.has(wireId), false)
            assert.deepEqual(JSON.parse(originals.get(wireId).json), wire)
            assert(warnings.some(text=>text.includes(wireId)))
        }
        assert.equal(originals.get(chainId).removed, true)
        assert.deepEqual(installed.get(chainId).ingredients, [{tag:'forge:ingots/bronze'}, {tag:'forge:nuggets/bronze'}, {tag:'forge:nuggets/bronze'}])
    }
})
