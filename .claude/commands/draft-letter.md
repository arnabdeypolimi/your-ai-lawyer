Draft a letter from the tenant to the landlord (or the company that rents the flat) about the problems a contract review found. No API key required.

Usage: `/draft-letter <path-to-pdf> [--findings 1,3] [--ca]`

`$ARGUMENTS` holds the path and the flags; everything before the first `--` flag is the path. Always quote it in shell commands. The contract must already be reviewed with `/review-contract`.

The letter is `<dir>/<stem>.letter.md` (and the same text as `<dir>/<stem>.letter.pdf`), written by `src.contract.letter` from `<dir>/<stem>.review/letter.json`, which you write. The structure, the formulas and the legal effects it relies on are in `docs/rules/letter.md`; read it once before the first letter of a session.

## Ground rules (always)

- The letter asserts only what the review supports. Each claim points at a finding or an omission by its number; the clause text and the legal citations are copied from the review by the tool, never typed by you.
- Claim only `medium` and `high` findings. A `low` finding is a point to look at, not one to assert; the tool rejects it.
- Never invent names, ids, addresses, dates or amounts. Take them from the contract's passages when they are there; otherwise leave the field out and the letter shows a blank to fill.
- In `ground`, `request`, `facts` and `proposal` name only articles and judgments the claim's finding cites; the tool rejects any other. Do not write BOE identifiers in the letter's text.
- The tone is firm and professional: no threats, no adjectives about the other party, no legal Latin. One point per claim.

## Step 1 — What can be claimed

```bash
uv run python -m src.contract.letter "<pdf>" --list
```

If it exits with an error, relay the message and stop (no review: tell the user to run `/review-contract` first). Read `<dir>/<stem>.review/findings.json` for the comments behind each finding, and `<dir>/<stem>.review/passages.txt` for the parties, the address of the dwelling and the signing date.

Choose the claims: `--findings` if given, otherwise every `medium` and `high` finding and every omission that has a citation. If nothing can be claimed, say so and stop; do not write a letter on `low` findings.

## Step 2 — Write `letter.json`

Write `<dir>/<stem>.review/letter.json`. The letter's language is the contract's and the recipient's: `es`, or `ca` if `--ca` was given or the contract is in Catalan. It is **not** the user's output language.

```json
{
  "language": "es",
  "place": "Barcelona",
  "date": "YYYY-MM-DD (today)",
  "sender": {"name": "...", "id": "DNI/NIE", "address": "...", "email": "..."},
  "recipient": {"name": "...", "address": "...", "kind": "company"},
  "property": "la vivienda situada en ...",
  "signed": "YYYY-MM-DD",
  "facts": ["One sentence per fact, in order: who rents what, since when, what was paid."],
  "claims": [
    {"finding": 1,
     "ground": "What the clause says, what the law says, why they conflict. Two or three sentences.",
     "request": "What the recipient is asked to do about this clause."},
    {"omission": 1, "ground": "...", "request": "..."}
  ],
  "proposal": "The concrete agreement offered: for example an annex to the contract with these changes, or the refund of a stated amount by a stated date.",
  "days": 30,
  "reply_to": "postal or e-mail address for the answer",
  "attachments": ["Copia del contrato de arrendamiento"],
  "lawyer": false
}
```

- `sender`, `recipient`, `place`, `property`, `signed`, `reply_to`: leave out (or `null`) whatever the contract does not state. `recipient.kind` is `company` or `person`.
- `proposal` is required. A bare demand with a threat to sue does not count as an attempt to negotiate (LO 1/2025 arts. 5 and 7); the letter must offer a concrete solution and invite an answer.
- `days` is 30 to 90 (default 30: the law counts 30 natural days without a written reply before the negotiation ends).
- `lawyer: true` only if the user says a lawyer will assist; the letter then says so (LO 1/2025 art. 6.3).
- Write in the first person, as the tenant. Use forms that do not assume the sender's gender ("como parte arrendataria").
- When `ground` names an article, name its law in words in the same sentence ("el artículo 36 de la Ley de Arrendamientos Urbanos").

## Step 3 — Validate, then write the letter

```bash
uv run python -m src.contract.letter "<pdf>" --check
```

Fix `letter.json` until it passes; never work around a rejected article or judgment by rewording it. Then:

```bash
uv run python -m src.contract.letter "<pdf>"
```

## Step 4 — Report

In the output language (`uv run python -m src.config get_language`), tell the user:

- the paths of `<stem>.letter.md` and `<stem>.letter.pdf`, and how many blanks are left to fill (to change the wording, tell you: you edit `letter.json` and run the command again);
- which findings the letter claims and which it leaves out (the `low` ones) and why;
- the notes the command printed, translated: it is a draft for a lawyer to read; how to send it (burofax with certified text and acknowledgement of receipt, to the address in the contract, one per landlord who signed); 30 natural days without a written reply end the negotiation; a court claim must then be filed within one year;
- that the letter is in the contract's language, with a short summary of what it says if that is not the user's language;
- that this is an automated draft against the laws in this knowledge base, not legal advice.
