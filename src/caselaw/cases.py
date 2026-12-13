"""The local case library: judgments the user looked up, parsed, saved as notes and indexed.

Everything lives in `data/cases/` (git-ignored), never in `data/chroma`, which `pack_index`
publishes: `<slug>.pdf` (from CENDOJ or a file the user gave), `<slug>.json` (the search hit),
`<slug>.md` (the parsed judgment, see judgment.to_markdown) and `chroma/` (the `case_law`
collection: one document per legal ground, or per 2000-character part of a long one, plus the
facts and the ruling). Commands:

    add <ROJ | file.pdf>      fetch from CENDOJ (unless cached) or take a local PDF, parse, index
    search <query> [--n 5]    search the cached judgments (vector search over their grounds)
    show <ROJ> [--fj N]       print a judgment note, or one legal ground
    check <ROJ> [--fj N]      exit 0 if the judgment (and ground) is in the library
    list                      the cached judgments
    reindex                   rebuild the collection from the notes
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

from src.caselaw import cendoj
from src.caselaw.judgment import Judgment, LawResolver, parse_pdf, to_markdown

ROOT = Path(__file__).parents[2]
CASES_DIR = cendoj.CASES_DIR
CASE_CHROMA_DIR = CASES_DIR / "chroma"
MAX_DOC_CHARS = 2000


class CaseError(RuntimeError):
    pass


def slug_of(roj: str) -> str:
    return cendoj.case_slug(roj)


def note_path(roj: str, cases_dir: Path = CASES_DIR) -> Path:
    return cases_dir / f"{slug_of(roj)}.md"


def case_records(j: Judgment, source_path: str) -> list[tuple[str, str, dict]]:
    """(doc id, text, metadata) for one judgment: facts, each legal ground (split when long), ruling."""
    from src.indexer.embed import _chunk_text

    slug = slug_of(j.roj)
    head = f"{j.roj} · {j.court} · {j.date}"
    base = {"roj": j.roj, "ecli": j.ecli, "court": j.court, "date": j.date, "outcome": j.outcome,
            "source_path": source_path, "type": "case_law",
            "cited": ",".join(sorted({c.identifier for c in j.citations if c.identifier}))}
    parts: list[tuple[str, str, str, int]] = []  # (id suffix, section, text, fj)
    if j.facts:
        parts.append(("facts", "Hechos probados", j.facts, 0))
    for g in j.grounds:
        if g.number:
            label = f"FJ {g.number}. {g.label}" + (f". {g.title}" if g.title else "")
            parts.append((f"fj{g.number}", label, g.text, g.number))
        else:
            parts.append(("grounds", "Fundamentos de derecho", g.text, 0))
    if j.ruling:
        parts.append(("fallo", "Fallo", j.ruling, 0))
    records = []
    for suffix, section, text, fj in parts:
        for i, chunk in enumerate(_chunk_text(text, MAX_DOC_CHARS - len(head) - len(section) - 2) or [""]):
            doc_id = f"case:{slug}:{suffix}" + (f"#{i + 1}" if i else "")
            records.append((doc_id, f"{head}\n{section}\n{chunk}".strip(), {**base, "section": section, "fj": fj}))
    return records


def index_case(col, j: Judgment, source_path: str) -> int:
    """Replace the judgment's documents in the collection; return how many were written."""
    records = case_records(j, source_path)
    # Write first, then drop documents no longer produced: a failed write keeps the old ones searchable.
    for start in range(0, len(records), 500):
        batch = records[start:start + 500]
        col.upsert(ids=[r[0] for r in batch], documents=[r[1] for r in batch], metadatas=[r[2] for r in batch])
    current = {r[0] for r in records}
    stale = [i for i in col.get(where={"roj": j.roj}, include=[])["ids"] if i not in current]
    if stale:
        col.delete(ids=stale)
    return len(records)


def open_collection(chroma_dir: Path = CASE_CHROMA_DIR):
    """The case_law collection; rebuilt from the saved judgments when it had to be recreated."""
    from src.store import get_case_collection, open_chroma
    chroma_dir.mkdir(parents=True, exist_ok=True)
    col, recreated = get_case_collection(open_chroma(chroma_dir))
    if recreated and list_cases(chroma_dir.parent):
        print("The case index is missing or was built with another embedding model; rebuilding it from the saved judgments...",
              file=sys.stderr)
        reindex(chroma_dir.parent, col)
    return col


