Review a contract PDF against the legal knowledge base and write an annotated copy. No API key required.

Usage: `/review-contract <path-to-pdf> [--country <code>] [--force]`

`$ARGUMENTS` holds the path and the flags. The path may contain spaces: everything before the first `--` flag is the path. Always quote it in shell commands.

For a contract at `<dir>/<stem>.pdf` the review data lives in `<dir>/<stem>.review/` and the annotated copy is `<dir>/<stem>.reviewed.pdf`. Never modify the contract itself.

## Step 1 — Is there already a review?

```bash
uv run python -m src.contract.extract "<pdf>" --status
```

- If the command exits with an error (for example `File not found`), relay the message and stop.
- `reviewed` and no `--force`: tell the user a review already exists, give the path of `<stem>.reviewed.pdf`, mention `/contract-qa` for questions and `--force` to redo it, and stop.
- `no-review`, `incomplete` (an earlier run wrote findings but never produced the PDF), `changed`, or `--force`: continue.

## Step 2 — Read the contract into passages

```bash
uv run python -m src.contract.extract "<pdf>"
```

If it exits with an error, relay the message and stop. Otherwise note the passage count and any skipped pages.

If the contract file sits inside this git repository, tell the user once that the contract itself is not git-ignored (only `<stem>.review/`, `<stem>.reviewed.pdf` and `<stem>.summary.md` are) and should be kept out of commits.

## Step 2b — Rule checks

```bash
uv run python -m src.contract.rules "<pdf>"
```

This runs fixed checks of Spanish residential leases against the LAU (deposit, extra guarantees, agency fees, advance rent, waiver of the extension, early-termination penalty, rent update; see `docs/rules/lau.md`). It prints the facts it read (rent, deposit, term, signing date, landlord type), the rule findings and the checks it could not run. Note them:

- `annotate` adds the rule findings to the PDF by itself, marked as rule-based. Do **not** copy them into `findings.json`. A finding of yours on the same passage, citing the same LAU article and quoting the same words, is dropped as a duplicate; a finding of yours about a different problem in that passage is kept.
- If a fact it printed is wrong (for example it read the deposit from the wrong clause), say so in the `summary` and review that clause yourself.
- Checks it could not run are listed in the PDF note. Review those clauses yourself as usual.
- Rule findings are written in English or Spanish only. If the output language is another one, say in the `summary` (in that language) what each rule finding means.

## Step 3 — Output language and audience

```bash
uv run python -m src.config get_language
uv run python -m src.config get_audience
```

## Step 4 — Understand the contract

Read `<dir>/<stem>.review/passages.txt` from start to finish. If it is long, read it in several parts; do not skip any.

Work out:
- the contract type (lease, employment, services, sale, ...);
- which country's law governs it: `--country` if given, otherwise the governing-law clause or the parties' addresses, otherwise unknown;
- the region, if the contract is tied to one.

Search can only filter by top-level country. If `--country` is a region code such as `es-ct`, search with its country (`--country es`) and keep the region as context. If the country is unknown, search without `--country` and say so in the summary.

## Step 5 — Check every clause against the laws

Go through **all** passages in order. Skip headings, party details and signatures; review every passage that creates an obligation, a right, a deadline, a price, a penalty, a waiver or a termination rule.

For each legal point, run one to three searches:

```bash
uv run python -m src.query.search "<query>" --country <cc> --n 8
```

- Write the query **in the language of the laws** (Spanish for `es`), using the legal terms a statute would use. The local search matches poorly across languages.
- If the search says the index was not found, tell the user to run `/index` and stop.
- For each promising result, read the source before judging. A result whose `Source:` is a raw law file (under `legalize-*/`) is a piece of the law's text: open that file, find the passage, and read the whole article it belongs to, noting the number in its `Artículo N` heading. Results from a law's articles show the article in the citation (`[BOE-..., Artículo 36]`, or `[BOE-..., Disposición transitoria cuarta (dt4)]`); results from preambles and annexes show only `[BOE-...]`, so take the number from the heading in the file. A result whose `Source:` is under `knowledge/laws/` is a compiled note: read the note, and if the raw file named in its Source section exists, read the relevant articles there.
- Note each result's jurisdiction and status. A regional law applies only if the contract is tied to that region.

If you have to stop before the last passage, record the passages you did not reach in `unreviewed`. Never present a partial review as complete.

## Step 6 — Write the findings

Write `<dir>/<stem>.review/findings.json`:

```json
{
  "language": "<output language code>",
  "country": "<top-level country code, or null>",
  "contract_type": "residential lease",
  "summary": "Two to four sentences.",
  "findings": [
    {
      "passage": 14,
      "quote": "the offending words, copied exactly from that passage, or null",
      "confidence": "high",
      "issue": "Short title",
      "comment": "What the clause says, what the law says, why they conflict.",
      "citations": [{"identifier": "BOE-A-1994-26003", "article": "36", "title": "Ley 29/1994 ..."}]
    }
  ],
  "omissions": [
    {"issue": "Short title", "comment": "What the law requires that the contract lacks.", "citations": [{"identifier": "BOE-A-...", "article": "..."}]}
  ],
  "not_covered": ["Non-compete clause (passage 22): no relevant law in the knowledge base"],
  "unreviewed": []
}
```

