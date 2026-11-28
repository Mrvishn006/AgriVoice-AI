import logging
from sqlalchemy import Engine, inspect, text

logger = logging.getLogger(__name__)


def run_schema_migrations(engine: Engine) -> None:
    """
    Idempotently migrate existing SQLite/MySQL databases to include email columns
    on `users` alongside the new email/OTP/notification tables created by metadata.
    """
    inspector = inspect(engine)
    if not inspector.has_table("users"):
        return

    existing_cols = {col["name"] for col in inspector.get_columns("users")}
    dialect = engine.dialect.name

    with engine.begin() as conn:
        if "email" not in existing_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN email VARCHAR(255) NULL"))
            if dialect == "mysql":
                conn.execute(text("CREATE UNIQUE INDEX idx_users_email ON users (email)"))
            else:
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users (email)"))
            logger.info("Applied migration: added users.email")

        if "email_verified" not in existing_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT 0"))
            logger.info("Applied migration: added users.email_verified")

        if "email_verified_at" not in existing_cols:
            col_type = "DATETIME NULL"
            conn.execute(text(f"ALTER TABLE users ADD COLUMN email_verified_at {col_type}"))
            logger.info("Applied migration: added users.email_verified_at")

        if inspector.has_table("market_price_records"):
            m_cols = {col["name"] for col in inspector.get_columns("market_price_records")}
            if "grade" not in m_cols:
                conn.execute(text("ALTER TABLE market_price_records ADD COLUMN grade VARCHAR(60) NULL"))
            if "price_per_kg_inr" not in m_cols:
                conn.execute(text("ALTER TABLE market_price_records ADD COLUMN price_per_kg_inr DECIMAL(10, 2) NULL"))
            if "source_status" not in m_cols:
                conn.execute(text("ALTER TABLE market_price_records ADD COLUMN source_status VARCHAR(32) NOT NULL DEFAULT 'DEMO'"))
            if "record_hash" not in m_cols:
                conn.execute(text("ALTER TABLE market_price_records ADD COLUMN record_hash VARCHAR(64) NULL"))
                if dialect == "mysql":
                    conn.execute(text("CREATE INDEX idx_mandi_hash ON market_price_records (record_hash)"))
                else:
                    conn.execute(text("CREATE INDEX IF NOT EXISTS idx_mandi_hash ON market_price_records (record_hash)"))
