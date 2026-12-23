"""Do bars last longer in some neighbourhoods? Compares 2016-2021 with 2021-2026."""
import json

from census import RESULTS, follow, latest, load_panel, one_row_per_premises

MIN_BARS = 40  # a neighbourhood needs this many bars in both periods to be compared


def main():
    by_year = one_row_per_premises(load_panel())
    last = latest(by_year)
    out, rates = {}, []
    for start, end in ((2016, 2021), (2021, 2026)):
        d = follow(by_year, last, start, end)
        known = d[d.comparable]
        rates.append(known)
        out[f"{start}-{end}"] = {"open_at_start": len(d), "comparable": len(known),
                                 "same_business": round(known.same.mean(), 3),
                                 "still_food": round(d.still_food.mean(), 3)}
    for level, minimum in (("neighbourhood", MIN_BARS), ("district", 1)):
        a, b = (r.groupby(level).same.agg(["mean", "size"]) for r in rates)
        both = a.join(b, rsuffix="_later", how="inner")
        both = both[(both["size"] >= minimum) & (both.size_later >= minimum)]
        out[f"correlation_by_{level}"] = {"groups": len(both),
                                          "pearson": round(both["mean"].corr(both.mean_later), 2)}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "neighbourhoods.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
