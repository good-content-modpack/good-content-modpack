const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const kube = resolve(__dirname, '../../../kubejs')
const products = require('../../../kubejs/config/ore_products.json')
const item = item=>({item}), tag = tag=>({tag})
const recipe = (name,data)=>({getId:()=>name,json:JSON.stringify(data),serialize(){},removed:false})
function fixture(script, native, {queued=[], policy=products, refuse=()=>false, modLoaded=()=>false}={}) {
    const registered = new Map(), removed = [], messages = []
    const custom = data=>{
        if (refuse(data)) return {json:null,id(){assert.fail('errored recipe admitted')}}
        return {removed:false,data:JSON.parse(JSON.stringify(data)),id(id){assert(!registered.has(id),id);registered.set(id,this)}}
    }
    const event = {addedRecipes:queued,forEachRecipe(filter,fn){if (native.has(filter.id)) fn(native.get(filter.id))},
        remove(filter){removed.push(filter); if (native.has(filter.id)) native.get(filter.id).removed=true},
        custom,shapeless:(output,inputs)=>custom({output,inputs})}
    const context = {ServerEvents:{recipes:fn=>fn(event),tags(){}},JsonIO:{readString:()=>JSON.stringify(policy)},
        Platform:{isLoaded:modLoaded},Item:{exists:()=>script !== 'zz_recipe_clash_remediation'},
        console:{warn: line=>messages.push(line),error:line=>messages.push(line)}}
    try { vm.runInNewContext(readFileSync(resolve(kube,'server_scripts',script+'.js'),'utf8'),context) }
    catch (error) { return {registered,removed,messages,error:String(error)} }
    return {registered,removed,messages,error:null}
}
const shaped = (output,input) => ({type:'minecraft:crafting_shaped',pattern:['A'],key:{A:item(input)},result:item(output)})

test('brass policy validates all groups and duplicate IDs before changing recipe state', () => {
    for (const groups of [[{inputs:['gold'],recipes:['minecraft:clock']},{inputs:[],recipes:[]}],
                          [{inputs:['gold'],recipes:['minecraft:clock']},{inputs:['iron'],recipes:['minecraft:clock']}],
                          [{inputs:['made_up'],recipes:['minecraft:clock']}],null]) {
        const clock = recipe('minecraft:clock',shaped('minecraft:clock','minecraft:gold_ingot'))
        const f = fixture('compat/reviewed/ingot_rewrites',new Map([[clock.getId(),clock]]),{policy:{groups}})
        assert.match(f.error,/brass_inputs\.json/)
        assert(!clock.removed)
        assert.equal(f.registered.size,0)
    }
})

test('linked brass alloy recovery never pays for an unmatched acquisition', () => {
    const clockId = 'minecraft:clock', meltId = 'tconstruct:smeltery/melting/metal/gold/clock'
    const policy = {groups:[{inputs:['gold'],recipes:[clockId,'test:independent']}]}
    for (const payment of ['minecraft:paper','minecraft:gold_ingot']) {
        const clock = recipe(clockId,shaped(clockId,payment))
        const melt = recipe(meltId,{type:'tconstruct:melting',ingredient:item(clockId),temperature:700,result:{tag:'forge:molten_gold',amount:360}})
        const cast = recipe('tconstruct:smeltery/casting/metal/gold/clock',{type:'tconstruct:casting_table',fluid:{tag:'forge:molten_gold',amount:360},result:clockId})
        const independent = recipe('test:independent',shaped('test:independent','minecraft:gold_ingot'))
        const f = fixture('compat/reviewed/ingot_rewrites',new Map([clock,melt,cast,independent].map(r=>[r.getId(),r])),{policy})
        const valid = payment === 'minecraft:gold_ingot'
        assert.equal(f.error,null)
        assert.equal(clock.removed,valid);assert.equal(melt.removed,valid);assert.equal(cast.removed,valid)
        assert(independent.removed)
        if (valid) {
            assert.equal(f.registered.get(clockId).data.key.A.item,'create:brass_ingot')
            assert.equal(f.registered.get(meltId).data.result.tag,'forge:molten_brass')
        } else assert(f.messages.some(line=>line.includes('unproven payment')))
    }
})

