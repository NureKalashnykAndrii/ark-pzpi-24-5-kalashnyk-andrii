package ua.nure.aquastar

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import ua.nure.aquastar.logic.aquariumToken

class QrCodeTest {
    @Test
    fun `токен береться з коду AquaStar`() = assertEquals("Ab-9_z", aquariumToken("aquastar:Ab-9_z"))

    @Test
    fun `чужі коди відхиляються`() {
        listOf(null, "", "aquastar:", "https://example.com", "AQUASTAR:abc", "aquastar:a/../b", "aquastar:abc def", "xaquastar:abc")
            .forEach { assertNull(it, aquariumToken(it)) }
    }
}
