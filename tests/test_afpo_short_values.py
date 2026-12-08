"""The AfPO lookup only guesses when the whole value is close to a name.

The old guess (rapidfuzz WRatio) scored any short text found inside a longer
name at 90: a column of codes (X, B, K) and placeholders ("unk", "oth") came
back as real populations. A guess now needs the whole value to be close to a
name (typos), or one whole word of it to be a known name ("Luo tribe").
"""

import pytest


def lookup(client, values):
    r = client.post("/api/afpo/lookup", json={"study": "S", "variable_name": "eth", "values": values})
    assert r.status_code == 200, r.text
    return {x["input_value"]: x for x in r.json()["results"]}


@pytest.mark.parametrize("code", ["X", "K", "AB", "o ", "unk", "oth", "mal", "kik"])
def test_codes_and_placeholders_are_not_matched(app_client, code):
    result = lookup(app_client, [code])[code]

    assert result["afpo_id"] is None


@pytest.mark.parametrize("name, canonical", [("Ga", "Ga-Adangbe"), ("Ibo", "Igbo"), ("Ewe", "Ewe"), ("zulu", "Zulu")])
def test_short_real_names_still_match_exactly(app_client, name, canonical):
    result = lookup(app_client, [name])[name]

    assert result["canonical_name"] == canonical
    assert result["matched_via"] in ("exact", "synonym")


@pytest.mark.parametrize("typo, canonical", [("Yorub", "Yoruba"), ("Masai", "Maasai"), ("Swahilli", "Swahili"), ("Akann", "Akan")])
def test_misspellings_of_the_whole_name_are_still_matched(app_client, typo, canonical):
    result = lookup(app_client, [typo])[typo]

    assert result["canonical_name"] == canonical
    assert result["matched_via"] == "fuzzy"


@pytest.mark.parametrize("value, canonical", [("Luo tribe", "Luo"), ("Kikuyu people", "Kikuyu")])
def test_a_known_name_as_one_word_of_the_value_is_matched(app_client, value, canonical):
    result = lookup(app_client, [value])[value]

    assert result["canonical_name"] == canonical
    assert result["matched_via"] == "word"
