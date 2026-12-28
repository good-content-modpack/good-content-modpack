const {test} = require('node:test')
const assert = require('node:assert/strict')
const {readFileSync} = require('node:fs')
const {resolve} = require('node:path')
const vm = require('node:vm')
const kube = resolve(__dirname, '../../../kubejs')
const run = (script, bindings) => vm.runInNewContext(readFileSync(resolve(kube, script + '.js'), 'utf8'), bindings)

test('dragon routes keep an existing Elytra and four scales pay for only one fresh wing', () => {
    const installed = new Map(), warnings = [], originals = new Map()
    const changedId = 'tconstruct:tools/armor/slime_skull/dragon_scale'
    const doneId = 'bloodmagic:flask/flask_lingering'
    const errorId = 'goety:void_staff'
    for (const [id,data] of [[changedId, {cast:{item:'minecraft:dragon_head'},conditions:[{item:'minecraft:dragon_head'}]}],
                            [doneId,{input:{tag:'forge:bloods/dragon'}}],
                            [errorId,{input:{type:'forge:nbt',item:'minecraft:dragon_breath',nbt:{strict:1}}}]]) {
        originals.set(id,{json:JSON.stringify(data),serialize(){},removed:false})
    }
    const create = data => ({id:id=>installed.set(id,JSON.parse(JSON.stringify(data)))})
    run('server_scripts/policy/closed_end_dragon_replacements', {
        ServerEvents:{recipes: fn => fn({replaceInput(){},remove(){},custom:create,shapeless:create,
            forEachRecipe({id}, callback){ if (originals.has(id)) callback(originals.get(id)) },
            shaped(result,pattern,key) {const data={result,pattern,key};return {keepIngredient(input){data.keep=input;return create(data)}}}
        })}, Platform:{isLoaded:id => id === 'bloodmagic' || id === 'tconstruct'},
        console:{warn: message => warnings.push(message)}
    })
    assert.deepEqual(installed.get(changedId), {cast:{tag:'forge:skulls/dragon'},conditions:[{item:'minecraft:dragon_head'}]})
    assert(originals.get(changedId).removed)
    assert(!originals.get(doneId).removed && !installed.has(doneId))
    assert(!originals.get(errorId).removed && warnings.some(line => line.includes(errorId)))
    assert(!warnings.some(line => line.includes('complicated_bees:temp_unit')))
    assert(installed.has('kubejs:dragon_ecology/tconstruct_scale_from_quark'))
    assert(installed.has('kubejs:create_deco/netherite_sheet_restore'))
    const wing = installed.get('kubejs:dragon_ecology/quark_elytra_duplication')
    assert.equal(wing.result,'minecraft:elytra')
    assert.equal(wing.keep,'minecraft:elytra')
    assert.equal(wing.pattern.join('').replace(/[^S]/g,'').length,4)
    assert.deepEqual(wing.key,{S:'#forge:scales/dragon',E:'minecraft:elytra'})
})

class ServerPlayer {
    constructor(origin='minecraft:overworld', admin=false, spectator=false) {Object.assign(this,{origin,admin,spectator})}
    level(){return {dimension:()=>({location:()=>this.origin})}}
    hasPermissions(level){return level === 2 && this.admin}
    isSpectator(){return this.spectator}
}

test('the closed End blocks ordinary server-player entrance but not exit or administration', () => {
    let callback
    run('startup_scripts/policy/closed_end_access', {
        Java:{loadClass:name=>{assert(name.endsWith('.ServerPlayer'));return ServerPlayer}},
        ForgeEvents:{onEvent(name, fn){assert(name.endsWith('.EntityTravelToDimensionEvent'));callback=fn}}
    })
    function travel(entity, destination) {
        let canceled = false
        callback({getEntity:()=>entity,getDimension:()=>({location:()=>destination}),setCanceled: state => canceled=state})
        return canceled
    }
    assert(travel(new ServerPlayer(),'minecraft:the_end'))
    assert(!travel(new ServerPlayer('minecraft:the_end'),'minecraft:overworld'))
    assert(!travel(new ServerPlayer('minecraft:overworld',true),'minecraft:the_end'))
    assert(!travel({},'minecraft:the_end'))
    assert(!travel(new ServerPlayer(),'minecraft:the_nether'))
})

