const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const root = resolve(__dirname, '../../../kubejs')
const read = path => readFileSync(resolve(root, path), 'utf8')
const paletteFile = 'data/kubejs/tags/items/grout_linings.json'
const tintFile = 'config/grout_tints.json'
const catalogFile = 'config/stock_only_metals.json'
const activePalette = JSON.parse(read(paletteFile)).values
const activeCatalog = JSON.parse(read(catalogFile))
const crushed = id => 'crushed_lining_' + id.replace(':','_')
const startup = path => 'startup_scripts/progression/' + path + '.js'
const recipe = path => 'server_scripts/' + path + '.js'
function fixture() {
    const files = new Map(), created = new Map(), added = new Map(), removed = [], messages = [], unavailable = new Set()
    const makeRecipe = data => ({id: id => added.set(id,data)})
    const context = vm.createContext({global: {}, JsonIO: {readString: path => {
        const key = path.replace(/^kubejs\//,'')
        return files.has(key) ? files.get(key) : read(key)
    }}, Item:{exists: id => !unavailable.has(id)}, Platform:{isLoaded:()=>false},
    console:{warn: text => messages.push(text)},
    StartupEvents:{registry:(kind,fn)=>fn({create(id) {
        assert(!created.has(id), id)
        const row = {kind,tags:[]}
        created.set(id,row)
        return {displayName(){return this}, texture(){return this}, color(_, value){row.tint=value;return this},
            requiresTool(value){row.requiresTool=value;return this}, tagBlock(tag){row.tags.push(tag);return this},
            hardness(){return this}, resistance(){return this}, soundType(){return this}, thickTexture(){return this},
            noBucket(){row.noBucket=true;return this}, noBlock(){row.noBlock=true;return this}}
    }})},
    ServerEvents:{recipes:fn=>fn({remove: filter => removed.push(filter),custom:makeRecipe,shaped:makeRecipe,
        smelting:makeRecipe,blasting:makeRecipe})}})
    return {files,created,added,removed,messages,unavailable,
        run: path => vm.runInContext(read(path), context, {filename:path})}
}

test('missing and malformed cosmetic aggregate tints never change registered stock identities', () => {
    const f = fixture()
    const tints = JSON.parse(read(tintFile))
    delete tints[activePalette[0]]
    tints[activePalette[1]] = 'not a color'
    f.files.set(tintFile, JSON.stringify(tints))
    f.run(startup('grout_aggregate'))
    assert.deepEqual([...f.created.keys()], ['calcite_shard',...activePalette.map(crushed),
        'crushed_lining_minecraft_moss_block','crushed_lining_natures_spirit_red_moss_block'])
    for (const id of activePalette.slice(0, 2)) {
        assert.equal(f.created.get(crushed(id)).tint,'#a4a09b')
        assert(f.messages.some(line => line.includes(id)))
    }
})

test('grout reload drift leaves native routes and does not suppress workshop or synthesis restrictions', () => {
    for (const replacement of [null, '{}', '{', '{"values":["minecraft:stone"]}',
        JSON.stringify({values: [activePalette[0], ...activePalette]}),
        JSON.stringify({values: [...activePalette, '#forge:not_a_concrete_host']}),
        JSON.stringify({values: activePalette.slice(1)}), 'unregistered']) {
        const f = fixture()
        f.run(startup('grout_aggregate'))
        if (replacement === 'unregistered') f.unavailable.add('kubejs:' + crushed(activePalette[0]))
        else f.files.set(paletteFile, replacement)
        for (const name of ['processing/grout_aggregate','progression/10_hand_workshop','processing/specialist_linings']) f.run(recipe(name))
        assert(!f.removed.some(row => row.id === 'kaleidoscope_cookery:millstone/polished_andesite_from_andesite' ||
            row.input === 'tconstruct:grout' || row.output === 'tconstruct:grout'))
        assert(![...f.added.keys()].some(id => /grout_milling|hand_workshop\/grout|kubejs:specialist/.test(id)))
        assert(f.added.has('kubejs:hand_workshop/hand_crank'))
        assert(f.added.has('goety:pulverize/diorite_pulverize'))
        assert(f.removed.some(row => row.id === 'create:haunting/blackstone'))
    }
    const valid = fixture()
    valid.run(startup('grout_aggregate'))
    for (const name of ['processing/grout_aggregate','progression/10_hand_workshop','processing/specialist_linings']) valid.run(recipe(name))
    assert(valid.removed.some(row => row.output === 'tconstruct:grout'))
    assert.equal([...valid.added.keys()].filter(id => id.startsWith('kubejs:grout_milling/')).length,activePalette.length)
    assert(valid.added.has('kubejs:specialist/minecraft/diorite_wet'))
})

test('tank fluid catalog preflights all retained IDs before registration', () => {
    const {pale_steel, ...short} = activeCatalog
    for (const invalid of [null, false, {}, [], short, {...activeCatalog, 'INVALID': 'name'},
        {...activeCatalog, pale_steel: false}, {...activeCatalog, pale_steel: ' '}]) {
        const f = fixture()
        f.files.set(catalogFile, JSON.stringify(invalid))
        assert.throws(() => f.run(startup('metal_stock_fluids')), /stock_only_metals\.json/)
        assert.equal(f.created.size,0)
    }
    const valid = fixture()
    valid.run(startup('metal_stock_fluids'))
    assert.equal(valid.created.size,20)
    assert(valid.created.has('molten_stock_pale_steel'))
    assert([...valid.created.values()].every(row => row.kind === 'fluid' && row.noBucket && row.noBlock))
})

test('all six established assemblies declare a pickaxe tool and keep their IDs', () => {
    const f = fixture()
    f.run(startup('10_machine_blocks'))
    assert.deepEqual([...f.created.keys()], ['andesite','copper','brass','airtight','electrical','space'].map(x => x + '_machine_block'))
    for (const row of f.created.values()) {
        assert(row.requiresTool)
        assert.deepEqual(row.tags,['minecraft:mineable/pickaxe'])
    }
})
