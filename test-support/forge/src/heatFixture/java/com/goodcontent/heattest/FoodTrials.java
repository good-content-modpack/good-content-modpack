package com.goodcontent.heattest;

import com.goodcontent.watercollection.NativeDrinkProduction;
import com.goodcontent.heatpipes.food.FoodThermalService;
import com.goodcontent.heatpipes.food.NativePlacedAgeData;
import net.minecraftforge.event.level.BlockEvent;
import com.goodcontent.spicesandseasoning.api.event.NativePlacedServingEvent;
import com.goodcontent.spicesandseasoning.seasoning.KaleidoscopePlacedFood;
import com.chefmooon.ubesdelight.common.crafting.forge.BakingMatRecipeImpl;
import com.chefmooon.ubesdelight.common.crafting.ingredient.ChanceResult;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.NonNullList;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.Container;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.SimpleContainer;
import net.minecraft.world.item.*;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.Recipe;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;
import net.minecraftforge.common.MinecraftForge;
import net.minecraftforge.common.capabilities.ForgeCapabilities;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.items.ItemStackHandler;
import net.minecraftforge.items.wrapper.RecipeWrapper;
import net.minecraftforge.registries.ForgeRegistries;
import top.theillusivec4.curios.api.CuriosApi;
import top.theillusivec4.curios.api.type.inventory.IDynamicStackHandler;
import vectorwing.farmersdelight.common.crafting.CookingPotRecipe;
import java.util.*;
import static com.goodcontent.heattest.HeatFixture.*;
import static com.goodcontent.heattest.Trial.*;

final class FoodTrials {
    static final String KEY = "heat_pipes_food", KC = "kaleidoscope_cookery:";
    static final FoodThermalService FOOD = FoodThermalService.INSTANCE;
    static List<Trial> all() {
        return List.of(new Storage(),new Drying(),new Gate(true),new Gate(false),new Drinks(),new Serving(),new Carried());
    }
    static ItemStack item(String id) {
        var stack = new ItemStack(Objects.requireNonNull(ForgeRegistries.ITEMS.getValue(new ResourceLocation(id))));
        require(!stack.isEmpty(),"absent item " + id);
        return stack;
    }
    static CompoundTag age(ItemStack stack) {
        var tag=stack.getTagElement(KEY);
        require(tag!=null && tag.contains("decay") && tag.contains("last_time"),"lost food age: "+stack);
        return tag;
    }
    static ItemStack seed(ItemStack stack,long time,double decay) {
        FOOD.state(stack,FoodThermalService.Storage.AMBIENT,time).putDouble("decay",decay);
        near(age(stack).getDouble("decay"),decay,0,"age seed");
        return stack;
    }

    static final class Storage extends Trial {
        Storage(){ super("thermal_storage",100); }
        boolean observe() {
            if (tick==0) for (var p : PAIR) {
                put(p,IH+"creative_cold_source");
                if (p.equals(A)) put(p.east(),PIPE);
                put(p.east(2),"minecraft:barrel");
                put(p.east(5),IH+"creative_heat_source");
                put(p.east(6),PIPE);
                put(p.east(7),"minecraft:barrel");
            }
            if (tick!=20 && tick!=100) return false;
            for (var p : List.of(A.east(2),B.east(2),A.east(7))) {
                Container barrel=(Container)be(p);
                if (tick==20) barrel.setItem(0,seed(new ItemStack(Items.BEEF),level.getGameTime(),.25));
                else barrel.setItem(1,new ItemStack(Items.APPLE)); // real inventory mutation forces lazy settlement
                barrel.setChanged();
                var stack=barrel.getItem(0);
                var state=age(stack);
                boolean cold=p.equals(A.east(2));
                sample(cold?"cold":p.equals(B.east(2))?"cut":"hot", "decay",state.getDouble("decay"),
                    "rate",state.getDouble("rate"),"settled",state.getLong("last_time"),"frozen",FOOD.isFrozen(stack));
                require(FOOD.isFrozen(stack)==cold && state.getLong("last_time")==level.getGameTime(),"wrong storage state or settlement");
                double elapsed=cold?0:tick-20;
                near(state.getDouble("decay"),.25+elapsed/(24000*FOOD.profile(stack).getDays()),1e-9,"elapsed age");
            }
            require(h(A.east())<90 && h(A.east(6))>150,"thermal gradient not established");
            return tick==100;
        }
    }

