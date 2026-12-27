// Source-level recipe contract; no claim that this exercises Forge assembly.
const { test } = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')

const scripts = path.resolve(__dirname, '../../../kubejs/server_scripts')
function load(absent = new Set()) {
  const recipes = [], removals = []
  const copy = value => JSON.parse(JSON.stringify(value))
  const register = recipe => ({ id(id) { recipes.push([id, copy(recipe)]) } })
  const event = {
    custom: register,
    shaped(output, pattern, key) { return register({ type: 'minecraft:crafting_shaped', output, pattern, key }) },
    remove(filter) { removals.push(copy(filter)) }
  }
  const context = vm.createContext({ global: {}, Item: { exists: id => !absent.has(id) },
    console: { info() {} }, ServerEvents: { recipes(callback) { callback(event) } } })
  for (const file of ['utility/10_recipe_surface_helpers.js',
    'compat/retained/refactor__balance__110_extreme_y_band_reward_gates.js']) {
    vm.runInContext(fs.readFileSync(path.join(scripts, file), 'utf8'), context, { filename: file })
  }
  return { recipes, removals }
}

const target = kind => `sophisticatedstorage:netherite_${kind}`
test('Netherite chest and barrel consume the original bill through native tier assembly', () => {
  const { recipes, removals } = load()
  for (const kind of ['chest', 'barrel']) {
    assert.deepEqual(removals.filter(row => row.output === target(kind)), [{ output: target(kind) }])
    assert.deepEqual(recipes.filter(([, r]) => (r.result?.item || r.output) === target(kind)), [[
      `kubejs:extreme_y_rewards/lava_depths/netherite_${kind}`, {
        type: 'sophisticatedstorage:storage_tier_upgrade',
        pattern: ['IDI', 'OCO', 'IDI'],
        key: { I: { item: 'kubejs:titanium_thermal_plate' }, D: { item: 'minecraft:netherite_scrap' },
          O: { item: 'kubejs:soulstone_carbon_matrix' }, C: { item: `sophisticatedstorage:diamond_${kind}` } },
        result: { item: target(kind) }
      }
    ]])
  }
})

test('missing native or payment items do not remove the existing storage route', () => {
  for (const missing of ['sophisticatedstorage:diamond_chest', target('chest'), 'kubejs:soulstone_carbon_matrix']) {
    const { recipes, removals } = load(new Set([missing]))
    assert.ok(!recipes.some(([, r]) => (r.result?.item || r.output) === target('chest')), missing)
    assert.ok(!removals.some(row => row.output === target('chest')), missing)
  }
})
