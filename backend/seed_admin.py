#!/usr/bin/env python3
"""Seed script: creates a default admin user in book_db."""

import sys

import psycopg2
from passlib.context import CryptContext

DB_HOST = "localhost"
DB_PORT = 5433
DB_NAME = "book_db"
DB_USER = "libraryuser"
DB_PASS = "librarypass"

ADMIN_EMAIL = "admin@library.com"
ADMIN_NAME = "Admin"
ADMIN_PASSWORD = "admin123"
ADMIN_ROLE = "admin"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def main():
    password_hash = pwd_context.hash(ADMIN_PASSWORD)

    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
        )
        conn.autocommit = True
        cur = conn.cursor()

        # Check if admin already exists
        cur.execute("SELECT id FROM users WHERE email = %s", (ADMIN_EMAIL,))
        if cur.fetchone():
            print(f"Admin user '{ADMIN_EMAIL}' already exists. Skipping.")
        else:
            cur.execute(
                """
                INSERT INTO users (id, email, password_hash, name, role, is_active, created_at, updated_at)
                VALUES (gen_random_uuid(), %s, %s, %s, %s, true, NOW(), NOW())
                """,
                (ADMIN_EMAIL, password_hash, ADMIN_NAME, ADMIN_ROLE),
            )
            print(f"Admin user '{ADMIN_EMAIL}' created successfully.")

        cur.close()
        conn.close()
    except Exception as e:
        print(f"Warning: Seed script failed: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
