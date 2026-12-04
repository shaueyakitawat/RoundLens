# RoundLens Frontend

Next.js App Router spectator companion for the RoundLens FastAPI backend.

## Local Development

```bash
cp ../.env.example .env.local
# Ensure NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 locally
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) while running the FastAPI backend on `http://127.0.0.1:8000`.

## Production Build & Deployment (Vercel)

- **Root Directory:** `frontend`
- **Install Command:** `npm ci`
- **Build Command:** `npm run build`
- **Required Environment Variable:** `NEXT_PUBLIC_API_BASE_URL=<deployed Render HTTPS backend URL>`

Non-localhost production origins never silently fall back to `localhost` or `127.0.0.1`.

## Verification Commands

```bash
npm run typecheck    # Strict TypeScript check
npm run lint         # ESLint check
npm test             # Vitest unit, hook, and UI tests
npm run build        # Production build
npm run test:e2e     # Playwright Chromium E2E tests (requires local backend on :8000 and frontend on :3000)
```
