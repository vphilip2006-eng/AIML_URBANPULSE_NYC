# Urban Pulse - NYC 311 Complaint Intelligence & Resolution Analytics

End-to-end analytics project on NYC 311 service requests: API extraction, cleaning, statistics and EDA, MySQL storage, 15 SQL analyst tasks and a Streamlit dashboard with five KPIs.

## Project folder
| File | Purpose |
|---|---|
| `01_extract_recent_sample.ipynb` | First API pull (10-day sample, not used for analysis) |
| `02_extract_2025_sample.ipynb` | Final API pull: one full day (the 15th) of each month of 2025 |
| `03_cleaning.ipynb` | Date parsing, duplicate check, derived fields |
| `04_data_dictionary.ipynb` | Missing values, text cleaning, coordinate checks, data dictionary |
| `05_statistics.ipynb` | Mean, median, mode, spread, IQR outliers, skewness, charts |
| nyc311_raw_v2.zip | Raw extract (untouched), zipped. Unzip before use |
| nyc311_clean_final.zip | Cleaned analysis-ready data, zipped. Unzip before use |
| `data_dictionary.csv` | Field-level data dictionary |
| `load_to_mysql.py` | Loads the cleaned CSV into MySQL (staging, validate, publish) |
| `queries.sql` | SQL for the 15 analyst tasks |
| `run_sql_tasks.py` | Runs every query and saves results to `results/` |
| `app.py` | Streamlit dashboard |

## Data source and extraction
- Source: NYC Open Data, 311 Service Requests from 2020 to Present (dataset `erm2-nwe9`), via the Socrata API.
- Method: 1,000 rows per page with `$limit`/`$offset`, a 60 second timeout and a 0.5 second pause between calls.
- Extracted on 2026-12-15. Window: one full day (the 15th) of each month of 2025. Rows: 122,222.
- The first pull (newest 100,000 rows, Dec 3 to Dec 12, 2026) was rejected: 68% of requests were still open, so resolution times were misleading.

## Cleaning log
- Dates parsed with `pd.to_datetime(errors="coerce")`.
- Duplicate `unique_key` values: 0.
- 17 rows had a closed date before the created date. They are flagged in `invalid_dates` and their `resolution_hours` was blanked (not deleted).
- Text columns trimmed and whitespace normalised.
- Coordinates converted with `pd.to_numeric`. 0 rows fall outside NYC bounds. 1,673 rows have no coordinates and are kept.
- Derived fields: `is_closed`, `resolution_hours`, `invalid_dates`, `invalid_coords`, `created_year`, `created_month`, `created_weekday`, `created_hour`.
- Mostly empty columns (taxi, bridge, ramp, `due_date`) are kept but not used. Their nulls are meaningful.

## Key statistics (valid resolution times, n = 120,372)
Median 9.02 hrs, mean 234.73 hrs, Q1 1.18, Q3 71.73, IQR 70.55, upper fence 177.56 hrs, 18,496 outliers (15.37%), skewness 6.94. The data is strongly right-skewed, so the median is the better summary. Outliers are flagged for investigation, not removed.

## MySQL setup and loading
1. Install MySQL Server 8.4 and note the root password.
2. Put `nyc311_clean_final.csv` in the same folder as the scripts.
3. Install packages: `pip install pandas pymysql sqlalchemy cryptography streamlit plotly`
4. Load: `python load_to_mysql.py` (creates `urban_pulse_db.service_requests`, checks the row count, then publishes).
5. Run the 15 tasks: `python run_sql_tasks.py` (results saved in `results/`).

Credentials are read from the environment (`MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DB`) or typed at a prompt. No password is stored in the code. The dashboard uses parameterised queries for its filters.

## Run the dashboard
```
streamlit run app.py
```
Features: date, borough and complaint-type filters; five analyst pages; empty-state and connection-error messages; a filtered record preview.

KPIs: total requests, recorded closure %, open requests, median resolution hours, share of valid resolutions over 72 hours.

## Limitations
- 311 records are reported requests, not the full prevalence of urban problems.
- The data changes over time, so results depend on the extraction date and the sample (one day per month), which limits monthly trend analysis.
- Missing or inconsistent dates and coordinates constrain some analysis.
- Agency and category comparisons may reflect different case complexity and operational definitions.
- Recorded closure does not show satisfaction, quality or independently verified resolution.
- The 72-hour threshold is a project-defined cut-off, not an official service-level standard.
- SQL quartiles use nearest-rank, so they can differ slightly from pandas.

