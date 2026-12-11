"""Hierarchy of legal norms (lower numeric value means higher rank)."""
# Plate-forme du 26 janvier 1994, article 42, JO 6, p. 14: the President
# legislated by décret législatif pending installation of the transitional council.
# Both corpus instruments (94-03 and 94-09) expressly invoke this provision.
# https://www.joradp.dz/FTP/jo-francais/1994/F1994006.PDF#page=14
LEGAL_HIERARCHY = {
    "constitution": 1,
    "loi": 2,
    "ordonnance": 2,            # Même force juridique que la loi en droit algérien
    "decret_legislatif": 2,     # Legislative power under Article 42, cited above.
    "decret_presidentiel": 3,
    "decret_executif": 3,
    "decret": 3,
    "arrete_interministeriel": 4,
    "arrete_ministeriel": 4,
    "arrete": 4,
    "circulaire": 5,            # Consigne interne sans valeur législative
    "instruction": 5,
}

RANK_LEVELS = {1: "Constitution", 2: "Law, ordinance or legislative decree", 3: "Decree", 4: "Order", 5: "Circular"}


def rank_conflict(text_a: dict, text_b: dict) -> dict | None:
    """Return the higher-ranked text; ties have no higher-ranked text."""
    if text_a["rank_level"] == text_b["rank_level"]:
        return None
    return text_a if text_a["rank_level"] <= text_b["rank_level"] else text_b

