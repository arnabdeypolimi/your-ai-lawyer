"""Links to the official text of a law."""

import re

BOE_CONSOLIDATED = "https://www.boe.es/buscar/act.php?id={identifier}"
# BOE-A-1994-26003, and regional journal ids the BOE also hosts: BOJA-b-2020-90061, DOGC-f-1993-90001...
_JOURNAL_ID = re.compile(r"^[A-Z]+-[A-Za-z]-\d{4}-\d+$")


def law_url(identifier: str, source_url: str = "") -> str:
    """URL of a law's official text, or "" when none is known.

    Every identifier in legalize-es (BOE-A and the regional journals: BOJA, BOA, DOGC,
    DOGV, BORM...) has a consolidated text on the BOE under its own id, which shows the
    law as currently in force. Other identifiers fall back to the law's `source` URL.
    Article anchors are deliberately not added: the BOE truncates and de-duplicates its
    anchor ids (Art. 41 of the LAU is `#a4-2`), so an anchor built from the article
    number can land on the wrong article.
    """
    if _JOURNAL_ID.match(identifier or ""):
        return BOE_CONSOLIDATED.format(identifier=identifier)
    return source_url or ""
