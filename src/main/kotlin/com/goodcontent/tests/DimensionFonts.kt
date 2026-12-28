package com.goodcontent.tests

internal interface DimensionFontDriver {
    fun testDimensionFonts()
}

/** Independent expectations, not a pass derived from whatever destinations happen to load. */
internal object DimensionFonts {
    val destinations = mapOf(
        "aether" to "aether:the_aether",
        "bumblezone" to "the_bumblezone:the_bumblezone",
        "nether" to "minecraft:the_nether",
    )

    private val entryPattern = Regex("""([a-z0-9_]+)=\p{Nd}+[.,\u066B]\p{Nd}{4}""")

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