    static final class Drying extends Trial {
        Drying() { super("hexerei_drying",0); }
        @SuppressWarnings("unchecked") boolean observe() {
            var recipe=(Recipe<SimpleContainer>)level.getRecipeManager().byKey(new ResourceLocation("kubejs:food/drying_rack/beef")).orElseThrow();
            require(recipe.getClass().getName().startsWith("net.joefoxe.hexerei."),"not a live Hexerei recipe");
            for (double decay : new double[]{.25,1.25}) {
                var input=seed(new ItemStack(Items.BEEF),level.getGameTime(),decay);
                var rack=new SimpleContainer(input);
                boolean matches=recipe.matches(rack,level);
                sample(decay<1?"fresh":"stale","decay",decay,"matched",matches);
                require(matches==(decay<1),"rack freshness gate");
                if (matches) {
                    var output=recipe.assemble(rack,level.registryAccess());
                    require(output.is(item(IH+"dried_beef").getItem()) && age(output).equals(age(input)),"drying reset age");
                }
            }
            return true;
        }
    }

    /** Broad ingredients deliberately admit BOTH items, so a native ingredient mismatch cannot pass the negative. */
    static final class Gate extends Trial {
        final boolean pot;
        Gate(boolean pot) { super(pot?"farmers_pot":"ubes_mat",0); this.pot=pot; }
        boolean observe() {
            var id=new ResourceLocation("bc_heat_fixture:gate");
            var dried=item(IH+"dried_beef");
            var both=Ingredient.of(Items.BEEF,dried.getItem());
            var ingredients=NonNullList.of(Ingredient.EMPTY,both);
            var output=new ItemStack(Items.COOKED_BEEF);
            Recipe<RecipeWrapper> recipe=pot ? new CookingPotRecipe(id,"",null,ingredients,output,ItemStack.EMPTY,0,20)
                : new BakingMatRecipeImpl(id,"",ingredients,NonNullList.create(),Ingredient.EMPTY,
                    NonNullList.of(ChanceResult.EMPTY,new ChanceResult(output,1)),"minecraft:block.wood.hit");
            for (var stack : List.of(new ItemStack(Items.BEEF),dried)) {
                var slots=new ItemStackHandler(10);
                slots.setStackInSlot(0,stack);
                boolean matched=recipe.matches(new RecipeWrapper(slots),level);
                sample(stack==dried?"dried":"raw","ingredient",both.test(stack),"matched",matched);
                require(both.test(stack) && matched==(stack!=dried),"dried ingredient bypass");
            }
            return true;
        }
    }

    static final class Drinks extends Trial {
        Drinks(){super("water_cup_handoff",0);}
        boolean observe() {
            for (boolean paid : new boolean[]{true,false}) {
                var ingredient=seed(new ItemStack(Items.APPLE),level.getGameTime(),.375);
                var base=NativeDrinkProduction.base("minecraft:water",1000,new ItemStack(Items.WATER_BUCKET),"placed_item");
                var slots=new CompoundTag();
                if (paid) slots.put("0",ingredient.serializeNBT());
                // Call the actual Water owner boundary, not the Heat listener or a manually posted event.
                var cup=NativeDrinkProduction.decorate("teapot",level,item(KC+"mystery_tea").copyWithCount(4),base,List.of(ingredient),slots);
                var children=cup.getOrCreateTag().getList("heat_pipes:native_cup_children",Tag.TAG_COMPOUND);
                sample(paid?"paid":"unpaid","children",children.size(),"yield",cup.getCount());
                require(cup.getCount()==4 && children.size()==(paid?2:0),"cup inputs lost, duplicated or invented");
                if (paid) {
                    var child=ItemStack.of(children.getCompound(1));
                    require(child.is(Items.APPLE) && child.getCount()==1 && age(child).equals(age(ingredient)),"cup age drift");
                }
            }
            return true;
        }
    }

