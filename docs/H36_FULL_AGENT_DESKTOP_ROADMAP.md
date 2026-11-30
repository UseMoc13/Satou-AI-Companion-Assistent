# H36 — Full Agent Desktop Integration for Capri

Owner direction (2026-11-30): integrate all compatible Agent Desktop features into Capri, not only status and Notepad summary. Target is coverage of supported operations on Windows; audit the actual installed CLI version/protocol and app compatibility before promising individual upstream commands. Agent Desktop 1.3.1 is the previously owner-tested baseline, not a claim about latest upstream.

## Existing verified foundation

- H36-A: read-only status and Notepad element count accepted by owner.
- H36-C1/C3B.1: one-shot Notepad focus happy path verified, with separate action approval; remaining native safety edges pending.
- H36-C2: PC read-only start/pause/resume bridge owner-tested; STOP/restart/Gesture edge acceptance pending.
- C16-PC G5: synthetic Notepad write experimentally observed, separate from production Capri; not unrestricted text writing.
- H36-C6A/B: live system proposal only. C6D standing authorization is implemented for two low-risk reads; native live grant/revoke not yet verified.
- H36-C7A: four positive and four negative preview cases owner-tested. C7A.1 grounding and formatting implemented, QA pending.

## Planned milestones (not implemented by this document)

| Stage | Target | Release gate |
|---|---|---|
| C7A.1 | Capability grounding, identifier formatting | Local metadata accuracy, no execution |
| C7B/C7C | Trusted typed intent router, permission integration | Native C6D grant/revoke, existing gateway validation, no raw desktop context to cloud |
| C7D/E/F | Natural local responses, voice/gesture input, QA | F9/F8 transcript confirmation, STOP and takeover |
| D | Multi-app observation: app/window enumeration, scoped accessibility tree, element search and read | Installed CLI capability audit, scoped selection, local-only data |
| E | Window/app lifecycle: launch, focus, close, minimize/maximize, move/resize | Separate action gateway, verified target, unsaved-work protection |
| F | UI interaction: click, set-value/type, keypress/shortcut, scroll/drag, menus and forms | Fresh target, scoped consent, bounded execution and input handoff |
| G | Visual fallback: screenshot, OCR, local vision | Explicit capture scope, local processing, sensitive-region protections |
| H | Clipboard/data interaction | Explicit read/write scope, no secret upload, separate high-impact confirmation |
| I | Multi-step orchestration | Per-task plan, per-step policy, bounded retries, postcondition verification, interruption |
| J | Full integration QA | Compatibility matrix, privacy, safety, performance, permission UI, checkpoint |

## Cross-cutting requirements

Central typed adapter, closed operation schemas, capability detection and version compatibility, no shell passthrough or unrestricted model execution. Local trusted owner owns tool calls; model proposals are untrusted. Preserve PC/Gesture mutual exclusion, physical takeover, stop/revoke, input release, stale-target rejection, audit and bounded budgets. Distinguish read, write, capture, outbound and app actions. Local-only private data by default; no broad cloud access. Permission UI should expose per-tool/per-app availability and scoped grants, separate from routing mode. Always-allow only for reviewed low-risk operations; irreversible, external or sensitive actions require specific approval. Do not claim every upstream feature is supported on Windows until verified.

Proposed dedicated Settings area Assistant Tools > Agent Desktop: overview, tool calling, capability management, permissions, desktop control, privacy, audit, and advanced limits. UI migration not implemented here.
