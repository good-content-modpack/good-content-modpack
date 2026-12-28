// STORE-01 is a recipe restriction for the two backpack jukebox upgrades.
// Sophisticated Core's enabledItems governs recipes, not item registration;
// the dedicated override can enable entries so these removals apply on both.
// Do not disable playback or modify already-installed upgrades/discs. Vanilla
// jukebox and Sophisticated Storage behavior are outside this restriction.
ServerEvents.recipes(function (event) {
    event.remove({ id: 'sophisticatedbackpacks:jukebox_upgrade' })
    event.remove({ id: 'sophisticatedbackpacks:advanced_jukebox_upgrade' })
})
