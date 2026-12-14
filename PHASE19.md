# Phase 19 — Production engineering and security (v1.9)

This is a local engineering preview, **not** a production security certification. All previous studios remain in the source tree.

## Local start

Windows PowerShell, from the extracted `JES-AI` directory:

```powershell
.\setup.cmd
.\start.cmd
```

Open http://127.0.0.1:8765 and select **Production & Security**. In account mode the status endpoint requires a platform administrator and the current workspace header; chat API keys cannot access it. Process-wide metrics contain aggregate status classes and the last 500 request durations only. They are not persistent audit logs and include neither prompt contents nor tokens. The dashboard is a configuration checklist, not an automated vulnerability scanner.

## First administrator and HTTPS

For existing installations, keep account mode and database paths unchanged. New deployments should set a private first-admin secret before the first registration:

```powershell
$env:JES_SETUP_SECRET = (& .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))")
$env:JES_OPEN_SIGNUP = '0'
.\start-platform.cmd
```

Use the secret in the first administrator setup field on `/account`. Existing administrators and ordinary invited registrations (if explicitly enabled) do not need the setup secret. Keep it private. Legacy local first registration remains possible when neither the secret nor hardened mode is configured. Do not make such a server reachable by untrusted clients.

`JES_HARDENED=1` requires the secret at first registration, sets Secure cookies, and emits HSTS for HTTPS requests. It does not create TLS by itself. Configure a properly trusted HTTPS reverse proxy, correct forwarded scheme and explicit host allowlist. Do not use this flag for ordinary plain HTTP account login. The optional `compose.hardened.yaml` overlay adds a read-only container root, temporary storage, process limit and exact host settings; it is untested here and needs a separately configured HTTPS proxy. Keep port 8765 bound to loopback or private trusted network. Do not expose Ollama publicly.

## Encrypted SQLite backup and restore

Stop the server and workers for a consistent set of backups across all databases. Back up every needed database separately (personal DB, accounts DB, each workspace DB, queue DB). Preserve directory mapping and configuration separately. Install optional encryption dependency:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-security.txt
.\.venv\Scripts\python.exe encrypted_backup.py encrypt data\jes.sqlite3 personal.jesbackup
.\.venv\Scripts\python.exe encrypted_backup.py restore personal.jesbackup restored.sqlite3
```

The CLI prompts for a passphrase (at least 12 characters; choose a strong unique passphrase). Uses scrypt-derived AES-256-GCM with a random salt and nonce; validates SQLite integrity, rejects incorrect passphrases and modified ciphertext, and refuses to overwrite existing files. Maximum snapshot size 128 MiB. A temporary unencrypted snapshot is created during backup/restore and removed normally; secure deletion is not guaranteed. The active database, temporary data and restored file are **not encrypted at rest**. Use OS disk encryption and access control. Test restored files in an isolated installation before replacing anything, and revoke old sessions/API keys if restoring account data. Store backup passphrases separately; there is no recovery key.

## Local load probe

With the server running:

```powershell
.\.venv\Scripts\python.exe load_probe.py --requests 100 --concurrency 8
```

The tool permits only loopback HTTP URLs, at most 1,000 requests and 32 concurrent tasks, and measures a read-only status endpoint. It does not measure chat inference, model throughput, GPU memory or public network capacity. Example measurements from a real local Uvicorn run are in `examples/phase19-load-result.json`. Results vary by host.

## Validation and remaining release gates

- Actual body bytes capped at 7 MiB for write requests, including chunked requests; malformed/duplicate/mismatched lengths rejected. The implementation buffers bounded request bodies; it does not replace reverse-proxy timeouts, rate limits or connection limits.
- HTTP security headers, no-store on private API responses, administrator-only aggregate telemetry and first-account setup protection.
- Local encrypted backup round-trip, incorrect passphrase, tampering and no-overwrite checks.
- Existing permission and prompt-injection design boundaries retained; no claim of comprehensive adversarial testing or model safety certification.
- Before commercial launch: independent security review, dependency vulnerability scanning, actual model quality/latency benchmarks, TLS/proxy and Docker validation, live inference/voice/browser/Windows testing, signed mobile builds, encryption-at-rest policy, restore drills for all databases, billing, privacy policy and operational monitoring. No public deployment or commercial scale claims.
