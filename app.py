"""
Urban Pulse - Streamlit dashboard (NYC 311 complaint analytics).

Run:   streamlit run app.py
Set MYSQL_PASSWORD in the environment (or type it in the sidebar when asked).
"""
import os

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import bindparam, create_engine, text

st.set_page_config(page_title="Urban Pulse - NYC 311", layout="wide")

DB_NAME = os.environ.get("MYSQL_DB", "urban_pulse_db")
USER = os.environ.get("MYSQL_USER", "root")
HOST = os.environ.get("MYSQL_HOST", "localhost")
PORT = os.environ.get("MYSQL_PORT", "3306")
THRESHOLD_HOURS = 72  # project-defined analytical cut-off, not an official standard

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# ---------- connection ----------
password = os.environ.get("MYSQL_PASSWORD") or st.sidebar.text_input("MySQL password", type="password")
if not password:
    st.title("Urban Pulse - NYC 311 Complaint Intelligence")
    st.info("Enter the MySQL password in the sidebar to connect.")
    st.stop()


@st.cache_resource
def get_engine(pw):
    return create_engine(f"mysql+pymysql://{USER}:{pw}@{HOST}:{PORT}/{DB_NAME}")


try:
    engine = get_engine(password)
    with engine.connect() as conn:
        bounds = pd.read_sql(text("SELECT MIN(created_date) AS d0, MAX(created_date) AS d1 FROM service_requests"), conn)
        boroughs = pd.read_sql(text("SELECT DISTINCT borough FROM service_requests WHERE borough IS NOT NULL ORDER BY borough"), conn)["borough"].tolist()
        types = pd.read_sql(text("SELECT complaint_type FROM service_requests GROUP BY complaint_type ORDER BY COUNT(*) DESC LIMIT 60"), conn)["complaint_type"].tolist()
except Exception as err:
    st.title("Urban Pulse - NYC 311 Complaint Intelligence")
    st.error("Could not connect to MySQL. Check that the server is running, the database "
             f"'{DB_NAME}' exists and the password is right.")
    st.caption(str(err)[:300])
    st.stop()

# ---------- filters ----------
st.sidebar.header("Filters")
d0, d1 = bounds.loc[0, "d0"].date(), bounds.loc[0, "d1"].date()
date_range = st.sidebar.date_input("Created date range", value=(d0, d1), min_value=d0, max_value=d1)
sel_boroughs = st.sidebar.multiselect("Borough (empty = all)", boroughs)
sel_types = st.sidebar.multiselect("Complaint type (empty = all, top 60 shown)", types)

if not isinstance(date_range, (list, tuple)) or len(date_range) != 2:
    st.warning("Pick both a start and an end date.")
    st.stop()
start, end = date_range


@st.cache_data(show_spinner="Loading data from MySQL...")
def load(pw, start, end, boroughs_sel, types_sel):
    sql = """SELECT unique_key, created_date, closed_date, agency, complaint_type, borough, status,
                    latitude, longitude, resolution_hours, is_closed, created_year, created_month,
                    created_weekday, created_hour
             FROM service_requests
             WHERE created_date >= :start AND created_date < DATE_ADD(:end, INTERVAL 1 DAY)"""
    params = {"start": start, "end": end}
    binds = []
    if boroughs_sel:
        sql += " AND borough IN :b"
        params["b"] = list(boroughs_sel)
        binds.append(bindparam("b", expanding=True))
    if types_sel:
        sql += " AND complaint_type IN :t"
        params["t"] = list(types_sel)
        binds.append(bindparam("t", expanding=True))
    stmt = text(sql).bindparams(*binds)
    with get_engine(pw).connect() as conn:
        return pd.read_sql(stmt, conn, params=params)


df = load(password, start, end, tuple(sel_boroughs), tuple(sel_types))

st.title("Urban Pulse - NYC 311 Complaint Intelligence")
st.caption("Source: NYC Open Data 311 Service Requests. Sample: one full day (the 15th) of each month of 2025. "
           "Closure is a recorded status, not a measure of citizen satisfaction.")

if df.empty:
    st.warning("No records match these filters. Widen the date range or clear a filter.")
    st.stop()

valid = df["resolution_hours"].dropna()
is_closed = df["is_closed"].astype(int)

# ---------- five KPIs ----------
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total requests", f"{df['unique_key'].nunique():,}")
k2.metric("Recorded closure", f"{100 * is_closed.mean():.1f}%")
k3.metric("Open requests", f"{int((is_closed == 0).sum()):,}")
k4.metric("Median resolution (hrs)", f"{valid.median():.1f}" if len(valid) else "n/a")
k5.metric(f"Over {THRESHOLD_HOURS} hours", f"{100 * (valid > THRESHOLD_HOURS).mean():.1f}%" if len(valid) else "n/a")
st.caption(f"The {THRESHOLD_HOURS}-hour line is a project-defined cut-off, not an official service standard.")

