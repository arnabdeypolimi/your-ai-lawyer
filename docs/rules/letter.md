# Draft letter: sources and rules

`/draft-letter` turns a contract review into a letter from the tenant to the landlord. This note records what the letter's fixed parts are based on. Researched on 2026-12-13.

## What the law asks of a pre-claim letter

| Point | Source (read in `legalize-es`) |
|---|---|
| Since 3 April 2025 a civil claim is admitted only after an attempt to negotiate; the negotiation and the later claim must have the same object. Direct negotiation between the parties counts. | Ley Orgánica 1/2025 (BOE-A-2025-76), art. 5.1 and 5.2 |
| The request to negotiate must define its object. It interrupts prescription from the date the attempt to deliver it is on record, at the address the sender knows. | LO 1/2025, art. 7.1 |
| With no signed joint record, the attempt is proved by any document showing that the other party received the invitation or proposal, on what date, and could read all of it. | LO 1/2025, art. 10.2 |
| The negotiation ends without agreement after 30 natural days from receipt with no meeting and no written reply. | LO 1/2025, art. 10.4.a |
| The claim must then be filed within one year of receipt. | LO 1/2025, art. 7.3 |
| Whoever wants a lawyer in a negotiation where one is not required says so in the request. | LO 1/2025, art. 6.3 |
| A debtor is in default from the moment performance is demanded, in or out of court. | Código Civil (BOE-A-1889-4763), art. 1100 |
| An out-of-court claim interrupts prescription. | Código Civil, art. 1973 |
| A defendant who was asked beforehand, in a provable and reasoned way, and then admits the claim, can be ordered to pay costs for bad faith. | Ley de Enjuiciamiento Civil (BOE-A-2000-323), art. 395.1 |

Consequences for the letter:

- It is an **invitation to negotiate with a concrete proposal**, not only a demand. The tool refuses a letter without `proposal`.
- The reply period is **at least 30 natural days** (`days` 30 to 90).
- It states the object claim by claim, so the object of a later lawsuit matches it.
- It names LO 1/2025 arts. 5, 7 and 10 and Código Civil arts. 1100 and 1973 only when those articles are in the index; otherwise those sentences are left out.

## What courts have said

Read in the local case library (`data/cases/`, added with `/caselaw`):

- **STS 2462/2022** (Tribunal Supremo, Sala de lo Civil, 22 June 2022, resolución 493/2022), FJ 3: a burofax recorded as "not delivered, notice left" produced its effects. Communications take effect when their failure is due only to the recipient's will, passivity, disinterest or negligence; the validity of an act cannot depend on the will of the person it is addressed to. A burofax proves the literal content sent.
- **STS 3502/2022** (Tribunal Supremo, Sala de lo Civil, 29 September 2022, resolución 633/2022), FJ 4: same doctrine; the burofax went to the right address, the notice was left within the recipient's reach, and he did not show that a third party kept it from him.

