const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const root = resolve(__dirname, '../../../kubejs/server_scripts')
const code = path => readFileSync(resolve(root,path),'utf8')
const clone = value => JSON.parse(JSON.stringify(value))

function eventFixture(native=[], queued=[], reject='') {
    const published = new Map(), removed = [], logs = []
    function stage(data) { return {removed:false, data:clone(data), id(id) {
        if (id === reject) throw new Error('unit serializer failure')
        published.set(id,this)
    }} }
    const event = {addedRecipes:queued, custom:stage, shaped:stage, shapeless:stage,
        forEachRecipe({id}, callback) { native.filter(row=>id===row.getId() && !row.removed).forEach(callback) },
        remove(filter) { removed.push(filter); native.filter(row=>row.getId()===filter.id).forEach(row=>{row.removed=true}) }}
    const ctx = vm.createContext({global:{}, Platform:{isLoaded:()=>true}, console:{
        warn:m=>logs.push(m), error:m=>logs.push(m), info:m=>logs.push(m)
    }, ServerEvents:{recipes:fn=>fn(event)}})
    return {ctx,event,published,removed,logs,run:path=>vm.runInContext(code(path),ctx)}
}
function recipe(id, data) {
    return {getId:()=>id, json:JSON.stringify(data), removed:false, serialize(){}}
}

test('Malum preflights each linked inlay group and resolves effective queued rune input only once', () => {
    const runes = ['aliment_cleansing','reactive_shielding','fervor','reinforcement']
    const item = 'malum:tainted_rock_tablet'
    const id = suffix => 'malum:runeworking/rune_of_' + suffix
    function nativeRune(suffix, extra='minecraft:stone') {
        return recipe(id(suffix), {type:'malum:runeworking', output:{item:'malum:rune_of_'+suffix},
            primaryInput:{item,count:1},secondaryInput:{item:extra,count:16}})
    }
    for (const error of ['', 'missing', 'serialization']) {
        const rows = runes.map(r=>nativeRune(r))
        if (error==='missing') rows[3].removed = true
        const authoritative = nativeRune(runes[0], 'test:queued_payment')
        const dropped = {...nativeRune(runes[0]), removed:true}
        const f = eventFixture(rows, [dropped,authoritative], error==='serialization' ? id(runes[1]) : '')
        f.run('compat/reviewed/malum_selection.js')
        const inlay = f.published.get('kubejs:malum/inlay_tainted_rock_tablet')
        if (error) {
            assert(!inlay)
            assert(!authoritative.removed)
            assert(f.logs.some(m=>m.includes('tainted_rock; inlay omitted')))
            assert([...f.published.values()].every(row=>row.removed))
            continue
        }
        assert(inlay && authoritative.removed && !rows[0].removed)
        const plain = f.published.get(id(runes[0])).data.primaryInput
        const marked = f.published.get(id(runes[1])).data.primaryInput
        assert.deepEqual(f.published.get(id(runes[0])).data.secondaryInput,{item:'test:queued_payment',count:16})
        assert.deepEqual(plain,{type:'forge:difference',base:{item},subtracted:{type:'forge:partial_nbt',item,nbt:{bc_inlaid:1}},count:1})
        assert.deepEqual(marked,{type:'forge:partial_nbt',item,nbt:{bc_inlaid:1},count:1})
        assert.equal(inlay.data.result.nbt.bc_inlaid,1)
        function accepts(selector, stack) {
            if (selector.type === 'forge:difference') return accepts(selector.base,stack) && !accepts(selector.subtracted,stack)
            if (stack.item !== selector.item) return false
            return !selector.nbt || Object.entries(selector.nbt).every(([key,value])=>stack.nbt[key]===value)
        }
        for (const renamed of [{item,nbt:{display:{Name:'Ordinary name'}}}, {item,nbt:{bc_inlaid:1,display:{Name:'Different inlaid name'}}}]) {
            const mark = renamed.nbt.bc_inlaid === 1
            assert.equal(accepts(plain,renamed),!mark)
            assert.equal(accepts(marked,renamed),mark)
            assert.equal(accepts(inlay.data.ingredients[0],renamed),!mark)
        }
    }
})

test('raw-stock routes require live sources and keep sources on rejected replacement', () => {
    const goldId = 'quark:building/crafting/raw_gold_bricks_revert'
    const copperId = 'quark:building/crafting/raw_copper_bricks_revert'
    const gold = recipe(goldId, {}), stale = recipe(copperId, {}), copper = recipe(copperId,{})
    const f = eventFixture([gold, stale],[copper], 'kubejs:ore_policy/raw_gold_bricks_to_gold_nuggets')
    f.run('policy/ore_raw_material_recipes.js')
    assert.deepEqual([...f.published.keys()],['kubejs:ore_policy/raw_copper_bricks_to_copper_bloom'])
    assert(copper.removed && stale.removed && !gold.removed)
    assert(f.logs.some(m=>m.includes(goldId)))
})

