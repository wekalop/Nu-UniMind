import argparse
from pathlib import Path

from app.assistant.vector.ingestion import chunk_pages, extract_pages
from app.assistant.vector.schemas import DocumentMetadata
from app.assistant.vector.service import VectorStore

SOURCE = Path(__file__).resolve().parents[2] / "data/sources/bylaws/nu-ai-bylaws-2019.pdf"

METADATA = DocumentMetadata(
    document_id="nu-itcs-ai-bylaws",
    title="NU Artificial Intelligence Program Bylaws 2019",
    kind="bylaw",
    program="bsc-ai",
    curriculum_version="2019",
    version="2019",
    source_file=SOURCE.name,
    header_patterns=[r"^برنامج الذكاء"],
    section_pattern=(
        r"(?:(?<=\n\n)|\A)[A-Z]{2,5}[ \t]+\d{3}"
        r"(?:[ \t]*(?:/|and)[ \t]*[A-Z]{2,5}[ \t]+\d{3})*"
        r"[ \t]*:?[ \t]*(?:\(\d+[ \t]*(?:CH)?\)[ \t]*)?(?P<title>[^\n]+)"
    ),
    section_start_pattern=r"^COURSE DESCRIPTIONS\s*$",
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest the AI bylaws into the Vector DB")
    parser.add_argument("--dry-run", action="store_true", help="Check extraction without uploading")
    args = parser.parse_args()
    pages = extract_pages(SOURCE, METADATA.header_patterns)
    chunks = chunk_pages(pages, METADATA)
    print(f"Parsed {SOURCE.name}: {len(pages)} pages, {len(chunks)} chunks.")
    if not args.dry_run:
        store = VectorStore.from_settings()
        try:
            print(f"Stored {store.ingest(chunks)} chunks in {store.collection}")
        finally:
            store.client.close()


if __name__ == "__main__":
    main()
