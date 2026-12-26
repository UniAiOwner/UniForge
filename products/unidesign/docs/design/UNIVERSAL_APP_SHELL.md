# Universal Application Shell

**Status:** P2.2 implementation contract v0.1; runtime qualification pending.

## Responsibility boundary

`UniversalAppShell` owns only shared application chrome:
- compact bottom navigation;
- medium/expanded navigation rail;
- optional global header slot;
- optional contextual side panel with responsive side/stack placement;
- stable navigation test tags.

The product host owns:
- destination identity and navigation policy;
- saveable state and back-stack policy;
- workspace content and scrolling;
- contextual panel content;
- business data, authorization, transactions and all domain actions.

The shell must never imply that selecting a destination or rendering a panel authorizes a business operation.

## API shape

```kotlin
UniversalAppShell(
    windowClass = UniWindowClass.Expanded,
    navigationItems = listOf(
        UniversalNavigationItem(id = "overview", label = "Overview"),
        UniversalNavigationItem(id = "inventory", label = "Inventory")
    ),
    selectedDestinationId = selectedId,
    onDestinationSelected = onSelect,
    header = { ProductHeader() },
    contextualPanel = { OptionalAssistantOrContextPanel() },
    contextualPanelWidth = 300.dp,
    contextualPanelMinWorkspaceWidth = 560.dp
) {
    ProductWorkspace()
}
```

Omit `header` or `contextualPanel` when the product does not need them. Contextual panel placement is based on the shell's available width, not physical device labels:
- side-by-side when available width is at least panel width + minimum workspace width;
- stacked below the workspace when narrower;
- navigation remains a bottom bar in Compact and a rail in Medium/Expanded.

## Shared window classes

`UniWindowClass` is product-neutral:
- Compact: bottom navigation.
- Medium: navigation rail.
- Expanded: navigation rail.

The showcase retains `ShowcaseWindowClass` as a source-compatibility typealias only. New product integrations should use `UniWindowClass`.

## State and accessibility

The shell is stateless. The host passes the selected destination and handles selection callbacks. Navigation items retain Material 3 selected/click semantics and use stable `navigation-<id>` test tags. The shell does not request or forcibly transfer focus during reflow.

Hosts must provide human-readable localized labels and preserve their own saveable destination/scroll state. Hosts are responsible for TalkBack, keyboard, touch-target, RTL, font-scale, resize and restoration qualification.

## Current limitations

- Six instrumentation tests are authored but not executed.
- Split-screen/continuous resize and physical tablet/phone layout remain unverified.
- No second-domain UniMed integration is included here; that is the P2.8 portability gate.
- This is a Compose API for the current Android renderer, not a cross-platform or web SDK.
