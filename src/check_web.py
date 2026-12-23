"""Compares 40 random premises of the web page with the original files.

It reads the files on its own, without the code that built the page, and checks for each year
whether the premises was an open bar or restaurant. It does not check the names.
"""
import csv
import io
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLE, SEED = 40, 7


def rows(year):
    raw = (ROOT / "data" / f"act{year}.csv").read_bytes()
    if raw[:3] == b"\xef\xbb\xbf":
        text = raw.decode("utf-8-sig")
    else:
        text = raw.decode("cp850" if year == 2014 else "cp1252", "replace")
    return csv.DictReader(io.StringIO(text), delimiter=";")


def main():
    premises = json.loads((ROOT / "docs" / "locales.json").read_text(encoding="utf-8"))
    # Sorted first, so that the sample does not depend on the order of the file
    premises.sort(key=lambda r: r["i"])
    sample = {str(r["i"]): r for r in random.Random(SEED).sample(premises, SAMPLE)}
    checked = wrong = 0
    for year in range(2014, 2027):
        is_food = {}
        for row in rows(year):
            key = (row["id_local"] or "").strip().lstrip("0")
            if key in sample:
                food = (row["desc_situacion_local"].strip() == "Abierto"
                        and (row["id_epigrafe"] or "").strip()[:3] in ("561", "563"))
                is_food[key] = is_food.get(key, False) or food
        for key, food in is_food.items():
            stage = [h for h in sample[key]["h"] if h[1] <= year <= h[2]]
            checked += 1
            if len(stage) != 1 or (stage[0][0] == "h") != food:
                wrong += 1
                print("different:", sample[key]["d"], year)
    print(f"{checked} premises-years checked, {wrong} different")
    raise SystemExit(wrong > 0)


if __name__ == "__main__":
    main()
