package com.goodcontent.lineagecheck;

import java.util.BitSet;
import java.util.function.IntConsumer;
import java.util.function.IntPredicate;

/** Pure admission checks used before observing native menus or mutating a dimension. */
final class LineageFixtureBoundary {
    enum Dimension { OVERWORLD, NETHER }
    static Dimension waterDimension(String[] args) {
        if (args.length == 6) return Dimension.OVERWORLD;
        if (args.length != 7) throw new IllegalArgumentException("water requires a mode and optional exact dimension");
        return switch (args[6]) {
            case "overworld" -> Dimension.OVERWORLD;
            case "nether" -> Dimension.NETHER;
            default -> throw new IllegalArgumentException("unknown water fixture dimension: " + args[6]);
        };
    }

    static String mask(BitSet bits, int minX, int minY, int minZ) {
        if (bits == null || bits.isEmpty()) return "empty";
        int i = bits.length() - 1;
        return bits.cardinality() + " " + bits.hashCode() + " " + (minX + (i & 15)) + " "
                + (minY + (i >>> 8)) + " " + (minZ + ((i >>> 4) & 15));
    }

    static String waterState(boolean water, boolean source, boolean fallingWater) {
        return water && source ? "source" : fallingWater ? "falling" : "other";
    }

    static void clearOverhead(IntPredicate fixtureCell, IntConsumer clear) {
        // Preflight both positions before touching either. An unknown obstruction
        // is not fixture-owned and cannot prove a source-block pickup.
        if (!fixtureCell.test(1) || !fixtureCell.test(2)) throw new IllegalStateException("foreign obstruction above the water probe");
        clear.accept(1);
        clear.accept(2);
    }

    static final class ContentSync {
        private Object connection, menu;

        void observe(Object connection, Object menu, int containerId, int initializedState, int slots,
                     int packetContainer, int packetState, int packetSlots) {
            if (connection != null && menu != null && containerId > 0 && containerId == packetContainer
                    && initializedState == packetState && slots == packetSlots) {
                this.connection = connection;
                this.menu = menu;
            }
        }

        boolean ready(Object connection, Object menu) {
            return this.connection != null && this.connection == connection && this.menu == menu;
        }

        void reset() { connection = null; menu = null; }
    }
}
