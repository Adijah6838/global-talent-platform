# Global Talent Intelligence Platform

Full-stack recruitment platform with an explainable weighted matching engine.

## Stack
- **Frontend**: React + TypeScript + Vite
- **Backend**: Python FastAPI
- **Database**: PostgreSQL 16
- **Testing**: Pytest (9/9 passing)

## Matching Engine
Calculates a weighted score based on skills coverage and experience fit.
Returns a JSON explanation with matched/missing skills and weights used.

## Setup
1. Create DB: `psql -U postgres -c 'CREATE DATABASE talent_dev;'`
2. Run migrations in `database/migrations/`
3. Backend: `cd backend && uvicorn main:app --port 8000`
4. Frontend: `cd frontend && npm run dev`

## Tests
`pytest tests/ -v` (9 tests covering auth, RBAC, matching, and analytics)
