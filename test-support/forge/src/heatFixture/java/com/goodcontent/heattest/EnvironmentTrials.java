package com.goodcontent.heattest;

import com.goodcontent.heatpipes.ColdSweatAmbientSampler;
import com.goodcontent.heatpipes.PipeThermalMath;
import com.goodcontent.heatpipes.api.event.BodyTemperatureEpisodeEvent;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import java.util.ArrayList;
import com.momosoftworks.coldsweat.api.temperature.modifier.BiomeTempModifier;
import com.momosoftworks.coldsweat.api.temperature.modifier.BlockTempModifier;
import com.momosoftworks.coldsweat.api.temperature.modifier.compat.StormTempModifier;
import com.momosoftworks.coldsweat.api.util.Temperature;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.resources.ResourceLocation;
import net.minecraftforge.registries.ForgeRegistries;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import java.util.List;
import static com.goodcontent.heattest.HeatFixture.*;
import static com.momosoftworks.coldsweat.api.util.Temperature.Trait.*;

final class EnvironmentTrials {
    static List<Trial> all() { return List.of(new Ambient(), new Exposure(1), new Exposure(-1), new Episodes()); }

    static final class Ambient extends Trial {
        // Weather2's probe uses BLOCK coordinates as chunk indices. Keep this experiment near origin;
        // A is the deliberately incomplete footprint. Never ask Weather2 to sample A directly.
        final BlockPos full=new BlockPos(0,288,0);
        double expected,neutral;
        boolean armed;
        Ambient(){super("weather_ambient",180);}
        boolean observe() {
            if (tick==0) {
                long chunk = ChunkPos.asLong(0,0);
                boolean alreadyForced = level.getForcedChunks().contains(chunk);
                if (!alreadyForced) {
                    onClose(() -> { if (level.getForcedChunks().contains(chunk))
                        require(level.setChunkForced(0,0,false), "owned ambient force removal failed"); });
                    require(level.setChunkForced(0,0,true), "ambient force acquisition failed");
                }
                var original = level.getBlockState(full);
                require(original.isAir() && level.getBlockEntity(full) == null, "ambient origin is not unoccupied");
                var pipe = java.util.Objects.requireNonNull(ForgeRegistries.BLOCKS.getValue(new ResourceLocation(PIPE))).defaultBlockState();
                BlockEntity[] placed = {null};
                onClose(() -> {
                    if (level.getBlockState(full) == original && level.getBlockEntity(full) == null) return;
                    require(level.getBlockState(full) == pipe && level.getBlockEntity(full) == placed[0], "foreign ambient origin replacement preserved");
                    require(level.setBlockAndUpdate(full,original), "ambient origin restoration failed");
                });
                try { put(full,PIPE); }
                finally { if (level.getBlockState(full) == pipe) placed[0] = level.getBlockEntity(full); }
                put(A,PIPE);
            }
            if (tick<100) {
                if (tick%4==0) level.getChunk(-6+3*(tick/20),-6+3*((tick/4)%5));
                return false;
            }
            if (!armed) {
                if (level.getGameTime()%20!=19) return false;
                for (int x=-6;x<=6;x+=3) for (int z=-6;z<=6;z+=3) level.getChunk(x,z);
                double mc=ColdSweatAmbientSampler.INSTANCE.sampleWorldTemp(level,full);
                neutral=200+(CFG.absoluteZeroOffset()-200)*CFG.ambientBlendRate()-CFG.pipeLossPerTick();
                expected=neutral+mc*CFG.csToHeatScale()*CFG.ambientBlendRate();
                heat(full).setHeat(200); heat(A).setHeat(200);
                sample("before","mc",mc,"full",h(full),"guard",h(A),"expected",expected,"neutral",neutral);
                armed=true;
                return false;
            }
            sample("round","full",h(full),"guard",h(A));
            double actual=h(full);
            require(Math.abs(expected-neutral)>.05,"indistinguishable ambient control");
            near(actual,expected,.05,"Cold Sweat ambient input");
            // An available neutral reading blends toward the offset. Unavailable
            // Weather2 data must skip the blend, not pretend the remote air is 0 MC.
            near(PipeThermalMath.INSTANCE.step(200,CFG.absoluteZeroOffset(),null,null),neutral,.01,"neutral blend");
            require(!level.hasChunk(A.getX(),A.getZ()),"thermal round forced a remote chunk");
            require(ColdSweatAmbientSampler.INSTANCE.samplePipeHeat(level,A)==null,"incomplete probe returned ambient heat");
            double lossOnly=200-CFG.pipeLossPerTick();
            require(Math.abs(lossOnly-neutral)>.05,"indistinguishable missing and neutral controls");
            near(h(A),lossOnly,.01,"Weather2 fallback");
            require(!level.hasChunk(A.getX(),A.getZ()),"guard forced a remote chunk");
            return true;
        }
    }

