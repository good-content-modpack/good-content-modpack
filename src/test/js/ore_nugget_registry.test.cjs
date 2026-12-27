const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const test = require('node:test')
const vm = require('node:vm')

const shipped = require('../../../kubejs/config/ore_products.json')
const script = fs.readFileSync(path.resolve(__dirname, '../../../kubejs/startup_scripts/progression/ore_nuggets.js'), 'utf8')
const expected = ['cadmium', 'titanium', 'osmium', 'thorium', 'tungsten', 'molybdenum'].map(metal => `kubejs:${metal}_nugget`)

function invoke(products, nuclearLoaded) {
    const registry = new Map()
    vm.runInNewContext(script, {
        JsonIO: {readString: file => {
            assert.equal(file, 'kubejs/config/ore_products.json')
            return JSON.stringify(products)
        }},
        Platform: {isLoaded: mod => {
            assert.equal(mod, 'fission_reactors')
            return nuclearLoaded
        }},
        StartupEvents: {registry: (type, action) => {
            assert.equal(type, 'item')
            action({create(id) {
                assert(!registry.has(id), `duplicate registration ${id}`)
                const entry = {tags: []}
                registry.set(id, entry)
                return {
                    displayName(name) {entry.name = name; return this},
                    texture(texture) {entry.texture = texture; return this},
                    color(layer, color) {assert.equal(layer, 0); entry.color = color; return this},
                    tag(tag) {entry.tags.push(tag); return this}
                }
            }})
        }}
    })
    return registry
}

test('all shipped pack-owned nugget IDs and the nuclear tag rule are retained', () => {
    const nuclear = invoke(shipped, true)
    const fallback = invoke(shipped, false)
    assert.deepEqual([...nuclear.keys()], expected)
    assert.deepEqual([...fallback.keys()], expected)
    assert.deepEqual(nuclear.get('kubejs:thorium_nugget').tags, [])
    assert.deepEqual(fallback.get('kubejs:thorium_nugget').tags, ['forge:nuggets', 'forge:nuggets/thorium'])
    for (const [metal, color] of Object.entries(shipped.tints)) {
        assert.equal(nuclear.get(shipped.nuggets[metal]).color, color)
    }
})

test('missing, invalid and extraneous color entries do not change saved registry identities', () => {
    const altered = invoke({...shipped, tints: {thorium: 'invalid', cadmium: '#123abc', copper: '#FFFFFF', unused: '#FFFFFF'}}, true)
    assert.deepEqual([...altered.keys()], expected)
    assert.equal(altered.get('kubejs:cadmium_nugget').color, '#123abc')
    assert.equal(altered.get('kubejs:thorium_nugget').color, '#FF00FF')
    assert.equal(altered.get('kubejs:tungsten_nugget').color, '#FF00FF')
    const noTints = invoke({...shipped, tints: null}, false)
    assert.deepEqual([...noTints.keys()], expected)
    assert(Array.from(noTints.values()).every(entry => entry.color === '#FF00FF'))
})
