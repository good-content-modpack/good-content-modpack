// Audit-only. Ask the real callbacks which known IDs they target. This is not a
// simulation of modifier order, LootContext or potion NBT. Route availability
// uses the supplied item registry, not an assumed mod inventory.
const fs = require('node:fs')
const vm = require('node:vm')
const inputs = JSON.parse(fs.readFileSync(0, 'utf8'))
const ids = Array.isArray(inputs) ? inputs : inputs.items
const tables = Array.isArray(inputs) ? [] : inputs.tables
const known = new Set(ids)
const policies = { all: [], chest_context: [], overworld_chest: [], conversions: {}, predicates: [], table_rules: [] }
const capture = (scope, rule) => ({
  anyDimension(...dims) {
    if (scope !== 'chest_context' || dims.length !== 1 || dims[0] !== 'minecraft:overworld') {
      throw new Error('Review new dimension filter: ' + scope + ' ' + dims)
    }
    return capture('overworld_chest')
  },
  removeLoot(id) {
    policies[scope].push(id)
    if (rule) rule.removed.push(id)
  },
  replaceLoot(from, to, preserve) {
    policies.conversions[from] = {to, preserve}
    if (rule) rule.conversions[from] = {to, preserve}
  },
  apply(predicate) {
    const body = String(predicate)
    policies.predicates.push(body)
    if (rule) {
      rule.predicates.push(body)
      if (predicate.name === 'bcExpandRawIronBlockLoot') {
        const {from, to, multiplier} = ctx.BC_RAW_IRON_BLOCK_LOOT
        const conversion = {to, multiplier}
        policies.conversions[from] = conversion
        rule.conversions[from] = conversion
      }
    }
  }
})
const ctx = vm.createContext({
  global: {},
  Java: {loadClass: () => ({ITEM: {keySet: () => ({iterator() {
    let i = 0
    return {hasNext: () => i < ids.length, next: () => ids[i++]}
  }})}})},
  Platform: {isLoaded: id => ids.some(item => item.startsWith(id + ':'))},
  JsonIO: {readString: file => fs.readFileSync(file, 'utf8')},
  Item: {exists: id => known.has(id)},
  LootJS: {modifiers: register => register({
    addLootTableModifier(pattern) {
      const exact = typeof pattern === 'string'
      if (!exact && Object.prototype.toString.call(pattern) !== '[object RegExp]') {
        throw new Error('Review new table selector: ' + pattern)
      }
      const matcher = exact ? id => id === pattern : id => { pattern.lastIndex = 0; return pattern.test(id) }
      const rule = {selector: String(pattern), tables: tables.filter(matcher), removed: [], conversions: {}, predicates: []}
      policies.table_rules.push(rule)
      return capture('all', rule)
    },
    addLootTypeModifier: () => capture('chest_context')
  })}
})
const schema = 'kubejs/startup_scripts/policy/00_crafting_policy_schema.js'
vm.runInContext(fs.readFileSync(schema, 'utf8'), ctx, {filename: schema})
for (const script of ['global_loot_progression.js', 'ore_raw_material_loot.js']) {
  const path = 'kubejs/server_scripts/policy/' + script
  vm.runInContext(fs.readFileSync(path, 'utf8'), ctx, {filename: path})
}
policies.potion_predicate = String(ctx.bcIsDisabledPotionDelivery)
process.stdout.write(JSON.stringify(policies))
