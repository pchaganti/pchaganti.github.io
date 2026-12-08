from pocketflow import Flow

from .nodes import EndNode, FetchHeadlinesNode, GenerateHaiku, ValidateHaiku


def create_haiku_flow():
    fetch = FetchHeadlinesNode()
    generate = GenerateHaiku()
    validate = ValidateHaiku()
    end = EndNode()

    # FetchHeadlinesNode → GenerateHaiku
    fetch - "default" >> generate

    # GenerateHaiku → ValidateHaiku
    generate - "default" >> validate

    # ValidateHaiku: "valid" → end, "invalid" → regenerate
    validate - "valid" >> end
    validate - "invalid" >> generate

    return Flow(start=fetch)
