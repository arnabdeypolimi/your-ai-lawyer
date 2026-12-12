Answer a legal question using the compiled knowledge base. No API key required.

## Step 1 — Semantic search

```bash
uv run python -m src.query.search "$ARGUMENTS" --n 8
```

If the index is empty (no results or error), tell the user to run `/index` first.

Optional filters the user can include in their question:
- "in Spain" → append `--country es`
- "in Cataluña" or "es-ct" → append `--country es`
- "only leyes" → append `--rank ley`

## Step 2 — Read top compiled notes

For each result that has a `source_path` pointing to a `knowledge/laws/` file, use the Read tool to read that compiled note to get the full context (not just the search snippet).

## Step 3 — Answer with citations

First, determine the user's preferred output language:

```bash
uv run python -m src.config get_language
```

Answer the question based on the retrieved content. Rules:
0. Write the answer prose in the configured language (e.g. Spanish if `es`, Catalan if `ca`). Inline citations like **[BOE-A-XXXX-XXXXX, Art. N]** and identifiers stay unchanged regardless of language.
1. Cite every claim inline as **[BOE-A-XXXX-XXXXX, Art. N]** or just **[BOE-A-XXXX-XXXXX]** if no specific article
2. Distinguish national law from regional/autonomous community law when relevant
3. Each result shows the law's status and the date its consolidated text was last updated. A law shown as REPEALED, EXPIRED or ANNULLED is no longer applicable: say so next to every claim that relies on it, and prefer an in-force law on the same point. Treat any other status, including `unknown`, as unverified and say so. Say that the answer reflects each cited law as of its own last-updated date
4. If the knowledge base lacks sufficient information to answer confidently, say so — do not speculate
5. End with a **Sources** section listing all cited identifiers with their titles, status, last-updated date and official link (`Official text:` in the search output)

### Client mode

Check the audience:

```bash
uv run python -m src.config get_audience
```

If it is `client`, the reader has no legal training. Keep rules 0, 2, 4 and 5 above. Two rules change:

- **Rule 1 (inline citations) is replaced:** do not put `[BOE-…, Art. N]` markers or article numbers in the body. Every claim still needs a source, listed in **Sources** at the end in the order the claims appear.
- **Rule 3 (status) is said in plain words:** when a claim relies on a law that is not in force or whose status is unknown, say so in the sentence ("this rule may no longer apply: the law was repealed"), and give the status in Sources.

Write the answer with these headings, in the output language:

1. **Short answer**: one or two sentences, no jargon. If the answer depends on facts you do not have, say which.
2. **What it means for you**: the rule in everyday words, with any numbers (amounts, deadlines) spelled out. Explain any legal term you cannot avoid the first time you use it.
3. **What you can do next**: concrete steps, in order (what to ask for, what to keep, which deadline to watch).
4. **When to see a lawyer**: the situations in which this answer is not enough (money at stake, a deadline running, a court letter, facts that differ from the question). If none apply, say a lawyer is still the way to be sure.
5. **Sources**: the citations, here at the end rather than inline: identifier, article, title, status, last-updated date and official link.

Short sentences. No Latin. End with one line saying this is general information, not legal advice.

If it is `lawyer`, answer as described above.

## Case law

Without `--arguments`, check the local case library for judgments on the question (no network):

```bash
uv run python -m src.caselaw.cases search "$ARGUMENTS" --n 3
```

Use a result only after reading its ground (`uv run python -m src.caselaw.cases show "<ROJ>" --fj <N>`), cite it as **[ROJ, FJ N]**, and check it with `uv run python -m src.caselaw.cases check "<ROJ>" --fj <N>` (must print `ok`). If the question turns on how courts apply the law and the library has nothing, say so and offer `/caselaw <question>` to look judgments up on CENDOJ; do not look them up unasked.

## `--arguments`: for and against

If `$ARGUMENTS` contains `--arguments`, remove it from the question and, after the law search above, build the line of authority from case law:

1. Follow `/caselaw` (`.claude/commands/caselaw.md`) for the lookup: library first, then **one** CENDOJ search if needed, adding **at most 3** judgments, with all its ground rules (stop on refusal or CAPTCHA, no bulk fetching). Running `/qa --arguments` is the user's request for that one lookup. Prefer the Tribunal Supremo; include a lower-court judgment only to show a contrary line.
2. Read the grounds that decide the point in each judgment.
3. Answer with these headings, in the output language:
   - **Question**: the legal point, in one sentence.
   - **Arguments for** (the claimant's or the position the user asked about): each argument with the law **[BOE-…, Art. N]** and the judgments that accept it **[ROJ, FJ N]**.
   - **Arguments against**: the same, for the opposite position.
   - **What the courts have decided**: per judgment, court, date, outcome and the deciding reason **[ROJ, FJ N]**, newest first; say which ones are Tribunal Supremo doctrine (two or more consistent TS judgments are "jurisprudencia" under CC art. 1.6) and which are lower courts.
   - **Assessment**: which side the authority favours and how strongly; what facts would change it; the date of the newest judgment read.
   - **Sources**: laws, then judgments (ROJ, ECLI, court, date, CENDOJ link).
4. Every **[ROJ, FJ N]** must pass `cases check`. If only one side has support in what you read, say that you found none for the other side in the judgments read, not that none exists.