def save(j: Judgment, pdf: Path, cases_dir: Path = CASES_DIR) -> Path:
    """Write the judgment note beside its PDF, with the search hit's link and summary when known."""
    if not j.roj:
        raise CaseError(f"{pdf} has no CENDOJ header (Roj: ...); only CENDOJ judgment PDFs can be added.")
    meta = {"pdf": str(pdf.relative_to(ROOT)) if pdf.is_relative_to(ROOT) else str(pdf)}
    hit = cases_dir / f"{slug_of(j.roj)}.json"
    if hit.exists():
        data = json.loads(hit.read_text())
        meta.update({"source_url": data.get("url", ""), "summary": data.get("summary", "")})
    path = note_path(j.roj, cases_dir)
    path.write_text(to_markdown(j, meta))
    (cases_dir / f"{slug_of(j.roj)}.parsed.json").write_text(json.dumps(j.to_dict(), ensure_ascii=False))
    return path


def load(roj: str, cases_dir: Path = CASES_DIR) -> Judgment | None:
    """The parsed judgment from the library, or None if it was never added."""
    from src.caselaw.judgment import Citation, Ground
    path = cases_dir / f"{slug_of(roj)}.parsed.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    data["grounds"] = [Ground(**g) for g in data.get("grounds", [])]
    data["citations"] = [Citation(**c) for c in data.get("citations", [])]
    return Judgment(**data)


def add(target: str, cases_dir: Path = CASES_DIR, collection=None, client: "cendoj.Client | None" = None,
        resolver: LawResolver | None = None) -> tuple[Judgment, Path]:
    """Add a judgment by ROJ (fetched from CENDOJ unless cached) or from a local CENDOJ PDF."""
    path = Path(target).expanduser()
    if path.suffix.lower() == ".pdf":
        if not path.is_file():
            raise CaseError(f"No such file: {path}")
        j = parse_pdf(path, resolver)
        if not j.roj:
            raise CaseError(f"{path} has no CENDOJ header (Roj: ...); only CENDOJ judgment PDFs can be added.")
        cases_dir.mkdir(parents=True, exist_ok=True)
        pdf = cases_dir / f"{slug_of(j.roj)}.pdf"
        if path.resolve() != pdf.resolve():
            shutil.copyfile(path, pdf)
    else:
        if client is None:
            raise CaseError("Fetching from CENDOJ needs a client")
        pdf = client.fetch_roj(target)
        j = parse_pdf(pdf, resolver)
    # Open (and if needed rebuild) the index before saving: a rebuild then covers only the
    # judgments already in the library, and a first add does not report a "rebuild".
    col = collection if collection is not None else open_collection(cases_dir / "chroma")
    note = save(j, pdf, cases_dir)
    index_case(col, j, str(note.relative_to(ROOT)) if note.is_relative_to(ROOT) else str(note))
    return j, note


def search(query: str, n: int = 5, collection=None) -> list[dict]:
    """Best-matching legal grounds, at most one per judgment and ground."""
    col = collection if collection is not None else open_collection()
    if not col.count():
        return []
    res = col.query(query_texts=[query], n_results=min(n * 4, col.count()),
                    include=["documents", "metadatas", "distances"])
    out, seen = [], set()
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        key = (meta["roj"], meta["section"])
        if key in seen:
            continue
        seen.add(key)
        out.append({"roj": meta["roj"], "ecli": meta["ecli"], "court": meta["court"], "date": meta["date"],
                    "outcome": meta.get("outcome", ""), "section": meta["section"], "fj": meta["fj"],
                    "similarity": round(1 - dist, 3), "text": doc.split("\n", 2)[-1],
                    "source_path": meta["source_path"]})
        if len(out) == n:
            break
    return out


def check(roj: str, fj: int | None = None, cases_dir: Path = CASES_DIR) -> str | None:
    """None if the judgment (and legal ground) is in the library, else why not."""
    if fj is not None and fj < 1:
        return "fj must be the number of a legal ground, 1 or more (1 is PRIMERO)."
    j = load(roj, cases_dir)
    if j is None:
        return f"{roj} is not in the case library. Add it first: uv run python -m src.caselaw.cases add \"{roj}\""
    if fj is not None and j.ground(fj) is None:
        numbers = [g.number for g in j.grounds if g.number]
        return f"{roj} has no FJ {fj} (its legal grounds: {', '.join(map(str, numbers)) or 'none numbered'})."
    return None


