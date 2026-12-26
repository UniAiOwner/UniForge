# ODI-2 — Official Design System Comparison (`UDS-ODI-2-2026-01`)

| System | Token Hierarchy | Grid / Spacing | Typography | Motion | Accessibility Stance |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Material 3 Expressive** | Reference -> System -> Component | 4dp/8dp + WindowSizeClass | 30 styles (15 base + 15 emphasized) | Spring physics | Dynamic contrast + 48dp touch targets |
| **Apple HIG (Liquid Glass)** | Semantic materials + tint | Safe areas + floating nav layer | Dynamic Type + weight reinforcement | Fluid spring morphing | Reduce Transparency + Increase Contrast fallbacks |
| **Microsoft Fluent 2** | Primitive -> Alias -> Component | Density modes (compact/comfortable) | Segoe/Inter cross-platform scale | Functional transitions | High-contrast Windows themes + focus rings |
| **IBM Carbon** | Global -> Semantic alias tokens | 2x Grid + 2/4/8px (`$spacing-01..13`) | IBM Plex tabular alignment | Productive vs Expressive curves | WCAG AA baked into token pairs |
| **Shopify Polaris / Primer / GOV.UK** | Merchant/CSS-var/Service tokens | Single-column forms vs dense tables | Readable 16px+ body / tabular nums | Minimal functional | Gold-standard keyboard & error summaries |
