// Standalone fallback only. With Compat Fixes installed its shared client/server policy owns both events.
if (!Platform.isLoaded('cross_mod_fixes')) {
    const TagKey = Java.loadClass('net.minecraft.tags.TagKey')
    const Registries = Java.loadClass('net.minecraft.core.registries.Registries')
    const ResourceLocation = Java.loadClass('net.minecraft.resources.ResourceLocation')
    const weaponsTag = TagKey.create(Registries.ITEM, new ResourceLocation('cross_mod_fixes', 'combat_first'))
    // A TagKey is an identity, not a snapshot. ItemStack.is consults the live synced tag.
    ForgeEvents.onEvent('net.minecraftforge.event.entity.player.PlayerInteractEvent$LeftClickBlock', function (event) {
        if (String(event.getAction()) !== 'ABORT' && event.getItemStack().is(weaponsTag)) event.setCanceled(true)
    })
    ForgeEvents.onEvent('net.minecraftforge.event.level.BlockEvent$BreakEvent', function (event) {
        if (event.getPlayer().getMainHandItem().is(weaponsTag)) event.setCanceled(true)
    })
}
