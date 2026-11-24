# H39-B3.27c — Social Turn Control (Opt-in Groq + Qwen)

## Evidence from Windows results

After H39-B3.27b, user validation passed: focused 29/29, H39 234/234, H21 full 2625 tests (2 skipped). Live Groq to Qwen model identity now returns truthful local-runtime-status on Satou and Capri. However, both characters still answered boredom with generic multiple-question prompts and Capri did not correct an incorrect greeting of 'Halo Satou.'.

Passing these unit tests confirms contracts, **not** that social dialogue feels natural. We retain the real dialogue assessment as an open concern.

## Design changes

An isolated deterministic social-turn policy classifies only small, plain user text in the active experimental route: greeting, wrong-character greeting, first-person boredom/companionship, short news of completed work, or ordinary. Tool/device requests, long or quoted text, and technical questions have no special social routing.

Each recognized act adds one **prewritten public instruction** to the short Satou/Capri system prompt. A prior question by the remote assistant can add a fixed no-repeated-question hint; no user text or assistant text is pasted into that system instruction. Existing consented remote history is still passed through the normal bounded chat-history role only. Personal SQLite memories, custom profiles, screenshots, camera, files and tool outputs remain excluded.

- A greeting should respond warmly without automatically asking what service to provide.
- Boredom should prompt one concrete casual conversational move rather than a questionnaire or topic menu.
- A completed-work update should receive one specific reaction instead of generic follow-up questions.
- Capri greeted as Satou should correct the character name gently; Satou greeted as Capri should do likewise.
- An offline response reviewer flags generic follow-ups, multiple questions and missed name correction for evaluation only. **It does not rewrite, retry or suppress model responses.**

API endpoint, response limit, privacy permissions, fallback state, Qwen, voice and avatar are unchanged. System prompts stay within the provider's 550-character limit and do not require another Groq request.

## PowerShell validation

~~~powershell
git fetch origin
git switch feature/s13-h39b327c-social-turn-control
git pull --ff-only origin feature/s13-h39b327c-social-turn-control
python -m unittest discover -s tests -p "test_h39b327*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
~~~

## Live character review

Set your Groq API key only in local PowerShell; never include its value in logs, messages or GitHub. To enable the opt-in test:

~~~powershell
$env:SATOU_GROQ_CHAT_ENABLED="true"
python main.py --character satou
~~~

Then type:

~~~text
/groq-mode on
Halo Satou.
Aku baru selesai mengerjakan tugas kuliah.
Aku sedang bosan, temani aku ngobrol sebentar.
/groq-mode off
/exit
~~~

Restart separately with `python main.py --character capri`. Keep the same messages but begin with `Halo Satou.` to challenge Capri's identity. Judge these aspects: (a) does the reply address the message concretely, (b) does the boredom answer start something rather than ask for a topic, (c) does it avoid repetitive offers/menus, (d) does Capri remain Capri, and (e) is it still accurate and respectful? Record the exact outputs, but never paste sensitive details or the key.

## Scope and limitations

Opt-in text CLI only. There is no audio/GUI integration here and no claim of production readiness. Prompt guidance increases the chance of natural dialogue but cannot guarantee it; production data/privacy decisions need stronger provenance-based controls than regex filtering. Groq remains unavailable to raw device sensors and tool operations.

Rollback by returning to feature/s13-h39b327b-dialogue-grounding or disabling SATOU_GROQ_CHAT_ENABLED.