    public static final class Serving extends Trial {
        final List<ItemStack> portions=new ArrayList<>();
        Serving(){super("spice_placed_bite",0);}
        int placements;
        net.minecraft.world.level.block.state.BlockState observed;
        @SubscribeEvent(priority=net.minecraftforge.eventbus.api.EventPriority.LOWEST)
        public void placed(BlockEvent.EntityPlaceEvent event) {
            if (event.getEntity()!=player(level,0)) return;
            placements++;
            observed=event.getPlacedBlock();
            // Read the provider's transaction only while Forge is dispatching. Never
            // start a transaction or publish a row on the provider's behalf.
            try {
                var provider=com.goodcontent.heatpipes.food.PlacedFoodUse.class;
                var enabled=provider.getDeclaredField("enabled");
                var current=provider.getDeclaredField("CURRENT");
                enabled.setAccessible(true);
                current.setAccessible(true);
                Object use=((ThreadLocal<?>)current.get(null)).get();
                boolean queued=false, matches=false;
                if (use!=null) {
                    var publish=use.getClass().getDeclaredField("publish");
                    var original=use.getClass().getDeclaredField("original");
                    publish.setAccessible(true);
                    original.setAccessible(true);
                    queued=publish.get(use)!=null;
                    matches=((ItemStack)original.get(use)).is(observed.getBlock().asItem());
                }
                sample("forge_dispatch","enabled",enabled.getBoolean(null),"transaction",use!=null,
                    "queued",queued,"matches",matches,"sameLevel",event.getLevel()==level,
                    "state",observed.toString(),"pos",event.getPos().asLong(),
                    "remaining",KaleidoscopePlacedFood.remaining(observed),
                    "placementScope",StackWalker.getInstance().walk(frames->frames.anyMatch(f->f.getClassName().equals(provider.getName()))));
            } catch (ReflectiveOperationException failure) {
                throw new IllegalStateException("could not inspect placed age transaction",failure);
            }
        }
        private int recordedPortions(BlockPos pos, double decay) {
            net.minecraft.world.level.saveddata.SavedData ledger=NativePlacedAgeData.get(level);
            var rows=ledger.save(new CompoundTag()).getList("entries",Tag.TAG_COMPOUND);
            for (int i=0;i<rows.size();i++) {
                var row=rows.getCompound(i);
                if (row.getLong("pos")!=pos.asLong()) continue;
                var paid=ItemStack.of(row.getCompound("original"));
                near(age(paid).getDouble("decay"),decay,1e-9,"placed original age");
                return row.getInt("remaining");
            }
            return -1;
        }
        @SubscribeEvent public void bite(NativePlacedServingEvent event) {
            if (event.player()==player(level,0)) portions.add(event.serving());
        }
        boolean observe() {
            var player=player(level,0);
            var hand=InteractionHand.MAIN_HAND;
            var original=player.getMainHandItem();
            var origin=player.position();
            float yaw=player.getYRot(),pitch=player.getXRot();
            var food=new net.minecraft.nbt.CompoundTag();
            player.getFoodData().addAdditionalSaveData(food);
            onClose(() -> {
                require(player.serverLevel()==level && player.server.getPlayerList().getPlayer(player.getUUID())==player
                        && !player.hasDisconnected() && player.isAlive(), "serving actor unavailable for pose restore");
                player.teleportTo(level,origin.x,origin.y,origin.z,yaw,pitch);
            });
            onClose(() -> player.getFoodData().readAdditionalSaveData(food));
            ItemStack[] ownedHand={null};
            onClose(() -> {
                var current=player.getMainHandItem();
                if(current==original)return;
                require(current.isEmpty()||current==ownedHand[0],"foreign serving hand retained");
                player.setItemInHand(hand,original);
            });
            onClose(() -> MinecraftForge.EVENT_BUS.unregister(this));
            MinecraftForge.EVENT_BUS.register(this);
            {
                for (var p : PAIR) {
                    double expected=p.equals(A)?.375:.125;
                    player.teleportTo(level,p.getX()+.5,p.getY(),p.getZ()-1.5,0,0);
                    var stack=seed(item(KC+"dark_cuisine").copyWithCount(2),level.getGameTime(),expected);
                    ownedHand[0]=stack;
                    player.setItemInHand(hand,stack);
                    var hit=new BlockHitResult(Vec3.atBottomCenterOf(p),Direction.UP,p.below(),false);
                    require(stack.useOn(new UseOnContext(player,hand,hit)).consumesAction() && stack.getCount()==1,"native food placement");
                    player.setItemInHand(hand,ItemStack.EMPTY);
                    player.getFoodData().setFoodLevel(8);
                    var state=level.getBlockState(p);
                    int before=KaleidoscopePlacedFood.remaining(state);
                    int recorded=recordedPortions(p,expected);
                    state.use(level,player,hand,new BlockHitResult(Vec3.atCenterOf(p),Direction.UP,p,false));
                    int after=KaleidoscopePlacedFood.remaining(level.getBlockState(p));
                    int debited=recordedPortions(p,expected);
                    sample(p.equals(A)?"older":"younger","before",before,"after",after,"events",portions.size(),
                        "forgePlacements",placements,"recorded",recorded,"debited",debited,"edible",stack.isEdible(),
                        "sameState",observed==state,"installed",state.toString(),"pos",p.asLong());
                    require(before>0 && before-after==1 && portions.size()==1,"no single paid bite");
                    require(recorded==before && debited==after,"placed age ledger did not follow the native debit");
                    near(age(portions.remove(0)).getDouble("decay"),expected,1e-9,"bite age");
                }
            }
            return true;
        }
    }

