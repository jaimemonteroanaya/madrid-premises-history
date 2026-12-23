import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import labels
from build_web import count_businesses, timeline
from census import SAME_NAME, clean_name, follow, similarity


@pytest.mark.parametrize("text, expected", [
    ("Bar-Restaurante LA PEÑA", "PENA"),
    ("CAFETERIA", ""),            # says nothing about the business
    ("MUESTRA", ""),              # placeholder
    ("S/R", ""),
    (None, "")])
def test_clean_name(text, expected):
    assert clean_name(text) == expected


def test_similarity():
    assert similarity("RINCONCITO CUZQUEO", "RINCONCITO CUZQUENO") >= SAME_NAME
    assert similarity("HUMO", "ROSALY") < SAME_NAME
    # Two names at once: one of them is enough
    assert similarity("MOMA|CONSENTIDA", "CONSENTIDA") == 100


def premises(*years):
    """years: (year, situation, name, is it food)"""
    return pd.DataFrame([{"year": y, "desc_situacion_local": s, "open": s == "Abierto",
                          "rotulo": n, "name": clean_name(n), "food": f,
                          "desc_epigrafe": "RESTAURANTE" if f else None}
                         for y, s, n, f in years])


def test_timeline_joins_years_and_shows_gaps():
    stages = timeline(premises((2014, "Abierto", "ROSALY", True), (2015, "Abierto", "ROSALY", True),
                               (2016, "Cerrado", "SIN ACTIVIDAD", False),
                               (2017, "Abierto", "HUMO", True)))
    assert [(s["state"], s["from"], s["to"]) for s in stages] == [
        ("h", 2014, 2015), ("v", 2016, 2016), ("h", 2017, 2017)]


def test_a_placeholder_is_not_a_new_business():
    stages = timeline(premises((2014, "Abierto", "ROSALY", True), (2015, "Abierto", "MUESTRA", True),
                               (2016, "Abierto", "ROSALY", True)))
    assert len(stages) == 1


def test_a_business_that_comes_back_counts_once():
    stages = timeline(premises((2014, "Abierto", "ROSALY", True), (2015, "Abierto", "HUMO", True),
                               (2016, "Abierto", "ROSALY", True)))
    assert len(stages) == 3 and count_businesses(stages) == 2


def test_follow():
    def year(rows):
        return pd.DataFrame(rows, columns=["id", "open", "food", "name"]).set_index("id").assign(
            id_barrio_local="1", desc_distrito_local="X", desc_epigrafe="BAR")
    a = year([(1, True, True, "HUMO"), (2, True, True, "HUMO"), (3, True, True, "HUMO"),
              (4, True, True, "HUMO")])
    b = year([(1, True, True, "HUMO"), (2, True, True, "ROSALY"), (3, False, False, ""),
              (4, True, True, "")])
    d = follow({2018: a, 2022: b}, a, 2018, 2022)
    assert d.same.tolist() == [True, False, False, False]
    assert d.still_food.tolist() == [True, True, False, True]
    assert d.comparable.tolist() == [True, True, True, False]  # 4: open, but we cannot tell


def test_labels():
    assert labels.street("CALLE ", "PRINCIPE DE VERGARA  ") == "Calle Príncipe de Vergara"
    assert labels.title("AVENIDA PIO XII") == "Avenida Pío XII"
    assert labels.business_name("EL BALC0N DEL JERTE") == "EL BALCÓN DEL JERTE"
    assert labels.activity("COMERCIO AL POR MENOR DE MUEBLES") == "Tienda: muebles"
