# Madrid premises history

Type an address in the Chamartín district of Madrid and see every bar, restaurant or other business that has been there since 2014.

**[Try it here](https://jaimemonteroanaya.github.io/madrid-premises-history/)** (in Spanish)

It is meant for somebody about to take over the lease of a bar. They usually have only the seller's version of what happened there before. This is like the history report of a used car, but for premises.

[![The page, open on Calle Marcenado 7](results/page.png)](https://jaimemonteroanaya.github.io/madrid-premises-history/)

The page covers 1,171 premises: 934 with a bar or restaurant open today, 61 empty or closed, and the rest now used for something else or no longer listed.

## The idea that did not work

The project started with another question: **where in Madrid do bars last longer?** The plan was a map of the best and worst neighbourhoods. The data said no.

**Neighbourhoods do not repeat.** For the 102 neighbourhoods with at least 40 bars in both periods, I compared the share that were still the same business after five years:

| | Correlation between 2016-2021 and 2021-2026 |
|---|---|
| By neighbourhood | -0.03 |
| By district | -0.01 |

A good neighbourhood in one period says nothing about the next. The map would have looked convincing and been useless, so it is not here.

**A model does not help much either.** It learned from 2018-2022 and was tested on 2022-2026. AUC is 0.5 for a coin toss and 1 for a perfect model:

| What the model knows | AUC |
|---|---|
| Competition nearby | 0.496 |
| Kind of place | 0.514 |
| District | 0.521 |
| Chain or not | 0.526 |
| Terrace or not | 0.529 |
| History of the premises | 0.545 |
| Everything, logistic regression | 0.554 |
| Everything, boosted trees | 0.556 |

## The part that did

The best single group was the history of the premises itself. These are all the bars and restaurants of the city, grouped by how often the business had changed in the four years before:

| Changes in the previous four years | Same business after 4 years, 2018-2022 | Same business after 4 years, 2022-2026 |
|---|---|---|
| None | 71% | 76% |
| One | 67% | 71% |
| Two or more | **53%** (±4.5) | **58%** (±5.6) |

The gap appears in both periods. It is an average, too weak to predict what will happen to one bar, and it does not say why: it could be the rent, the street or the owners. So the page shows what happened in each premises and does not give a score.

## Cleaning the data

The source is the city's census of premises, with one file per month. I use one per year: December, except November for 2017 and today's file for 2026. Most of the work was here:

- **50,000 premises appear at once in 2024.** They are a new category (upper floors and offices), not openings. They are left out.
- **Placeholders look like names.** "MUESTRA" (sample), "S/R" (no sign) or "SIN DEFINIR" were being counted as new businesses.
- **Some premises have two names at the same time.** An early version saw them as a business that left and came back every year.
- **The text encoding changes twice** between 2014 and 2021.
- **School and hospital canteens** are in the same official group as restaurants. They are left out.

Two names count as the same business when they are at least 70% similar, ignoring words such as "bar" or "restaurante".

## Checks

- [`src/check_web.py`](src/check_web.py) takes 40 random premises and compares them with the original files, year by year, using separate code. In 510 checks of whether a bar or restaurant was open, there were no differences. It does not check the names.
- `pytest` runs 11 tests on the name cleaning and the timelines.

## Limits

- **A new name is not always a new owner.** The same owner may change the brand, and a sale that keeps the name is invisible.
- **The name comparison makes mistakes.** It counts "Cafetería Prosperidad" and "La Prospe Tapas Bar" as two businesses, and they may be one.
- **There is one picture per year.** A bar that opened and closed between two pictures does not appear, and dates are approximate.
- **The city can be late** to update a premises, and some districts are updated in bursts.
- **Nobody has used it yet.** I have not tested it with people who lease premises, or checked it in the street.

## Run it

Python 3.11 or later (tested with 3.13).

To see the page on your own computer, the data is already here:

```bash
python -m http.server 8000 --directory docs    # then open http://localhost:8000
```

To repeat everything from the original files:

```bash
pip install -r requirements.txt
python src/download.py         # about 1.3 GB
python src/neighbourhoods.py   # do neighbourhoods repeat?
python src/model.py            # the model and the table of changes
python src/build_web.py        # the data of the page
python src/check_web.py        # compares the page with the original files
python -m pytest
```

The 2026 file is the live one, which the city renews every day, so the numbers may differ a little. The ones here are from 22 December 2026. For another district, change `DISTRICT` and `NEIGHBOURHOODS` in [`src/build_web.py`](src/build_web.py), and the texts of the page.

| File | What it does |
|---|---|
| [`src/census.py`](src/census.py) | Reads the files, cleans the names and follows each premises |
| [`src/labels.py`](src/labels.py) | Makes the census text readable |
| [`src/build_web.py`](src/build_web.py) | Builds the timelines and the map |
| [`docs/index.html`](docs/index.html) | The page, without frameworks |

## Sources

- **Premises:** [Censo de locales, sus actividades y terrazas](https://datos.madrid.es/dataset/209548-0-censo-locales-historico), Ayuntamiento de Madrid, licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The files in `docs/` are derived from it. The city does not take part in this project or endorse it.
- **Neighbourhood borders:** [click_that_hood](https://github.com/codeforgermany/click_that_hood).

Created by [Jaime Montero Anaya](https://github.com/jaimemonteroanaya), with the help of Claude, an AI assistant.
