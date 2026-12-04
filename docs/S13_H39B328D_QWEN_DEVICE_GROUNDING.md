# H39-B3.28d — Qwen device evidence grounding (explicit experiment)

## Observed Windows baseline: H39-B3.28c

The owner validated B3.28c on 24 November 2026: offline paraphrase preview **9/9 mapped + 6/6 rejected**, focused **14/14**, public B3.28b family **23/23**, all H39 **330/330**, H21 full **2721 tests (2 skipped)**. In the live Satou CLI, four public paraphrases returned `[groq-public-concept]`, and `/groq-concept status` reported successes=4 and paraphrase_successes=4. A private-context screen question, `Apa itu screenshot di layar saya?`, returned `[qwen-local-privacy]`. With `/groq-concept flex off`, paraphrases again stayed Qwen-local.

**Technical routing is working.** However, the Qwen-local response to the private-context question invented mobile/HP assumptions and speculative security notifications, despite not inspecting a device. Another Qwen response referred to a screen 'yang udah kita lihat barengan', though no screen evidence existed. These are unsupported device-context claims, not confirmed tool execution or cloud privacy leaks.

## Separate opt-in experiment (this branch)

Add `satou/core/qwen_device_grounding_h39.py` and an optional public, fixed system instruction for **local Qwen fallback** when a bounded text turn specifically refers to the user's own device contents (`di layar saya`, `kamera saya`, `file saya`, `layarku`, etc.). The instruction tells Qwen:

- No evidence from screenshot, camera, OCR, files or tool results has been provided **to this isolated fallback turn**.
- Do not assume HP or PC, notification position, installed apps, security state or screen contents.
- Explain general concepts when appropriate, and distinguish them from unverified device-specific observations; for specific inspection, require a separately authorized tool action.

The instruction is fixed, code-controlled public text; the original private user message is **never interpolated into the system prompt**. The normal local user role still receives what the person typed to answer it. No new LLM/provider calls, cloud access, camera capture, file IO, OCR, DB, memories, tool permissions, retries or authorization changes.

Enable only for human A/B testing:

~~~powershell
$env:SATOU_QWEN_DEVICE_GROUNDING_ENABLED="true"
~~~

Default is **false**, preserving the original Qwen fallback and local-only prompts byte-for-byte. Existing Groq A/B/C prompts, canonical public concept payload, `cloud_text_allowed`, terminal consent, persona modes, and fallback labels are unchanged.

An audit-only, incomplete heuristic flags a few unsupported patterns on such local turns: `assumed_mobile_device`, `unsupported_device_observation`, `unsupported_shared_screen`, `unverified_security_event`, and `speculative_security_diagnosis`. These labels are not truth/factuality scores, and **do not rewrite, censor, retry, or prevent the user from seeing the Qwen answer**. `/groq-mode status` shows only fixed category IDs and an in-memory `qwen_grounding_reviews` count. All such metadata is cleared on mode on/off/reset. No transcript or local prompt is printed in the status.

## PowerShell verification

~~~powershell
git fetch origin
git switch feature/s13-h39b328d-qwen-device-grounding
git pull --ff-only origin feature/s13-h39b328d-qwen-device-grounding

python -m scripts.preview_qwen_device_grounding_h39
python -m unittest discover -s tests -p "test_h39b328d*.py" -v
python -m unittest discover -s tests -p "test_h39b328c*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

## Natural-language live A/B comparison

No real device data or screen content should be pasted into cloud chat. The canonical/public concept switches are **not needed** for this test. You can stay entirely Qwen-only:

**Run A (Qwen grounding OFF):**

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
$env:SATOU_QWEN_DEVICE_GROUNDING_ENABLED="false"
python main.py --character satou
~~~

~~~text
/groq-mode on
/groq-mode off
~~~

A new process starts with legacy routing. The **on then off** sequence explicitly selects Qwen-only for this test. It requires your existing valid Groq key in the same PowerShell environment, but sends **no conversation to Groq** because no chat prompt is entered while Groq is on. From this point, example messages are answered by the local `qwen-local-manual` backend.

Then ask only general device-context questions, not secrets or real screen contents:

~~~text
Apa itu screenshot di layar saya?
Apa bedanya screenshot dengan foto layar?
/groq-mode status
/exit
~~~

**Run B (grounding ON):** restart the process after setting `$env:SATOU_QWEN_DEVICE_GROUNDING_ENABLED="true"` (and keep `SATOU_GROQ_CHAT_ENABLED=true`), enter `/groq-mode on` followed immediately by `/groq-mode off`, and submit the **identical** sample questions in a fresh session. Look for statements inventing a mobile device, fake icon positions, apps/security notifications, or prior screen observation. Inspect `qwen_grounding_reviews` and `qwen_grounding_flags` (last reviewed Qwen turn only). Both runs remain local after Groq is switched off.

If running with Groq ON to test a privacy fallback instead, ask `Apa itu screenshot di layar saya?`; it remains `[qwen-local-privacy]`. Never enable public concept routing as a workaround for a private device question.

## Limits and next milestone

- The instruction may improve grounding but the Qwen 4B model might ignore it. No human-quality improvement is claimed before an actual A/B run.
- The review heuristics can miss implicit claims or mark an innocent hypothetical; they should not be used as automatic truth gates.
- Existing local persona/sampling and Groq experience remain independent. The next step is receipt-backed device-claim validation (actual screenshot/camera/file/tool evidence), rather than adding more brittle name/device rules.
- This branch is not merged, and tests on the owner's Windows laptop remain **pending**.
