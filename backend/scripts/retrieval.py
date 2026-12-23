import argparse
import json
from typing import get_args

from app.assistant.vector.schemas import DocumentKind, SearchFilters
from app.assistant.vector.service import VectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Search the Vector DB for source passages")
    parser.add_argument("question")
    parser.add_argument("--kind", choices=get_args(DocumentKind), default="bylaw")
    parser.add_argument("--program")
    parser.add_argument("--curriculum-version")
    parser.add_argument("--document-id")
    parser.add_argument("--version")
    parser.add_argument("--limit", type=int, default=3)
    args = parser.parse_args()
    if args.kind == "bylaw" and (not args.program or not args.curriculum_version):
        parser.error("Bylaw search requires --program and --curriculum-version")
    store = VectorStore.from_settings()
    try:
        results = store.search(
            args.kind,
            args.question,
            SearchFilters(
                program=args.program,
                curriculum_version=args.curriculum_version,
                document_id=args.document_id,
                version=args.version,
            ),
            limit=args.limit,
        )

        print(json.dumps([result.model_dump(mode="json") for result in results], indent=2))
        if not results:
            print("No passages matched the supplied filters.")
    finally:
        store.client.close()


if __name__ == "__main__":
    main()
