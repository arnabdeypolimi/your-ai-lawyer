"""Build or update the ChromaDB vector index from compiled notes and raw law chunks."""

import argparse
import sys
from collections import Counter
from pathlib import Path

import chromadb
import frontmatter
from rich.console import Console
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn

from src.store import open_chroma
from src.compiler.parser import PARSER_VERSION, LawDocument, iter_laws, parse_law

ROOT = Path(__file__).parents[2]
KNOWLEDGE_DIR = ROOT / "knowledge"
CHROMA_DIR = ROOT / "data" / "chroma"

console = Console()

MAX_DOC_CHARS = 2000  # characters per indexed document (about 500 tokens)
UPSERT_BATCH = 1000


def _get_collections(client: chromadb.PersistentClient):
    compiled = client.get_or_create_collection(
        "compiled",
        metadata={"hnsw:space": "cosine"},
    )
    raw_chunks = client.get_or_create_collection(
        "raw_chunks",
        metadata={"hnsw:space": "cosine"},
    )
    return compiled, raw_chunks


def _chunk_text(text: str, max_chars: int = MAX_DOC_CHARS) -> list[str]:
    """Group paragraphs into chunks of at most max_chars; split any longer paragraph on its own."""
    pieces: list[str] = []
    for para in text.split("\n\n"):
        while len(para) > max_chars:
            cut = para.rfind(" ", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            pieces.append(para[:cut])
            para = para[cut:].lstrip()
        pieces.append(para)

    chunks, current = [], ""
    for para in pieces:
        if len(current) + len(para) + 2 > max_chars and current:
            chunks.append(current.strip())
            current = para
        else:
            current += "\n\n" + para if current else para
    if current.strip():
        chunks.append(current.strip())
    return chunks


def law_records(doc: LawDocument, source_path: str) -> list[tuple[str, str, dict]]:
    """(doc id, text, metadata) for every raw-chunk document of one law.

    Each article or disposition becomes `raw:<id>:art<N>`; one too long for a single
    document continues as `art<N>#2`, `art<N>#3`... A number that appears again in the
    same law (a decree's own articles followed by the code it approves) gets `@2`, `@3`.
    Text outside any article (preamble, annexes) becomes `raw:<id>:chunk<N>`.
    """
    base_meta = {
        "identifier": doc.identifier,
        "title": doc.title,
        "country": doc.country,
        "jurisdiction": doc.jurisdiction,
        "rank": doc.rank,
        "status": doc.status,
        "last_updated": doc.last_updated,
        "source_url": doc.source,
        "source_path": source_path,
        "type": "raw_chunk",
        "parser_version": PARSER_VERSION,
    }
    records: list[tuple[str, str, dict]] = []
    seen: Counter[str] = Counter()
    for art in doc.articles:
        seen[art.number] += 1
        base_id = f"raw:{doc.identifier}:art{art.number.replace(' ', '')}"
        if seen[art.number] > 1:
            base_id += f"@{seen[art.number]}"
        header = f"{art.label}. {art.title}" if art.title else art.label
        meta = {**base_meta, "article_num": art.number, "article_label": art.label, "article_title": art.title}
        parts = _chunk_text(art.text, MAX_DOC_CHARS - len(header) - 1) or [""]
        for i, part in enumerate(parts):
            doc_id = base_id if i == 0 else f"{base_id}#{i + 1}"
            records.append((doc_id, f"{header}\n{part}".strip(), meta))
    for i, chunk in enumerate(_chunk_text("\n\n".join(doc.unattached))):
        meta = {**base_meta, "article_num": "", "article_label": "", "article_title": ""}
        records.append((f"raw:{doc.identifier}:chunk{i}", chunk, meta))
    return records


def _replace_law_docs(raw_col, identifier: str, records: list[tuple[str, str, dict]]) -> None:
    """Write a law's current records, then drop its docs that are no longer produced.

    Writing first means a failed write leaves the law's previous docs in place instead of
    removing the law from the index.
    """
    for start in range(0, len(records), UPSERT_BATCH):
        batch = records[start:start + UPSERT_BATCH]
        raw_col.upsert(
            ids=[r[0] for r in batch],
            documents=[r[1] for r in batch],
            metadatas=[r[2] for r in batch],
        )
    current = {r[0] for r in records}
    stale = [i for i in raw_col.get(where={"identifier": identifier}, include=[])["ids"] if i not in current]
    if stale:
        raw_col.delete(ids=stale)


def index_compiled(compiled_col, country: str | None = None) -> int:
    dirs = []
    if country:
        d = KNOWLEDGE_DIR / "laws" / country
        if d.exists():
            dirs.append(d)
    else:
        laws_dir = KNOWLEDGE_DIR / "laws"
        if laws_dir.exists():
            dirs = [d for d in laws_dir.iterdir() if d.is_dir()]

    total = 0
    for d in dirs:
        for md in sorted(d.glob("*.md")):
            try:
                post = frontmatter.load(str(md))
                meta = post.metadata
                doc_id = f"compiled:{meta.get('identifier', md.stem)}"
                text = post.content.strip()
                if not text:
                    continue
                compiled_col.upsert(
                    ids=[doc_id],
                    documents=[text],
                    metadatas=[{
                        "identifier": meta.get("identifier", md.stem),
                        "title": meta.get("title", ""),
                        "country": meta.get("country", ""),
                        "jurisdiction": meta.get("jurisdiction", ""),
                        "rank": meta.get("rank", ""),
                        "status": meta.get("status", ""),
                        "last_updated": str(meta.get("last_updated") or ""),
                        "source_url": str(meta.get("source") or ""),
                        "source_path": str(md.relative_to(ROOT)),
                        "type": "compiled",
                    }],
                )
                total += 1
            except Exception as exc:
                console.print(f"[yellow]Compiled index error {md.stem}: {exc}[/yellow]")
    return total


def index_raw_chunks(raw_col, country: str, submodule: str | None = None) -> int:
    submodule_dir = ROOT / (submodule or f"legalize-{country}")
    if not submodule_dir.exists():
        console.print(f"[red]Submodule not found: {submodule_dir}[/red]")
        return 0

    paths = iter_laws(submodule_dir, country)
    total = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        console=console,
    ) as progress:
        task = progress.add_task(f"Indexing raw chunks ({country})", total=len(paths))

        for path in paths:
            progress.update(task, advance=1, description=path.stem)
            try:
                doc = parse_law(path)
                records = law_records(doc, str(path.relative_to(ROOT)))
                _replace_law_docs(raw_col, doc.identifier, records)
                total += len(records)
            except Exception as exc:
                console.print(f"[yellow]Raw index error {path.stem}: {exc}[/yellow]")

    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Build/update vector index")
    parser.add_argument("--country", default="es", help="Country code (default: es)")
    parser.add_argument("--compiled-only", action="store_true")
    parser.add_argument("--raw-only", action="store_true")
    args = parser.parse_args()

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    client = open_chroma(CHROMA_DIR)
    compiled_col, raw_col = _get_collections(client)

    if not args.raw_only:
        console.print("[bold]Indexing compiled notes...[/bold]")
        n = index_compiled(compiled_col, args.country)
        console.print(f"  Compiled notes indexed: {n}")

    if not args.compiled_only:
        console.print("[bold]Indexing raw law chunks...[/bold]")
        n = index_raw_chunks(raw_col, args.country)
        console.print(f"  Raw chunks indexed: {n}")

    console.print("\n[green]Index complete.[/green]")
    console.print(f"  compiled collection: {compiled_col.count()} docs")
    console.print(f"  raw_chunks collection: {raw_col.count()} docs")


if __name__ == "__main__":
    main()
