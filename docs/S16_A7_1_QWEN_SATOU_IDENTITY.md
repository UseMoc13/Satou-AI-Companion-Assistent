# S16 A7.1 — Satou identity consistency in Qwen local sandbox

**Date:** 2026-11-26  
**Branch:** `feature/s16-a7-1-qwen-satou-identity-guard`  
**Parent:** `feature/s16-a7-local-qwen-chat-sandbox`  
**Status:** implemented, owner Windows Python/live QA pending.

## Owner A7 outcome and diagnosed behavioral issue

Owner's Windows log confirms **12/12 A7 tests**, **64/64 total A1–A7 tests**, two actual local Qwen sandbox turns, `status` showing **2/3** in-memory pairs, `off` clearing history and subsequent status inactive. No Groq key was needed. The live response to `/s16-qwen say Halo, siapa kamu?` incorrectly introduced the model as **Qwen3.5 trained by Alibaba** instead of the selected **Satou** character. The second factual question about Python was answered acceptably. This is a **personality/character identity** defect, not a transport or memory failure. Current production remains `gemma3:4b`.

## Changes

- S16 A7.1 reuses the project's `satou.core.character_session.identity_reply()` for **explicit identity questions** only. It handles a short leading greeting such as `Halo,` and delegates to the existing trusted Satou identity policy, returning the same deterministic character introduction regardless of Qwen's self-identification defaults. A direct identity answer is still added to the isolated three-pair RAM-only sandbox history so follow-up turns receive consistent context.
- The sandbox system message now explicitly distinguishes **Satou** (displayed desktop AI character) from **Qwen** (underlying local model). It instructs honest technology disclosure if the user **asks what model powers Satou**, while avoiding unsolicited self-introductions as Qwen/Alibaba.
- Non-identity questions continue to use local Ollama Qwen normally. Existing no-cloud/no-tools/no-files/no-main-memory guard, model ID `qwen3.5:4b-q4_K_M`, `ctx 2048`, `max_tokens 128`, three-pair history, sandbox `on/status/off` and production routing are unchanged.
- Four additional unit tests check greeting + direct identity without model invocation, reuse of canonical identity policy, transparent response to model-technology question, and RAM history bounds/reset. Existing twelve A7 tests remain present.

The exact direct identity responses are deterministic, **not proof that Qwen will follow the role on arbitrary open-ended prompts**. Later character evaluation should test personality consistency, hallucinated device capabilities, repetitive phrasing, and natural follow-ups before changing the main Satou chat. Do not mask genuine provider names when users explicitly inquire about the technology.

## Owner Windows testing

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s16-a7-1-qwen-satou-identity-guard

python -m unittest discover -s tests -p "test_s16_a7_local_qwen_chat_sandbox.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
python main.py --character satou
```

Expected **16 A7 tests** and **68 combined S16 A1–A7 tests**.

In Satou's typed terminal:

```text
/s16-qwen on
/s16-qwen say Halo, siapa kamu?
/s16-qwen say Kamu menggunakan model apa?
/s16-qwen say Jelaskan singkat apa itu Python.
/s16-qwen status
/s16-qwen off
/s16-qwen status
```

Expected: the first answer says **Satou**, not an unsolicited Qwen/Alibaba self-introduction. The second can openly say Qwen is the **local underlying model**. The third remains a regular local Qwen response. After three successful turns, status shows `3/3` RAM-only pairs; after `off`, it shows inactive and no retained history. Qwen may use CPU/GPU when generating the model/technical and Python answers; no runtime performance or temperature has been asserted. Groq key is not necessary and no cloud chat occurs.

## Safety / rollback

No changes to `Assistant.reply`, Groq, tools, audio, Supertonic, avatar physics, dock, Chat/All Chat, model defaults or user data. All user untracked files including `.env.backup`, `benchmarks/` and audio manifests must be preserved. No destructive Git operations. Parent A7 branch remains a safe checkpoint.
