# Community Library Policy RAG - Application Flow

This document explains how the application converts a library policy PDF into grounded answers through a React interface and a FastAPI RAG backend.

## 1. High-level architecture

```mermaid
flowchart LR
    U[React browser UI] -->|POST /api/ask| A[FastAPI app]
    U -->|GET /api/health| A
    A -->|Load document| I[PDF ingestion]
    I -->|DocumentChunk objects| R[Policy retriever]
    R -->|Gemini query embedding| G[Gemini Embeddings API]
    R -->|Similarity search| C[(ChromaDB)]
    R -->|Relevant chunks| RAG[PolicyRAG]
    RAG -->|Prompt and context| GM[Gemini Generative API]
    GM -->|Generated answer| RAG
    RAG -->|Answer, sources, mode, detail| A
    A -->|JSON response| U
```

## 2. Application startup flow

```mermaid
sequenceDiagram
    actor User
    participant React as React UI
    participant FastAPI as FastAPI
    participant Ingest as ingest.py
    participant Retriever as retrieval.py
    participant Chroma as ChromaDB

    User->>React: Open http://127.0.0.1:8000
    React->>FastAPI: GET /api/health
    FastAPI->>Ingest: load_policy_chunks(pdf_path)
    Ingest->>Ingest: Open PDF and extract pages
    Ingest->>Ingest: Detect policy sections
    Ingest->>Ingest: Split sections into chunks
    FastAPI->>Retriever: Create PolicyRetriever(chunks)
    Retriever->>Chroma: Open persistent collection
    Retriever->>Chroma: Create missing embeddings
    FastAPI-->>React: {"status":"ok","provider":"gemini"}
```

The startup object is cached in the FastAPI process:

- `PDF_PATH` points to `data/community_library_policy_document.pdf`.
- `PolicyRAG` is created once and reused for later questions.
- ChromaDB data is stored in `chroma_db/`.

## 3. PDF ingestion flow

The ingestion code is in [backend/src/ingest.py](backend/src/ingest.py).

```mermaid
flowchart TD
    P[Policy PDF] --> E[extract_pages]
    E --> C[Clean PDF text]
    C --> S[split_into_sections]
    S -->|Find named section headings| H[Policy section]
    H --> CH[chunk_document]
    CH -->|Split every 260 words| DC[DocumentChunk]
    DC --> ID[section-page-start-word-count ID]
```

### DocumentChunk fields

Each chunk contains:

- `text`: Extracted policy text.
- `section`: Section name, such as `Library Schedule and Facilities`.
- `page`: First page on which the section appears.
- `chunk_id`: Stable identifier used as the ChromaDB record ID.

### Recognized sections

The ingestion module recognizes these policy sections:

1. Introduction
2. Library Schedule and Facilities
3. Membership Administration
4. Collection and Lending Policy
5. Returns, Overdue Materials, and Damage
6. Public Computer Use
7. Learning Programs and Community Events
8. Conduct and Care of Facilities
9. Assistance and Policy Enquiries

## 4. Question flow

```mermaid
sequenceDiagram
    actor User
    participant React as React UI
    participant API as FastAPI /api/ask
    participant RAG as PolicyRAG
    participant Retriever as PolicyRetriever
    participant Gemini as Gemini APIs
    participant Chroma as ChromaDB

    User->>React: Enter a policy question
    React->>React: Add user message to chat
    React->>API: POST /api/ask {"question":"..."}
    API->>RAG: ask(question)
    RAG->>Retriever: retrieve(question, top_k=4)
    Retriever->>Gemini: Create query embedding
    Gemini-->>Retriever: Query embedding vector
    Retriever->>Chroma: Search nearest document vectors
    Chroma-->>Retriever: Chunk IDs
    Retriever-->>RAG: Relevant DocumentChunk objects
    RAG->>RAG: Combine chunks as prompt context
    RAG->>Gemini: Generate answer from question and context
    Gemini-->>RAG: Answer text
    RAG-->>API: RAGAnswer
    API-->>React: JSON answer and source list
    React->>React: Render answer, citations, or error
```