const value = label => ({equals(other){return this === other}, label})
const NONE = value('none'), NITWIT = value('nitwit'), FLETCHER = value('fletcher'), WATER = value('water')
class Merchant {
    constructor(offers, options={}) {Object.assign(this,{offers,xp:71,...options})}
    isAlive(){return true}
    isBaby(){return !!this.baby}
    isTrading(){return !!this.trading}
    getOffers(){
        let index = 0
        return {iterator:()=>({hasNext:()=>index < this.offers.length,next:()=>this.offers[index++],
            remove:()=>this.offers.splice(--index,1)})}
    }
}
class Villager extends Merchant {getVillagerData(){return {getProfession:()=>this.profession || FLETCHER}}}
class WanderingTrader extends Merchant {}
const keys = ['SPLASH_POTION','LINGERING_POTION','TIPPED_ARROW','POTION']
const ItemTypes = Object.fromEntries(keys.map(key=>[key,key]))
const offer = (id, kind, potion, custom=false, cosmetics={}) => ({uses:4, specialPrice:3, demand:9,
    getResult:()=>({is: item=>item===kind,getItem:()=>id,potion,custom,...cosmetics})})

test('saved offers keep original identity, usage, price and XP for unaffected trades', () => {
    const callbacks = [], global = {}
    const classes = {ServerPlayer,Villager,WanderingTrader,VillagerProfession:{NONE,NITWIT},
        BuiltInRegistries:{ITEM:{getKey:String}},Items:ItemTypes,Potions:{WATER},
        PotionUtils:{getPotion: stack=>stack.potion,getCustomEffects:stack=>({isEmpty:()=>!stack.custom})}}
    run('startup_scripts/policy/saved_merchant_offers', {global, Java:{loadClass:name=>classes[name.split('.').at(-1)]},
        ForgeEvents:{onEvent: (name,callback)=>{assert(name.endsWith('$EntityInteract')); callbacks.push(callback)}}})
    const [interaction] = callbacks
    const player = new ServerPlayer()
    const harmless = [offer('minecraft:stone'), offer('minecraft:potion','POTION',WATER),
        offer('minecraft:potion','POTION',WATER,false,{displayName:'Named water', color:123})]
    const retired = [offer('minecraft:tipped_arrow','TIPPED_ARROW'),
        offer('minecraft:potion','POTION',WATER,true,{displayName:'Named effect-bearing water'}),
        offer('minecraft:potion','POTION',value('strength')),
        offer('minecraft:potion','POTION',value('healing'),false,{displayName:'Renamed heal', color:999})]
    const pressureTrades = global.BC_PNCR_SERVICE_OFFERS.map(id=>offer(id))
    const entries = [...harmless, ...retired, ...pressureTrades]
    const use = (target, actor=player) => interaction({getTarget:()=>target,getEntity:()=>actor})
    const seller = new Villager(entries.slice())
    use(seller)
    use(seller)
    assert.deepEqual(seller.offers,harmless)
    assert.equal(seller.offers[0],entries[0]);assert.equal(seller.offers[1],entries[1]);assert.equal(seller.xp,71)
    assert.equal(seller.offers[0].uses,4);assert.equal(seller.offers[1].specialPrice,3)
    const wanderer = new WanderingTrader(entries.slice())
    use(wanderer)
    assert.deepEqual(wanderer.offers,[...harmless,...pressureTrades])
    for (const unavailable of [{trading:true},{baby:true},{profession:NONE},{profession:NITWIT}]) {
        const merchant = new Villager(entries.slice(),unavailable)
        use(merchant)
        assert.deepEqual(merchant.offers,entries)
    }
    const spectator = new Villager(entries.slice())
    use(spectator,new ServerPlayer('minecraft:overworld',false,true))
    assert.deepEqual(spectator.offers,entries)
})
