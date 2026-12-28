// Each first Font trip opens a repeatable transport route from its own terrain.
// Vanilla boats, rails, and minecarts retain their ordinary recipes.
ServerEvents.recipes(function (event) {
    var partConstruction = Platform.isLoaded('machine_parts')
    // Nether gold and brick are abundant enough to lay a useful line after one
    // trip. A rail car, cargo car, and steam engine can be built from that line.
    event.shaped('32x minecraft:rail', ['GQG', 'GBG', 'GQG'], {
        G: 'minecraft:gold_ingot', Q: 'minecraft:quartz', B: 'minecraft:nether_brick'
    }).id('kubejs:fonts/nether/rail_batch')

    event.remove({ output: 'littlelogistics:seater_car' })
    var seaterKey = { P: 'minecraft:crimson_planks', G: 'minecraft:gold_ingot', R: 'minecraft:rail' }
    if (partConstruction) { seaterKey.H = 'tconstruct:tool_handle'; seaterKey.L = 'tconstruct:large_plate' }
    event.shaped('littlelogistics:seater_car', partConstruction ? ['PPP', 'GHG', 'RLR'] : ['PPP', 'G G', 'R R'], seaterKey)
        .id('littlelogistics:seater_car')
    event.remove({ output: 'littlelogistics:chest_car' })
    var chestKey = { C: 'minecraft:chest', P: 'minecraft:crimson_planks',
        G: 'minecraft:gold_ingot', R: 'minecraft:rail' }
    if (partConstruction) { chestKey.H = 'tconstruct:tool_handle'; chestKey.L = 'tconstruct:large_plate' }
    event.shaped('littlelogistics:chest_car', partConstruction ? ['HCL', 'PGP', 'R R'] : [' C ', 'PGP', 'R R'], chestKey)
        .id('littlelogistics:chest_car')
    // data/littlelogistics/recipes/steam_locomotive.json replaces the upstream ID
    // and owns both Nether-gated bills. Leave other datapacks' exact IDs alone.

    // Quicksoil itself is the Aether's native fast path. Swets and skyroot
    // turn a small found patch into enough blocks to expand the route.
    event.shapeless('8x aether:quicksoil', [
        'aether:quicksoil', 'aether:swet_ball', 'aether:swet_ball',
        'aether:aether_dirt', 'aether:aether_dirt', 'aether:aether_dirt',
        'aether:aether_dirt', 'aether:aether_dirt'
    ]).id('kubejs:fonts/aether/quicksoil_path')

    // Honey crystals are renewable in the Bumblezone; native honey-bucket
    // recipes then provide Beehemoth lures. A wax saddle avoids loot RNG.
    event.shapeless('2x minecraft:honey_bottle', [
        'the_bumblezone:honey_crystal_shards',
        'the_bumblezone:honey_crystal_shards',
        'minecraft:glass_bottle', 'minecraft:glass_bottle'
    ]).id('kubejs:fonts/bumblezone/honey_bottles')
    event.shaped('minecraft:saddle', ['WWW', 'PHP', 'P P'], {
        W: 'the_bumblezone:carvable_wax',
        P: 'the_bumblezone:pollen_puff', H: 'minecraft:honeycomb'
    }).id('kubejs:fonts/bumblezone/wax_saddle')

    // One consumed collar per tier allows a player to mark three companions.
    event.shaped('timed_expeditions:canvas_collar', [' S ', 'W W', ' S '], {
        S: 'minecraft:string', W: 'minecraft:white_wool'
    }).id('kubejs:fonts/companions/canvas_collar')
    event.shaped('timed_expeditions:iron_collar', [' I ', 'ICI', ' I '], {
        I: 'create:brass_ingot', C: 'timed_expeditions:canvas_collar'
    }).id('kubejs:fonts/companions/iron_collar')
    event.shaped('timed_expeditions:diamond_collar', [' D ', 'DID', ' D '], {
        D: 'minecraft:diamond', I: 'timed_expeditions:iron_collar'
    }).id('kubejs:fonts/companions/diamond_collar')
})
