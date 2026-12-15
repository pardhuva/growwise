"""Idempotent backfill CLI for Phase 4 student intelligence from Phase 3 assessments."""

from app.db.session import SessionLocal
from app.services.intelligence_service import backfill_intelligence_from_assessments


def main() -> None:
    db = SessionLocal()
    try:
        synced = backfill_intelligence_from_assessments(db)
        db.commit()
        print(f"Backfilled intelligence for {synced} submitted assessment(s).")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