    /** A signed WORLD response need not exceed comfort limits. Separately challenge the BODY listener. */
    public static final class Episodes extends Trial {
        private final List<BodyTemperatureEpisodeEvent> events = new ArrayList<>();
        Episodes() { super("body_episodes",150); }
        @SubscribeEvent public void changed(BodyTemperatureEpisodeEvent e) { events.add(e); }
        boolean observe() {
            if (tick==0) {
                move(level,A);
                for (int i=0;i<2;i++) Temperature.set(player(level,i),CORE,0);
            }
            if (tick==30) {
                onClose(() -> MinecraftForge.EVENT_BUS.unregister(this));
                MinecraftForge.EVENT_BUS.register(this);
            }
            if (tick==30 || tick==90) Temperature.set(player(level,0),CORE,tick==30?90:-90);
            if (tick==60 || tick==120) Temperature.set(player(level,0),CORE,0);
            if (tick>=30 && tick%30==0) sample("body","subject",Temperature.get(player(level,0),BODY),
                "control",Temperature.get(player(level,1),BODY),"transitions",events.size());
            if (tick<150) return false;
            for (var event : events) sample("transition","stage",event.getStage().name(),"episode",event.getEpisodeId());
            require(events.stream().allMatch(e -> e.getPlayer()==player(level,0)),"unexposed player triggered episode");
            require(events.stream().map(e->e.getStage().name()).toList().equals(List.of(
                "STRESSED_HOT","COMFORT_RESTORED","STRESSED_COLD","COMFORT_RESTORED")),"missing or duplicate body transitions");
            var hot=events.get(0).getEpisodeId(); var cold=events.get(2).getEpisodeId();
            require(!hot.isBlank() && !cold.isBlank() && !hot.equals(cold) && hot.equals(events.get(1).getEpisodeId())
                && cold.equals(events.get(3).getEpisodeId()),"recovery did not pair with its own episode");
            return true;
        }
    }

