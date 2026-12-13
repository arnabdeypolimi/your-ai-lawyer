# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Setup

```bash
uv sync                                    # install dependencies
git submodule update --init --recursive    # initialize law submodules
```

Then run `/setup` inside Claude Code to pick an output language (en/es/ca/fr/it/de/pt). The choice is stored in `.claude/settings.json → env.OUTPUT_LANGUAGE` and every `/compile` + `/qa` reads it via `uv run python -m src.config get_language`. Already-compiled notes are not retroactively translated — use `/compile --force` to re-localize.

`/setup` also sets the audience, `env.YAL_AUDIENCE` = `lawyer` (default) or `client`, read via `uv run python -m src.config get_audience` (a `YAL_AUDIENCE` variable is used only when settings.json has none). In `client` mode `/qa` and `/contract-qa` use a plain-language template (short answer, what it means, what to do next, when to see a lawyer, sources last), and `/review-contract` adds an optional `plain` field to each finding and omission (validated as a non-empty string, shown as "In plain words:" in the PDF) and writes `<stem>.summary.md` beside the contract. Its first line is a marker comment (`paths.SUMMARY_MARKER`): `extract` deletes it when the contract changes only if the marker is there, and in client mode `--status` is `incomplete` until it exists and is newer than `findings.json`. It is git-ignored.

No API key required. `/compile` and `/qa` run entirely within Claude Code using its own intelligence and local ChromaDB embeddings.

## Slash commands (primary interface)

| Command | Effect |
|---------|--------|
| `/setup es` | Pick output language (en/es/ca/fr/it/de/pt) for compiled notes + `/qa` |
| `/setup es client` | Also set the audience: `lawyer` (default) or `client` (plain language) |
| `/compile es` | Compile all Spain laws (national + all regions) |
| `/compile es-ct --limit 10` | Compile up to 10 Cataluña laws |
| `/compile es --rank ley --limit 20` | Compile only `ley`-rank laws |
| `/compile es --force` | Recompile even if unchanged |
| `/index` | Build/update ChromaDB from compiled notes + raw chunks |
| `/index --compiled-only` | Skip raw chunk indexing |
| `/index --keyword-only` | Rebuild only the BM25 keyword index from the indexed chunks and notes (~2 min) |
| `/index --rebuild` | Delete and re-embed both collections with the multilingual model (hours; not with `--*-only`) |
| `/search housing rights --country es --n 10` | Keyword + vector search |
| `/qa What are tenant rights in Spain?` | RAG answer with citations |
| `/review-contract ~/lease.pdf` | Check a contract PDF against the indexed laws; writes lease.reviewed.pdf |
| `/contract-qa ~/lease.pdf <question>` | Follow-up questions about a reviewed contract |
| `/draft-letter ~/lease.pdf` | Draft the tenant's letter to the landlord from a reviewed contract; writes lease.letter.md and lease.letter.pdf |
| `/calc <request>` | Legal calculators: deposit interest, rent update, legal interest, deadlines, dismissal compensation |
| `/caselaw <question>` | Case law: search the local case library, else one CENDOJ search, add up to 3 judgments, answer citing `[ROJ, FJ N]` |
| `/caselaw add <ROJ or pdf>` | Add one judgment (fetched from CENDOJ once, or a downloaded CENDOJ PDF) to the case library |
| `/qa <question> --arguments` | Arguments for and against, with the line of authority from case law |

Supported region codes for Spain: `es` (national), `es-ct` (Cataluña), `es-md` (Madrid), `es-an` (Andalucía), `es-pv` (País Vasco), `es-ga` (Galicia), `es-vc` (Valencia), and 11 more.

