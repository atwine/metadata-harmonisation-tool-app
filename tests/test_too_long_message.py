"""Text over a length limit is refused with one plain sentence, not validation JSON."""


def put(app_client, **fields):
    return app_client.put("/api/mappings/ST/variable/age", json={"codebook_var": "age", "marked": "Successfully mapped", **fields})


def test_a_note_over_500_characters_gets_a_plain_message(app_client, initialised_study):
    r = put(app_client, notes="x" * 501)
    assert r.status_code == 422
    assert r.json()["detail"] == "Too long: notes can be at most 500 characters."


def test_two_long_fields_are_both_named(app_client, initialised_study):
    r = put(app_client, notes="x" * 501, transformation_instructions="y" * 501)
    assert r.json()["detail"] == (
        "Too long: notes can be at most 500 characters. "
        "Too long: transformation instructions can be at most 500 characters."
    )


def test_the_refused_text_is_not_sent_back(app_client, initialised_study):
    assert "xxxx" not in put(app_client, notes="x" * 501).text


def test_500_characters_is_still_accepted(app_client, initialised_study):
    assert put(app_client, notes="x" * 500).status_code == 200


def test_other_refusals_keep_their_usual_shape(app_client, initialised_study):
    r = put(app_client, marked="not a real status")
    assert r.status_code == 422 and isinstance(r.json()["detail"], list)
