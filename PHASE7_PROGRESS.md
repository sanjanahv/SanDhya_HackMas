# Phase 7 — Premium UI/UX

Specification: shared V3.0 document sections 7.1–7.11.
Depends on the verified Phase 6 checkpoint. Intended branch:
feature/phase7-premium-ui, based on feature/phase6-calendar if not merged.

## Work chunks

1. Shared design tokens and light/dark/system themes; retain the existing palette.
2. Persistent collapsible assistant panel and supporting-record navigation.
3. Accessible panel resizing, reset/persistence and meaningful loading states.
4. Full-screen photograph inspection and dedicated property comparisons.
5. Responsive layouts, reduced motion, keyboard/focus checks and actual renders.
6. Regressions, documentation and verified feature-branch publication.

Initial UI drafts exist but are not yet integrated or verified. Voice controls
will reuse the existing interface without changing Dhyan's voice pipeline.

## Workspace checkpoint based on ffd896a

main.tsx, WorkspaceControls.tsx and premium.css add an assistant rail, theme preferences, panel range controls, comparison and full-screen evidence inspection. No schema changes. Reset workspace restores widths. TypeScript and Vite passed with a bundle-size warning. Device renders, full contrast and keyboard audit, gesture coverage and overlay alignment remain open.

## Follow-up after 8d62e22

WorkspaceControls, premium.css, main and useModalFocus now support drag and pinch, keyboard zoom, nested Escape handling, conflict alternatives and improved dark map and sidebar contrast. Typecheck and build passed. Isolated Chromium with synthetic photos checked all ten specified viewport widths and landscape 844×390 for document overflow, theme reload, assistant toggle, client and comparison dialogs, zoom and Escape, dashboard and uncaught errors. Screenshots kept outside Git. This is not a screen reader audit or hardware touch certification.

## Acceptance follow-up from edc46aa

Added axe-core to browser acceptance, fixed contrast findings and added motion-aware loading states. Automated WCAG checks across ten states passed. Run npm ci before browser verification.