## 5. Vector indexing flow

The retriever is implemented in [backend/src/retrieval.py](backend/src/retrieval.py).

```mermaid
flowchart TD
    A[Document chunks] --> B[Create search text]
    B --> C[section name plus chunk text]
    C --> D[Gemini embedding API]
    D --> E[Embedding vector]
    E --> F[Upsert into ChromaDB collection]
    F --> G[community_library_policy collection]

    Q[User question] --> QE[Gemini query embedding]
    QE -->|taskType RETRIEVAL_QUERY| QS[Cosine similarity search]
    G --> QS
    QS --> T[Top 4 matching chunks]
```

The index uses:

- Collection: `community_library_policy`
- Distance metric: cosine similarity
- Document task type: `RETRIEVAL_DOCUMENT`
- Query task type: `RETRIEVAL_QUERY`
- Default retrieval size: 4 chunks

Document embeddings are reused because `_ensure_index()` only creates missing records. It compares the collection count against the number of document chunks.

## 6. Answer generation flow

The answer service is implemented in [backend/src/rag.py](backend/src/rag.py).

```mermaid
flowchart TD
    Q[Question] --> R[Retrieve relevant chunks]
    R -->|No matches| N[No-retrieval response]
    R -->|Matches found| C[Build context with source citations]
    C --> K{GEMINI_API_KEY configured?}
    K -->|No| NK[Gemini-not-configured response]
    K -->|Yes| G[Call Gemini generateContent]
    G -->|Success| A[Grounded answer]
    G -->|API failure| F[Fallback answer with detail]
    A --> S[Deduplicate cited sources]
    S --> O[RAGAnswer JSON]
```

The Gemini prompt instructs the model to:

- Use only the provided policy context.
- State that the information is not specified when the context does not contain an answer.
- Keep the response concise and factual.
- Use temperature `0` for deterministic output.

The response includes:

| Field | Purpose |
|---|---|
| `answer` | Text presented in the React chat |
| `sources` | Deduplicated section and page citations |
| `mode` | Provider or fallback mode |
| `detail` | Optional diagnostic information |

## 7. React UI flow

The interface is implemented in [frontend/src/main.jsx](frontend/src/main.jsx).

```mermaid
flowchart TD
    O[App component mounts] --> H[GET /api/health]
    H --> ST[Update Policy ready or Connecting status]
    O --> W[Render welcome message]
    W --> C{User action}
    C -->|Type question| I[Update input state]
    C -->|Choose suggested question| SQ[Submit suggested question]
    C -->|Click New conversation| NC[Reset messages]
    I -->|Submit form| S[Submit question]
    SQ --> S
    S --> UM[Append user message]
    UM --> L[Show typing state]
    L --> AP[POST /api/ask]
    AP -->|Success| AM[Append assistant answer]
    AM --> SRC[Render referenced sources]
    AP -->|Failure| ER[Render error message]
    SRC --> END[Scroll conversation to latest message]
    ER --> END
```

## 8. API flow

The backend is implemented in [backend/app.py](backend/app.py).

### Health endpoint

```http
GET /api/health
```

Returns:

```json
{
  "status": "ok",
  "provider": "gemini"
}
```

It initializes the RAG service and reports an error if the PDF or configuration cannot be loaded.

### Question endpoint

```http
POST /api/ask
Content-Type: application/json

{
  "question": "What are the library opening hours?"
}
```

Example response:

```json
{
  "answer": "The library operates from Monday through Saturday between 9:00 AM and 6:00 PM.",
  "sources": [
    "Library Schedule and Facilities (page 1)"
  ],
  "mode": "gemini",
  "detail": ""
}
```

## 9. Local development flow

```mermaid
flowchart LR
    T1[Terminal 1 - FastAPI] -->|Port 8000| API[Backend and production React build]
    T2[Terminal 2 - Vite] -->|Port 5173| UI[React development server]
    UI -->|Proxy /api requests| API
```

### Production-style local run

```powershell
cd frontend
npm.cmd run build
cd ..
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

### React development run

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm.cmd run dev
```

Open `http://localhost:5173`.
