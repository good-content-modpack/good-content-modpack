// Run from the pack root. Exercises KubeJS registration, not native tank dispatch.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const read = path => JSON.parse(fs.readFileSync(path, 'utf8'))
const palette = read('kubejs/data/kubejs/tags/items/grout_linings.json').values
const fluids = new Set(), tagged = new Set(), recipes = new Map(), originals = [], addedRecipes = []
const old = 'create:andesite_alloy', alloy = 'tconstruct:seared_brick'
function row(id, data) {
    return {getId: () => id, getType: () => 'minecraft:crafting_shaped', json: JSON.stringify(data), serialize() {}}
}
for (const path of ['crafting/kinetics/shaft', 'cutting/andesite_alloy', 'sequenced_assembly/precision_mechanism']) {
    originals.push(row('create:' + path, read('kubejs/data/create/recipes/' + path + '.json')))
}
const casing = {type: 'create:item_application', ingredients: [{tag:'forge:stripped_logs'}, {item:old}], results:[{item:'create:andesite_casing'}]}
originals.push(row('create:casing', casing))
const queued = row('pack:queued', {})
queued.serialize = () => { queued.json = JSON.stringify({type:'unknown',key:{A:{item:old}},result:{item:old+'_block'}}) }
addedRecipes.push(queued, {...row('pack:retired', casing), removed:true})
const event = {
    forEachRecipe(_, fn) { originals.forEach(fn) }, addedRecipes,
    custom(data) { return {id(id) { assert(!recipes.has(id), id); recipes.set(id, data) }} }
}
function run(path, events) {
    vm.runInNewContext(fs.readFileSync('kubejs/' + path, 'utf8'), {JsonIO:{read}, ...events})
}
run('startup_scripts/progression/refractory_lining_fluids.js', {StartupEvents:{registry(type, fn) {
    assert.equal(type, 'fluid')
    fn({create(name) {
        return {displayName(){return this}, thickTexture(color){assert(Number.isInteger(color)); return this},
            noBucket(){return this}, noBlock(){fluids.add('kubejs:' + name)}}
    }})
}}})
run('server_scripts/progression/refractory_alloy.js', {ServerEvents:{recipes:fn => fn(event), tags(type, fn) {
    if (type === 'fluid') fn({add(tag, fluid) {assert.equal(tag, 'kubejs:molten_linings'); tagged.add(fluid)}})
}}})
assert.deepEqual(tagged, fluids)
assert.equal(fluids.size, palette.length)
for (const source of palette) {
    const suffix = source.replace(':','_')
    const melt = recipes.get('kubejs:refractory/melt/crushed_lining_' + suffix)
    assert.equal(melt.ingredient.item, 'kubejs:crushed_lining_' + suffix)
    assert.equal(melt.result.fluid, 'kubejs:molten_lining_' + suffix)
    assert(fluids.has(melt.result.fluid)); assert.equal(melt.result.amount, 250)
}
const mix = recipes.get('kubejs:refractory/alloy')
assert.equal(mix.inputs.length, 4)
assert.equal(mix.inputs.filter(i => i.tag === 'kubejs:molten_linings' && i.amount === 250).length, 3)
assert.equal(mix.inputs[3].fluid, 'tconstruct:molten_clay'); assert.equal(mix.inputs[3].amount, 250)
assert.equal(mix.result.fluid, 'tconstruct:seared_stone'); assert.equal(mix.result.amount, 750)
for (const r of [...originals, queued]) {
    assert(r.removed); assert(!JSON.stringify(recipes.get(r.getId())).includes('"'+old+'"'))
}
assert(!recipes.has('pack:retired'))
assert.equal(recipes.get('pack:queued').key.A.item, alloy)
assert.equal(recipes.get('pack:queued').result.item, old+'_block')
assert.equal(recipes.get('create:casing').ingredients[1].item, alloy)
for (const branch of recipes.get('create:sequenced_assembly/precision_mechanism').recipes) {
    assert(branch.recipe.results.some(s => s.item === 'minecraft:andesite' && s.chance === 8))
    assert(!branch.recipe.results.some(s => s.item === alloy))
}
for (const lateFailure of ['original', 'queued', 'catalogue']) {
    const first = row('test:first', casing)
    const invalid = row('test:invalid', {type: 'minecraft:crafting_shapeless', result: {item: old}})
    const writes = []
    const originalRecipes = lateFailure === 'original' ? [first, invalid] : [first]
    const lateEvent = {
        forEachRecipe(_, fn) { originalRecipes.forEach(fn) },
        addedRecipes: lateFailure === 'queued' ? [invalid] : [],
        custom(data) { writes.push(data); return {id() {}} }
    }
    let catalogue = {read}
    if (lateFailure === 'catalogue') catalogue = {read() { throw new Error('unreadable linings') }}
    assert.throws(() => run('server_scripts/progression/refractory_alloy.js', {
        JsonIO: catalogue,
        ServerEvents: {recipes: fn => fn(lateEvent), tags() {}}
    }), lateFailure === 'catalogue' ? /unreadable linings/ : /Unexpected Andesite Alloy output/)
    assert(!first.removed, 'first valid consumer must survive a late validation failure')
    assert(!invalid.removed)
    assert.deepEqual(writes, [], 'preflight failure must not install replacements or recovery recipes')
}
{
    const condition = {type:'forge:item_exists', item:old}
    const source = {type:'forge:conditional', recipes:[{conditions:[condition], recipe:{type:'minecraft:crafting_shapeless',
        ingredients:[{type:'forge:nbt', item:old, nbt:{otherItem:old}}], result:{item:'test:device',nbt:{otherItem:old}}}}]}
    const mixed = row('test:metadata_admission',source)
    const metadata = row('test:metadata_only', {type:'minecraft:smelting',conditions:[condition],ingredient:{item:'test:stone'},result:'test:glass'})
    const outputs = new Map()
    run('server_scripts/progression/refractory_alloy.js', {ServerEvents:{tags(){}, recipes: fn=>fn({
        forEachRecipe(_,visit){[mixed,metadata].forEach(visit)},addedRecipes:[],custom:data=>({id:id=>outputs.set(id,data)})
    })}})
    const actual = JSON.parse(JSON.stringify(outputs.get(mixed.getId())))
    assert(mixed.removed && !metadata.removed && !outputs.has(metadata.getId()))
    assert.deepEqual(actual.recipes[0].conditions,[condition])
    assert.deepEqual(actual.recipes[0].recipe.ingredients,[{type:'forge:nbt',item:alloy,nbt:{otherItem:old}}])
    assert.deepEqual(actual.recipes[0].recipe.result,source.recipes[0].recipe.result)
}
console.log('PASS refractory recipe registration, full-plan validation, scrap and', fluids.size, 'lining melts')
