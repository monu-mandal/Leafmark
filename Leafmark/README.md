# Leafmark

**E-book management system — discover books by remembering a scene, not a title.**

Leafmark is a runnable, repository-ready implementation of the Project-I presentation. Readers can explore original demo fiction, search by natural-language descriptions, manage their personal shelf, resume at a saved chapter and scroll position, and discover recommendations. Authors can draft chapters, add artwork, optionally request AI suggestions, and explicitly publish a story to the public catalog.

> The source repository is a reconstruction from the supplied presentation, not a copy of the original working repository. The demo manuscripts are newly written examples, not previously published books.

## Quick start (recommended: complete stack)

Requirements: Docker Desktop (Windows/macOS) or Docker Engine with Compose v2 (Linux), internet for the first dependency/model download, and approximately 6–8 GB of available RAM. No AI API key is required for search, reading, writing, covers uploaded from your device, or publication.

### Windows

1. Extract the ZIP or clone this repository.
2. Start Docker Desktop; ensure Linux containers are enabled.
3. Double-click **Start-Windows.bat**. It generates a private `.env` on the first run and builds the services.
4. Open **http://127.0.0.1:3000** when startup completes.

### Linux/macOS

```bash
chmod +x start.sh
./start.sh
```

Or manually (also works in a terminal on Windows with Python installed):

```bash
python scripts/setup_env.py
docker compose up -d --build
docker compose ps
```

Initial startup may take several minutes: FastEmbed downloads the MiniLM model. Only the web application is exposed, bound to the loopback interface. Check startup issues with:

```bash
docker compose logs -f api
docker compose logs -f web
```

To stop without deleting data: `docker compose down`. **Do not** add `-v` unless you intentionally want to erase databases, files, sessions, and model cache. Back up your private `.env` (especially the encryption key); losing the key makes encrypted manuscripts and cover files unreadable.

### Lightweight local development (no Docker)

This mode requires Python 3.12+ and Node.js 22+. It replaces PostgreSQL with SQLite, MinIO with local encrypted files, Redis sessions with SQLite, and Qdrant/MiniLM with a deterministic keyword-vector demonstration. It is not a true semantic or hosted production installation.

Terminal 1:

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements-local.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2:

```bash
cd frontend
npm ci
npm run dev
```

Visit http://localhost:3000. The Next.js API proxy defaults to the backend at `http://127.0.0.1:8000`. Data is saved in `backend/data/`. Local mode can use real FastEmbed with `pip install -r requirements.txt` and the backend environment variable `EMBEDDING_MODE=minilm`; start with a fresh database or restart to rebuild vectors. The model download still requires internet.

## Technology stack

| Layer | Complete Docker stack | Lightweight local mode |
| --- | --- | --- |
| Web application | Next.js/React, Lucide icons | Same |
| HTTP API | Python/FastAPI | Same |
| Records | PostgreSQL 16 | SQLite |
| Sessions and rate limits | Redis | SQLite and in-process rate limit |
| File storage | MinIO + AES-256-GCM | Encrypted local files |
| Retrieval | Qdrant cosine index + MiniLM fast embeddings (384 dimensions) | Hashed keyword vectors |
| AI writing | Optional Groq streamed chat completions | Same when configured |
| AI cover generation | Optional Cloudflare Workers AI FLUX | Same when configured |

## Demonstration walkthrough

1. **Discover:** Search for `A mysterious journey through snowy mountains`. Check the matches (including *A Map of Rain* and *A Second Sunrise*). Open a result to verify the story, rather than treating the similarity score as proof.
2. **Account:** Create an account using your own test email and a password of at least 8 characters. The app does not send email or verify addresses.
3. **My Shelf:** Bookmark a book, navigate to My Shelf, and open it. Navigate chapters or scroll; signed-in readers can save their position, which persists across sessions.
4. **Recommendations:** Save/read books. Return to Discover for hybrid suggestions. Create a second test account and save overlapping books to see the collaborative signal.
5. **Author Studio:** Select New story, enter a title/genre/description, write chapters, add artwork, and save your private draft. Another account cannot access its text or cover.
6. **AI assistance:** Configure optional provider keys as described below. Send a writing prompt, review the streamed text, and explicitly insert it if useful. Generate or upload a cover.
7. **Publish:** Select Publish. The app indexes the manuscript, sets its public status, and makes it available in searches. Published books are read-only in this version.

## Optional AI providers

Edit the generated root `.env` (never commit it):

```dotenv
GROQ_API_KEY=your_key
GROQ_MODEL=llama-3.3-70b-versatile
CLOUDFLARE_ACCOUNT_ID=your_account_id
CLOUDFLARE_API_TOKEN=your_workers_ai_token
```

Restart the service: `docker compose up -d --force-recreate api`. Groq's [text generation documentation](https://console.groq.com/docs/text-chat) describes streaming and current model choices; the [Workers AI FLUX model documentation](https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/) describes text-to-image requests. Provider models, quotas, policies and pricing may change. Keys stay on the backend and are never bundled into browser JavaScript. The author's excerpt and prompt leave Leafmark only when requesting AI text; the image prompt is sent only when requesting AI art. Review provider data policies before sending private material. Manual editing, publishing, and uploaded covers remain usable without keys.

