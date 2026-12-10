One-time project setup. Picks the output language for compiled notes and `/qa` answers, and who the answers are written for.

## Step 1 — Show current language

```bash
uv run python -m src.config get_language
```

## Step 2 — Ask the user which language they prefer

Offer this curated list and ask the user to pick one (or type a custom BCP-47 code):

| Code | Language   |
|------|------------|
| `en` | English    |
| `es` | Spanish    |
| `ca` | Catalan    |
| `fr` | French     |
| `it` | Italian    |
| `de` | German     |
| `pt` | Portuguese |

`$ARGUMENTS` may hold a language code, an audience (`lawyer` or `client`), or both in either order (`/setup es`, `/setup es client`, `/setup client`). Split it into words: a word that is `lawyer` or `client` is the audience (Step 3b); the other word, if any, is the language code. Pass only that one word to `set_language`. If no language word was given, ask for it; never pass `lawyer`, `client` or several words as a language code.

## Step 3 — Persist the choice

```bash
uv run python -m src.config set_language <code>
```

This writes `env.OUTPUT_LANGUAGE` into `.claude/settings.json`. The value is shared across the repo (any collaborator cloning the project inherits it, but each can override locally via `.claude/settings.local.json`).

## Step 3b — Audience

```bash
uv run python -m src.config get_audience
```

Ask who will read the answers, unless `$ARGUMENTS` already holds `lawyer` or `client` (see Step 2):

| Value | For | `/qa`, `/contract-qa` and `/review-contract` write |
|-------|-----|------|
| `lawyer` (default) | Lawyers and legal staff | Legal register, citations inline |
| `client` | People without legal training | Plain language: what it means, what to do next, when to see a lawyer; citations at the end; a plain-language line on each contract finding and a `<stem>.summary.md` |

```bash
uv run python -m src.config set_audience <lawyer|client>
```

This writes `env.YAL_AUDIENCE` into `.claude/settings.json`. The file wins over a `YAL_AUDIENCE` variable left in the session from before, so the change applies at once.

## Step 4 — Confirm and point to next steps

Print a short confirmation including the language name and the audience, then tell the user:

- Existing compiled notes in `knowledge/laws/` are NOT retroactively translated. Run `/compile <jurisdiction> --force` if you want to re-localize them.
- New `/compile` and `/qa` runs will honor the chosen language immediately. No restart needed.
- Suggested next step: `/compile es-ct --limit 10` (or any jurisdiction).

## Notes

- `OUTPUT_LANGUAGE` is exposed as a shell env var in every session because it lives under `.claude/settings.json → env`. Python reads it via `src.config.get_language()`; Claude Code surfaces it to Bash.
- A language override in the parent shell (`OUTPUT_LANGUAGE=fr claude .`) takes precedence over the file value for that session only.
