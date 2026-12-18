# LexLeb course baseline architecture

```mermaid
flowchart TD
    U[Browser: The Chamber / Case files / Voice] --> A[FastAPI / Cookie session]
    A --> P[Accounts and conversation service]
    P --> S[(SQLite: users, sessions, history, traces)]
    A --> I[Document upload / PDF or UTF-8 extraction / chunking]
    I --> E[Local embeddings]
    E --> V[(SQLite persistent vectors / sqlite-vec)]
    A --> G[Agent orchestration / Google Gen AI SDK]
    S --> G
    G <--> M[Gemini Flash: native tool selection]
    G --> D{Tool call?}
    D -->|retrieve_legal| L[Original Mawad/Ahkam TF-IDF + optional dense]
    D -->|search_documents| V
    D -->|analyze_evidence / verify_citation| R[Authorized evidence lookup]
    R --> V
    R --> L
    D -->|research_online if enabled| W[Google Search grounding]
    L --> O[Tool observations]
    V --> O
    R --> O
    W --> O
    O --> G
    D -->|final response| C[Validate retrieved citation IDs]
    C --> S
    C --> U
```

## Agent loop

`agent.py` supplies native function declarations to the Gemini Generate Content API. The model can choose zero, one or multiple tools in a turn, formulate search arguments, observe returned evidence and repeat. The server executes only declared actions and uses the authenticated caller's document scope. Entire model content (including provider metadata needed across function calls) is passed back to Gemini, while hidden reasoning is not persisted or presented as a trace. The trace contains only tool actions and operational metadata. The final response is validated against IDs actually retrieved during that run. Default maximum six tool rounds plus final synthesis. Each round can execute at most twelve calls; one optional online research tool request per answer. The local evidence mode is explicitly non-agentic.

| Tool | Purpose |
|---|---|
| retrieve_legal | Query original Lebanese Mawad/Ahkam with original ranking and article boost |
| search_documents | Search caller's own and shared documents by persisted vector similarity |
| analyze_evidence | Read retrieved source with provenance, article mentions and limitations |
| verify_citation | Check retrieved ID and optional exact normalized quotation |
| research_online | Optional grounded Gemini request; returns public source links and observations |

## Data model and permission boundary

`users` (role, salted scrypt password hash), `sessions` (hashed random session token and expiry), `conversations` (owner), `messages` (conversation FK, JSON reply metadata and trace), `documents` (owner, shared flag), `chunks` (document FK, text, float32 vector), `settings` (embedding identifier). Conversation IDs are generated server-side; account identity comes from the session cookie, not user-supplied model arguments. Regular users can upload private files; admins can additionally publish shared files. Only owners delete files. Shared files are readable by all signed-in users. Conversations remain owner-only, including for administrators. Deleting a document cascades its chunk entries; older saved replies may retain their historical text and IDs, but deleted sources cannot be opened. The original corpus is not accessed by this edition.

## Technology stack

Python 3.11/3.12 recommended; FastAPI, Uvicorn, Pydantic, python-dotenv; official `google-genai` SDK, Gemini 3.8 Flash configurable; SQLite, sqlite-vec, NumPy; scikit-learn TF-IDF and HashingVectorizer; optional Sentence Transformers; pypdf; original HTML/CSS/vanilla JavaScript, browser speech APIs, optional faster-whisper and Kokoro. No new frontend framework, external DB server or paid vector service.

## API map

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/auth/register, /api/auth/login, /api/auth/logout | Account/session lifecycle |
| GET | /api/auth/me | Current account |
| GET, POST | /api/conversations | List/create owned cases |
| GET, DELETE | /api/conversations/{id} | Read/delete owned history |
| POST | /api/chat | Persistent agentic conversation |
| POST | /api/investigate | Neutral, defense, prosecution, debate research API (stateless) |
| POST | /api/search | Original legal index search |
| GET | /api/source/{id} | Read an accessible exhibit |
| GET, POST | /api/documents | Library and multipart upload |
| GET, DELETE | /api/documents/{id} | Read/delete document |
| POST | /api/documents/search | Vector search |
| GET | /api/health, /api/stats, /api/benchmark, /api/examples | Operational info and curated retrieval benchmark |
| GET, POST | /api/voice/status, /api/voice/warm, /api/voice/speak, /api/transcribe | Original voice services |

## Baseline constraints

Single-process local deployment. No OWASP assessment has been performed. No deliberately weakened controls. Ordinary authentication and owner scoping are required for the new multi-user functionality. The app retains its original citation validation, text-safe rendering and bounded inputs. Logging records event IDs and counts, not secrets or full user messages. No vulnerability dashboard or assessment instrumentation. Optional network features and dependency versions must be verified locally. API replies are complete JSON rather than token streams, matching the original application.
