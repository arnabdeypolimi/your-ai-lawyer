"""Links to the official text of a law."""

import re

BOE_CONSOLIDATED = "https://www.boe.es/buscar/act.php?id={identifier}"
_BOE_ID = re.compile(r"^BOE-A-\d{4}-\d+$")


def law_url(identifier: str, source_url: str = "") -> str:
    """URL of a law's official text, or "" when none is known.

    BOE identifiers link to the consolidated text, which shows the law as currently in
    force. Other identifiers (regional journals) fall back to the law's `source` URL.
    Article anchors are deliberately not added: the BOE truncates and de-duplicates its
    anchor ids (Art. 41 of the LAU is `#a4-2`), so an anchor built from the article
    number can land on the wrong article.
    """
    if _BOE_ID.match(identifier or ""):
        return BOE_CONSOLIDATED.format(identifier=identifier)
    return source_url or ""
