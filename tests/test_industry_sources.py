from sharia_screener import ScreenEngine
from test_unified_profile import provider  # noqa: F401  (fixture)


def test_result_names_the_source_of_each_industry_match(provider):
    result = ScreenEngine(provider()).screen("JPM")
    hit = [m for m in result.industry_matches if m["classification"] == "prohibited"][0]
    assert hit["from"] == "SEC submissions (sic, sicDescription)"
    assert "from SEC submissions (sic, sicDescription)" in result.report