def list_cases(cases_dir: Path = CASES_DIR) -> list[Judgment]:
    out = []
    for path in sorted(cases_dir.glob("*.parsed.json")):
        j = load(path.name.removesuffix(".parsed.json"), cases_dir)
        if j:
            out.append(j)
    return sorted(out, key=lambda j: j.date, reverse=True)


def reindex(cases_dir: Path = CASES_DIR, collection=None) -> int:
    col = collection if collection is not None else open_collection(cases_dir / "chroma")
    total = 0
    for j in list_cases(cases_dir):
        total += index_case(col, j, str(note_path(j.roj, cases_dir).relative_to(ROOT))
                            if note_path(j.roj, cases_dir).is_relative_to(ROOT) else str(note_path(j.roj, cases_dir)))
    return total


def _print_ground(j: Judgment, fj: int) -> None:
    g = j.ground(fj)
    print(f"{j.roj} ({j.ecli}), {j.court}, {j.date}\nFJ {g.number}. {g.label}" + (f". {g.title}" if g.title else ""))
    print(f"\n{g.text}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local library of judgments looked up on CENDOJ")
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="add a judgment by ROJ (fetched if not cached) or from a CENDOJ PDF")
    a.add_argument("target")
    s = sub.add_parser("search", help="search the cached judgments")
    s.add_argument("query")
    s.add_argument("--n", type=int, default=5)
    s.add_argument("--json", action="store_true")
    for name in ("show", "check"):
        p = sub.add_parser(name)
        p.add_argument("roj")
        p.add_argument("--fj", type=int)
    sub.add_parser("list")
    sub.add_parser("reindex")
    args = parser.parse_args(argv)

    try:
        if args.cmd == "add":
            if Path(args.target).suffix.lower() == ".pdf" or cendoj.Client(None).cached(args.target):  # type: ignore[arg-type]
                j, note = add(args.target, client=cendoj.Client(None))  # type: ignore[arg-type]
            else:
                with cendoj.BrowserTransport() as transport:
                    j, note = add(args.target, client=cendoj.Client(transport))
            grounds = [g.number for g in j.grounds if g.number]
            unmapped = [c.law for c in j.citations if not c.identifier]
            print(f"Added {j.roj} ({j.ecli}), {j.court}, {j.date}: {len(grounds)} legal grounds, "
                  f"outcome: {j.outcome or 'unknown'}, {len(j.citations)} cited laws/articles"
                  + (f" ({len(set(unmapped))} not mapped to an identifier)" if unmapped else "") + f"\n{note}")
        elif args.cmd == "search":
            hits = search(args.query, args.n)
            if args.json:
                print(json.dumps(hits, ensure_ascii=False, indent=1))
            elif not hits:
                print("The case library is empty or has no match. Find judgments with: "
                      "uv run python -m src.caselaw.cendoj search \"<text>\", then add one by ROJ.")
            for i, h in enumerate(hits if not args.json else [], 1):
                print(f"\n{i}. {h['roj']} · {h['court']} · {h['date']} · {h['section']} "
                      f"(similarity {h['similarity']}, outcome: {h['outcome'] or 'unknown'})\n   {h['ecli']}\n"
                      f"   {h['text'][:400]}{'…' if len(h['text']) > 400 else ''}\n   {h['source_path']}")
        elif args.cmd in ("show", "check"):
            problem = check(args.roj, args.fj)
            if problem:
                print(problem, file=sys.stderr)
                return 1
            if args.cmd == "check":
                print("ok")
            elif args.fj is not None:
                _print_ground(load(args.roj), args.fj)
            else:
                print(note_path(args.roj).read_text())
        elif args.cmd == "list":
            for j in list_cases():
                print(f"{j.date}  {j.roj:<22} {j.court} · {j.outcome or '-'} · "
                      f"{len([g for g in j.grounds if g.number])} FJ")
        elif args.cmd == "reindex":
            print(f"Indexed {reindex()} documents")
    except (CaseError, cendoj.CendojError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
