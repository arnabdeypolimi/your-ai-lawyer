Run a Spanish legal calculator and explain the result. No API key required.

Usage: `/calc <what to calculate, in your own words>`

`$ARGUMENTS` is the user's request, for example "deposit of 900 € returned 3 months after the keys", "update a 1,000 € rent in May 2024", "20 working days from a notification on 25 July 2025", "unfair dismissal, started March 2008, salary 30,000".

## Step 1 — Pick the calculator

| Request | Calculator |
|---|---|
| Deposit (fianza) returned late | `deposit` |
| Interest on an unpaid debt | `interest` |
| Yearly rent update | `rent-update` |
| A time limit (plazo) from a notification | `deadline` |
| Dismissal compensation (indemnización por despido) | `dismissal` |

If none fits, say which calculators exist and stop. Do not compute by hand.

## Step 2 — Collect the inputs

Options per calculator: `uv run python -m src.calc <calculator> --help`. Dates are `YYYY-MM-DD`.

- Ask for any required input the request does not give. Never invent a date or an amount.
- `rent-update`: ask for the signing date and the index changes (IPC, and IGC for updates due 2022-03-31 to 2023-12-31, or the INE reference index from 2025) and whether the landlord is a large landlord: Ley 12/2023 art. 3.k (BOE-A-2023-12203) defines a gran tenedor as an owner of more than ten urban residential properties or more than 1,500 m² of residential floor space (garages and storerooms excluded), or of five or more residential properties in a declared tensioned area where the region has set that lower threshold. These figures come from the INE; ask the user for them rather than quoting them from memory.
- `deadline`: ask whether it is a court (`court`), administrative (`administrative`) or civil (`civil`) time limit, and for the regional and local holidays of the place, passed as `--holiday YYYY-MM-DD` (one per holiday). If the user does not know them, run without and stress the warning.
- `dismissal`: the salary is the gross annual pay including pro-rated extra payments.

## Step 3 — Run it

```bash
uv run python -m src.calc <calculator> <options>
```

If it exits with an error, fix the input and run again.

## Step 4 — Answer

Get the output language and audience:

```bash
uv run python -m src.config get_language
uv run python -m src.config get_audience
```

In the output language, give:
1. The result.
2. The formula and the inputs used, as printed.
3. The articles applied, cited as **[BOE-A-XXXX-XXXXX, Art. N]**, with the official links printed.
4. Every line under `Check:`, without softening it. For `deadline`, always say it is a helper whose date must be checked against the local holiday calendar.
5. One line: a calculation aid, not legal advice.

In `client` mode, explain the formula in everyday words, keep the citations at the end, and say when to see a lawyer (a court deadline running, a large amount at stake).