Run modules directly when iterating on the pipeline:
```bash
uv run python -m src.compiler.list_files es-ct --limit 5     # preview files to compile
uv run python -m src.compiler.tracker status                  # compilation progress
uv run python -m src.compiler.tracker status --jurisdiction es-ct
uv run python -m src.compiler.tracker log --n 10              # recent compile runs
uv run python -m src.indexer.embed --country es --compiled-only
uv run python -m src.query.search "right to housing" --country es
uv run python -m src.contract.extract <pdf> [--status]
uv run python -m src.contract.annotate <pdf> [--check]
uv run python -m src.contract.rules <pdf>                     # rental rule checks (facts + findings)
uv run python -m src.contract.letter <pdf> [--list|--check]   # draft letter from letter.json (--list numbers the claimable findings)
uv run python -m eval.run_rules                               # rule precision/recall on eval/contracts
uv run python -m src.compiler.jurisdictions es
uv run python -m src.calc deadline --notified 2025-07-25 --amount 20 [--mode court|administrative|civil] [--holiday YYYY-MM-DD]
uv run python -m src.calc {deposit|interest|rent-update|dismissal} --help
uv run python -m src.indexer.fetch [--url <manifest>] [--force] # download a prebuilt index (manifest + <2 GB parts, sha256-checked)
uv run python scripts/pack_index.py [--out dist]              # pack data/chroma + knowledge into release-sized parts
uv run python scripts/build_site.py                          # regenerate the GitHub Pages site in docs/ (EN + ES)
uv run python -m src.caselaw.cendoj search "<text>" [--court ts-civil] [--jurisdiction civil] [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--n 10] [--json]
uv run python -m src.caselaw.cendoj fetch "STS 6063/2025"     # one judgment PDF into data/cases/ (cached); needs: uv sync --extra caselaw && uv run playwright install chromium
uv run python -m src.caselaw.cases {add <ROJ|pdf>|search "<q>" [--n 5] [--json]|show <ROJ> [--fj N]|check <ROJ> [--fj N]|list|reindex}
uv run pytest                                                 # run the test suite
```

## Architecture

### Data flow

```
legalize-<country>/              # raw submodule (markdown + YAML frontmatter)
    │
    ▼ /compile slash command     # Claude Code reads files, writes compiled notes
    │   └─ list_files.py         # lists files needing compilation (checks manifest)
    │   └─ tracker.py mark       # records each compiled file in index + manifest
    │
knowledge/laws/<country>/        # compiled Obsidian notes with wikilinks
knowledge/concepts/              # concept index files (backlinks aggregated here)
knowledge/jurisdictions/         # per-country overview note
    │
    ▼ src/indexer/embed.py       # ChromaDB upsert (local multilingual ONNX embeddings) + BM25 keyword index
    │
data/chroma/                     # persistent vector store (gitignored)
    │
    ▼ src/query/search.py        # BM25 + vector hits, rank fusion → ranked results + citations
```

### Tracking files (`data/`)

| File | Purpose |
|------|---------|
| `manifest.json` | `{raw_path: md5_hash}` — change detection, skips unchanged files |
| `index.json` | `{identifier: {status, compiled_at, note_path, error}}` — per-law status |
| `compile.log` | NDJSON of each compile run: timestamp, jurisdiction, counts, error IDs |

Tracker CLI:
```bash
uv run python -m src.compiler.tracker status [--jurisdiction es-ct]
uv run python -m src.compiler.tracker log [--n 20]
uv run python -m src.compiler.tracker mark <id> <raw> <note> <jur> <rank>
uv run python -m src.compiler.tracker error <id> <raw> <jur> <rank> <msg>
uv run python -m src.compiler.tracker log-run <jur> --compiled N [--skipped N] [--error-ids <id> ...]
```

### Submodule convention
Each country's raw laws live in `legalize-<country>/`. Inside, directories match jurisdiction codes: `es/` (national), `es-ct/`, `es-md/`, etc. `iter_laws()` in `parser.py` handles both full-country and region-specific traversal. To add a new country:
```bash
git submodule add <url> legalize-fr
/compile fr
/index --country fr
```

### Compiled note format
Each `knowledge/laws/<country>/<identifier>.md` has YAML frontmatter (identifier, title, country, jurisdiction, rank, status, compiled_at) then sections: Summary, Key Provisions, Cross-References, Supersedes, Implements, Concepts (Obsidian `[[wikilinks]]`), Source path. The `knowledge/` directory is itself an Obsidian vault.

