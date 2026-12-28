// Run both registry configurations against the real pack scripts, without deploying a mod.
const assert = require('node:assert/strict')
const fs = require('node:fs'), vm = require('node:vm')
const products = require('../kubejs/config/ore_products.json')
const prefix = 'ore_deposits:compat/createsifter/sifting/'
const stock = 'kubejs:metal_stock/'
const chunkMelt = 'ore_deposits:compat/tconstruct/melting/ghostpitch_chunk'
const meltBranch = (temperature, condition) => ({conditions:[condition],recipe:{
    type:'tconstruct:melting',temperature,time:85, result:{tag:'forge:molten_uranium',amount:999}}})
const wrappedMelt = {type:'forge:conditional',recipes:[meltBranch(700,{type:'forge:mod_loaded',modid:'test'}),
    meltBranch(1100,{type:'forge:mod_loaded',modid:'later'})]}

function load(nuclear) {
    const added = [], tags = new Map(), removedTags = [], removed = new Set()
    const put = data => ({id: key => added.push({getId:()=>key,getType:()=>data.type,serialize(){},
        data,json:JSON.stringify(data),removed:false})})
    const context = vm.createContext({
        Platform:{isLoaded: id => id === 'fission_reactors' ? nuclear : id === 'machine_parts'},
        Item:{exists: id => nuclear || !id.startsWith('fission_reactors:')},
        JsonIO:{readString: file => fs.readFileSync(__dirname+'/../'+file,'utf8'),read: file => require('../'+file)},
        Ingredient:{of:()=>({itemIds:['test:raw']})}, console,
        ServerEvents:{tags: (type, fn) => fn({add(id, val) {tags.set(id, (tags.get(id)||[]).concat(val))},
            remove(id,val) {removedTags.push([type,id,val])}}),
            recipes: fn => fn({addedRecipes: added,custom: put, shaped: put, shapeless:(output,ingredients)=>put({output,ingredients}),
                remove(filter){if(filter.id) removed.add(filter.id)},replaceInput(){},forEachRecipe(filter, cb) {
                    if (filter.id === chunkMelt) cb({serialize(){},json:JSON.stringify(wrappedMelt)})
                    if (filter.id && /uranium\/nugget_(gold|sand)_cast$/.test(filter.id)) cb({serialize(){},json:JSON.stringify({
                        type:'tconstruct:casting_table',fluid:{tag:'forge:molten_uranium',amount:10},result:{tag:'forge:nuggets/uranium'}})})
                }})}
    })
    for(const file of ['processing/family_splits','processing/metal_stock','processing/ore_sifting_and_spouting',
        'compat/retained/refactor__balance__165_protection_pixel_post_ae2_gates','compat/reviewed/stock_identity']) {
        vm.runInContext(fs.readFileSync(__dirname+'/../kubejs/server_scripts/'+file+'.js','utf8'),context,{filename:file})
    }
    return {get: key => {
        const active = added.filter(row => !row.removed && row.getId() === key)
        assert.equal(active.length,1,'one active queued recipe for '+key)
        return JSON.parse(JSON.stringify(active[0].data))
    },tags,removed,removedTags}
}
const old = load(false), current = load(true)
for (const [which, result] of [[old,{tag:'forge:molten_uranium',amount:10}],
    [current,{fluid:'fission_reactors:molten_uranium',amount:10}]]) {
    const output = which.get(chunkMelt)
    assert.equal(output.type, 'forge:conditional')
    assert.deepEqual(output.recipes.map(row=>row.conditions),wrappedMelt.recipes.map(row=>row.conditions))
    assert.deepEqual(output.recipes.map(row=>row.recipe.temperature),[950,1100])
    assert.deepEqual(output.recipes.map(row=>row.recipe.time),[85,85])
    assert.deepEqual(output.recipes.map(row=>row.recipe.result),[result,result])
}
assert.deepEqual(old.get(stock+'melt/alexscaves/uranium').result,{fluid:'tconstruct:molten_uranium',amount:90})
assert.equal(old.get(stock+'cast/alexscaves/uranium/multi_use').result,'alexscaves:uranium')
assert.deepEqual(old.get(stock+'melt/kubejs/thorium_nugget').result,{fluid:'ore_deposits:molten_thorium',amount:10})
assert.deepEqual(old.removedTags,[])
assert(current.removedTags.some(([type,id,item])=>type==='item'&&id==='forge:nuggets/uranium'&&item==='alexscaves:uranium_shard'))
assert(current.removedTags.some(([type,id,item])=>type==='block'&&id==='forge:storage_blocks/uranium'&&item==='alexscaves:block_of_uranium'))
for(const [family,m] of [['ghostpitch','uranium'],['embercrown','thorium']]) {
    const fresh=products.nuclear_nuggets[m], legacy=products.nuggets[m]
    assert.equal(fresh,'fission_reactors:'+m+'_nugget')
    for(const mesh of ['string','andesite','zinc','brass']) for(const state of ['wet','dry']) {
        const id=prefix+family+'/'+mesh+'_'+state, baseline=old.get(id)
        assert.deepEqual(baseline.results[0],{item:legacy})
        baseline.results[0].item=fresh
        assert.deepEqual(current.get(id),baseline)
    }
    assert.deepEqual(current.get('kubejs:sifting/raw_'+m+'_string_wet').results,[{item:fresh,count:4}])
    assert.equal(current.get('kubejs:geology/recover/'+m).output,'4x '+fresh)
    assert.deepEqual(current.tags.get('ore_deposits:radioactive_forms/'+m+'/final_forms'),[legacy,fresh])
    assert(require('../config/almostunified/unify.json').ignoredItems.includes(fresh))
    const payment={item:fresh}
    assert.equal(old.get('kubejs:protection_pixel/heat_resistant_ceramic_sheet').ingredients.filter(i=>i.item===legacy).length,4)
    assert.equal(current.get('kubejs:geology/melting/'+family+'_small_chunk').result.fluid,'fission_reactors:molten_'+m)
    const sheet=current.get('kubejs:protection_pixel/heat_resistant_ceramic_sheet')
    assert.equal(sheet.ingredients.filter(i=>JSON.stringify(i)===JSON.stringify(payment)).length,4)
    if(m==='thorium') {
        assert.deepEqual(current.get('kubejs:create/mechanical_crafting/protection_pixel/tosaki_helmet_lava_diving').key.T,payment)
        assert.equal(old.get(stock+'melt/'+legacy.replace(':','/')).result.amount,10)
        assert.deepEqual(current.get(stock+'melt/'+fresh.replace(':','/')).result,{fluid:'fission_reactors:molten_thorium',amount:10})
        assert.equal(current.get(stock+'melt/fission_reactors/thorium_block').result.amount,810)
        assert.equal(current.get(stock+'cast/fission_reactors/thorium_block').result,'fission_reactors:thorium_block')
        for(const form of ['thorium_ingot','thorium_dust']) {
            const id='fission_reactors:compacting/'+form
            assert(!old.removed.has(id) && current.removed.has(id))
            assert.deepEqual(current.get(stock+'melt/fission_reactors/'+form).result,{fluid:'fission_reactors:molten_thorium',amount:90})
        }
        for(const mode of ['multi_use','single_use']) {
            assert.equal(current.get(stock+'cast/'+fresh.replace(':','/')+'/'+mode).result,fresh)
            const target=current.get(stock+'cast/fission_reactors/thorium_ingot/'+mode)
            assert.deepEqual(target.fluid,{fluid:'fission_reactors:molten_thorium',amount:90})
            assert.equal(target.cast.tag,'tconstruct:casts/'+mode+'/ingot')
        }
    } else for(const cast of ['gold','sand']) {
        const recipe=current.get('tconstruct:smeltery/casting/metal/uranium/nugget_'+cast+'_cast')
        assert.equal(recipe.fluid.amount,10);assert.equal(recipe.result,fresh)
    }
}
console.log('PASS nuclear provider switch, mesh conservation, standalone fallback, stock, tags and payments')
