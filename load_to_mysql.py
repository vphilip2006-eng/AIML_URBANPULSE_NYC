"""
Urban Pulse - load the cleaned NYC 311 CSV into MySQL.

Workflow (as the project asks):
  CSV -> staging table -> validate row count -> publish as service_requests

Run:   python load_to_mysql.py
You will be asked for your MySQL root password (or set MYSQL_PASSWORD).
"""
import os
import sys
import getpass

import pandas as pd
from sqlalchemy import create_engine, text

CSV_FILE = os.environ.get("CSV_FILE", "nyc311_clean_final.csv")
DB_NAME = os.environ.get("MYSQL_DB", "urban_pulse_db")
USER = os.environ.get("MYSQL_USER", "root")
HOST = os.environ.get("MYSQL_HOST", "localhost")
PORT = os.environ.get("MYSQL_PORT", "3306")
PASSWORD = os.environ.get("MYSQL_PASSWORD") or getpass.getpass("MySQL password: ")

# Columns to store (only the ones that exist in the CSV are used)
WANTED = [
    "unique_key", "created_date", "closed_date", "due_date",
    "agency", "agency_name", "complaint_type", "descriptor",
    "location_type", "incident_zip", "city", "borough", "status",
    "latitude", "longitude",
    "resolution_hours", "is_closed", "invalid_dates", "invalid_coords",
    "created_year", "created_month", "created_weekday", "created_hour",
]

print("Reading", CSV_FILE)
df = pd.read_csv(CSV_FILE, low_memory=False)
cols = [c for c in WANTED if c in df.columns]
df = df[cols].copy()

for c in ["created_date", "closed_date", "due_date"]:
    if c in df.columns:
        df[c] = pd.to_datetime(df[c], errors="coerce")
for c in ["is_closed", "invalid_dates", "invalid_coords"]:
    if c in df.columns:
        df[c] = df[c].astype(bool).astype(int)

csv_rows = len(df)
print("Rows to load:", csv_rows, "| columns:", len(cols))

# 1) create the database if needed
server = create_engine(f"mysql+pymysql://{USER}:{PASSWORD}@{HOST}:{PORT}/")
with server.begin() as conn:
    conn.execute(text(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}"))

engine = create_engine(f"mysql+pymysql://{USER}:{PASSWORD}@{HOST}:{PORT}/{DB_NAME}")

# 2) column types
from sqlalchemy import types as T
dtype = {}
for c in cols:
    if c == "unique_key":
        dtype[c] = T.BigInteger()
    elif c in ("created_date", "closed_date", "due_date"):
        dtype[c] = T.DateTime()
    elif c in ("latitude", "longitude", "resolution_hours"):
        dtype[c] = T.Float(53)
    elif c in ("is_closed", "invalid_dates", "invalid_coords"):
        dtype[c] = T.SmallInteger()
    elif c in ("created_year", "created_month", "created_hour"):
        dtype[c] = T.Integer()
    else:
        dtype[c] = T.String(255)

# 3) load into the staging table in batches
with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS service_requests_stage"))

df.to_sql("service_requests_stage", engine, if_exists="replace", index=False,
          dtype=dtype, chunksize=5000, method="multi")

# 4) validate the staged load
with engine.connect() as conn:
    staged = conn.execute(text("SELECT COUNT(*) FROM service_requests_stage")).scalar()
    distinct = conn.execute(text("SELECT COUNT(DISTINCT unique_key) FROM service_requests_stage")).scalar()
print("CSV rows:", csv_rows, "| staged rows:", staged, "| distinct unique_key:", distinct)
if staged != csv_rows:
    print("Row counts do not match. Not publishing the table.")
    sys.exit(1)

# 5) publish
with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS service_requests"))
    conn.execute(text("RENAME TABLE service_requests_stage TO service_requests"))
    conn.execute(text("ALTER TABLE service_requests ADD PRIMARY KEY (unique_key)"))

with engine.connect() as conn:
    final = conn.execute(text("SELECT COUNT(*) FROM service_requests")).scalar()
    sample = conn.execute(text("SELECT unique_key, created_date, agency, borough, status "
                               "FROM service_requests LIMIT 3")).fetchall()
print("Published service_requests rows:", final)
print("Sample records:")
for row in sample:
    print(row)
print("Done.")
