package com.agrivoice.ai

import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/**
 * Instrumentation smoke test executable on real Android devices, emulators, or Firebase Test Lab.
 */
@RunWith(AndroidJUnit4::class)
class MainActivitySmokeTest {

    @get:Rule
    val composeRule = createAndroidComposeRule<MainActivity>()

    @Test
    fun appLaunchesAndRendersRootScreenWithoutCrash() {
        composeRule.waitForIdle()
        // Splash screen or onboarding should display AgriVoice branding cleanly
        val brandNodes = composeRule.onAllNodesWithText("AgriVoice", substring = true, ignoreCase = true)
            .fetchSemanticsNodes()
        assertTrue("Expected AgriVoice branding on initial screen", brandNodes.isNotEmpty())
    }
}
