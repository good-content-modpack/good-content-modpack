import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class TickTelemetryUnitTest {
    @Test void evenAndOddMedians() {
        assertEquals(5.0, Ticks.median(List.of(2.0, 8.0)));
        assertEquals(2.5, Ticks.median(List.of(1.0, 2.0, 3.0, 99.0)));
        assertEquals(3.0, Ticks.median(List.of(2.0, 3.0, 100.0)));
    }

    @Test void bothPauseBoundariesAreClippedAtNativePrecision() {
        Instant begin = Instant.EPOCH.plusMillis(10), end = begin.plusMillis(10);
        assertEquals(0.25, Ticks.overlapMillis(begin.minusNanos(200_000), begin.plusNanos(250_000), begin, end));
        assertEquals(0.125, Ticks.overlapMillis(end.minusNanos(125_000), end.plusNanos(4), begin, end));
        assertEquals(10, Ticks.overlapMillis(begin.minusMillis(1), end.plusMillis(1), begin, end));
        assertEquals(0, Ticks.overlapMillis(begin.minusMillis(1), begin, begin, end));
        assertEquals(0, Ticks.overlapMillis(end, end.plusMillis(1), begin, end));
    }
}
