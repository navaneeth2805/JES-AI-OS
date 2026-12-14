# Release candidate validation

- Phase 19 baseline: 259 Python tests passed (38.76 s).
- Phase 20: 265 Python tests passed (40.07 s), including six new release tests.
- Python runtime in test environment: 3.13.5. Windows installation on recommended 3.11/3.12 has not been tested here.
- Two standalone browser game logic checks and companion offline-cache simulation passed using Node.
- All static JavaScript syntax checks, Python compilation, shell installer syntax and unique HTML identifier checks passed.
- Live local Uvicorn HTTP smoke test: `/product`, `/api/release`, `/`, product CSS/JS and companion page all returned HTTP 200.
- Setup diagnostic: core packages available; Ollama not reachable. This is not a live inference test.
- Interactive Chromium test blocked by administrator policy (`ERR_BLOCKED_BY_ADMINISTRATOR`).
- No commercial billing, live model quality/throughput certification, independent security audit, signed mobile build or public deployment performed. See RELEASE.md for remaining release gates.