test('paid recipe axioms report absence separately from missing mods and mutate the effective dagger', () => {
    const id = 'kubejs:bloodmagic/deep_dagger_of_sacrifice'
    const native = recipe(id, {}), live = recipe(id,{upgradeLevel:3, altarSyphon:120000})
    live.merge = patch => { live.json = JSON.stringify({...JSON.parse(live.json), ...patch}) }
    const projection = {schema:'world_axioms_runtime_v1',lineage:'fixture',generation:2,transaction:'fixture',
        selected:['sacrificial_tradition','spirit_awakening'],configuration:{},build_sha256:'a'.repeat(64)}
    for (const mode of ['optional','missing','queued']) {
        const f = eventFixture(mode==='queued'?[native]:[], mode==='queued'?[live]:[])
        f.ctx.Platform = {isLoaded:()=>mode!=='optional'}
        f.ctx.JsonIO = {readString:()=>JSON.stringify(projection)}
        f.run('99_world_axioms.js')
        assert(f.logs.some(m=>m.includes('spirit_awakening') && m.includes(mode==='optional'?'optional integration unavailable':'found 0')))
        if (mode==='queued') {
            assert.deepEqual(JSON.parse(live.json),{upgradeLevel:1,altarSyphon:120000})
            assert.deepEqual(JSON.parse(native.json),{})
        } else assert(f.logs.some(m=>m.includes('sacrificial_tradition') && m.includes(mode==='optional'?'optional integration unavailable':'found 0')))
    }
})

test('blocked hand-grid layouts and serializer failures cannot remove original outputs', () => {
    const f = eventFixture([], [], 'test:reject')
    f.ctx.Item = {exists:()=>true}
    f.ctx.Ingredient = {of:()=>({itemIds:['test:item']})}
    f.ctx.ServerEvents = {recipes(){}}
    f.run('utility/10_recipe_surface_helpers.js')
    f.run('utility/hooks_drones_gates.js')
    f.run('compat/retained/refactor__balance__110_extreme_y_band_reward_gates.js')
    const call = (pattern, id, serializer) => f.ctx.bcExtremeRecipe(f.event,'test:old',pattern,{A:'test:item'},id,serializer)
    call(['A','A','A','A'],'test:height')
    call(['AAAA'],'test:width')
    call(['AA','A'],'test:ragged')
    call(['X'],'test:wrong_symbol','sophisticatedstorage:storage_tier_upgrade')
    call(['A'],'test:reject')
    assert.deepEqual(f.removed,[])
    assert.deepEqual([...f.published.keys()],[])
    call(['A'],'test:valid','sophisticatedstorage:storage_tier_upgrade')
    assert.equal(f.published.get('test:valid').data.type,'sophisticatedstorage:storage_tier_upgrade')
    f.ctx.bcMobilityMechanical(f.event,'test:old2',['AAAA'],{A:'test:item'},'test:mechanical')
    assert.equal(f.published.get('test:mechanical').data.type,'create:mechanical_crafting')
    assert.deepEqual(f.removed.map(filter=>filter.output),['test:old','test:old2'])
})

test('pinned output-OR batching preserves effective recipes and input order with fewer whole inventory passes', () => {
    const f = eventFixture()
    f.ctx.ServerEvents = {recipes(){}}
    f.run('compat/retained/refactor__balance__125_magic_power_spike_gates.js')
    const outputs = ['test:first','test:second']
    const inputs = ['test:precious','#forge:precious','test:rare']
    const gate = 'bloodmagic:demonslate'
    const fixture = [
        {out:['test:first'],in:['test:precious','test:rare']},
        {out:['test:second'],in:['#forge:precious','test:untouched']},
        {out:outputs,in:['test:precious','#forge:precious','test:rare']},
        {out:['test:other'],in:['test:precious','test:rare']}
    ]
    function measure(run) {
        const recipes = clone(fixture)
        let visits = 0
        run({replaceInput(filter,from,to) {
            for (const row of recipes) {
                visits++
                if ((filter.or || [filter]).some(branch=>row.out.includes(branch.output))) row.in = row.in.map(i=>i===from?to:i)
            }
        }})
        return {recipes,visits}
    }
    const baseline = measure(event=>outputs.forEach(output=>inputs.forEach(from=>event.replaceInput({output},from,gate))))
    const current = measure(event=>f.ctx.bcMagicGateOutputs(event,outputs,inputs,gate))
    assert.deepEqual(current.recipes,baseline.recipes)
    assert.equal(current.visits,baseline.visits/2)
})
