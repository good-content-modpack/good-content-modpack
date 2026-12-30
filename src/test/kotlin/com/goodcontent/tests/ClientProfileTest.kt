package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class ClientProfileTest {
    @Test fun softwareProfileUsesCodecValidSimulationDistance() {
        val result = sessionClientOptions("renderDistance:12\nsimulationDistance:12\nmaxFps:120\ngraphicsMode:1\nao:true\nentityShadows:true\n")
        val options = result.lineSequence().filter { ':' in it }.associate { it.substringBefore(':') to it.substringAfter(':') }
        assertEquals("4", options["renderDistance"])
        assertEquals("5", options["simulationDistance"])
        assertTrue(options.getValue("simulationDistance").toInt() in 5..33)
        assertEquals("30", options["maxFps"])
        assertEquals("0", options["graphicsMode"])
        assertEquals("false", options["ao"])
        assertEquals("false", options["entityShadows"])
    }

    @Test fun emiReducesRasterWorkWithoutChangingLogicalInventoryBounds() {
        val input = "guiScale:3\nmaxFps:30\n"
        val (resolution, settings) = sessionDisplay(SessionTier.EMI_PAGES, input)
        val (width, height) = resolution.split('x').map(String::toInt)
        assertEquals("guiScale:2\nmaxFps:30\n", settings)
        assertEquals((1280 + 2) / 3, (width + 1) / 2)
        assertEquals(720 / 3, height / 2)
        assertTrue(width * height < 1280 * 720 / 2)
        for (tier in SessionTier.entries.filterNot { it == SessionTier.EMI_PAGES }) {
            assertEquals("1280x720" to input, sessionDisplay(tier, input))
        }
        for (custom in listOf("", "guiScale:0", "guiScale:1", "guiScale:30")) {
            assertEquals("1280x720" to custom, sessionDisplay(SessionTier.EMI_PAGES, custom))
        }
    }

    @Test fun profilePreservesUnrelatedOptionsAndIsIdempotent() {
        val input = "# retained comment\nsimulationDistance:4\nresourcePacks:[\"vanilla\",\"mod_resources\"]\nmusicVolume:0.5\ncustom:value:with:colons\n"
        val expected = input.replace("simulationDistance:4", "simulationDistance:5")
        assertEquals(expected, sessionClientOptions(input))
        assertEquals(expected, sessionClientOptions(expected))
        assertEquals("", sessionClientOptions(""))
    }
}