Both are eviction cases (the landlord's demand for rent, LEC art. 22). They are used here only for how a burofax that is not collected is treated, in the sending notes the command prints, not in the letter.

Not read in full (reported by legal commentary, so not relied on in the letter's text):

- Audiencia Provincial de Barcelona, auto 450/2025: a bare out-of-court demand for payment or performance that announces a lawsuit does not meet the negotiation requirement (Osborne Clarke, "Resoluciones judiciales sobre los medios adecuados de solución de controversias", 23 January 2026).
- Junta de Jueces de Barcelona, 8 April 2025: the record must show a clear will and activity to negotiate; a bare offer with no negotiation is not enough (El Derecho, 24 July 2025).
- Juzgados de Primera Instancia de Las Palmas de Gran Canaria, unified criteria of 3 April 2025 (read in full): a missing attempt cannot be cured afterwards, only its proof; burofax or a notary prove receipt, date and content; buro-email and trusted third-party certificates are treated alike; plain e-mail counts when the contract provides for it or the recipient answers.
- Audiencia Provincial de Ourense, auto 403/2025 of 18 December 2025: a burofax sent to the address in the contract is presumed received (Law&Trends).

## How such letters are written

Few tenant-side models are public: tenant unions hand theirs out at assemblies, consumer bodies keep them for members, and commercial templates sit behind forms. What could be read:

| Source | What it showed |
|---|---|
| Lawyer's model burofax (Abogados Para Todos, 3 July 2025; landlord side) | Recipient block; "Estimado/a Sr/a:"; one sentence tying the letter to the contract (dwelling, date); points numbered "1.-", "2.-", each citing its article; a way to answer (phone, postal address); "Sin otro particular, reciba un cordial saludo."; "Fdo.". The lawyer's advice: one burofax per person who signed the contract. |
| Model burofax for a lease breach (Economist & Jurist, 14 June 2024; landlord side) | Sender and recipient blocks, date, "Asunto:", description of the breach with the clause number, numbered required actions with a period in days, consequences, attached documents, "Atentamente,". |
| A tenant's real public complaint about a deposit (OCU, 30 September 2024) | One paragraph, no articles cited, "SOLICITO", a 14-day period, a warning of court action. This is what an unassisted tenant writes, and what the feature improves on. |
| Commercial template descriptions (Captain Legal, Wonder.legal) | Parties, reference to the contract, the amount, a period (ten days is common; there is no legal one), warning of civil action; Código Civil arts. 1100 and 1101 cited; burofax with certified content and acknowledgement of receipt. |
| Sindicat de Llogateres, guide on agency fees | Cites LAU art. 20.1; says it has model letters and burofaxes, not published. |

The letter's skeleton follows the two lawyer-written models: sender, recipient, place and date, subject, greeting, the contract, numbered facts, numbered claims (clause quoted, reason, legal basis, request), then the proposal and the invitation to negotiate that LO 1/2025 adds, closing, signature, attachments.

Sources: [Abogados Para Todos](https://www.abogadosparatodos.net/burofax-para-recuperar-la-vivienda-por-necesidad-del-arrendador/), [Economist & Jurist](https://www.economistjurist.es/?p=200739), [OCU public complaint](https://www.ocu.org/reclamar/lista-reclamaciones-publicas/devoluci-C3-B3n-de-fianza/1cb1d0f33922c1964b), [Captain Legal](https://www.captain.legal/es/inmobiliario/carta-reclamacion-devolucion-fianza-word-y-pdf/), [Wonder.legal](https://www.wonder.legal/es/modele/requerimiento-exigir-cumplimiento-contrato), [Sindicat de Llogateres](https://sindicatdellogateres.org/recurs/guia-honoraris/), [Osborne Clarke](https://www.osborneclarke.com/es/insights/resoluciones-judiciales-sobre-los-medios-adecuados-de-solucion-de-controversias), [El Derecho](https://elderecho.com/criterios-adoptados-en-juntas-de-jueces-y-lajs-sobre-el-cumplimiento-del-requisito-de-procedibilidad-establecido-en-la-ley-organica-1-2025), [Las Palmas criteria](https://confilegal.com/wp-content/uploads/2025/04/UNIFICACION-CRITERIOS-MASC-INSTANCIA-LPGC.pdf), [Law&Trends](https://www.lawandtrends.com/noticias/mediacion/la-adecuada-presuncion-de-recepcion-de-los-masc-apreciada-desde-ourense-1.html).

## Rules the tool enforces

1. Every claim is a finding or an omission of the validated review, by number (`letter --list`).
2. A `low` finding cannot be claimed.
3. The claimed finding or omission must cite a law.
4. The clause text is the finding's `quote` (or the whole passage); the legal basis is the finding's citations, named in words with the law's title from the index.
5. An article, a disposition or a judgment (ROJ) named in `ground` or `request` must be among that finding's citations, and an article must not be given to a law the finding does not cite it for; every other text field may name none.
6a. `lawyer` must be `true` or `false`.
6. `proposal` is required; `days` is 30 to 90; the language is `es` or `ca`.
7. Missing names, ids, addresses and dates are printed as `[__________]` and counted.
8. `letter.json` older than `findings.json` is refused; `extract` deletes it, and a letter this tool wrote, when the contract changes.

## What the text check catches, and what it cannot

The check on free text (rule 5) reads patterns, so it has an edge:

- Caught: `art. 36`, `Art 36`, `artículo treinta y seis`, `arts. 82 y 85`, `el art. 20.1 LAU y el 36`, `211-1`, `1.902`, `DA 3`, `DT 11ª`, `disposición transitoria cuarta`, `disposiciones adicionales primera y segunda`; a ROJ from any court in any letter case; a decision told in words after a court word (`la sentencia del Tribunal Supremo 493/2022`, `STS núm. 493/2022`); an article given to a law the finding does not cite it for, when that law is named by a known abbreviation or long name or by its number (`artículo 36 de la Constitución`, and in Catalan `l'article 36 de la Constitució`, `Llei 29/1994`). A law number after a court word (`el Tribunal Supremo ... la Ley 29/1994`) and a date (`15/03/2024`) are not taken for a decision; a day, month or percentage after an article (`y el 1 de enero`, `y el 2 por ciento`) is not taken for another article.
- Not caught: an authority described without a number ("la doctrina del Tribunal Supremo sobre las cláusulas penales"), an article attributed to a law named in a way the alias table does not know, and Catalan ordinals for dispositions (these are rejected, not accepted: write `DA 3`).
- Names and addresses are checked more loosely, so that "Carrer de l'Art 5" is an address: there only `art.` with its dot or the full word counts.

This is why the letter stays a draft for a lawyer to read.

## Limits

- Tenant to landlord only, Spanish law, Spanish or Catalan text.
- The output is Markdown plus a plain A4 PDF. To change the wording, edit `letter.json` and run the command again; editing the Markdown does not change the PDF.
- It is a draft for a lawyer to read. Whether the tenant is a consumer, whether a clause was negotiated, and what to offer are judgments the tool does not make.
