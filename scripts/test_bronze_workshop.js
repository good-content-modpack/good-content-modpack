// Regression checks for the late rewrite. Run with node scripts/test_bronze_workshop.js.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const root = path.join(__dirname, '..')
const recipes = new Map(), originals = [], queued = []
function add(id, data, queue = originals) {
    const recipe = {getId: () => id, serialize() {}, json:JSON.stringify(data), removed:false}
    queue.push(recipe)
    return recipe
}
const tier = {type:'sophisticatedstorage:storage_tier_upgrade', key:{I:{tag:'forge:ingots/iron'}, B:{tag:'forge:storage_blocks/iron'}},
    result:{item:'sophisticatedstorage:iron_chest',count:2},conditions:[{tag:'forge:ingots/iron'}]}
add('sophisticatedstorage:double_iron_chest', tier)
add('sophisticatedstorage:advanced_magnet_upgrade', tier)
add('dawnoftimebuilder:cast_iron_teacup_decorated', {type:'minecraft:crafting_shaped',key:{I:{item:'minecraft:iron_ingot'}, B:{item:'create:brass_ingot'}}}, queued)
add('dawnoftimebuilder:cast_iron_teacup_gray', {type:'minecraft:crafting_shaped',key:{I:[{item:'iron_ingot'},{item:'iron_nugget'},{item:'iron_block'}],
    X:{item:'create:brass_ingot',nbt:{item:'iron_ingot'}}}}, queued)
const obsolete = ['aether:iron_ring','aether:iron_gloves','aether:iron_pendant','armoroftheages:iron_plate_armor_feet',
    'armoroftheages:iron_plate_armor_chest','armoroftheages:iron_plate_armor_head','armoroftheages:iron_plate_armor_legs',
    'fallout_wastelands_:tire_ironcraft','fallout_wastelands_:tire_ironcraft_2','fallout_wastelands_:steelcompositecraft',
    'createdeco:iron_catwalk_forge','createdeco:compacting/industrial_iron_ingot','framedblocks:framing_saw/framed_iron_gate',
    'epicfight:iron_longsword','quark:building/crafting/iron_ladder','tconstruct:smeltery/casting/metal/steel/block']
for (const id of obsolete) add(id,{})
for (const id of ['aether:iron_gloves_repairing','aether:ice_ring_from_freezing','create:industrial_iron_block_from_ingots_iron_stonecutting','create:brass_ladder_from_ingots_brass_stonecutting']) add(id,{})
for (const item of ['iron_ring','iron_pendant']) {
    const id='kubejs:metal_stock/melt/aether/'+item
    add(id,{},queued); obsolete.push(id)
}
const melt = 'tconstruct:smeltery/melting/metal/iron/'
for (const item of ['ingot','bucket']) add(melt+item,{type:'tconstruct:melting',result:{tag:'forge:molten_iron',amount:item==='bucket'?270:90}})
const fuel = 'tconstruct:smeltery/alloys/molten_invar'
add(fuel,{type:'tconstruct:alloy',inputs:[{tag:'forge:molten_iron',amount:180},{tag:'forge:molten_nickel',amount:90}], result:{tag:'forge:molten_invar',amount:270}})
add('fallout_wastelands_:wrenchcraft',{type:'minecraft:crafting_shaped',key:{I:{tag:'forge:ingots/steel'},N:{tag:'forge:nuggets/steel'},R:{item:'fallout_wastelands_:tire_iron'}}})
add('tconstruct:tools/materials/iron/ingot',{type:'tconstruct:material',material:'tconstruct:iron'})
const reactor = 'fission_reactors:'
const casing = reactor+'fabrication/fission_reactor_casing'
const alloy = reactor+'mixing/thermoconducting_alloy'
const coolant = reactor+'mixing/aluminum_nak'
const casingLeaf = {type:'minecraft:crafting_shaped',key:{S:{tag:'forge:ingots/steel'},I:{item:'create:iron_sheet'},C:{tag:'forge:ingots/lead'}}}
add(casing,casingLeaf)
const wrapped = reactor+'fabrication/heat_exchanger_casing'
const conditions = [{type:'forge:tag_empty',tag:'forge:ingots/steel'}]
add(wrapped,{type:'forge:conditional',recipes:[{conditions,recipe:casingLeaf}]})
add(reactor+'fabrication/turbine_casing',{type:'forge:conditional',recipes:[{conditions,recipe:{type:'minecraft:crafting_special'}}]})
add(alloy,{type:'create:mixing',ingredients:[{item:'create:copper_sheet'},{tag:'forge:ingots/steel'}]})
add(coolant,{type:'create:mixing',ingredients:[{tag:'forge:ingots/aluminum'},{fluid:reactor+'nak',amount:144}]})
const alternate = reactor+'fabrication/lead_fission_heat_sink'
add(alternate,{type:'minecraft:crafting_shaped',key:{C:{type:'fixture:counted',count:3,
    ingredient:[{tag:'forge:ingots/lead',count:2},{tag:'forge:ingots/aluminum',count:4}]}}})
