"""
Urban Pulse - run every query in queries.sql, print the result and save it
to results/<name>.csv (for your report and screenshots).

Run:   python run_sql_tasks.py
"""
import os
import re
import getpass

import pandas as pd
from sqlalchemy import create_engine, text

DB_NAME = os.environ.get("MYSQL_DB", "urban_pulse_db")
USER = os.environ.get("MYSQL_USER", "root")
HOST = os.environ.get("MYSQL_HOST", "localhost")
PORT = os.environ.get("MYSQL_PORT", "3306")
PASSWORD = os.environ.get("MYSQL_PASSWORD") or getpass.getpass("MySQL password: ")

engine = create_engine(f"mysql+pymysql://{USER}:{PASSWORD}@{HOST}:{PORT}/{DB_NAME}")

sql_text = open("queries.sql", encoding="utf-8").read()

# split on lines like "-- Q5: Monthly request trend"
parts = re.split(r"^-- (Q\d+b?): (.*)$", sql_text, flags=re.MULTILINE)
# parts = [header, name1, title1, body1, name2, title2, body2, ...]
os.makedirs("results", exist_ok=True)
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)

for i in range(1, len(parts), 3):
    name, title, body = parts[i], parts[i + 1], parts[i + 2]
    query = "\n".join(l for l in body.splitlines() if not l.strip().startswith("--")).strip().rstrip(";")
    print("=" * 80)
    print(name, "-", title)
    try:
        with engine.connect() as conn:
            result = pd.read_sql(text(query), conn)
    except Exception as err:
        print("ERROR:", err)
        continue
    print(result.to_string(index=False))
    result.to_csv(f"results/{name}.csv", index=False)

print("=" * 80)
print("Saved results to the results folder.")
