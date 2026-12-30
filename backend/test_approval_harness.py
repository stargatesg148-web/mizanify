"""Isolated approval test harness (MT-005D). Aborts if DB is not test_isolated.db."""
import os
import sys

DB_URL = os.environ.get("DATABASE_URL", "")
if "test_isolated.db" not in DB_URL:
    print("ABORT: DATABASE_URL must point to test_isolated.db")
    sys.exit(1)

print("DB URL OK:", DB_URL)
print("Harness ready. Add test cases as needed.")
