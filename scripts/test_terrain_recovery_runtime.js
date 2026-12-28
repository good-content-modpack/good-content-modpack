// Loader-free regression for the retired chemistry audit. Runtime registry and
// actual RecipeManager behavior still require the exact-artifact Minecraft gate.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const root = path.resolve(__dirname, '..')
const source = fs.readFileSync(path.join(root, 'kubejs/server_scripts/processing/terrain_recovery.js'), 'utf8')
const catalogue = JSON.parse(fs.readFileSync(path.join(root, 'kubejs/config/terrain_recovery.json'), 'utf8'))

function load(data, {installed = [], removed = [], missing, changed, wrongRemoval, queued = []} = {}) {
    const event = {
        addedRecipes: queued,
        remove(selector) { removed.push(selector) },
        forEachRecipe(selector, callback) {
            const spec = data.recycling_exclusions.find(entry => entry.id === selector.id)
            if (spec && spec.id !== missing) callback({json: JSON.stringify({
                type: 'create:crushing', ingredients: [spec.id === changed ? {tag: spec.tag, type: 'forge:custom'} : {tag: spec.tag}],
                results: [{item: 'minecraft:gravel'}]
            })})
            const exact = data.remove_recipes.find(entry => entry.id === selector.id && entry.id.startsWith('create:'))
            if (exact) callback({serialize(){},json: JSON.stringify({type:'create:crushing',ingredients:[
                {item: exact.id === wrongRemoval ? 'minecraft:unrelated' : exact.input}]})})
        },
        custom(recipe) { return {id(id) { installed.push({id, recipe}) }} }
    }
    vm.runInNewContext(source, {
        ServerEvents: {recipes(callback) { callback(event) }},
        JsonIO: {readString() { return JSON.stringify(data) }},
        Item: {exists() { return true }}, // Item registry is checked in Minecraft, not simulated here.
        console: {info() {}}
    }, {filename: 'terrain_recovery.js', timeout: 3000})
    return {installed, removed}
}

assert.ok(!Object.hasOwn(catalogue, 'chemistry_audit'), 'retired Chemlib audit must remain absent')
const {installed} = load(catalogue)
assert.equal(installed.length, catalogue.entries.length + catalogue.recycling_exclusions.length)
const nitrate = installed.flatMap(({id, recipe}) => recipe.results
    .filter(output => output.item === 'bloodmagic:saltpeter')
    .map(output => [id, output.count, output.chance]))
assert.deepEqual(nitrate, [
    ['kubejs:terrain_recovery/sifting/alexscaves/guano_block', 1, 1 / 64],
    ['kubejs:terrain_recovery/crushing/alexscaves/guanostone', 1, 1 / 64]
])
const unexpected = structuredClone(catalogue)
unexpected.profiles.guano.chemical[0].item = 'minecraft:diamond'
assert.throws(() => load(unexpected), /invalid chemical output guano/,
    'removed or unknown chemistry must not silently pass')
for (const name of ['quartzite', 'guano']) {
    const poisoned = structuredClone(catalogue)
    poisoned.physical_units['bloodmagic:saltpeter'] = 1
    poisoned.profiles[name].physical[0].item = 'bloodmagic:saltpeter'
    const installed = [], removed = []
    assert.throws(() => load(poisoned, {installed, removed}), new RegExp('chemical-only output in physical profile ' + name))
    assert.deepEqual(installed, [])
    assert.deepEqual(removed, [])
}
const later = catalogue.recycling_exclusions[1].id
for (const [fault, expected] of [[{missing: later}, /missing required recycling recipe/], [{changed: later}, /unexpected recycling recipe/]]) {
    const installed = [], removed = []
    assert.throws(() => load(catalogue, {installed, removed, ...fault}), expected)
    assert.deepEqual(installed, [], 'first valid recycling change must remain staged until the later recipe validates')
    assert.deepEqual(removed, [], 'failed recycling lookup must leave all native originals intact')
}
const pending = catalogue.remove_recipes.find(entry => entry.id.startsWith('kubejs:sifting/'))
function sifting(input) {
    return {removed:false,getId:()=>pending.id,serialize(){},json:JSON.stringify({type:'createsifter:sifting',
        ingredients:[{item:input},{item:'createsifter:brass_mesh'}]})}
}
const validQueued = sifting(pending.input)
load(catalogue, {queued:[validQueued]})
assert(validQueued.removed)
for (const fault of [{wrongRemoval: catalogue.remove_recipes.find(entry => entry.id.startsWith('create:')).id},
                     {queued: [sifting('minecraft:unrelated')]}]) {
    const installed = [], removed = []
    assert.throws(() => load(catalogue,{installed, removed, ...fault}), /unexpected exact removal input/)
    assert.deepEqual(installed, [])
    assert.deepEqual(removed, [])
    if (fault.queued) assert.equal(fault.queued[0].removed,false)
}
console.log('PASS terrain recovery: retains native recipes on failed later validation and preserves reviewed saltpeter bonuses')