const foliot = 'occultism:ritual/summon_foliot_crusher', alt = 'kubejs:geology/foliot_crusher_nuggets'
const raw = metal => tag('forge:raw_materials/' + metal)
test('Foliot and key adapters count matching slots, not members in a slot', () => {
    const keys = 'goety:empty_focus_craft2'
    const ironAlt = [raw('iron'),item('minecraft:raw_iron')]
    const goldAlt = [raw('gold'),item('minecraft:raw_gold')]
    const feed = item('ore_deposits:ore_chunk_tin_quartz')
    for (const fault of ['none','missing-gold','duplicate-gold','duplicate-iron']) {
        const slots = [ironAlt,goldAlt,raw('copper')]
        if (fault==='missing-gold') slots.splice(1,1)
        if (fault==='duplicate-gold') slots.push(raw('gold'))
        if (fault==='duplicate-iron') slots.push(raw('iron'))
        const source = recipe(foliot,{type:'occultism:ritual',ingredients:slots,pentacle_id:'test:unchanged'})
        const focus = recipe(keys,{type:'minecraft:crafting_shaped',key:{A:ironAlt}})
        const f = fixture('processing/family_splits',new Map([[foliot,source],[keys,focus]]))
        assert.equal(f.error,null)
        assert(focus.removed)
        assert.deepEqual(f.registered.get(keys).data.key.A,[...ironAlt,feed])
        if (fault==='none') {
            assert(source.removed)
            assert.deepEqual(f.registered.get(foliot).data.ingredients[0],[...ironAlt,feed])
            assert.deepEqual(f.registered.get(foliot).data.ingredients[1],goldAlt)
            assert.deepEqual(f.registered.get(alt).data.ingredients.slice(1,5),Array(4).fill(item('minecraft:gold_nugget')))
        } else {
            assert(!source.removed && !f.registered.has(foliot) && !f.registered.has(alt))
            assert(f.messages.some(line=>line.includes(foliot)))
        }
    }
})

test('alloy mirrors bind exact effective queued charge and retain its conditions', () => {
    const id = 'tconstruct:smeltery/alloys/molten_invar'
    const fluid = (metal,amount)=>({tag:'forge:molten_'+metal,amount})
    const body = {type:'tconstruct:alloy',inputs:[fluid('bronze',180),fluid('nickel',90)],result:fluid('invar',270),
        conditions:[{type:'forge:mod_loaded',modid:'fixture'}]}
    const native = recipe(id,{...body,inputs:[fluid('iron',180),fluid('nickel',90)]})
    const old = new Map([[id,native]])
    const good = fixture('processing/ore_alloys',old,{queued:[recipe(id,body)]})
    assert.equal(good.registered.size,2)
    for (const built of good.registered.values()) assert.deepEqual(built.data.conditions,body.conditions)
    assert(!native.removed)
    for (const drift of [{...body,result:fluid('invar',90)},{...body,inputs:[fluid('bronze',180),fluid('gold',90)]}]) {
        const f = fixture('processing/ore_alloys',old,{queued:[recipe(id,drift)]})
        assert.equal(f.registered.size,0)
        assert(f.messages.some(line=>line.includes('unexpected loaded charge or yield')))
    }
    const rejected = fixture('processing/ore_alloys',old,{queued:[recipe(id,body)],refuse:d=>d.type==='pneumaticcraft:fluid_mixer'})
    assert([...rejected.registered.values()].every(built=>built.removed))
})
test('sensing focus keeps a foreign bill but converts the exact gated three-symbol slate layout', () => {
    const id = 'goety:focus/sensing_focus'
    const s = item('bloodmagic:demonslate')
    const actual = {type:'minecraft:crafting_shaped',pattern:['asa','ses','asa'],key:{a:s,s:s,e:s},result:item('goety:sensing_focus')}
    for (const data of [{type:'minecraft:crafting_shapeless',ingredients:Array(9).fill(s),result:actual.result},
                        {...actual,key:{...actual.key,e:item('goety:empty_focus')}},actual]) {
        const source = recipe(id,data)
        const f = fixture('zz_recipe_clash_remediation',new Map([[id,source]]))
        assert.equal(f.error,null)
        assert.equal(source.removed,data===actual)
        if (data===actual) {
            assert.deepEqual(f.registered.get(id).data.key,{C:{type:'forge:nbt',item:'goety:cursed_cage'},S:s})
        } else assert(f.messages.some(line=>line.includes('exact nine-Demon-Slate')))
    }
})

