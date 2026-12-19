"""Tiny versioned SQL migration runner. No external framework needed at this scale."""

from pathlib import Path

from .db import get_pool

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def run_migrations() -> list[str]:
    applied: list[str] = []
    with get_pool().connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    filename TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
                """
            )
            cur.execute("SELECT filename FROM schema_migrations")
            already_applied = {row["filename"] for row in cur.fetchall()}

        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name in already_applied:
                continue
            with conn.cursor() as cur:
                # psycopg3 executes one statement per call (extended protocol),
                # unlike psycopg2 -- split the file on ';' and run each piece.
                for statement in path.read_text().split(";"):
                    statement = statement.strip()
                    if statement:
                        cur.execute(statement)
                cur.execute(
                    "INSERT INTO schema_migrations (filename) VALUES (%s)", (path.name,)
                )
            applied.append(path.name)
    return applied


if __name__ == "__main__":
    for name in run_migrations():
        print(f"applied {name}")
