# JES AI OS 2.1.0-rc.1 — Phase 21

See [HYBRID.md](HYBRID.md) for the new cloud providers, upgrade steps, data privacy, usage allowances and council. All Phase 20 local features remain.

## Quick Start - Run JES AI OS 2.1

JES AI OS is a local-first hybrid AI platform containing
all 21 development phases and 500 specialist AI roles.

You only need one installation to access all included phases.

### System Requirements

- Windows 10/11, Linux or macOS
- Python 3.11 or 3.12 recommended
- Git
- Ollama
- Sufficient RAM, disk space and optional GPU
- Internet connection for initial installation

### Step 1 - Download the project

```powershell
git clone https://github.com/navaneeth2805/JES-AI-OS.git
cd JES-AI-OS
```

### Step 2 - Install required dependencies

```powershell
.\install.cmd
```

Download the required software if not installed:

- Python: https://www.python.org/downloads/
- Git: https://git-scm.com/downloads
- Ollama: https://ollama.com/download

### Step 3 - Download local AI models

Start the Ollama application before downloading models.

```powershell
ollama pull qwen3:4b-instruct
ollama pull gemma3:4b
ollama pull nomic-embed-text
```

Optional Gemma 4 model, subject to hardware support:

```powershell
ollama pull gemma4:e2b
```

Verify installed models:

```powershell
ollama list
```

### Step 4 - Start JES AI OS

```powershell
.\start.cmd
```

Open the chatbot:

http://127.0.0.1:8765

Product website:

http://127.0.0.1:8765/product

Mobile web companion:

http://127.0.0.1:8765/static/companion/index.html

Keep the terminal running while using JES AI.

Press Ctrl+C to stop the server.

### Step 5 - Enable Hybrid AI Intelligence

Stop the existing JES server before starting hybrid mode.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-hybrid.ps1
```

The application will request API keys and exact model IDs
for the supported providers.

Press Enter to skip any provider.

| Provider | Model Family | API Console |
| --- | --- | --- |
| OpenAI | GPT / ChatGPT | https://platform.openai.com/api-keys |
| Anthropic | Claude | https://console.anthropic.com/ |
| Google | Gemini / hosted Gemma | https://aistudio.google.com/apikey |
| xAI | Grok | https://console.x.ai/ |
| Ollama | Local Models | No API key required |

Cloud APIs may involve additional charges.
Local Ollama models do not require paid API access.

Never commit API keys to GitHub.

Cloud requests require explicit approval.
Cloud document, attachment and memory retrieval are disabled.

### Step 6 - Install optional advanced features

#### Voice Intelligence

```powershell
.\setup-voice.cmd
```

#### Browser Automation

```powershell
.\setup-browser.cmd
```

#### Security and Backup Encryption

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-security.txt
```

#### MCP Agent Integration

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-mcp.txt
```

#### Multimedia Intelligence

Install FFmpeg and optionally eSpeak NG:

- https://ffmpeg.org/download.html
- https://github.com/espeak-ng/espeak-ng

Add the executables to your system PATH.

#### AI Model Training

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
.\.venv\Scripts\python.exe training_probe.py
```

Training requires compatible hardware and model weights.
Optional AI dependencies may require Python 3.11 or 3.12.

### Step 7 - Available Operating Modes

Use only one server mode at a time.

| Operating Mode | Startup Command |
| --- | --- |
| Personal AI | `.\start.cmd` |
| Hybrid AI | `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-hybrid.ps1` |
| Desktop Intelligence | `.\start-desktop.cmd` |
| Computer Automation | `.\start-computer.cmd` |
| Business Platform | `.\start-platform.cmd` |
| Enterprise Coordinator | `.\start-enterprise.cmd` |
| Native Desktop Client | `.\start-native.cmd` |
| Scheduled Task Worker | `.\start-worker.cmd` |
| Inference Worker | `.\start-inference-worker.cmd` |

Native desktop clients require a running server.

Enterprise workers require coordinator configuration
and a private authentication secret.

See PHASE19.md for secure first-administrator setup.

### Step 8 - Linux and macOS

Install Python, Git and Ollama, then run:

```bash
git clone https://github.com/navaneeth2805/JES-AI-OS.git
cd JES-AI-OS
bash install.sh
ollama pull qwen3:4b-instruct
bash start.sh
```

Open http://127.0.0.1:8765

### Step 9 - Run Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt -r requirements-security.txt

.\.venv\Scripts\python.exe -m pytest -q
```

### Step 10 - Troubleshooting

Check Ollama models:

```powershell
ollama list
```

Test local inference:

```powershell
ollama run qwen3:4b-instruct
```

Enter /bye to exit the Ollama chat.

Run system diagnostics:

```powershell
.\.venv\Scripts\python.exe doctor.py
```

Check server health from a second terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/health
```

### Daily Startup

After the first successful installation, simply open
the project directory and run:

```powershell
.\start.cmd
```

You do not need to reinstall dependencies or download
models every time.

### Security and Privacy

- Keep API keys private.
- Never upload personal databases or conversation history.
- Back up the data directory before upgrading.
- Review all computer automation actions before approval.
- Do not expose Ollama or unauthenticated JES servers publicly.

### Release Status

JES AI OS 2.1 is a release candidate containing the
initial implementations of all 21 phases.

The 500 specialist AI roles share configured AI models.

Live cloud inference, target-platform compatibility,
signed mobile builds and commercial production readiness
require further verification.

---

# JES AI OS 2.0.0-rc.1 — Phase 20

Start with [RELEASE.md](RELEASE.md) for setup, migration, API examples and release gates. This is a release candidate, not a public commercial launch. Historical instructions below are retained for feature-specific reference.

# JES AI OS v1.9 — Phase 19

Latest release: [Production engineering and security guide](PHASE19.md). The original setup and prior-phase documentation follow.

# JES AI OS v1.8 — Enterprise Infrastructure Preview

## Phase 18 — Enterprise Studio and persistent inference workers

The cumulative package preserves the Phase 17 interfaces and studios. The new queue is opt-in and separate from interactive chat, cognitive workflows and the existing scheduled project-check worker. It processes **explicitly approved text-only prompts** on trusted Ollama workers. There is no automatic routing of ordinary chats or arbitrary agent tools to remote machines.

### Windows: local coordinator and workers

1. Stop the old server and workers, back up the entire `data` directory and custom database paths, extract into a new directory and restore the backup there. Run `setup.cmd`.
2. Start Ollama and install an allowed model (e.g. `ollama pull qwen3:4b-instruct`). In PowerShell, generate a cryptographically random secret and start the coordinator:

```powershell
$env:JES_WORKER_TOKEN = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))")
.\start-enterprise.cmd
```

Keep the secret private; securely provision the same secret into the worker's environment. Do not commit it to Git or paste it into the browser. In a separate PowerShell terminal set `JES_WORKER_TOKEN` to the same value, then run `.\start-inference-worker.cmd`. The coordinator listens at `http://127.0.0.1:8765`; default worker Ollama is `http://127.0.0.1:11434`. Open JES, sign in and select Enterprise Studio. The first registered account is administrator if no previous account database exists. `JES_QUEUE=1` also works with personal mode, but never expose that mode to other machines.

3. Select an allowed model, enter a prompt, approve enqueue, and refresh to see job status and results. Worker availability depends on the workers being running and having the model installed. Default model allowlist is inherited from `JES_ALLOWED_MODELS`. Jobs are not part of conversation history. Every member of a shared workspace can access its queue, so use a private workspace for personal jobs.

### Architecture and limits

- One SQLite coordinator owns queue state. Atomic claim transactions prevent simultaneous lease assignment; each worker polls independently and claims the oldest eligible queued job for a model it advertises. This distributes *separate* inference jobs, not the computation of one model across GPUs. Multiple workers can run on one or more trusted machines. Each handles one job at a time.
- Workers authenticate with a shared secret (minimum 32 characters, use random 48-byte secret). No worker token is returned to the UI. A trusted worker can read prompts from any workspace that it claims; do not enroll untrusted workers. A separate HTTPS connection is required for a remote worker; use `JES_COORDINATOR=https://your-trusted-server` with a valid certificate and explicitly configure server trusted hosts, secure cookies, proxy forwarding and authentication. `JES_WORKER_OLLAMA_URL` is an administrator-set origin, not a user-supplied URL. The worker rejects nonlocal plain HTTP except named services in an explicitly trusted container network. Do not expose Ollama's unauthenticated HTTP API to the internet. No remote code execution, file access, tools or document/memory retrieval is dispatched.
- A lease lasts 180 seconds. A crashed worker's job is eligible for retry when an API request sweeps expired leases; after three claims it becomes failed. Results must include the valid, unexpired lease. Execution can be repeated following timeout/crash; this is at-least-once inference, not exactly-once computation. Model errors are terminal; submit a new job to retry. Workers have a 120-second inference deadline. Pause blocks new claims and new submissions for the workspace; it does not cancel an already running inference. Cancel queued jobs only. Delete terminal jobs to reclaim quota. The queue-specific pause is independent of earlier OS-tool pause settings.
- Up to 30 retained jobs per workspace, 500 total per coordinator; 12,000 prompt characters and 16,000 answer characters per job. Usage allowance and session/workspace isolation are inherited for user APIs. Dashboard reports current state counts, attempt counts and worker-measured duration, not live GPU telemetry or worker heartbeats. No priority scheduling, live streaming or service autoscaling.
- User APIs: `/api/enterprise/status`, `/api/enterprise/jobs` (GET/POST), `/api/enterprise/jobs/{id}/cancel` (POST), `/api/enterprise/jobs/{id}` (DELETE), `/api/enterprise/pause` (POST). Account mode requires authenticated session and the matching `X-JES-Workspace` header. Existing API keys remain chat-only. Internal worker APIs: `/internal/queue/claim` and `/internal/queue/jobs/{id}/finish` (POST with service bearer token). These are not public developer endpoints.

