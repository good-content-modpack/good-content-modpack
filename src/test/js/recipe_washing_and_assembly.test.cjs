const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const kube = resolve(__dirname, '../../../kubejs')
const source = name => readFileSync(resolve(kube, 'server_scripts', name + '.js'), 'utf8')
const products = JSON.parse(readFileSync(resolve(kube, 'config/ore_products.json'), 'utf8'))

function washing(catalog = products, extra = []) {
    const tagged = {tag:'test:small_treatments'}
    const alternatives = [{item:'minecraft:vine'},{item:'minecraft:kelp'}]
    const item = item => ({item})
    const raw = {
        'test:tagged': [tagged], 'test:alternatives': [alternatives],
        'test:retain': [[item('minecraft:magma_block'),item('minecraft:vine')]],
        'test:vanished_tag': [{tag:'test:empty'}],
        'create_confectionery:sugar_cube': [item('minecraft:sugar')],
        'create:washing/crushed_raw_iron': [item('create:crushed_raw_iron')],
        'malum:washing/iron_node': [item('malum:iron_node')]
    }
    const recipes = Object.entries(raw).map(([id, ingredients]) => ({getId:()=>id,serialize(){},removed:false,
        json: JSON.stringify({type:'create:splashing',ingredients,results:[item(id.includes('iron') ? 'minecraft:iron_nugget' : 'minecraft:stick')],
            conditions:[{type:'forge:mod_loaded',modid:'fixture'}]})}))
    for (const [id, data] of extra) recipes.push({getId:()=>id, serialize(){}, removed:false, json:JSON.stringify(data)})
    const installed = new Map(), retired = [], messages = []
    const tags = {'#test:small_treatments':['minecraft:vine','minecraft:kelp'],
        '#forge:raw_materials/iron':['minecraft:raw_iron'],'#forge:raw_materials/tin':['fixture:raw_tin']}
    const context = vm.createContext({global:{}, JsonIO:{readString:()=>JSON.stringify(catalog)},
        Platform:{isLoaded:()=>false}, Item:{exists:()=>true}, Ingredient:{of:tag=>({itemIds:tags[tag]||[]})},
        console:{info: message=>messages.push(message),warn: message=>messages.push(message)},
        ServerEvents:{tags(){}, recipes: fn => fn({forEachRecipe({type},callback) {
            recipes.filter(row => JSON.parse(row.json).type === type).forEach(callback)
        }, addedRecipes: [...recipes], remove: row => retired.push(row), custom: data => ({id: id => {
            const replacement = {getId:()=>id,removed:false,serialize(){},json:JSON.stringify(data)}
            installed.set(id, replacement)
        }})})}})
    vm.runInContext(source('processing/ore_sifting_and_spouting'), context)
    return {tagged,alternatives,context,installed,retired,messages,recipes}
}

test('washing migration keeps exact tag or alternative selectors and preserves unrepresentable originals', () => {
    const {tagged,alternatives,installed,recipes,retired,messages} = washing()
    for (const [id, expected] of [['test_tagged',tagged],['test_alternatives',alternatives]]) {
        const data = JSON.parse(installed.get('kubejs:spouting/migrated_' + id).json)
        assert.deepEqual(data.ingredients,[expected,{fluid:'minecraft:water',amount:100}])
        assert.deepEqual(data.conditions,[{type:'forge:mod_loaded',modid:'fixture'}])
    }
    assert.equal(recipes.find(row=>row.getId()==='test:tagged').removed,true)
    assert.equal(recipes.find(row=>row.getId()==='test:retain').removed,false)
    assert.equal(recipes.find(row=>row.getId()==='test:vanished_tag').removed,false)
    assert(!retired.some(row=>row.type==='create:splashing'))
    assert(retired.some(row=>row.id==='create_confectionery:sugar_cube'))
    assert(messages.some(line=>line.includes('migration incomplete (2 retained)')))
})

test('legacy ore retirement matches only full known feed tags, including covered alternatives', () => {
    const ars = 'ars_nouveau:crush', arc = 'bloodmagic:arc', demon = 'occultism:crushing'
    const tin = {tag:'forge:ores/tin'}, copper = {tag:'forge:raw_materials/copper'}, stone = {item:'minecraft:stone'}
    const {retired} = washing(products, [
        ['test:ars', {type:ars,input:tin}],
        ['test:arc', {type:arc,input:[copper,[tin]],tool:stone}],
        ['test:demon', {type:demon,ingredient:{type:'forge:difference',base:tin,subtracted:stone}}],
        ['test:longer', {type:ars,input:{tag:'forge:ores/tinplate'}}],
        ['test:output', {type:demon,ingredient:stone,result:tin,conditions:[{tag:tin.tag}]}],
        ['test:tool', {type:arc,input:stone,tool:tin}],
        ['test:mixed', {type:ars,input:[tin,stone]}],
        ['test:excluded', {type:demon,ingredient:{type:'forge:difference',base:stone,subtracted:tin}}]
    ])
    assert.deepEqual(retired.map(row=>row.id).filter(id=>id?.startsWith('test:')).sort(), ['test:arc','test:ars','test:demon'])
})

