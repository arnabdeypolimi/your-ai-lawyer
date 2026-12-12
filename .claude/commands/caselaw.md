Look up Spanish case law on CENDOJ on demand, add judgments to the local case library, and summarise them with citations to their legal grounds. No API key required.

Usage: `/caselaw <question or search words>` · `/caselaw add <ROJ | path/to/judgment.pdf>` · `/caselaw show <ROJ> [FJ N]` · `/caselaw list`

## Ground rules (always)

- Every request to CENDOJ is made because the user asked in this command. Run **one** CENDOJ search per request and fetch **at most 3** judgments, each one the user chose or that you name before fetching. Never loop over result pages, never fetch "all" results, never build a collection. CENDOJ's legal notice forbids bulk download.
- If a command prints that CENDOJ refused the request, timed out or asked for a CAPTCHA, stop. Give the user the link it printed so they can open it in their browser (and pass the downloaded PDF with `/caselaw add <file>`). Do not retry and never try to get around it.
- Cite a judgment only after reading the ground in the library: **[STS 6063/2025, FJ 3]** (ROJ plus legal-ground number; FJ 3 is TERCERO). Check each one before answering:

```bash
uv run python -m src.caselaw.cases check "<ROJ>" --fj <N>
```

  It must print `ok`. Never cite a judgment from memory, from a CENDOJ summary snippet, or one quoted inside another judgment you have not added.

If a command says the browser extra is missing, tell the user to run `uv sync --extra caselaw && uv run playwright install chromium` (about 100 MB, once).

## `/caselaw <question>`

1. First search the library (no network):

```bash
uv run python -m src.caselaw.cases search "<question>" --n 5
```

2. If the library answers the question, go to step 5. Otherwise turn the question into Spanish search words (legal terms as courts write them: "fianza arrendamiento devolución", "despido improcedente salarios de tramitación") and pick filters when the question implies them: `--court ts|ts-civil|ts-social|ts-contencioso|ts-penal|an|tsj|tsj-social|tsj-contencioso|tsj-civil-penal|ap|jpi`, `--jurisdiction civil|social|contencioso|penal`, `--from/--to YYYY-MM-DD`. Prefer the Tribunal Supremo (`--court ts` or a chamber) for doctrine. Run one search:

```bash
uv run python -m src.caselaw.cendoj search "<spanish words>" [filters] --n 10
```

3. Show the user the results (court, date, ROJ, ECLI, summary) and pick up to 3 that fit the question best, saying why. Unless the user asked you to choose, ask which to add.

4. Add each chosen judgment (fetches it once; later runs use the cache):

```bash
uv run python -m src.caselaw.cases add "<ROJ>"
```

5. Read the grounds that matter, one at a time:

```bash
uv run python -m src.caselaw.cases show "<ROJ>" --fj <N>
```

   Use `show "<ROJ>"` without `--fj` for the whole note (header, cited laws, ground titles) when you need to see which grounds exist.

6. Answer in the configured language (`uv run python -m src.config get_language`; audience via `uv run python -m src.config get_audience`, plain words in `client` mode):
   - what the court decided (outcome, and whether the judgment is from the Tribunal Supremo, which sets doctrine, or a lower court, which does not bind others);
   - the reasoning, citing **[ROJ, FJ N]** for every point;
   - the laws the court applied, as **[BOE-…, Art. N]** where the note's `cited_laws` gives an identifier (verify articles with `/search` before relying on them);
   - the date of each judgment, and that later judgments or law changes may have changed the position.
   End with **Sources**: each judgment's ROJ, ECLI, court, date and CENDOJ link (`source_url` in its note), then the laws.

## `/caselaw add <ROJ | file.pdf>`

Run `uv run python -m src.caselaw.cases add "<ROJ or path>"` and report what it printed (legal grounds, outcome, cited laws). A PDF must be a judgment downloaded from CENDOJ (it starts with `Roj: … - ECLI: …`).

## `/caselaw show <ROJ> [FJ N]` and `/caselaw list`

Run `uv run python -m src.caselaw.cases show "<ROJ>" [--fj N]` or `uv run python -m src.caselaw.cases list` and present the output.
