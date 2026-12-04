# H39-B3.27d — Fix B3.27c test failure, local character identity, audit-only social flags

## Evidence from live Windows verification

- The B3.27c focused suite ran 38 tests: 1 failed; the broader H39 suite ran 243 tests: the same single failed. H21 FULL 2634 tests (2 skipped) failed because of that identical assertion.
- Root cause: `test_turn_policy_forbids_generic_question_or_topic_menu` checked for literal `jangan` although the production hint said `bukan bertanya balik atau memberi menu topik`. The semantic intent was preserved; the wording-only test was brittle.
- Live Groq calls worked; Satou still replied to boredom by offering choices. Capri greeted as Satou replied 'Halo Satou!' and subsequently addressed the user as 'Satou', incorrectly treating the character's name as the user's.
- Since no other failing tests appear, there is no observed model-routing or privacy regression in this log. All claims about B3.27d are still pending user-side regression verification.

## Changes

1. The test asserts the *semantic prohibition of follow-up questions*, rather than requiring the exact word 'jangan'. It remains meaningful: it checks that the hint mentions a concrete mini-conversation and rejects topical menus.
2. A very narrow local identity correction handles only **plain, short, exactly matched incorrect-character greetings**, such as 'Halo Satou.' when the active character is Capri. It produces 'Hei! Aku Capri, bukan Satou 😄 Senang kamu mampir.' with backend label `local-character-identity`. Neither Groq nor Qwen is contacted and the wrong-name greeting is not added to remote history. This prevents the Groq context from treating that name as a likely user name on the next turn.
3. Ordinary greetings addressed to the correct character, longer multi-sentence requests, and all technical queries still follow their existing cloud/privacy/local routes. This is not a global script or general answer replacement.
4. Groq replies on normal social turns can now be flagged by an **audit-only** function (for example `generic_followup`, `multiple_questions`, or `topic_menu`). The fixed diagnostic IDs are visible in `/groq-mode status` as `social_flags=...`, without printing the prompts, answers or secrets. The audit does not block, modify, retry or re-call the LLM.
5. After `/groq-mode off`, the ephemeral social flags are cleared. All existing privacy checks, no-tool boundaries, fixed Groq provider model/URL and Qwen fallback remain unchanged. Voice/GUI/avatars are not integrated in this stage.

## Windows verification

~~~powershell
git fetch origin
git switch feature/s13-h39b327d-social-identity-audit
git pull --ff-only origin feature/s13-h39b327d-social-identity-audit
python -m unittest discover -s tests -p "test_h39b327*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

After those tests, optional live QA (valid key in local PowerShell only; never paste it):

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
python main.py --character capri
~~~

~~~text
/groq-mode on
Halo Satou.
Aku baru selesai mengerjakan tugas kuliah.
Aku sedang bosan, temani aku ngobrol sebentar.
/groq-mode status
/groq-mode off
/exit
~~~

Expected: the first reply has `[local-character-identity]` and names Capri, without a Groq request. The finished-work and boredom turns should be labeled `[groq]` unless privacy fallback is used. `/groq-mode status` may report `topic_menu` if the model still generates option lists. Those flags measure unresolved behavior; they are **not** quality passes.

Repeat in a fresh Satou session with `python main.py --character satou` and greet it normally as 'Halo Satou.' to verify a normal `[groq]` greeting. Do not use tests as evidence of naturality; judge actual response excerpts. Avoid exposing confidential contents, personal memory or credentials to Groq.

## Next architecture decision

Stop an endless cycle of merely adding prompt instructions. Once B3.27d technical tests pass, consider the separate H39-B3.28 Privacy & Intent Gateway: understand conceptual screenshot/camera/file questions versus real device-access requests using trusted provenance, explicit consent and local-only processing. Continue human A/B dialogue evaluation without unbounded prompt growth or automatic cloud retries.
