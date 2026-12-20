# Data

The raw CSV (`online_retail_ii_raw.csv`, ~91 MB) is included in the project
zip but is **not stored in the GitHub repository** because of its size.

To recreate it from a GitHub clone:

1. Download Online Retail II from UCI:
   https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip
2. Unzip it — it contains one Excel workbook with two sheets
   ("Year 2009-2010" and "Year 2010-2011").
3. Combine both sheets into `data/online_retail_ii_raw.csv` with the
   original 8 columns (Invoice, StockCode, Description, Quantity,
   InvoiceDate, Price, Customer ID, Country), values unchanged.
4. Run `python analysis.py` — it should report 1,067,371 raw rows.

Source: Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine
Learning Repository. https://doi.org/10.24432/C5CG6D — CC BY 4.0.
