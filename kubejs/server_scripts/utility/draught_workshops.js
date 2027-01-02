// A template cannot store an absolute leash position before rotation and placement.
// Consume the tagged marker once on the server, outside the entity join callback.
EntityEvents.spawned('minecraft:marker', event => {
    const marker = event.entity
    if (!marker.tags.contains('gc_draught_socket')) return
    event.server.scheduleInTicks(2, () => {
        if (!marker.isAlive()) return
        const level = marker.level
        const pos = marker.blockPosition().below()
        marker.discard()
        if (!level.isLoaded(pos) || level.random.nextBoolean()) return
        const crank = level.getBlock(pos)
        if (crank.id != 'createhorsepower:horse_crank' || crank.properties.has_worker != 'false') return
        const horse = level.createEntity('minecraft:horse')
        // Keep the initial pair in one chunk even at negative chunk boundaries.
        const offset = (pos.x & 15) < 8 ? 2 : -2
        horse.setPos(pos.x + offset + 0.5, pos.y, pos.z + 0.5)
        if (!level.noCollision(horse, horse.boundingBox)) return
        horse.spawn()
        if (!horse.isAddedToWorld()) return
        const Knot = Java.loadClass('net.minecraft.world.entity.decoration.LeashFenceKnotEntity')
        horse.setLeashedTo(Knot.getOrCreateKnot(level, pos), true)
        crank.set('createhorsepower:horse_crank', {has_worker:'true',small_worker:'false',medium_worker:'false',large_worker:'true'})
    })
})
