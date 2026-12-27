const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const source = readFileSync(resolve(__dirname, '../../../kubejs/server_scripts/compat/reviewed/furnace_policy.js'), 'utf8')

function gson(value) {
    return {
        isJsonArray: () => Array.isArray(value),
        isJsonObject: () => value !== null && typeof value === 'object' && !Array.isArray(value),
        isJsonPrimitive: () => typeof value === 'string',
        getAsJsonArray: () => ({size: () => value.length, get: i => gson(value[i])}),
        getAsJsonObject: () => gson(value),
        has: key => Object.hasOwn(value, key),
        get: key => gson(value[key]),
        getAsString: () => String(value),
        toString: () => JSON.stringify(value)
    }
}
function recipe(type, ingredient) {
    return {type, ingredient, result: 'minecraft:iron_ingot', experience: 0.7, cookingtime: 144,
        group: 'test_metals', category: 'blocks', 'forge:conditions': [{type: 'forge:item_exists', item: 'minecraft:raw_iron'}]}
}
function simulate(data, refused = false) {
    const original = {json: gson(data), getId: () => 'test:native_iron', removed: false}
    const installed = []
    const event = {
        forEachRecipe({type}, callback) { if (data.type === type) callback(original) },
        remove({id}) { assert.equal(id, 'minecraft:glass') },
        custom(replacement) {
            return {id(id) {
                if (refused) throw new Error('test serializer refusal')
                installed.push([id, JSON.parse(JSON.stringify(replacement))])
            }}
        },
        smelting(out) {
            assert.equal(out, 'minecraft:glass')
            return {xp() { return this }, cookingTime() { return this }, id() {}}
        }
    }
    vm.runInNewContext(source, {
        ServerEvents: {recipes: callback => callback(event)},
        Ingredient: {of(value) {
            assert.match(value, /^#(?:forge|c):nuggets\//)
            return {itemIds: ['minecraft:iron_nugget']}
        }},
        console: {log() {}}
    })
    return {original, installed}
}

test('strict NBT and nested alternatives survive with native cooking metadata unchanged', () => {
    const exact = {type: 'forge:nbt', item: 'minecraft:raw_iron', nbt: {fixture: 'required'}}
    const alternatives = [exact, {type: 'forge:difference', base: {tag: 'forge:ores/iron'}, subtracted: {item: 'minecraft:iron_ore'}}]
    for (const data of [recipe('minecraft:smelting', exact), recipe('minecraft:blasting', alternatives)]) {
        const {original, installed} = simulate(data)
        assert.equal(original.removed, true)
        assert.deepEqual(installed, [['test:native_iron', {...data, result: {item: 'minecraft:iron_nugget', count: 4}}]])
    }
})

test('rejected replacement does not retire the original cooking recipe', () => {
    const {original, installed} = simulate(recipe('minecraft:smelting', {item: 'minecraft:raw_iron'}), true)
    assert.equal(original.removed, false)
    assert.deepEqual(installed, [])
})