All top-level keys are required; the four lists may be empty.

A citation may also be a judgment from the local case library, as its own entry: `{"judgment": "STS 6063/2025", "fj": 3}` (ROJ and legal-ground number). Only judgments already added with `/caselaw` (check: `uv run python -m src.caselaw.cases check "<ROJ>" --fj <N>`) pass validation; do not look judgments up on CENDOJ during a review unless the user asks. A judgment never replaces the law citation a `high` finding needs.

Confidence is how sure you are that the clause conflicts with the cited law:
- `high` — the clause contradicts the cited article as written. Needs a citation with an `article`.
- `medium` — it probably conflicts, but that depends on facts or interpretation the contract does not settle; or the cited law's status is not `in_force`; or you only have the law-level summary, not the article.
- `low` — worth a second look; the law you found is only loosely on point.

Rules:
1. Cite only laws you retrieved and read in this run. Nothing from memory. Every identifier is checked against the index and an unknown one is rejected.
2. Write `article` as the number printed in the law's own heading (`Artículo 9 bis.` -> `"9 bis"`; a disposition as its code, `Disposición transitoria cuarta` -> `"dt4"`). Leave `article` out when you only have the compiled note. The article is checked against the law's text, and one that is not there is rejected.
3. If the knowledge base has nothing on a point, do not guess: add it to `not_covered`. If no search returned anything useful at all, open the `summary` by saying the knowledge base did not cover this contract.
4. A law whose status is not `in_force` caps the finding at `medium`, and the comment says the law may be repealed or superseded.
5. Say whether a cited law is national or regional when it matters.
6. Things the law requires that the contract lacks go in `omissions`, each with a citation.
7. `quote` is copied character for character from the passage text, and is short: the sentence or phrase that is the problem. Use null to mark the whole passage.
8. Write `issue`, `comment`, `summary`, `omissions`, `not_covered` and `unreviewed` in the output language from Step 3. Identifiers and article numbers stay as they are.
9. Do not highlight clauses that are fine.
10. If the audience is `client`, add a `plain` field to every finding and omission: one or two sentences in the output language, no legal terms, saying what the clause means for the reader and what they can do (for example "The landlord is asking for three months' deposit; the law allows one. You can ask for the extra two months back or refuse to pay them."). `plain` is optional in `lawyer` mode.

## Step 7 — Validate, then write the PDF

```bash
uv run python -m src.contract.annotate "<pdf>" --check
```

If it lists problems, fix `findings.json` and run it again until it passes. Fix a rejected citation by citing what you actually read, lowering the confidence, or moving the point to `not_covered`; never by inventing an identifier. Then:

```bash
uv run python -m src.contract.annotate "<pdf>"
```

## Step 7b — Plain-language summary (client mode only)

If the audience is `client`, write `<dir>/<stem>.summary.md` in the output language, for a reader without legal training:

If `<dir>/<stem>.summary.md` already exists and its first line is not that marker, it is the user's own file: do not overwrite it; write the summary to `<dir>/<stem>.yal-summary.md` instead and say so. The first line must be exactly `<!-- your-ai-lawyer: contract summary -->`: `extract` only ever deletes a summary that starts with it, so a file of the user's with the same name is left alone. In client mode `--status` reports `incomplete` until this summary exists and is newer than `findings.json`.

```markdown
<!-- your-ai-lawyer: contract summary -->
# <contract type>: what we found

<Two or three sentences: is anything in this contract against the law, and how serious is it.>

## Clauses to look at
- **<issue>** (page N): <plain line>. What you can do: <step>.

## What the contract leaves out
- <omission in plain words>

## What we could not check
- <not covered, rule checks not run, unreviewed passages, skipped pages>

## When to see a lawyer
<When this is not enough: money at stake, a deadline running, the other party refusing.>

## Sources
- [BOE-A-XXXX-XXXXX, Art. N] <title>: <official link>

This is an automated review against the laws in this knowledge base, not legal advice.
```

Include the rule findings from Step 2b. `extract` deletes this file when the contract changes. Like `<stem>.reviewed.pdf`, it is git-ignored.

## Step 8 — Report

In the output language, tell the user:
- the path of the annotated PDF (and of `<stem>.summary.md` in client mode);
- a table of findings: page, passage, confidence, issue, citation as **[BOE-A-XXXX-XXXXX, Art. N]**, including the rule findings from Step 2b marked "rule";
- the rule checks that could not run;
- the omissions;
- what the knowledge base did not cover, passages not reviewed, and pages skipped;
- how many highlights sit on the exact sentence and how many cover the whole passage;
- that this is an automated review against the laws in this knowledge base, not legal advice;
- that they can ask follow-up questions now, or later with `/contract-qa <pdf> <question>`.