    static final class Exposure extends Trial {
        final int sign;
        double baseline;
        weather2.weathersystem.wind.WindManager wind;
        Exposure(int sign) { super(sign>0?"player_hot":"player_cold",360); this.sign=sign; }
        double read(int index, Temperature.Trait trait) {return Temperature.get(player(level,index),trait);}
        boolean observe() {
            if (tick==0) {
                // The pad biomes alone don't control Cold Sweat's player WORLD input:
                // 49 samples at 10-block spacing reach 30 blocks in each direction.
                // Cover both grids plus biome interpolation margins in loaded chunks,
                // using strips below the command volume limit in this disposable world.
                if (sign > 0) {
                    var server = level.getServer();
                    for (int x = 15968; x < 16048; x += 16) {
                        for (int z = 15968; z < 16064; z += 16) {
                            require(level.getChunkSource().getChunkNow(x >> 4, z >> 4) != null,
                                "exposure biome control chunk not loaded: " + x + "," + z);
                        }
                        server.getCommands().performPrefixedCommand(server.createCommandSourceStack(),
                            "fillbiome " + x + " 280 15968 " + (x + 15) + " 296 16063 minecraft:plains");
                    }
                }
                // Re-establish the independent exposure control after the ambient trial.
                level.getGameRules().getRule(net.minecraft.world.level.GameRules.RULE_DAYLIGHT).set(false,level.getServer());
                level.setDayTime(6000);
                level.setWeatherParameters(18000,0,false,false);
                // Clear vanilla weather does not fix Weather2 wind. Cold Sweat
                // samples positional speed on each player's own update cadence.
                wind = weather2.ServerTickHandler.getWeatherManagerFor(level.dimension()).getWindManager();
                float previousWind = wind.windSpeedGlobal;
                onClose(() -> wind.windSpeedGlobal = previousWind);
                wind.windSpeedGlobal = 1f;
            }
            if (tick==0) for (int i=0;i<2;i++) {
                var p=PAIR.get(i); var player=player(level,i);
                player.getInventory().clearContent(); player.removeAllEffects();
                player.teleportTo(level,p.getX()+.5,p.getY(),p.getZ()-1.5,0,0);
                player.getFoodData().setFoodLevel(20);
                Temperature.set(player,CORE,0);
                for (int x=0;x<6;x++) if (x!=3) put(p.east(x),PIPE);
            }
            // The players joined at different ticks. A cached biome can predate fillbiome,
            // and a cached block scan can see a different round of pipe cooling. Sample
            // the live environment at the same tick, then let Cold Sweat compute WORLD
            // normally on the next player tick. Never copy one player's inputs to the other.
            if (tick==99 || tick==359) {
                wind.windSpeedGlobal = 1f;
                for (int i=0;i<2;i++) {
                    var subject = player(level,i);
                    require(subject.blockPosition().equals(PAIR.get(i).north(2)), "player moved before environment scan");
                    int storms = 0, biomes = 0, blocks = 0;
                    for (var modifier : Temperature.getModifiers(subject,WORLD)) {
                        if (modifier instanceof StormTempModifier) storms++;
                        else if (modifier.getClass() == BiomeTempModifier.class) biomes++;
                        else if (modifier.getClass() == BlockTempModifier.class) blocks++;
                        else continue;
                        modifier.update(modifier.getLastInput(WORLD),subject,WORLD);
                        System.out.println("BC_HEAT scan " + tick + " " + i + " " + modifier.getClass().getSimpleName()
                            + " " + modifier.getLastInput(WORLD) + " -> " + modifier.getLastOutput(WORLD));
                    }
                    require(storms==1 && biomes==1 && blocks==1, "missing or duplicate live exposure modifiers");
                }
            }
            if (tick<100) return false;
            for (int i=0;i<2;i++) {
                var p=PAIR.get(i);
                require(player(level,i).blockPosition().equals(p.north(2)),"player moved from controlled position");
                require(!level.isRaining() && level.getDayTime()%24000==6000,"weather/time drift: rain="+level.isRaining()+" dayTime="+level.getDayTime());
            }
            if (tick==100) {
                for (var p : PAIR) for (int dx=-30; dx<=30; dx+=10) for (int dz=-30; dz<=30; dz+=10) {
                    var at = p.north(2).offset(dx,0,dz);
                    require(level.isLoaded(at) && level.getBiome(at).is(net.minecraft.world.level.biome.Biomes.PLAINS),
                        "unmatched exposure biome at " + at);
                }
                baseline=read(0,WORLD)-read(1,WORLD);
                sample("baseline","worldA",read(0,WORLD),"worldB",read(1,WORLD),"pipeA",h(A),"pipeB",h(B),
                    "windA",wind.getWindSpeedPositional(A.north(2)),"windB",wind.getWindSpeedPositional(B.north(2)));
                for (int i=0;i<2;i++) {
                    for (var modifier : Temperature.getModifiers(player(level,i),WORLD)) {
                        System.out.println("BC_HEAT baseline " + i + " " + modifier.getClass().getSimpleName()
                            + " " + modifier.getLastInput(WORLD) + " -> " + modifier.getLastOutput(WORLD));
                    }
                }
                near(baseline,0,.08,"unmatched player baselines");
                near(h(A),h(B),.05,"unmatched pipes");
                for (var p : PAIR) {
                    put(p.east(6),sign>0?Surfaces.FIRE:IH+"creative_cold_source");
                    if (sign>0) require(be(p.east(6)).getCapability(ForgeCapabilities.ITEM_HANDLER).resolve().orElseThrow()
                        .insertItem(0,new ItemStack(Items.COAL),false).isEmpty(),"fuel rejected");
                }
                put(A.east(3),PIPE);
            }
            if (tick%20==0) for (int i=0;i<2;i++) {
                var p=PAIR.get(i);
                sample(i==0?"connected":"cut","source",h(p.east(6)),"pipe",h(p),"world",read(i,WORLD),"body",read(i,BODY));
            }
            if (tick<360) return false;
            require(sign*(h(A)-h(B))>5,"no heat at exposed pipe");
            require(sign*(read(0,WORLD)-read(1,WORLD)-baseline)>.02,"no signed Cold Sweat exposure on player");
            return true; // BODY is telemetry, not an assertion that the exposure crossed a damage threshold.
        }
    }
}
