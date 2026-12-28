package com.goodcontent.lineagecheck;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class LineageFixtureBoundaryTest {
    @Test void absentDimensionIsTheOnlyImplicitOverworldDefault() {
        String command = "nonce water 12 250 12 transfer";
        assertEquals(LineageFixtureBoundary.Dimension.OVERWORLD, LineageFixtureBoundary.waterDimension(command.split(" ")));
        assertEquals(LineageFixtureBoundary.Dimension.OVERWORLD, LineageFixtureBoundary.waterDimension((command+" overworld").split(" ")));
        assertEquals(LineageFixtureBoundary.Dimension.NETHER, LineageFixtureBoundary.waterDimension((command+" nether").split(" ")));
        for (String bad : new String[]{"nethr","OVERWORLD","end","nether trailing"}) {
            assertThrows(IllegalArgumentException.class, () -> LineageFixtureBoundary.waterDimension((command+" "+bad).split(" ")));
        }
    }

    @Test void renewalMaskDistinguishesEmptyFromARealEncodedVoxel() {
        var bits = new java.util.BitSet();
        assertEquals("empty", LineageFixtureBoundary.mask(null, 100, -64, 200));
        assertEquals("empty", LineageFixtureBoundary.mask(bits, 100, -64, 200));
        bits.set((15 << 8) | (4 << 4) | 2);
        assertEquals("1 " + bits.hashCode() + " 102 -49 204", LineageFixtureBoundary.mask(bits, 100, -64, 200));
    }

    @Test void nonWaterSourcesNeverCertifyWaterAndBothRayCellsPreflightTogether() {
        assertEquals("source", LineageFixtureBoundary.waterState(true, true, false));
        assertEquals("other", LineageFixtureBoundary.waterState(false, true, false)); // a lava source
        assertEquals("falling", LineageFixtureBoundary.waterState(false, false, true));
        var overhead = new String[]{"target", "water", "dispenser"};
        java.util.function.IntPredicate clearable = n -> overhead[n].equals("water") || overhead[n].equals("air");
        java.util.function.IntConsumer clear = n -> overhead[n] = "air";
        assertThrows(IllegalStateException.class, () -> LineageFixtureBoundary.clearOverhead(clearable, clear));
        assertArrayEquals(new String[]{"target", "water", "dispenser"}, overhead);
        overhead[2] = "water";
        LineageFixtureBoundary.clearOverhead(clearable, clear);
        assertArrayEquals(new String[]{"target", "air", "air"}, overhead);
    }

    @Test void openedButUnsyncedChestNeverYieldsAuthoritativeEmptySlots() {
        var sync = new LineageFixtureBoundary.ContentSync();
        Object wire = new Object(), menu = new Object();
        for (int poll=0; poll<20; ++poll) assertFalse(sync.ready(wire, menu));
        sync.observe(wire, menu, 3, 1, 63, 2, 1, 63);
        sync.observe(wire, menu, 3, 1, 63, 3, 2, 63);
        sync.observe(wire, menu, 3, 1, 63, 3, 1, 27);
        assertFalse(sync.ready(wire, menu));
        sync.observe(wire, menu, 3, 1, 63, 3, 1, 63);
        assertTrue(sync.ready(wire, menu));
        assertFalse(sync.ready(wire, new Object()));
        assertFalse(sync.ready(new Object(), menu));
        sync.reset();
        assertFalse(sync.ready(wire, menu));
    }
}