test('only absent or numeric certainty can become deterministic Spout output', () => {
    const chances = {absent:{}, certainty:{chance:1}, zero:{chance:0}, fractional:{chance:0.25}, string:{chance:'1'}}
    const {recipes, installed, messages} = washing(products, Object.entries(chances).map(([name, field]) => [
        'test:' + name, {type:'create:splashing', ingredients:[{item:'minecraft:vine'}], results:[{item:'minecraft:stick', ...field}]}
    ]))
    for (const name of Object.keys(chances)) {
        const expected = name === 'certainty' || name === 'absent'
        const id = 'test:' + name
        const row = recipes.find(row=>row.getId() === id)
        const staged = installed.get('kubejs:spouting/migrated_test_' + name)
        assert.equal(row.removed, expected)
        if (expected) assert.deepEqual(JSON.parse(staged.json).results, [{item:'minecraft:stick'}])
        else {
            assert.equal(staged, undefined)
            assert(messages.some(text=>text.includes('kept unmigrated washing route ' + id)))
            assert.deepEqual(JSON.parse(row.json).results, [{item:'minecraft:stick', ...chances[name]}])
        }
    }
})

test('iron raw and migrated outputs stay bronze after stock policy, and never become tin', () => {
    const fixture = washing()
    const before = new Map(fixture.installed)
    const raw = metal => 'kubejs:sifting/raw_' + metal + '_string_'
    const migrated = ['kubejs:sifting/migrated_create_washing_crushed_raw_iron','kubejs:sifting/migrated_malum_washing_iron_node']
    for (const id of [raw('iron') + 'wet',raw('iron') + 'dry',...migrated]) {
        assert(JSON.parse(before.get(id).json).results.every(row=>row.item === 'minecraft:iron_nugget'))
    }
    const rewritten = new Map()
    fixture.context.ServerEvents = {tags(){}, recipes: fn=>fn({addedRecipes:[...before.values()],forEachRecipe(){},
        custom: data => ({id: id => rewritten.set(id, JSON.parse(JSON.stringify(data)))})})}
    vm.runInContext(source('compat/reviewed/stock_identity'),fixture.context)
    for (const id of [raw('iron') + 'wet',raw('iron') + 'dry',...migrated]) {
        assert(rewritten.get(id).results.every(row=>row.item === 'kubejs:bronze_nugget'))
    }
    for (const suffix of ['wet','dry']) {
        const id = raw('tin') + suffix
        assert(!rewritten.has(id))
        assert.deepEqual(JSON.parse(before.get(id).json).results,[{item:'fallout_wastelands_:tinnugget',count:4}])
    }
    assert.throws(() => washing({...products,nuggets:{...products.nuggets,iron:products.nuggets.tin}}), /distinct stock identities/)
})

test('assembly serializes original inputs and skips only malformed or unregistered blanks', () => {
    const missing = 'kubejs:create/mechanical_crafting/protection_pixel/unsupported'
    const valid = 'kubejs:create/mechanical_crafting/protection_pixel/valid'
    const refused = 'kubejs:create/mechanical_crafting/protection_pixel/refused'
    const queued = 'kubejs:create/mechanical_crafting/protection_pixel/queued'
    function row(id, out, name) {
        const base = {type:'create:mechanical_crafting',pattern:['AB'],key:{A:{item:'test:old'},B:{item:'test:old'}},result:{item:out}}
        return {getId:()=>id, json:JSON.stringify(base), removed:false, serialize(){
            this.json = JSON.stringify({...base,key:{A:{item:'test:'+name+'_new_a'},B:{item:'test:'+name+'_new_b'}}})
        }}
    }
    const rows = [row(missing,'test:missing','missing'),row(refused,'test:refused','refused'),row(valid,'test:available','native')]
    const queuedRow = row(queued,'test:queued','queued')
    const installed = new Map(), logs = []
    vm.runInNewContext(source('progression/assembly_lines'),{
        global:{lineOutputs:Object.fromEntries(['oc2r','complicated_bees','powergrid','trackwork','vs_clockwork','prettypipes'].map(id=>[id,'fixture']))},
        console:{warn:message=>logs.push(message)}, Item:{exists:id=>id !== 'kubejs:unfinished_test_missing'},
        ServerEvents:{recipes:fn=>fn({forEachRecipe(_,cb){rows.forEach(cb)},addedRecipes:[queuedRow],custom:data=>({
            removed:false, data:JSON.parse(JSON.stringify(data)), id(id) {
                if (id === refused) throw new Error('rejected assembly serializer')
                installed.set(id,this)
            }
        })})}
    })
    assert(!rows[0].removed && !installed.has(missing))
    assert(!rows[1].removed && installed.get('kubejs:assembly_blanks/test/refused').removed)
    assert(rows[2].removed && queuedRow.removed)
    for (const [id, output, name] of [[valid,'available','native'],[queued,'queued','queued']]) {
        assert.deepEqual(installed.get('kubejs:assembly_blanks/test/' + output).data.ingredient,{item:'test:'+name+'_new_a'})
        assert.deepEqual(installed.get(id).data.sequence[0].ingredients[1],{item:'test:'+name+'_new_b'})
    }
    assert(logs.some(line=>line.includes(missing)))
    assert(logs.some(line=>line.includes(refused)))
})
