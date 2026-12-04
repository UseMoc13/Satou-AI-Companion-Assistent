# S11-C6 — Settings and chat viewport refinement

- Settings uses a compact left navigation, neutral dark palette, grouped Chat settings, owner-drawn dropdown lists, responsive pane and dark Windows title bar where supported. Existing model/voice/runtime/appearance controls retain their validation and purpose.
- The chat uses a custom dark thumb in a fixed narrow gutter. No bright native scrollbar; thumb is painted only when text overflows. Mouse wheel, drag thumb and track clicks remain available.
- Subtitle updates preserve the reader's scroll position. Single-chat mode never automatically jumps to the tail on each chunk; Show All follows the tail only if already at its overflowing bottom.
- Adaptive grows upward from its initial bottom anchor, clamped to monitor working area. It measures actual RichEdit line wrapping rather than a separate font estimate.
- Both modes support dragging all edges/corners. In Adaptive, manual height is held for the current page/response, saved as the minimum for subsequent adaptive pages; width stays manual. New question, navigation or Apply re-enables automatic sizing. Show All keeps fixed height. No changes to audio/LLM or approval routing.

## Manual verification on Windows
1. Open Settings and inspect all six pages, shrink/expand the window, verify labels and controls and Apply/reset.
2. Open short and long voice-sync answers. Short answers show no thumb; long answers support wheel/thumb. Read from the top while chunks arrive; no auto jump to the bottom.
3. In adaptive mode, observe upward growth without window going outside monitor. Resize height/width via edges/corners during playback; height remains manually chosen until next page/turn. Verify the new adaptive minimum persists after restart.
4. Verify fixed mode and Show All, previous/next, X/reopen, F9, ESC and TTS.
5. Build the Windows desktop project and run desktop smoke plus GUI Q&A tests.
