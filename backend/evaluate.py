import json
from pathlib import Path

from .src.ingest import load_policy_chunks
from .src.rag import PolicyRAG


BASE_DIR = Path(__file__).resolve().parent.parent
PDF_PATH = BASE_DIR / "data" / "community_library_policy_document.pdf"


def main() -> None:
    rag = PolicyRAG(PDF_PATH, load_policy_chunks(PDF_PATH))
    tests = json.loads(
        (BASE_DIR / "evaluation" / "test_questions.json").read_text(
            encoding="utf-8"
        )
    )

    passed = 0
    for test in tests:
        result = rag.ask(test["question"])
        answer = result.answer.lower()
        terms_passed = all(term.lower() in answer for term in test["contains"])
        source_passed = bool(result.sources)
        success = terms_passed and source_passed
        passed += int(success)
        print(
            f"{'PASS' if success else 'FAIL'} | {test['question']} "
            f"| mode={result.mode}"
        )
        print(f"  Answer: {result.answer}")

    print(f"\nResult: {passed}/{len(tests)} passed")


if __name__ == "__main__":
    main()
