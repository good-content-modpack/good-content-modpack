// node scripts/test_tacz_machine_recipes.js
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const root = path.resolve(__dirname, '../kubejs/server_scripts')
const table = 'tacz:gun_smith_table_crafting'
const machine = 'pneumaticcraft:pressure_chamber'
const native = new Map()
const installed = new Map()
const handlers = []
const caps = {'minecraft:ender_pearl': 16, 'minecraft:diamond_sword': 1}
const ctx = { console, Platform: { isLoaded: () => true }, ServerEvents: { recipes: fn => handlers.push(fn) },
    Item: {exists: id => id !== 'test:missing', of: id => ({getMaxStackSize: () => caps[id] || 64})},
    Ingredient: {of: tag => ({itemIds: tag === '#test:empty' ? [] : tag === '#test:mixed' ? ['test:stackable', 'minecraft:ender_pearl'] : ['test:stackable']})}
}
ctx.global = ctx
vm.createContext(ctx)
for (const name of ['utility/10_recipe_surface_helpers.js', 'compat/retained/refactor__balance__171_tacz_manufacturing_gates.js',
    'compat/retained/refactor__balance__174_tacz_turrets_electrical_gate.js']) {
    vm.runInContext(fs.readFileSync(path.join(root, name), 'utf8'), ctx, { filename: name })
}
function sample(id, materials, result, conditions) {
    native.set(id, { type: table, materials, result, conditions })
}
function bill(kind, id, count) { return { item: { [kind]: id }, count } }
sample('tacz:gun/ak47', [bill('tag', 'forge:ingots/iron', 70)], { type: 'gun', id: 'tacz:ak47', attachments: { stock: 'tacz:stock' } })
for (const variant of ['first', 'second']) {
    sample(`tacz:ammo/${variant}`, [bill('tag', 'forge:ingots/copper', 10)], { type: 'ammo', id: `tacz:${variant}`, count: 50 })
}
sample('immersive_armorer:gun/upgrade', [{ count: 2, item: { type: 'forge:partial_nbt', item: 'tacz:modern_kinetic_gun', nbt: { GunId: 'immersive_armorer:base' } } }],
    { type: 'gun', id: 'immersive_armorer:upgrade' })
sample('applied_armorer:gun/test', [bill('item', 'minecraft:diamond', 1)], { type: 'gun', id: 'applied_armorer:test' })
sample('create_armorer:attachments/muzzle_refit_lava_perfusion_bottle', [bill('item', 'minecraft:lava_bucket', 2), bill('item', 'minecraft:andesite', 4)],
    { type: 'attachment', id: 'create_armorer:muzzle_refit_lava_perfusion_bottle' })
sample('tacz:misc/blood_strike_1', [], { type: 'custom', item: { item: 'minecraft:painting' } })
sample('tacz:misc/custom', [bill('item', 'minecraft:ender_pearl', 17), bill('item', 'minecraft:diamond_sword', 2)],
    {type:'custom', item:{item:'immersive_armorer:custom_fixture',count:3,nbt:{Fixture:{level:2}}}})
for (const [kind, leaves] of [['forest', 'minecraft:leaves'], ['oak', 'minecraft:oak_leaves']]) {
    sample(`tacz_turrets:${kind}_camo`, [bill('item', 'minecraft:paper', 2), bill('tag', leaves, 4), bill('item', 'minecraft:green_dye', 1)],
        { type: 'custom', item: { item: `tacz_turrets:${kind}_camo` } })
}
sample('tacz_turrets:modern_turret', [bill('tag', 'forge:ingots/iron', 32)], { type: 'custom', item: { item: 'tacz_turrets:modern_turret' } },
    [{ type: 'tacz_turrets:turret_enabled', turret: 'modern' }])
native.set('tacz:gold_ammo_box', { type: 'minecraft:crafting_shaped', pattern: ['A'], key: { A: { item: 'minecraft:gold_ingot' } },
    result: { item: 'tacz:ammo_box', nbt: { Level: 1 } } })
native.set('tacz_turrets:turret_workbench', { type: 'minecraft:crafting_shaped' })

