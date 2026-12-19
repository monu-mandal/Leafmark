# Verification checklist

## Automated
- `python -m unittest discover -s tests -v` from backend in local mode.
- `npm ci && npm run build` from frontend.
- GitHub Actions automatically runs both.

## Full stack
These involve services or external credentials rather than mocked/deterministic tests:
- Start Docker Compose, wait for health, ensure /api/health reports services and minilm.
- Search a scene with words different from the title; verify plausible results without claiming a fixed rank.
- Register two users and confirm private draft and cover are inaccessible to the other.
- Save/read a title on both accounts and save another on one. Inspect recommendations.
- Restart Compose without removing volumes; verify sessions, story and reading position persist.
- Enable Groq and test a streamed continuation; manually insert, edit, save and publish it.
- Enable Cloudflare Workers AI and test a generated cover; check private and public access after publishing.
- Test missing or invalid credentials; manual writing and uploads must remain available.
- Verify production TLS and secure cookie configuration before internet exposure.

## Limitations
The local test exercises the full application workflow but not remote providers or real neural retrieval. The complete Compose stack should be smoke-tested on your Docker host, and live-provider tests require your own API credentials and quota. No claim of reader satisfaction or benchmark accuracy is made.
