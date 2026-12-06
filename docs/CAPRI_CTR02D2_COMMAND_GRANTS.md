# CTR-02D2 — Per-command local grant settings

## Purpose

CTR-02C2 requires two independent permission facts:
- the existing live legacy/category grant; and
- a versioned grant for the exact canonical command ID.

Before CTR-02D can be connected to existing dispatch, the exact command grant
needs a safe owner-managed settings surface. This stage adds that surface and a
live reader. It does not wire execution.

## Settings behavior

The Capri PC Control page now includes **CTR-02 · Izin Perintah Individual**.
It lists every canonical tool ID in the CTR-02 policy catalog (including the
legacy local read tools) with its permission group and approval mode.

Each item is OFF by default. Saving writes only the exact key derived from the
canonical tool ID:

`SATOU_CAPRI_COMMAND_<CANONICAL_TOOL_ID>`

The value is either `off` or `ctr02-command-policy-v1`. Unknown keys and
other values are rejected by the explicit SafeEnvSettings allowlist.

The existing global mode, C7B terms, and category grants remain separate.
A command grant does not replace any of them. For one-shot policies, every
execution still requires a fresh local `IZINKAN SEKALI` approval bound to the
request and validated scope. Plan policies still require the dedicated
per-step workflow executor; this stage does not enable them.

The existing **CABUT SEMUA IZIN TOOL LOKAL** action also clears every
per-command grant.

## Runtime reader

`command_granted(settings, tool_id, root=...)`:
- resolves only a canonical tool ID in the immutable C1 catalog;
- requires Capri local tool mode to remain live and `auto`;
- requires the existing C7B terms to match in both settings and live .env;
- requires the exact command key to contain the current C1 policy version.

It is only one evidence source. Runtime authorization must also independently
check the legacy/category grant, trusted scope, source, request binding,
approval evidence, and live consent immediately before dispatch.

## Cross-language catalog parity

`CapriCommandGrantCatalog.cs` contains the closed UI-side ID list and the
one-shot/plan classifications. The Python test compares its IDs and approval
modes against `capri_command_policy_ctr02.CATALOG` to prevent drift.

## Validation

```bat
py -3.12 -m unittest tests.test_capri_command_grant_ctr02 -v
dotnet build apps\satou-desktop\Satou.Desktop.csproj
```

Passing these checks validates settings parsing, exact grant lookup, catalog
parity, and compilation only. Chat/voice/dock routing and executor dispatch
remain intentionally unconnected.
