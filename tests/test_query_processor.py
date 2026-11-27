from app.retrieval.query_processor import QueryProcessor


def test_compare_is_normalized_without_synonym_noise():
    processor = QueryProcessor()
    assert processor.process(
        "  Which performance metrics are used to compare   models?  "
    ) == "Which performance metrics are used to evaluate models?"


def test_comparing_and_comparison_are_normalized():
    processor = QueryProcessor()
    assert processor.process("Comparing models") == "Evaluating models"
    assert processor.process("A comparison of models") == "A evaluation of models"


def test_unrelated_query_is_only_whitespace_normalized():
    processor = QueryProcessor()
    assert processor.process("  What   is TF-IDF? ") == "What is TF-IDF?"


def test_empty_query_returns_empty_string():
    assert QueryProcessor().process("") == ""
