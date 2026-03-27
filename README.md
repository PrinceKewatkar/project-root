# Customer Data Pipeline

A three-service Docker Compose application that demonstrates a complete data pipeline:

```
Flask Mock Server  →  FastAPI Pipeline  →  PostgreSQL
      :5000               :8000               :5432
```

---

## Prerequisites

| Tool | Version |
|------|---------|
| Docker Desktop | Running |
| Docker Compose | v2+ |
| Python | 3.10+ (for local dev only) |

---

## Project Structure

```
project-root/
├── docker-compose.yml
├── README.md
├── mock-server/
│   ├── app.py                 # Flask REST API
│   ├── data/customers.json    # 22 seed customers
│   ├── Dockerfile
│   └── requirements.txt
└── pipeline-service/
    ├── main.py                # FastAPI application
    ├── database.py            # SQLAlchemy engine + session
    ├── models/
    │   └── customer.py        # Customer ORM model
    ├── services/
    │   └── ingestion.py       # Fetch + upsert logic
    ├── Dockerfile
    └── requirements.txt
```

---

## Quick Start

```bash
# 1. Clone / navigate to project root
cd project-root

# 2. Start all services
docker-compose up -d --build

# 3. Wait ~15 seconds for services to become healthy, then run your first ingest
curl -X POST http://localhost:8000/api/ingest
```

---

## API Reference

### Flask Mock Server (port 5000)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/customers?page=1&limit=10` | Paginated customer list |
| GET | `/api/customers/{id}` | Single customer by ID |

**List response format:**
```json
{
  "data": [...],
  "total": 22,
  "page": 1,
  "limit": 10
}
```

---

### FastAPI Pipeline (port 8000)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| POST | `/api/ingest` | Fetch all Flask data → upsert to PostgreSQL |
| GET | `/api/customers?page=1&limit=10` | Paginated results from DB |
| GET | `/api/customers/{id}` | Single customer from DB |
| GET | `/docs` | Interactive Swagger UI |

**Ingest response:**
```json
{ "status": "success", "records_processed": 22 }
```

---

## Test Commands

```bash
# Health checks
curl http://localhost:5000/api/health
curl http://localhost:8000/api/health

# Flask – paginated list
curl "http://localhost:5000/api/customers?page=1&limit=5"

# Flask – single customer
curl http://localhost:5000/api/customers/CUST-001

# Trigger ingestion
curl -X POST http://localhost:8000/api/ingest

# Pipeline – paginated list from DB
curl "http://localhost:8000/api/customers?page=1&limit=5"

# Pipeline – single customer from DB
curl http://localhost:8000/api/customers/CUST-001
```

---

## Stopping Services

```bash
docker-compose down          # stop containers
docker-compose down -v       # stop + remove postgres volume
```

---

## Design Notes

- **Upsert logic** – Uses PostgreSQL `INSERT … ON CONFLICT DO UPDATE`, so running `/api/ingest` multiple times is idempotent.
- **Auto-pagination** – The ingestion service loops through every page of the Flask API automatically, so adding more customers to `customers.json` requires no code changes.
- **Health checks** – `docker-compose` waits for Postgres to be ready before starting Flask, and waits for both Postgres and Flask before starting the pipeline service.
- **Interactive docs** – Visit `http://localhost:8000/docs` for the auto-generated Swagger UI.
