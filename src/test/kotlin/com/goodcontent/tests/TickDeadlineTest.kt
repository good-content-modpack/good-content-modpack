package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class TickDeadlineTest {
    @Test fun `one tick generates exactly one signal at each watchdog threshold`() {
        val clock = TickDeadline()
        assertEquals(listOf(3, 5, 10, 20, 25, 30), (0L..320).mapNotNull { clock.observe(1, it * 100_000_000) })
        assertNull(clock.observe(2, 33_000_000_000))
        assertNull(clock.observe(2, 100_000_000_000))
        assertNull(clock.observe(3, 101_000_000_000))
        assertEquals(3, clock.observe(3, 104_000_000_000))
    }
    @Test fun `only fresh terrain soaks keep observing after the thirty second sample`() {
        for (tier in SessionTier.values()) {
            val soak = tier == SessionTier.OVERWORLD_TELE_SOAK || tier == SessionTier.TELE_SOAK
            val clock = TickDeadline(tier)
            assertEquals(if (soak) 60 else 30, clock.limit)
            val signals = (0L..650).mapNotNull { clock.observe(1, it * 100_000_000) }
            val ordinary = listOf(3, 5, 10, 20, 25, 30)
            assertEquals(if (soak) ordinary + listOf(45, 55, 60) else ordinary, signals, tier.name)
            assertEquals(clock.limit, signals.last())
        }
    }

    @Test fun `a recovered remote tick cancels its pending watchdog`() {
        val clock = TickDeadline(SessionTier.OVERWORLD_TELE_SOAK)
        assertEquals(30, (0L..31).mapNotNull { clock.observe(1, it * 1_000_000_000) }.last())
        assertNull(clock.observe(2, 32_000_000_000))
        assertNull(clock.observe(2, 65_000_000_000))
        assertNull(clock.observe(3, 66_000_000_000))
        assertEquals(3, clock.observe(3, 69_000_000_000))
    }

    @Test fun `slow recovering TPS and missing client replies are not a stuck tick`() {
        val clock = TickDeadline()
        for (n in 1L..2000) assertNull(clock.observe(2 * n + 1, n * 70_000_000))
    }
}