### ChromaDB collections
Two collections in `data/chroma/` using local ONNX embeddings (no API key). Open the collections with `src/store.py::get_collections`: a new collection is created with `intfloat/multilingual-e5-small` (`src/indexer/embedding.py`, pinned revision and SHA-256, downloaded once from Hugging Face, `passage: `/`query: ` prefixes, 256 tokens) and records `embedding_model` in its metadata, plus `embedding_config` (`<revision>/<max tokens>`; a collection with another one is still opened with the multilingual model but `/index`, `fetch` and search weighting treat it like another model; one without it, as the v0.5.0 index, counts as current); an existing one is reopened with the model its metadata names (ChromaDB 1.5 does not restore a custom model itself). Collections without that key were built with ChromaDB's default English model: `/index` refuses to add documents to them (mixed vector spaces) until `--rebuild` (an empty one is recreated with the multilingual model), and once a keyword index exists search gives their vectors no weight. `/index` loads the model before deleting or indexing anything and stops on a failed download; the model is loaded and SHA-256-checked once per process and shared by every collection. Raw documents are embedded as `<law title>\n<text>`; the stored text is unchanged. Always open the store with `src/store.py::open_chroma`, which switches ChromaDB's anonymous telemetry off; a test fails if any module calls `chromadb.PersistentClient` directly:
- `compiled` — one doc per compiled note
- `raw_chunks` — one doc per article or disposition (`raw:<id>:art<N>`, with metadata `article_num`, `article_label`, `article_title`), plus 2000-char chunks of the law's unattached text (`raw:<id>:chunk<N>`, empty `article_num`)

Document IDs: `compiled:<id>`, `raw:<id>:art<N>` (spaces removed: `art54bis`, `artdt4`), `raw:<id>:chunk<N>`. An article longer than one document continues as `art<N>#2`, `#3`…; a number repeated in the same law gets `@2`, `@3`. Re-indexing a law writes its current docs first and then deletes its docs that are no longer produced, so stale ids never linger and a failed write leaves the previous docs in place. Search (`src/query/search.py`) takes the top `POOL` (50) hits from the BM25 keyword index and from the vector index, merges them by weighted reciprocal-rank fusion (`DENSE_WEIGHTS` by `embedding_model`), scales each by a mild prior (`RANK_WEIGHTS`: laws and codes 1.0, decrees 0.9, orders and resolutions 0.75; not in force ×0.7) and returns one result per law and article. `score` is that fused, weighted score (about 0.005–0.035), not a similarity: compare it only within one result list. Without a keyword index, or with a damaged one, it falls back to vector search and prints how to build one.

