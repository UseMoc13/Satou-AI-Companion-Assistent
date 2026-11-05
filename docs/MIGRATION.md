# Refactor & migration from old ai-assistant ZIP

## Preserve
- Old ZIP as offline backup, not Git source.
- Old SQLite user facts (`memory.db`) via `scripts/migrate_legacy_memory.py`.
- Piper/RVC files separately offline if legally owned; no files bundled.
- Core design: local+cloud models, memory separation, permissions before PC control.

## Replace
- Dual `voice_main.py` / `voice/voice_main.py` -> single `satou/cli.py` entrypoint and isolated `voice/basic.py` demo.
- Hardcoded model names -> `.env` and `Settings`.
- Gemini-only embeddings -> local-first future embedding job; current retrieval is safe lexical baseline.
- Regex-based/freeform automatic computer execution -> explicit allowlisted slash commands, future permissioned registry.

## Deliberately postponed
- Automatic semantic memory extraction; protects against false remembered facts.
- Old conversation/site-history import; may contain sensitive material.
- Wake word, F9 toggle, live TTS interrupt, screen/camera capture, custom RVC, avatar and automatic multi-step agent.

## Security reminders
- Do not commit `.env`, `data/`, `.db`, audio or model weights.
- `/read` is restricted to the workspace directory. It refuses path traversal and symlinks outside it.
- Tools do not run automatically from LLM output. No commands that delete or modify files.
- Back up private data before running any migration.