function matches(filter, id, json) {
    return (!filter.id || filter.id === id) && (!filter.type || filter.type === json.type) && (!filter.not || !matches(filter.not, id, json))
}
const event = {
    forEachRecipe(filter, fn) { for (const [id, json] of native) if (matches(filter, id, json)) fn({ getId: () => id, serialize() {}, json: JSON.stringify(json) }) },
    remove(filter) { for (const [id, json] of native) if (matches(filter, id, json)) native.delete(id) },
    custom(json) { return { id(id) { assert(!installed.has(id)); installed.set(id, JSON.parse(JSON.stringify(json))) } } }
}
handlers.forEach(fn => fn(event))
assert.deepEqual([...native.keys()], ['tacz:misc/blood_strike_1'])
for (const [id, data] of installed) {
    if (id.startsWith('kubejs:tacz/orders/')) {
        assert.equal(data.type, table)
        assert.equal(data.result.group, 'tacz:misc')
        assert.equal(data.result.item.item, 'minecraft:paper')
        assert.equal(data.result.item.nbt.TaCZWorkPhase, 0)
        assert.match(data.result.item.nbt.TaCZWorkBill, /^v1:/)
    } else {
        assert.equal(data.type, machine)
        assert(data.inputs.every(x => !x.count || x.count <= 64))
    }
}
const get = id => installed.get('kubejs:tacz/pressure/' + id)
const gunStage1 = get('tacz/gun/ak47')
const gunStage2 = get('tacz/gun/ak47/stage_2')
assert.deepEqual(gunStage2.results[0].nbt, { GunId: 'tacz:ak47', GunFireMode: 'AUTO', GunCurrentAmmoCount: 0, HasBulletInBarrel: false,
    AttachmentSTOCK: { id: 'tacz:attachment', Count: 1, tag: { AttachmentId: 'tacz:stock' } } })
assert.equal(gunStage1.inputs.find(x => x.item === 'create:iron_sheet').count, 64)
assert.equal(gunStage2.inputs.find(x => x.item === 'create:iron_sheet').count, 6)
assert(gunStage1.inputs.some(x => x.item === 'create:brass_casing'))
assert.equal(gunStage1.results[0].item, 'minecraft:paper')
assert.equal(gunStage1.results[0].nbt.TaCZWorkPhase, gunStage2.inputs[0].nbt.TaCZWorkPhase)
assert.equal(gunStage1.results[0].nbt.TaCZWorkBill, gunStage2.inputs[0].nbt.TaCZWorkBill)
assert.equal(gunStage1.inputs[0].nbt.TaCZWorkBill, undefined) // unpaid legacy phase pays the full current first bill
assert.notDeepEqual(get('tacz/ammo/first').inputs[0].nbt, get('tacz/ammo/second').inputs[0].nbt)
assert.equal(get('tacz/ammo/first').results[0].count, 50)
const upgrade = get('immersive_armorer/gun/upgrade')
assert.equal(upgrade.pressure, 3.5)
assert(upgrade.inputs.some(x => x.item === 'kubejs:electrical_instrumentation_module'))
assert.equal(upgrade.inputs.filter(x => x.type === 'forge:partial_nbt' && x.nbt.GunId === 'immersive_armorer:base').length, 2)
assert(get('applied_armorer/gun/test').inputs.some(x => x.item === 'kubejs:ae_logic_package'))
assert.equal(get('applied_armorer/ammo/melee').results[0].nbt.AmmoId, 'applied_armorer:melee')
assert.equal(get('tacz/gold_ammo_box').results[0].nbt.Level, 1)
assert.equal(get('tacz/ammo_workbench').results[0].nbt.BlockId, 'tacz:ammo_workbench')
assert.equal(installed.get('kubejs:tacz_turrets/electrical_turret').results[0].nbt.BlockId, 'tacz_turrets:turret_workbench')
assert.equal(get('tacz_turrets/modern_turret').conditions[0].turret, 'modern')
assert.notDeepEqual(get('tacz_turrets/forest_camo').inputs[0].nbt, get('tacz_turrets/oak_camo').inputs[0].nbt)
assert.equal(get('tacz_turrets/forest_camo').inputs.filter(x => x.item === 'minecraft:paper').length, 1)
const bottle = get('create_armorer/attachments/muzzle_refit_lava_perfusion_bottle')
assert.deepEqual(bottle.inputs.filter(x => x.item === 'minecraft:lava_bucket'), [{ item: 'minecraft:lava_bucket' }, { item: 'minecraft:lava_bucket' }])
assert.equal(bottle.inputs.find(x => x.item === 'minecraft:andesite_slab').count, 8)
const custom = get('tacz/misc/custom')
const custom2 = get('tacz/misc/custom/stage_2')
assert.equal(custom.pressure, 3.5)
assert(custom.inputs.some(x => x.item === 'kubejs:electrical_instrumentation_module'))
assert.equal(custom.inputs.find(x => x.item === 'minecraft:ender_pearl').count, 16)
assert.equal(custom2.inputs.find(x => x.item === 'minecraft:ender_pearl').count, 1)
assert([custom, custom2].every(step => step.inputs.find(x => x.item === 'minecraft:diamond_sword').count === 1))
assert.deepEqual(custom2.results[0], {item:'immersive_armorer:custom_fixture',count:3,nbt:{Fixture:{level:2}}})
const plan = (materials, gate = 'create:brass_casing') => ctx.bcTaczPressureRecipes('tacz:gun/fixture',
    {item:'test:fixture'}, materials, gate)
