"""Download one census file per year (2014 to today), two terrace files and the neighbourhood map.

About 1.2 GB. Files that are already in data/ are not downloaded again.
"""
import json
import shutil
import urllib.request

from census import DATA, YEARS

API = "https://datos.madrid.es/api/3/action/package_show?id="
MAP_URL = ("https://raw.githubusercontent.com/codeforgermany/click_that_hood/"
           "main/public/data/madrid.geojson")


def fetch(url, path):
    if path.exists():
        print("already here:", path.name)
        return
    print("downloading:", path.name, flush=True)
    part = path.with_suffix(path.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "madrid-premises-history"})
    with urllib.request.urlopen(request, timeout=300) as answer, open(part, "wb") as out:
        shutil.copyfileobj(answer, out)
    part.rename(path)  # an interrupted download never looks like a finished one


def catalogue(dataset):
    """{description: url} of the CSV files of a dataset of the Madrid open data portal."""
    with urllib.request.urlopen(API + dataset, timeout=120) as answer:
        resources = json.load(answer)["result"]["resources"]
    return {(r.get("description") or "").strip(): r["url"]
            for r in resources if "csv" in r["format"].lower()}


def main():
    DATA.mkdir(exist_ok=True)
    past = catalogue("209548-0-censo-locales-historico")
    for year in YEARS[:-1]:
        # December 2017 was never published, so that year uses November
        month = "Noviembre" if year == 2017 else "Diciembre"
        fetch(past[f"Actividades. {month} {year}"], DATA / f"act{year}.csv")
    for year in (2018, 2022):
        fetch(past[f"Terrazas. Diciembre {year}"], DATA / f"ter{year}.csv")
    # The last year is the live file, which the city renews every day
    live = catalogue("200085-0-censo-locales")
    fetch(live["Actividades"], DATA / f"act{YEARS[-1]}.csv")
    fetch(MAP_URL, DATA / "neighbourhoods.geojson")


if __name__ == "__main__":
    main()
