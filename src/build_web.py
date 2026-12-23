"""Builds the data of the web page: the history of every food premises of one district.

docs/locales.json  one record per premises
docs/fondo.json    the background of the map

Record keys: i id, d address, m market or shopping centre, b neighbourhood, x y map position,
s state today, n different food businesses, c business changes in the last four years, and
h history as [state, first year, last year, name, activity].
States: h food, o another business, v empty or closed, u turned into a home, b no longer listed.
"""
import json
import re

import pandas as pd
from pyproj import Transformer

import labels
from census import (DATA, SAME_NAME, WEB, YEARS, clean_name, latest, load_panel, number,
                    one_row_per_premises, read_year, similarity)

DISTRICT = "CHAMARTIN"
NEIGHBOURHOODS = ["El Viso", "Prosperidad", "Ciudad Jardín", "Hispanoamérica", "Nueva España",
                  "Castilla"]
LAST = YEARS[-1]
ADDRESS = ["id_local", "clase_vial_acceso", "desc_vial_acceso", "num_acceso", "cal_acceso",
           "nombre_agrupacion", "coordenada_x_local", "coordenada_y_local",
           "coordenada_x_agrupacion", "coordenada_y_agrupacion", "coordenada_y_agrup",
           "desc_distrito_local", "desc_tipo_acceso_local"]




def alike(names_a, names_b):
    return any(similarity(a, b) >= SAME_NAME for a in names_a for b in names_b)


def state_in_year(rows):
    """State of one premises in one year, and the rows of the business that explains it."""
    working = rows[rows.open]
    food = working[working.food]
    if len(food):
        return "h", food
    kinds = working.desc_epigrafe
    other = working[kinds.notna() & ~kinds.fillna("").str.upper().str.contains("SIN ACTIVIDAD")]
    if len(other):
        return "o", other
    if rows.desc_situacion_local.str.startswith("Baja").any():
        return "b", rows.iloc[:0]
    if rows.desc_situacion_local.eq("Uso vivienda").any():
        return "u", rows.iloc[:0]
    return "v", rows.iloc[:0]


def timeline(rows):
    """Joins consecutive years with the same state and, if there is a business, the same name."""
    stages = []
    for year, group in rows.groupby("year"):
        state, business = state_in_year(group)
        names = {n for n in business.name if n}
        shown = [labels.business_name(x) for x in business[business.name != ""].rotulo]
        shown = shown[0] if shown else ""
        kind = business.desc_epigrafe.iloc[0] if len(business) else ""
        now = stages[-1] if stages else None
        if now and now["state"] == state and (not names or not now["names"]
                                              or alike(names, now["names"])):
            now["to"] = int(year)
            now["names"] |= names
            now["kind"] = kind
            if shown and not (now["shown"] and
                              similarity(clean_name(shown), clean_name(now["shown"])) < SAME_NAME):
                now["shown"] = shown  # the newest spelling is usually the best
        else:
            stages.append({"state": state, "from": int(year), "to": int(year), "names": names,
                           "shown": shown, "kind": kind})
    return stages


def count_businesses(stages):
    """Different food businesses. One that leaves and comes back counts once."""
    different = []
    for stage in stages:
        if stage["state"] == "h" and stage["names"]:
            if not any(alike(stage["names"], d) for d in different):
                different.append(stage["names"])
    return max(len(different), 1)


def addresses(ids):
    """The newest address row of each premises, and the street-level premises of today."""
    found, street_level = {}, None
    for year in reversed(YEARS):
        d = read_year(year, ADDRESS)
        d["id"] = pd.to_numeric(d.id_local, errors="coerce")
        if year == LAST:
            here = d.desc_distrito_local.str.strip().eq(DISTRICT)
            street_level = d[here & d.desc_tipo_acceso_local.eq("Puerta Calle")]
            street_level = street_level.drop_duplicates("id")
        for row in d[d.id.isin(ids)].drop_duplicates("id").to_dict("records"):
            found.setdefault(row["id"], row)
    return found, street_level


def text(value):
    value = str(value).strip()
    return "" if value in ("nan", "None", "<NA>", "SIN AGRUPACION") else value