## Screenshots
All in the `Screenshots` folder: `01_mysql_load_output`, `02_sql_tasks_output`, `03_dashboard_overview`, `03b_dashboard_overview_charts`, `04_dashboard_demand_patterns`, `04b_dashboard_heatmap`, `05_dashboard_resolution_time`, `05b_dashboard_resolution_by_category`, `05c_dashboard_closure_by_borough`, `06_dashboard_geography`, `07_dashboard_filter_applied`, `08_dashboard_record_preview`.

## Findings (15 analyst tasks)
Sample: one full day (the 15th) of each month of 2025, n = 122,222 requests; 120,372 valid resolution durations. SQL queries are in `queries.sql`; saved outputs are `results/Q1.csv` to `results/Q15.csv`. Each finding is a pattern in this sample, not proof of cause.

**Q1. Total distinct request volume.** 122,222 distinct `unique_key` values (n = 122,222). Matches the CSV, the staging table and the published table. Interpretation: the load lost and duplicated nothing.

**Q2. Top 10 complaint categories.** Illegal Parking (19,280), Noise - Residential (13,956) and HEAT/HOT WATER (11,472) lead; Blocked Driveway, Noise - Street/Sidewalk, Unsanitary Condition, Snow or Ice, Plumbing, Abandoned Vehicle and Street Condition follow. The top 10 are 57.2% of all requests (n = 122,222). Chart: bar (dashboard Overview). Interpretation: demand is concentrated in a few everyday issues (parking, noise, heating). These are reported requests, not the true frequency of problems.

**Q3. Agency workload.** NYPD 54,399 (44.5%), HPD 27,313 (22.4%), DSNY 13,499 (11.0%), DOT 6,871 (5.6%), DEP 5,935 (4.9%). Interpretation: NYPD and HPD together receive about two thirds of requests, which matches the parking, noise and housing categories above. Workload is volume received, not staff capacity.

**Q4. Volume by borough.** Brooklyn 36,842 (30.1%), Queens 29,551 (24.2%), Bronx 26,752 (21.9%), Manhattan 24,383 (20.0%), Staten Island 4,592 (3.8%), Unspecified 102. Interpretation: raw counts follow population size and reporting habits; they are not per-capita rates.

**Q5. Monthly trend.** Between 7,590 (Feb) and 11,835 (Oct) per sampled day for Jan to Nov, then 16,390 in December. Interpretation: each month is a single-day snapshot, so the December jump may reflect that one day (for example weather or heating complaints) and does not prove growth. More days per month are needed.

**Q6. Demand by weekday and hour.** Peak hour is 10:00 (7,294 requests); 8:00 to 19:59 holds 64.8% of requests and 00:00 to 05:59 only 10.5%. By weekday, Monday 26,744, Saturday 24,861, Wednesday 21,945, Tuesday 19,877, Thursday 10,096, Friday 9,936, Sunday 8,763. Interpretation: the hour-of-day pattern is clear. The weekday pattern is weak evidence: Thursday, Friday and Sunday each come from a single sampled date (15 May, 15 Aug, 15 Jun), so weekday totals mostly reflect which dates were sampled.

**Q7. Status distribution.** Closed 120,457 (98.56%), In Progress 1,336 (1.09%), Open 147, Pending 140, Assigned 127, Started 12, Unspecified 3. Interpretation: nearly everything in this sample has a recorded closure, partly because the sample is from 2025 and has had time to close.

**Q8. Descriptive statistics of valid resolution durations.** n = 120,372; mean 234.73 hrs; median 9.02 hrs; std 887.01; min 0.0; max 15,923.02 (about 22 months). Interpretation: mean far above median shows strong right skew, so the median is the fair summary of a typical case. (`Q8b` lists the median using the two middle rows, hence `valid_n = 2`.)

**Q9. Median resolution by complaint category (with enough cases).** Longest medians: Noise - Helicopter 8,327.6 hrs (n = 153), Taxi Complaint 3,888.9 (n = 264), Root/Sewer/Sidewalk Condition 2,575.7 (n = 266), For Hire Vehicle Complaint 2,048.8 (n = 642), Building/Use 1,955.6 (n = 710). Interpretation: long recorded durations often reflect the process (batch closure, complex inspections), not slow service.

