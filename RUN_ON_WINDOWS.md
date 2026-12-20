# Run on Windows 11 (no Docker)

Exact commands. You need Python 3.10 or newer from python.org
(tick "Add python.exe to PATH" during install). Everything else is local.

## Step 0 — Delete the old folder before extracting (important)

If you already have an older copy of this project, delete it first.
Extracting a new zip over an old folder mixes old and new files, and then
you cannot tell which outputs are fresh.

1. Open File Explorer.
2. Go to the folder where you keep projects, e.g. `C:\CV_projects`.
3. If a folder named `sales-forecasting-analytics` already exists there,
   delete it (right-click → Delete).
4. Now extract `sales-forecasting-analytics.zip` into `C:\CV_projects`.
   You should get `C:\CV_projects\sales-forecasting-analytics`.

## Step 1 — Open a terminal in the project folder

Open PowerShell, then:

```powershell
cd C:\CV_projects\sales-forecasting-analytics
dir
```

You should see `analysis.py`, `README.md`, `data`, `sql`, `outputs`,
`images`, `powerbi`.

## Step 2 — Create and activate a virtual environment

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

Your prompt should now start with `(.venv)`.

If PowerShell blocks the activate script with an execution-policy error,
run this once in the same window, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

## Step 3 — Install the three libraries

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
python -c "import pandas, numpy, matplotlib; print(pandas.__version__, numpy.__version__, matplotlib.__version__)"
```

The last command must print three version numbers with no error.

## Step 4 — Check the data file is present

```powershell
dir data
```

You should see `online_retail_ii_raw.csv` (about 91 MB). It is included in
the project zip. If you cloned from GitHub instead, the raw file is not in
the repo because of its size — follow `data\README.md` to recreate it from
UCI first.

## Step 5 — Run the analysis

```powershell
python analysis.py
```

- The raw CSV is about 91 MB (1,067,371 rows), so this takes roughly a
  minute. That is normal.
- It prints the full KPI JSON. Check these values:
  - `"raw_rows": 1067371`
  - `"clean_rows": 1041670`
  - `"revenue_complete_months_gbp": 20333783.89`
  - `"selected_model": "trend_month_ols"`
  - backtest MAPE for trend_month_ols: `3.9`
- It regenerates everything in `outputs\` and `images\`.

## Step 6 — Load into SQLite and run the SQL checks

```powershell
python sql\load_to_sqlite.py
```

- This creates `outputs\sales_forecasting.db` (local only, git-ignored)
  and `outputs\sql_check_results.csv`.
- Query 1 must print `1067371 | 1041670`.
- Query 3 must print `20333783.89`.
- If those match Step 4, Python and SQL agree. 

## Step 6 — Verify the outputs

```powershell
dir outputs
dir images
type outputs\kpi_summary.json
type outputs\model_scores.csv
type outputs\forecast_next_6_months.csv
```

Expected: 8 files in `outputs` (plus the `.db` from Step 5), 4 PNG charts
in `images`. Open the PNGs by double-clicking them in File Explorer.

## Step 7 — Fresh-run test (optional, proves nothing is stale)

```powershell
del outputs\*.csv, outputs\*.json
del images\*.png
python analysis.py
dir outputs
dir images
```

All CSV/JSON outputs and all 4 charts must come back with the same numbers
as Step 4. (`sql_check_results.csv` comes back after Step 5.)

## Troubleshooting

- **`py` is not recognised** — Python is not installed or not on PATH.
  Reinstall from python.org and tick "Add python.exe to PATH", then open a
  new PowerShell window.
- **`python` opens the Microsoft Store** — same fix as above; or use `py`
  instead of `python` in every command.
- **FileNotFoundError for the CSV** — you are not in the project root.
  Run `cd C:\CV_projects\sales-forecasting-analytics` and check `dir data`
  shows `online_retail_ii_raw.csv`.
- **Slow first run** — normal, the CSV is 91 MB. Do not interrupt it.
- **Numbers differ from README** — you probably extracted over an old
  folder. Go back to Step 0: delete the folder, extract fresh, rerun.