    static final class Carried extends Trial {
        IDynamicStackHandler slot;
        int index;
        ItemStack equippedOwned;
        final UUID bagId=UUID.randomUUID(), nestedId=UUID.randomUUID();
        static final String OWNER="bc_heat_fixture_owner";
        private static boolean owned(ItemStack stack, UUID id) {
            var tag=stack.getTag();
            return tag!=null && tag.hasUUID(OWNER) && id.equals(tag.getUUID(OWNER));
        }
        Carried(){super("curios_carried",205);}
        boolean observe() {
            var player=player(level,0);
            var inventory=player.getInventory();
            if (tick==0) {
                var bag=item("sophisticatedbackpacks:backpack");
                bag.getOrCreateTag().putUUID(OWNER,bagId);
                var curios=CuriosApi.getCuriosInventory(player).resolve().orElseThrow();
                slot=curios.getCurios().values().stream().map(s->s.getStacks())
                    .filter(s->s.getSlots()>0 && s.getStackInSlot(0).isEmpty() && s.isItemValid(0,bag)).findFirst().orElseThrow();
                index=inventory.getFreeSlot();
                require(index>=0 && inventory.getItem(index).isEmpty(),"no matched inventory slot");
                var food=seed(new ItemStack(Items.BEEF),level.getGameTime(),.25);
                var inner=bag.getCapability(ForgeCapabilities.ITEM_HANDLER).resolve().orElseThrow();
                require(inner.getSlots()>0 && inner.getStackInSlot(0).isEmpty(),"native bag payload slot not empty");
                var payload=food.copy();
                payload.getOrCreateTag().putUUID(OWNER,nestedId);
                require(inner.insertItem(0,payload,false).isEmpty(),"bag insert");
                require(owned(inner.getStackInSlot(0),nestedId),"bag did not retain owned payload");
                onClose(() -> {
                    var actual=inventory.getItem(index);
                    if(actual==food && actual.is(Items.BEEF) && actual.getCount()==1)inventory.setItem(index,ItemStack.EMPTY);
                    else if (!actual.isEmpty()) throw new IllegalStateException("foreign carried stack preserved during cleanup");
                });
                onClose(() -> cleanupBag(bag));
                require(slot.getStackInSlot(0).isEmpty() && inventory.getItem(index).isEmpty(),"carried trial placement drift");
                try { slot.setStackInSlot(0,bag); }
                finally {
                    var actual=slot.getStackInSlot(0);
                    if(actual==bag || ItemStack.matches(actual,bag))equippedOwned=actual;
                }
                require(equippedOwned!=null && !equippedOwned.isEmpty(),"native Curios equip rejected");
                inventory.setItem(index,food);
                sample("seed","time",level.getGameTime(),"decay",.25);
                return false;
            }
            if (tick<200) return false;
            var carried=inventory.getItem(index);
            var equipped=slot.getStackInSlot(0);
            var handler=equipped.getCapability(ForgeCapabilities.ITEM_HANDLER).resolve().orElseThrow();
            var nested=handler.getStackInSlot(0);
            var control=age(carried);
            var inside=age(nested);
            sample("settled","carried",control.getDouble("decay"),"nested",inside.getDouble("decay"));
            require(carried.is(Items.BEEF) && nested.is(Items.BEEF) && control.getDouble("decay")>.25 && inside.equals(control),"Curios missed or duplicated carried time: direct="+control+" nested="+inside+" handler="+handler.getClass().getName()+" slot="+slot.getClass().getName()+" copied="+age(equipped.copy().getCapability(ForgeCapabilities.ITEM_HANDLER).resolve().orElseThrow().getStackInSlot(0)));
            return true;
        }
        private void cleanupBag(ItemStack authored) {
            var equipped=slot.getStackInSlot(0);
            // FoodInventorySlots deliberately publishes copies of both stacks.
            // Follow only our individually tagged owners, never a lookalike bag or beef.
            if(!equipped.isEmpty())require(equippedOwned!=null && equipped.is(authored.getItem()) &&
                equipped.getCount()==1 && owned(equipped,bagId),"foreign equipped stack preserved during cleanup");
            var bag=equipped.isEmpty()?authored:equipped;
            var inner=bag.getCapability(ForgeCapabilities.ITEM_HANDLER).resolve().orElseThrow();
            var nested=inner.getStackInSlot(0);
            require(owned(nested,nestedId) && nested.is(Items.BEEF) && nested.getCount()==1,"foreign nested stack preserved during cleanup");
            for(int i=1;i<inner.getSlots();i++)require(inner.getStackInSlot(i).isEmpty(),"foreign bag payload preserved during cleanup");
            var removed=inner.extractItem(0,1,false);
            require(owned(removed,nestedId)&&removed.is(Items.BEEF)&&removed.getCount()==1&&inner.getStackInSlot(0).isEmpty(),"native nested cleanup rejected");
            if(!equipped.isEmpty()) {
                require(slot.getStackInSlot(0)==equipped && owned(equipped,bagId),"equipped stack changed during cleanup");
                slot.setStackInSlot(0,ItemStack.EMPTY);
                require(slot.getStackInSlot(0).isEmpty(),"native bag cleanup rejected");
            }
        }
    }
}
