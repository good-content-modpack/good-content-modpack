LootJS.modifiers(event => {
    // LootJS conditions are modifier-wide; give each 0–1 drop its own roll.
    for (let i = 0; i < 3; i++) {
        event.addBlockLootModifier("minecraft:gravel")
            .addLoot("minecraft:gunpowder").randomChance(0.0625);
    }
});