### Optional Docker deployment

Set `JES_WORKER_TOKEN` in the shell environment (or a private untracked `.env`) and use:

```powershell
docker compose -f compose.yaml -f compose.enterprise.yaml up --build --scale inference-worker=2
```

The overlay starts one coordinator and two workers and uses the existing persistent coordinator volume. Host Ollama must be reachable from the containers, with network/firewall settings appropriate to the host. The worker network is explicitly trusted; internal HTTP is not encrypted. For workers on other machines, deploy authenticated HTTPS with trusted TLS termination and do not expose this preview directly to the public internet. Docker and remote deployment have not been exercised here. SQLite remains the storage engine: no PostgreSQL migration, Redis broker, Kubernetes, multi-coordinator HA or production load balancer is included.

### Backup and recovery

Default queue file is `data/platform/queue.sqlite3` (or `JES_PLATFORM_DATA` root; override with `JES_QUEUE_DB`). Queue data is **not** in the existing per-workspace database backup. Stop the coordinator and all workers before copying or restoring; save the accounts database and workspace files consistently with the queue. Example:

```powershell
.\.venv\Scripts\python.exe queue_backup.py data/platform/queue.sqlite3 queue-backup.sqlite3
```

The utility copies an existing queue database to a new file and checks integrity; it refuses to overwrite. To restore, stop all processes, move aside the old database and its sidecar files, and copy a trusted backup into the original path with the same utility. Keep the matching accounts/workspace snapshot; otherwise job ownership may not match. Rotate worker credentials and ensure stale workers cannot access restored jobs. Old running leases become eligible after expiry. Backups include prompts and answers; encrypt and protect them separately. SQLite is not encrypted at rest.

### Verification

Install `requirements-dev.txt`, run `python -m pytest -q`, then `node tests/test_games.cjs` and `node tests/test_companion_cache.cjs`. The Phase 18 tests cover opt-in behavior, approval/model allowlists, worker authentication, one-time leases, concurrent claims, stale results, retry cap, pause/cancel, workspace isolation, backup and actual ASGI coordinator integration with simulated Ollama. Real distributed model inference, Docker, TLS, Windows and interactive browser behavior are unverified. This release is an infrastructure foundation, not a production-ready commercial service.

---

# JES AI v1.6 — Computer Intelligence Preview


## Phase 16 — Computer Studio (local preview)

Phase 16 retains the earlier studios and adds opt-in, approval-controlled computer action sequences. Start in a trusted local environment only; never expose the single-user server to other computers or the public internet. The feature is disabled by default and in account mode.

### Windows setup

1. Stop the previous release, back up its `data` directory, then copy it to the newly extracted `JES-AI` directory if you want to keep existing data.
2. Run `setup.cmd`. For the optional browser automation, run `setup-browser.cmd` to install Playwright and its Chromium browser. Internet access is required for installation.
3. Run `start-computer.cmd`, then visit `http://127.0.0.1:8765` and choose **Computer Studio**. The launcher also enables earlier opt-in Windows desktop tools. Use `start.cmd` if you do not need computer tools.
4. Load an example, edit the JSON sequence, prepare it and review the exact operations. Approve it separately within two minutes. A workflow template is inert until prepared and approved again.

### Supported operations

- `file_write` (`name`, `text`): create a virtual text file; no overwrites. `file_read` (`name`), `file_copy` and `file_rename` (`name`, `destination`), `file_delete` (`name`), `file_list`: manage only the virtual SQLite workspace. File names are flat ASCII names (no paths or reserved Windows names). Import text through the file picker; use Download last file read to export it. Source files are never executed. The virtual workspace holds up to 40 files, 32,000 characters each. Deleting a file does not remove copies in saved workflow templates, backups or previously downloaded files; SQLite is not encrypted or securely erased.
- `python_version`: launch the running Python interpreter with fixed isolated version arguments only. `project_validate` (`project_id`): reuse the earlier static Python/JSON validator on current saved project files. No arbitrary shell, project runtime, package installation or generated source execution.
- `browser_demo` (`text`): open an ephemeral headless Chromium context, type into the built-in practice form and click Preview. This is a real automation adapter, not a connection to your everyday browser. All browser network requests are blocked. `browser_docs` (`site`: `python` or `ollama`): retrieve a fixed public documentation page through a bounded HTTP GET (no redirects or credentials) and display escaped text in the isolated browser. No arbitrary URL, login, web form submission, purchases or browser profile access. Browser sandbox is required; do not disable it to work around a launch failure.
- Up to four steps and one browser step per sequence, 30 saved templates, 10 pending reviews, two-minute approval expiry. Steps run sequentially; a failed step stops later steps but earlier completed file changes persist. Shared pause cancels pending reviews and blocks new operations; it is not a kill switch for operations already running. The existing audit log contains action IDs and status rather than file contents. Review snapshots are cleared on completion/cancellation and when expired reviews are swept at the next preparation. Do not put secrets in saved templates.
- Earlier Autonomous Studio Windows app launches, screen snapshots, voice shortcuts and recurring static checks remain available. Voice does not drive arbitrary clicks or typing; the new browser runner only operates the fixed practice page and documentation snapshots.

### Verification

Run `python -m pytest -q` after installing `requirements-dev.txt`, and `node tests/test_games.cjs` for the bundled game checks. Phase 16 adds 20 tests covering real fixed Python subprocess execution, virtual files, reusable sequences, path rejection, one-time approvals, pause, expiry, browser adapter simulation and account-mode restrictions. Playwright's Chromium binary was unavailable in the release environment; real browser execution, live documentation retrieval, Windows execution and interactive JES UI remain unverified. Actual local model inference is still unverified. This is a constrained prototype, not an unrestricted computer-control agent or production-ready SaaS.

## Phase 15 — Creative Studio

This incremental upgrade retains Phase 1–14. Stop JES and the worker, back up the old `data` directory (including custom database/platform locations), extract into a new folder, and copy the backup into the new location. New creative tables are created automatically. In Windows PowerShell, run `.\setup.cmd`, then `.\start.cmd`. Open http://127.0.0.1:8765 and choose **Creative studio**. No new mandatory Python dependencies are required.

### Optional local tools

