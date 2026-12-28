const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const root = resolve(__dirname, '../../..')
const script = file => readFileSync(resolve(root, file), 'utf8')
const stack = (id, count = 1, capacity = 64) => ({id, count, getMaxStackSize: () => capacity, isEmpty: () => count < 1})
class JavaList {
    constructor(items = []) { this.items = Array.from(items) }
    size() { return this.items.length }
    get(index) { return this.items[index] }
    set(index, value) { this.items[index] = value }
    add(value) { this.items.push(value) }
}

const rawIron = 'minecraft:raw_iron', rawBlock = rawIron + '_block'
const smallTin = 'ore_deposits:small_ore_chunk_tin_quartz'
test('raw iron storage reward exactly matches nine loose payments and keeps placed storage and Silk Touch drops', () => {
    function evaluate(table, items, installed = true) {
        const modifiers = []
        vm.runInNewContext(script('kubejs/server_scripts/policy/ore_raw_material_loot.js'), {
            Item: {exists: id => installed || id !== smallTin, of: stack},
            LootJS: {modifiers: fn => fn({addLootTableModifier(pattern) {
                const rules = {pattern, actions: []}
                modifiers.push(rules)
                return {replaceLoot(from, to) { rules.actions.push(ctx => {
                    ctx.getLoot().items = ctx.getLoot().items.map(row => row.id === from ? stack(to, row.count) : row)
                }) }, apply(fn) { rules.actions.push(fn) }}
            }})}
        })
        const loot = new JavaList(items)
        for (const {pattern, actions} of modifiers) if (pattern.test(table)) for (const apply of actions) apply({getLoot:() => loot})
        return loot.items.map(row => [row.id, row.count])
    }
    const table = 'test:chests/reward'
    assert.deepEqual(evaluate(table, [stack(rawBlock)]), evaluate(table, [stack(rawIron, 9)]))
    assert.deepEqual(evaluate(table, [stack(rawBlock, 8), stack('minecraft:bread')]), [[smallTin,64], ['minecraft:bread',1], [smallTin,8]])
    assert.deepEqual(evaluate(table, [stack(rawBlock)], false), [[rawBlock,1]])
    assert.deepEqual(evaluate('minecraft:blocks/raw_iron_block', [stack(rawBlock)]), [[rawBlock,1]])
    assert.deepEqual(evaluate('minecraft:blocks/iron_ore', [stack('minecraft:iron_ore')]), [['minecraft:iron_ore',1]])
    assert.match(script('kubejs/server_scripts/policy/ore_raw_material_recipes.js'), /9x ore_deposits:small_ore_chunk_tin_quartz/)
})

test('the full rewards chain shares available physical slots but does not guess a capacity for unbounded rolls', () => {
    const source = script('scripts/loot/rewards.js.in')
        .replace('@assignments@', `
            const fieldTools = ['fixture:basic_tool']
            event.addLootTableModifier('fixture:root').apply(ctx => roll(ctx, 1, 1, [['fixture:theme', 1, 1, 1]]))
            fieldSite('fixture:root', fieldTools, 1, 1, 1)
            event.addLootTableModifier('fixture:root').apply(generalEquipment(1))
            event.addLootTableModifier('fixture:root').apply(localSupply('bowl', 1))`)
        .replace('@drinks@', "'fixture:drink'").replace('@drink_chance@','1')
        .replace('@general@', "event.addLootTableModifier('fixture:root').apply(addDrink)")
    const rules = []
    vm.runInNewContext(source, {
        Item: {of: (id, count) => stack(id,count), exists: () => true},
        Java: {loadClass: name => name === 'java.util.ArrayList' ? JavaList : {
            prepare: () => true, isOverworld: () => true, tool: (_random,id) => stack(id),
            part: () => stack('fixture:field-part'), reagent: () => stack('fixture:reagent'),
            addGeneralParts(_random,_rate,loot) { for (let i=0; i<4; i++) loot.add(stack('fixture:extra-part')) }
        }},
        LootJS: {modifiers: fn => fn({addLootTableModifier: () => ({apply: apply => rules.push(apply)})})}
    })
    function roll(items, knownCapacity) {
        const loot = new JavaList(items)
        const level = {hasChunkAt: () => true, getBlockEntity: () => knownCapacity === null ? null : ({getContainerSize:() => knownCapacity})}
        const ctx = {getLoot: () => loot, getLevel: () => level, getBlockPos: () => ({}), getEntity: () => null,
            getType: () => 'CHEST', getRandom: () => ({nextFloat: () => 0, nextInt: () => 0})}
        for (const action of rules) action(ctx)
        assert.deepEqual(loot.items.slice(0,items.length), items, 'the budget never removes or mutates originals')
        return loot.items.slice(items.length)
    }
    const originals = n => Array.from({length:n}, (_,i) => stack('fixture:base_' + i))
    assert.deepEqual(roll(originals(26),27).map(s => s.id), ['fixture:theme'])
    assert.deepEqual(roll(originals(27),27), [])
    assert.deepEqual(roll([...originals(25), stack('fixture:split', 65)],27), [])
    assert.equal(roll(originals(17),27).length,10)
    const unbounded = roll(originals(27), null).map(s => s.id)
    assert(unbounded.includes('fixture:field-part') && unbounded.includes('fixture:extra-part') && unbounded.includes('fixture:drink'))
})
