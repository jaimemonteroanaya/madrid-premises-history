"""Turns census text (capitals, no accents, typing errors) into something readable in Spanish."""
import re
import unicodedata

ACCENTED = """Príncipe López María Corazón Damián América Agustín Andrés Jiménez República Félix Sánchez
Fernández Joaquín Silíceo Carrión Gutiérrez García Velázquez Rodríguez José Perú Jesús Marín Pérez
Pechuán Pío Potosí Travesía Lázaro Martín Platerías Núñez Salmón Marqués Ordóñez Bernabéu Tucumán
Álvarez Guzmán Aragón Pinzón Martínez Díez Menéndez Luján Manjón Víctor Ramón Chamartín Estación
Panamá Santillán""".split()


def plain(word):
    """Lower case without accents, but keeping the ñ, as the census writes it."""
    word = word.lower().replace("ñ", "~")
    word = unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode()
    return word.replace("~", "ñ")


ACCENTS = {plain(w): w for w in ACCENTED}
SMALL_WORDS = {"De", "Del", "La", "Las", "Los", "El", "Y"}
FULL_STREET = {"Avenida Alberto Alcocer": "Avenida de Alberto Alcocer",
               "Avenida América": "Avenida de América",
               "Paseo Castellana": "Paseo de la Castellana",
               "Paseo La Habana": "Paseo de la Habana", "Paseo la Habana": "Paseo de la Habana",
               "Avenida Concha Espina": "Avenida de Concha Espina"}
FULL_NEIGHBOURHOOD = {"Hispanoamerica": "Hispanoamérica", "Ciudad Jardin": "Ciudad Jardín"}

KIND_WORDS = {
    "cafeteria": "cafetería", "peluqueria": "peluquería", "estetica": "estética",
    "rapida": "rápida", "chocolateria": "chocolatería", "heladeria": "heladería",
    "salon": "salón", "clinicas medicas": "clínica", "panaderia": "panadería",
    "bolleria": "bollería", "pasteleria": "pastelería", "alimenticios": "alimentación",
    "cafe ": "café ", "gestion": "gestión", "reparacion": "reparación", "te y": "té y",
    "bar especial sin actuaciones": "bar de copas",
    "bar especial con actuaciones": "bar con actuaciones", " n.c.o.p.": "",
    "espectaculo": "espectáculo", "restauracion": "restauración",
    "productos alimentación": "alimentación", "restaurantes de comida": "comida",
    "restaurantes de cómida": "comida", "perfumeria y cosmetica": "perfumería y cosmética",
    "articulos": "artículos", "colchoneria": "colchonería", "carniceria": "carnicería",
    "informaticos": "informáticos", "electricas": "eléctricas"}


def title(text):
    words = []
    for i, word in enumerate(" ".join(text.split()).title().split(" ")):
        if re.fullmatch("[XVI]+", word.upper()):
            word = word.upper()  # Pío XII
        elif i and word in SMALL_WORDS:
            word = word.lower()
        words.append(word)
    return re.sub(r"[^\W\d_]+", lambda m: ACCENTS.get(m[0].lower(), m[0]), " ".join(words))


def street(kind, name):
    text = title(kind + " " + name)
    return FULL_STREET.get(text, text)


def business_name(text):
    """The census has a zero in place of some Ó, and 'EROA' in place of 'ERÍA'."""
    text = re.sub(r'"+$', "", text).replace('""', '"').strip()
    text = re.sub(r"(?<=[A-ZÑ]{2})0(?=[A-Z])", "Ó", text)
    text = re.sub(r"(?<=L)0(?=PEZ)|(?<=M)0(?=NICA)", "Ó", text)
    return re.sub(r"EROA\b", "ERÍA", text)


def activity(text):
    """Shortens the official activity: 'COMERCIO AL POR MENOR DE MUEBLES' -> 'Tienda: muebles'."""
    if not text or "NULO" in text.upper() or "ASIGNAR" in text.upper():
        return ""
    text = re.sub(r"\s*\(.*?\)", "", text)
    text = re.sub(r"(?i)^(otro )?com(ercio|\.)? ?(al por )?menor (de |en )?", "Tienda: ", text)
    text = re.split(r",|: b", text)[0].strip().lower()
    if "intermediaci" in text:
        return "Banco"
    if "no especializados" in text:
        return "Supermercado"
    for wrong, right in KIND_WORDS.items():
        text = text.replace(wrong, right)
    text = re.sub(r" (en establec\S* especializados|sin obrador|con obrador|con vendedor"
                  r"|y auxiliares de oficina y servicios de reprografia|con consumo)", "", text)
    return text[:1].upper() + text[1:]
