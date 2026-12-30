package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Test

/** Validator controls only; these are not Minecraft results. */
class IndustrialHeatTest {
    private val mapper = jacksonObjectMapper()
    private val powerGrid = """
        [mapping]
        pipe_max_heat = 400.0
        [power_grid]
        ambient_heat = 100.0
        ambient_temperature_c = 22.0
        heat_per_degree_c = 0.2546689303904924
        max_heat = 400.0
    """.trimIndent()

    @Test fun onlyOnlinePtCanResolveColdFixtureDependencies() {
        val server = java.nio.file.Path.of("candidate/server")
        val args = listOf("--no-daemon", "--max-workers=2", "-PheatApiDir=candidate/server/mods", "reobfHeatFixtureJar")
        val pt = mapOf("GC_PT_VALIDATE" to "1")
        val online = mapOf("GC_PT_OFFLINE" to "0")
        assertEquals(listOf("./gradlew") + args, heatFixtureCommand(server, pt + online))
        for (env in listOf(emptyMap(), online, pt, pt + ("GC_PT_OFFLINE" to "1"), pt + ("GC_PT_OFFLINE" to "invalid"))) {
            assertEquals(listOf("./gradlew", "--offline") + args, heatFixtureCommand(server, env))
        }
    }

    @Test fun populationCannotBeEmptyDuplicateOrSilentlyLoseAnIntegration() {
        val roster = HeatContract.expected("qualify").map { mapOf("id" to it) }
        assertEquals(23, roster.size)
        HeatContract.verifyRoster("qualify", mapper.valueToTree(roster))
        for (bad in listOf(emptyList(), roster.drop(1), roster + roster.first(), roster.reversed(),
            roster.dropLast(1) + mapOf("id" to "restart"))) {
            assertThrows(IllegalArgumentException::class.java) { HeatContract.verifyRoster("qualify",mapper.valueToTree(bad)) }
        }
    }

    @Test fun placementEvidenceBelongsToEachPaidBiteNotAnExtraControl() {
        val older = """{"tick":0,"label":"older","before":3,"after":2,"recorded":3,"debited":2,"events":1,"decay":0.375,"sameState":false}"""
        val younger = older.replace("older", "younger").replace("0.375", "0.125")
        fun check(samples: String) = HeatContract.verifyCase(mapper.readTree(
            """{"id":"spice_placed_bite","start":7,"end":7,"status":"passed","samples":[$samples]}"""))
        check("$older,$younger")
        for (bad in listOf(older, "$older,$older,$younger", "$younger,$older",
            older.replace("older", "forge_dispatch") + ",$older,$younger",
            older.replace("0.375", "0.125") + ",$younger", older.replace("\"debited\":2", "\"debited\":3") + ",$younger")) {
            assertThrows(IllegalArgumentException::class.java) { check(bad) }
        }
    }

    @Test fun greenStatusCannotHideTheKnownCeilingLossOrAMissingControl() {
        val good = """{"id":"grid_ceiling","start":20,"end":24,"status":"passed","samples":[
            {"tick":4,"label":"linear","beforeC":1100,"expectedC":1096.0733,"afterC":1096.0733,"debit":1},
            {"tick":4,"label":"saturated","beforeC":1300,"expectedC":1296.0733,"afterC":1296.0733,"debit":1}]}"""
        val grid = HeatGridCalibration.parse(powerGrid)
        HeatContract.verifyCase(mapper.readTree(good), grid)
        for (bad in listOf(good.replace("\"afterC\":1296", "\"afterC\":1196"), good.replace("1296.0733", "1196.0733"),
            good.replace("1300", "1100").replace("1296.0733", "1096.0733"), good.replace("linear","saturated"),
            good.replace("passed","failed"), good.replace("\"debit\":1","\"debit\":0"), good.replace("24,", "23,"))) {
            assertThrows(IllegalArgumentException::class.java) { HeatContract.verifyCase(mapper.readTree(bad), grid) }
        }
        assertThrows(IllegalArgumentException::class.java) { HeatContract.verifyCase(mapper.readTree(good)) }
    }

    @Test fun powerGridCalibrationRejectsMissingDuplicateAndInvalidCandidateValues() {
        assertEquals(1200.0, HeatGridCalibration.parse(powerGrid).ceiling, 1e-8)
        for (bad in listOf(powerGrid + "\nmax_heat = 401", powerGrid + "\n[power_grid]", powerGrid.replace("max_heat = 400.0", ""),
            powerGrid.replace("0.2546689303904924", "1e999"))) {
            assertThrows(IllegalArgumentException::class.java) { HeatGridCalibration.parse(bad) }
        }
    }

    @Test fun aMovingSourceAndPipeWithAnUnchangedSinkCannotPass() {
        val samples = (8..48).flatMap { tick -> listOf("connected", "cut").map { label ->
            val moved = tick > 8 && label == "connected"
            mapOf("tick" to tick,"label" to label,"coilHeat" to if (moved) 200 else 300,
                "pnK" to 295,"east" to if (moved) 180 else 100,"link" to if (label=="cut") "air" else 150)
        } }
        val row = mapOf("id" to "grid_to_pneu","start" to 100,"end" to 148,"samples" to samples,"status" to "passed")
        assertThrows(IllegalArgumentException::class.java) { HeatContract.verifyCase(mapper.valueToTree(row)) }
    }

    @Test fun snapshotMustMatchAllMachinesAndContainRealNumbers() {
        val snapshot = """{"boiler":213.25,"transfer":0.75,"envelope":0.75,"cooler":75,"water":500,"firebox":400,"coal":3}"""
        HeatContract.verifyState(mapper.readTree(snapshot))
        for (bad in listOf(snapshot.replace("500", "0"),snapshot.replace("500", "\"500\""),snapshot.replace("0.75", "1"),"{}")) {
            assertThrows(IllegalArgumentException::class.java) { HeatContract.verifyState(mapper.readTree(bad)) }
        }
    }

    private class Driver(private val fail: String? = null) : SessionDriver, HeatDriver {
        val calls = mutableListOf<String>()
        private fun record(name:String) { calls += name; check(name != fail) }
        override fun startServer() = record("start")
        override fun awaitServerReady() = record("ready")
        override fun startClients(heatPhase: String?) = record("launch-$heatPhase")
        override fun awaitClientJoined() = record("joined")
        override fun heartbeat() = record("heartbeat")
        override fun ensureConnected() = record("connected")
        override fun disconnectClient() = record("disconnect")
        override fun saveAndStopServer() = record("save")
        override fun validate() = record("validate")
        override fun testHeat(phase:String) = record(phase)
        override fun reopenSavedHeatFixture() = record("reopen")
        override fun requireHeatPassed() = record("gate")
    }

    @Test fun restartRequiresCompleteFirstSaveAndFreshJoin() {
        val request = SessionRequest(SessionTier.INDUSTRIAL_HEAT)
        val good = Driver()
        runLifecycle(request,good)
        fun boot(phase:String) = listOf("start","launch-$phase","ready","joined","heartbeat",phase,"disconnect","save","validate")
        assertEquals(boot("qualify") + "reopen" + boot("restore") + "gate", good.calls)
        for (failure in listOf("save","validate","restore","gate")) {
            val bad = Driver(failure)
            assertThrows(IllegalStateException::class.java) { runLifecycle(request,bad) }
            if (failure == "save" || failure == "validate") assertFalse("reopen" in bad.calls)
        }
    }
}
