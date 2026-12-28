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
    @Test fun `slow recovering TPS and missing client replies are not a stuck tick`() {
        val clock = TickDeadline()
        for (n in 1L..2000) assertNull(clock.observe(2 * n + 1, n * 70_000_000))
    }
}
