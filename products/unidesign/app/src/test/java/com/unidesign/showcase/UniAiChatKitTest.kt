package com.unidesign.showcase

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.assertHeightIsAtLeast
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertWidthIsAtLeast
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.unidesign.showcase.ui.DashboardScreen
import com.unidesign.showcase.ui.ShowcaseWindowClass
import com.unidesign.showcase.ui.components.UniAiChatMessage
import com.unidesign.showcase.ui.components.UniAiComposerDock
import com.unidesign.showcase.ui.components.UniAiErrorRetryBanner
import com.unidesign.showcase.ui.components.UniAiEvidenceItem
import com.unidesign.showcase.ui.components.UniAiEvidenceModalSheet
import com.unidesign.showcase.ui.components.UniAiFloatingUndoToast
import com.unidesign.showcase.ui.components.UniAiHeaderStrip
import com.unidesign.showcase.ui.components.UniAiKeyValueMetric
import com.unidesign.showcase.ui.components.UniAiMessageBubble
import com.unidesign.showcase.ui.components.UniAiMessageRole
import com.unidesign.showcase.ui.components.UniAiProposalActionCard
import com.unidesign.showcase.ui.components.UniAiProposalItem
import com.unidesign.showcase.ui.components.UniAiStarterPrompt
import com.unidesign.showcase.ui.components.UniAiStockRunway
import com.unidesign.showcase.ui.components.UniAiToolTraceAccordion
import com.unidesign.showcase.ui.components.UniAiToolTraceStep
import com.unidesign.showcase.ui.components.UniAiWelcomeEmptyState
import com.unidesign.showcase.ui.components.UniSemanticTone
import com.unidesign.showcase.ui.components.parseBoldAnnotatedProse
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34], qualifiers = "w412dp-h915dp")
class UniAiChatKitTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun parseBoldAnnotatedProse_parsesBoldSpansDeterministically() {
        val parsed = parseBoldAnnotatedProse("Total **₹1,48,200** across **19 bills**.")
        assertEquals("Total ₹1,48,200 across 19 bills.", parsed.text)
        assertEquals(2, parsed.spanStyles.size)
        assertTrue(parsed.spanStyles.all { it.item.fontWeight == FontWeight.Bold })
    }

    @Test
    fun uniAiHeaderStrip_togglesLocalReadyAndPausedL0() {
        var paused by mutableStateOf(false)

        composeRule.setContent {
            UniDesignTheme {
                UniAiHeaderStrip(
                    isPaused = paused,
                    onTogglePause = { paused = it }
                )
            }
        }

        composeRule.onNodeWithText("Local Ready").assertIsDisplayed()
        composeRule.onNodeWithTag("uni-ai-pause-toggle")
            .assertHeightIsAtLeast(48.dp)
            .assertWidthIsAtLeast(48.dp)
            .performClick()

        composeRule.waitForIdle()
        assertTrue(paused)
        composeRule.onNodeWithText("Paused (L0)").assertIsDisplayed()
    }

    @Test
    fun uniAiWelcomeEmptyState_rendersThreeStarterPromptsWith48dpTargets() {
        var clickedId = ""
        val prompts = listOf(
            UniAiStarterPrompt("p1", "Check stock runway", "Low cover SKUs", "Stock"),
            UniAiStarterPrompt("p2", "Daily closing", "Cash & UPI totals", "Sales"),
            UniAiStarterPrompt("p3", "Draft L2 restock", "Host-gated PO", "L2")
        )

        composeRule.setContent {
            UniDesignTheme {
                UniAiWelcomeEmptyState(
                    prompts = prompts,
                    onPromptClick = { clickedId = it.id }
                )
            }
        }

        prompts.forEach { prompt ->
            composeRule.onNodeWithTag("uni-ai-starter-prompt-${prompt.id}")
                .assertIsDisplayed()
                .assertHeightIsAtLeast(48.dp)
        }
        composeRule.onNodeWithTag("uni-ai-starter-prompt-p2").performClick()
        assertEquals("p2", clickedId)
    }

    @Test
    fun uniAiToolTraceAccordion_expandsAndCollapsesSteps() {
        val steps = listOf(
            UniAiToolTraceStep("s1", "inventory.runway", "OK", 18, "Scanned 42 SKUs"),
            UniAiToolTraceStep("s2", "cortex.gate", "L2", 11, "Bounded draft ready", UniSemanticTone.Info)
        )

        composeRule.setContent {
            UniDesignTheme {
                UniAiToolTraceAccordion(steps = steps, reducedMotion = true)
            }
        }

        composeRule.onNodeWithTag("uni-ai-tool-trace-toggle")
            .assertIsDisplayed()
            .assertHeightIsAtLeast(48.dp)
        composeRule.onNodeWithTag("uni-ai-tool-trace-content").assertDoesNotExist()

        composeRule.onNodeWithTag("uni-ai-tool-trace-toggle").performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("uni-ai-tool-trace-content").assertIsDisplayed()
        composeRule.onNodeWithText("inventory.runway · OK").assertIsDisplayed()
    }

    @Test
    fun uniAiMessageBubble_rendersProseKeyValuesRunwaysEvidenceAndActions() {
        var evidenceTapped = ""
        var copied = false
        var helpful = false
        var retried = false

        val message = UniAiChatMessage(
            id = "m1",
            role = UniAiMessageRole.Assistant,
            text = "**Local summary:** Ready for review.",
            timestamp = "14:22",
            keyValues = listOf(
                UniAiKeyValueMetric("Net Collections", "₹1,48,200", UniSemanticTone.Success)
            ),
            stockRunways = listOf(
                UniAiStockRunway("Vivo V40", 3, UniSemanticTone.Danger)
            ),
            evidence = listOf(
                UniAiEvidenceItem("e1", "IMEI Ledger #04", "Room WAL", "312 verified units", "98%", "14:22")
            )
        )

        composeRule.setContent {
            UniDesignTheme(darkTheme = true) {
                Column(modifier = Modifier.verticalScroll(rememberScrollState())) {
                    UniAiMessageBubble(
                        message = message,
                        onEvidenceClick = { evidenceTapped = it.id },
                        onCopyClick = { copied = true },
                        onHelpfulClick = { helpful = true },
                        onRetryClick = { retried = true },
                        reducedMotion = true
                    )
                }
            }
        }

        composeRule.onNodeWithText("Net Collections").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("₹1,48,200").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Vivo V40 · 3d cover").performScrollTo().assertIsDisplayed()

        composeRule.onNodeWithTag("uni-ai-evidence-pill-e1")
            .performScrollTo()
            .assertIsDisplayed()
            .performSemanticsAction(SemanticsActions.OnClick)
        composeRule.waitForIdle()
        assertEquals("e1", evidenceTapped)

        composeRule.onNodeWithTag("uni-ai-action-copy-m1").performScrollTo().assertHeightIsAtLeast(48.dp).performSemanticsAction(SemanticsActions.OnClick)
        composeRule.onNodeWithTag("uni-ai-action-helpful-m1").performScrollTo().assertHeightIsAtLeast(48.dp).performSemanticsAction(SemanticsActions.OnClick)
        composeRule.onNodeWithTag("uni-ai-action-retry-m1").performScrollTo().assertHeightIsAtLeast(48.dp).performSemanticsAction(SemanticsActions.OnClick)
        composeRule.waitForIdle()

        assertTrue(copied)
        assertTrue(helpful)
        assertTrue(retried)
    }

    @Test
    fun uniAiProposalActionCard_confirmsL2AndDismisses() {
        var confirmed = false
        var dismissed = false

        composeRule.setContent {
            UniDesignTheme {
                UniAiProposalActionCard(
                    proposal = UniAiProposalItem(
                        id = "p1",
                        title = "Reorder 8 units · Vivo V40 Pro",
                        summary = "Host L2 confirmation required",
                        impactLabel = "Est. ₹2,56,000"
                    ),
                    onConfirm = { confirmed = true },
                    onDismiss = { dismissed = true },
                    reducedMotion = true
                )
            }
        }

        composeRule.onNodeWithTag("uni-ai-proposal-confirm-p1")
            .assertHeightIsAtLeast(48.dp)
            .performClick()
        assertTrue(confirmed)

        composeRule.onNodeWithTag("uni-ai-proposal-dismiss-p1")
            .assertHeightIsAtLeast(48.dp)
            .performClick()
        assertTrue(dismissed)
    }

    @Test
    fun uniAiErrorRetryBanner_invokesOfflineSummaryAndRetry() {
        var offlineTapped = false
        var retryTapped = false

        composeRule.setContent {
            UniDesignTheme {
                UniAiErrorRetryBanner(
                    message = "Network timeout",
                    onOfflineSummary = { offlineTapped = true },
                    onRetry = { retryTapped = true }
                )
            }
        }

        composeRule.onNodeWithTag("uni-ai-error-offline-summary")
            .assertHeightIsAtLeast(48.dp)
            .performClick()
        composeRule.onNodeWithTag("uni-ai-error-retry")
            .assertHeightIsAtLeast(48.dp)
            .performClick()

        assertTrue(offlineTapped)
        assertTrue(retryTapped)
    }

    @Test
    fun uniAiComposerDock_supportsScanPillVoiceHudEvidenceSheetAndUndoToast() {
        var text by mutableStateOf("")
        var scanAttachment by mutableStateOf<String?>("IMEI-8642-091")
        var voiceActive by mutableStateOf(false)
        var sent = false
        var evidenceOpen by mutableStateOf(false)
        var undone = false

        composeRule.setContent {
            UniDesignTheme {
                Column(modifier = Modifier.padding(16.dp)) {
                    UniAiComposerDock(
                        input = text,
                        onInputChange = { text = it },
                        onSend = { sent = true },
                        onScanClick = { scanAttachment = "IMEI-NEW" },
                        onMicClick = { voiceActive = true },
                        scanAttachmentLabel = scanAttachment,
                        onClearScanAttachment = { scanAttachment = null },
                        isVoiceActive = voiceActive,
                        voiceDurationSeconds = 4,
                        onStopVoice = { voiceActive = false },
                        onSubmitVoice = { voiceActive = false; sent = true },
                        reducedMotion = true
                    )
                    UniAiFloatingUndoToast(
                        message = "Proposal dismissed",
                        onUndo = { undone = true },
                        onDismiss = {}
                    )
                    if (evidenceOpen) {
                        UniAiEvidenceModalSheet(
                            evidence = UniAiEvidenceItem(
                                id = "ev1",
                                title = "POS Day Book",
                                source = "Room WAL",
                                excerpt = "19 bills settled",
                                confidenceLabel = "100%",
                                timestamp = "14:20"
                            ),
                            onDismiss = { evidenceOpen = false }
                        )
                    }
                }
            }
        }

        composeRule.onNodeWithTag("uni-ai-scan-pill").assertHeightIsAtLeast(48.dp).assertIsDisplayed()
        composeRule.onNodeWithTag("uni-ai-composer-scan").assertHeightIsAtLeast(48.dp).assertWidthIsAtLeast(48.dp)
        composeRule.onNodeWithTag("uni-ai-composer-mic").assertHeightIsAtLeast(48.dp).assertWidthIsAtLeast(48.dp)
        composeRule.onNodeWithTag("uni-ai-composer-send")
            .assertHeightIsAtLeast(48.dp)
            .assertWidthIsAtLeast(48.dp)
            .assertIsEnabled()

        composeRule.onNodeWithTag("uni-ai-composer-input").performTextInput("Check Vivo")
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("uni-ai-composer-send").performClick()
        composeRule.waitForIdle()
        assertTrue(sent)

        composeRule.onNodeWithTag("uni-ai-composer-mic").performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("uni-ai-voice-hud").assertIsDisplayed()
        composeRule.onNodeWithText("Listening · 00:04").assertIsDisplayed()

        composeRule.onNodeWithTag("undo-toast-action").performClick()
        assertTrue(undone)
    }

    @Test
    fun uniAiEvidenceModalSheet_displaysDetailsAndCloses() {
        var evidenceOpen by mutableStateOf(true)

        composeRule.setContent {
            UniDesignTheme {
                if (evidenceOpen) {
                    UniAiEvidenceModalSheet(
                        evidence = UniAiEvidenceItem(
                            id = "ev1",
                            title = "POS Day Book",
                            source = "Room WAL",
                            excerpt = "19 bills settled",
                            confidenceLabel = "100%",
                            timestamp = "14:20"
                        ),
                        onDismiss = { evidenceOpen = false }
                    )
                }
            }
        }

        composeRule.mainClock.advanceTimeBy(600)
        composeRule.waitForIdle()
        composeRule.onNodeWithText("POS Day Book").assertIsDisplayed()
        composeRule.onNodeWithTag("uni-ai-evidence-sheet-close")
            .performSemanticsAction(SemanticsActions.OnClick)
        composeRule.waitForIdle()
        assertTrue(!evidenceOpen)
    }

    @Test
    fun dashboardScreen_intelligenceDestinationSupportsTabletSplitPane() {
        composeRule.setContent {
            UniDesignTheme {
                DashboardScreen(
                    windowClassOverride = ShowcaseWindowClass.Expanded,
                    initialDestinationId = "intelligence"
                )
            }
        }

        composeRule.waitForIdle()
        composeRule.onNodeWithTag("intelligence-tablet-split").assertIsDisplayed()
        composeRule.onNodeWithTag("intelligence-chat-workspace").assertIsDisplayed()
        composeRule.onNodeWithTag("uni-ai-welcome-empty-state").assertIsDisplayed()
    }

    @Test
    fun dashboardScreen_intelligenceDestinationSupportsPhoneStackAndStarterPrompt() {
        composeRule.setContent {
            UniDesignTheme {
                DashboardScreen(
                    windowClassOverride = ShowcaseWindowClass.Compact,
                    initialDestinationId = "intelligence"
                )
            }
        }

        composeRule.waitForIdle()
        composeRule.onNodeWithTag("intelligence-phone-stack").assertIsDisplayed()
        composeRule.onNodeWithTag("intelligence-chat-workspace").assertIsDisplayed()
        composeRule.onNodeWithTag("uni-ai-starter-prompt-stock-runway").performScrollTo().performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithText("Reorder 8 units · Vivo V40 Pro").performScrollTo().assertIsDisplayed()
    }
}
