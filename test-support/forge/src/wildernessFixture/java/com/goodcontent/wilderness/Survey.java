package com.goodcontent.wilderness;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Random;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.chunk.ChunkStatus;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.structure.PoolElementStructurePiece;
import net.minecraft.world.level.levelgen.structure.StructureStart;
import net.minecraft.world.level.levelgen.structure.placement.RandomSpreadStructurePlacement;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructurePlaceSettings;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.event.server.ServerStartedEvent;
import net.minecraftforge.fml.common.Mod;

/** Test-only. Generates chunks, so refuse to run without explicit disposable-world opt-in. */
@Mod("bc_range_fixture")
public final class Survey {
    private static final String PREFIX = "good_content:wilderness/";
    private final int side = Integer.getInteger("bc.range.side", 80);
    private final int samples = SurveyOutput.sampleCount(System.getProperty("bc.range.samples", "24"));
    private final ArrayList<StructureStart> finds = new ArrayList<>();
    private ServerLevel world;
    private BufferedWriter log;
    private int index;
    private boolean running;
    private long resumeAt;

    public Survey() {
        if (!Boolean.getBoolean("bc.disposable.range") || side < 16 || side > 256 || side % 8 != 0 || samples < 0)
            throw new IllegalStateException("Disposable survey only; side must be 16..256 in steps of 8");
        MinecraftForge.EVENT_BUS.addListener(this::start);
        MinecraftForge.EVENT_BUS.addListener(this::tick);
    }

    private void start(ServerStartedEvent event) {
        try {
            world = event.getServer().overworld();
            log = Files.newBufferedWriter(Path.of("sites.tsv"), StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            row("survey\t" + side + "\t" + world.getSeed());
            var reg = world.registryAccess().registryOrThrow(Registries.STRUCTURE);
            var sets = world.registryAccess().registryOrThrow(Registries.STRUCTURE_SET);
            for (var set : sets) {
                if (set.placement() instanceof RandomSpreadStructurePlacement p)
                    row("grid\t" + sets.getKey(set) + "\t" + p.spacing() + "\t" + p.separation() + "\t" +
                        set.structures().stream().map(x -> reg.getKey(x.structure().value()) + "=" + x.weight()).toList());
            }
            for (var s : reg)
                row("habitat\t" + reg.getKey(s) + "\t" + s.biomes().stream()
                    .map(b -> b.unwrapKey().orElseThrow().location().toString()).sorted().toList());
            var manager = world.getStructureManager();
            for (var name : manager.listTemplates().filter(n -> n.toString().startsWith(PREFIX)).toList()) {
                var template = manager.get(name).orElseThrow();
                var boxes = template.filterBlocks(BlockPos.ZERO, new StructurePlaceSettings(), Blocks.BARREL);
                row(SurveyOutput.templateRow(name.toString(), boxes, info -> info.nbt()));
            }
            log.flush();
            running = true;
            System.out.println("WILD_BEGIN");
        } catch (Throwable t) { fail(t); }
    }

    private void row(String value) throws IOException { SurveyOutput.row(log, value); }

    private void scan(int x, int z) throws IOException {
        var source = world.getChunkSource();
        var chunk = source.getChunk(x, z, ChunkStatus.STRUCTURE_STARTS, true);
        // Fixed-height biome backdrop, not a surface-height or walkability measurement.
        var biome = source.getGenerator().getBiomeSource().getNoiseBiome(4*x+2, 24, 4*z+2, source.randomState().sampler());
        row("biome\t" + x + "\t" + z + "\t" + biome.unwrapKey().orElseThrow().location());
        var reg = world.registryAccess().registryOrThrow(Registries.STRUCTURE);
        for (var start : chunk.getAllStarts().values()) {
            if (!start.isValid()) continue;
            String id = reg.getKey(start.getStructure()).toString();
            var box = start.getBoundingBox();
            row("start\t" + id + "\t" + x + "\t" + z + "\t" + box.minY() + "\t" + box.maxY() + "\t" + start.getPieces().size());
            if (id.startsWith(PREFIX)) finds.add(start);
        }
    }

    private void inspect(StructureStart start, boolean sightlines) throws IOException {
        var piece = (PoolElementStructurePiece) start.getPieces().get(0);
        var box = piece.getBoundingBox();
        world.getChunkAt(box.getCenter());
        String id = world.registryAccess().registryOrThrow(Registries.STRUCTURE).getKey(start.getStructure()).toString();
        int count = 0;
        for (var p : BlockPos.betweenClosed(box.minX(), box.minY(), box.minZ(), box.maxX(), box.maxY(), box.maxZ())) {
            var block = world.getBlockState(p);
            if (!block.is(Blocks.BARREL)) continue;
            count++;
            row("cache\t" + id + "\t" + p.getX() + "\t" + p.getY() + "\t" + p.getZ() + "\t" +
                world.getBiome(p).unwrapKey().orElseThrow().location() + "\t" + block + "\t" + world.getBlockState(p.above()) +
                "\t" + world.getBlockState(p.below()) + "\t" + piece.getElement());
            if (sightlines) {
                for (int distance : new int[]{30, 60}) {
                    for (int dx : new int[]{-1, 1}) {
                        int x = p.getX() + dx * distance;
                        // Level#getHeight returns the build minimum for an unloaded viewpoint.
                        var camera = world.getChunk(x >> 4, p.getZ() >> 4);
                        int y = camera.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x & 15, p.getZ() & 15) + 1;
                        if (y <= world.getMinBuildHeight()) throw new IllegalStateException("No camera surface");
                        Vec3 eye = new Vec3(x + .5, y + 1.62, p.getZ() + .5);
                        var hit = world.clip(new ClipContext(eye, Vec3.atCenterOf(p), ClipContext.Block.COLLIDER, ClipContext.Fluid.NONE, null));
                        boolean clear = hit.getType() == HitResult.Type.BLOCK && hit.getBlockPos().equals(p);
                        row("ray\t" + id + "\t" + dx*distance + "\t" + clear + "\t" + hit.getBlockPos() + "\t" + y);
                    }
                }
            }
        }
        row("found\t" + id + "\t" + count);
        log.flush();
    }

    private void tick(TickEvent.ServerTickEvent event) {
        if (!running || event.phase != TickEvent.Phase.END || System.nanoTime() < resumeAt) return;
        try {
            if (index < side*side) {
                for (int k = 0; k < 32; k++, index++) scan(index%side - side/2, index/side - side/2);
                if (index % 1024 == 0 || index == side*side) {
                    log.flush();
                    System.out.println("WILD_GRID " + index + " " + finds.size());
                }
                return;
            }
            int n = index++ - side*side;
            if (n == 0) Collections.shuffle(finds, new Random(world.getSeed()));
            if (n < Math.min(finds.size(), samples)) {
                inspect(finds.get(n), n < 4);
                // Let normal server ticks and queued chunk work catch up between remote loads.
                resumeAt = System.nanoTime() + 1_000_000_000L;
                return;
            }
            var report = log;
            log = null; // finish owns close, including failed writes and flushes.
            running = false;
            SurveyOutput.finish(report, "done\t" + side*side + "\t" + finds.size(), () -> System.out.println("WILD_DONE"));
        } catch (Throwable t) { fail(t); }
    }

    private void fail(Throwable error) {
        running = false;
        if (log != null) {
            try { log.close(); }
            catch (IOException cleanup) { error.addSuppressed(cleanup); }
            finally { log = null; }
        }
        error.printStackTrace();
        System.out.println("WILD_FAILED");
    }
}
