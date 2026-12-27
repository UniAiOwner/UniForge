package dev.uniforge.uniui.components

import kotlin.test.Test
import kotlin.test.assertEquals

class UniComponentsTest {
    @Test
    fun formatPaiseHandlesZeroPositiveAndNegativeAmounts() {
        assertEquals("₹0.00", formatPaise(0L))
        assertEquals("₹123.45", formatPaise(12345L))
        assertEquals("-₹50.05", formatPaise(-5005L))
        assertEquals("₹9999999.99", formatPaise(999999999L))
    }

    @Test
    fun uniUiStateHoldsTypedContent() {
        val state: UniUiState<String> = UniUiState.Content("ready")
        assertEquals(UniUiState.Content("ready"), state)
    }
}
