package com.goodcontent.heattest;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TrialBoundaryTest {
    @Test void onlyExactDedicatedConsoleInTheDisposableFixtureCanStartWork() {
        Object dedicated = new Object(), other = new Object();
        assertTrue(TrialBoundary.admitConsole(true, true, dedicated, dedicated, true, true));
        assertFalse(TrialBoundary.admitConsole(true, true, dedicated, other, true, true));
        assertFalse(TrialBoundary.admitConsole(true, false, dedicated, dedicated, true, true));
        assertFalse(TrialBoundary.admitConsole(false, true, dedicated, dedicated, true, true));
        assertFalse(TrialBoundary.admitConsole(true, true, dedicated, dedicated, false, true));
        assertFalse(TrialBoundary.admitConsole(true, true, dedicated, dedicated, true, false));
    }

    @Test void terminalTrialRestoresAllOwnedStateDespiteEarlierCleanupFailure() {
        var trial = new TrialBoundary();
        var actions = new ArrayList<String>();
        trial.onClose(() -> actions.add("release ticket"));
        trial.onClose(() -> actions.add("unregister listener"));
        var foreign = new IllegalStateException("position replaced");
        trial.onClose(() -> { actions.add("try owned cell"); throw foreign; });
        var primary = new IllegalArgumentException("sample failed");
        assertSame(primary, trial.close(primary));
        assertEquals(List.of("try owned cell", "unregister listener", "release ticket"), actions);
        assertArrayEquals(new Throwable[]{foreign}, primary.getSuppressed());
        assertNull(trial.close(null));
        assertEquals(3, actions.size());
    }

    @Test void startupRollbackDisarmsOnlyAfterSuccessfulAdmission() {
        var setup = new TrialBoundary();
        setup.onClose(() -> fail("committed setup must not be undone"));
        setup.commit();
        assertNull(setup.close(null));
    }

    @Test void nestedNonfiniteInputIsRejectedAtSampleBoundary() {
        assertDoesNotThrow(() -> TrialBoundary.finite(Map.of("state", List.of(Map.of("pipe", 1.0))), "sample"));
        var rejected = assertThrows(IllegalArgumentException.class,
                () -> TrialBoundary.finite(Map.of("state", List.of(new double[]{1, Double.NaN})), "sample"));
        assertEquals("nonfinite sample.state[0][1]", rejected.getMessage());
    }
}
