# Monte Carlo Power BI

Compare apple inventory policies by cost, stockouts, and spoilage.

Open [monte-carlo-sim.pbip](powerbi/monte-carlo-sim.pbip) in Power BI Desktop.

`data/` holds the datasets; `docs/` is for dashboard screenshots.

```sh
pip install -r requirements.txt
python build_powerbi_data.py
```

Running the builder replaces the datasets. Report data paths still point to the original Downloads folder; updating them is pending.
