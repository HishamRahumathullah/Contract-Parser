# Contract Parser

Production-grade legal document analysis platform.

## Setup

1. Copy `.env.example` to `.env` and fill in the missing keys (API keys for Groq, OpenRouter, OpenAI, Clerk, R2, Meilisearch).
2. Start the infrastructure:
   ```bash
   docker-compose up -d
   ```
3. Run the frontend:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Architecture
- Backend: FastAPI, Postgres, Meilisearch, SQLite queue.
- Frontend: React + Vite, Zustand, TanStack Query, PDF.js Web Worker.
