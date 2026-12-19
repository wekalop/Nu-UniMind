import argparse
from pathlib import Path

from app.assistant.vector.ingestion import chunk_pages, extract_pages, read_procedure
from app.assistant.vector.schemas import DocumentMetadata
from app.assistant.vector.service import VectorStore

SOURCES = Path(__file__).resolve().parents[2] / "data/sources"
SOURCE = SOURCES / "bylaws/nu-ai-bylaws-2019.pdf"
NEW_BYLAW_VERSION = "22-23"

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

DOCUMENTS = {
    "ai-bylaws-2019": METADATA,
    "bi-bylaws-2018": DocumentMetadata(
        document_id="nu-itcs-bi-bylaws",
        title="NU Biomedical Informatics Program Bylaws 2018",
        kind="bylaw",
        program="bsc-bi",
        curriculum_version="2018",
        version="2018",
        source_file="nu-bi-bylaws-2018.pdf",
        section_pattern=METADATA.section_pattern,
        section_start_pattern=METADATA.section_start_pattern,
    ),
    "cs-bylaws-2017": DocumentMetadata(
        document_id="nu-itcs-cs-bylaws",
        title="NU Computer Science Program Bylaws 2017",
        kind="bylaw",
        program="bsc-cs",
        curriculum_version="2017",
        version="2017",
        source_file="nu-cs-bylaws-2017.pdf",
        section_pattern=METADATA.section_pattern,
        section_start_pattern=METADATA.section_start_pattern,
    ),
    "ai-spec-22-23": DocumentMetadata(
        document_id="nu-itcs-ai-specification",
        title="NU Artificial Intelligence Program Specification 2022-2023",
        kind="bylaw",
        program="bsc-ai",
        curriculum_version=NEW_BYLAW_VERSION,
        version=NEW_BYLAW_VERSION,
        source_file="nu-ai-specification-22-23.pdf",
    ),
    "bi-spec-22-23": DocumentMetadata(
        document_id="nu-itcs-bi-specification",
        title="NU Biomedical Informatics Program Specification 2022-2023",
        kind="bylaw",
        program="bsc-bi",
        curriculum_version=NEW_BYLAW_VERSION,
        version=NEW_BYLAW_VERSION,
        source_file="nu-bi-specification-22-23.pdf",
        header_patterns=[r"^\(2020/2021\)$"],
    ),
    "cs-spec-22-23": DocumentMetadata(
        document_id="nu-itcs-cs-specification",
        title="NU Computer Science Program Specification 2022-2023",
        kind="bylaw",
        program="bsc-cs",
        curriculum_version=NEW_BYLAW_VERSION,
        version=NEW_BYLAW_VERSION,
        source_file="nu-cs-specification-22-23.pdf",
        header_patterns=[r"^Program: Master of Science$", r"^\(2016/2017\)$"],
    ),
}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest NU documents and procedures into the Vector DB"
    )
    parser.add_argument("sources", nargs="*", metavar="SOURCE")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--all", action="store_true", help="Ingest all program documents and procedures"
    )
    group.add_argument("--procedures", action="store_true", help="Ingest Markdown procedure guides")
    parser.add_argument("--dry-run", action="store_true", help="Check extraction without uploading")
    parser.epilog = "Available sources: " + ", ".join(DOCUMENTS)
    args = parser.parse_args()
    if (args.all or args.procedures) and args.sources:
        parser.error("Choose --all, --procedures, or name individual program documents")
    keys = (
        []
        if args.procedures
        else (
            list(DOCUMENTS) if args.all else list(dict.fromkeys(args.sources or ["ai-bylaws-2019"]))
        )
    )
    unknown = set(keys) - DOCUMENTS.keys()
    if unknown:
        parser.error("Unknown sources: " + ", ".join(sorted(unknown)))

    guides = []
    if args.all or args.procedures:
        paths = sorted((SOURCES / "procedures").glob("*.md"))
        if not paths:
            parser.error("No Markdown guides found in data/sources/procedures")
        guides = [read_procedure(path) for path in paths]

    store = None
    try:
        for key in keys:
            metadata = DOCUMENTS[key]
            folder = (
                "specifications" if metadata.curriculum_version == NEW_BYLAW_VERSION else "bylaws"
            )
            path = SOURCES / folder / metadata.source_file
            pages = extract_pages(path, metadata.header_patterns)
            chunks = chunk_pages(pages, metadata)
            print(f"Parsed {path.name}: {len(pages)} pages, {len(chunks)} chunks.")
            if not args.dry_run:
                if store is None:
                    store = VectorStore.from_settings()
                print(
                    f"Stored {store.ingest(chunks)} chunks from {path.name} in {store.collection}"
                )
        for guide in guides:
            print(f"Parsed {guide.source_file}: 1 procedure passage.")
            if not args.dry_run:
                if store is None:
                    store = VectorStore.from_settings()
                print(
                    f"Stored {store.ingest([guide])} passage from {guide.source_file} "
                    f"in {store.collection}"
                )
    finally:
        if store is not None:
            store.client.close()


if __name__ == "__main__":
    main()
