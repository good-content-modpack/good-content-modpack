const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const read = file => fs.readFileSync(path.resolve(__dirname, '../../../', file), 'utf8')

for (const fitted of [true, false]) {
    test(`pneumatic workshop with Manufacturing ${fitted ? 'on' : 'off'}`, () => {
        const recipes = new Map(), pressures = new Map()
        const event = {
            remove() {},
            custom: recipe => ({ id: id => recipes.set(id, recipe) }),
            shaped: (result, pattern, key) => event.custom({ result, pattern, key })
        }
        const context = {
            Platform: { isLoaded: mod => fitted && mod === 'machine_parts' },
            ServerEvents: { recipes: register => register(event) },
            global: { bcPncrPressure: (_, id, output, count, bar) => pressures.set(output, bar) }
        }
        for (const script of ['40_thermal_pressure', '81_pneumaticcraft_progression']) {
            vm.runInNewContext(read(`kubejs/server_scripts/progression/${script}.js`), context)
        }
        for (const output of ['assembly_controller', 'drone']) {
            assert.equal(pressures.get(`pneumaticcraft:${output}`), 4.5)
        }
        const compressor = recipes.get('kubejs:thermal_pressure/direct_root/rotational_compressor')
        assert.doesNotMatch(JSON.stringify(compressor), /aether:/)
        assert.equal(compressor.key.X.tag ?? compressor.key.X, fitted ? 'forge:plates/copper' : '#forge:plates/copper')
        function branch(file) {
            const variants = JSON.parse(read(`kubejs/data/${file}.json`)).recipes
            return variants.find(v => v.conditions[0].type === (fitted ? 'forge:mod_loaded' : 'forge:not')).recipe
        }
        const rotor = branch('compressedcreativity/recipes/crafting/engine_rotor')
        const blades = branch('pneumaticcraft/recipes/pressure_chamber/turbine_blade')
        assert.equal(rotor.key.B.item, blades.results[0].item)
        assert.equal(blades.results[0].count, 4)
        assert.equal(rotor.pattern.join('').split('B').length - 1, blades.results[0].count)
        const tubes = branch('pneumaticcraft/recipes/pressure_tube')
        assert.equal(tubes.result.count, 16)
        const motor = branch('powergrid/recipes/mechanical_crafting/electric_motor')
        const coil = branch('powergrid/recipes/crafting/copper_coil')
        assert.equal(motor.type, fitted ? 'machine_parts:powergrid_mechanical_variant' : 'create:mechanical_crafting')
        assert.ok(motor.pattern.length === 4 && motor.pattern.every(row => row.length === 5))
        assert.doesNotMatch(JSON.stringify([motor, coil]), /pneumaticcraft:|airtight_machine_block/)
        function count(recipe, input) {
            return [...recipe.pattern.join('')].filter(k => {
                const key = recipe.key[k]
                return key && (key.item || key.tag) === input
            }).length
        }
        assert.equal(count(motor, 'forge:copper_coils'), 6)
        assert.equal(count(motor, 'powergrid:magnet'), 4)
        assert.equal(count(motor, 'create:precision_mechanism'), 1)
        if (fitted) {
            assert.equal(motor.pattern.join('')[motor.parts[0].slot], 'P')
            assert.equal(count(coil, 'forge:wires/copper'), 4)
        }
        for (const recipe of [compressor, rotor, tubes, branch('compressedcreativity/recipes/crafting/compressed_air_engine')]) {
            assert.ok(recipe.pattern.length <= 3 && recipe.pattern.every(row => row.length <= 3))
            if (fitted) {
                assert.equal(recipe.type, 'machine_parts:part_variant')
                for (const { role, slot } of recipe.parts) {
                    const expected = { plate: 'tconstruct:large_plate', body: 'tconstruct:large_plate',
                        handle: 'tconstruct:tough_handle', rotor: 'compressedcreativity:engine_rotor' }
                    assert.equal(recipe.key[recipe.pattern.join('')[slot]].item, expected[role])
                }
            }
        }
    })
}
