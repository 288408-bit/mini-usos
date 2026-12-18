from pathlib import Path

from . import models  # noqa: F401  bez tego create_all nie widzi tabel
from .database import Base, engine

SQL_DIR = Path(__file__).resolve().parent.parent / "db"
SQL_FILES = ["01_indexes.sql", "02_audit_triggers.sql", "03_rule_triggers.sql"]


def init_db():
    # najpierw tabele, potem indeksy i triggery z db/
    Base.metadata.create_all(bind=engine)

    # raw_connection bo w plikach sql jest znak %
    conn = engine.raw_connection()
    try:
        with conn.cursor() as cur:
            for name in SQL_FILES:
                cur.execute((SQL_DIR / name).read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()
