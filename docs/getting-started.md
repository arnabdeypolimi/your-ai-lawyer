# Getting started

From nothing to a first answer, a contract review and a calculation. About 10 minutes with the
prebuilt index; about 5 hours if you build the index yourself.

_Versión en español: [getting-started.es.md](getting-started.es.md)._

## 1. What you need

- macOS or Linux (Windows through WSL).
- [git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/).
- [Claude Code](https://claude.com/claude-code), signed in. No API key is needed: the commands run
  inside Claude Code.
- About 10 GB of free disk space for the laws and the full search index, and about 15 GB while the
  prebuilt index downloads (the compressed parts and the unpacked index exist at the same time).

## One command instead of steps 2 and 3

```bash
curl -fsSL https://arnabdeypolimi.github.io/your-ai-lawyer/install.sh | bash
```

It does steps 2 and 3 for you and tells you what to type next. [Read the script](install.sh) first if you like. Or ask your own Claude Code to do it:

```bash
claude "Set up Your AI Lawyer for me: clone https://github.com/arnabdeypolimi/your-ai-lawyer into ~/your-ai-lawyer and follow its docs/getting-started.md"
```

## 2. Get the code and the laws

```bash
git clone https://github.com/arnabdeypolimi/your-ai-lawyer.git
cd your-ai-lawyer
uv sync
git submodule update --init --recursive    # the Spanish laws, under 1 GB
```

## 3. Get the search index

**Fast: download the prebuilt index** (when the repository has a release with one):

```bash
uv run python -m src.indexer.fetch
```

It downloads the index from the latest release (in parts of under 2 GB), checks every SHA-256
checksum and unpacks it into `data/chroma/` and `knowledge/`. If you already have an index, it stops; `--force` moves the old
one to `data/chroma.old-<date>` first. Compiled notes you already have are kept; only missing ones are
added, and the compile tracker learns about them so `/compile` does not redo them.

**Slow: build it yourself.** Inside Claude Code run `/index`, or:

```bash
uv run python -m src.indexer.embed --country es --raw-only
```

This reads every article of every law (about 685,000 pieces), embeds them with a local multilingual
model (downloaded once, about 470 MB) and builds the keyword index. It takes around five hours on a laptop CPU.

**Updating from an earlier version.** After `git pull && uv sync`, rebuild the keyword index (about 2
minutes):

```bash
uv run python -m src.indexer.embed --keyword-only
```

An index built before v0.5.0 also uses the old English-only embedding model, and `/index` refuses
to add to it. Replace it with the prebuilt one (`uv run python -m src.indexer.fetch --force`) or
re-embed it (`uv run python -m src.indexer.embed --rebuild`, about five hours).

## 4. Open Claude Code and set it up

```bash
claude
```

Then, inside Claude Code:

```
/setup es client
```

`es` makes the answers Spanish (`en`, `ca`, `fr`, `it`, `de`, `pt` also work). `client` asks for plain
language: what it means, what to do next, when to see a lawyer. Use `lawyer` for a legal register.

## 5. Ask a question

```
/qa ¿Cuánto puede pedir el casero de fianza en un alquiler de vivienda?
```

The answer cites each law as `[BOE-A-1994-26003, Art. 36]`, with its status, last-updated date and
a link to the official text at the end.

Case law, looked up only when you ask:

```
/caselaw Does a burofax count if the tenant never collects it?
```

It searches the judgments you already added and, if none fits, runs one search on CENDOJ (the
Spanish judiciary's database), shows the results and adds up to three judgments you choose. The answer
cites each legal ground as `[STS 2462/2022, FJ 3]`. Add `--arguments` to `/qa` for the arguments for
and against. Lookups need a headless browser, installed once (about 100 MB):

```bash
uv sync --extra caselaw && uv run playwright install chromium
```

If CENDOJ refuses a request or asks for a CAPTCHA, the command stops and gives you the link: download
the PDF in your browser and add it with `/caselaw add ~/Downloads/<file>.pdf`.

## 6. Review a contract

Keep contracts outside the repository folder, so they never end up in a commit.

```
/review-contract ~/Downloads/contrato-alquiler.pdf
```

For a Spanish residential lease, fixed rule checks run first. They read the rent, deposit, term,
signing date and landlord type and check them against the LAU:

![Rule checks on a lease](img/rules.svg)

Then Claude reviews every clause and writes `contrato-alquiler.reviewed.pdf` next to the original:
red, orange and yellow highlights, each with a comment and its citation, and a summary note on page 1.
In `client` mode it also writes `contrato-alquiler.summary.md` in plain language.

Follow-up questions:

```
/contract-qa ~/Downloads/contrato-alquiler.pdf ¿Me tienen que devolver la fianza con intereses?
```

A draft letter to the landlord about what the review found:

```
/draft-letter ~/Downloads/contrato-alquiler.pdf
```

It writes `contrato-alquiler.letter.md` and `contrato-alquiler.letter.pdf` in the contract's language
(Spanish or Catalan): each disputed clause quoted, the article it conflicts with, what is asked, a
proposal and an invitation to negotiate with 30 days to answer. Only red and orange findings can be
claimed, and names or dates the contract does not state are left as blanks. It is a draft for a lawyer
to read; the command also says how to send it (burofax).

## 7. Calculate

```
/calc plazo de 5 días hábiles desde una notificación del 19 de diciembre de 2025
```

![The deadline calculator](img/calc-deadline.svg)

Every result shows the formula, the inputs, the articles and what to check. The deadline helper
knows only the national holidays: give your region's and town's holidays, or treat the date as the
earliest possible one.

## 8. Check what you get

Read [What it is for, and what it is not for](../README.md#what-it-is-for-and-what-it-is-not-for)
before relying on an answer. In short: open every cited article, check the law's status and date,
and keep a lawyer in the loop for anything that matters.

## If something goes wrong

| Message | What to do |
|---|---|
| `Index not found. Run /index first.` | Step 3. |
| `legalize-es/... not found` | `git submodule update --init --recursive` |
| `Checksum mismatch` when fetching | Run the fetch again; the download was incomplete. |
| `No keyword index, so results are from vector search only` | `uv run python -m src.indexer.embed --keyword-only` |
| `The keyword index ... is incomplete or damaged` | `uv run python -m src.indexer.embed --keyword-only` |
| `... was built with the old English embedding model` | `uv run python -m src.indexer.fetch --force`, or `--rebuild` (step 3). |
| `The contract changed since it was read` | Run `/review-contract` again. |
| A scanned PDF gives no passages | Only PDFs with a text layer work; there is no OCR. |
