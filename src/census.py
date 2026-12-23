"""Shared code: read the yearly census files, clean the names and follow each premises over time."""
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parent.parent
DATA, RESULTS = ROOT / "data", ROOT / "results"
WEB = ROOT / "docs"  # GitHub Pages only publishes a folder with this name
YEARS = range(2014, 2027)
SAME_NAME = 70  # two names at least this similar (0 to 100) count as the same business

COLUMNS = ["id_local", "id_distrito_local", "desc_distrito_local", "id_barrio_local",
           "desc_barrio_local", "coordenada_x_local", "coordenada_y_local",
           "desc_tipo_acceso_local", "desc_situacion_local", "rotulo", "id_epigrafe",
           "desc_epigrafe"]

# What people wrote when there was no name to write
PLACEHOLDER = re.compile(
    r"^ROTULO EXTERIOR|^SIN INDICAR|^MUESTRA|^S ?R$|^S ?N$|NO SOLICITAD|DETERMINAR"
    r"|^SIN (ESPECIFICAR|DEFINIR|ASIGNAR|DATOS)|PENDIENTE|^NO TIENE|VALOR NULO|NO INFORMAD"
    r"|OBRAS|SIN (ROTULO|R0TULO|NOMBRE|ACTIVIDAD)|NO CONSTA|DESCONOCID")
# Words that do not tell one business from another
GENERIC = re.compile(
    r"\b(BAR|RESTAURANTE|CAFETERIA|CAFETEROA|CAFE|CERVECERIA|TABERNA|MESON|RTE|REST|SL|SA|EL|LA"
    r"|LOS|LAS|DE|DEL|Y|COMIDAS|PIZZERIA|HAMBURGUESERIA|PANADERIA|ALMACEN|S R|S N)\b")


def file_encoding(path, year):
    """The city changed the text encoding twice in these years."""
    with open(path, "rb") as f:
        if f.read(3) == b"\xef\xbb\xbf":
            return "utf-8-sig"
    return "cp850" if year == 2014 else "cp1252"


def read_year(year, columns):
    path = DATA / f"act{year}.csv"
    return pd.read_csv(path, sep=";", dtype=str, encoding=file_encoding(path, year),
                       encoding_errors="replace", on_bad_lines="skip",
                       usecols=lambda c: c.strip('"') in columns)


def clean_name(text):
    """'Bar-Restaurante LA PEÑA' -> 'PENA'. Empty when the name says nothing about the business."""
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().upper()
    text = " ".join(re.sub(r"[^A-Z0-9 ]", " ", text).split())
    if PLACEHOLDER.search(text):
        return ""
    return " ".join(GENERIC.sub(" ", text).split())


def similarity(a, b):
    """0 to 100. A premises can have several names at once, joined by '|': the closest pair counts."""
    return max(max(fuzz.token_set_ratio(x, y),
                   fuzz.ratio(x.replace(" ", ""), y.replace(" ", "")))
               for x in a.split("|") for y in b.split("|"))


def number(value):
    text = str(value).replace(",", ".")
    return 0.0 if text in ("nan", "None", "", "<NA>") else float(text)


def load_panel():
    """One row per premises, year and activity. Built once and kept in data/panel.parquet."""
    path = DATA / "panel.parquet"
    if not path.exists():
        parts = []
        for year in YEARS:
            d = read_year(year, COLUMNS)
            for column in d:
                d[column] = d[column].str.strip()
            parts.append(d.assign(year=year))
            print(year, len(d), "rows", flush=True)
        panel = pd.concat(parts)
        panel["id_local"] = pd.to_numeric(panel.id_local, errors="coerce")
        panel.to_parquet(path)
    panel = pd.read_parquet(path)
    # In 2024 the census added some 50,000 "Interior" premises (upper floors, offices). They are
    # not new openings, so they stay out of every year.
    panel = panel[panel.id_local.notna()
                  & ~panel.desc_tipo_acceso_local.isin(["Interior", "PC Asociado"])].copy()
    panel["open"] = panel.desc_situacion_local.eq("Abierto")
    # 561 restaurants and food stalls, 563 bars. 562 is catering and school canteens: left out.
    panel["food"] = panel.id_epigrafe.str.match(r"56[13]").fillna(False).astype(bool)
    panel = panel.sort_values("food", ascending=False, kind="stable")
    panel["name"] = [clean_name(x) for x in panel.rotulo]
    return panel


def one_row_per_premises(panel):
    """{year: table with one row per premises}. The food activity goes first if there are several."""
    names = (panel[panel.name != ""].groupby(["year", "id_local"]).name
             .agg(lambda v: "|".join(sorted(set(v)))))
    one = (panel.drop_duplicates(["year", "id_local"]).drop(columns="name")
           .join(names, on=["year", "id_local"]))
    one["name"] = one.name.fillna("")
    return {year: g.set_index("id_local") for year, g in one.groupby("year")}


def latest(by_year):
    """The last known row of each premises. Neighbourhood borders changed, so the newest is used."""
    last = pd.concat([by_year[y] for y in sorted(by_year, reverse=True)])
    return last[~last.index.duplicated()]


def follow(by_year, last, start, end):
    """What became of every bar and restaurant open in `start` by the year `end`.

    still_food: the premises is still an open bar or restaurant.
    same: it is still the same business, judging by the name.
    comparable: False when a missing name makes it impossible to tell.
    """
    a = by_year[start]
    a = a[a.open & a.food]
    b = by_year[end].reindex(a.index)
    name_b = b.name.fillna("")
    still_food = (b.open.fillna(False).astype(bool) & b.food.fillna(False).astype(bool))
    alike = np.array([similarity(x, y) if x and y else np.nan for x, y in zip(a.name, name_b)])
    return pd.DataFrame({
        "neighbourhood": last.id_barrio_local.reindex(a.index),
        "district": last.desc_distrito_local.reindex(a.index),
        "kind": a.desc_epigrafe,
        "still_food": still_food,
        "comparable": a.name.ne("") & (~still_food | name_b.ne("")),
        "same": still_food & (alike >= SAME_NAME)})
