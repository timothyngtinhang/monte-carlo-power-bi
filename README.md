# Monte Carlo Power BI

Compare apple inventory policies by cost, stockouts, and spoilage.

**View the report.** Download [monte-carlo-demo.pbix](powerbi/monte-carlo-demo.pbix?raw=true) and open it in Power BI Desktop. The data is already loaded.

![Power BI drill-through from the policy heatmap to the P90 cost run](docs/power-bi-drillthrough.gif)

**Edit the project.** Clone or unzip the full repo and open [monte-carlo-sim.pbip](powerbi/monte-carlo-sim.pbip) in Power BI Desktop. Before refreshing, set the Power Query parameter `folder_path` to the full path of your local `data` folder, including the trailing backslash.

Python simulates prices, demand, and spoilage from scratch. The generated Parquet files are in `data/`.

To regenerate them:

```sh
pip install -r requirements.txt
python build_powerbi_data.py
```

Running the builder replaces the datasets.
