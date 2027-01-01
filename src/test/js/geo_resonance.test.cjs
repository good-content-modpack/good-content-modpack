const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync, readdirSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const root = resolve(__dirname, '../../../kubejs')
const raw = path => readFileSync(resolve(root, path), 'utf8')

test('bench surveys require manufactured parts and match only the calibrated margins', () => {
    const families = Object.keys(JSON.parse(raw('config/ore_products.json')).families).sort()
    const dir = 'data/good_content/seismic_modules'
    assert.deepEqual(readdirSync(resolve(root, dir)).sort(), families.map(f => f + '.json'))
    const tags = new Map(), recipes = new Map(), removals = []
    vm.runInNewContext(raw('server_scripts/progression/geo_resonance.js'), {
        Item: {of: (id, nbt) => ({id, nbt})},
        ServerEvents: {
            tags(kind, install) {
                assert.equal(kind, 'block')
                install({add: (tag, pattern) => tags.set(tag, pattern)})
            },
            recipes(install) {
                install({
                    remove: filter => removals.push({...filter}),
                    shaped(output, rows, key) {
                        assert.deepEqual([...new Set(rows.join('').replaceAll(' ', ''))].sort(), Object.keys(key).sort())
                        assert.ok(Object.values(key).includes('kubejs:brass_utility_assembly'))
                        return {id(id) {
                            assert.ok(!recipes.has(id))
                            recipes.set(id, {output, key})
                        }}
                    }
                })
            }
        }
    })
    assert.deepEqual(removals, [{mod: 'creategeoresonance'}])
    assert.equal(recipes.size, families.length + 2)
    for (const tool of ['seismic_hammer', 'seismic_station']) {
        assert.equal(recipes.get('kubejs:survey/' + tool).output, 'creategeoresonance:' + tool)
    }
    for (const family of families) {
        const def = JSON.parse(raw(`${dir}/${family}.json`))
        const {output, key} = recipes.get('kubejs:survey/' + family)
        assert.equal(output.id, 'creategeoresonance:custom_module')
        assert.equal(output.nbt.GeoModule, 'good_content:' + family)
        assert.equal(def.icon, 'ore_deposits:small_ore_chunk_' + family)
        assert.ok(Object.values(key).includes(def.icon))
        const pattern = tags.get(def.block_tag)
        for (const target of families) {
            for (const prefix of ['ore_deposits:', 'ore_deposits:deepslate_', 'excavated_variants:granite_']) {
                assert.equal(pattern.test(prefix + target), target === family)
            }
            for (const prefix of ['ore_deposits:core_', 'ore_deposits:surface_sample_']) {
                assert.equal(pattern.test(prefix + target), false)
            }
        }
    }
})
