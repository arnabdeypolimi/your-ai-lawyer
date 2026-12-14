<div align="center">

<img src="docs/logo.svg?v=2" alt="Your AI Lawyer" width="420"/>

</div>

<div align="center">

**English** · [Español](README.es.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-blue)](https://www.python.org/downloads/)
[![uv](https://img.shields.io/badge/managed%20with-uv-blueviolet)](https://github.com/astral-sh/uv)
[![Claude Code](https://img.shields.io/badge/interface-Claude%20Code-orange)](https://claude.ai/code)
[![Website](https://img.shields.io/badge/website-arnabdey.co%2Fyour--ai--lawyer-red)](https://www.arnabdey.co/your-ai-lawyer/)

A legal knowledge base that actually cites the source text.

**Website: [www.arnabdey.co/your-ai-lawyer](https://www.arnabdey.co/your-ai-lawyer/)** · [Documentation](https://www.arnabdey.co/your-ai-lawyer/documentation/)

[Slash Commands](#slash-commands) • [Contract Review](#contract-review) • [Architecture](#architecture) • [Adding Countries](#adding-a-new-country) • [Tracking](#tracking) • [Issues](https://github.com/arnabdeypolimi/your-ai-lawyer/issues)

</div>

---

Official country laws sit in git submodules. Claude Code reads them, writes a summary + wikilink graph into `knowledge/`, and a local ChromaDB index lets you search or ask questions with citations back to the real article. No separate API key: the model work runs through your Claude Code session, and the embeddings and search index stay on your machine.

Spain is wired up (12,000+ laws from the BOE). 27 more countries are one `git submodule add` away.

<div align="center">

![Obsidian graph of compiled Cataluña laws and their concept nodes](docs/knowledge-graph.png)

*The first 10 Cataluña laws in the Obsidian graph view. `BOE-A-*` nodes are laws; the smaller nodes are shared concept pages they link to.*

</div>

---


## What you get

- Run `/compile es-ct --limit 10` and Claude reads ten Cataluña laws, writes summaries, extracts concepts, and wires up wikilinks.
- Output is a valid Obsidian vault. Open it in Obsidian and the graph is there.
- Two ChromaDB collections: one for the compiled summaries, one for raw article chunks. Queries hit both.
- `/qa` answers in prose with `[BOE-A-XXXX-XXXXX, Art. N]` citations. You can click through to the original.
- `/review-contract lease.pdf` checks a contract against the indexed laws and gives you back a copy with the conflicting clauses highlighted and cited. `/contract-qa` answers questions about it afterwards.
- `/draft-letter lease.pdf` turns that review into a draft letter from the tenant to the landlord: each clause quoted, the law it conflicts with, what is asked, and a proposal to negotiate.
- Recompiles skip files that haven't changed (md5 hash check). Every run is logged.
- `/lint` flags orphans, broken wikilinks, and untracked notes.

### What runs where

- **Stays on your machine:** the raw laws, the compiled notes, the embeddings (a local multilingual ONNX model, downloaded once from Hugging Face), the ChromaDB index and the keyword index. There is no server, account, telemetry or analytics; ChromaDB's own anonymous telemetry is switched off in code (`src/store.py`).
- **Goes to Anthropic through Claude Code:** the law text `/compile` reads, your `/qa` and `/search` queries along with the passages they pull up, and the text of any contract you pass to `/review-contract` or `/contract-qa`. Whatever data terms apply to your Claude Code account apply here.
- **Goes to CENDOJ (poderjudicial.es), only when you look up case law:** your search words and filters, and the judgment you ask for. Nothing is sent otherwise.

If you want a search with no model in the loop, run it directly: `uv run python -m src.query.search "right to housing" --country es`.

### What it is for, and what it is not for

**For:** finding the Spanish laws and articles on a question, a first pass over a contract (above all a residential lease) to see which clauses to look at, and the routine sums around them (deposit interest, rent updates, dismissal compensation, time limits).

**Not for:** advice on your particular case, filing anything with a court or an authority without a lawyer's review, a full case law database (judgments are looked up on CENDOJ one question at a time, at most three), or laws outside the index. It does not know the facts you leave out, and a contract with no highlights is not a sound contract.

**How to check an answer.** The Spanish bar council asks lawyers to treat AI as an aid under human supervision, to check every output against reliable legal sources before using it, and to keep full responsibility for the work ([CGAE circular, April 2026](https://www.abogacia.es/actualidad/noticias/la-abogacia-espanola-advierte-de-los-riesgos-de-usar-la-ia-generativa-en-textos-profesionales/); [CGAE decálogo, May 2026](https://www.abogacia.es/actualidad/noticias/la-abogacia-espanola-lanza-un-decalogo-sobre-el-uso-etico-de-la-ia-en-la-practica-juridica/)). With this tool:

1. Open every cited law with its official link and read the article itself. Check the citation says what the answer says.
2. Check the status and last-updated date shown with each law. A repealed law or an old consolidated text can be wrong today.
3. Check regional law where the facts are tied to a region; the index may not hold it.
4. For a calculation, check every input and the warnings under "Check:", and recompute anything that will be filed.
5. Note when and for what you used the tool, and tell your client when automated tools were involved.

---

## Quick Start

**One command** (macOS, Linux, WSL). It checks for git, uv and Claude Code, clones into `~/your-ai-lawyer`, downloads the laws and dependencies, and fetches the prebuilt index when one is published ([read the script](docs/install.sh)):

```bash
curl -fsSL https://arnabdeypolimi.github.io/your-ai-lawyer/install.sh | bash
```

Or let your own Claude Code set it up, asking before each step:

```bash
claude "Set up Your AI Lawyer for me: clone https://github.com/arnabdeypolimi/your-ai-lawyer into ~/your-ai-lawyer and follow its docs/getting-started.md"
```

New here? [docs/getting-started.md](docs/getting-started.md) walks through everything step by step, including downloading a prebuilt index instead of building it (`uv run python -m src.indexer.fetch`).

### Install

```bash
git clone --recurse-submodules https://github.com/arnabdeypolimi/your-ai-lawyer.git
cd your-ai-lawyer
uv sync
```

Requires [uv](https://github.com/astral-sh/uv) and [Claude Code](https://claude.ai/code).

### Open in Claude Code

```bash
claude .
```

### Pick a language (once)

```bash
/setup            # interactive
/setup es         # direct
```

Built-in: `en`, `es`, `ca`, `fr`, `it`, `de`, `pt`. Any other BCP-47 code works too, it just goes straight to the model.

The choice lives in `.claude/settings.json` as `env.OUTPUT_LANGUAGE`. New `/compile` runs and `/qa` answers pick it up immediately. Existing notes stay in whatever language they were compiled in, which is deliberate — change the setting, run `/compile <jurisdiction> --force`, and you'll rewrite them.

`/setup` also asks who reads the answers (`/setup es client` sets both at once):

- `lawyer` (default): legal register, citations inline.
- `client`: plain language for people without legal training. `/qa` and `/contract-qa` answer with a short answer, what it means for you, what to do next, when to see a lawyer, and the sources at the end. `/review-contract` adds an "In plain words" line to each finding and writes `lease.summary.md` beside the contract.

It is stored as `env.YAL_AUDIENCE` (`uv run python -m src.config set_audience client`).

### Compile some laws

Start small. Cataluña with a limit of 10 is a good smoke test:

```bash
/compile es-ct --limit 10
```

Then scale up. Constitutional-only is ~50 files; all of Spain is 12k+ and you'll want to run it in batches of a few hundred:

```bash
/compile es --rank constitucion
/compile es
```

### Build the search index

```bash
/index
/index --country es --compiled-only
```

### Ask it something

```bash
/qa What are the housing rights of tenants in Spain?
/qa Does Cataluña have its own data protection laws?
/search right to education --country es --n 10
```

### Review a contract

```bash
/review-contract ~/Downloads/lease.pdf
/contract-qa ~/Downloads/lease.pdf Can the landlord keep the whole deposit?
```

You get `lease.reviewed.pdf` next to the original, with the clauses that conflict with a law in the knowledge base highlighted and a comment on each one citing the law. The original file is never changed.

It needs the index from the previous step and works on text PDFs only. [Contract Review](#contract-review) explains what the colours mean and what it will not catch. This is not legal advice.

### Sanity check

```bash
/lint
/lint --jurisdiction es-ct
/lint --broken-links
```

---

## Slash Commands

| Command | Description |
|---------|-------------|
| `/setup [<language-code>] [lawyer\|client]` | Pick output language and audience (plain language for non-lawyers) |
| `/compile <jurisdiction> [--limit N] [--rank R] [--force]` | Compile raw laws into knowledge graph |
| `/index [--country X] [--compiled-only] [--raw-only] [--keyword-only] [--rebuild]` | Build / update the vector index (ChromaDB, local multilingual embeddings) and the BM25 keyword index |
| `/search <query> [--country X] [--rank R] [--n N]` | Keyword (BM25) + vector search, merged by rank fusion, over articles and compiled notes |
| `/qa <question>` | RAG answer with inline citations |
| `/lint [--jurisdiction X] [--broken-links]` | Health check on knowledge base |
| `/review-contract <pdf> [--country X] [--force]` | Check a contract PDF against the laws; returns a highlighted copy |
| `/contract-qa <pdf> <question>` | Ask follow-up questions about a reviewed contract |
| `/draft-letter <pdf> [--findings 1,3] [--ca]` | Draft the tenant's letter to the landlord from a reviewed contract (Spanish or Catalan) |
| `/caselaw <question>` | Case law: searches the judgments you have added, else runs one CENDOJ search, adds up to 3 judgments and answers citing each legal ground as `[ROJ, FJ N]` (needs the `caselaw` extra, see below) |
| `/qa <question> --arguments` | Arguments for and against, with what the courts have decided |
| `/calc <request>` | Calculators: deposit return with interest, rent update, legal interest, deadlines (a helper to check), dismissal compensation. Shows formula, inputs and articles ([sources](docs/rules/calc.md)) |

Spain's regional codes: `es` for national, plus `es-ct`, `es-md`, `es-an`, `es-pv`, `es-ga`, `es-vc`, `es-ib`, `es-ar`, `es-cn`, `es-cl`, `es-cm`, `es-cb`, `es-as`, `es-ri`, `es-nc`, `es-mc` for the 17 autonomous communities.

---

## Contract Review

```bash
/review-contract ~/Downloads/lease.pdf                 # review it
/review-contract ~/Downloads/lease.pdf --country es    # say which country's law governs it
/review-contract ~/Downloads/lease.pdf --force         # redo an existing review
/contract-qa ~/Downloads/lease.pdf Can the landlord keep the whole deposit?
```

Claude reads the contract clause by clause, searches the index for the law on each point, reads the article itself, and records where the two conflict.

For a Spanish residential lease, fixed **rule checks** run as well: deposit and extra guarantees (LAU Art. 36), agency fees (Art. 20.1), more than one month's rent in advance (Art. 17.2), a waiver of the mandatory extension (Arts. 6 and 9), early-termination penalties (Art. 11) and rent updates above the IPC (Art. 18). Each rule reads the facts it needs (rent, deposit, term, signing date, landlord type) and applies the version of the law in force on the signing date. A rule whose facts are missing is listed as "not run" rather than guessed. Rule findings are marked `rule-based check` in their comment. The thresholds and their BOE sources are in [`docs/rules/lau.md`](docs/rules/lau.md).

### What you get back

| File | Contents |
|------|----------|
| `lease.reviewed.pdf` | A copy of the contract with one highlight per finding. Each highlight carries a comment: the issue, the explanation and the citation. A summary note is attached at the top right of page 1, shown as a small blue square |
| `lease.review/findings.json` | The review itself: findings, missing terms, and topics the knowledge base does not cover |
| `lease.review/passages.txt` | The contract split into numbered passages, which is what the findings and `/contract-qa` refer to (`[¶14, p.2]`) |
| `lease.summary.md` | Client mode only: a plain-language summary (what was found, what to do, when to see a lawyer). Git-ignored |
| `lease.review/rules.json` | The facts the rule checks read and their findings (for reference; the PDF recomputes them) |
| `lease.letter.md`, `lease.letter.pdf` | After `/draft-letter`: the draft letter to the landlord, as editable text and as a PDF. Git-ignored |

### What the colours mean

| Colour | Confidence | Meaning |
|--------|------------|---------|
| Red | high | The clause contradicts a specific article as written. Always cites that article |
| Orange | medium | It probably conflicts, but that depends on facts or interpretation the contract does not settle, or the law may no longer be in force |
| Yellow | low | Worth a second look; the law found is only loosely on point |

Every comment also starts with `[HIGH]`, `[MEDIUM]` or `[LOW]`, so the colour is never the only signal.

### What keeps it honest

- **Citations are checked before the PDF is written.** The cited law must be in the index, and a cited article must exist in that law's text. An invented reference stops the run.
- **No guessing.** A topic the knowledge base has no law for is listed as "not covered" in the summary note. A review with no findings says so, and says that no highlights does not mean the contract is sound.
- **Nothing is skipped silently.** Pages that could not be read and passages that were not reviewed are listed in the summary note.
- **Your contract is never modified.** If the file changes after a review, the old findings are discarded and the next run starts again.

### Draft a letter to the landlord

```
/draft-letter ~/Downloads/lease.pdf
```

After a review, this writes `lease.letter.md` and `lease.letter.pdf`: a letter from the tenant to the landlord or the renting company, in the contract's language (Spanish or Catalan). It follows how lawyers write a pre-claim letter in Spain: sender and recipient, the contract, numbered facts, then each disputed clause quoted with the reason, the legal basis and what is asked, a concrete proposal, and an invitation to negotiate with a 30-day period to answer. Since April 2025 a civil claim is admitted only after an attempt to negotiate (Ley Orgánica 1/2025), and a bare demand with a threat to sue is not one, so the tool refuses a letter without a proposal.

What keeps it honest:

- Every claim is a finding of the review. Yellow (`low`) findings cannot be claimed.
- The clause text and the citations are copied from the review, and laws are named by their official title. An article or judgment named anywhere else in the text must be one that finding cites.
- Names, ids, addresses and dates the contract does not state are left as blanks to fill, never guessed.

It is a draft for a lawyer to read, not a letter ready to send. The command also prints how to send it (burofax with certified text and acknowledgement of receipt) and the deadlines that follow. Sources and rules: [`docs/rules/letter.md`](docs/rules/letter.md).

### Limits

- **It only knows the laws in your index.** A contract with few highlights is not necessarily a sound contract; check the "not covered" list.
- **Red findings need the raw laws.** Article-level citations are checked against the law files in `legalize-<country>/`. With only compiled notes indexed, findings stop at orange.
- **Text PDFs only.** Scanned and rotated pages are skipped. There is no OCR.
- **The tool's own labels are in English** (`[HIGH]`, the summary headings). The review text follows your `/setup` language; the rule-based findings are in English or Spanish only.
- **`*.review/` and `*.reviewed.pdf` are git-ignored; the contract itself is not.** Keep contracts outside this repository, or out of your commits.

---

## Architecture

```
your-ai-lawyer/
├── legalize-es/              # Spain raw laws (git submodule, 12K+ files)
├── knowledge/                # Compiled Obsidian vault
│   ├── laws/es/              # One .md per law: summary, provisions, wikilinks
│   ├── concepts/             # Concept index files with backlinks
│   └── jurisdictions/        # Per-country overview notes
├── data/
│   ├── index.json            # Per-law compilation status
│   ├── compile.log           # Run history (NDJSON)
│   ├── manifest.json         # MD5 hashes for change detection
│   └── chroma/               # ChromaDB vector store (gitignored)
└── src/
    ├── compiler/             # parser, extractor, batch, tracker, lint
    ├── contract/             # Contract review: extract passages, validate findings, annotate PDF
    ├── indexer/              # ChromaDB embedding pipeline
    └── query/                # Keyword + vector search, rank fusion
```

### Compilation pipeline

```
legalize-<country>/
  raw markdown + YAML frontmatter
          │
          ▼  /compile (Claude Code reads + writes directly)
          │   list_files.py  →  lists files needing compilation
          │   tracker.py     →  records result in index.json + compile.log
          │
knowledge/laws/<country>/
  compiled notes with [[wikilinks]]
          │
          ▼  /index (local multilingual ONNX embeddings — no API key)
          │
data/chroma/ + data/bm25/
  compiled + raw_chunks collections, BM25 keyword index over both
          │
          ▼  /qa or /search
  citations: [BOE-A-XXXX-XXXXX, Art. N]
```

### Contract review pipeline

```
lease.pdf
          │
          ▼  src/contract/extract.py (no model)
          │
lease.review/passages.txt
  numbered passages + word positions
          │
          ▼  /review-contract (Claude Code reads + writes directly)
          │   search.py      →  finds the law text for each clause
          │   legalize-*/    →  the article is read in full before judging
          │
lease.review/findings.json
          │
          ▼  src/contract/annotate.py (no model)
          │   checks every citation against the index and the law text
          │
lease.reviewed.pdf
  highlights + comments + summary note
```

### What a compiled note looks like

Every `knowledge/laws/es/<identifier>.md` starts with YAML frontmatter:

```yaml
---
identifier: BOE-A-1978-31229
title: "Constitución Española"
country: es
jurisdiction: es
rank: constitucion
status: in_force
compiled_at: 2026-04-21
---
```

Then a summary, key provisions (bullets), cross-references as wikilinks, any supersedes/implements relationships, concept tags, and a path back to the raw source. `knowledge/` is a valid Obsidian vault — point Obsidian at it and the graph is there.

---

## Case law lookup (preview)

Judgments are looked up on CENDOJ, the judiciary's public database, only when you ask: one search or one judgment at a time. There is no corpus and no bulk download (CENDOJ's legal notice forbids both). A fetched judgment is kept in `data/cases/` (git-ignored) and never downloaded again.

CENDOJ refuses clients that are not browsers, so the lookup drives a headless Chromium. It is an optional install:

```bash
uv sync --extra caselaw && uv run playwright install chromium   # about 100 MB
uv run python -m src.caselaw.cendoj search "fianza arrendamiento" --court ts-civil --from 2020-01-01 --n 5
uv run python -m src.caselaw.cendoj fetch "STS 6063/2025"
uv run python -m src.caselaw.cases add "STS 6063/2025"          # parse + add to the local case library
uv run python -m src.caselaw.cases search "devolución de la fianza" --n 5
uv run python -m src.caselaw.cases show "STS 6063/2025" --fj 3
```

`/caselaw` and `/qa --arguments` do this for you. Added judgments are split into their numbered legal grounds (FJ 1 = PRIMERO, FJ 2 = SEGUNDO…), the laws they cite are linked to the indexed laws, and they are searchable in a separate local index in `data/cases/chroma` that is never packed into the prebuilt index. A judgment is cited only after its ground has been read from the library, and `/review-contract` accepts `{"judgment": "<ROJ>", "fj": N}` citations only for judgments in it. You can also add a PDF you downloaded from CENDOJ yourself: `uv run python -m src.caselaw.cases add ~/Downloads/STS_6063_2025.pdf`.

Requests are at least 3 seconds apart and a search returns at most 10 results. If CENDOJ refuses a request or shows a CAPTCHA, the lookup stops and prints the link to open in your browser; it never tries to get past either.

---

## Tracking

Three files in `data/` track compilation state:

| File | Contents |
|------|---------|
| `manifest.json` | `{ raw_path: md5_hash }` — skips unchanged files on recompile |
| `index.json` | Per-law record: `status`, `compiled_at`, `note_path`, `error` |
| `compile.log` | NDJSON run history: timestamp, jurisdiction, counts, error IDs |

Check status directly:

```bash
uv run python -m src.compiler.tracker status
uv run python -m src.compiler.tracker status --jurisdiction es-ct
uv run python -m src.compiler.tracker log --n 20
```

---

## Adding a New Country

All the raw legislation comes from [legalize-dev](https://github.com/legalize-dev) — one repo per country, Markdown + YAML frontmatter, maintained independently.

Replace `XX` with a country code below and run:

```bash
git submodule add https://github.com/legalize-dev/legalize-XX.git legalize-XX
git submodule update --init legalize-XX
claude .
/compile XX --limit 20
/index --country XX
/qa What are the employment rights in France?
```

For the big ones (US has 60k+ sections, Portugal 109k+ norms), don't try to compile everything at once. Do it in batches by legal rank, and keep an eye on the tracker:

```bash
/compile us --rank statute --limit 50
/compile pt --rank lei --limit 50
uv run python -m src.compiler.tracker status --jurisdiction us
```

---

## Available Countries

28 countries. Pick one, submodule it, compile. Spain is the only one wired up in this repo so far — everything else is a `git submodule add` away.

| Country | Code | Submodule | Laws | Source |
|---------|------|-----------|------|--------|
| 🇦🇩 Andorra | `ad` | `legalize-ad` | — | BOPA |
| 🇦🇷 Argentina | `ar` | `legalize-ar` | — | Infoleg |
| 🇦🇹 Austria | `at` | `legalize-at` | — | RIS |
| 🇧🇪 Belgium | `be` | `legalize-be` | — | Justel |
| 🇨🇱 Chile | `cl` | `legalize-cl` | — | BCN / Ley Chile |
| 🇨🇿 Czech Republic | `cz` | `legalize-cz` | — | ⚠️ Under development |
| 🇩🇰 Denmark | `dk` | `legalize-dk` | — | retsinformation.dk |
| 🇪🇪 Estonia | `ee` | `legalize-ee` | — | Riigi Teataja |
| 🇫🇮 Finland | `fi` | `legalize-fi` | — | Finlex |
| 🇫🇷 France | `fr` | `legalize-fr` | — | Légifrance |
| 🇩🇪 Germany | `de` | `legalize-de` | — | gesetze-im-internet.de |
| 🇬🇷 Greece | `gr` | `legalize-gr` | — | ΦΕΚ Α' |
| 🇮🇪 Ireland | `ie` | `legalize-ie` | — | legislation.ie |
| 🇮🇹 Italy | `it` | `legalize-it` | — | Normattiva |
| 🇰🇷 South Korea | `kr` | `legalize-kr` | — | 국가법령정보센터 |
| 🇱🇻 Latvia | `lv` | `legalize-lv` | — | likumi.lv |
| 🇱🇹 Lithuania | `lt` | `legalize-lt` | — | TAR / data.gov.lt |
| 🇱🇺 Luxembourg | `lu` | `legalize-lu` | — | legilux.lu |
| 🇳🇱 Netherlands | `nl` | `legalize-nl` | — | Basis Wetten Bestand |
| 🇳🇴 Norway | `no` | `legalize-no` | — | Lovdata (NLOD 2.0) |
| 🇵🇱 Poland | `pl` | `legalize-pl` | — | Sejm / Dziennik Ustaw |
| 🇵🇹 Portugal | `pt` | `legalize-pt` | 109K+ | Diário da República |
| 🇸🇰 Slovakia | `sk` | `legalize-sk` | — | Slov-Lex |
| 🇪🇸 Spain | `es` | `legalize-es` ✅ | 12K+ | BOE |
| 🇸🇪 Sweden | `se` | `legalize-se` | — | riksdagen.se |
| 🇺🇦 Ukraine | `ua` | `legalize-ua` | — | Verkhovna Rada |
| 🇬🇧 United Kingdom | `gb` | — | — | Coming soon |
| 🇺🇸 United States | `us` | `legalize-us` | 60K+ | US Code |
| 🇺🇾 Uruguay | `uy` | `legalize-uy` | — | IMPO |

✅ = already added as submodule · ⚠️ = under active development, structure may change

---

## Contributing

Issue first, PR second. Most useful contributions right now: adding a new country submodule, tightening the compile prompts, improving the linter, or writing a better extractor for a specific legal rank.

## Acknowledgements

None of this works without [legalize-dev](https://github.com/legalize-dev). They scrape, clean, and version the raw government publications into Markdown; this repo just compiles a graph on top. Each country submodule is maintained over there under its own license.

## Terms of Use

This is not legal advice. I'm not a lawyer. The compiled summaries, Q&A answers and contract reviews are generated by a language model from publicly available government sources, which can be outdated or incomplete, and the model can be wrong. If you're making a decision that matters, talk to an actual lawyer and verify against the original source the citations point to.

By using this you accept that:
- The maintainers aren't liable for anything that goes wrong
- Laws change. Compiled notes are a snapshot, not the current state
- The law texts come with their own reuse conditions (see License). If you redistribute them or build something commercial on top, meeting those is on you

## License

MIT for the code: use it, change it, ship it, commercially or not.

That license does not cover the law texts. They live in the legalize-dev submodules, each under its own terms. Spain's (`legalize-es`) follows the BOE reuse conditions, which require citing the source. Check the submodule's `LICENSE` before you reuse the text. The compiled notes in `knowledge/` are derived from those texts; each one keeps its `source` link.
