# Monte Carlo Power BI

Compare apple inventory policies by cost, stockouts, and spoilage.

Open [monte-carlo-sim.pbip](powerbi/monte-carlo-sim.pbip) in Power BI Desktop.

`data/` holds the datasets; `docs/` is for dashboard screenshots.

```sh
pip install -r requirements.txt
python build_powerbi_data.py
```

Running the builder replaces the datasets. Before refreshing on another machine, set the Power Query parameter `folder_path` to the full path to `data/` with a trailing backslash.
