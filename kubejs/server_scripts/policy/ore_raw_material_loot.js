// Replace raw vanilla metal loot with the authored geological processing feed.
// This applies to block, structure, archaeology, entity and trade loot tables,
// so dimension rewards cannot bypass the same raw-metal identity policy.
var BC_RAW_METAL_LOOT_ROUTES = [
    ['minecraft:iron_ingot', 'kubejs:bronze_ingot'],
    ['minecraft:iron_nugget', 'kubejs:bronze_nugget'],
    ['minecraft:iron_block', 'kubejs:bronze_block'],
    ['alexscaves:uranium', 'fission_reactors:uranium_ingot'],
    ['alexscaves:uranium_shard', 'fission_reactors:uranium_nugget'],
    ['alexscaves:block_of_uranium', 'fission_reactors:uranium_block'],
    ['minecraft:raw_iron', 'ore_deposits:small_ore_chunk_tin_quartz'],
    ['minecraft:raw_copper', 'ore_deposits:small_ore_chunk_copper_bloom'],
    ['minecraft:raw_gold', 'minecraft:gold_nugget'],
    // Existing flat conversions for copper and gold remain independent of the
    // counted raw-iron recovery bill below.
    ['minecraft:raw_copper_block', 'minecraft:copper_block'],
    ['minecraft:raw_gold_block', 'minecraft:gold_block']
]

// One storage block represents nine of the same loose raw-iron payments.
// A full chunk has a different melting/processing bill from nine small ones.
var BC_RAW_IRON_BLOCK_LOOT = {from:'minecraft:raw_iron_block', to:'ore_deposits:small_ore_chunk_tin_quartz', multiplier:9}
function bcExpandRawIronBlockLoot(context) {
    var loot = context.getLoot(), route = BC_RAW_IRON_BLOCK_LOOT
    var max = Item.of(route.to).getMaxStackSize()
    for (var i = loot.size() - 1; i >= 0; i--) {
        var stack = loot.get(i)
        if (String(stack.id) !== route.from || stack.isEmpty()) continue
        var remaining = stack.count * route.multiplier
        loot.set(i, Item.of(route.to, Math.min(max, remaining)))
        for (remaining -= max; remaining > 0; remaining -= max) {
            loot.add(Item.of(route.to, Math.min(max, remaining)))
        }
    }
}

LootJS.modifiers(function (event) {
    var rawMetalLoot
    for (var i = 0; i < BC_RAW_METAL_LOOT_ROUTES.length; i++) {
        var route = BC_RAW_METAL_LOOT_ROUTES[i]
        if (!Item.exists(route[0]) || !Item.exists(route[1])) continue
        if (!rawMetalLoot) rawMetalLoot = event.addLootTableModifier(/^(?!minecraft:empty$).*$/)
        rawMetalLoot.replaceLoot(route[0], route[1], true)
    }
    if (Item.exists(BC_RAW_IRON_BLOCK_LOOT.from) && Item.exists(BC_RAW_IRON_BLOCK_LOOT.to)) {
        // A placed legacy block still drops itself for recovery and decoration.
        event.addLootTableModifier(/^(?!minecraft:empty$|minecraft:blocks\/raw_iron_block$).*$/)
            .apply(bcExpandRawIronBlockLoot)
    }
})
