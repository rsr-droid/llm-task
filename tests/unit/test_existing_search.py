"""The given retrieval code and data: these pass from the start."""

from triage.evals.retrieval import load_retrieval_cases
from triage.search import Chunk, KeywordIndex, load_policies


def test_policies_load_by_file_name():
    policies = load_policies()
    assert sorted(policies) == [
        "app-access",
        "card-freezing",
        "fraud-refunds",
        "overdraft-fees",
        "payment-limits",
        "replacement-cards",
    ]


def test_retrieval_cases_cover_every_policy():
    cases = load_retrieval_cases()
    assert len(cases) == 16
    assert {case.expected_policy for case in cases} == set(load_policies())


def test_keyword_index_ranks_by_shared_words():
    index = KeywordIndex()
    index.add([Chunk(f"{policy_id}#1", policy_id, text) for policy_id, text in load_policies().items()])
    [top] = index.search("unfreeze my card in the app", k=1)
    assert top.chunk.policy == "card-freezing"
    assert index.search("zzz qqq", k=3, min_score=0.01) == []
