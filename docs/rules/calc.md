# Calculators

Legal calculators run by `/calc` (`uv run python -m src.calc`). Every result prints the formula, the
inputs, the steps and the articles applied. Texts were read from the consolidated laws in
`legalize-es/es/` (corpus as of 2026-04-21) and their git history on **2026-12-10**. Links go to the
BOE consolidated text.

## Calculators

| Calculator | Rule | Article | Conditions and limits | Verified |
|---|---|---|---|---|
| `deposit` | The deposit balance owed to the tenant earns legal interest once one month has passed since the keys were handed back | [LAU art. 36.4](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | Month counted date to date (CC art. 5.1). The user enters the balance actually owed. | 2026-12-10 |
| `interest` | Late payment of money owes the agreed interest, or else the legal interest | [CC art. 1108](https://www.boe.es/buscar/act.php?id=BOE-A-1889-4763) | Simple interest, rate of each day's period, actual days / 365. The judgment rate (+2 points, [LEC art. 576](https://www.boe.es/buscar/act.php?id=BOE-A-2000-323)) is not applied. | 2026-12-10 |
| `rent-update` | Yearly update on the agreed terms, never above the IPC change | [LAU art. 18.1](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | IPC cap for leases signed on or after 2019-03-06 (RDL 7/2019). | 2026-12-10 |
| | Temporary cap: change in the Índice de Garantía de Competitividad | [RDL 6/2022 art. 46.1](https://www.boe.es/buscar/act.php?id=BOE-A-2022-4972) | Updates due 2022-03-31 to 2023-12-31. Binds a large landlord (Ley 12/2023 art. 3.k) always; other landlords only without a new agreement. | 2026-12-10 |
| | Temporary cap: 3% | [RDL 6/2022 art. 46.2](https://www.boe.es/buscar/act.php?id=BOE-A-2022-4972) | Updates due in 2024, same binding rule. | 2026-12-10 |
| | INE reference index as the limit | [LAU DA 11](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | Updates due from 2025. Applied only when the user gives the index; whether it binds leases signed before 2023-05-26 is disputed and the output says so. | 2026-12-10 |
| `dismissal --type unfair` | 33 days' pay per year of service, pro-rated by months, at most 24 months' pay | [ET art. 56.1](https://www.boe.es/buscar/act.php?id=BOE-A-2015-11430) | Contracts from 2012-02-12. | 2026-12-10 |
| | 45 days per year before 2012-02-12 and 33 after; at most 720 days unless the pre-2012 part is larger; never above 42 months' pay | [ET DT 11ª.2](https://www.boe.es/buscar/act.php?id=BOE-A-2015-11430) | Contracts before 2012-02-12. The whole span is rounded to months once; the started month spanning 12 Feb 2012 counts at 45 days (the output says so). | 2026-12-10 |
| `dismissal --type objective` | 20 days' pay per year, pro-rated by months, at most 12 months' pay | [ET art. 53.1.b](https://www.boe.es/buscar/act.php?id=BOE-A-2015-11430) | Daily pay = annual / 365; a started month counts as a whole month (Tribunal Supremo). | 2026-12-10 |
| `deadline --mode civil` | Days from the day after; months and years date to date, last day of the month if no equivalent; non-working days count and do not move the end | [CC art. 5](https://www.boe.es/buscar/act.php?id=BOE-A-1889-4763) | | 2026-12-10 |
| `deadline --mode court` | Start the day after notification; days exclude non-working days; months date to date; an end on a non-working day moves to the next working day | [LEC arts. 130, 133](https://www.boe.es/buscar/act.php?id=BOE-A-2000-323), [LOPJ arts. 182–185](https://www.boe.es/buscar/act.php?id=BOE-A-1985-12666) | Non-working: weekends, national holidays, August, and 24 Dec–6 Jan (from 2023-01-12, LO 14/2022; before, only 24 and 31 Dec). Before 2010-05-04 (Ley 13/2009) Saturdays and 24/31 Dec were working days. From January 2004 LOPJ art. 182 (LO 19/2003) already excluded them; for 2004–2010 the helper follows the LEC (earlier date) and warns. Urgent and labour-court limits not covered. | 2026-12-10 |
| `deadline --mode administrative` | Days are working days (weekends and holidays excluded, August counts); months end on the same day number | [Ley 39/2015 art. 30](https://www.boe.es/buscar/act.php?id=BOE-A-2015-10565) | From 2016-10-02. Before it, Ley 30/1992 art. 48.1: only Sundays and holidays excluded. | 2026-12-10 |

## Data tables (`src/calc/data/`)

Each table records its sources and a `valid_until` date: the last date for which the values were
checked. A date asked about after it produces a warning.

| Table | Content | Source | Valid until |
|---|---|---|---|
| `legal_interest.json` | Interés legal del dinero from 2008 | Each year's Ley de Presupuestos (BOE ids in the file). 2019–2020 and 2024 on: extended budgets, no new rate law in the corpus. | 2026-04-21 |
| `rent_caps.json` | Temporary update caps of RDL 6/2022 art. 46 | Consolidated RDL 6/2022 | 2026-04-21 |

**National holidays** are computed, not tabled: the nine of RD 2001/1983 art. 45.1 a–c
([BOE-A-1983-20906](https://www.boe.es/buscar/act.php?id=BOE-A-1983-20906)) that no region can replace
(1 Jan, Good Friday, 1 May, 15 Aug, 12 Oct, 1 Nov, 6 Dec, 8 Dec, 25 Dec). Regional and local
holidays, the replaceable ones (6 Jan, Holy Thursday, 19 Mar or 25 Jul) and Monday transfers are
given with `--holiday`. A missing holiday can only make a deadline too early, never too late.

**IPC and the INE reference index are inputs**, not tables: their values are published by the INE,
not in the BOE, and were not verified here.

## Worked examples

The tests (`tests/test_calc_*.py`) are worked by hand from the article text, with each step in a
comment. They are not taken from an official published example; adding some (for example from the
Ministry of Labour or a court decision) is open work.

## Risk

The deadline helper is the riskiest calculator: holidays vary by region and town, and special
procedures change the rules. Its output says it must be checked.
