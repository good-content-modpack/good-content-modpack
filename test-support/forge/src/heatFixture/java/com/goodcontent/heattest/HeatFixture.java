package com.goodcontent.heattest;

import com.google.gson.Gson;
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.event.RegisterCommandsEvent;
import net.minecraftforge.event.TickEvent;
import net.minecraftforge.event.server.ServerStoppingEvent;
import net.minecraftforge.common.util.FakePlayer;
import net.minecraftforge.fml.ModList;
import net.minecraftforge.fml.common.Mod;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.*;

/** Only the console of the instrumented, loopback dedicated session can start a run. */
@Mod("bc_heat_fixture")
public final class HeatFixture {
    static final BlockPos A = new BlockPos(16004, 288, 16004), B = A.south(16);
    static final String[] USERS = {"SmokeClient", "HeatPeer"};
    private final Map<String, Object> report = new LinkedHashMap<>();
    private final List<Map<String,Object>> cases = new ArrayList<>();
    private final Deque<Trial> pending = new ArrayDeque<>();
    private Trial active;
    private String phase;
    private ServerLevel level;
    private long start;
    private static final List<BlockPos> PADS = List.of(A,B,A.east(480));
    private static final net.minecraft.server.level.TicketType<BlockPos> PAD_TICKET =
        net.minecraft.server.level.TicketType.create("bc_heat_pad", Comparator.<BlockPos>naturalOrder());
    private Setup setup;
    private boolean startedOnce;

    private static final class Setup {
        final ServerLevel level;
        final String mode;
        final List<ServerPlayer> peers;
        final List<Trial> plan;
        final long started = System.nanoTime();
        final TrialBoundary rollback = new TrialBoundary(), tickets = new TrialBoundary();
        Setup(ServerLevel level, String mode, List<ServerPlayer> peers, List<Trial> plan) {
            this.level=level; this.mode=mode; this.peers=peers; this.plan=plan;
        }
    }

    public HeatFixture() {
        if (!Boolean.getBoolean("bc.heat.fixture")) throw new IllegalStateException("Disposable test profile required");
        MinecraftForge.EVENT_BUS.addListener(this::commands);
        MinecraftForge.EVENT_BUS.addListener(this::tick);
        MinecraftForge.EVENT_BUS.addListener(this::holdExposureClock);
        MinecraftForge.EVENT_BUS.addListener(this::stopping);
        MinecraftForge.EVENT_BUS.addGenericListener(net.minecraft.world.level.block.entity.BlockEntity.class, GridTrial::attach);
    }

    private void commands(RegisterCommandsEvent event) {
        var root = Commands.literal("bc_heat").requires(s -> TrialBoundary.admitConsole(
                Boolean.getBoolean("bc.heat.fixture"), s.getServer().isDedicatedServer(),
                s.getServer(), s.source, s.getEntity() == null, s.hasPermission(4)));
        for (String mode : List.of("qualify", "restore")) {
            root.then(Commands.literal(mode).executes(ctx -> {
                if (startedOnce) throw new IllegalStateException("one heat run per process");
                var target = ctx.getSource().getServer().overworld();
                var peers = livePeers(target);
                var plan = new ArrayList<Trial>();
                if (mode.equals("qualify")) {
                    plan.addAll(TransferTrials.all());
                    plan.add(new GridTrial());
                    plan.addAll(FoodTrials.all());
                    plan.addAll(EnvironmentTrials.all());
                }
                plan.add(new PersistenceTrial(mode.equals("restore")));
                Setup staged = new Setup(target,mode,peers,List.copyOf(plan));
                startedOnce = true;
                setup = staged;
                try {
                    if (mode.equals("qualify")) {
                        // Wait for the native tickets across ticks, never synchronously generate pads here.
                        for (var p : PADS) {
                            staged.tickets.onClose(() -> target.getChunkSource().removeRegionTicket(PAD_TICKET,new ChunkPos(p),2,p));
                            target.getChunkSource().addRegionTicket(PAD_TICKET,new ChunkPos(p),2,p);
                        }
                    } else activate(staged);
                    return 1;
                } catch (RuntimeException | AssertionError | LinkageError failure) {
                    failSetup(staged,failure);
                    return 0;
                }
            }));
        }
        event.getDispatcher().register(root);
    }

