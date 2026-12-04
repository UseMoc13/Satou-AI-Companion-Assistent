# S11-D2A0.1 — Independent companion dock

The main avatar form remains the lifetime owner of the Python-connected
visual client. The dock is an unowned, separate WinForms window; chat and
settings are owned by the dock so hiding the avatar cannot hide them.
No new backend protocol, microphone action or permission.

- Bottom-right default; drag grip/name/status to reposition. Clamp on
  startup and drag release. Minus collapses to a grip and plus, not exit.
- Menu left click Settings; right click chat. Avatar right click chat,
  double left click Settings, drag and wheel keep working.
- Recall-hide: if avatar moved away, recall above dock; next click hides;
  next click shows above dock. Toggle: hide immediately or show at dock.
  Hide/show is immediate, not a new animation clip. Hidden avatar stops
  animation timer. Voice auto-open anchors to dock when avatar hidden.
- Desktop Dock settings: theme, model name, independent topmost, startup
  visibility, summon mode, reset dock position and recall. Model name
  identifies active visual pack, not the Ollama model. Four palettes.
- Removed painted status/name bubble from the avatar; status dot on dock.
  The sprite bottom anchor is adjusted for the smaller transparent margin.
- Local dock preferences stored in ignored workspace/avatar/dock-preferences.json.
- Existing chat history, character selection, audio, model and memory unchanged.

## Validation
Build and smoke test (60 checks expected), then test startup, dragging dock
and avatar independently, recall-hide-show, collapse-expand, all themes,
name visibility, independent topmost and restart persistence. Test hidden
avatar chat (manual and F9 auto-open), settings and voice playback, Ctrl+C
and exit from Settings. Test on secondary screen and different DPI.
No third-party assets added.
