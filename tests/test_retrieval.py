"""Tests for offline TF-IDF retrieval (honest vector-search stand-in)."""
from __future__ import annotations


def test_kb_has_48_docs(retriever):
    assert len(retriever.docs) == 48
    assert len(retriever.doc_ids()) == 48


def test_search_returns_ranked_docs(retriever):
    results = retriever.search("Cardiorel dose")
    assert results
    assert results[0].doc_id.startswith("DOC-")
    assert all("Cardiorel" in (r.title + r.snippet) for r in results[:1])
    assert results[0].score > 0


def test_search_unknown_drug_returns_nothing(retriever):
    results = retriever.search("Zyloprim dose")
    assert results == []


def test_search_category_filter(retriever):
    results = retriever.search("Meridian Health Plan coverage",
                               categories=["coverage_access"])
    assert results
    assert all(r.category == "coverage_access" for r in results)


def test_search_category_filter_excludes_other_categories(retriever):
    results = retriever.search("Cardiorel",
                               categories=["sample_policies"])
    assert all(r.category == "sample_policies" for r in results)


def test_get_doc_round_trip(retriever):
    doc = retriever.get_doc("DOC-001")
    assert doc is not None
    assert doc["id"] == "DOC-001"
    assert retriever.get_doc("DOC-999") is None


def test_stopwords_do_not_match(retriever):
    assert retriever.search("What is the") == []
    assert retriever.search("Tell me about it") == []