    static ServerPlayer player(ServerLevel level, int i) {
        return Objects.requireNonNull(level.getServer().getPlayerList().getPlayerByName(USERS[i]), USERS[i]);
    }

    private static List<ServerPlayer> livePeers(ServerLevel level) {
        var a=player(level,0); var b=player(level,1);
        Trial.require(a!=b && !a.getUUID().equals(b.getUUID()), "heat fixture requires distinct real peers");
        for(var p:List.of(a,b)) Trial.require(p.isAlive() && !(p instanceof FakePlayer) && p.connection!=null && !p.hasDisconnected(),
                "heat fixture peer not live: " + p.getGameProfile().getName());
        return List.of(a,b);
    }

    static void move(ServerLevel level, BlockPos base) { move(level,base,livePeers(level)); }
    private static void move(ServerLevel level, BlockPos base, List<ServerPlayer> peers) {
        for (int i = 0; i < peers.size(); i++) {
            var player = peers.get(i);
            player.setGameMode(GameType.SURVIVAL);
            player.teleportTo(level, base.getX() + i + .5, base.getY(), base.getZ() - 1.5, 0, 0);
        }
    }

    private void holdExposureClock(TickEvent.PlayerTickEvent event) {
        // Simple Day Length Extender writes the daylight gamerule every world tick.
        // Supply the same noon input before both players sample Cold Sweat; the
        // independent END-tick checks still reject any subsequent drift or rain.
        if (event.phase == TickEvent.Phase.START && level != null && event.player.level() == level
                && active instanceof EnvironmentTrials.Exposure exposure) {
            level.setDayTime(6000);
            exposure.wind.windSpeedGlobal = 1f;
        }
    }

    private void activate(Setup s) {
        var target=s.level;
        Trial.require(livePeers(target).equals(s.peers),"heat fixture peer replaced during setup");
        if(s.mode.equals("qualify")) {
            // Preflight all cells first; a missing headroom chunk never arms trial work.
            var padCells=new LinkedHashMap<BlockPos,net.minecraft.world.level.block.state.BlockState>();
            for(var p:PADS)for(var cursor:BlockPos.betweenClosed(p.offset(-3,-1,-3),p.offset(9,-1,3))) {
                var q=cursor.immutable();
                Trial.require(!target.isOutsideBuildHeight(q) && target.hasChunkAt(q),"unloaded/out-of-height heat fixture pad at " + q);
                var original=target.getBlockState(q);
                Trial.require(target.getBlockEntity(q)==null && (original.isAir() || original.is(Blocks.BEDROCK))
                        && target.isEmptyBlock(q.above()) && target.isEmptyBlock(q.above(2)),"foreign heat fixture pad at " + q);
                padCells.put(q,original);
            }
            for(var entry:padCells.entrySet()) {
                var q=entry.getKey(); var original=entry.getValue(); var bedrock=Blocks.BEDROCK.defaultBlockState();
                if(original==bedrock)continue;
                Trial.require(target.getBlockState(q)==original,"heat fixture pad drift at " + q);
                s.rollback.onClose(()->{
                    Trial.require(target.hasChunkAt(q),"heat fixture rollback chunk no longer loaded at " + q);
                    if(target.getBlockState(q)==original)return;
                    Trial.require(target.getBlockState(q)==bedrock&&target.getBlockEntity(q)==null,"foreign heat fixture replacement at " + q);
                    Trial.require(target.setBlockAndUpdate(q,original),"heat pad rollback failed at " + q);
                });
                Trial.require(target.setBlockAndUpdate(q,bedrock)&&target.getBlockState(q)==bedrock,"heat pad placement failed at " + q);
            }
            var data=target.getServer().getWorldData().overworldData();
            long oldDay=target.getDayTime(); int clear=data.getClearWeatherTime(),rain=data.getRainTime(),thunder=data.getThunderTime();
            boolean raining=data.isRaining(),thundering=data.isThundering();
            s.rollback.onClose(()->target.setDayTime(oldDay));
            s.rollback.onClose(()->{ data.setClearWeatherTime(clear); data.setRainTime(rain); data.setThunderTime(thunder); data.setRaining(raining); data.setThundering(thundering); });
            target.setDayTime(6000);
            target.setWeatherParameters(18000,0,false,false);
            for(var key:List.of(GameRules.RULE_DAYLIGHT,GameRules.RULE_WEATHER_CYCLE,GameRules.RULE_DOMOBSPAWNING)) {
                var rule=target.getGameRules().getRule(key); boolean old=rule.get();
                s.rollback.onClose(()->rule.set(old,target.getServer()));
                rule.set(false,target.getServer());
            }
        }
        for(var p:s.peers) {
            var origin=p.position(); var originLevel=p.serverLevel(); var mode=p.gameMode.getGameModeForPlayer();
            float yaw=p.getYRot(),pitch=p.getXRot();
            s.rollback.onClose(()->{
                if(p.server.getPlayerList().getPlayer(p.getUUID())!=p || p.hasDisconnected() || !p.isAlive())return;
                p.setGameMode(mode); p.teleportTo(originLevel,origin.x,origin.y,origin.z,yaw,pitch);
            });
        }
        move(target,A,s.peers);
        var ticketFailure=s.tickets.close(null);
        if(ticketFailure!=null)throw new IllegalStateException("heat pad ticket release failed",ticketFailure);
        Map<String,String> mods = new TreeMap<>();
        ModList.get().getMods().forEach(m -> mods.put(m.getModId(), m.getVersion().toString()));
        report.put("phase",s.mode); report.put("seed",target.getSeed()); report.put("cases",cases); report.put("mods",mods);
        pending.addAll(s.plan);
        start=target.getGameTime(); phase=s.mode; level=target;
        s.rollback.commit(); setup=null;
    }