test('finishing recipes require exact native bills and counts before reauthoring', () => {
    const id = 'quark:building/crafting/compressed/carrot_crate'
    const valid = {type:'minecraft:crafting_shaped',pattern:['AAA','AAA','AAA'],key:{A:item('minecraft:carrot')},
        result:item('quark:carrot_crate'),conditions:[{type:'quark:flag',flag:'carrot_crate'}]}
    for (const data of [valid,{...valid,result:{...valid.result,count:2}},
        {...valid,pattern:['ABA','AAA','AAA'],key:{...valid.key,B:item('test:mandatory')}},
        {...valid,key:{A:{type:'forge:partial_nbt',item:'minecraft:carrot',nbt:{cost:1}}}}]) {
        const original = recipe(id,data)
        const f = fixture('zz_recipe_clash_remediation',new Map([[id,original]]))
        if (data === valid) {
            assert(original.removed)
            const result = f.registered.get(id).data
            assert.deepEqual(result.conditions,valid.conditions)
            assert.deepEqual(result.ingredients,[{type:'forge:nbt',item:'farmersdelight:carrot_crate'},item('minecraft:stick')])
        } else {
            assert(!original.removed && !f.registered.has(id))
            assert(f.messages.some(m=>m.includes('unexpected finishing source bill or output')))
        }
    }
})

test('netherite finishing accepts only the native ingot or its exact unified tag', () => {
    const id = 'tconstruct:common/materials/netherite_nugget_from_ingot'
    const ingot = item('minecraft:netherite_ingot'), unified = {tag:'forge:ingots/netherite'}
    for (const input of [ingot, unified, {tag:'forge:ingots'}, {...unified,nbt:{paid:1}}]) {
        const result = {item:'tconstruct:netherite_nugget',count:9}
        const source = recipe(id,{type:'minecraft:crafting_shapeless',ingredients:[input],result})
        const f = fixture('zz_recipe_clash_remediation',new Map([[id,source]]))
        if (input === ingot || input === unified) {
            assert(source.removed)
            assert.deepEqual(f.registered.get(id).data.ingredients,[{type:'forge:nbt',...ingot},item('minecraft:stick')])
            assert.deepEqual(f.registered.get(id).data.result,result)
        } else assert(!source.removed && !f.registered.has(id))
    }
})

test('shapeless role mappings preserve exact costs and choose the same layout under reordering', () => {
    const n = 'arseng:portable_source_cell_64k'
    const b = 'iceandfire:banners/banner_pattern_fire_head'
    const c = 'createdeco:mossy_red_bricks_from_vine'
    const d = 'immersive_weathering:mossy_bricks_from_vine'
    const expected = {[n]:['ae2:chest','ae2:cell_component_64k','ae2:energy_cell','arseng:source_cell_housing'],
        [b]:['iceandfire:dragon_skull_fire','minecraft:paper'],[c]:['minecraft:bricks','minecraft:vine'],[d]:['minecraft:bricks','minecraft:vine']}
    function inputs(reverse, drift) {
        const rows = Object.entries(expected).map(([id,ingredients])=>[id,recipe(id,{type:'minecraft:crafting_shapeless',
            ingredients:(reverse?ingredients.slice().reverse():ingredients.slice()).map((input,i)=>item(drift===id&&i===0?'test:unknown':input)),
            result:item('test:result'),conditions:[{type:'forge:mod_loaded',modid:'test'}]})])
        return new Map(rows)
    }
    const forward = fixture('zz_recipe_clash_remediation',inputs(false)).registered
    const backward = fixture('zz_recipe_clash_remediation',inputs(true)).registered
    for (const id of Object.keys(expected)) {
        assert.deepEqual(forward.get(id).data,backward.get(id).data)
        assert.deepEqual(Object.values(forward.get(id).data.key).map(i=>i.item),expected[id])
        assert.deepEqual(forward.get(id).data.conditions,[{type:'forge:mod_loaded',modid:'test'}])
        const changed = inputs(true,id)
        const failed = fixture('zz_recipe_clash_remediation',changed)
        assert(!changed.get(id).removed && !failed.registered.has(id))
        if (id===c || id===d) assert(!changed.get(c).removed && !changed.get(d).removed)
    }
})

