# JES AI OS 2.0.0-rc.1 — Phase 20

**Release candidate, not a public production release.** This package retains the Phase 1–19 source and adds product onboarding, a public non-sensitive release metadata endpoint, four administrator-assigned quota plans, installation checks and a chat API example. No billing, signed mobile binaries, new trained weights or unrestricted automation are included.

## Start locally

Install Python 3.11 or 3.12 and [Ollama](https://ollama.com/download). Start Ollama and run `ollama pull qwen3:4b-instruct` (or choose an installed supported model). From the extracted `JES-AI` directory on Windows:

```powershell
.\install.cmd
.\start.cmd
```

Open http://127.0.0.1:8765/product for the product page, or http://127.0.0.1:8765/ for chat. The installer does not install model weights, voice, browser, encryption or GPU training dependencies. The doctor reports core dependencies and local Ollama availability separately; an absent model is not a successful inference test. On Linux/macOS use `./install.sh` and `./start.sh`. Optional components and the platform-specific client sources are documented in README.md and clients/README.md.

## Upgrade from 1.9

Stop the old server and all workers. Copy the old `data` directory to a separate backup location and then into the new extracted directory. Retain custom environment variables, model allowlists and any external data directory mappings. Do not overwrite your only copy. Test a restored copy first. Existing Free (100 writes/day) and Team (500) quotas are unchanged. Pro (250) and Enterprise (1,000) are new. Account mode is optional; for a new local account-mode installation use the first-admin setup secret procedure in PHASE19.md and `start-platform.cmd`. Plans are assigned by an administrator; no subscription purchase or monetary charge occurs. Counts are UTC-day workspace API writes, including failed requests, not tokens. Single-user mode is not quota-metered. Team is retained for compatibility.

## Developer API

In account mode, open `/account`, sign in, create a workspace API key as owner, and save the secret securely. API keys are restricted to chat routes and health; they may read all chats in their workspace. Do not distribute them to untrusted users. Use an Authorization: Bearer header, not a query parameter. Browser session requests require the current workspace header, unlike scoped API keys. Example commands (replace model with an installed allowed model):

```powershell
$env:JES_CHAT_API_KEY = Read-Host 'Workspace API key'
.\.venv\Scripts\python.exe examples\chat_api.py
Remove-Item Env:JES_CHAT_API_KEY
```

The sample creates a new conversation. `GET /api/health` lists reachable allowed models; `GET /api/chats` lists chats; `POST /api/chats` with `{}` creates one (201); `GET /api/chats/{id}` retrieves it; `PATCH /api/chats/{id}` with `{"title":"New title"}` renames; `DELETE /api/chats/{id}` deletes it; `POST /api/chats/{id}/generate` with `{"content":"Hello","model":"qwen3:4b-instruct"}` returns newline-delimited JSON events (`token`, `sources`, `notice`, `error`, `done`). Check final status rather than assuming HTTP 200 means generation succeeded. API keys cannot directly request memory or knowledge. Public read-only `GET /api/release` returns the release version, plan limits and unresolved release gates, without account information. Revoke a key through the account UI. API access over untrusted networks requires a properly configured HTTPS deployment; the sample only targets loopback.

## Release qualification checklist

Before a public launch, complete all of these separately:

- [ ] Independent application security review, dependency/license audit and adversarial AI testing.
- [ ] Live model inference, quality, voice, image and concurrency tests on target hardware.
- [ ] Windows/macOS installation and signed Android/iOS builds; interactive browser accessibility tests.
- [ ] HTTPS reverse-proxy and container deployment verification; connection limits and monitoring.
- [ ] Active data protection, backup/restore drills, retention policy and incident response.
- [ ] Billing integration, applicable legal/privacy review, customer support and launch approval.

The 500 built-in roles are prompt configurations sharing installed models. Studio capabilities are bounded as documented in earlier phases. In particular generated software is not automatically executed, mobile apps are source shells, and media tools are local processing rather than generative video/image models. See PHASE19.md for security and backup procedures. Never expose Ollama or unauthenticated personal mode to the public internet. Do not market the platform as production-certified until release gates are satisfied.

## Run tests

`python -m pip install -r requirements-dev.txt -r requirements-security.txt`, then `python -m pytest -q`. Optional actual multimedia tests require FFmpeg/eSpeak. `node tests/test_games.cjs` and `node tests/test_companion_cache.cjs` verify standalone logic. See release validation report for observed results, not a certification.
