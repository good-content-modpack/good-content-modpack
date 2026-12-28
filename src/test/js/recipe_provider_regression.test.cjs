const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const test = require('node:test')
const vm = require('node:vm')
const root = path.resolve(__dirname, '../../..')
const compat = 'compat/retained/'

function recipeFixture(files, {native = new Map(), loaded = () => true, exists = () => true, ids = [], refuse} = {}) {
    const recipes = new Map(), removed = [], logs = [], tags = new Map(), changes = []
    const ctx = {Platform:{isLoaded:loaded}, Item:{exists}, Ingredient:{of:() => ({itemIds:ids})},
        console:{error:x=>logs.push(x)}, ServerEvents:{recipes:fn=>fn(event), tags:(_,fn)=>fn({add(tag,value){
            if (!tags.has(tag)) tags.set(tag,new Set()); tags.get(tag).add(value)
        }})}}
    ctx.global = ctx
    function stage(data) {
        if (refuse?.(data)) return {json:null}
        const recipe = {removed:false,id(id){assert(!recipes.has(id),id); recipe.data=JSON.parse(JSON.stringify(data)); recipes.set(id,recipe)}}
        return recipe
    }
    const event = {custom:stage, shaped:(result,pattern,key)=>stage({result,pattern,key}),
        remove(filter){removed.push(filter.id || filter.output)},
        replaceInput(filter, before, after) { changes.push(JSON.parse(JSON.stringify({filter,before,after}))) },
        forEachRecipe(filter,fn) { if (native.has(filter.id)) fn(native.get(filter.id)) }}
    vm.createContext(ctx)
    for (const file of files) vm.runInContext(fs.readFileSync(path.join(root, 'kubejs/server_scripts', file+'.js'),'utf8'),ctx)
    return {recipes,removed,logs,tags,changes}
}
const wood = compat+'refactor__balance__172_storage_recipe_distinction'
const condition = itemRegistryName => ({type:'sophisticatedcore:item_enabled',itemRegistryName})

function source(mode) {
    const item = 'sophisticatedstorage:'+mode, extra = {type:'forge:mod_loaded',modid:'test'}
    return {serialize(){},json:JSON.stringify({type:'minecraft:crafting_shaped',conditions:[condition(item),extra],result:{item}})}
}

test('wood recipes preserve native conditions and never respawn config-disabled output', () => {
    for (const disabled of [null, 'barrel', 'chest']) {
        const native = new Map(['barrel','chest'].filter(id=>id!==disabled).map(id=>['sophisticatedstorage:oak_'+id,source(id)]))
        const {recipes}=recipeFixture([wood],{native})
        for (const kind of ['barrel','chest']) {
            const recipe=recipes.get('kubejs:storage/oak_'+(kind==='barrel'?'barrel_plank_ring':'chest_container'))
            if (disabled===kind) { assert.equal(recipe,undefined); continue }
            assert.deepEqual(recipe.data.conditions, [condition('sophisticatedstorage:'+kind),{type:'forge:mod_loaded',modid:'test'}])
            assert.deepEqual(recipe.data.pattern,kind==='barrel'?['PPP','PLP','PPP']:['P','C','L'])
            if(kind==='chest')assert.deepEqual(recipe.data.key.C,{item:'minecraft:chest'})
            assert.equal(native.get('sophisticatedstorage:oak_'+kind).removed,true)
        }
    }
})

test('Ars crossing remains optional and requires all three admitted pedestal inputs', () => {
    const route = compat+'refactor__cross_mod_progression__59_formulaic_synthesis_magic_routes'
    for (const options of [{loaded:id=>id!=='ars_nouveau'}, {exists:id=>id!=='bloodmagic:infusedslate'}]) {
        assert.equal(recipeFixture([route],options).recipes.size,0)
    }
    const {recipes}=recipeFixture([route])
    assert.equal(recipes.size,1)
    const row=[...recipes.values()][0].data
    assert.deepEqual(row.pedestalItems.map(x=>x.item.item),['ars_nouveau:source_gem','minecraft:redstone','bloodmagic:infusedslate'])
    assert.equal(row.source,1800)
})

test('campfire recipe retains vanilla unlock ID and the intended bill', () => {
    const {recipes,removed}=recipeFixture([compat+'remove__10_campfire_recipe'])
    const recipe=recipes.get('minecraft:campfire').data
    assert.deepEqual(removed,['minecraft:campfire'])
    for(const player of [{known:['minecraft:campfire']},{known:[]}]) {
        if(!player.known.length)player.known.push('minecraft:campfire') // vanilla advancement reward
        assert(player.known.some(id=>recipes.has(id)))
    }
    assert.deepEqual(recipe.key,{S:'minecraft:stick',C:'#minecraft:coals',L:'#minecraft:logs'})
})

