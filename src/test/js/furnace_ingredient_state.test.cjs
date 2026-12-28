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
            if (refused === 'quiet') return {json:null,id() { assert.fail('must not stage an errored recipe') }}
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
            return {itemIds: ['minecraft:' + value.split('/')[1] + '_nugget']}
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
    for (const refusal of [true,'quiet']) {
        const {original, installed} = simulate(recipe('minecraft:smelting', {item: 'minecraft:raw_iron'}), refusal)
        assert.equal(original.removed, false)
        assert.equal(String(original.json.get('result').getAsString()), 'minecraft:iron_ingot')
        assert.deepEqual(installed, [])
    }
})

test('both cooking serializers normalize vanilla shorthand and price native Nether gold ore', () => {
    for (const type of ['minecraft:smelting', 'minecraft:blasting']) {
        for (const ns of ['', 'minecraft:']) for (const path of ['gold_ore', 'deepslate_gold_ore', 'nether_gold_ore', 'raw_gold']) {
            const data = {...recipe(type, {item: ns + path}), result: ns + 'gold_ingot'}
            const {original, installed} = simulate(data)
            assert.equal(original.removed, true)
            assert.deepEqual(installed[0][1], {...data, result: {item: 'minecraft:gold_nugget', count: 4}})
        }
        for (const [input, result] of [['test:nether_gold_ore', 'gold_ingot'], ['gold_ore', 'bad:part:gold_ingot'],
                                       ['bad:part:gold_ore', 'gold_ingot']]) {
            const data = {...recipe(type, {item: input}), result}
            const {original, installed} = simulate(data)
            assert.equal(original.removed, false)
            assert.deepEqual(installed, [])
        }
    }
})

test('only homogeneous alternatives use a single nugget yield', () => {
    const raw = {item: 'minecraft:raw_iron'}, block = {item: 'minecraft:raw_iron_block'}
    for (const alternatives of [[raw, block], [block, raw], [raw, {item: 'minecraft:stone'}],
                               [{item: 'minecraft:stone'}, raw], [raw, [block]], []]) {
        const {original, installed} = simulate(recipe('minecraft:smelting', alternatives))
        assert.equal(original.removed, false)
        assert.deepEqual(installed, [])
    }
    const {installed} = simulate(recipe('minecraft:smelting', [block, {tag: 'forge:storage_blocks/raw_iron'}]))
    assert.deepEqual(installed[0][1].result, {item: 'minecraft:iron_nugget', count: 36})
})