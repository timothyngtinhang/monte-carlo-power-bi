# Monte Carlo Power BI

Compare apple inventory policies by cost, stockouts, and spoilage.

![Power BI heatmaps comparing cost per apple eaten and annual unmet demand](docs/simulation-summary.png)

Open [monte-carlo-sim.pbip](powerbi/monte-carlo-sim.pbip) in Power BI Desktop.

The repo includes the datasets. To regenerate them:

```sh
pip install -r requirements.txt
python build_powerbi_data.py
```

Running the builder replaces the datasets. Before refreshing on another machine, set the Power Query parameter `folder_path` to the full path to `data/` with a trailing backslash.
