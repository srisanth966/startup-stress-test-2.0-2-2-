"""Prepare public UCI datasets as daily aggregates for the demo."""

from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import pandas as pd

from demand_training import DEMO_DATA, fit_demand


def prepare(folder):
    def read(zip_name, member):
        with ZipFile(folder / zip_name) as archive:
            path = next(path for path in archive.namelist() if Path(path).name == member)
            return BytesIO(archive.read(path))

    seoul = pd.read_csv(read("seoul.zip", "SeoulBikeData.csv"), encoding="latin-1")
    bike = pd.read_csv(read("bike.zip", "day.csv"))
    series = {
        "Seoul bike rentals": seoul.groupby(pd.to_datetime(seoul.Date, format="%d/%m/%Y"))["Rented Bike Count"].sum(),
        "Capital Bikeshare rentals": bike.set_index(pd.to_datetime(bike.dteday)).cnt,
    }
    if (folder / "retail.zip").exists():
        retail = pd.read_excel(read("retail.zip", "Online Retail.xlsx"),
                               usecols=["InvoiceNo", "Quantity", "InvoiceDate"])
        retail = retail.loc[~retail.InvoiceNo.astype(str).str.startswith("C") & retail.Quantity.gt(0)]
        sales = retail.groupby(retail.InvoiceDate.dt.normalize()).Quantity.sum()
        series["UK online retail"] = sales.iloc[:-1]
    result = {}
    for name, values in series.items():
        values = values.sort_index().asfreq("D", fill_value=0)
        result[name] = [[day.date().isoformat(), int(value)] for day, value in values.items()]
    return result


if __name__ == "__main__":
    datasets = prepare(Path(sys.argv[1]))
    reports = {name: fit_demand(rows) for name, rows in datasets.items()}
    DEMO_DATA.write_text(json.dumps(datasets, separators=(",", ":")), encoding="utf-8")
    for name, result in reports.items():
        print(name, len(datasets[name]), result["test_days"], result["ridge"], result["baseline"], result["method"])
