"""Build or update the ChromaDB vector index from compiled notes and raw law chunks."""

import argparse
import sys
from collections import Counter
from pathlib import Path

import chromadb
import frontmatter
from rich.console import Console
from rich.markup import escape
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn

from src.indexer.embedding import MODEL_NAME, E5Embedding
from src.store import embedding_model, get_collections, open_chroma
from src.compiler.parser import PARSER_VERSION, LawDocument, iter_laws, parse_law
from src.indexer import keyword

ROOT = Path(__file__).parents[2]
KNOWLEDGE_DIR = ROOT / "knowledge"
CHROMA_DIR = ROOT / "data" / "chroma"

console = Console()

MAX_DOC_CHARS = 2000  # characters per indexed document (about 500 tokens)
UPSERT_BATCH = 1000


def _get_collections(client: chromadb.ClientAPI):
    return get_collections(client)


def _vectors(col):
    """Embedding function for documents written to `col`, or None to let ChromaDB embed them.

    With the multilingual model each raw document is embedded as "<law title>\n<text>", since an
    article rarely names its law; the stored text stays as it is.
    """
    if embedding_model(col) != MODEL_NAME:
        return None
    embed = E5Embedding()
    return lambda records: embed([keyword.doc_text(r[2].get("title", ""), r[1]) for r in records])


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
    removing the law from the index. Vectors always come from `_vectors`, so every document of a
    multilingual collection is embedded with its law title.
    """
    vectors = _vectors(raw_col)
    for start in range(0, len(records), UPSERT_BATCH):
        batch = records[start:start + UPSERT_BATCH]
        raw_col.upsert(
            ids=[r[0] for r in batch],
            documents=[r[1] for r in batch],
            metadatas=[r[2] for r in batch],
            embeddings=vectors(batch) if vectors else None,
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
    parser.add_argument("--rebuild", action="store_true",
                        help="delete both collections and build them again with the multilingual model")
    parser.add_argument("--keyword-only", action="store_true",
                        help="only rebuild the keyword (BM25) index from the documents already indexed "
                             "(every other run rebuilds it too)")
    args = parser.parse_args()

    if args.rebuild and (args.compiled_only or args.raw_only or args.keyword_only):
        # --rebuild deletes both collections; a partial run would leave one of them empty.
        console.print("[red]--rebuild re-embeds both collections; it cannot be combined with "
                      "--compiled-only, --raw-only or --keyword-only.[/red]")
        sys.exit(1)

    do_compiled = not (args.raw_only or args.keyword_only)
    do_raw = not (args.compiled_only or args.keyword_only)
    do_keyword = True  # the keyword index holds both collections, so every run rebuilds it

    if do_compiled or do_raw:
        # Load the model before anything is deleted or indexed: a failed download must not cost the
        # existing index (--rebuild), nor be caught and retried once per law.
        try:
            E5Embedding()._load()
        except Exception as exc:
            console.print(f"[red]Could not load the embedding model {MODEL_NAME}: {escape(str(exc))}[/red]")
            sys.exit(1)

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    client = open_chroma(CHROMA_DIR)
    compiled_col, raw_col = _get_collections(client)
    # An empty collection without a recorded model (made by older code) is recreated with the
    # multilingual one; otherwise it would be filled with ChromaDB's English default for good.
    used = [c for c, u in ((compiled_col, do_compiled), (raw_col, do_raw)) if u]
    drop = [c for c in (compiled_col, raw_col)
            if args.rebuild or (c.name in {u.name for u in used} and not c.count()
                                and embedding_model(c) != MODEL_NAME)]
    # Checked before anything is deleted, so a refused run leaves the store and keyword index as they were.
    dropped = {c.name for c in drop}
    legacy = [c for c in used if c.name not in dropped and embedding_model(c) != MODEL_NAME]
    if legacy:
        built = ", ".join(f"{c.name} ({embedding_model(c) or 'ChromaDB default English model'})" for c in legacy)
        console.print(f"[red]Built with another embedding model than {MODEL_NAME}: {escape(built)}. Adding "
                      "documents would mix two vector spaces. Run with --rebuild (re-embeds everything, "
                      "several hours for Spain) or fetch a new prebuilt index. --keyword-only still works.[/red]")
        sys.exit(1)
    if drop:
        if any(c.count() for c in drop):
            # The keyword index points at the documents being deleted; until it is rebuilt at the end
            # (hours for --rebuild, or never if the run stops), search falls back to vector search.
            keyword.clear()
        for c in drop:
            client.delete_collection(c.name)
        compiled_col, raw_col = _get_collections(client)

    if do_compiled:
        console.print("[bold]Indexing compiled notes...[/bold]")
        n = index_compiled(compiled_col, args.country)
        console.print(f"  Compiled notes indexed: {n}")

    if do_raw:
        console.print("[bold]Indexing raw law chunks...[/bold]")
        n = index_raw_chunks(raw_col, args.country)
        console.print(f"  Raw chunks indexed: {n}")

    if do_keyword:
        console.print("[bold]Building keyword index...[/bold]")
        n = keyword.build(raw_col, compiled_col=compiled_col)
        console.print(f"  Keyword index: {n} docs")

    console.print("\n[green]Index complete.[/green]")
    console.print(f"  compiled collection: {compiled_col.count()} docs")
    console.print(f"  raw_chunks collection: {raw_col.count()} docs")


if __name__ == "__main__":
    main()
