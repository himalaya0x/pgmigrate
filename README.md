# pgmigrate

Minimal PostgreSQL migration tool in a single file. No ORM, no framework — just SQL files and a version table.

## Install

```bash
pip install pgmigrate-cli
```

Or just copy the script:

```bash
curl -o pgmigrate.py https://raw.githubusercontent.com/himalaya0x/pgmigrate/master/pgmigrate.py
```

## Usage

```bash
# Create a new migration
pgmigrate new "add users table"
# Creates: migrations/001_add_users_table.sql

# Run pending migrations
pgmigrate up

# Show migration status
pgmigrate status

# Rollback last migration
pgmigrate down
```

## Migration Files

Each migration is a plain SQL file with `-- up` and `-- down` sections:

```sql
-- up
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX idx_users_email ON users(email);

-- down
DROP TABLE IF EXISTS users;
```

## Configuration

Set the database URL via environment variable:

```bash
export DATABASE_URL="postgresql://user:pass@localhost:5432/mydb"
pgmigrate up
```

Or pass it directly:

```bash
pgmigrate up --db "postgresql://user:pass@localhost:5432/mydb"
```

## How It Works

1. Migrations live in a `migrations/` directory as numbered SQL files
2. A `_migrations` table in your database tracks which have been applied
3. Migrations run in a transaction — if one fails, it rolls back cleanly
4. No magic, no DSL — just SQL

## License

MIT
