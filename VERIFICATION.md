# Complete merged edition verification

Re-ran all 14 functional tests successfully (10.79 seconds); Python compilation and JavaScript syntax checks passed. Both original JSON and Excel pairs match the original archive byte-for-byte. CMD setup documentation updated. The same live-provider, browser and dependency-installation limitations below still apply. No OWASP tests or security remediation were performed.

# Corpus restoration verification

Restored corpus: 151 Mawad articles and 1,607 Ahkam records. All 14 ordinary functional tests passed with restored data (9.70 seconds). Original JSON and Excel files copied byte-for-byte. Live Gemini and full browser verification remain outstanding. No security assessment performed. The earlier baseline results below refer to the prior synthetic corpus.

# Functional verification — baseline build

## Executed in the build environment

- `cd backend && python -m pytest -q`: **14 passed** (3.30 seconds on final run).
- `python -m compileall -q backend`: passed.
- `node --check frontend/app.js` and `node --check frontend/chamber.js`: passed.
- Test coverage: synthetic corpus ingestion, bilingual retrieval, article-number parsing, historical excerpt handling, retained citation validation, evidence-only mode, registration and session lifecycle, persistent conversations, file upload/read/vector search/delete, normal multi-account and shared-library behavior, served frontend, health/benchmark and optional voice status. The simulated Gemini gateway exercises repeated native-tool-style requests, tool result feedback, quotation verification, retrieval of uploaded documents, final citations and persisted traces.

## Not verified here

- Live Gemini service and actual SDK serialization: the environment had no Gemini key and could not download `google-genai` (network/DNS failure). The gateway uses the official SDK interface; the simulated test does not validate provider transport or actual model choices. Run `python smoke_gemini.py` with a valid key after dependency installation.
- SQLite-vec extension: installation was unavailable in this environment; the tested vector path was exact NumPy fallback over persisted SQLite embeddings. Extension path requires local verification after installation.
- Full browser interaction: a Chromium smoke attempt was blocked at navigation to the local server (`ERR_BLOCKED_BY_ADMINISTRATOR`). Backend static serving and JavaScript syntax were tested, but no claim of successful browser end-to-end interaction or visual verification is made.
- Optional sentence-transformer weights, actual microphone and audio synthesis, and live Google Search grounding were not exercised.
- Fresh installation of all dependencies from the declared requirements could not be completed here; run the documented install on your computer.

No attack payloads, vulnerability scanning, OWASP assessment, security findings, remediation, or security retests were performed. The above are ordinary functional checks only.