### Keyword index (`src/indexer/keyword.py`)
BM25 (`bm25s`, Snowball Spanish stemmer, Spanish stopwords) over every `raw_chunks` and `compiled` document as `<law title>\n<text>` (without the notes a compiled note could only come from the vector list and would always lose the fusion; `--raw` search masks `compiled:` docs out before ranking, so they take none of its places; a note and its law's text outside any article are separate results), in `data/bm25/` (git-ignored; built in `data/bm25.new/` and swapped in, and removed when the collections are empty, when `/index` deletes a collection (`--rebuild`) and when `fetch` replaces the index, so search never ranks with documents that are gone; search reloads it when `docs.json` changes, and a load that overlaps the swap is retried). It is rebuilt from the Chroma collections at the end of every `/index` run (also `--compiled-only`), by `python -m src.indexer.embed --keyword-only` (about 2 minutes for Spain), and after `fetch` (not shipped in the prebuilt index). `docs.json` (`FORMAT_VERSION` 2; an older one loads as no index) holds each document's Chroma id and the filter fields (`identifier`, `article_num`, `country`, `rank`, `status`); a filter on another field raises `KeyError`. Retrieval scores are in `eval/README.md`.

### Article parsing (`parser.py`)
`parse_law` splits a law into `articles` (articles and disposiciones) and `unattached` text (preamble, chapter headings, annexes, signatures). A heading is a line, with or without `#` marks or `**` emphasis, that starts with `Artículo`/`Articulo`/`Art.` or `Disposición adicional|transitoria|final|derogatoria`, followed by a number and then nothing, punctuation, or a capitalised title. Recognised numbers: `36`, `3.º`, `10º`, `54 bis` / `48.bis` / `9 quáter` (and `ter`…`novodecies`, `sexvicies`), `213-1`, `1.1-1`, Roman `IV`, and spelled-out `primero`, `decimoctavo`, `ciento uno`, `único`, `vigésima primera`. Prose such as `Artículo 5 de la Ley…` or `Artículo 99, apartado o).` is not a heading. Neither is anything inside quoted text of another law: a `«` that stays open across paragraphs hides headings until its `»`, a markdown `#` heading, or `QUOTE_SPAN` (60) paragraphs, whichever comes first (unclosed quotes are common in the source). Structural headings (`TÍTULO`, `CAPÍTULO`, `ANEXO`, markdown `#`–`####`, `Dado en…`) end the current article.

Every `Article` has a canonical `number` (`"36"`, `"54 bis"`, `"213-1"`, `"101"` for `ciento uno`, `"1"` for `único`; dispositions are `da<N>`, `dt<N>`, `df<N>`, `dd<N>`), the `label` as written (`Artículo ciento uno`, `Disposición final única`), a `title` and `text`. `normalize_article_ref` maps a citation as people write it (`Art. 36`, `54bis`, `disposición transitoria cuarta`, `DF1`) to that canonical number. Jurisdiction is inferred from the parent directory name when not in frontmatter.

Coverage on `legalize-es` (12,244 laws): 336,659 articles and 86,074 dispositions in 11,007 laws (the Código Civil yields 1,999 units). The 1,237 laws with none are mostly resoluciones, órdenes and instrucciones, which have no articles; they are indexed from `unattached` text only. A number can repeat in one law (a decree's own `Artículo 1` followed by the code it approves); both are kept. Not recognised: the tax-law style `Artículo 12 cuarto.` and headings with source typos (`Artículo 21 modificación…`); their text stays in the previous article. Every raw doc carries `parser_version` (`parser.PARSER_VERSION`); bump it when parsing changes which articles a law has.

### Calculators (`src/calc/`)
`/calc` runs `python -m src.calc <calculator>`: `deposit` (LAU art. 36.4), `interest` (CC art. 1108), `rent-update` (LAU art. 18, RDL 6/2022 art. 46 caps, LAU DA 11 reference index), `deadline` (CC art. 5, LEC arts. 130/133, LOPJ 182–185, Ley 39/2015 art. 30) and `dismissal` (ET arts. 53.1.b, 56.1, DT 11ª). Each returns a `Result` (value, formula, inputs, steps, citations, warnings), printed as text or `--json`. Rates live in `src/calc/data/*.json` with BOE sources and a `valid_until` date; a date after it adds a warning. National holidays are computed from RD 2001/1983 art. 45.1 a–c (`holidays.py`); regional and local ones are inputs (`--holiday`), so a missing one can only make a deadline earlier. IPC, IGC and the INE reference index are inputs, not tables. Spec and sources: `docs/rules/calc.md`. The deadline calculator is labelled a helper that needs checking.

### Prebuilt index (`scripts/pack_index.py`, `src/indexer/fetch.py`)
`pack_index` tars `data/chroma`, `knowledge/` (without Obsidian `workspace*` files) and the compile tracker files (`data/index.json`, `data/manifest.json`), clears parts of any earlier pack, splits the archive into parts under GitHub's 2 GiB release-asset limit, and writes `<name>.json`: the whole archive's SHA-256, each part with its size and SHA-256, the collection counts, each collection's `embedding_model` and `parser_version`. Upload the manifest and the parts as release assets. `fetch` downloads the manifest (default: the latest release's `index-es.json`), refuses an index whose `compiled` or `raw_chunks` was not built with the multilingual model before downloading any part, refuses, before moving it into place, an index whose `chroma.sqlite3` records an embedding function other than ours or ChromaDB's local `default` (fail closed: any named entry must be one of those, an unnamed one must be `legacy`/`unknown`), or whose `chroma.sqlite3` holds anything but plain tables, fts5 tables and indexes (checked on the parsed SQL, not the type label) or has any top-level file besides `chroma.sqlite3` (such as `-wal`/`-shm` journals, compared ignoring case), or a `*.pickle` with opcodes beyond plain data (ChromaDB rebuilds that function when it opens a collection, so a foreign index could load remote code or send queries to a remote API), and takes the parts from the release it resolved to, into a temp folder under `data/`; it checks every part's checksum and the whole archive's, then unpacks the parts in one streaming pass into staging, rejecting members outside `data/chroma`/`knowledge`/the tracker files, links, absolute paths and `..`. Existing `knowledge/` files are never overwritten (only missing notes are added) and the tracker gets entries only for laws it lacks. `data/chroma` is moved in last: an existing index stops it unless `--force`, which moves the old one to `data/chroma.old-<timestamp>`, and a failed move puts it back. Disk needed: the compressed parts plus the unpacked index.

### Case law lookup (`src/caselaw/cendoj.py`)
On-demand only (PLAN decision D2/D4): no corpus, no crawl, nothing about judgments in release assets; CENDOJ's legal notice allows consultation but forbids bulk download and building databases. `search` sends one `POST /search/search.action` (one page of `PAGE_SIZE` 10, trimmed to `--n`, never more than `MAX_RESULTS` 10, never a second page); `fetch` takes the PDF behind a hit's `openDocument/<ref>/<date>` link (`pdf_url`) into `data/cases/<ROJ slug>.pdf` plus `<slug>.json` (the hit's metadata), and a cached ROJ makes no request and starts no browser. Every request waits until `MIN_INTERVAL` (3 s) after the last one, across runs too (`data/cases/.last_request`, read and written under an exclusive `flock`, so concurrent runs are spaced too). Each search remembers its whole page of hits in `data/cases/.last_search.json` (last `MAX_REMEMBERED` 50), so `fetch_roj` (and `cases add <ROJ>`) fetches a ROJ from that hit without a second search; an unknown ROJ costs one search by ROJ, and the exact ROJ is picked from all its hits. Any failure while the browser starts closes Chromium. HTTP 401/403/429, a CAPTCHA, a non-PDF answer, or the form's "La búsqueda no es válida" raise `CendojError` with the link to open in a browser; never retry or bypass. CENDOJ returns 403 to non-browser clients, so `BrowserTransport` runs the requests with `fetch()` inside a headless Chromium page (Playwright, optional `caselaw` extra); `Client` takes any transport, and tests use a fake one with `tests/fixtures/cendoj_search.html` (no live calls in tests or CI). Form quirks: page size must be 10/20/30/50, select values are pipe-wrapped (`TIPOORGANOPUB=|11|`, `JURISDICCION=|CIVIL|`), dates `dd/mm/yyyy`; court codes are in `COURTS`.

Case library (`src/caselaw/judgment.py`, `src/caselaw/cases.py`): `judgment.parse_pdf` reads the CENDOJ header (`Roj: … - ECLI: …`, Órgano, Sede, Sección, Fecha, Nº de Recurso/Resolución, Procedimiento, Ponente, Tipo, Resoluciones del caso: one per line), the sections (ANTECEDENTES DE HECHO, HECHOS PROBADOS, FUNDAMENTOS DE DERECHO/JURÍDICOS, FALLO/FALLAMOS/PARTE DISPOSITIVA, VOTO PARTICULAR; headings in upper case only, and when there are legal grounds only a ruling heading after them counts, since appeal judgments quote the lower court's FALLO in their background) and the numbered legal grounds: an ordinal line (`PRIMERO.-`, `SEGUNDO.`) is a ground only if it is the next number and has the style of the first ground (after an all-upper-case `PRIMERO.-`, a mixed-case `Segundo.-` is a list inside the ground, such as the appellant's grounds of appeal), and FJ N is the Nth. Ligatures are replaced by hand, not NFKC (NFKC turns `º` into `o`). `outcome` is the label of the ruling's earliest decision verb, first-person forms included (estimar parcialmente, inadmitir/no ha lugar a admitir, desestimar/no ha(ber) lugar, admitir, estimar/ha(ber) lugar, confirmar, revocar/casar). Cited laws (`art. 36.4 LAU`, `arts. 1091 y 1258 CC`, `artículo 18 de la Ley 29/1994`, `RD-Ley 15/2020`) map to BOE ids through `ALIASES` (abbreviations and long names, checked against `legalize-es/es`) and `LawResolver` (titles of the national laws; a number two laws share is left unmapped); `art. 439.6 y 7` is article 439 only (singular `art.`; `arts. 36.4 y 18` is two articles); `art. 1.902 CC` (thousands dot) is article 1902. `RDL n/yyyy` (written for both Real Decreto-ley and Real Decreto Legislativo) maps only when one of the two exists with that number. Catalan forms (`l'article`, `Llei`, `Constitució`) are read too. A ground title's citations count. `cases add` writes `data/cases/<slug>.md` (frontmatter: header fields, outcome, `cited_laws`, ground count, pdf, `source_url`, `summary`), `<slug>.parsed.json`, and indexes one doc per ground (split at 2000 chars: `case:<slug>:fj<N>`, `#2`…) plus facts and ruling into the `case_law` collection in **`data/cases/chroma`**, a separate store so `pack_index` (which publishes `data/chroma`) can never ship judgments; a test checks it. `store.get_case_collection` returns `(collection, recreated)` and recreates the collection when its model differs; `cases.open_collection` then rebuilds it from the saved `*.parsed.json`. `index_case` writes a judgment's docs before deleting its stale ones. ROJs are matched ignoring case (slugs are upper case). `cases check --fj` rejects numbers below 1, like `findings.json`. The browser's first page load also goes through the shared rate limit (`cendoj.wait_turn`). Judgment citations: `{"judgment": "<ROJ>", "fj": N}` in `findings.json`, checked by `CitationIndex.has_judgment` (`cases.check`: the judgment is in the library and has that ground); never alone for a `high` finding. `/caselaw` and `/qa --arguments` cite `[ROJ, FJ N]` only after `cases check` prints `ok`.

### `extractor.py` (optional, API-based alternative)
Calls `claude-sonnet-4-6` with prompt caching (`cache_control: ephemeral`) to extract law knowledge programmatically. Used by `batch.py` for automated bulk compilation without Claude Code. Requires `ANTHROPIC_API_KEY`. Truncates law body to 6000 chars.

### Contract review (`src/contract/`)
`/review-contract` runs three steps: `extract.py` splits the PDF into numbered passages with word-level PDF coordinates (`passages.json`, `passages.txt`), Claude writes `findings.json`, then `annotate.py` validates it and paints highlights plus a page-1 summary note onto `<stem>.reviewed.pdf`. For `<dir>/<stem>.pdf` everything lands beside it: `<stem>.review/{passages.json,passages.txt,findings.json}` and `<stem>.reviewed.pdf`; the original is never modified.

Findings carry `confidence` of `high` (red), `medium` (orange) or `low` (yellow). `high` requires a citation with an `article`; `medium`/`high` require at least one citation. `findings.py::validate` checks every citation through `ChromaCitationIndex` before the PDF is written: the identifier must be in the Chroma index, and an `article` must exist either as a raw-chunk doc of that law whose `article_num` equals `normalize_article_ref(article)`, or, only for a law indexed before `parser_version` existed, as an `Artículo N` heading line in the law's raw source file (located via the `source_path` of its indexed chunks). A law indexed by the current parser never falls back to the file scan, which would also match prose lines. An unknown identifier or article fails `--check` and the annotate run.

CLIs: `extract <pdf>` extracts; `--status` prints `no-review`/`incomplete`/`reviewed`/`changed` (`reviewed` only once the annotated PDF exists and is newer than `findings.json`). `annotate <pdf>` validates + writes the PDF; `--check` validates without writing. Both exit 1 with one red line on error (missing file, no review data, changed contract, bad findings).

Passage splitting (`extract.py::_split_passages`): a new passage starts at a page break, at a gap clearly larger than the page's own line spacing, after a sentence-ending line followed by a paragraph-sized gap, at a clause number (`1.`, `2.1.`, `3)`), at a change of font size, or when `MAX_PASSAGE_CHARS` would be exceeded. Scanned and rotated pages are skipped and reported in `skipped_pages`.

Placement (`annotate.py`): a finding's `quote` is matched on whole words, ignoring case, punctuation and line-break hyphens; if it cannot be found the whole passage is highlighted. Highlights and the page-1 summary note carry their own appearance streams (macOS Quick Look draws nothing without them); each also has a linked `/Popup` (macOS Preview opens no comment without one; the summary note's is open only when there are no findings), a unique `/NM` and a `/M` date. With zero findings the note is shown open and says that no highlights does not mean the contract is sound. The note ends with the official-text link of every cited law (`src/query/links.py::law_url`: the BOE consolidated text, which hosts both `BOE-A-` and regional-journal ids such as `BOJA-b-…`, else the law's `source` URL). Links never carry an article anchor: BOE anchor ids are truncated and de-duplicated (LAU Art. 41 is `#a4-2`), so one built from the number can land on the wrong article.

Rule checks (`src/contract/rules/`): `facts.py` reads rent, deposit, extra guarantees, term, advance payment, signing date, landlord type and use (dwelling or other) from the passages with regular expressions; a fact not found is left out, never guessed. `lau.py` holds one function per rule (deposit, guarantee, agency_fees, advance_rent, extension_waiver, withdrawal_penalty, rent_update), each citing its LAU article and applying the wording in force on the signing date (reform dates in `base.py`, sources in `docs/rules/lau.md`). A rule returns findings in the `findings.json` shape plus `source: "rule"` and `rule: <id>`, or an `Unchecked` note when a fact it needs is missing. Rules run only when the contract is a dwelling lease. `annotate` reruns the rules from `passages.json` (so `rules.json` is only a reference copy), validates their citations like Claude's (if the LAU is not indexed the rule findings are left out with a warning), and merges them: a Claude finding on the same passage, citing the same law and article and quoting overlapping words, is dropped as a duplicate; one about another problem in the passage is kept. Rule findings are labelled `rule-based check` in the PDF; the checks that could not run are listed in the summary note. `eval/contracts/` holds synthetic leases with `expected.json`; `eval.run_rules` reports precision and recall.

Draft letter (`src/contract/letter.py`, spec and sources in `docs/rules/letter.md`): `/draft-letter` has Claude write `<stem>.review/letter.json` (language `es`/`ca`: the contract's, not the output language; optional sender, recipient, place, date, property, signed, reply_to; `facts`; `claims`, each `{"finding": N | "omission": N, "ground", "request"}`; a required `proposal`; `days` 30-90), and `letter` validates it and renders `<stem>.letter.md` (first line `paths.LETTER_MARKER`, git-ignored, never written over a file without the marker). The letter is an invitation to negotiate, not a bare demand: LO 1/2025 (BOE-A-2025-76) arts. 5, 7, 10 make an attempt to negotiate a condition for a civil claim, with 30 natural days for a written reply. N is the finding's number in `letter --list`, which lists the validated review with the rule findings merged in (the same list the PDF shows). Checks: a `low` finding cannot be claimed; the finding must cite a law; an article, disposition or ROJ named in `ground`/`request` must be among that finding's citations, and every other free-text field (`facts`, `proposal`, `property`, `place`, `reply_to`, `attachments`) may name none. Mentions and citations are compared as keys (`_article_key`: `Art. 36.1` -> `36`, `1.902` -> `1902`, `211-1` kept, `DA 11`/`disposición adicional undécima` -> `da11`; ROJs ignoring case and spaces); only a plural (`arts.`, `artículos`) takes a list, so `art. 36 y 3 meses` names article 36 alone; `y el 36` after an article is a further one unless a unit or a date follows; `DA 3` counts only in upper case (`da 30 días` is the verb). Also rejected: a decision told in words after a court word (`la sentencia del Tribunal Supremo 493/2022`: cite by ROJ) and an article given to another law than the finding cites it for (`artículo 36 de la Constitución`, resolved with `caselaw.judgment.extract_citations` and `LawResolver`). Names and addresses are checked in a looser mode (`Carrer de l'Art 5` is an address). The limits of this pattern check are listed in `docs/rules/letter.md`. The renderer copies the clause from the finding's `quote` only when the passage contains it (else the whole passage, as the PDF highlight does), words dispositions as such (`disposición adicional 11`), names each law by its indexed title (`ChromaCitationIndex.law_title`; the Civil Code as "el Código Civil") with its articles grouped per law, prints `[__________]` for anything missing, and adds the LO 1/2025 and Código Civil 1100/1973 sentences only when those articles are indexed. A `letter.json` older than `findings.json` is refused, and the letter files this tool wrote are removed. Characters outside Windows-1252 are printed in the PDF as their base letter (`Ș` -> `S`) or `?`, with a warning. The same text is written as `<stem>.letter.pdf` by `letter_pdf.write_pdf` (A4, Times, line wrapping from pypdf's core font widths, no extra dependency; it understands only the Markdown `render` produces; `/Creator` marks it as ours, so `extract` deletes it with the letter and a user's file of that name is never overwritten). The CLI prints sending notes (burofax, 30 days, one year) that are not part of the letter.

Staleness: `findings.json` (and `rules.json`, `letter.json` and a letter this tool wrote) is deleted by `extract` whenever the contract's md5 or the extracted passages change, so findings never point at the wrong text. The contract PDF itself is not git-ignored (only `*.review/`, `*.reviewed.pdf` and `*.summary.md` are); `/review-contract` warns when it sits inside the repo.
