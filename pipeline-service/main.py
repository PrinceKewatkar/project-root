import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db, init_db
from models.customer import Customer
from services.ingestion import run_ingestion

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initialising database tables…")
    init_db()
    logger.info("Database ready.")
    yield


app = FastAPI(
    title="Customer Data Pipeline",
    description="Ingests customer data from Flask mock server into PostgreSQL.",
    version="1.0.0",
    lifespan=lifespan,
)


# ──────────────────────────────────────────────
# Health
# ──────────────────────────────────────────────

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "pipeline-service"}


# ──────────────────────────────────────────────
# Ingest
# ──────────────────────────────────────────────

@app.post("/api/ingest")
def ingest_customers(db: Session = Depends(get_db)):
    """
    Fetch all customers from the Flask mock server (auto-paginated)
    and upsert them into PostgreSQL.
    """
    try:
        result = run_ingestion(db)
        return result
    except Exception as exc:
        logger.exception("Ingestion failed")
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(exc)}")


# ──────────────────────────────────────────────
# Customers – list
# ──────────────────────────────────────────────

@app.get("/api/customers")
def list_customers(
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    limit: int = Query(10, ge=1, le=100, description="Records per page"),
    db: Session = Depends(get_db),
):
    total = db.query(Customer).count()
    offset = (page - 1) * limit
    customers = db.query(Customer).offset(offset).limit(limit).all()

    return {
        "data": [c.to_dict() for c in customers],
        "total": total,
        "page": page,
        "limit": limit,
    }


# ──────────────────────────────────────────────
# Customers – single
# ──────────────────────────────────────────────

@app.get("/api/customers/{customer_id}")
def get_customer(customer_id: str, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.customer_id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return {"data": customer.to_dict()}
