"""Independent examples for comparison of stated and elapsed durations."""
import pytest

from team_memory.answering.year_duration import compare_years, render_year_claims


@pytest.mark.parametrize(("expression", "op", "reported", "elapsed"), [
    ("more than", "gt", True, False), ("at least", "ge", True, True),
    ("less than", "lt", False, False), ("at most", "le", False, True),
    ("no more than", "le", False, True), ("no fewer than", "ge", True, True),
])
def test_threshold_boundaries(expression, op, reported, elapsed):
    question = f"Did the Vale project last {expression} 30 years?"
    source = "Restoration began later. The Vale project lasted 31 years (1890–1920)."
    result = compare_years(question, ["Some background.", source, source])
    assert (result["stated"], result["elapsed"], result["threshold"]) == (31, 30, 30)
    assert (result["comparator"], result["explicit_result"], result["elapsed_result"]) == (op, reported, elapsed)
    assert result["source_index"] == 1
    assert source[result["excerpt_start"]:result["excerpt_end"]] == result["excerpt"]
    reported_text, elapsed_text = render_year_claims(question, result)
    assert "31 years" in reported_text and "1890 AD" in elapsed_text and "1920 AD" in elapsed_text


@pytest.mark.parametrize(("expression", "op"), [("이상", "ge"), ("이하", "le"), ("초과", "gt"), ("미만", "lt")])
def test_korean_year_bounds(expression, op):
    question = f"아란의 재위 기간은 30년 {expression}인가요?"
    result = compare_years(question, ["아란은 기원전 90년부터 60년까지 총 31년간 재위했다."])
    assert (result["comparator"], result["era"], result["stated"], result["elapsed"]) == (op, "BC", 31, 30)
    assert "기원전 90년" in render_year_claims(question, result)[1]


@pytest.mark.parametrize("passage", [
    "Other kings ruled for 80 years followed by the Nara dynasty, which ruled for 31 years from 90 to 60 BC.",
    "The Nara dynasty ruled from 90 B.C.E. to 60 B.C.E., a span of 31 years.",
    "The Nara dynasty ruled for 31 years (BC 90–60).",
])
def test_ancient_range(passage):
    result = compare_years("In the history of the coast did the Nara dynasty rule for over 30 years?", [passage])
    assert (result["start"], result["end"], result["elapsed"], result["era"]) == (90, 60, 30, "BC")


@pytest.mark.parametrize("passage", [
    "The Vale project lasted 31 years. It ran from 1890 to 1920.",
    "The Vale project lasted 31 years, and the mine ran from 1890 to 1920.",
    "The Vale project lasted 31 years from around 1890 to 1920.",
    "The Vale project lasted 31 years from 1890 to 1920 inclusive.",
    "The Vale project lasted 31 years from 20 BC to 10 AD.",
    "The Vale project lasted 31 years from 1920 to 1890.",
    "The Vale project lasted 31 years from 1890 to 1920 and another 14 years until 1934.",
    "The Vale project met the Mica board, which lasted 31 years from 1890 to 1920.",
    "Mica, a partner of the Vale project, lasted 31 years from 1890 to 1920.",
    "The Vale project ran and Mica lasted 31 years from 1890 to 1920.",
    "The Vale project lasted 31 years preparing for expeditions from 1890 to 1920.",
    "The Vale project's successor lasted 31 years from 1890 to 1920.",
])
def test_declines_unbound_or_ambiguous_claim(passage):
    assert compare_years("Did the Vale project last for over 30 years?", [passage]) is None


def test_declines_other_event_or_conflicting_report():
    q = "Did Silas reign for over 30 years?"
    passage = "Silas reigned for 31 years from 1820 to 1850."
    assert compare_years(q, ["Silas served as treasurer for 31 years from 1820 to 1850."]) is None
    assert compare_years(q, [passage, "Silas reigned for 28 years."]) is None
    assert compare_years(q, [passage, "A second source says Silas reigned for only 28 years."]) is None
    assert compare_years(q, [passage, "Silas reigned for 28 years from 1820 to 1848."]) is None


def test_non_duration_query():
    assert compare_years("How many years did the Vale project last?", []) is None
