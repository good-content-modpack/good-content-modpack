#!/usr/bin/env node

const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const root = path.resolve(__dirname, '..')
const inventory = require('./formal_magic_glyph_inventory.json')
const validation = fs.readFileSync(path.join(root, 'kubejs/startup_scripts/policy/01_formal_magic_schema.js'), 'utf8')
const binding = {}
vm.runInNewContext(validation, { global: binding }, {filename:'01_formal_magic_schema.js'})

function validateCatalogue(contract) {
  const actual = binding.bcValidateFormalMagic(contract)
  for (const [group, count] of [['obtainable',105],['quarantined',3]]) {
    const expected = new Set(inventory[group])
    if (expected.size !== count || inventory[group].length !== count) {
      throw new Error(`invalid independent ${group} inventory`)
    }
    const recorded = new Set(actual[group])
    const missing = [...expected].filter(id => !recorded.has(id)).sort()
    const extra = [...recorded].filter(id => !expected.has(id)).sort()
    if (missing.length || extra.length) {
      throw new Error(`${group} glyph IDs differ from the reviewed inventory; missing: ${missing.join(', ')}; extra: ${extra.join(', ')}`)
    }
  }
  return actual
}

if (require.main === module) {
  try {
    const contract = JSON.parse(fs.readFileSync(path.join(root, 'kubejs/config/formal_magic_domains.json'), 'utf8'))
    const {obtainable,quarantined} = validateCatalogue(contract)
    console.log(`formal magic provenance: PASS (${obtainable.length} obtainable, ${quarantined.length} quarantined, ${obtainable.length + quarantined.length} total)`)
  } catch (error) {
    console.error(error.message)
    process.exitCode = 1
  }
}
module.exports = {validateCatalogue}
