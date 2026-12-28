ServerEvents.recipes(function (event) {
    // Retain the vanilla advancement and saved recipe-book unlock identity.
    event.remove({ id: 'minecraft:campfire' })
    event.shaped('minecraft:campfire', [
        ' S ',
        'SCS',
        'LLL'
    ], {
        S: 'minecraft:stick',
        C: '#minecraft:coals',
        L: '#minecraft:logs'
    }).id('minecraft:campfire')
})
