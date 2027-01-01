package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Tag
import org.junit.jupiter.api.Test
import java.io.File

@Tag("fast")
class StationStorageTest {
    private val mapper = jacksonObjectMapper()

    @Test fun physicalStorageExtendsRatherThanBypassesTheStationAllowlist() {
        val tag = mapper.readTree(File("kubejs/data/tconstruct/tags/block_entity_type/side_inventories.json"))
        assertFalse(tag.required("replace").booleanValue())
        assertEquals(setOf("sophisticatedstorage:barrel", "sophisticatedstorage:chest",
            "sophisticatedstorage:shulker_box", "farmersdelight:cabinet"), tag.required("values").map { it.asText() }.toSet())
        assertTrue(File("config/tconstruct-common.toml").readLines().any { it.trim() == "disableSideInventoryWhitelist = false" })
    }

    @Test fun ordinaryChestKeepsTheCenterEmptyAndAcceptsArchwoodAndOtherPlanks() {
        val recipe = mapper.readTree(File("kubejs/data/minecraft/recipes/chest.json"))
        assertEquals("minecraft:crafting_shaped", recipe.required("type").asText())
        assertEquals(listOf("###", "# #", "###"), recipe.required("pattern").map { it.asText() })
        assertEquals(mapper.readTree("""[{"tag":"minecraft:planks"},{"item":"ars_nouveau:archwood_planks"}]"""), recipe.at("/key/#"))
        assertEquals("minecraft:chest", recipe.at("/result/item").asText())
        assertFalse(File("kubejs/data/ars_nouveau/recipes/archwood_chest.json").exists())
    }
}
