// Existing merchants keep their serialized offer objects. Filter only retired
// sales, before opening a trade; never reset prices, uses, XP, or other offers.
global.BC_PNCR_SERVICE_OFFERS = [
    'pneumaticcraft:assembly_program_drill',
    'pneumaticcraft:assembly_program_laser',
    'pneumaticcraft:assembly_program_drill_laser',
    'pneumaticcraft:pcb_blueprint',
    'pneumaticcraft:printed_circuit_board',
    'pneumaticcraft:drone'
]

;(function () {
    const ServerPlayer = Java.loadClass('net.minecraft.server.level.ServerPlayer')
    const Villager = Java.loadClass('net.minecraft.world.entity.npc.Villager')
    const WanderingTrader = Java.loadClass('net.minecraft.world.entity.npc.WanderingTrader')
    const VillagerProfession = Java.loadClass('net.minecraft.world.entity.npc.VillagerProfession')
    const Registries = Java.loadClass('net.minecraft.core.registries.BuiltInRegistries')
    const Items = Java.loadClass('net.minecraft.world.item.Items')
    const Potions = Java.loadClass('net.minecraft.world.item.alchemy.Potions')
    const PotionUtils = Java.loadClass('net.minecraft.world.item.alchemy.PotionUtils')
    const pressureSales = new Set(global.BC_PNCR_SERVICE_OFFERS)

    function prohibited(stack, villager) {
        if (stack.is(Items.SPLASH_POTION) || stack.is(Items.LINGERING_POTION) || stack.is(Items.TIPPED_ARROW)) return true
        if (stack.is(Items.POTION)) {
            return !PotionUtils.getPotion(stack).equals(Potions.WATER) || !PotionUtils.getCustomEffects(stack).isEmpty()
        }
        return villager && pressureSales.has(String(Registries.ITEM.getKey(stack.getItem())))
    }

    ForgeEvents.onEvent('net.minecraftforge.event.entity.player.PlayerInteractEvent$EntityInteract', event => {
        const player = event.getEntity()
        const merchant = event.getTarget()
        const villager = merchant instanceof Villager
        if (!(player instanceof ServerPlayer) || player.isSpectator() ||
            (!villager && !(merchant instanceof WanderingTrader)) ||
            !merchant.isAlive() || merchant.isBaby() || merchant.isTrading()) return
        if (villager) {
            const profession = merchant.getVillagerData().getProfession()
            if (profession.equals(VillagerProfession.NONE) || profession.equals(VillagerProfession.NITWIT)) return
        }
        // getOffers returns the authoritative saved list or lazily creates a fresh
        // one. Inspect the actual output, not a simulated trade factory or item ID.
        const offers = merchant.getOffers().iterator()
        while (offers.hasNext()) {
            if (prohibited(offers.next().getResult(), villager)) offers.remove()
        }
    })
})()