const unsupported = reactor+'fabrication/aluminum_fission_heat_sink'
add(unsupported,{type:'minecraft:crafting_shaped',key:{C:{tag:'forge:ingots/aluminum',nbt:{Required:1}}}})
const put = data => ({id:id=>{assert(!recipes.has(id),id); recipes.set(id,data)}})
global.ServerEvents = {recipes:callback => callback({forEachRecipe:(_,fn)=>originals.forEach(fn), addedRecipes:queued,
    custom:put, shaped:(result,pattern,key)=>put({result,pattern,key})})}
require('../kubejs/server_scripts/compat/reviewed/bronze_workshop.js')
for (const r of originals.concat(queued)) assert.equal(r.removed,obsolete.includes(r.getId())||recipes.has(r.getId()),r.getId())
for (const id of obsolete) assert(!recipes.has(id),id)
assert(!recipes.has('sophisticatedstorage:advanced_magnet_upgrade'))
assert.deepEqual(recipes.get(casing).key,{S:{tag:'forge:ingots/bronze'},I:{item:'create:iron_sheet'},C:{item:'fallout_wastelands_:lead_ingot'}})
assert.deepEqual(recipes.get(wrapped),{type:'forge:conditional',recipes:[{conditions,recipe:recipes.get(casing)}]})
assert(!recipes.has(reactor+'fabrication/turbine_casing'))
assert.deepEqual(recipes.get(alloy).ingredients,[{item:'create:copper_sheet'},{tag:'forge:ingots/bronze'}])
assert.deepEqual(recipes.get(coolant).ingredients,[{item:'fallout_wastelands_:aluminum_ingot'},{fluid:reactor+'nak',amount:144}])
assert.deepEqual(recipes.get('sophisticatedstorage:double_iron_chest'),{...tier,key:{I:{tag:'forge:ingots/brass'},B:{tag:'forge:storage_blocks/brass'}}})
assert.equal(recipes.get('dawnoftimebuilder:cast_iron_teacup_decorated').key.I.item,'create:brass_ingot')
const aliases=recipes.get('dawnoftimebuilder:cast_iron_teacup_gray').key
assert.deepEqual(aliases.I.map(i=>i.item),['create:brass_ingot','create:brass_nugget','create:brass_block'])
assert.equal(aliases.X.nbt.item,'iron_ingot')
assert.deepEqual(recipes.get(alternate).key.C,{type:'fixture:counted',count:3,
    ingredient:[{item:'fallout_wastelands_:lead_ingot',count:2},{item:'fallout_wastelands_:aluminum_ingot',count:4}]})
assert(!recipes.has(unsupported))
assert.deepEqual(recipes.get('fallout_wastelands_:wrenchcraft').key,{I:{tag:'forge:ingots/bronze'},N:{tag:'forge:nuggets/bronze'},R:{item:'fallout_wastelands_:tire_iron'}})
assert.equal(recipes.get('tconstruct:tools/materials/iron/ingot').material,'tconstruct:bronze')
assert.deepEqual(recipes.get(fuel).inputs,[{tag:'forge:molten_bronze',amount:180},{tag:'forge:molten_nickel',amount:90}])
assert.deepEqual(recipes.get(melt+'ingot').result,{tag:'forge:molten_bronze',amount:90})
assert.deepEqual(recipes.get(melt+'bucket').result,{tag:'forge:molten_copper',amount:270})
assert.deepEqual(recipes.get('kubejs:hand_workshop/copper_bucket'),{result:'minecraft:bucket',pattern:[' S ','C C',' C '],key:{S:'minecraft:string',C:'#forge:ingots/copper'}})
const products = require('../kubejs/config/ore_products.json')
assert(!products.families.ironstone)
assert.equal(Object.keys(products.families).length,8)
for (const [name,family] of Object.entries(products.families)) {
    const rows=['string','andesite','zinc','brass'].flatMap(mesh=>[family[mesh].dry,family[mesh].wet])
    assert.equal(new Set(rows.map(row=>row[0])).size,8,name)
    for (const row of rows) {
        const ids=[family.primary,...row].map(key=>products.nuggets[key]||products.minerals[key])
        assert(ids.every(Boolean) && !ids.includes('minecraft:iron_nugget'),name)
        assert.equal(new Set(ids).size,4,name)
    }
}
for (const name of ['config/adlods/Deposits/iron.cfg','config/adlods/Deposits/iron_echo.cfg',
    'kubejs/data/ore_deposits/worldgen/placed_feature/ironstone_home.json','kubejs/data/ore_deposits/worldgen/placed_feature/ironstone_echo.json']) assert(!fs.existsSync(path.join(root,name)),name)
console.log('PASS workshop tiers, steel substitutions, relic exclusions, bronze stock, copper bootstrap and 64 sifts')
