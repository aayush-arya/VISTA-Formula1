"""Rules chunking and retrieval. The corpus is a FICTIONAL, hand-written one, not FIA text."""
from pathlib import Path

from vista.copilot.rules import (
    RuleChunk,
    RuleIndex,
    chunk_regulations,
    load_local_corpus,
    tokenize,
)

TEXT = """Preamble line before any article.
ARTICLE 5: Safety vehicle
5.1 The safety vehicle may be deployed when track conditions are dangerous.
5.2 Cars must slow down and may not overtake while the safety vehicle is on track.
ARTICLE 6: Pit lane
6.1 The pit lane speed limit is fixed for the whole event.
Extra line continuing clause 6.1.
"""


def test_chunks_carry_article_metadata_and_clause_ids():
    chunks = chunk_regulations(TEXT, season=2099, synthetic=True)
    ids = [c.id for c in chunks]
    assert ids == ["2099:5.1", "2099:5.2", "2099:6.1"]
    assert chunks[0].article == "5" and chunks[0].title == "Safety vehicle"
    assert all(c.synthetic and c.season == 2099 for c in chunks)
    assert "Extra line continuing clause 6.1." in chunks[2].text  # continuation lines are kept
    assert not any("Preamble" in c.text for c in chunks)  # text before an article has no article


def test_article_without_clauses_becomes_one_chunk():
    chunks = chunk_regulations("ARTICLE 9: Flags\nA yellow flag means danger.\n", season=1)
    assert [c.id for c in chunks] == ["1:9"] and "yellow flag" in chunks[0].text


def _index() -> RuleIndex:
    chunks = chunk_regulations(TEXT, 2099, synthetic=True) + chunk_regulations(
        "ARTICLE 5: Safety vehicle\n5.1 In this older season the vehicle never left the pit lane.\n",
        2098, synthetic=True,
    )
    return RuleIndex(chunks)


def test_search_finds_the_relevant_clause_first():
    hits = _index().search("can cars overtake behind the safety vehicle", season=2099)
    assert hits[0].chunk.id == "2099:5.2"


def test_season_filter_is_applied_before_ranking():
    only_old = _index().search("safety vehicle", season=2098, k=5)
    assert {h.chunk.season for h in only_old} == {2098}
    both = _index().search("safety vehicle", k=5)
    assert {h.chunk.season for h in both} == {2098, 2099}


def test_unmatched_or_empty_queries_return_nothing():
    idx = _index()
    assert idx.search("zebra giraffe", season=2099) == []
    assert idx.search("the of and", season=2099) == []  # only stopwords
    assert RuleIndex([]).search("anything") == []
    assert idx.search("safety vehicle", season=1900) == []


def test_k_limits_results_and_tokenizer_drops_stopwords():
    assert len(_index().search("pit lane speed limit safety vehicle", k=1)) == 1
    assert tokenize("The pit lane IS fixed") == ["pit", "lane", "fixed"]


def test_local_corpus_reads_only_season_named_files(tmp_path: Path):
    (tmp_path / "2099.txt").write_text(TEXT, encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ARTICLE 1: Ignored\n1.1 not a season file\n", encoding="utf-8")
    assert {c.season for c in load_local_corpus(tmp_path)} == {2099}


def test_rule_chunk_is_immutable():
    c = RuleChunk("1:1", 1, "1", "t", "x")
    try:
        c.text = "y"  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("RuleChunk should be frozen")