# ---------- pages ----------
page = st.sidebar.radio("Analyst page", ["Overview", "Demand patterns", "Resolution time",
                                         "Geography", "Record preview"])

if page == "Overview":
    c1, c2 = st.columns(2)
    top = df["complaint_type"].value_counts().head(10).reset_index()
    top.columns = ["complaint_type", "requests"]
    c1.plotly_chart(px.bar(top, x="requests", y="complaint_type", orientation="h",
                           title="Top 10 complaint categories").update_yaxes(autorange="reversed"),
                    use_container_width=True)
    ag = df["agency"].value_counts().head(10).reset_index()
    ag.columns = ["agency", "requests"]
    c2.plotly_chart(px.bar(ag, x="agency", y="requests", title="Agency workload (top 10)"),
                    use_container_width=True)
    c3, c4 = st.columns(2)
    bo = df["borough"].value_counts().reset_index()
    bo.columns = ["borough", "requests"]
    c3.plotly_chart(px.bar(bo, x="borough", y="requests", title="Requests by borough"),
                    use_container_width=True)
    stt = df["status"].value_counts().reset_index()
    stt.columns = ["status", "requests"]
    c4.plotly_chart(px.pie(stt, names="status", values="requests", title="Request status"),
                    use_container_width=True)

elif page == "Demand patterns":
    m = df.groupby(["created_year", "created_month"]).size().reset_index(name="requests")
    m["month"] = m["created_year"].astype(str) + "-" + m["created_month"].astype(str).str.zfill(2)
    st.plotly_chart(px.line(m, x="month", y="requests", markers=True,
                            title="Requests per sampled day, by month"), use_container_width=True)
    st.caption("The sample is one day per month, so this is a snapshot per month, not full monthly totals.")
    heat = df.groupby(["created_weekday", "created_hour"]).size().reset_index(name="requests")
    pivot = heat.pivot(index="created_weekday", columns="created_hour", values="requests").reindex(WEEKDAYS)
    st.plotly_chart(px.imshow(pivot, aspect="auto", labels=dict(x="Hour", y="Weekday", color="Requests"),
                              title="Demand by weekday and hour"), use_container_width=True)

elif page == "Resolution time":
    if valid.empty:
        st.warning("No valid resolution times for the current filters.")
    else:
        c1, c2 = st.columns(2)
        c1.plotly_chart(px.histogram(valid[valid <= 200], nbins=50,
                                     title="Resolution hours (up to 200 hrs)"), use_container_width=True)
        c2.plotly_chart(px.box(valid, points=False, title="Resolution hours boxplot"),
                        use_container_width=True)
        q1, q3 = valid.quantile(0.25), valid.quantile(0.75)
        upper = q3 + 1.5 * (q3 - q1)
        st.write(f"Mean {valid.mean():.1f} hrs | Median {valid.median():.1f} hrs | "
                 f"Q1 {q1:.1f} | Q3 {q3:.1f} | IQR upper fence {upper:.1f} hrs | "
                 f"Skewness {valid.skew():.2f}")
        st.write(f"Outliers above the fence: {(valid > upper).sum():,} "
                 f"({100 * (valid > upper).mean():.1f}%). They are flagged, not removed.")
        med = (df.dropna(subset=["resolution_hours"]).groupby("complaint_type")["resolution_hours"]
                 .agg(["median", "count"]).query("count >= 100").sort_values("median", ascending=False).head(10)
                 .reset_index())
        st.plotly_chart(px.bar(med, x="median", y="complaint_type", orientation="h",
                               title="Median resolution hours by complaint type (10 slowest, 100+ cases)")
                        .update_yaxes(autorange="reversed"), use_container_width=True)
        st.caption("Comparisons across categories may reflect different case complexity, not performance.")

elif page == "Geography":
    geo = df.dropna(subset=["latitude", "longitude"])
    st.write(f"{len(geo):,} of {len(df):,} requests have usable coordinates.")
    if geo.empty:
        st.warning("No coordinates for the current filters.")
    else:
        st.map(geo.sample(min(len(geo), 20000), random_state=1)[["latitude", "longitude"]])
    cl = df.groupby("borough")["is_closed"].mean().mul(100).round(2).reset_index(name="closure_rate_pct")
    st.plotly_chart(px.bar(cl, x="borough", y="closure_rate_pct", title="Recorded closure rate by borough (%)"),
                    use_container_width=True)

else:
    st.subheader("Filtered record preview")
    st.dataframe(df.head(200), use_container_width=True)
    st.download_button("Download filtered records (CSV)", df.to_csv(index=False), "filtered_requests.csv")
