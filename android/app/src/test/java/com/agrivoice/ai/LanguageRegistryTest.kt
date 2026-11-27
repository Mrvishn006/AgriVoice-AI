package com.agrivoice.ai

import com.agrivoice.ai.localization.LanguageRegistry
import com.agrivoice.ai.localization.LocalizedStrings
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LanguageRegistryTest {

    @Test
    fun registryContainsAll22ScheduledPlusEnglish() {
        val all = LanguageRegistry.allLanguages
        assertEquals(23, all.size)

        val priorityCodes = all.filter { it.isPriorityTested }.map { it.code }.toSet()
        assertEquals(setOf("te", "hi", "en"), priorityCodes)

        val tamil = LanguageRegistry.findByCode("ta")
        assertFalse(tamil.isPriorityTested)
    }

    @Test
    fun localizedStringsCoverTeluguHindiAndEnglish() {
        val en = LocalizedStrings.forLanguage("en")
        val te = LocalizedStrings.forLanguage("te")
        val hi = LocalizedStrings.forLanguage("hi")

        assertTrue(en.homeGreeting.contains("Namaskaram"))
        assertEquals("Tap and Speak", en.tapAndSpeak)

        assertTrue(te.homeGreeting.contains("నమస్కారం"))
        assertEquals("నొక్కి మాట్లాడండి", te.tapAndSpeak)

        assertTrue(hi.homeGreeting.contains("नमस्कार"))
        assertEquals("दबाएं और बोलें", hi.tapAndSpeak)
    }
}
