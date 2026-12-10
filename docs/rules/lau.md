# Rental clause rules (LAU)

Deterministic checks that `/review-contract` runs on residential leases before Claude reviews the
contract. Each rule cites one article of the Ley 29/1994, de Arrendamientos Urbanos
([BOE-A-1994-26003](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003)) and fires only when the
facts it needs were found in the contract. A missing fact produces a "could not check" line in the
review note, never a finding.

**Text version checked:** consolidated text as last updated 2023-05-25 (Ley 12/2023), read from
`legalize-es/es/BOE-A-1994-26003.md` and its git history on 2026-12-10. Reform dates below come from
that history (`git log -- es/BOE-A-1994-26003.md`).

## Scope

All rules apply only to a lease of a dwelling (`vivienda`). A contract for `uso distinto del de
vivienda`, a `local`, or a seasonal lease (`temporada`, `vacacional`, Art. 3) is skipped: those leases
are governed by the parties' agreement and Title III, and the deposit is two months (Art. 36.1). When
the use cannot be determined, every rule is skipped and the note says so.

Leases outside Title II's mandatory rules are not detected: dwellings over 300 m² or with an annual
rent over 5.5 times the SMI (Art. 4.2). The note always carries this caveat.

## Reform dates used

| Reform | BOE | Published | In force | What changed for these rules |
|---|---|---|---|---|
| Ley 4/2013 | BOE-A-2013-5941 | 2013-06-05 | 2013-06-06 | Art. 11: tenant may withdraw after 6 months with 30 days' notice; penalty up to one month per remaining year |
| RDL 21/2018 | BOE-A-2018-17293 | 2018-12-18 | 2018-12-19 | Arts. 9, 18, 20, 36.5 (repealed 2019-01-24 when Congress refused to validate it) |
| RDL 7/2019 | BOE-A-2019-3108 | 2019-03-05 | 2019-03-06 | Art. 9: 5 / 7 years minimum term; Art. 18: update capped by IPC; Art. 20.1: agency fees on a company landlord; Art. 36.5: extra guarantee ≤ 2 months |
| Ley 12/2023 | BOE-A-2023-12203 | 2023-05-25 | 2023-05-26 | Art. 20.1: agency and formalisation fees on every landlord |

Contracts signed between 2018-12-19 and 2019-03-05 fall in the RDL 21/2018 window; rules whose text
changed then are skipped for those dates, because which version applies depends on the exact day.

## Rules

| Rule id | Article | Threshold | Conditions | Confidence | Verified |
|---|---|---|---|---|---|
| `lau.deposit` | [Art. 36.1](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | Cash deposit (`fianza`) = one month's rent for a dwelling | Dwelling. Any signing date. Fires when the deposit is more than one month. | medium (the excess is usually treated as an extra guarantee; see `lau.guarantee`) | 2026-12-10 |
| `lau.guarantee` | [Art. 36.5](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | Extra guarantee (`garantía adicional`, `aval`, `depósito`) ≤ 2 months' rent. Any deposit above one month counts toward it. | Dwelling. Signed on or after 2019-03-06. Agreed term ≤ 5 years, or ≤ 7 years with a company landlord. A term of 5–7 years needs the landlord type. | high | 2026-12-10 |
| `lau.agency_fees` | [Art. 20.1](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | Property-management (`gestión inmobiliaria`, agency, `honorarios`) and contract-formalisation costs are paid by the landlord | Dwelling. Signed on or after 2023-05-26: every landlord. Signed 2019-03-06 to 2023-05-25: only a company landlord. Fires when the contract puts these costs on the tenant. | high | 2026-12-10 |
| `lau.advance_rent` | [Art. 17.2](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | The landlord may not require more than one month's rent in advance | Dwelling. Any signing date (text unchanged since 1994). Fires when the contract requires two or more months paid in advance. The deposit and guarantees are not advance rent. | high | 2026-12-10 |
| `lau.extension_waiver` | [Art. 9.1](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003), [Art. 6](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | The tenant's mandatory yearly extension up to the minimum term cannot be waived; a stipulation that does so is void | Dwelling. Any signing date. Fires on a tenant waiver of the extension, or a clause saying the contract ends at its term without extension. Not fired by the landlord's own-use clause of Art. 9.3. | high | 2026-12-10 |
| `lau.withdrawal_penalty` | [Art. 11](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | Tenant may withdraw after 6 months with 30 days' notice; the agreed penalty is at most one month's rent per remaining year, pro rata | Dwelling. Signed on or after 2013-06-06. Fires when the penalty is all remaining rent, more than one month per remaining year, or the notice required is over 30 days, or withdrawal is barred beyond 6 months. | high (penalty), medium (notice or waiting period) | 2026-12-10 |
| `lau.rent_update` | [Art. 18.1](https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003) | The yearly update may not exceed the change in the IPC | Dwelling. Signed on or after 2019-03-06. Fires (high) when the update is the IPC plus extra points, or (low) a fixed percentage that may exceed the IPC. Temporary caps of Ley 12/2023 DF 6 (2023–2024) are not checked. | high / low | 2026-12-10 |

## Facts

`src/contract/rules/facts.py` reads these from the passages with regular expressions, sentence by
sentence (a clause heading such as "Cuarta.- Fianza." is joined to the sentence after it). Numbers may
be digits or words (`dos`, `doce`, `sesenta`, `primer`). Each fact keeps
the passage it came from. A fact that is not found is `unknown`; nothing is guessed.

| Fact | Read from | Notes |
|---|---|---|
| `use` | `arrendamiento de vivienda`, `vivienda habitual`, `residencia habitual` against `uso distinto`, `local comercial`, `temporada`, `uso turístico`, `habitación` | `dwelling`, `other`, or unknown when both appear. A clause that forbids a use ("queda prohibido el uso turístico") does not count |
| `monthly_rent` | an amount in euros in a sentence about the `renta` | divided by 12 only when the words next to the amount say it is yearly ("renta anual de", "anuales") |
| `deposit_months` | the `fianza` sentence: `N mensualidades` or an amount ÷ rent | a period ("en el plazo de dos meses") is not a size |
| `guarantee_months` | `garantía adicional`, `aval`, `depósito` that is not the `fianza` or its lodging with a public body | several guarantees are added up |
| `term_months` | `duración`, `plazo`, `se celebra por` N años / meses | |
| `advance_months` | months of rent required `por adelantado` / `anticipado`, or a period that qualifies the advance payment (`por trimestres anticipados`) | "se actualizará anualmente" is not an advance payment |
| `signing_date` | `a 1 de marzo de 2024`, `a 1º de marzo del 2024`, `01/03/2024` | a date next to a signing word (`firman`, `suscriben`, `en prueba de conformidad`) first, then one in the opening or closing passages. Dates next to `escritura`, `inscripción`, `efectos`, `desde` are skipped |
| `landlord_type` | the landlord's party text, from the end of any party named before it to the landlord's label (`en adelante el ARRENDADOR`, `como arrendadora`, `LA PROPIEDAD`): company markers (`S.L.`, `S.A.`, `CIF`, `mercantil`, `sociedad limitada/anónima`, `SOCIMI`) or a person's markers (`D.`, `Doña`, `DNI`, `NIE`, `mayor de edad`) | `company`, `person` or unknown. "Sociedad de gananciales" (marital property) marks a person, not a company |
