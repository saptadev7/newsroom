from newsroom.stance import passes_filter, score_story


def test_strong_keyword_passes():
    score, matches = score_story("Ram Mandir verdict delivered", None)
    assert passes_filter(score)
    assert any("ram mandir" in m for m in matches)


def test_single_strong_keyword_meets_threshold():
    # One strong keyword alone = 5/8 = 0.625 >= 0.6
    score, matches = score_story("Ayodhya ceremony today", None)
    assert score == 5 / 8
    assert passes_filter(score)


def test_medium_keywords_alone_do_not_pass():
    # Only medium keywords = 2/8 = 0.25 < 0.6
    score, matches = score_story("Diwali celebrations across India", None)
    assert not passes_filter(score)


def test_no_keywords_fails():
    score, matches = score_story("Stock market rises on global cues", None)
    assert not passes_filter(score)
    assert matches == []


def test_bengali_keyword_passes():
    score, matches = score_story("রামমন্দির উদ্বোধন আজ", None)
    assert passes_filter(score)
    assert any("রামমন্দির" in m for m in matches)


def test_strong_plus_medium_reaches_one():
    score, matches = score_story("Ram Mandir cow protection law passed", None)
    assert score == 1.0
    assert passes_filter(score)


def test_score_is_case_insensitive():
    score_upper, _ = score_story("RAM MANDIR Verdict", None)
    score_lower, _ = score_story("ram mandir verdict", None)
    assert score_upper == score_lower


def test_passes_filter_threshold():
    assert passes_filter(0.6)
    assert passes_filter(0.625)
    assert not passes_filter(0.59)
    assert not passes_filter(0.0)