const original = plan([bill('tag','test:mixed',10), bill('tag','test:mixed',7)])
assert.equal(original.recipes[0].inputs.find(x => x.tag === 'test:mixed').count, 16)
assert.equal(original.recipes[1].inputs.find(x => x.tag === 'test:mixed').count, 1)
assert.equal(original.bill, plan([bill('tag','test:mixed',17)]).bill)
const paid = original.recipes[0].results[0].nbt
const matchesPartial = (selector, stack) => Object.entries(selector).every(([key,v]) => stack[key] === v)
assert(matchesPartial(original.recipes[1].inputs[0].nbt,paid))
assert(!matchesPartial(plan([bill('tag','test:mixed',18)]).recipes[1].inputs[0].nbt,paid))
assert(!matchesPartial(plan([bill('tag','test:mixed',17)],'kubejs:ae_logic_package').recipes[1].inputs[0].nbt,paid))
assert(!matchesPartial(original.recipes[1].inputs[0].nbt,{TaCZWorkOrder:'tacz:gun/fixture', TaCZWorkPhase:1}))
assert.equal(plan([bill('tag','test:mixed',12)]).recipes.length,1) // old paid order is not consumed by that plan
for (const count of ['8', true, null, 2.5, -1, Infinity]) {
    assert.throws(() => plan([bill('item','test:stackable',8),bill('item','test:stackable',count)]), /Invalid TaCZ count/)
}
assert.throws(() => plan([bill('tag','test:empty',1)]), /No admitted TaCZ material/)
assert.throws(() => plan([bill('item','test:missing',1)]), /Missing TaCZ material/)
const loot = JSON.parse(fs.readFileSync(path.join(root, '../data/forge/loot_modifiers/global_loot_modifiers.json'), 'utf8'))
assert(loot.replace && !loot.entries.includes('tacz:loot_table_injector'))
for (const fault of ['provider','bill','serializer']) {
    const first = {type:table,materials:[bill('item','minecraft:clay_ball',2)],result:{type:'ammo',id:'tacz:fixture_a'}}
    const later = {type:table,materials:[bill('item','minecraft:clay_ball',fault === 'bill' ? -1 : 2)],result:{type:'ammo',id:'tacz:fixture_z'}}
    const keep = {type:table,result:{type:'custom',item:{item:'minecraft:painting'}}}
    const input = new Map([['tacz:ammo/fixture_a',first],['tacz:ammo/fixture_z',later],['tacz:misc/blood_strike_1',keep]])
    const staged = [], events = []
    ctx.Platform = {isLoaded: mod => fault !== 'provider' || mod !== 'pneumaticcraft'}
    const exercise = {
        forEachRecipe(filter, callback) { for (const [id,data] of input) if (matches(filter,id,data)) {
            events.push('inspect'); callback({getId:()=>id,json:JSON.stringify(data),serialize(){}})
        } },
        remove(filter) { events.push('remove'); for (const [id,data] of input) if (matches(filter,id,data)) input.delete(id) },
        custom(data) {
            events.push('register')
            if (fault === 'serializer' && data.result?.item?.nbt?.TaCZWorkOrder === 'tacz:ammo/fixture_z') return {json:null}
            const recipe = {removed:false,id(id){this.name=id}}
            staged.push(recipe)
            return recipe
        }
    }
    assert.throws(() => handlers[0](exercise), /incomplete installed equipment chain/)
    assert.deepEqual([...input.keys()], ['tacz:misc/blood_strike_1'])
    assert(staged.every(recipe=>recipe.removed))
    if (fault === 'bill') assert.deepEqual(events,['inspect','inspect','remove'])
    if (fault === 'provider') assert.deepEqual(events,['remove'])
    if (fault === 'serializer') assert(staged.length > 0)
}
console.log('TaCZ machine recipe tests passed')
