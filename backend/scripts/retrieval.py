import argparse
import json

from app.assistant.vector.schemas import SearchFilters
from app.assistant.vector.service import VectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Search the Vector DB for source passages")
    parser.add_argument("question")
    parser.add_argument("--program", required=True)
    parser.add_argument("--curriculum-version", required=True)
    parser.add_argument("--version")
    parser.add_argument("--limit", type=int, default=3)
    args = parser.parse_args()
    store = VectorStore.from_settings()
    try:
        results = store.search(
            "bylaw",
            args.question,
            SearchFilters(
                program=args.program,
                curriculum_version=args.curriculum_version,
                version=args.version,
            ),
            limit=args.limit,
        )

        print(json.dumps([result.model_dump(mode="json") for result in results], indent=2))
        if not results:
            print("No matching passages found. No other curriculum was used.")
    finally:
        store.client.close()


if __name__ == "__main__":
    main()
