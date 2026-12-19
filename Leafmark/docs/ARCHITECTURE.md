# Architecture

```mermaid
flowchart LR
    U[Browser] <-->|HTTP / HTTPS| N[Next.js / React]
    N <-->|Same-origin API proxy| A[FastAPI]
    A <-->|Metadata & reading history| P[(PostgreSQL)]
    A <-->|Session tokens & rate limits| R[(Redis)]
    A <-->|Encrypted binary objects| M[(MinIO)]
    A --> F[FastEmbed / MiniLM]
    F --> Q[(Qdrant)]
    A <-->|Optional streamed suggestions| G[Groq]
    A <-->|Optional generated cover| C[Cloudflare Workers AI]
```

## Data model

- **users**: UUID, unique normalized email, display name, salted PBKDF2-HMAC-SHA256 password hash and registration timestamp.
- **books**: UUID, owner (null for seeds), title, author, genre, description, encrypted object keys, cover style, draft/published status and timestamps. Contents are JSON arrays of chapter title/text, encrypted separately from SQL metadata.
- **shelf**: unique user/book pair, save timestamp.
- **progress**: unique user/book pair, zero-based chapter, normalized scroll position, last update.
- **sessions**: local development only; Redis uses hashes of randomly generated bearer tokens with a seven-day TTL.
- **embeddings**: local development only. In Compose, Qdrant holds 384-dimensional vectors keyed by book UUID.

The API is the only path to data. Passwords are not logged or returned. Session tokens are sent via HttpOnly, SameSite=Lax cookies and hashed in storage. Mutating endpoints require a custom request header and the application does not allow cross-origin API requests. The backend checks ownership for every private draft and cover operation. Private drafts do not participate in public vector queries. In Compose the object bucket remains private. SQL metadata (including titles/descriptions), database records, and search vectors are not application-layer encrypted; deploy storage encryption and access control where required.

Each manuscript or uploaded/generated cover is AES-256-GCM protected with an independent random nonce and its object ID as associated data. The encryption key is generated once per installation and must be preserved. New manuscript versions receive new object keys. Obsolete encrypted objects are retained to avoid races with concurrent reads; this MVP does not implement garbage collection or secure physical deletion. Deleting a draft removes its metadata and access, not every historical encrypted version. A production deployment must add reference-aware retention/deletion and backups, and coordinate publication with durable transactions/outbox if scaling to multiple API workers.

## Request flow

1. Search: validate query and optional genre → fetch published SQL records → encode query → Qdrant cosine retrieval filtered to published IDs → add exact-text bonuses → return ranked cards.
2. Publishing: owner saves a complete manuscript → explicit publish request → validate nonempty metadata/chapters → compute and upsert book vector → switch SQL status to published. If index creation fails the book stays private. Startup reconciles published vectors.
3. Reading: fetch allowed published book → decrypt manuscript → display chapter → update per-user chapter and scroll percentage.
4. Suggestions: compute content similarity from the reader's history; combine with Jaccard-weighted votes from other reader histories. Exclude seen books.
5. Optional AI: author sends an explicit writing or artwork prompt; the server authenticates, limits calls, contacts the configured provider; author reviews text before inserting. Generated artwork is stored on the private draft until publishing.

## HTTP API (same origin via Next.js)

All mutations use `X-Leafmark: 1`; send JSON except the cover upload (multipart form). Sign-in cookies are automatically included by the browser.

| Method | Path | Access |
| --- | --- | --- |
| GET | /api/health, /api/config | Public |
| GET | /api/me | Current user or null |
| POST | /api/auth/signup, /api/auth/login, /api/auth/logout | Public/session |
| GET | /api/books?q=...&genre=...&sort=recent | Published only |
| GET | /api/books/{id}, /api/books/{id}/cover | Published or owner |
| GET | /api/shelf, /api/continue, /api/recommendations | Signed in |
| PUT / DELETE | /api/books/{id}/save | Signed in |
| PUT | /api/books/{id}/progress | Signed in |
| GET / POST | /api/drafts | Signed in |
| PUT / DELETE | /api/drafts/{id} | Draft owner |
| POST | /api/drafts/{id}/cover | Draft owner |
| POST | /api/drafts/{id}/generate-cover | Draft owner, configured Cloudflare key |
| POST | /api/drafts/{id}/writing | Draft owner, configured Groq key (streaming plain text) |
| POST | /api/drafts/{id}/publish | Draft owner |

Direct backend OpenAPI docs are at `http://127.0.0.1:8000/docs` in local development. The Compose backend port is intentionally private.
