from security.explanation_check import ScoreResult, check_explanation, render

RESULT = ScoreResult(
    score=72,
    score_version="v1",
    factors={"rut_phase": 40.0, "cold_front": 20.0, "moon_phase": 12.0},
    missing=("wind",),
    sources=("noaa-2026-12-06", "tpwd-rut-guide"),
)


def good_draft(**overrides):
    draft = {
        "stated_score": 72,
        "text": "Today's score is 72. Peak rut phase and a cold front drive it. "
        "Wind data is missing, so it was not counted.",
        "cited_sources": ["noaa-2026-12-06", "tpwd-rut-guide"],
    }
    draft.update(overrides)
    return draft


def test_valid_explanation_passes():
    assert check_explanation(RESULT, good_draft()).ok


def test_wrong_stated_score_rejected():
    assert not check_explanation(RESULT, good_draft(stated_score=82)).ok


def test_wrong_score_in_text_rejected():
    draft = good_draft(text="The score is 82 because of the rut. Wind data is missing.")
    assert not check_explanation(RESULT, draft).ok


def test_unapproved_source_rejected():
    assert not check_explanation(RESULT, good_draft(cited_sources=["random-blog"])).ok


def test_no_sources_rejected():
    assert not check_explanation(RESULT, good_draft(cited_sources=[])).ok


def test_missing_input_described_as_measured_rejected():
    draft = good_draft(text="Score 72. A steady north wind helps movement.")
    assert not check_explanation(RESULT, draft).ok


def test_url_rejected():
    text = "Score 72. See http://example.invalid. Wind data is missing."
    draft = good_draft(text=text)
    assert not check_explanation(RESULT, draft).ok


def test_malformed_draft_rejected():
    assert not check_explanation(RESULT, "just a string").ok
    assert not check_explanation(RESULT, {"text": "hi"}).ok


def test_render_shows_python_score_when_explanation_fails():
    out = render(RESULT, good_draft(stated_score=99))
    assert "Score: 72" in out
    assert "Explanation unavailable." in out


def test_render_shows_explanation_when_valid():
    out = render(RESULT, good_draft())
    assert "Score: 72" in out and "cold front" in out
