package com.unidesign.showcase

import org.junit.Assert.assertEquals
import org.junit.Test

class ExampleUnitTest {
    @Test fun initialShowcaseVersion_isCorrect() {
        assertEquals("0.1.0", BuildConfig.VERSION_NAME)
    }
}