test('Aether split accepts every mixed vanilla plank grid without duplicating payouts', () => {
    const stick = 'minecraft:stick', bed = 'minecraft:blue_bed'
    const planks = tag('minecraft:planks')
    const native = new Map([[stick,recipe(stick,{type:'minecraft:crafting_shaped',pattern:['#','#'],key:{'#':planks},result:{item:stick,count:4}})],
        [bed,recipe(bed,{type:'minecraft:crafting_shaped',pattern:['###','XXX'],key:{'#':item('minecraft:blue_wool'),X:planks},result:item(bed)})]])
    const f = fixture('zz_recipe_clash_remediation',native,{modLoaded:id=>id==='aether'})
    assert.equal(f.error,null)
    assert(native.get(stick).removed && native.get(bed).removed)
    const ordinary = 'minecraft:oak_planks', aether = 'aether:skyroot_planks', wool = 'minecraft:blue_wool'
    const has = (i,value) => i.item ? i.item===value : i.tag ? (i.tag==='minecraft:planks'?[ordinary,aether].includes(value):value===aether) :
        i.type==='forge:difference' ? has(i.base,value) && !has(i.subtracted,value) : i.children.every(child=>has(child,value))
    const matches = (data, grid)=>[false,true].some(mirror=>data.pattern.every((row,y)=>[...row].every((key,x)=>
        has(data.key[key],grid[y][mirror ? row.length-1-x : x]))))
    for (const id of [stick,bed]) {
        const variants = [...f.registered.values()].filter(row=>row.data.result.item===id).map(row=>row.data)
        assert.equal(variants.length,2)
        const n = id===stick ? 2 : 3
        for (let mask=0; mask < (1<<n); mask++) {
            const bills=Array.from({length:n},(_,index)=>(mask&(1<<index))!==0?aether:ordinary)
            const grid=id===stick ? bills.map(i=>[i]) : [[wool,wool,wool],bills]
            assert.equal(variants.filter(row=>matches(row,grid)).length,mask===(1<<n)-1?0:1,JSON.stringify(grid))
        }
    }
})

test('recipe-clash drift or serializer refusal preserves originals and later independent routes', () => {
    const smelt = (result,input)=>({type:'minecraft:smelting',result,ingredient:item(input),cookingtime:200,experience:0.1})
    const changed = recipe('hexerei:polished_mahogany_pressure_plate',{type:'minecraft:crafting_shaped',pattern:['#'],
        key:{'#':item('hexerei:mahogany_planks')},result:item('hexerei:polished_mahogany_pressure_plate')})
    const shapedSource = recipe('powergrid:crafting/pins',{type:'minecraft:crafting_shapeless',ingredients:[tag('forge:nuggets/copper'),tag('forge:nuggets/copper')],result:item('powergrid:pin')})
    const charcoal = recipe('minecraft:charcoal',smelt('minecraft:charcoal','minecraft:oak_log'))
    const bricks = recipe('immersive_weathering:cracked_bricks',smelt('immersive_weathering:cracked_bricks','minecraft:bricks'))
    const live = recipe('minecraft:shulker_box',{type:'minecraft:crafting_shaped',pattern:['C','#','C'],
        key:{C:item('minecraft:shulker_shell'),'#':tag('forge:chests')},result:item('minecraft:shulker_box')})
    const native = new Map([changed,shapedSource,charcoal,bricks,live].map(r=>[r.getId(),r]))
    const result = fixture('zz_recipe_clash_remediation',native,{refuse:d=>['powergrid:pin','immersive_weathering:cracked_bricks'].includes(d.result?.item)||d.result==='minecraft:charcoal'})
    assert.equal(result.error,null)
    for (const source of [changed,shapedSource,charcoal,bricks]) assert(!source.removed && !result.registered.has(source.getId()))
    assert(live.removed)
    assert.equal(result.registered.get(live.getId()).data.key['#'].type,'forge:difference')
    assert(result.messages.every(line=>line.includes('incomplete')))
    assert.equal(result.messages.length,4)
})