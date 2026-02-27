#!/usr/bin/env python3
"""Minimal PostgreSQL migration tool."""

import argparse
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

MIGRATIONS_DIR = "migrations"
MIGRATIONS_TABLE = "_migrations"


def get_connection(db_url):
    try:
        import psycopg2
    except ImportError:
        print("Error: psycopg2 is required. Install with: pip install psycopg2-binary")
        sys.exit(1)
    return psycopg2.connect(db_url)


def ensure_table(conn):
    with conn.cursor() as cur:
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS {MIGRATIONS_TABLE} (
                id SERIAL PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                applied_at TIMESTAMPTZ DEFAULT now()
            )
        """)
    conn.commit()


def get_applied(conn):
    with conn.cursor() as cur:
        cur.execute(f"SELECT name FROM {MIGRATIONS_TABLE} ORDER BY id")
        return {row[0] for row in cur.fetchall()}


def get_migration_files():
    path = Path(MIGRATIONS_DIR)
    if not path.exists():
        return []
    files = sorted(path.glob("*.sql"))
    return files


def parse_migration(filepath):
    content = filepath.read_text()
    up_match = re.search(r"--\s*up\s*\n(.*?)(?=--\s*down|\Z)", content, re.DOTALL | re.IGNORECASE)
    down_match = re.search(r"--\s*down\s*\n(.*)", content, re.DOTALL | re.IGNORECASE)
    up_sql = up_match.group(1).strip() if up_match else content.strip()
    down_sql = down_match.group(1).strip() if down_match else ""
    return up_sql, down_sql


def cmd_new(args):
    Path(MIGRATIONS_DIR).mkdir(exist_ok=True)
    existing = get_migration_files()
    next_num = len(existing) + 1
    slug = re.sub(r"[^\w]+", "_", args.name.lower()).strip("_")
    filename = f"{next_num:03d}_{slug}.sql"
    filepath = Path(MIGRATIONS_DIR) / filename

    filepath.write_text(f"-- up\n\n\n-- down\n\n")
    print(f"Created {filepath}")


def cmd_up(args):
    db_url = args.db or os.environ.get("DATABASE_URL")
    if not db_url:
        print("Error: set DATABASE_URL or use --db")
        sys.exit(1)

    conn = get_connection(db_url)
    ensure_table(conn)
    applied = get_applied(conn)
    files = get_migration_files()
    pending = [f for f in files if f.name not in applied]

    if not pending:
        print("No pending migrations.")
        return

    for filepath in pending:
        up_sql, _ = parse_migration(filepath)
        print(f"  Applying {filepath.name}...", end=" ")
        try:
            with conn.cursor() as cur:
                cur.execute(up_sql)
                cur.execute(
                    f"INSERT INTO {MIGRATIONS_TABLE} (name) VALUES (%s)",
                    (filepath.name,),
                )
            conn.commit()
            print("OK")
        except Exception as e:
            conn.rollback()
            print(f"FAILED: {e}")
            sys.exit(1)

    print(f"\nApplied {len(pending)} migration(s).")
    conn.close()


def cmd_down(args):
    db_url = args.db or os.environ.get("DATABASE_URL")
    if not db_url:
        print("Error: set DATABASE_URL or use --db")
        sys.exit(1)

    conn = get_connection(db_url)
    ensure_table(conn)
    applied = get_applied(conn)
    files = get_migration_files()
    applied_files = [f for f in files if f.name in applied]

    if not applied_files:
        print("Nothing to roll back.")
        return

    last = applied_files[-1]
    _, down_sql = parse_migration(last)

    if not down_sql:
        print(f"No down migration in {last.name}")
        sys.exit(1)

    print(f"  Rolling back {last.name}...", end=" ")
    try:
        with conn.cursor() as cur:
            cur.execute(down_sql)
            cur.execute(
                f"DELETE FROM {MIGRATIONS_TABLE} WHERE name = %s",
                (last.name,),
            )
        conn.commit()
        print("OK")
    except Exception as e:
        conn.rollback()
        print(f"FAILED: {e}")
        sys.exit(1)

    conn.close()


def cmd_status(args):
    db_url = args.db or os.environ.get("DATABASE_URL")
    if not db_url:
        print("Error: set DATABASE_URL or use --db")
        sys.exit(1)

    conn = get_connection(db_url)
    ensure_table(conn)
    applied = get_applied(conn)
    files = get_migration_files()

    if not files:
        print("No migration files found.")
        return

    for f in files:
        status = "applied" if f.name in applied else "pending"
        marker = "+" if status == "applied" else "-"
        print(f"  [{marker}] {f.name}")

    applied_count = sum(1 for f in files if f.name in applied)
    pending_count = len(files) - applied_count
    print(f"\n{applied_count} applied, {pending_count} pending")
    conn.close()


def main():
    parser = argparse.ArgumentParser(description="Minimal PostgreSQL migrations")
    parser.add_argument("--db", help="database URL")
    sub = parser.add_subparsers(dest="command")

    p_new = sub.add_parser("new", help="create a new migration")
    p_new.add_argument("name", help="migration name")

    sub.add_parser("up", help="apply pending migrations")
    sub.add_parser("down", help="rollback last migration")
    sub.add_parser("status", help="show migration status")

    args = parser.parse_args()

    commands = {"new": cmd_new, "up": cmd_up, "down": cmd_down, "status": cmd_status}
    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