For local mode, set these variables in the shell before starting Uvicorn (the root Compose `.env` is not automatically loaded by the local Python process).

## How search and recommendations work

- Passages: split chapter text into overlapping windows of 150 words with 30-word overlap. Metadata includes title, author, genre and description.
- MiniLM: create normalized 384-dimensional vectors using [FastEmbed](https://qdrant.github.io/fastembed/examples/Supported_Models/). The book vector is the normalized weighted combination of the metadata vector (35%) and mean passage vector (65%).
- Qdrant: index only published books (SQL publication status is authoritative). Rank candidates by cosine similarity, adding an exact title/phrase or token-match bonus. A score is a ranking value, **not a percentage confidence**.
- Hybrid recommendations: average vectors from the signed-in reader's saved/read books. Use Jaccard similarity between each reader's implicit-feedback history and other readers' histories to compute normalized neighbor votes. Score each unseen published book as `0.65 * max(0, cosine) + 0.35 * collaborative_vote`.
- Cold start: display recent books when the user has no history. Exclude already saved/read titles from personalised recommendations.

The weights are transparent implementation choices, not an empirically validated optimum. The illustrative ranking in the presentation is not reproduced as measured results. The automated ranking test checks that collaborative votes break an equal-similarity tie. A real held-out top-5 evaluation with users is future work.

## GitHub: upload the repository

Unzip the archive, enter the `Leafmark` folder, and create an empty repository named `Leafmark` on GitHub (do not pre-initialize it):

```bash
git init
git add .
git commit -m "Initial Leafmark implementation"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/Leafmark.git
git push -u origin main
```

Replace YOUR-USERNAME with your actual GitHub username. GitHub may ask you to authenticate. The included GitHub Actions workflow builds the Next.js frontend and executes backend tests on push and pull request. The `.gitignore` excludes local secrets, storage and build dependencies.

## Hosting a live website

GitHub hosts the **source code**, not these running server containers. GitHub Pages cannot run FastAPI, PostgreSQL, Redis, MinIO, Qdrant or the Next.js server proxy.

A practical deployment is a Linux VPS with Docker Compose and a domain name:

1. Clone the GitHub repository onto the server; install Docker and Compose.
2. Run `python3 scripts/setup_env.py`, then add optional provider keys to `.env`.
3. Set `SECURE_COOKIE=true` before a public HTTPS deployment. Start the stack with `docker compose up -d --build`.
4. Place a TLS reverse proxy (Caddy or Nginx) on the host, forwarding your domain to `127.0.0.1:3000`. No database or object-store ports should be public.
5. Example Caddyfile, after pointing your domain's DNS at the VPS:

   ```caddyfile
   leafmark.example.com {
       reverse_proxy 127.0.0.1:3000
   }
   ```

6. Back up the named PostgreSQL, MinIO, Qdrant, and Redis volumes and the encryption key separately. Update dependencies and images and test your restore procedure.

This is a functional academic MVP, not a hardened multi-tenant publishing platform. Before public use, add email verification/password reset, abuse monitoring and moderation, stronger per-account quotas, durable audit/cleanup jobs, migrations, asset retention policies, and privacy/terms notices. Use one API worker/replica in this version. The model cache, data volumes and provider accounts require hosting resources and potentially costs. See [architecture](docs/ARCHITECTURE.md) for details.

## Tests

```bash
cd backend
python -m unittest discover -s tests -v
cd ../frontend
npm ci
npm run build
```

The API integration test uses a temporary directory and local hash mode, and checks scene search, authenticated shelf and progress, private draft and artwork isolation, encryption at rest, publication, search visibility, logout/re-login, and the hybrid tie-breaking math. It also checks missing key behaviour for Groq. For the full Docker smoke test, use the walkthrough above and verify `/api/health` reports `"mode":"services","embedding":"minilm"`.

## Project structure

```text
Leafmark/
  frontend/          Next.js application and same-origin API proxy
  backend/           FastAPI, storage, retrieval, auth, seeds, tests
  scripts/           Local secret generation scripts
  docs/              Architecture and API reference
  .github/workflows/  CI workflow
  compose.yaml       Six-service deployment
  Start-Windows.bat  Windows launcher
  start.sh           Linux/macOS launcher
  .env.example       Configuration template (non-secret)
```

## Credits

Based on the user-supplied *Leafmark — E-Book Management System*, Project-I presentation (B.Tech CSE AI & ML, December 2026). Selected cover artwork and the hero illustration come from that presentation; other books use original typographic cover designs. Verify that your project team has rights to publicly distribute the supplied artwork before publishing the repository. All example manuscripts are original short demo text created for this implementation. The application uses third-party open-source libraries under their respective licences.

References: Reimers & Gurevych (2019), [Sentence-BERT](https://arxiv.org/abs/1908.10084); Burke (2002), *Hybrid Recommender Systems*; [Qdrant](https://github.com/qdrant/qdrant); [FastEmbed](https://github.com/qdrant/fastembed).
