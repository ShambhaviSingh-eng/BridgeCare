import os
from datetime import date, datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import BigInteger, func, text
from sqlalchemy.exc import SQLAlchemyError

BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)

# Render supplies DATABASE_URL. Local runs use the bundled SQLite database.
database_url = os.environ.get("DATABASE_URL", "").strip()
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url or f"sqlite:///{BASE_DIR / 'bridgecare.db'}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}

db = SQLAlchemy(app)


class Inspection(db.Model):
    __tablename__ = "inspections"

    id = db.Column(BigInteger().with_variant(db.Integer, "sqlite"), primary_key=True, autoincrement=True)
    bridge_name = db.Column(db.String(255), nullable=False)
    inspection_date = db.Column(db.Date, nullable=False)
    priority = db.Column(db.String(10), nullable=True, default="Medium")
    status = db.Column(db.String(20), nullable=True, default="In Progress")
    inspector_name = db.Column(db.String(255), nullable=True)
    observations = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "bridge_name": self.bridge_name,
            "inspection_date": self.inspection_date.isoformat() if self.inspection_date else "",
            "priority": self.priority or "Medium",
            # The UI's friendly label maps to the production database's Pending value.
            "status": "Follow-up Pending" if self.status == "Pending" else (self.status or "In Progress"),
            "inspector_name": self.inspector_name or "",
            "observations": self.observations or "",
        }


def init_db():
    # Access Flask-SQLAlchemy only inside the application context.
    with app.app_context():
        # For local SQLite only. The hosted Neon schema is managed separately.
        if "sqlite" in db.engine.url.drivername:
            db.create_all()
            columns = {row[1] for row in db.session.execute(text("PRAGMA table_info(inspections)")).all()}
            if "priority" not in columns:
                db.session.execute(text("ALTER TABLE inspections ADD COLUMN priority VARCHAR(20) NOT NULL DEFAULT 'Medium'"))
            if "created_at" not in columns:
                db.session.execute(text("ALTER TABLE inspections ADD COLUMN created_at DATETIME"))
            if "inspector_name" not in columns:
                db.session.execute(text("ALTER TABLE inspections ADD COLUMN inspector_name VARCHAR(255)"))
            if "updated_at" not in columns:
                db.session.execute(text("ALTER TABLE inspections ADD COLUMN updated_at DATETIME"))
            db.session.commit()


def validate_inspection(payload):
    payload = payload if isinstance(payload, dict) else {}
    bridge_name = str(payload.get("bridge_name", "")).strip()
    inspection_date = str(payload.get("inspection_date", "")).strip()
    priority = str(payload.get("priority", "Medium")).strip()
    ui_status = str(payload.get("status", "In Progress")).strip()
    observations = str(payload.get("observations", "")).strip()
    inspector_name = str(payload.get("inspector_name", "")).strip()

    if not all((bridge_name, inspection_date, priority, ui_status, observations)):
        return None, "Please complete all required fields."
    if len(bridge_name) > 255 or len(inspector_name) > 255:
        return None, "Bridge and inspector names must be 255 characters or fewer."
    try:
        parsed_date = date.fromisoformat(inspection_date)
    except ValueError:
        return None, "Please enter a valid inspection date."
    if priority not in ("Low", "Medium", "High"):
        return None, "Please choose a valid priority."
    if ui_status not in ("Reviewed", "Follow-up Pending", "Pending", "In Progress"):
        return None, "Please choose a valid status."
    if len(observations) > 5000:
        return None, "Observations must be 5,000 characters or fewer."
    db_status = "Pending" if ui_status == "Follow-up Pending" else ui_status
    return {
        "bridge_name": bridge_name,
        "inspection_date": parsed_date,
        "priority": priority,
        "status": db_status,
        "inspector_name": inspector_name or None,
        "observations": observations,
    }, None


@app.get("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/<path:filename>")
def static_files(filename):
    if filename in {"style.css", "script.js", "manifest.json"}:
        return send_from_directory(BASE_DIR, filename)
    return jsonify({"error": "File not found."}), 404


@app.get("/api/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "connected"})
    except SQLAlchemyError:
        db.session.rollback()
        return jsonify({"status": "error", "database": "unavailable"}), 503


@app.get("/api/inspections")
def get_inspections():
    try:
        records = Inspection.query.order_by(Inspection.inspection_date.desc(), Inspection.id.desc()).all()
        return jsonify([record.to_dict() for record in records])
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Could not load inspection records")
        return jsonify({"error": "Could not load inspection records."}), 500


@app.post("/api/inspections")
def add_inspection():
    inspection, error = validate_inspection(request.get_json(silent=True))
    if error:
        return jsonify({"error": error}), 400
    try:
        record = Inspection(**inspection)
        db.session.add(record)
        db.session.commit()
        return jsonify({"message": "Inspection saved successfully.", "id": record.id}), 201
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Could not save inspection")
        return jsonify({"error": "Could not save the inspection. Please try again."}), 500


@app.put("/api/inspections/<int:inspection_id>")
def edit_inspection(inspection_id):
    inspection, error = validate_inspection(request.get_json(silent=True))
    if error:
        return jsonify({"error": error}), 400
    try:
        record = db.session.get(Inspection, inspection_id)
        if record is None:
            return jsonify({"error": "Inspection record not found."}), 404
        for key, value in inspection.items():
            setattr(record, key, value)
        record.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        return jsonify({"message": "Inspection updated successfully."})
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Could not update inspection")
        return jsonify({"error": "Could not update the inspection."}), 500


@app.delete("/api/inspections/<int:inspection_id>")
def delete_inspection(inspection_id):
    try:
        record = db.session.get(Inspection, inspection_id)
        if record is None:
            return jsonify({"error": "Inspection record not found."}), 404
        db.session.delete(record)
        db.session.commit()
        return jsonify({"message": "Inspection deleted successfully."})
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Could not delete inspection")
        return jsonify({"error": "Could not delete the inspection."}), 500


@app.get("/api/dashboard")
def dashboard():
    try:
        records = Inspection.query.all()
        defects = ("crack", "corrosion", "damage", "damaged", "rust", "erosion", "fracture", "deterioration", "seepage")
        reported_defects = sum(1 for record in records if any(word in (record.observations or "").lower() for word in defects))
        pending_statuses = ("Pending", "Follow-up Pending")
        return jsonify({
            "total_bridges": db.session.query(func.count(func.distinct(func.lower(func.trim(Inspection.bridge_name))))).scalar() or 0,
            "inspections_recorded": len(records),
            "reported_defects": reported_defects,
            "repairs_pending": sum(1 for record in records if record.status in pending_statuses),
            "reviewed": sum(1 for record in records if record.status == "Reviewed"),
        })
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception("Could not load dashboard")
        return jsonify({"error": "Could not load dashboard statistics."}), 500


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
