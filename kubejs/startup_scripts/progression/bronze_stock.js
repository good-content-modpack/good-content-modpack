// Tinkers supplies the alloy, tools and tag-conditional casting recipes, but no solids.
const bronzeStockTint = '#e69855'
StartupEvents.registry('item', event => {
    event.create('bronze_ingot').displayName('Bronze Ingot').tag('forge:ingots')
        .texture('minecraft:item/iron_ingot').color(0, bronzeStockTint)
    event.create('bronze_nugget').displayName('Bronze Nugget').tag('forge:nuggets')
        .texture('minecraft:item/iron_nugget').color(0, bronzeStockTint)
})
StartupEvents.registry('block', event => {
    event.create('bronze_block').displayName('Block of Bronze').hardness(5).resistance(6)
        .soundType('metal').requiresTool(true)
        .textureAll('minecraft:block/iron_block').color(0, bronzeStockTint)
        .item(item => item.color(0, bronzeStockTint))
})