def record(premises, stages, address, neighbourhood):
    x, y = number(address["coordenada_x_local"]), number(address["coordenada_y_local"])
    if x < 4e5:  # premises inside a market or station only have the position of the building
        x = number(address.get("coordenada_x_agrupacion"))
        y = number(address.get("coordenada_y_agrupacion", address.get("coordenada_y_agrup")))
    named = [s for s in stages if s["names"]]
    neighbourhood = labels.title(neighbourhood)
    return {
        "i": int(premises),
        "d": labels.street(address["clase_vial_acceso"], address["desc_vial_acceso"]) + ", "
             + text(address["num_acceso"]).lstrip("0") + text(address["cal_acceso"]),
        "m": labels.title(text(address["nombre_agrupacion"])),
        "b": labels.FULL_NEIGHBOURHOOD.get(neighbourhood, neighbourhood),
        "x": x, "y": y,
        "s": stages[-1]["state"] if stages[-1]["to"] == LAST else "b",
        "n": count_businesses(stages),
        "c": sum(s["from"] > LAST - 4 for s in named[1:]),
        "h": [[s["state"], s["from"], s["to"], s["shown"], labels.activity(s["kind"])]
              for s in stages]}


def draw_map(records, street_level):
    """Puts everything on a map 1,000 units high. Changes x and y of the records."""
    to_metres = Transformer.from_crs(4326, 25830, always_xy=True)
    shapes = {}
    for feature in json.loads((DATA / "neighbourhoods.geojson").read_text())["features"]:
        name = feature["properties"]["name"]
        if name in NEIGHBOURHOODS:
            rings = [polygon[0] for polygon in feature["geometry"]["coordinates"]]
            shapes[name] = [to_metres.transform(*p[:2]) for p in max(rings, key=len)]
    xs = [p[0] for shape in shapes.values() for p in shape]
    ys = [p[1] for shape in shapes.values() for p in shape]
    scale = 1000 / (max(ys) - min(ys))

    def place(x, y):
        return round((x - min(xs)) * scale, 1), round((max(ys) - y) * scale, 1)

    for r in records:
        r["x"], r["y"] = place(r["x"], r["y"]) if r["x"] > 4e5 else (None, None)

    outlines, names = [], []
    for name, shape in shapes.items():
        ring = [place(*p) for p in shape]
        kept = [ring[0]]
        for p in ring[1:]:  # drops points closer than 2 units, which nobody would see
            if (p[0] - kept[-1][0]) ** 2 + (p[1] - kept[-1][1]) ** 2 > 4:
                kept.append(p)
        outlines.append([name, "M" + "L".join(f"{x} {y}" for x, y in kept) + "Z"])
        area = cx = cy = 0
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            cross = x1 * y2 - x2 * y1
            area, cx, cy = area + cross, cx + (x1 + x2) * cross, cy + (y1 + y2) * cross
        names.append([name, round(cx / (3 * area)), round(cy / (3 * area))])
    dots = [place(x, y) for x, y in zip(street_level.coordenada_x_local.map(number),
                                        street_level.coordenada_y_local.map(number)) if x > 4e5]
    return {"etq": names, "w": round((max(xs) - min(xs)) * scale), "barrios": outlines,
            "puntos": dots}


def save(path, rows):
    lines = [json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows]
    path.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8")


def main():
    panel = load_panel()
    last = latest(one_row_per_premises(panel))
    here = last.index[last.desc_distrito_local.eq(DISTRICT)]
    panel = panel[panel.id_local.isin(here)]
    ids = set(panel[panel.food].id_local)
    found, street_level = addresses(ids)
    rows = panel[panel.id_local.isin(ids)].sort_values(["id_local", "year"], kind="stable")
    records = [record(i, timeline(g), found[i], last.desc_barrio_local[i])
               for i, g in rows.groupby("id_local")]
    background = draw_map(records, street_level)
    records.sort(key=lambda r: (-r["n"], r["d"]))
    save(WEB / "locales.json", records)
    save(WEB / "fondo.json", [background])
    states = pd.Series([r["s"] for r in records]).value_counts().to_dict()
    print(len(records), "premises. State today:", states)


if __name__ == "__main__":
    main()
