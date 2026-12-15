"""Import the bundled SQLite demo records into the DATABASE_URL database once."""
import os
import sqlite3
from pathlib import Path

from app import Inspection, app, db

source = Path(__file__).resolve().parent / "bridgecare.db"
target_url = os.environ.get("DATABASE_URL", "").strip()
if not target_url or "sqlite" in target_url:
    raise SystemExit("Set DATABASE_URL to the hosted Neon PostgreSQL connection string first.")
if not source.exists():
    raise SystemExit("bridgecare.db was not found beside this script.")

with sqlite3.connect(source) as old_db:
    old_db.row_factory = sqlite3.Row
    rows = old_db.execute("SELECT bridge_name, inspection_date, status, observations FROM inspections ORDER BY id").fetchall()

with app.app_context():
    existing = {(r.bridge_name.strip().lower(), r.inspection_date.isoformat(), r.observations or "") for r in Inspection.query.all()}
    imported = 0
    for row in rows:
        key = (row["bridge_name"].strip().lower(), row["inspection_date"], row["observations"] or "")
        if key in existing:
            continue
        old_status = (row["status"] or "In Progress").strip().lower()
        status = "Pending" if old_status in ("follow-up pending", "pending") else old_status.title()
        if status not in ("Reviewed", "Pending", "In Progress"):
            status = "In Progress"
        db.session.add(Inspection(
            bridge_name=row["bridge_name"],
            inspection_date=row["inspection_date"],
            priority="Medium",
            status=status,
            observations=row["observations"],
        ))
        existing.add(key)
        imported += 1
    db.session.commit()
    print(f"Import complete: {imported} new record(s) copied to Neon.")