    private void failSetup(Setup staged, Throwable failure) {
        // Restore while tickets are still held, then independently drain every acquired ticket.
        staged.tickets.close(staged.rollback.close(failure));
        setup=null; level=null; phase=null; pending.clear(); report.clear();
        com.mojang.logging.LogUtils.getLogger().error("Heat fixture setup failed; no qualification report",failure);
    }

    private void stopping(ServerStoppingEvent event) {
        if(setup!=null&&setup.level.getServer()==event.getServer())failSetup(setup,new IllegalStateException("server stopped during heat preparation"));
        if(level==null||level.getServer()!=event.getServer())return;
        if(active!=null)active.abort(level.getGameTime(),new IllegalStateException("server stopped during heat trial"));
        active=null; pending.clear(); level=null;
    }

    private void tick(TickEvent.ServerTickEvent event) {
        if (event.phase != TickEvent.Phase.END) return;
        var staged=setup;
        if(staged!=null&&staged.level.getServer()==event.getServer()) {
            try {
                Trial.require(System.nanoTime()-staged.started<120_000_000_000L,"heat pad setup exceeded deadline");
                Trial.require(livePeers(staged.level).equals(staged.peers),"heat fixture peer replaced while loading pads");
                for(var p:PADS)if(staged.level.getChunkSource().getChunkNow(p.getX()>>4,p.getZ()>>4)==null)return;
                activate(staged);
            }catch(RuntimeException | AssertionError | LinkageError failure){failSetup(staged,failure);}
        }
        if(level==null||level.getServer()!=event.getServer())return;
        long now = level.getGameTime();
        if (now - start == 60 && phase.equals("qualify")) {
            // fillbiome rejects unloaded corners. Both platforms now have real player tickets.
            level.getServer().getCommands().performPrefixedCommand(level.getServer().createCommandSourceStack(),
                "fillbiome 16000 276 16000 16015 300 16031 minecraft:plains");
        }
        if (now - start < 80) return; // let both clients' ticket radii settle
        if (active == null) {
            active = pending.poll();
            if (active == null) {
                publish("heat-" + phase, report);
                level = null;
                return;
            }
            active.begin(level, now);
        }
        if (active.advance(now)) {
            cases.add(active.result);
            active = null;
        }
    }

    static void publish(String name, Object data) {
        try {
            Path temp = Path.of(name + ".tmp");
            Files.writeString(temp, new Gson().toJson(data));
            Files.move(temp, Path.of(name + ".json"), StandardCopyOption.ATOMIC_MOVE);
        } catch (IOException e) { throw new UncheckedIOException(e); }
    }
}