- Install FFmpeg and FFprobe from the official project (https://ffmpeg.org/download.html); put their executables on PATH, restart PowerShell and verify `ffmpeg -version` and `ffprobe -version`. The build must include libx264 and AAC encoders. These support MP4 import, first-frame extraction and image montage rendering. The app does not download binaries or accept user-defined FFmpeg flags.
- Install eSpeak NG (https://github.com/espeak-ng/espeak-ng) or eSpeak and place its executable on PATH. Check the installed voices with `espeak-ng --voices`. English, Malayalam and Hindi are offered, but available voices vary by installation. The narration is synthetic, not voice cloning. English was exercised locally; Malayalam/Hindi synthesis quality and Windows installation are not verified.
- For automatic subtitles, use the earlier `setup-voice.cmd` to install faster-whisper and its multilingual local model. Whisper must be installed separately; a WAV transcription simulation is covered by tests.
- For storyboard generation, choose an installed local chat model in the main chat model selector. No paid API is required. Ollama response formatting and quality vary by model.

### Workflow: a 30-second Malayalam Reel

1. Enter a creative brief, choose Malayalam, 9:16, four scenes and 30 seconds. Review and approve generation. JES requests a structured local text-model response containing visual descriptions, narration, image prompts and video prompts. It assigns equal-duration scene intervals, not word-level speech alignment. Download the storyboard JSON for use with your own media generator. The model does not actually generate images or clips.
2. Import up to six authorized images, individually, and optionally a 16-bit PCM WAV soundtrack. Reframe images to 9:16, 16:9 or 1:1. Imported image metadata is removed during JPEG normalization. The crop is centered and may discard edge content.
3. Select images in their displayed order, set seconds per image (1–8), optionally select a soundtrack, and render. FFmpeg produces an H.264 MP4 at 24 fps (540×960 portrait, 960×540 landscape, 720×720 square). Soundtrack audio is padded or trimmed to video length. The montage is a sequence of still images, not generative video, clip stitching or animated transitions. Six images allow up to 48 seconds. Import short MP4 clips and extract their first frame for use with the earlier vision chat; no automatic full-video interpretation.
4. Optionally synthesize a WAV narration using eSpeak, trim it, and add it as a soundtrack. Create an SRT file from ordered, non-overlapping millisecond cues, or request timed Whisper subtitles from an imported WAV. Subtitle timings need review. SRT files are separate downloads, not burned into the rendered video. No automatic translation, lip sync, speaker cloning or music generation.
5. Download assets and delete unneeded copies from the library. Assets are retained in the active workspace SQLite database; backups include them. Storage is not encrypted at rest. Maximum 4 MiB per upload, 12 MiB per generated asset, 50 assets and 64 MiB total per workspace, and 30 storyboards. MP4 imports are limited to 60 seconds and at most 4K pixel area; audio imports are 16-bit PCM WAV, mono/stereo, 8–48 kHz, at most 60 seconds. Only use trusted local media and keep native tools patched.

All native media execution (MP4 import/probe, montage, frame extraction, eSpeak and creative transcription) is restricted to personal mode, requires explicit approval, and uses bounded local operations. Shared accounts can save storyboards, import images and WAVs, crop images, trim WAVs and export manual SRT files. Files are delivered as attachments, not rendered as untrusted HTML. The global pause blocks new media work and prevents saving results after pause; already-started native processes are bounded by timeout, not forcibly interrupted by pause. This is a local preview, not a public media service. No arbitrary shell, network media URL, cloud generator or general video editor is included.

### Tests

Install `requirements-dev.txt` and run `python -m pytest -q`. Phase 15 adds 15 cases, including real FFmpeg montage/snapshot and English eSpeak narration when tools are installed, plus approval, quotas, subtitle timing, WAV trimming, storyboard simulation and cross-workspace isolation. Actual Whisper inference, live Ollama, Windows execution and interactive browser behavior are not verified. Native-tool tests skip when binaries are absent. Run `node tests/test_games.cjs` for the earlier bundled game checks.

## Phase 14 — Training Lab

Open **Training Lab** from the sidebar after running `setup.cmd` and `start.cmd`. This release keeps all Phase 13 features and its 500 specialist roles. No new required server dependencies.

- Audit the existing Model Studio dataset (maximum 500 examples), including split/language counts, normalized duplicate prompts, short examples and repeated answers across splits. The warnings are heuristic, not a semantic leakage detector or factual review. The dataset fingerprint is SHA-256 over the ordered normalized record representation used by the audit; it is not the hash of an exported training bundle.
- Paste a reviewed JSON array from `examples/bilingual-curation.json` to try the import. Imports are atomic and reject duplicate normalized prompts, including duplicates across training and evaluation. Selected enabled Reasoning Studio corrections may be explicitly copied into the training split. No synthetic examples are silently generated or trained on.
- Use Model Studio to export a `jes-training-v1` bundle with an explicit method, device, rank, epochs, learning rate and token limit. Preserve a separate held-out split; avoid repeatedly tuning to the evaluation questions. Four bundled bilingual examples are illustrative only, not a sufficient training corpus.
- Compare 1–3 installed local models against 1–10 held-out examples. Results report normalized exact matches, whitespace-token F1 and request time; failed cases are marked separately. Reference answers are not sent to the models. These scores cannot establish general intelligence or factual correctness.
- Inspect server CPU/RAM in single-user mode. Shared accounts cannot read host hardware. The optional CLI probe checks actual installed PyTorch/CUDA support and total device VRAM. It cannot guarantee that a model fits.
- Import the completed `training-report.json` under a unique name such as `jes-mentor:v1`. Inspect the training-step loss plot, pre/post evaluation losses and bundle fingerprint. Reports are user-provided metadata, not validated model weights. Up to 30 report versions and 20 benchmark records per workspace.

### Windows: actual local adapter training (optional)

Install a suitable PyTorch build for your hardware before training. Download compatible Hugging Face-format safetensors weights and tokenizer into a local directory yourself (respect model license). Ollama weights alone are not a Hugging Face training directory. CPU LoRA is slow and requires enough RAM; CUDA QLoRA requires compatible PyTorch, bitsandbytes, GPU and drivers. No training dependencies are included in the ZIP.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
.\.venv\Scripts\python.exe training_probe.py
```

For CUDA QLoRA also install `requirements-qlora.txt`, then set method QLoRA and device CUDA in Model Studio before exporting the bundle. Save the exported bundle in the working directory, then validate it. Replace the example base directory with your real local path:

```powershell
.\.venv\Scripts\python.exe train_model.py --bundle jes-training.json --base "C:\Models\local-base" --output "adapters\jes-mentor-v1" --validate-only
.\.venv\Scripts\python.exe train_model.py --bundle jes-training.json --base "C:\Models\local-base" --output "adapters\jes-mentor-v1" --confirm
```

The terminal prints loss per step; Phase 14 adds pre-training and post-training held-out loss and the SHA-256 of the input bundle to the final report. The output directory must be new. The script uses local-only model loading, safetensors and disabled remote model code. A completed run writes adapter weights, tokenizer and a training report; import the report from that directory into Training Lab. Training is not started by the browser. Training graphs are post-run, not live. GPU/CPU training has not been executed in the release environment. Do not interpret decreasing loss as proof of quality.

For version rollback, retain the earlier adapter directory and/or select an earlier installed Ollama tag in Model Studio. There is no automatic adapter merge, conversion, deployment, rollback of weights or knowledge distillation pipeline. The existing Ollama profile quantization option is unchanged and requires model/backend support. Do not import untrusted model files or training data. Keep backups of `data` before upgrades; its database migration adds tables only. Private training data is not encrypted at rest.

## Phase 13 — Infinity Studio

**Upgrade from Phase 12:** Stop JES and the optional worker. Back up the complete `data/` directory (including account workspaces), and any custom locations configured by `JES_DB` or `JES_PLATFORM_DATA`. Extract this cumulative ZIP into a fresh directory and copy the backup to equivalent locations. Run `setup.cmd` then `start.cmd` for personal mode, `start-desktop.cmd` for opt-in Windows operations, or `start-platform.cmd` for shared accounts. Open http://127.0.0.1:8765 and select **Infinity studio**. New tables initialize automatically; do not run two versions against one database. No additional mandatory Python packages or paid API keys. Model functions still require running Ollama and eligible local models.

### New features
- **500 built-in specialist roles:** 200 additional prompt roles in 20 domain groups, using existing model weights. Agent IDs are unique; a few earlier display names overlap. Automatic sequential planning now includes the 20 original roles and 30 relevance-ranked additional roles to avoid exceeding local context limits. All 500 remain available for manual selection. Existing tests that assert catalog size and version now expect 500 and 1.3.
- **Playable browser templates:** Download Star Collector or Maze Runner as standalone ZIPs. Extract and open `index.html`; arrow keys and touch-friendly buttons, restart, movement count and winning state. Bundled original JavaScript runs locally without AI, server or network. No generated HTML is served as executable content by JES. These are simple 2D grid games, not a 3D engine.
- **Virtual robotics:** Edit a 2–20 cell-wide/high grid with start, goal and obstacle coordinates. Breadth-first search returns a shortest four-direction path or reports unreachable, along with clear-cell counts in four directions from each route position. The UI displays a route map. No hardware, device networking or physical motion.
- **Reviewed repair:** Select a saved project and exact relative file path, provide a repair instruction, and explicitly approve sending that file to the selected local model. The result must contain exactly the same path and a valid bounded file manifest. JES returns the replacement, unified diff and before/after static syntax checks for Python/JSON. It does not save or execute the draft. Manually copy reviewed changes into Advanced Studio. No automatic build, shell execution, runtime tests or sandboxed execution of arbitrary code. Treat all generated source as untrusted.
- **Model comparison:** Select one to three distinct eligible local models and explicitly approve running the same prompt sequentially. Saves answers, errors, output character counts and end-to-end wall-clock request times (including model availability check) in up to 30 workspace-local records. Delete records from Infinity Studio. This is not an accuracy benchmark, GPU/RAM profiler or a token-throughput measurement. The existing pause prevents new calls and stops later comparison requests; it cannot cancel a call already running. Existing model allowlists and quotas apply.
- **Scoped hybrid retrieval:** Explicitly select 1–30 documents. Optional semantic retrieval uses the existing Nomic index and combines cosine similarity with lexical scoring, returns up to eight passages and falls back to keywords when embeddings are unavailable. Unknown or out-of-workspace document IDs are rejected. This reuses the established retrieval engine rather than adding a new vector store. Source excerpts are not fact-checked.
- **Desktop launcher:** Optional `start-launcher.cmd` opens a small Tkinter desktop window that starts/stops its own local server process and opens the existing browser UI. Python must include Tkinter. This is a launcher, not a native chatbot renderer. Close the old JES server first. It does not manage Ollama or other server processes. The existing desktop, worker and account modes are unchanged.
- **Automation and innovation:** Existing Cognitive/Genesis dependency workflows, reusable Universal templates, scheduled static checks, explicit approval and audit controls remain available. No new unrestricted automation or generated-code runtime was added.

### Local validation
Install dev dependencies with `python -m pip install -r requirements-dev.txt`, then run `python -m pytest -q`. With Node.js available, run `node tests/test_games.cjs` for deterministic game-logic tests. Python and JavaScript syntax, unique HTML IDs and ZIP integrity are checked during packaging. 171 pytest cases passed (153 regression cases and 18 new cases). Both game-logic tests passed, including finding a winning route. Chromium refused local navigation with ERR_BLOCKED_BY_ADMINISTRATOR; interactive browser behavior is unverified. Real local model inference, physical hardware, Windows/Tk GUI and public deployment need independent testing. This remains a local preview rather than a production-certified commercial platform.

---

# Previous release notes — Phase 12

## Phase 12 — Genesis Innovation Studio

**Upgrade from Phase 11:** Stop JES and its optional worker. Back up the entire `data/` directory and any custom `JES_DB` or `JES_PLATFORM_DATA` locations. Extract this cumulative ZIP into a fresh directory and copy the backup into equivalent locations. Run `setup.cmd`, then `start.cmd` for personal use, `start-platform.cmd` for account mode or `start-desktop.cmd` for opt-in Windows tools. Visit http://127.0.0.1:8765 and choose **Genesis studio**. New tables initialize automatically. No new dependencies or paid API keys. Use an installed local Ollama model selected in the chat header; install and start Ollama separately if necessary.

- **300 built-in roles:** Adds 100 specialist prompt roles in software, games, robotics, IoT, research, startups, knowledge, performance, creative development and security. These share installed model weights; they are not independently trained agents. Previous catalog-count tests now expect 300; other prior tests are unchanged.
- **Five innovation templates:** Software, game, robotics/IoT simulation, science planning and startup. Load a domain, customize steps, roles, dependencies and branch conditions using the editable card designer. Save a pending workflow and open Cognitive Studio to approve up to two ready steps at a time. Existing DAG validation rejects cycles and invalid dependencies. Each workflow has at most eight steps. No model calls occur when saving. The API also offers `POST /api/genesis/plan` to instantiate a domain preset directly.
- **Multi-file draft:** Select a domain, enter a goal and approve a local model call. The model must return a strict JSON file manifest with 1–12 files; its response is bounded by the existing model-call limits. Reject malformed manifests, path traversal, Windows reserved names, case-insensitive collisions and file/directory conflicts. Python/JSON static checks are reported; other formats are not validated. Review and edit the manifest, then separately approve import into existing project storage (up to 20 projects per workspace). Export from Advanced Studio. Invalid source syntax may still be saved as a draft after review. No runtime execution, automatic repair, deployment, physical hardware control, live experiments or external business actions. Model-generated code and advice are untrusted. Game, robotics and science workflows offer planning and draft generation, not a game engine, robot controller or laboratory.
- **Knowledge explorer:** Explicitly select curated memory and/or document sources. Returns up to three matching enabled memory entries and five local document passages with location references. Keyword retrieval only; no external or model calls. No automatic learning.
- **Performance probes:** Approve one local model request, save its prompt, answer, wall-clock time (including availability check) and output character count. Up to 50 records per workspace; delete from Genesis Studio. This is not a token-speed benchmark, GPU/RAM profiler or model-quality evaluation. Pause blocks new draft and probe calls; it does not cancel calls already running. Approval events appear in existing audit log. Account-mode model allowlists, authentication, usage quotas and workspace isolation apply.
- **Testing:** 153 pytest cases pass (137 prior cases, with catalog/version expectations updated, plus 16 new cases). Tests simulate Ollama, check safe manifests, approval, workspace isolation, knowledge opt-in, model errors and template dependencies. Python compilation and JavaScript syntax checks pass. Actual Ollama inference, browser interaction, Windows operations, game execution, physical robotics, GPU measurements and deployment are not verified. This is a local preview, not production-certified SaaS. Review and independently test before deployment or running generated code. Run `python -m pytest -q` after installing `requirements-dev.txt` to reproduce. The documentation below describes earlier releases; current role count is 300.

---



## Phase 11 — Cognitive Studio

**Upgrade from Phase 10:** Stop JES and any worker. Back up the entire `data/` directory and any alternate locations set by `JES_DB` / `JES_PLATFORM_DATA`. Extract to a fresh directory, copy the backup to the equivalent location, then run `setup.cmd` and `start.cmd` (or `start-platform.cmd` for shared workspaces, `start-desktop.cmd` for opt-in Windows actions). Visit http://127.0.0.1:8765 and choose **Cognitive studio**. New tables are created automatically; do not run two versions against the same database. No new dependencies or paid API keys; model-powered operations require a running local Ollama with an eligible installed model.

### Cognitive workflow
- 200 specialist prompt roles (100 earlier and 100 additional), not 200 separately trained models. Legacy catalog and sequential workflows remain usable; the two legacy catalog-count assertions now expect 200.
- Create up to 50 graph workflows per workspace, each with 1–8 steps. Load an engineering, business, research or custom-role example or edit the JSON. Each step has an ID, agent, instruction, dependencies and condition. Cycles, duplicate IDs, unknown dependencies and unknown fields are rejected. `agent: "custom"` with `custom_role` creates an inline text-only specialist for that task; it grants no permissions.
- `success` requires all dependencies to complete, `failure` requires at least one dependency to fail, and `always` runs after all dependencies reach a terminal status (complete, failed or skipped). Nonmatching branches skip. A root failure branch is invalid. Only ready steps can be selected. Explicitly approve one or two independent ready steps per batch. The server issues at most two concurrent model calls in this studio; Ollama may serialize inference depending on hardware. No unattended continuation, shell, host file access or tool execution. Dependencies pass bounded output excerpts to downstream steps. Use the recovery button to mark interrupted `running` steps failed after a server restart; no automatic retries. Use one server process; recovery is not a distributed job scheduler.
- Optional `use_memory` and `use_documents` booleans authorize each step to retrieve matching local context from this workspace. Off by default. Review flags before executing. Model prompts, text outputs and references are untrusted, never executable. The existing workspace pause blocks new cognitive executions and evaluations; it does not cancel model calls already in flight. The audit log records approvals and completion status. Existing account authentication and model allowlists apply. Shared members can see shared workspace data. Chat-only API keys cannot access this studio.

### Memory, evaluation and domain workflows
- Save, disable, re-enable or delete up to 200 curated entries classified as short-term, long-term, episodic or semantic. These are labels, not automatic retention or embedding policies. Search returns up to three matching enabled entries by Unicode keyword score. No automatic memory harvesting or weight modification. Existing memory, RAG and feedback controls remain separate; curated memory is only included in cognitive steps that opt in.
- Evidence checker reports missing and unknown citation IDs against supplied excerpts; it does not determine entailment, truth or source authenticity. Use the existing Universal Workspace for Wikipedia/Crossref retrieval and manually compare sources. Research presets can review imported document text only with explicit step approval.
- Engineering and business presets create reviewable text plans and code drafts. For saved files, use existing Advanced Studio import/edit/export and static Python/JSON validation. No runtime execution, automatic repair, payment or external business action. Review generated code before running elsewhere.
- Skill assessment compares user-entered answers to supplied references with normalized exact match, stores the most recent 100 scores and suggests either review or a harder question. It is not a validated adaptive curriculum. Model evaluation sends a held-out question only (not the reference answer or memory) to the selected local model; stores up to 50 results, supports deletion and does not automatically fine-tune. Valid paraphrases may score incorrectly. Keep evaluation examples separate from training data.
- Model recommendation uses installed/allowed names, an approximate 4-bit size heuristic of 0.75 GiB per billion parameters plus 2 GiB and a task-name preference. Available memory is manually entered; this is not hardware detection or a measured model quality ranking. Unknown model sizes are flagged. Actual memory needs vary with quantization, context and runtime.

### Validation and current limitations
137 pytest cases pass (118 earlier, including the intentional catalog changes, plus 19 Phase 11 cases). Tests use simulated model calls. Actual model inference, Windows execution, interactive browser UI, real model quality improvements, GPU fine-tuning, Docker and public deployment are not verified. The project remains a local preview, not superintelligence or production-certified enterprise software. No public internet exposure without further independent hardening and review. Run `python -m pytest -q` after installing `requirements-dev.txt` to reproduce. Earlier documentation below is historical; current built-in catalog size is 200.

---

## Phase 10 — Universal Workspace

**Upgrade:** Stop your old JES server and optional worker. Back up `data/`, including account data, and any custom paths set by `JES_DB` or `JES_PLATFORM_DATA`. Extract this cumulative release into a new folder, copy the backup into the equivalent location, run `setup.cmd` and start `start.cmd`, `start-desktop.cmd` (optional Windows desktop tools), or `start-platform.cmd` (account mode). Visit http://127.0.0.1:8765 and choose **Universal workspace**. New tables are initialized automatically. No new Python dependencies or paid API keys are required. Keep Ollama running for AI-powered tasks.

### Features and usage

- **100 built-in text-only roles:** 20 original plus 80 specialist prompts in engineering, AI, business, education, creative, research, quality and industry. These are not separately trained models. Select them in Agent Studio or the Universal Workspace workflow builder. The prior role-count test was intentionally updated from 20 to 100.
- **Reusable workflows:** Save up to 50 agent-only templates of 1–8 steps. Select the chat header model, enter a new goal and instantiate a template. The run is created pending; open Agent Studio to approve each step. No model or tool executes automatically during instantiation.
- **Agent configuration exchange:** Export a custom role as versioned JSON with name and instructions, or explicitly approve an import. Unknown fields including tools are rejected. Inspect instructions before import or distribution. This is a manual exchange foundation, not a public marketplace or credential store.
- **Research:** Explicitly approve sending your query to Wikipedia and Crossref. Providers run concurrently with bounded responses and timeouts; results show individual provider failures. Wikipedia returns extracts and Crossref returns citation metadata and DOI links only, not article content or verified claims. Compare sources manually. Do not enter private data. Internet is required for this feature; other local operations remain offline-capable after dependencies and models are installed. References: https://www.mediawiki.org/wiki/API:Search and https://www.crossref.org/documentation/retrieve-metadata/rest-api/.
- **Software project manifest:** Import a JSON array of up to 30 files with `path` and `content`, explicitly approve saving the new project, then review static Python/JSON parser results. Duplicate, case-conflicting, traversal and file/directory-conflicting paths are rejected. Edit and export through existing Advanced Studio. No code execution or runtime testing. Inspect generated code before running it yourself.
- **Business calculator:** Enter units sold, unit price, unit variable cost and fixed costs using one currency and two decimal places. Calculates revenue, profit, margin and break-even volume. Returns no break-even volume when unit contribution is nonpositive. This is a simple scenario, not accounting or financial advice.
- **Learning plans:** Store up to 30 manually authored plans with up to 30 objectives each; check off tasks and view completion counts. Use the mentor role to draft learning goals and paste selected objectives into a plan. No automatic adaptive curriculum or background learning.
- **Unified workspace:** Workspace-local counters and shortcuts to the original studios. Existing authentication, workspace data isolation, model allowlists, per-step approval and chat-only API key scopes apply; no new host access is granted.

### Validation and limitations

118 pytest cases pass (105 prior, with the intentional catalog assertion change, plus 13 new). Python compilation, all JavaScript syntax checks, HTML ID/label checks and ZIP integrity checks pass. Tests simulate AI and research providers; live Crossref/Wikipedia, live inference, interactive browser use, actual Windows execution, Docker deployment and real model training were not verified in this release. No public marketplace, autonomous runtime testing, independent security audit or production SaaS certification. Keep the local preview private; do not expose it directly to the public internet. All previous phase notes below are historical; current built-in catalog size is 100.

---

## Phase 7 — Advanced Studio

This cumulative release extends the original Phase 6 code. Stop the previous JES server, back up the entire `data/` directory (including account-mode platform data), extract this release into a fresh folder and copy the backup into the new folder. If you set `JES_DB` or `JES_PLATFORM_DATA` previously, retain those settings. New tables are initialized automatically. Never run both versions against the same database concurrently.

On Windows, run `setup.cmd` then `start.cmd` (single-user) or `start-platform.cmd` (accounts). Open http://127.0.0.1:8765 and select **Advanced studio**. No extra Python dependencies are required for Phase 7. A separately installed local Ollama model is required for model-powered tasks.

- **Agent factory:** create up to 50 custom text-only agents per workspace. Choose 1–4 and explicitly approve a sequential run with the current installed model. Each receives the goal and bounded excerpts of previous outputs. The most recent 30 completed/failed run records are retained. No tool execution or background running is implemented in this custom-agent flow. The earlier 20-role approval-per-step workflow studio remains available.
- **Coding studio:** create up to 20 projects, each containing up to 30 UTF-8 text files (30,000 characters each). Draft individual files using the selected model, edit and explicitly save them, run static Python/JSON syntax checks, and export saved files as a ZIP. Projects are stored in the workspace database, not arbitrary host paths. A passing parser does not mean the program is safe or functional. Inspect all generated code before extracting into a new directory or running it yourself. No automatic execution, package installation, filesystem browsing, build/test runner or deployment.
- **Public research:** explicitly approve a search query to the fixed English, Malayalam or Hindi Wikipedia Action API. Returns up to five article extracts and direct article links, not an AI-generated deep research report. No memory, files or chat history are sent automatically. Do not enter sensitive information. Requires internet access, may be rate limited, and is not independent verification. Wikipedia extracts are attributed by article link; text is generally CC BY-SA, see each article for attribution/history and license. See https://www.mediawiki.org/wiki/API:Search and https://www.mediawiki.org/wiki/Extension:TextExtracts.
- **Model routing:** select a task category to recommend and select an installed eligible model. Coding/reasoning/general choices use name heuristics; vision uses reported Ollama capabilities (first 16 eligible models). This is not automatic per-message routing or benchmarking. Shared-workspace model allowlists still apply.
- **Reminders:** create up to 100 due dates in device time, converted to UTC. Mark complete or delete. The sidebar due badge refreshes every minute while the web app is open, and the studio shows due items. No background scheduler, push notifications or external actions.

Phase 7 keeps all existing account restrictions. Team members of a shared workspace can access shared workspace content. Chat-only API keys cannot access Advanced Studio routes. The platform remains a local preview, not ready for public exposure. Future work includes continuous vision, native mobile/desktop apps, full computer control, multi-provider verified research, autonomous project testing, true background scheduling and a feedback learning pipeline.

**Validation:** 81 pytest cases pass (63 inherited + 18 new). Python bytecode compilation and all JavaScript syntax checks pass. Research and Ollama calls in the new tests use mocked responses; no live inference or live Wikipedia integration was verified. Chromium navigation was blocked by the environment administrator (`ERR_BLOCKED_BY_ADMINISTRATOR`), so interactive UI, Windows and Docker remain unverified. Run `python -m pytest -q` from the project directory after installing `requirements.txt` and `requirements-dev.txt`.

---

Phase 6 extends the Phase 5 project. All earlier setup and feature notes remain applicable; see the final Phase 5 section for model workflows. Local single-user chatbot with streaming Ollama responses, persistent chats, explicit personal memory, document search and retrieval-augmented generation (RAG). No paid API is required.

## Windows quick start

Install Python 3.11 or 3.12 and Ollama from https://ollama.com/download. Extract this ZIP. Open PowerShell in the JES-AI directory:

```powershell
ollama pull qwen3:4b-instruct
.\setup.cmd
.\start.cmd
```

Keep Ollama running. Open http://127.0.0.1:8765 and select the model in the header. If memory is limited, try `ollama pull qwen3:1.7b`. Download sizes and model speed depend on your hardware. The setup script installs dependencies; initial installation needs internet. After packages and models are downloaded, inference and document retrieval are local. Do not expose this server publicly.

### Upgrade from Phase 1 without losing chats

Stop the old server. Back up the entire old JES-AI directory (especially `data/jes.sqlite3`, including any SQLite sidecar files). Extract Phase 2 to a new directory. Copy the old `data` directory into the new JES-AI directory, or set the `JES_DB` environment variable to your existing database path. Do not overwrite your backup. Run `setup.cmd` again to install the new dependencies, then `start.cmd`. New tables are created automatically; existing chat and message tables are preserved. Browser preferences remain in the same local browser origin. Do not run both versions against the same database concurrently.

### macOS/Linux

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8765
```

Run Ollama separately. Platform instructions are provided but not tested on actual Windows/macOS hardware here.

## Personal memory

Open **Personal memory** in the sidebar. Add, edit or delete facts you explicitly want the assistant to use. For example: `Explain technical concepts in Malayalam using simple examples.` Enable **Memory** in the composer before sending a message. Up to the 12 newest saved entries are included; 100 entries can be stored, each up to 500 characters. Nothing is automatically memorized. Memory is off by default and the toggle resets on page reload.

## Knowledge library

1. Open **Knowledge library** in the sidebar.
2. Import a PDF (text-based), DOCX, UTF-8 TXT, Markdown, CSV or JSON file.
3. Search passages directly, or close the dialog and enable **Knowledge** before asking a question. Select particular documents in the library to restrict the retrieval scope; no selection means all documents.
4. Retrieved excerpts appear below an answer with source labels, filenames and locations. PDF locations include page numbers. Expand the excerpts to verify the model's claims yourself. References are retrieved evidence, not verified factual citations. The model may ignore citation instructions or hallucinate.

### Optional semantic search

```powershell
ollama pull nomic-embed-text
```

Click **Build semantic index** for a document in the library; indexing stores local vectors in SQLite. Enable **Semantic** in the composer and enable **Knowledge** for chat retrieval. Direct library search also honors the Semantic toggle. The optional hybrid ranker combines token overlap and cosine similarity. Unindexed documents use keyword matching. If embedding fails, search falls back to keywords. Embedding model quality varies by language; Malayalam keyword matching is supported but semantic quality is not benchmarked. Keyword search does not require the embedding model.

## Limits and privacy

- Imports: 5 MiB/file, 100 PDF pages, 150,000 extracted characters, 150 chunks per document, 100 documents/1,200 chunks per library. Up to 30 documents may be selected. No OCR, scanned PDF extraction, XLSX, video, or web retrieval in this phase. Extracted DOCX text and tables are supported; complex layout fidelity is not guaranteed.
- Data stored in SQLite locally, unencrypted at rest. Original uploads are not retained, only extracted text and metadata (and optional embeddings). Protect the device and back up the database. Deleting documents or memories does not remove excerpts or generated text already saved in older conversations; delete those chats if necessary. SQLite deletion is not guaranteed forensic erasure.
- Reference context is marked untrusted; model prompt injection is still possible. No agent or tool execution exists in this phase. Import trusted files only. PDF and DOCX parsing is bounded by basic checks but not sandboxed; malicious files may still consume resources.
- Single-user loopback server, not an authenticated public service. Do not bind to 0.0.0.0 or publish through tunnels without redesigning authentication and isolation. Model inference uses a local Ollama endpoint; configure Ollama for local-only operation and choose local models. External cloud inference is not supported by JES.
- RAG uses the current user query, up to five passages, and the model context window; long conversations or prompts may truncate context or fail. Source labels are per response. No automatic model fine-tuning.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

16 automated tests passed in the build environment: seven Phase 1 regressions plus nine Phase 2 tests (memory CRUD/opt-in, scoped search, PDF/DOCX, invalid files, RAG persistence, hybrid fallback, embedding API contract, migration, Malayalam keyword matching). `node --check static/app.js` and Python compilation passed. Actual Ollama chat and embedding inference were simulated; live model quality, Windows execution and interactive UI are not verified. Chromium navigation was blocked by environment policy (`ERR_BLOCKED_BY_ADMINISTRATOR`).

## Architecture

- `app.py`: FastAPI local server, SQLite persistence, chat streaming, memory and knowledge APIs.
- `knowledge.py`: document extraction, overlapping text chunks, lexical/hybrid ranking, optional Ollama embedding client.
- `static/`: dependency-free responsive browser application.
- `tests/`: regression and Phase 2 tests using isolated temporary databases and mocked Ollama responses.

Phase 3 target: voice conversations and multimodal image input. Not included in Phase 2.

## Phase 3 — Voice and vision (v0.3)

All Phase 2 features remain. Stop the old server, back up its `data` directory, extract this release into a fresh directory and copy the backed-up `data` directory into it before starting. SQLite creates the new `message_images` table automatically. Run `setup.cmd` again to install Pillow, then `start.cmd`. The previous local model can still be used for text chat.

### Vision and camera

Update Ollama if necessary, then run `ollama pull gemma3:4b` and refresh the model selector. Select `gemma3:4b`, click **Image** or **Camera**, add a question and Send. Static JPEG, PNG and WebP are accepted, up to 4 MiB / 16 megapixels; the application normalizes to JPEG at a maximum 1600px on each side. The server checks the selected model's `/api/show` vision capability before saving the message. One image per turn; image attachments are stored in SQLite until the chat is deleted. Older images remain visible but are not resent to the model on later turns; reattach the image for visual follow-ups. Export remains text-only. Camera requires browser permissions and captures still images, not live video analysis.

### Local microphone transcription

After `setup.cmd`, run `setup-voice.cmd` (optional). This installs faster-whisper and downloads the multilingual base model from Hugging Face. On Linux/macOS, run `.venv/bin/python -m pip install -r requirements-voice.txt` followed by `.venv/bin/python download_voice.py` (create the environment first if needed). Internet is needed for setup only; speech inference uses the local model files, CPU INT8. Set `JES_WHISPER_DIR` to use another complete local multilingual faster-whisper model directory. Start the app, select Auto, English, Malayalam or Hindi, click **Record voice**, speak, and click **Finish recording**. The text appears in the composer for review; no audio is stored by JES. The maximum recording is 45 seconds in the UI and 65 seconds decoded on the server. Recognition quality and latency vary by hardware, language and microphone. A modern Chromium-based browser on localhost is recommended.

### Wake mode (experimental)

Click **Wake mode** to explicitly enable the microphone in the current browser tab. Say “Hey JES” or “Jess”, then dictate in short phrases. Say “send it” as a separate phrase to submit the current draft, or “cancel” to disarm (draft retained). Click Stop wake mode to release the microphone. This is a segmented local transcription loop (5-second recordings with gaps during processing), not an always-on operating-system wake-word detector; words may be missed across segment boundaries. It is paused between segments during generation and speech playback. Do not rely on it for critical or private conversations. It may falsely recognize a command; manual recording and review is safer. No background service, no computer-control commands, no external desktop assistant connection.

### Spoken responses

Enable **Speak replies** or click **Read aloud** below a response. Only browser speech synthesis voices marked localService are selected. English, Malayalam and Hindi voice selection uses script detection; availability depends on installed operating-system voices and the browser. No cloud speech fallback. Stop speech cancels playback. Microphone, camera and speech are released when leaving the page. Text still works if a voice is missing.

### Phase 3 testing and limitations

`python -m pytest -q` (with requirements-dev.txt installed) covers Phase 1/2 regressions, normalized image forwarding and persistence, incompatible models, deletion cascade, multilingual mocked transcription and error paths. `node --check static/app.js` and `node --check static/media.js` validate JavaScript syntax. Live Ollama, Whisper, physical microphone/camera and OS speech playback need verification on the target computer. No custom foundation model is trained. Models are separate downloads, not in this ZIP. Local-only single-user service, no encryption at rest. Do not expose the server to a network. Phase 3 does not include continuous live audio/video or full JES desktop voice assistant integration.

## Phase 4 — Multi-Agent Intelligence (v0.4)

### Upgrade and run

Stop the previous JES server and back up the entire old `data` directory. Extract this ZIP in a new location, then copy the backed-up `data` directory into the new `JES-AI` folder. Do not run both versions against the same database. The three new tables are created automatically. All previous chat, memory, library and media APIs remain available.

```powershell
.\setup.cmd
.\start.cmd
```

Open http://127.0.0.1:8765. Keep Ollama running and select an installed local chat model in the header. No paid API is required. The agents are 20 role-specific prompts sharing the chosen model, not 20 separately trained models. Small models may fail to produce valid plans; edit manually or retry.

### Agent Studio

1. Click **Agent studio** in the sidebar and enter a goal.
2. Choose **AI draft plan**, **Software project template**, or **＋ Step**. Edit instructions, choose specialist roles, reorder or remove steps. AI-generated plans are limited to agent steps; tool steps must be manually added. No memory or document context is used in the planner by default.
3. Save the workflow. Nothing executes when the workflow is saved.
4. Review and approve each step separately in the execution dashboard. Steps run sequentially; prior successful outputs (up to 4,000 characters per earlier step) are passed as untrusted context to the subsequent agent. Every role has no direct tool access. Failed steps block successors. Create a new workflow to retry a failed or interrupted one.
5. Review the output, export the workflow as JSON or download a saved text artifact. These are drafts, not validated software projects. Generated code is never executed automatically.

Available specialists: strategic planner, research analyst, software developer, system architect, frontend engineer, backend engineer, QA engineer, security reviewer, data analyst, machine learning engineer, learning mentor, technical writer, business strategist, automation designer, product manager, UX designer, financial analyst, marketing specialist, operations engineer and synthesis reviewer.

### Approved tools

- `calculate`: bounded arithmetic only; no arbitrary Python evaluation.
- `knowledge`: keyword search over the entire imported library. Manually approve before retrieving private excerpts; retrieved content is stored in the workflow and may be passed to later AI steps.
- `memory`: retrieve up to 12 most recent saved memories. Same privacy and retention caveat as knowledge.
- `artifact`: store the preceding successful step's output under a simple label in SQLite. Download is a separate user action; no arbitrary filesystem write.
- `mcp_text_stats`: call the optional bundled MCP server with the exact manually supplied text, returning word, character and line counts. No generic external MCP servers are enabled. Install the optional SDK inside the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-mcp.txt
```

On macOS/Linux use `.venv/bin/python -m pip install -r requirements-mcp.txt`. Restart the server. The bundled server uses the MCP Python SDK v1 stdio transport (`ClientSession`, `FastMCP`). Only the fixed bundled executable/script and fixed text_stats tool can be invoked. The adapter and approval path were tested with a mocked MCP response; the real SDK subprocess has not been tested in this environment.

### Limits and safety

Workflows are sequential, up to eight steps and 100 saved workflows. Planner drafts contain up to six steps. One execution step and one plan request can be active at a time per server process. Each model call has a 180-second overall timeout and bounded output; context may be truncated by the model. No arbitrary command execution, browser control, live web research, external communication, application deployment, or autonomous background jobs. Research uses supplied material and model knowledge only; results may be inaccurate. The application is a local single-user server, not an authenticated or encrypted enterprise platform. Anyone with access to the local database may read saved runs and artifacts. Deleting a document or memory does not erase copies already saved in workflows; delete those workflows separately. Keep the service bound to loopback, use a trusted computer and trusted inputs, and do not expose it publicly. A server crash may leave a step marked running; after restarting the server, delete the interrupted workflow and create a new one. Use a single server process. Phase 4 is intentionally a constrained agent workspace, not unrestricted computer automation.

### Tests and source changes

- `agents.py`: role catalog, plan validation, sequential execution, tool approvals, workflow persistence and artifact retrieval.
- `jes_mcp.py`: optional bundled local MCP text-statistics server.
- `static/agents.js`: workflow builder, execution dashboard and export controls.
- `tests/test_agents.py`: approval, order, role validation, planner, calculator restrictions, memory, artifact persistence and MCP adapter tests.

41 automated tests passed (24 regressions + 17 new test cases). JavaScript syntax checks and Python compilation passed. Model calls and MCP adapter calls were mocked. Live Ollama inference, MCP subprocess, Windows execution and microphone/camera remain unverified. Chromium navigation was blocked by environment policy (`ERR_BLOCKED_BY_ADMINISTRATOR`), so the interactive UI could not be exercised here. Run `python -m pytest -q` in the virtual environment after installing `requirements-dev.txt`.

## Phase 5 — Model Studio

Stop Phase 4, back up its `data` directory, then copy it into the newly extracted Phase 5 `JES-AI` folder. Run `setup.cmd`, start Ollama, run `start.cmd`, and open http://127.0.0.1:8765. Select **Model studio** in the sidebar. No training dependencies are required for normal chatbot use.

### Create a configured model (no weight training)

1. Install an open-weight model with Ollama, e.g. `ollama pull qwen3:4b-instruct`.
2. Select the installed base, name your version `jes-personal:v1`, enter personality instructions, leave quantization at **Keep existing weights**, and approve creation.
3. Select the resulting model in chat. To create another version, choose a fresh name like `jes-personal:v2`. Existing model tags are not intentionally overwritten. Model creation uses the local Ollama API. The studio does not download arbitrary models or execute shell commands.
4. Quantization is an optional request to Ollama for compatible full-precision models; it may fail for existing quantized weights. Model storage is managed by Ollama. Model Studio keeps its own profile metadata, not copies of weights. To remove Ollama weights use the Ollama CLI after checking what you intend to remove.

### Prepare a dataset and evaluate

Add your own question and ideal answer pairs in English, Malayalam, Hindi or other languages. Assign each to training or held-out evaluation; exact normalized prompt duplicates are rejected, but you must review near-duplicates and content quality yourself. Do not enter secrets, copyrighted datasets without permission, or third-party personal data. Up to 500 total examples. No chat history is imported automatically. Delete an entry using its row. Earlier exported bundles and benchmark reports can retain old examples; manage these files separately. Benchmark 1–20 held-out prompts against one installed model at a time, with deterministic temperature settings, normalized exact match or substring match and elapsed time. Results are persisted (last 20 runs). These are narrow reference-answer checks, not general reasoning scores. Model output can vary and this benchmark does not exercise retrieval or tools.

### Optional actual LoRA training (advanced, experimental)

Training is a separate CLI process, never launched automatically by the web application. Export a training bundle from Model Studio. The `examples/sample-training.json` file is a tiny educational example; it is NOT sufficient to train a useful general assistant. Start with a small, licensed, Hugging Face-format *instruction* model with safetensors and a compatible chat template. You must download its model and tokenizer files yourself first (for example, a suitable small Qwen2.5 Instruct model, subject to its license). Ollama's quantized model files are not the training base. For CPU, choose a small model (e.g. 0.5B parameters); training can take substantial time/RAM. For NVIDIA CUDA, install the matching PyTorch build according to the official PyTorch installation guide, then install dependencies. Hardware choices are manual, not automatically detected by the browser.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-training.txt
.\.venv\Scripts\python.exe train_model.py --bundle "$HOME\Downloads\jes-training.json" --base "C:\models\my-hf-instruct-model" --output "models\jes-adapter-v1" --validate-only
.\.venv\Scripts\python.exe train_model.py --bundle "$HOME\Downloads\jes-training.json" --base "C:\models\my-hf-instruct-model" --output "models\jes-adapter-v1" --confirm
```

Use your actual paths. For QLoRA select CUDA and QLoRA in the export form, install `requirements-qlora.txt` instead, and verify a compatible bitsandbytes CUDA installation. The CLI validates the bundle, uses local files only, refuses remote model code and loads safetensors. It masks prompt tokens when the chat template supports prefix matching, rejects overlength samples, prints training loss per step and saves adapter/tokenizer files with a JSON loss report into a new output folder. Ctrl+C cancels training. The implementation uses a simple one-example-at-a-time training loop and optional held-out loss, not distributed training. Compatibility and actual training have not been verified here (Transformers/PEFT and base weights are absent). Full-weight merging, GGUF conversion and automated import of trained adapters into Ollama are NOT implemented. Follow model-specific conversion instructions if you choose to deploy a trained adapter later.

### Verification and remaining limitations

52 pytest tests passed in the build environment (41 prior + 11 new). Mocked Ollama responses cover configuration/evaluation/chat; CLI tests exercise bundle validation and assistant-only token masking using a test tokenizer. Live Ollama creation, quantization, GPU/CPU weight training, and Windows-specific execution were not verified. Automatic intelligent model routing and a live browser training dashboard are deferred; select a model explicitly and monitor the terminal for training progress. This remains a local single-user application. Do not expose it to the internet. SQLite and exported datasets are not encrypted. No paid API is needed; storage, internet and compute are the user's responsibility.

Reference: https://docs.ollama.com/api/create and https://huggingface.co/docs/peft/main/en/developer_guides/quantization

---

# Phase 6 — Account and workspace platform preview

Phase 6 is an opt-in multi-user local deployment preview, not a production-ready SaaS. All Phase 1–5 single-user functionality remains available through `start.cmd` or `start.sh` (with `JES_ACCOUNTS` unset). Account mode provides isolated workspace SQLite files, user accounts, shared workspaces, owner-managed memberships, chat-only bearer keys, per-workspace request allowances, administrator plan controls, and online SQLite workspace backups. The first registered user is the platform administrator. Bootstrap while bound to loopback, before inviting other users.

## Windows start

```powershell
ollama pull qwen3:4b-instruct
.\setup.cmd
.\start-platform.cmd
```

Open `http://127.0.0.1:8765`. Create your first account (username 3–40 characters; password 12–128 characters). The first user becomes administrator. On the account dashboard, choose **Open chatbot**. To allow additional registrations, stop the server, set `$env:JES_OPEN_SIGNUP='1'`, and restart `start-platform.cmd`. Set it back to `'0'` and restart after registrations. For Mac/Linux, use `bash start-platform.sh`, with `JES_OPEN_SIGNUP=1` only during enrollment. No email service, password reset, social login or MFA is implemented. Keep the administrator credentials safe.

## Workspaces and plans

Create a team workspace on the account dashboard, switch to it, then add the exact username of an existing account. Members can read, write and delete shared conversations, memories, documents, workflows and model datasets; there is no per-chat privacy within a shared workspace. Keep sensitive information in a personal workspace. The owner can remove members, revoke their sessions and API keys, create scoped API keys and download workspace backups. Removal blocks subsequent requests but cannot undo downloaded data or necessarily cancel a request already running. Browser calls are pinned to a workspace ID; if another tab switches the session, reload the stale tab. The admin can assign free (100 writes/day UTC) or team (500 writes/day UTC) plans. These are simple request allowances (including failed requests), not token metering or paid billing. Account routes do not consume these allowances. An admin dashboard exposes workspace names, usage and plans, not chat contents. Server operators have filesystem access to all data.

## Developer API

On the account dashboard create an API key. It is displayed once; only a SHA-256 digest is stored. Keys are bearer secrets granting read/write/delete access to all chat history in the selected workspace, including reference excerpts already saved in chats. They cannot directly call memory, knowledge, agent, model studio, admin or backup endpoints, or enable retrieval in chat generation. Revoke keys when no longer needed. Example (PowerShell):

```powershell
$headers = @{ Authorization = "Bearer YOUR_KEY_HERE" }
$base = 'http://127.0.0.1:8765/api'
$chat = Invoke-RestMethod "$base/chats" -Method Post -Headers $headers -ContentType 'application/json' -Body '{}'
$payload = @{ content='Hello JES'; model='qwen3:4b-instruct' } | ConvertTo-Json
Invoke-WebRequest "$base/chats/$($chat.id)/generate" -Method Post -Headers $headers -ContentType 'application/json' -Body $payload | Select-Object -ExpandProperty Content
```

Generation returns newline-delimited JSON events (`token`, `notice`, `sources`, `error`, `done`), not OpenAI-compatible SSE. The API also supports GET `/api/health`, GET/POST `/api/chats`, GET/PATCH/DELETE `/api/chats/{id}`. Cookie-based browser requests require `X-JES-Workspace` from `/api/platform/me`; bearer keys are inherently bound to their workspace. Do not put keys into public client-side code or commit them to Git.

## Data migration and backup

Single-user data remains at `data/jes.sqlite3` (or `JES_DB`). Account mode uses `data/platform/accounts.sqlite3` and `data/platform/workspaces/<workspace-id>/jes.sqlite3` by default. There is no automatic import between modes, preventing accidental disclosure. To migrate your own legacy data, create a personal workspace, open it and note the ID from `/api/platform/me` or a backup filename. Stop every JES process; make a complete offline backup of both source and destination. Copy the old SQLite database into the intended workspace folder, replacing the new empty file only if it contains no data you need. Ensure any WAL changes have been checkpointed before copying (use SQLite backup rather than copying a live DB). Restart and verify. Never copy a personal database into a shared workspace unless you intend all members to see it. Shared mode restricts model names to `JES_ALLOWED_MODELS` and disables global Ollama model creation to avoid exposing private model personalities to other tenants. Model training/export and evaluation remain available; custom model creation is still available in single-user mode.

For a workspace restore, stop the server and replace only that workspace's `jes.sqlite3` with the downloaded backup (keep the original separately and remove stale `-wal`/`-shm` files only after a clean shutdown). Run `PRAGMA integrity_check` on the restored copy before starting. The workspace backup does not include account identities, memberships or API key hashes; for full disaster recovery stop the service and back up the complete platform data directory. Backups and SQLite files are not encrypted at rest.

## Docker deployment (optional, not tested in this build)

Run `docker compose up --build` with Docker installed. The port is published only on host loopback; data persists in `jes-data`. The app runs as a non-root user. Ollama must run separately and be reachable from the container. On Linux, default Ollama loopback binding may not be reachable from the Docker bridge; configure a private reachable address and firewall it, or set `JES_OLLAMA_URL` to a trusted reachable Ollama service. Never publish Ollama to the open internet. Optional speech and training dependencies are not in this container image. Docker Compose was supplied as a configuration, not executed here.

## Security and deployment boundaries

Account mode uses salted scrypt password hashes, hashed session/key tokens, HTTP-only SameSite=Strict session cookies, login attempt limiting, origin and host checks, workspace-separated databases, model allowlists and workspace-pinned browser requests. Sessions expire after seven days. For HTTPS deployment set `JES_SECURE_COOKIE=1`; configure explicit `JES_ALLOWED_HOSTS`, trusted proxy headers, network firewall and a reverse proxy with TLS, body size and request concurrency limits. Do not expose this prototype directly to the public internet. Use a single server process; previous agent/model execution locks are process-local and some are shared across workspaces. An external security assessment, resource isolation, abuse protection, robust rate limits, authentication recovery, billing, monitoring, encryption, retention policies and load testing are needed before a commercial launch. Browser voice and camera require localhost or a secure context. Native mobile/desktop apps, payments and agent marketplace are not implemented; the responsive web UI and existing agent catalog are the current foundation. The initial dependency installation and model downloads require internet. No paid AI API is required, but hardware and hosting cost money.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Includes 52 earlier regression tests and 11 platform tests: unauthenticated access, password/session storage, cross-workspace isolation, team roles, stale-tab protection, API scope and revocation, usage plans, backup, streamed response isolation, model restrictions, signup closure and origin rejection. AI responses use mocked Ollama; live inference and real deployment need verification.

Browser smoke test: Chromium launched, but navigation to localhost was blocked by the execution environment (`ERR_BLOCKED_BY_ADMINISTRATOR`). The HTML/JavaScript syntax and HTTP endpoints were checked, not full interactive rendering.

## Phase 8 — Autonomous Studio (bounded local tools)

Phase 8 is an incremental upgrade of Phase 7. Stop the old server, back up its `data` directory and copy it into the new JES-AI directory before starting. If `JES_DB` or `JES_PLATFORM_DATA` is customized, retain the same settings and back up those locations too. New tables are created automatically; no existing tables are dropped.

### Run on Windows

```powershell
.\setup.cmd
.\start.cmd
```

Open `http://127.0.0.1:8765` and select **Autonomous studio**. Existing Ollama models and optional voice dependencies remain usable. No new mandatory dependencies are required.

For optional Windows desktop launches, stop the server and explicitly start personal mode with:

```powershell
.\start-desktop.cmd
```

This sets `JES_DESKTOP_TOOLS=1` and binds the existing server to localhost. Keep this mode on a trusted personal machine only; never expose the port publicly. Account mode always disables host actions, even if the environment flag is set. Supported launch targets are fixed: Windows Notepad, Calculator, and the official Ollama and Python documentation pages in the default browser. No arbitrary application paths, URLs, commands or model-generated instructions are accepted. A successful launch result means the OS launch request was made, not that the application opened successfully. Browser documentation launches may use internet access.

### Approval and emergency pause

Prepare an action, inspect its kind and parameters, then click **Approve this exact action** and confirm. Preparation is not execution. Approval expires after two minutes and is tied to the requesting account and workspace. Project searches and static checks use the latest saved files at execution time, not a frozen revision. The pause button cancels pending actions and prevents further actions and scheduled checks; it does not close already launched applications or interrupt completed work. In team mode only the workspace owner can pause or resume. Audit history retains up to 500 events per workspace, with the most recent 100 displayed; it is not a tamper-proof audit system. Dismissing a review only clears the UI; the pending server record expires automatically. The optional Windows launch path has no crash-proof exactly-once guarantee across process failure.

### Coding and file intelligence

Create a project in Advanced Studio, save files, then choose **Search saved project file names and text only** or **Static Python and JSON checks** in Autonomous Studio. The tools operate on database-backed project files only; the search returns at most 30 files with five matching lines per file. Checks parse Python and JSON and report unsupported types. They do not run source code, unit tests, a shell, install dependencies or edit host files. Use the existing draft editor for reviewable fixes and ZIP export. There is no code-execution sandbox or autonomous repair loop in this release.

### Recurring checks

Approve a recurring static check at an interval of 5 minutes to 7 days. The first run is due after the interval. In personal mode open a second terminal in the app folder:

```powershell
.\start-worker.cmd
```

The optional worker checks every 15 seconds, processes up to three due schedules per cycle, and records results in the same personal database. Keep it running; Ctrl+C stops it. It does not install an operating-system service, wake the computer, execute arbitrary tasks or send notifications. Account workspaces use the manual **Run due checks** button. Missed intervals are coalesced into one run, not replayed. A deleted project removes its schedules. Only one worker is recommended; database transactions serialize due checks. The worker is not needed for chat or manual checks.

### Voice and screen snapshots

With the existing optional local speech setup, enable Wake mode and say `Hey JES, open calculator`, `Hey JES, open notepad`, `Hey JES, open ollama docs` or `Hey JES, open python docs`. These exact English shortcuts select a reviewable action in Autonomous Studio; they do not execute it. You still need to prepare and approve using the interface. Other voice messages continue through the existing chat flow. Microphone and browser behavior require local testing.

Click **Screen snapshot** and choose the screen or window through the browser's share picker. Capture one frame, which stops sharing and attaches the image to the composer. Inspect the preview, select an installed vision model and send a question, or remove the image. Avoid sharing passwords, private conversations or other sensitive information. If sent, the existing image-history behavior stores the snapshot locally. No continuous analysis, screen recording, remote browser navigation, clicks or keystrokes are implemented. Support depends on browser permissions and APIs.

### Verification and limits

Run `python -m pytest -q` after installing requirements-dev.txt. Phase 8 adds 11 automated tests to the prior 81 (92 total), including simulated Windows launch, explicit approval and expiry, pause, static parsing without execution, due checks, deletion, workspace and actor isolation. The live Windows launch, microphone, screen picker and interactive browser behavior are not verified in the build environment. Previous live inference, model training and deployment limitations remain. This is a local prototype, not an unrestricted autonomous OS or production SaaS. No native apps, arbitrary shell, general host filesystem manager, live screen analysis, or background AI agent execution are included.

## Phase 9 — Reasoning Studio (v0.9)

Upgrade from Phase 8: stop JES and its optional worker, back up the old `data` directory (and any custom `JES_DB` / `JES_PLATFORM_DATA` locations), extract this ZIP into a new directory, and copy the backup into the corresponding new location. Existing tables are retained; new tables are initialized automatically. Run `setup.cmd`, then `start.cmd` (personal mode), `start-platform.cmd` (account mode), or `start-desktop.cmd` (opt-in desktop actions). Open http://127.0.0.1:8765 and choose **Reasoning studio**. No extra Python dependencies or paid APIs are required for Phase 9. Install an eligible local chat model in Ollama if needed. Optional reviewer can be a different installed local model; account-mode model allowlist still applies.

### Reasoning and review

1. Enter a question, select a task mode (general, coding, scientific/mathematical, creative), and select the draft model or automatic routing. Routing uses model-name heuristics, not measured accuracy or hardware probing.
2. Optionally select a reviewer; leaving it blank reuses the draft model. Optionally enter a bounded arithmetic expression evaluated by the existing safe calculator (no arbitrary code execution).
3. Choose whether to include approved corrections, knowledge graph entries, and/or document retrieval. No such private context is included by default. Document retrieval is local keyword search over all imported documents in the active workspace; check the option only if that scope is intended.
4. Approve the run. JES executes up to three sequential local text-model calls (draft, critique, revision). This is a review workflow, not proof of correctness or access to private model reasoning. A failed stage saves an incomplete result, not an invented final answer. Each model request is time-limited by the existing model client. A process-wide lock prevents simultaneous Phase 9 runs; there is no background queue. Large or multilingual contexts can exceed the model's actual context capacity; shorten questions, disable unnecessary context and use a suitable model when needed.
5. Review the final answer, visible draft/critique, and reference data. The last 30 runs are retained and can be deleted. Retrieved excerpts and corrections are copied into stored run records; deleting an original correction, graph entry or document does not erase those historical copies. Delete related runs separately.

### Approved feedback

From a saved run, explicitly approve a correction. It can be disabled, enabled or deleted independently. Only enabled corrections for the same case-folded, whitespace-normalized question (up to three) are used when the feedback option is checked. There is no automatic collection, weight modification, or transfer into the training dataset. Up to 100 corrections per workspace. This is retrieval-based adaptation, not self-training.

### Curated graph

Add concept nodes, descriptions and directed relationships manually. Up to 100 nodes and 200 edges. Deleting a node removes its incident edges. When enabled, query keywords select up to four related nodes and eight connected edges. The graph is user-curated, not automatically extracted from documents; it is displayed as a relationship list and is not a full graph database or a visual editor. Multilingual lexical matching uses the existing Unicode tokenization.

### Model comparisons

Add held-out examples in Model Studio with split `eval`. In Reasoning Studio, select one or two installed models and approve the benchmark. The first five evaluation examples are used; only their prompts are sent to each model, never the expected answers or feedback. Normalized exact match and elapsed local request time are reported. Failed and unattempted cases count as incorrect. This metric is appropriate for short deterministic answers, not general intelligence or creative response quality. Thirty comparison reports are retained. Model outputs, references and user data are stored locally without at-rest encryption; delete reports as necessary. A model could already know a reference from pretraining or earlier fine-tuning, so this does not establish a leakage-free external benchmark.

### Testing and limitations

`python -m pip install -r requirements-dev.txt` then `python -m pytest -q`. Phase 9 adds 13 cases to the prior 92 (105 total). Tests use simulated model responses, including reviewer ordering, incomplete runs, approval, corrections, graph relationships, document retrieval, model allowlist, exact-match benchmark and workspace isolation. No live Ollama accuracy improvement has been measured. The new studio is separate from normal chat and does not automatically route all chat messages. Existing native app, real model training, live device and public deployment limitations remain. Do not expose this local prototype to the internet without further hardening.

## Phase 17 — Universal Applications (v1.7)

Adds a native Tk desktop companion, a mobile-friendly installable web companion and Android/iOS HTTPS WebView source foundations. All server studios remain available from the existing web UI. See [clients/README.md](clients/README.md) for full setup, migration and security boundaries. Keep your existing `data` folder backed up and copy it only after stopping the old server. For desktop: start the server then `start-native.cmd` in a second terminal. For mobile web: open `/static/companion/index.html` at your server. No signed APK, IPA or native executable is included. The new client uses the same centralized account and workspace system; no offline data replication or model execution on mobile is claimed.