**Q10. Median resolution by agency.** NYPD 1.29 hrs (n = 54,399), DHS 8.0, DEP 24.3, DOHMH 24.2, DSNY 46.6, DOT 47.9, HPD 74.7, DPR 292.5, DOB 320.0, TLC 1,856.1, EDC 8,327.6 (n = 153). Interpretation: the EDC figure equals the helicopter-noise figure with the same n = 153, so all EDC resolved cases in this sample are helicopter complaints. Agencies handle different kinds of cases, so ranking them is not a performance ranking.

**Q11. IQR outlier investigation.** Q1 1.18, Q3 71.73, IQR 70.55, upper fence 177.56 hrs; 18,496 outliers (15.4%) among 120,372. Housing categories contribute most outliers: Unsanitary Condition 2,412, Plumbing 1,233, Paint/Plaster 1,024, Door/Window 1,007, Water Leak 841. Interpretation: outliers are flagged, not removed, because many are real long repairs; the 15% share shows long cases are common, not rare.

**Q12. Skewness and distribution.** Skewness 6.94 (strongly right-skewed). Duration buckets: under 1 hour 22.5%, 1 to 24 hours 36.7%, 1 to 3 days 15.9%, 3 to 7 days 8.9%, 7 to 30 days 8.9%, over 30 days 7.1% (n = 120,372). Interpretation: about 59% close within a day, with a long tail. About 24.9% take longer than 72 hours (a project-defined line, not an official standard).

**Q13. Geographic concentration.** Using 0.01 degree grid cells (about 1 km): the busiest cell (lat 40.89, lon -73.86, Bronx) has 3,360 requests (2.7% of all); the ten busiest cells hold 10,384 requests (8.5%). 98% or more of requests in each real borough have coordinates (Q13b). Interpretation: requests are spread widely with a few hotspots. A single cell with 3,360 may include repeated or default locations and should be checked before drawing conclusions.

**Q14. Recorded closure-rate comparison.** By borough: Bronx 99.42%, Brooklyn 98.66%, Staten Island 98.52%, Queens 98.01%, Manhattan 97.87%. By agency: NYPD, DCWP and DOB 100%; HPD 99.69%; DSNY 99.21%; DEP 98.40%; DOT 97.15%; DOHMH 95.30%; DHS 89.67%; DPR 85.95%; TLC 85.07%; EDC 33.05% (n = 463). Interpretation: boroughs barely differ. Lower agency rates (EDC, TLC, DPR) may reflect request type or recent requests still open. Recorded closure says nothing about satisfaction.

**Q15. High volume and long median resolution.** Among categories with at least 500 valid cases: Unsanitary Condition (4,100 cases, median 239.2 hrs), Door/Window (1,620, 285.1), Water Leak (1,405, 256.7), General (1,077, 274.9), Flooring/Stairs (889, 242.0), Maintenance or Facility (881, 333.9), Appliance (747, 316.6), Elevator (704, 290.3). For Hire Vehicle Complaint (642, 2,048.8) and Building/Use (710, 1,955.6) are the slowest. Interpretation: housing repair categories (mostly HPD) combine high volume with medians of 10 days or more, so they are the best candidates for a closer process review. These are patterns in recorded times, not proof of poor service.

## Overall conclusions
1. Demand is concentrated: three complaint types (parking, residential noise, heat or hot water) make up about a third of requests, and NYPD plus HPD receive about two thirds.
2. A typical request closes quickly (median 9 hrs, 59% within a day), but a heavy tail (15% outliers, 7% over 30 days) pulls the mean to 235 hrs.
3. Housing repair categories are where high volume meets long resolution times.
4. Closure rates are near 98.6% overall and hardly differ across boroughs.
5. Brooklyn, Queens, Bronx and Manhattan generate most requests; Staten Island far fewer.

## Limitations of these findings
- The sample is 12 single days, so monthly and weekday patterns are indicative only.
- Counts are not per-capita; reporting behaviour differs by area.
- Resolution time is recorded closure minus creation, which is affected by batch closing and process differences.
- Agency and category comparisons reflect different case complexity, not performance.
- Findings describe association in a sample, not cause.
