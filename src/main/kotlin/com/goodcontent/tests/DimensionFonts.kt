package com.goodcontent.tests

internal interface DimensionFontDriver {
    fun testDimensionFonts()
}

/** Independent expectations, not a pass derived from whatever destinations happen to load. */
internal object DimensionFonts {
    // Mountain spawns can be above Y=300. Leave space above the local terrain,
    // and four clear blocks for the Font below the pack's exclusive Y=512 cap.
    fun padY(spawnY: Double): Int = (kotlin.math.ceil(spawnY).toInt() + 32).coerceIn(300, 507)

    val destinations = mapOf(
        "aether" to "aether:the_aether",
        "bumblezone" to "the_bumblezone:the_bumblezone",
        "nether" to "minecraft:the_nether",
    )

    private val entryPattern = Regex("""([a-z0-9_]+)=\p{Nd}+[.,\u066B]\p{Nd}{4}""")

    /** The first Aether drink starts a terrain census, not a successful teleport. */
    fun enter(font: String, player: String, waitForCensus: () -> Unit,
              probe: (String, Regex) -> MatchResult): MatchResult {
        val entered = "BC_FONT_HARNESS_ENTER player=$player template=$font origin=" +
            """BlockPos\{x=(-?\d+), y=(-?\d+), z=(-?\d+)\}"""
        val pending = "BC_FONT_HARNESS_PREPARING player=$player template=aether run=([a-f0-9-]{36})$"
        val reply = Regex(if (font == "aether") "$entered|$pending" else entered)
        var result = probe("harness_enter $font", reply)
        val run = result.groupValues.getOrNull(4).orEmpty()
        if (run.isNotEmpty()) {
            require(java.util.UUID.fromString(run).toString() == run)
            while (result.groupValues[4].isNotEmpty()) {
                check(result.groupValues[4] == run) { "Aether preparation switched runs" }
                waitForCensus()
                result = probe("harness_continue $run", reply)
            }
        }
        return result
    }

    fun requireAudit(weights: String) {
        val ids = weights.trim().split(", ").map { entry ->
            // The provider prints localized decimal digits and a decimal point, comma, or Arabic decimal mark.
            val match = requireNotNull(entryPattern.matchEntire(entry)) {
                "Invalid /font audit candidate entry: $entry"
            }
            match.groupValues[1]
        }
        require(ids.size == destinations.size && ids.toSet() == destinations.keys) {
            "Live Font roster $ids differs from the expected ${destinations.keys}; review missing or new routes"
        }
    }
}
