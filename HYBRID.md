# JES AI OS 2.1 — Phase 21 Hybrid Intelligence (release candidate)

The cumulative package includes all Phase 20 sources. Hybrid chat and a separate provider council are new. No paid provider is enabled by default, and the original local mode remains available. Do not deploy hybrid mode to a network: its local single-user server has no account authentication.

## Windows installation / upgrade

1. Stop the previous server and its workers. Extract the Phase 21 ZIP into a new directory. Keep the old installation as a backup. With both servers stopped, copy the entire old `data` directory into the new `JES-AI` directory; also back up custom paths if you changed `JES_DB` or `JES_PLATFORM_DATA`. Do not copy the old `.venv` directory, because venv paths may be absolute.
2. Open PowerShell inside the new `JES-AI` directory. Run `./install.cmd` (or `.\install.cmd`). Existing Ollama models are shared by both installations, so you do not need to download them again. Check `ollama list`.
3. Optional: `ollama pull gemma4:e2b` to add a smaller Gemma 4 local variant, if your hardware and Ollama version support it. Other installed non-cloud Ollama models continue to work. Use `ollama run gemma4:e2b` to test it.
4. For local-only operation: `.\start.cmd`. For hybrid mode: `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-hybrid.ps1`. This process-specific policy option does not change the machine or user execution policy. Review the script before executing it.
5. The hybrid launcher prompts for each provider's key using masked input and then the exact model IDs from its console (comma-separated; do not include a provider prefix or `models/`). Press Enter at the key prompt to skip a provider. Keys are not saved to disk or displayed, and must be entered again on restart. The server receives them as process environment variables; trusted local processes with sufficient access can still inspect them. Never share keys or paste them into a chat. The launcher clears its key variables when it exits.
6. Open `http://127.0.0.1:8765` after startup. Use the model selector in the main chatbot. Local models require no confirmation or provider key. Select a Cloud entry for a provider call. Each cloud chat requires confirmation and sends the message, recent completed text chat history (up to 32 turns), and personality instructions. Do not use cloud mode for sensitive chat histories. Attachments, library retrieval, semantic search, and memory retrieval are disabled for these requests. Use local mode for those features. A previously discussed private detail in chat text can still be included in history; start a fresh chat if needed.
7. Click **Hybrid Intelligence · Cloud** in the sidebar for the council, specialist role selector and usage ledger. Select 1–3 distinct models, at least one cloud model, and enter the prompt. Each selected model receives the same prompt and selected role instruction independently; results are displayed side by side in text. No previous chat, memory or documents are retrieved. All 500 specialist roles are available for this single-prompt interface. The previous agent workflow runners continue to use local models. The council does not execute tools or automatically synthesize a consensus.

## Provider setup

| Provider | Console | Model configuration |
|---|---|---|
| OpenAI | https://platform.openai.com/api-keys | Exact ID supporting Chat Completions, e.g. `gpt-5.4-mini` if still enabled for your project |
| Anthropic | https://console.anthropic.com/ | Exact Messages API model ID, e.g. `claude-haiku-5-5` |
| Google | https://aistudio.google.com/apikey | Exact Gemini GenerateContent model ID, e.g. `gemini-3.8-flash`; eligible hosted Gemma models may also be configured |
| xAI | https://console.x.ai/ | Exact Chat Completions model ID shown in your xAI project |

Examples are not guarantees of project access. Providers can retire models, change APIs, charge separately or limit access. ChatGPT/Claude/Gemini/Grok app subscriptions are not necessarily API credits. Consult the provider console. Supported protocols: OpenAI and xAI Chat Completions, Anthropic Messages, Google streamGenerateContent. No external SDK is required; the existing httpx dependency is used. Hosted Gemma uses the Google adapter, when the selected model supports the request format. Local Gemma is independent of Google API access.

## Request allowances

The launcher reads optional environment settings from the parent PowerShell process:

```powershell
$env:JES_CLOUD_DAILY_CALLS = '10'
$env:JES_CLOUD_MONTHLY_CALLS = '100'
$env:JES_CLOUD_MAX_OUTPUT = '1024'
```

Defaults are 20 calls/day, 200 calls/month, 2048 maximum requested output tokens per cloud call. The request allowance is reserved in SQLite before calling providers (including all council cloud requests). Failed, cancelled and reserved calls count conservatively. Boundaries use UTC. The ledger stores model identifiers, timestamps, request status and provider-reported token counts where available, not keys or prompts. The displayed totals are lifetime local counts. They are not exact financial charges, and do not account for calls made outside JES, cached/reasoning token rates, or provider-specific billing. Set budgets, alerts and usage limits in your actual provider accounts. No automatic retries or cloud fallback are enabled. Do not copy, restore or delete the ledger to bypass allowances.

## Manual testing

1. Verify the ordinary local model still works. Start hybrid mode with one provider first, and send a short non-sensitive prompt after confirming the cloud disclosure. Check model label, streamed response and usage ledger. Repeat for each provider as needed. Model access, actual charges, Windows behavior and response quality require real credentials/hardware and were not tested here.
2. Turn on Memory and select a cloud model; the UI and backend reject this combination. Cancel a cloud confirmation; no provider request is made. Test invalid model or key without exposing its value.
3. Restart in local-only mode and confirm cloud options are absent. Account mode refuses personal cloud credentials. Mobile companion and native chat remain local model clients.
4. Automated tests: `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`, then `.\.venv\Scripts\python.exe -m pytest -q`. Optional dependencies may be required for some prior-phase tests. The four cloud adapters are exercised with mock HTTP streaming responses, not real accounts.

## Implementation and limitations

Phase 21 adds fixed HTTPS provider adapters, streaming text chat, consent on each request, process-scoped credential setup, configured model selection, a standalone model council and persistent request/token counters. It does not implement encrypted stored keys or a web key-entry UI, automatic cloud model discovery/routing, automated cloud fallback, actual dollar caps, custom endpoints, cloud tool calls/web search, cloud image/document/memory transfer, or cloud-backed execution of the existing workflow agents. Provider-specific temperatures are left at their defaults. The cloud adapter is text-only. Local Phase 20 modalities and workflow functions remain separate. Account/enterprise cloud access, billing, live provider verification and interactive browser testing are outstanding. Do not expose this release candidate publicly without independent security review.
