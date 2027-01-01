const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')

function install() {
  const row = id => ({getId: () => id, removed: false})
  const originals = ['exposure:camera', 'exposure:lightroom', 'exposure:color_film_developing',
    'create:sequenced_assembly/color_film_developing', 'create:sequenced_assembly/high_sensitivity_color_film_developing'].map(row)
  const queued = [row('exposure:camera'), row('exposure:black_and_white_film')]
  const untouched = ['exposure:album', 'exposure:black_and_white_film_developing',
    'create:sequenced_assembly/black_and_white_film_developing'].map(row)
  const out = new Map()
  const event = {
    forEachRecipe(filter, fn) {
      for (const r of originals.concat(untouched)) {
        if (filter.mod ? r.getId().startsWith(filter.mod + ':') : r.getId().startsWith('create:')) fn(r)
      }
    },
    addedRecipes: queued,
    custom(data) { return { id(id) { assert.ok(!out.has(id)); out.set(id, JSON.parse(JSON.stringify(data))) } } }
  }
  const script = path.resolve(__dirname, '../../../kubejs/server_scripts/progression/photography.js')
  vm.runInNewContext(fs.readFileSync(script,'utf8'), {ServerEvents: {recipes: fn => fn(event)}})
  assert.ok([...originals, ...queued].every(r => r.removed))
  assert.ok(untouched.every(r => !r.removed))
  return out
}

test('industrial camera and film have mechanical routes without pneumatic prerequisites', () => {
  const out = install()
  for (const id of ['camera', 'lightroom']) assert.equal(out.get('exposure:' + id).type, 'create:mechanical_crafting')
  for (const prefix of ['', 'high_sensitivity_']) for (const color of [false, true]) {
    const id = prefix + (color ? 'color' : 'black_and_white') + '_film'
    for (const plastic of [false, true]) {
      const recipe = out.get((plastic ? 'kubejs:photography/plastic_' : 'exposure:') + id)
      assert.equal(recipe.type, 'create:mechanical_crafting')
      assert.equal(recipe.result.item, 'exposure:' + id)
      assert.equal(recipe.result.count, plastic ? 4 : 1)
      const bill = recipe.pattern.join('').replaceAll(' ','').split('').map(s => recipe.key[s].item)
      assert.ok(bill.includes('occultism:silver_dust'))
      assert.equal(recipe.key.A.item, prefix ? 'minecraft:prismarine_crystals' : 'minecraft:bone_meal')
      assert.equal(recipe.key.F.item, plastic ? 'pneumaticcraft:plastic' : 'minecraft:dried_kelp')
      assert.equal(bill.includes('pneumaticcraft:plastic'), plastic)
      assert.equal(bill.includes('create:polished_rose_quartz'), color)
      assert.ok(!bill.some(i => i.startsWith('exposure:')))
    }
  }
})

test('color development preserves native transfer paths and never uses brewed potions', () => {
  const out = install()
  const manual = out.get('exposure:color_film_developing')
  assert.equal(manual.type, 'exposure:film_developing')
  assert.equal(manual.film.tag, 'exposure:color_film_rolls')
  assert.equal(manual.ingredients[1].item, 'fruitsdelight:lemon')
  for (const i of [0,2]) assert.ok(manual.ingredients[i].every(v => /"(minecraft:)?water"/.test(v.nbt)))
  for (const prefix of ['', 'high_sensitivity_']) {
    const recipe = out.get('create:sequenced_assembly/' + prefix + 'color_film_developing')
    assert.equal(recipe.ingredient.item, 'exposure:' + prefix + 'color_film')
    assert.deepEqual(recipe.transitionalItem, recipe.ingredient)
    assert.deepEqual(recipe.results, [manual.result])
    assert.deepEqual(recipe.sequence.map(step => step.ingredients[1].fluid), ['minecraft:water','water_collection:lemon_juice','minecraft:water'])
    for (const step of recipe.sequence) {
      assert.equal(step.type, 'create:filling')
      assert.deepEqual(step.ingredients[0], recipe.ingredient)
      assert.equal(step.ingredients[1].amount, 250)
      assert.deepEqual(step.results, [recipe.ingredient])
    }
  }
})