test('furnace has one vanilla unlock ID and the union of earlier ring payments', () => {
    const {recipes,removed,tags,changes}=recipeFixture([compat+'check__30_stone_cobble_compat',compat+'check__75_stone_cobble_tag_compat'])
    assert.equal(recipes.size,0)
    assert.equal(removed.length,0)
    assert.deepEqual(changes.filter(row=>row.filter.id==='minecraft:furnace'), [{
        filter:{id:'minecraft:furnace'}, before:'#minecraft:stone_crafting_materials', after:'#kubejs:furnace_materials'
    }])
    assert.deepEqual(tags.get('kubejs:furnace_materials'), new Set([
        '#minecraft:stone_crafting_materials', '#forge:stone', '#forge:cobblestone'
    ]))
    assert(changes.filter(row=>row.filter.not).every(row=>row.filter.not.includes('minecraft:furnace')))
    assert(!tags.get('minecraft:stone_crafting_materials').has('#kubejs:furnace_materials'))
})

test('tray wetting excludes only its own output while keeping mud as terrain', () => {
    const id='kaleidoscope_cookery:bamboo_tray/wetting/dirt_to_mud'
    const {tags,changes}=recipeFixture([compat+'check__40_dirt_grass_compat',compat+'refactor__compatability__85_dirt_grass_tag_compat'])
    const raw=fs.readFileSync(path.join(root,'kubejs/data',id.replace(':','/recipes/')+'.json'),'utf8')
    const row=JSON.parse(raw), members=tags.get(row.ingredient.base.tag)
    assert.equal(row.duration,900)
    assert.equal(row.subtype,'wetting')
    assert.equal(row.ingredient.type,'forge:difference')
    assert(members.has('minecraft:mud'))
    const applies = item=>members.has(item) && row.ingredient.subtracted.item!==item
    assert(applies('minecraft:dirt') && applies('minecraft:coarse_dirt') && !applies('minecraft:mud'))
    assert(changes.find(c=>c.before==='minecraft:dirt').filter.not.includes(id))
})

test('missing loaded backpack bill cannot preserve unpriced crafting; absent output is optional', () => {
    const file=compat+'refactor__balance__169_backpack_post_ae2_utility_gates'
    const upgrade='sophisticatedbackpacks:feeding_upgrade', route='kubejs:sophisticatedbackpacks/feeding_upgrade_post_ae2'
    const allowed=(id)=>!(id.startsWith('sophisticatedbackpacks:') || id.startsWith('sophisticatedstorage:')) || id === upgrade || id.endsWith(':upgrade_base')
    const absent=recipeFixture(['utility/10_recipe_surface_helpers',file], {exists:id=>allowed(id)&&id!==upgrade})
    assert(!absent.removed.includes(upgrade) && absent.logs.length===0)
    const invalid=recipeFixture(['utility/10_recipe_surface_helpers',file], {exists:id=>allowed(id)&&id!=='farmersdelight:roast_chicken_block'})
    assert(invalid.removed.includes(upgrade) && !invalid.recipes.has(route))
    assert(invalid.logs.some(log=>log.includes(route)&&log.includes('farmersdelight:roast_chicken_block')))
    const valid=recipeFixture(['utility/10_recipe_surface_helpers',file], {exists:allowed})
    assert(valid.removed.includes(upgrade) && valid.recipes.has(route))
})

test('prepared PowerGrid slabs cannot consume a second plate and recipe IDs are injective', () => {
    const ids=['other:oak/slab','other:oak_slab']
    const {recipes,removed}=recipeFixture(['progression/51_powergrid_cutting'],{ids:[...ids,ids[0]]})
    const cut='powergrid:cutting/empty_circuit_slabs'
    assert.deepEqual(removed,[cut])
    for(const slab of ids) {
        const recipe=recipes.get('kubejs:powergrid_cutting/prepare/'+slab.replace(':','/')).data
        const ingredient=recipe.ingredients[0]
        assert.deepEqual(ingredient,{type:'forge:nbt',item:slab})
        const ordinary = {item:slab}
        const acceptsPreparation=stack=>stack.item===ingredient.item && JSON.stringify(stack.nbt)===JSON.stringify(ingredient.nbt)
        assert(acceptsPreparation(ordinary) && !acceptsPreparation(recipe.result) && !acceptsPreparation({item:slab,nbt:{display:{Name:'custom'}}}))
        const nativeCut=recipes.get(cut).data
        assert(nativeCut.ingredients[0].items.includes(recipe.result.item))
        assert.deepEqual(nativeCut.ingredients[0].nbt,recipe.result.nbt)
        assert.deepEqual(nativeCut.results,[{item:'powergrid:empty_circuit',count:2}])
    }
    assert.throws(()=>recipeFixture(['progression/51_powergrid_cutting'],{ids:[...ids,'test:a/../b']}), /Invalid live PowerGrid slab/)
})
