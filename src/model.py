"""Can we tell which bars will last four more years?

Learns from 2018-2022 and is tested on 2022-2026. Every input was known at the start of its period.
"""
import json

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from census import (DATA, RESULTS, SAME_NAME, file_encoding, follow, latest, load_panel, number,
                    one_row_per_premises, similarity)

TEXT = ["kind", "district"]
GROUPS = {"district": ["district"], "kind of place": ["kind"],
          "history of the premises": ["changes", "times_closed", "years_same"],
          "competition nearby": ["bars_100m", "shops_200m"], "chain": ["chain"],
          "terrace": ["terrace"]}


def history(by_year, rows, start):
    """Looks back four years: business changes, years closed and years with the same business."""
    changes, closed, same_for = (np.zeros(len(rows)) for _ in range(3))
    unbroken = np.ones(len(rows), bool)
    name = rows.name.values
    for year in range(start - 1, start - 5, -1):
        past = by_year[year].reindex(rows.index)
        past_name = past.name.fillna("").values
        is_open = past.open.fillna(False).astype(bool).values
        food = is_open & past.food.fillna(False).astype(bool).values
        changed = np.array([bool(a and b) and similarity(a, b) < SAME_NAME
                            for a, b in zip(name, past_name)])
        changes += changed
        closed += past.open.notna().values & ~is_open
        unbroken &= food & ~changed
        same_for += unbroken
        name = np.where(past_name != "", past_name, name)
    return changes, closed, same_for


def points(rows):
    xy = np.c_[rows.coordenada_x_local.map(number), rows.coordenada_y_local.map(number)]
    return xy, (xy[:, 0] > 4e5) & (xy[:, 1] > 4.4e6)  # a few premises have no coordinates


def build(by_year, last, start):
    result = follow(by_year, last, start, start + 4)
    rows = by_year[start].loc[result.index]
    f = result[["kind", "district"]].copy()
    f["changes"], f["times_closed"], f["years_same"] = history(by_year, rows, start)

    xy, ok = points(rows)
    everything = by_year[start]
    all_xy, all_ok = points(everything[everything.open])
    f["bars_100m"] = f["shops_200m"] = np.nan
    bars, shops = cKDTree(xy[ok]), cKDTree(all_xy[all_ok])
    f.loc[ok, "bars_100m"] = [len(n) - 1 for n in bars.query_ball_point(xy[ok], 100)]
    f.loc[ok, "shops_200m"] = [len(n) for n in shops.query_ball_point(xy[ok], 200)]

    names = rows.name[rows.name != ""]
    f["chain"] = rows.name.map(names.value_counts()).fillna(1).clip(upper=20)
    path = DATA / f"ter{start}.csv"
    terraces = pd.read_csv(path, sep=";", dtype=str, encoding=file_encoding(path, start),
                           encoding_errors="replace", on_bad_lines="skip")
    column = next(c for c in terraces if "id_local" in c)
    f["terrace"] = f.index.isin(set(pd.to_numeric(terraces[column], errors="coerce"))).astype(int)
    known = result.comparable
    return f[known], result.same[known].astype(int)


def regression(columns):
    text = [c for c in columns if c in TEXT]
    numeric = [c for c in columns if c not in TEXT]
    return make_pipeline(
        ColumnTransformer([("text", OneHotEncoder(handle_unknown="ignore", min_frequency=30), text),
                           ("numeric", StandardScaler(), numeric)]),
        LogisticRegression(C=0.3, max_iter=2000))


def by_changes(f, same):
    """Share still the same business after four years, by changes in the four years before."""
    group = f.changes.clip(upper=2).map({0: "none", 1: "one", 2: "two or more"})
    table = same.groupby(group).agg(["mean", "size"])
    return {k: {"same_business": round(r["mean"], 3), "premises": int(r["size"]),
                "margin_95": round(1.96 * np.sqrt(r["mean"] * (1 - r["mean"]) / r["size"]), 3)}
            for k, r in table.iterrows()}


def main():
    by_year = one_row_per_premises(load_panel())
    last = latest(by_year)
    (train, y), (test, y_test) = (build(by_year, last, start) for start in (2018, 2022))
    out = {"premises": {"train": len(train), "test": len(test)},
           "same_business_after_4_years": {"2018-2022": by_changes(train, y),
                                           "2022-2026": by_changes(test, y_test)}}

    fill = train.drop(columns=TEXT).median()
    a, b = train.fillna(fill), test.fillna(fill)
    auc = {}
    for label, columns in {**GROUPS, "all, logistic regression": list(train)}.items():
        model = regression(columns).fit(a[columns], y)
        auc[label] = round(roc_auc_score(y_test, model.predict_proba(b[columns])[:, 1]), 3)

    def categories(f):
        return f.assign(**{c: pd.Categorical(f[c], categories=sorted(train[c].dropna().unique()))
                           for c in TEXT})
    trees = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_leaf_nodes=12,
                                           min_samples_leaf=80, categorical_features="from_dtype",
                                           random_state=0).fit(categories(train), y)
    auc["all, boosted trees"] = round(
        roc_auc_score(y_test, trees.predict_proba(categories(test))[:, 1]), 3)
    out["auc_on_2022_2026"] = auc
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "model.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
