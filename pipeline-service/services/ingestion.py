import os
import httpx
import logging
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert

from models.customer import Customer

logger = logging.getLogger(__name__)

FLASK_BASE_URL = os.getenv("FLASK_BASE_URL", "http://mock-server:5000")
INGEST_PAGE_LIMIT = int(os.getenv("INGEST_PAGE_LIMIT", 100))


def parse_date(value: str | None):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def parse_datetime(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def fetch_all_customers() -> list[dict]:
    """Fetch every customer from the Flask mock server, handling pagination."""
    all_customers = []
    page = 1

    with httpx.Client(timeout=30.0) as client:
        while True:
            url = f"{FLASK_BASE_URL}/api/customers"
            params = {"page": page, "limit": INGEST_PAGE_LIMIT}

            logger.info(f"Fetching page {page} from Flask ({url})")
            response = client.get(url, params=params)
            response.raise_for_status()

            payload = response.json()
            data = payload.get("data", [])
            total = payload.get("total", 0)

            all_customers.extend(data)
            logger.info(f"Fetched {len(data)} records (total so far: {len(all_customers)}/{total})")

            if len(all_customers) >= total or len(data) == 0:
                break

            page += 1

    return all_customers


def upsert_customers(db: Session, records: list[dict]) -> int:
    """
    Upsert customer records into PostgreSQL.
    Uses INSERT … ON CONFLICT DO UPDATE (PostgreSQL native upsert).
    Returns the number of records processed.
    """
    if not records:
        return 0

    rows = []
    for r in records:
        rows.append({
            "customer_id": r.get("customer_id"),
            "first_name": r.get("first_name"),
            "last_name": r.get("last_name"),
            "email": r.get("email"),
            "phone": r.get("phone"),
            "address": r.get("address"),
            "date_of_birth": parse_date(r.get("date_of_birth")),
            "account_balance": Decimal(str(r["account_balance"])) if r.get("account_balance") is not None else None,
            "created_at": parse_datetime(r.get("created_at")),
        })

    stmt = insert(Customer).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=["customer_id"],
        set_={
            "first_name": stmt.excluded.first_name,
            "last_name": stmt.excluded.last_name,
            "email": stmt.excluded.email,
            "phone": stmt.excluded.phone,
            "address": stmt.excluded.address,
            "date_of_birth": stmt.excluded.date_of_birth,
            "account_balance": stmt.excluded.account_balance,
            "created_at": stmt.excluded.created_at,
        },
    )
    db.execute(stmt)
    db.commit()
    return len(rows)


def run_ingestion(db: Session) -> dict:
    """Full pipeline: fetch from Flask → upsert into PostgreSQL."""
    logger.info("Starting ingestion pipeline…")
    customers = fetch_all_customers()
    count = upsert_customers(db, customers)
    logger.info(f"Ingestion complete. {count} records processed.")
    return {"status": "success", "records_processed": count}
