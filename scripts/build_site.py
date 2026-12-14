"""Build the GitHub Pages site in docs/ (English and Spanish).

    uv run python scripts/build_site.py

Writes docs/index.html, docs/es/index.html, docs/documentation/index.html,
docs/es/documentation/index.html, docs/sitemap.xml, docs/robots.txt and docs/llms.txt. The pages
are plain HTML with shared docs/assets/site.css and site.js; nothing is built in the browser, so
crawlers and AI systems read the full text. Edit the content here, not in the generated files.
"""

import json
import math
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs"
# Where GitHub Pages serves the site (the account's custom domain). Canonical, hreflang, sitemap and
# Open Graph URLs use it. The install command keeps the github.io address, which always redirects to
# wherever the site is served, so it survives a domain change.
SITE = "https://www.arnabdey.co/your-ai-lawyer/"
INSTALL_URL = "https://arnabdeypolimi.github.io/your-ai-lawyer/install.sh"
REPO = "https://github.com/arnabdeypolimi/your-ai-lawyer"
UPDATED = "2026-12-14"
COMPARED = "2026-12-10"  # when the competitor pages were read; not the site update date
INSTALL_CMD = f"curl -fsSL {INSTALL_URL} | bash"
CLAUDE_CMD = {
    "en": f'claude "Set up Your AI Lawyer for me: clone {REPO} into ~/your-ai-lawyer and follow its docs/getting-started.md"',
    "es": f'claude "Instala Your AI Lawyer: clona {REPO} en ~/your-ai-lawyer y sigue su docs/getting-started.es.md"',
}
UPDATED_TEXT = {"en": "14 December 2026", "es": "14 de diciembre de 2026"}
ICONS = DOCS / "assets" / "icons"  # Phosphor Icons 2.1.1 SVGs (MIT, see icons/LICENSE), inlined at build time
_ICON_TAG = re.compile(r'<i class="ph ph-([a-z-]+)"((?: [a-z-]+="[^"]*")*)></i>')


def icon_svg(name: str, attrs: str = "") -> str:
    """Inline Phosphor SVG: the duotone weight when vendored, else regular."""
    for weight in ("duotone", "regular"):
        path = ICONS / f"{name}-{weight}.svg"
        if path.exists():
            svg = path.read_text().strip()
            style = re.search(r' style="([^"]*)"', attrs)
            extra = f' style="{style.group(1)}"' if style else ""
            return svg.replace("<svg ", f'<svg class="icon-svg" aria-hidden="true" focusable="false"{extra} ', 1)
    raise FileNotFoundError(f"Phosphor icon not vendored: {name} (add it to docs/assets/icons)")


def inline_icons(html: str) -> str:
    return _ICON_TAG.sub(lambda m: icon_svg(m.group(1), m.group(2)), html)

# Laws per jurisdiction in legalize-es (counted 2026-12-10).
REGIONS = [
    ("Andalucía", 241), ("Aragón", 264), ("Asturias", 138), ("Canarias", 198), ("Cantabria", 150),
    ("Castilla y León", 196), ("Castilla-La Mancha", 160), ("Cataluña", 377), ("Comunidad de Madrid", 183),
    ("Comunitat Valenciana", 265), ("Extremadura", 183), ("Galicia", 216), ("Illes Balears", 263),
    ("La Rioja", 137), ("Navarra", 234), ("País Vasco", 212), ("Región de Murcia", 176),
]
NATIONAL = 8651
TOTAL = NATIONAL + sum(n for _, n in REGIONS)  # 12,244

# EU member states with a legalize-dev law repository (README "Available Countries").
EU_SOURCES = {
    "en": ["Austria", "Belgium", "Czechia", "Denmark", "Estonia", "Finland", "France", "Germany", "Greece",
           "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Netherlands", "Poland", "Portugal",
           "Slovakia", "Sweden"],
    "es": ["Alemania", "Austria", "Bélgica", "Chequia", "Dinamarca", "Eslovaquia", "Estonia", "Finlandia",
           "Francia", "Grecia", "Irlanda", "Italia", "Letonia", "Lituania", "Luxemburgo", "Países Bajos",
           "Polonia", "Portugal", "Suecia"],
}
OTHER_SOURCES = {
    "en": ["Andorra", "Norway", "Ukraine", "Argentina", "Chile", "Uruguay", "South Korea", "United States"],
    "es": ["Andorra", "Noruega", "Ucrania", "Argentina", "Chile", "Uruguay", "Corea del Sur", "Estados Unidos"],
}


def n(x: int, lang: str) -> str:
    return f"{x:,}".replace(",", "." if lang == "es" else ",")


EU_FLAG = ('<svg viewBox="0 0 24 24" aria-hidden="true"><rect width="24" height="24" fill="#003399"/>'
           + "".join(
               f'<circle cx="{12 + 7 * math.sin(i * math.pi / 6):.2f}" cy="{12 - 7 * math.cos(i * math.pi / 6):.2f}" r="1.1" fill="#FFCC00"/>'
               for i in range(12))
           + "</svg>")

T = {
    "en": {
        "lang": "en", "locale": "en_GB", "other": "es", "home": "./", "docs": "documentation/",
        "title": "Your AI Lawyer · European law, cited to the article",
        "description": ("Open source legal assistant for European law that runs in Claude Code. Spain is fully "
                        "indexed: 12,244 national and regional laws. Ask questions, review leases and run legal "
                        "calculations, with every answer cited to the article."),
        "nav": [("Features", "#features"), ("Privacy", "#privacy"), ("Coverage", "#coverage"), ("Compare", "#compare"),
                ("FAQ", "#faq"), ("Docs", "documentation/")],
        "skip": "Skip to content", "menu_open": "Open menu", "menu_close": "Close menu",
        "made_eu": "Made in the EU",
        "eyebrow": "Open source · MIT · Private by design",
        "h1": "European law,<br>cited to the article",
        "sub": ("Ask a legal question, review a lease or work out a deadline from inside Claude Code. Every answer "
                "points to the article it comes from, and every citation is checked against the law before you "
                "see it. Spain comes first, with every national and regional law."),
        "cta": "Get started on GitHub",
        "proof": [("ph-books", f"{n(TOTAL, 'en')} Spanish laws indexed"),
                  ("ph-map-trifold", "National law and all 17 regions"),
                  ("ph-lock-key", "No account, no tracking, index on your computer")],
        "definition": ("<strong>Your AI Lawyer</strong> is a free, open source legal research and contract review "
                       "assistant for European law. It indexes each country's official consolidated legislation "
                       "article by article, answers questions with citations to the exact article, checks contracts "
                       "against the law, and runs legal calculations. It runs inside Claude Code; the laws and the "
                       "search index stay on your computer. Spain is the first country, with all "
                       f"{n(TOTAL, 'en')} national and regional laws published in the BOE and the regional journals."),
        "tagline": ("An answer you cannot check is not worth having. Every claim here comes with the article, "
                    "the law's status and a link to the official text."),
        "features_label": "What it does",
        "features_h": "Research, review and the sums around them",
        "features_p": "Eight commands in Claude Code, all working from the official legislation and the judgments that apply it.",
        "features": [
            ("wide", "ph-quotes", "Answers cited to the article",
             "<code>/qa</code> searches every article of every law, reads the ones that match and answers with "
             "<span class=\"cite\">[BOE, Art. N]</span> citations, the law's in force status and the date its text "
             "was last updated. A repealed law is flagged next to every claim that relies on it."),
            ("", "ph-file-magnifying-glass", "Contract review on the PDF",
             "Clauses that conflict with the law come back highlighted red, orange or yellow by confidence, each "
             "with the explanation and the article."),
            ("", "ph-scales", "Fixed lease checks",
             "Seven rules test a Spanish residential lease against the LAU, using the version of the law in force "
             "on the day it was signed."),
            ("wide", "ph-handshake", "A draft letter to the landlord",
             "<code>/draft-letter</code> turns a review into the letter a lawyer would send first: each clause "
             "quoted, the article it conflicts with, what is asked, and a proposal to negotiate, as text and PDF. "
             "It can only claim what the review found and cited."),
            ("wide", "ph-gavel", "Case law, looked up when you ask",
             "<code>/caselaw</code> searches CENDOJ, the Spanish judiciary's database, adds up to three judgments "
             "to a library on your computer and answers citing the legal ground "
             "<span class=\"cite\">[STS 2462/2022, FJ 3]</span>, checked before you see it. "
             "<code>/qa --arguments</code> sets out the arguments for and against."),
            ("", "ph-calculator", "Legal calculators",
             "Deposit interest, rent updates with the 2022 to 2024 caps, legal interest, dismissal pay and "
             "deadlines. Each shows its formula and articles."),
            ("", "ph-chat-circle-text", "Plain language mode",
             "For tenants and clients: what it means, what to do next and when to see a lawyer, with the sources "
             "at the end."),
            ("wide", "ph-hard-drives", "Your index stays on your machine",
             "The laws, the embeddings and the search index live locally. The reasoning runs through your own "
             "Claude Code session, so there is no separate API key and no extra service holding your contracts. "
             "Answers come in English, Spanish, Catalan, French, Italian, German or Portuguese."),
        ],
        "cov_label": "Coverage",
        "cov_h": "Which laws it covers",
        "cov_p": ("Laws come from <a href=\"https://github.com/legalize-dev\">legalize-dev</a>, which publishes each "
                  "country's official consolidated legislation as versioned text. A country is supported once its "
                  "laws are indexed and tested here."),
        "spain_h": "Spain", "spain_status": "Indexed and tested",
        "spain_p": (f"{n(TOTAL, 'en')} laws: {n(NATIONAL, 'en')} national laws from the BOE (Boletín Oficial del "
                    "Estado) and the laws of all 17 autonomous communities. Lease checks and calculators are built "
                    "for Spanish law."),
        "national": "National (BOE)",
        "eu_h": "Other EU countries", "eu_status": "Source available",
        "eu_p": ("Official legislation for these member states is published by legalize-dev and can be added with "
                 "one command. They have not been indexed or tested with this tool yet, so treat results as "
                 "experimental."),
        "beyond": "Also available outside the EU:",
        "cov_note": ("EU regulations and directives (EUR-Lex) are not indexed yet. Where a directive is transposed, "
                     "the national law that transposes it is covered."),
        "rules_label": "Lease checks", "rules_h": "Seven rules that do not guess",
        "rules_p": ("Before Claude reads a Spanish residential lease, fixed rules read the rent, deposit, term, "
                    "signing date and landlord type, and test them against the Ley de Arrendamientos Urbanos."),
        "rules_checks": ["The wording of the law in force on the signing date, from the BOE reform history.",
                         "A fact it cannot read becomes “could not check” in the report, never an assumption.",
                         "Scored on 32 test leases, 12 of them written blind from the spec."],
        "rules": [("Deposit above one month's rent", "Art. 36.1"), ("Extra guarantees above two months", "Art. 36.5"),
                  ("Agency fees charged to the tenant", "Art. 20.1"),
                  ("More than one month's rent in advance", "Art. 17.2"),
                  ("Waiver of the mandatory extension", "Arts. 6, 9.1"),
                  ("Early termination penalty above the limit", "Art. 11"), ("Rent update above the IPC", "Art. 18.1")],
        "how_label": "How it works", "how_h": "From clone to first answer in three steps",
        "steps": [("Get the code and the laws", "Each country's laws come as a git submodule. Spain is under 1 GB of consolidated text.",
                   "git clone …/your-ai-lawyer\nuv sync\ngit submodule update --init"),
                  ("Build or download the index", "Build it once on your laptop in about five hours, or download a prebuilt one.",
                   "uv run python -m src.indexer.fetch"),
                  ("Ask inside Claude Code", "Pick your language and who the answers are for, then ask.",
                   "/setup en client\n/qa Can my landlord keep the deposit?")],
        "stats": [(n(TOTAL, "en"), "Spanish laws from the BOE and the regional journals"),
                  ("336,659", "articles indexed one by one, plus 86,074 dispositions"),
                  ("17 + 1", "autonomous communities plus national law"),
                  ("7", "languages for answers and compiled notes")],
        "stats_source": "Counts from the legalize-es corpus and the parser, December 2026.",
        "limits_label": "Use it well", "limits_h": "What it is for, and what it is not",
        "limits_p": ("The Spanish bar council asks lawyers to treat AI as an aid under human review and to check every "
                     "output against reliable legal sources. This tool is built for that."),
        "good_h": "Good for", "good": ["Finding the laws and articles on a question, with links to check them",
                                       "A first pass over a lease to see which clauses need a closer look",
                                       "The routine sums: deposit interest, rent updates, dismissal pay, deadlines"],
        "not_h": "Not for", "not": ["Advice on your particular case, or filing anything without a lawyer's review",
                                    "A case law database: judgments are looked up on CENDOJ one question at a time, at most three each",
                                    "Laws outside the index. A contract with no highlights is not a sound contract"],
        "faq_label": "FAQ", "faq_h": "Questions people ask first",
        "faq": [
            ("What is Your AI Lawyer?",
             "A free, open source legal assistant for European law that runs inside Claude Code. It answers legal "
             "questions with citations to the exact article, reviews contracts against the law and runs legal "
             "calculations. Spain is fully indexed; other EU countries can be added from their official legislation."),
            ("How does it compare to Lexroom, Harvey, Vincent AI, Maite.ai or GenIA-L?",
             "Those are commercial cloud platforms sold per user, with large case law databases and general drafting. "
             "Your AI Lawyer is free and open source, indexes legislation, looks up case law on CENDOJ only when you ask, "
             "drafts one kind of document (a tenant's letter to the landlord), keeps the index and judgments on your computer and "
             "checks every citation before showing it. The comparison table on this page lists what each vendor states publicly."),
            ("Is it free?",
             "The code is open source under the MIT license. It runs inside Claude Code, so you need a Claude Code "
             "account, and the model work counts against that account's plan. There is no separate API key or subscription."),
            ("Which countries and laws does it cover?",
             f"Spain is indexed and tested: {n(TOTAL, 'en')} laws, national law from the BOE plus all 17 autonomous "
             "communities. Austria, Belgium, France, Germany, Italy, Portugal and 13 more EU member states are "
             "available as official sources and can be added with one command, but have not been tested yet. EU "
             "regulations from EUR-Lex are not indexed."),
            ("Where does my contract go?",
             "The laws, embeddings and search index stay on your machine. The text of a contract you review, and the "
             "questions you ask, are read by Claude through your Claude Code session, under that account's data terms. "
             "The tool itself has no server, account, telemetry or analytics. Keep contracts outside the repository folder so they never end up in a commit."),
            ("How do I know an answer is right?",
             "Open the cited article with its official link and read it, and check the law's status and last updated "
             "date. Citations in a contract review are checked against the index before the PDF is written, so an "
             "invented reference stops the run; that proves the article exists, not that it supports the point."),
            ("Does it use case law?",
             "Yes, on demand. /caselaw runs one search on CENDOJ, the Spanish judiciary's public database, adds up to "
             "three judgments you choose to a library on your computer, and answers citing the judgment and its legal "
             "ground, such as [STS 2462/2022, FJ 3], only after checking that ground exists. It never downloads in bulk "
             "and stops if CENDOJ refuses a request. Judgments stay local and are never published with the index."),
            ("Can it write a letter to my landlord?",
             "It drafts one from a lease review: /draft-letter quotes each disputed clause with the article it breaches, "
             "what you ask for and a proposal to negotiate, in Spanish or Catalan, as text and PDF. Since April 2025 a "
             "civil claim needs that attempt to negotiate first (Ley Orgánica 1/2025). It is a draft for a lawyer to read."),
            ("Can a tenant use it without a lawyer?",
             "Yes. With /setup en client, answers are written in plain language with a when to see a lawyer section. "
             "It is general information about the law, not advice on a particular case."),
            ("What does the lease review catch?",
             "Seven fixed checks against the Spanish LAU (deposit, extra guarantees, agency fees, advance rent, "
             "extension waiver, early termination penalty, rent update), then a clause by clause review by Claude "
             "against the indexed laws. Scanned PDFs without a text layer are not supported."),
            ("Do I need to know how to code?",
             "You need to run a few commands in a terminal to install it. After that, everything is a slash command "
             "typed into Claude Code. The documentation walks through each step."),
        ],
        "final_h": "Check the law against the source, not a summary",
        "final_p": "Free and open source. Set it up in an afternoon with the step by step guide.",
        "updated": "Last updated", "footer_docs": "Documentation", "footer_license": "MIT license",
        "footer_issue": "Report an issue", "footer_source": "Law sources: legalize-dev",
        "disclaimer": ("Not legal advice. Your AI Lawyer is an automated research and review aid working from the laws "
                       "in its index; check every answer against the official text and consult a lawyer before acting "
                       "on it. This site sets no cookies and uses no analytics."),
        "term_title": "Example sessions", "term_tabs": "Commands",
        "pv_label": "Privacy and open source",
        "pv_h": "Private by design.<br>Open source, all of it.",
        "pv_p": ("There is no Your AI Lawyer server, account or database. The tool runs on your computer, and the only "
                 "text that leaves it is what Claude reads to answer you, through your own Claude Code session, and "
                 "the search words of a case law lookup you ask for."),
        "pv_flow": [("laptop", "Your computer", "Laws, search index, contracts and the annotated PDFs"),
                    ("sparkle", "Your Claude Code", "Your own session, under your account"),
                    ("cloud-arrow-up", "Anthropic", "Only the text Claude reads for the answer")],
        "pv_flow_note": ("Second route, only when you look up case law: your computer sends the search words, and asks for "
                         "the judgment you pick, to CENDOJ (poderjudicial.es). Your contract never goes there."),
        "pv_stay_h": "Stays on your computer",
        "pv_stay": [("hard-drives", "The laws, the embeddings and the search index. Searching runs offline."),
                    ("file-lock", "Your contracts and the annotated copies. They are never uploaded to us; there is no “us” to upload to."),
                    ("eye-slash", "No telemetry, analytics or tracking. Even the vector store's own usage telemetry is switched off in code."),
                    ("key", "No sign up, no account, no extra API key.")],
        "pv_leave_h": "Leaves it, and where it goes",
        "pv_leave": [("sparkle", "Your question, the law passages it retrieves and the contract text you ask it to review go to Anthropic through your Claude Code session, under that account's data terms."),
                     ("globe-hemisphere-west", "Only when you look up case law: your search words and filters, and the judgment you ask for, go to CENDOJ (poderjudicial.es). Never your contract."),
                     ("download-simple", "One time downloads: the laws from legalize-dev, the embedding model on first use, and the prebuilt index if you fetch it."),
                     ("warning-circle", "For confidential client files, use a Claude plan whose data terms fit your professional duties, and keep contracts outside the repository folder.")],
        "os_h": "MIT license. Read every line, change every rule.",
        "os": [("code", "The whole pipeline is readable: the parser, the lease rules, the calculators and the exact instructions Claude follows."),
               ("seal-check", "Every threshold, rate and date cites its BOE source. Disagree with one? Open an issue."),
               ("git-fork", "Fork it, run it inside your firm, add your own rules or a new country."),
               ("users-three", "Built on open legal data from legalize-dev, which publishes the official texts as versioned files.")],
        "os_cta": "Read the source on GitHub",
        "cmp_label": "Compare", "cmp_h": "How it compares",
        "cmp_p": ("Commercial legal AI platforms add large case law databases, general drafting and team workspaces, "
                  "run in the cloud and are sold per user. Your AI Lawyer indexes legislation and looks up case law "
                  "when you ask, for free, with the index and judgments on your computer and every citation checked before you see it."),
        "cmp_us_h": "Choose Your AI Lawyer if", "cmp_us": [
            "You want answers and lease reviews cited to the exact article of Spanish law, at no licence cost",
            "You want the laws and the search index on your own computer",
            "You are comfortable typing commands into Claude Code, or want to read and change the code"],
        "cmp_them_h": "Choose a commercial platform if", "cmp_them": [
            "You need a full case law database, doctrine or drafting beyond a tenant's letter",
            "You want a web app, team workspaces, integrations and vendor support",
            "Your firm needs a contract, certifications and a service level"],
        "cmp_foot": ("Competitor details come only from each vendor's public pages, accessed 10 December 2026; “Not stated” "
                     "means we found no public statement, not that the feature is missing. Product names are trademarks of "
                     "their owners; no affiliation or endorsement. Spotted something out of date?"),
        "cmp_fix": "Tell us", "cmp_sources": "Sources",
        "install_label": "Install", "install_tabs": [("Terminal", "terminal-window"), ("With Claude Code", "sparkle")],
        "install_note": ["Checks for git, uv and Claude Code, then installs into ~/your-ai-lawyer.",
                         "Your own Claude Code reads the guide and runs each step, asking before it does."],
        "copy": "Copy", "copied": "Copied",
        "read_script": "Read the script first",
    },
    "es": {
        "lang": "es", "locale": "es_ES", "other": "en", "home": "./", "docs": "documentation/",
        "title": "Your AI Lawyer · Derecho europeo, citado al artículo",
        "description": ("Asistente jurídico de código abierto para el derecho europeo que funciona en Claude Code. "
                        "España está indexada al completo: 12.244 leyes estatales y autonómicas. Pregunta, revisa "
                        "contratos de alquiler y haz cálculos legales, con cada respuesta citada al artículo."),
        "nav": [("Funciones", "#features"), ("Privacidad", "#privacy"), ("Cobertura", "#coverage"), ("Comparativa", "#compare"),
                ("Preguntas", "#faq"), ("Documentación", "documentation/")],
        "skip": "Ir al contenido", "menu_open": "Abrir menú", "menu_close": "Cerrar menú",
        "made_eu": "Hecho en la UE",
        "eyebrow": "Código abierto · MIT · Privado por diseño",
        "h1": "Derecho europeo,<br>citado al artículo",
        "sub": ("Haz una consulta jurídica, revisa un contrato de alquiler o calcula un plazo desde Claude Code. Cada "
                "respuesta remite al artículo del que procede, y cada cita se comprueba contra la ley antes de que la "
                "veas. Empezamos por España, con todas sus leyes estatales y autonómicas."),
        "cta": "Empieza en GitHub",
        "proof": [("ph-books", f"{n(TOTAL, 'es')} leyes españolas indexadas"),
                  ("ph-map-trifold", "Derecho estatal y las 17 comunidades"),
                  ("ph-lock-key", "Sin cuenta ni rastreo, índice en tu ordenador")],
        "definition": ("<strong>Your AI Lawyer</strong> es un asistente gratuito y de código abierto para la "
                       "investigación jurídica y la revisión de contratos en derecho europeo. Indexa artículo por "
                       "artículo la legislación consolidada oficial de cada país, responde con citas al artículo "
                       "exacto, revisa contratos contra la ley y hace cálculos legales. Funciona dentro de Claude "
                       "Code; las leyes y el índice de búsqueda se quedan en tu ordenador. España es el primer país, "
                       f"con las {n(TOTAL, 'es')} leyes estatales y autonómicas publicadas en el BOE y los diarios "
                       "oficiales autonómicos."),
        "tagline": ("Una respuesta que no puedes comprobar no sirve de nada. Aquí cada afirmación lleva el artículo, "
                    "el estado de la ley y un enlace al texto oficial."),
        "features_label": "Qué hace",
        "features_h": "Investigación, revisión y los cálculos que las acompañan",
        "features_p": "Ocho comandos en Claude Code, todos sobre la legislación oficial y las sentencias que la aplican.",
        "features": [
            ("wide", "ph-quotes", "Respuestas citadas al artículo",
             "<code>/qa</code> busca en cada artículo de cada ley, lee los que encajan y responde con citas "
             "<span class=\"cite\">[BOE, art. N]</span>, el estado de vigencia de la ley y la fecha de su última "
             "actualización. Una ley derogada se señala junto a cada afirmación que dependa de ella."),
            ("", "ph-file-magnifying-glass", "Revisión del contrato en el PDF",
             "Las cláusulas que chocan con la ley vuelven resaltadas en rojo, naranja o amarillo según la confianza, "
             "cada una con su explicación y su artículo."),
            ("", "ph-scales", "Reglas fijas para el alquiler",
             "Siete reglas comprueban un arrendamiento de vivienda contra la LAU, con la redacción de la ley vigente "
             "el día de la firma."),
            ("wide", "ph-handshake", "Un borrador de carta al arrendador",
             "<code>/draft-letter</code> convierte una revisión en la carta que un abogado enviaría primero: cada "
             "cláusula citada, el artículo con el que choca, lo que se pide y una propuesta para negociar, en texto "
             "y en PDF. Solo puede reclamar lo que la revisión encontró y citó."),
            ("wide", "ph-gavel", "Jurisprudencia, cuando la pides",
             "<code>/caselaw</code> busca en el CENDOJ, la base de datos del Poder Judicial, añade hasta tres "
             "sentencias a una biblioteca en tu ordenador y responde citando el fundamento jurídico "
             "<span class=\"cite\">[STS 2462/2022, FJ 3]</span>, comprobado antes de que lo veas. "
             "<code>/qa --arguments</code> expone los argumentos a favor y en contra."),
            ("", "ph-calculator", "Calculadoras legales",
             "Intereses de la fianza, actualización de renta con los topes de 2022 a 2024, interés legal, "
             "indemnización por despido y plazos. Cada una muestra su fórmula y sus artículos."),
            ("", "ph-chat-circle-text", "Modo lenguaje llano",
             "Para inquilinos y clientes: qué significa, qué hacer y cuándo acudir a un abogado, con las fuentes "
             "al final."),
            ("wide", "ph-hard-drives", "Tu índice se queda en tu ordenador",
             "Las leyes, los embeddings y el índice de búsqueda viven en local. El razonamiento pasa por tu propia "
             "sesión de Claude Code: sin clave de API aparte y sin otro servicio que guarde tus contratos. Responde "
             "en español, inglés, catalán, francés, italiano, alemán o portugués."),
        ],
        "cov_label": "Cobertura",
        "cov_h": "Qué leyes cubre",
        "cov_p": ("Las leyes proceden de <a href=\"https://github.com/legalize-dev\">legalize-dev</a>, que publica la "
                  "legislación consolidada oficial de cada país como texto versionado. Un país está soportado cuando "
                  "sus leyes se han indexado y probado aquí."),
        "spain_h": "España", "spain_status": "Indexada y probada",
        "spain_p": (f"{n(TOTAL, 'es')} leyes: {n(NATIONAL, 'es')} leyes estatales del BOE y las leyes de las 17 "
                    "comunidades autónomas. Las reglas de alquiler y las calculadoras están pensadas para el derecho "
                    "español."),
        "national": "Estatal (BOE)",
        "eu_h": "Otros países de la UE", "eu_status": "Fuente disponible",
        "eu_p": ("legalize-dev publica la legislación oficial de estos Estados miembros y se puede añadir con un "
                 "comando. Todavía no se han indexado ni probado con esta herramienta, así que sus resultados son "
                 "experimentales."),
        "beyond": "También disponibles fuera de la UE:",
        "cov_note": ("Los reglamentos y directivas de la UE (EUR-Lex) aún no están indexados. Cuando una directiva "
                     "se transpone, la ley nacional que la transpone sí está cubierta."),
        "rules_label": "Alquiler", "rules_h": "Siete reglas que no suponen",
        "rules_p": ("Antes de que Claude lea un contrato de arrendamiento de vivienda, unas reglas fijas leen la renta, "
                    "la fianza, la duración, la fecha de firma y el tipo de arrendador, y los comprueban con la Ley de "
                    "Arrendamientos Urbanos."),
        "rules_checks": ["La redacción de la ley vigente en la fecha de firma, según el historial de reformas del BOE.",
                         "Un dato que no puede leer aparece como «no comprobado» en el informe, nunca como una suposición.",
                         "Evaluadas con 32 contratos de prueba, 12 de ellos escritos a ciegas a partir de la especificación."],
        "rules": [("Fianza superior a una mensualidad", "Art. 36.1"),
                  ("Garantías adicionales de más de dos mensualidades", "Art. 36.5"),
                  ("Gastos de gestión a cargo del inquilino", "Art. 20.1"),
                  ("Pago anticipado de más de una mensualidad", "Art. 17.2"),
                  ("Renuncia a la prórroga obligatoria", "Arts. 6, 9.1"),
                  ("Penalización por desistimiento sobre el límite", "Art. 11"),
                  ("Actualización de renta por encima del IPC", "Art. 18.1")],
        "how_label": "Cómo funciona", "how_h": "Del clon a la primera respuesta en tres pasos",
        "steps": [("Descarga el código y las leyes", "Las leyes de cada país llegan como submódulo de git. España ocupa menos de 1 GB de texto consolidado.",
                   "git clone …/your-ai-lawyer\nuv sync\ngit submodule update --init"),
                  ("Construye o descarga el índice", "Constrúyelo una vez en tu portátil en unas cinco horas, o descarga uno ya hecho.",
                   "uv run python -m src.indexer.fetch"),
                  ("Pregunta en Claude Code", "Elige el idioma y a quién van dirigidas las respuestas, y pregunta.",
                   "/setup es client\n/qa ¿Puede el casero quedarse la fianza?")],
        "stats": [(n(TOTAL, "es"), "leyes españolas del BOE y los diarios autonómicos"),
                  ("336.659", "artículos indexados uno a uno, más 86.074 disposiciones"),
                  ("17 + 1", "comunidades autónomas más el derecho estatal"),
                  ("7", "idiomas para respuestas y notas compiladas")],
        "stats_source": "Cifras del corpus legalize-es y del analizador, diciembre de 2026.",
        "limits_label": "Úsalo bien", "limits_h": "Para qué sirve y para qué no",
        "limits_p": ("La Abogacía Española pide tratar la IA como una función auxiliar bajo supervisión humana y "
                     "contrastar cada resultado con fuentes jurídicas fiables. Esta herramienta está hecha para eso."),
        "good_h": "Sirve para", "good": ["Encontrar las leyes y artículos sobre una cuestión, con enlaces para comprobarlos",
                                         "Una primera revisión de un alquiler para saber qué cláusulas mirar",
                                         "Los cálculos habituales: intereses de la fianza, renta, despido, plazos"],
        "not_h": "No sirve para", "not": ["Asesorar sobre tu caso concreto o presentar nada sin revisión de un abogado",
                                          "Una base de datos de jurisprudencia: las sentencias se buscan en el CENDOJ pregunta a pregunta, tres como máximo",
                                          "Leyes fuera del índice. Un contrato sin resaltados no es un contrato correcto"],
        "faq_label": "Preguntas", "faq_h": "Lo que se pregunta primero",
        "faq": [
            ("¿Qué es Your AI Lawyer?",
             "Un asistente jurídico gratuito y de código abierto para el derecho europeo que funciona dentro de Claude "
             "Code. Responde consultas jurídicas con citas al artículo exacto, revisa contratos contra la ley y hace "
             "cálculos legales. España está indexada al completo; otros países de la UE se pueden añadir desde su "
             "legislación oficial."),
            ("¿En qué se diferencia de Lexroom, Harvey, Vincent AI, Maite.ai o GenIA-L?",
             "Son plataformas comerciales en la nube que se venden por usuario, con grandes bases de jurisprudencia y "
             "redacción general. Your AI Lawyer es gratuito y de código abierto, indexa la legislación, busca jurisprudencia "
             "en el CENDOJ solo cuando se la pides, redacta un tipo de documento (la carta del inquilino al arrendador), "
             "guarda el índice y las sentencias en tu ordenador y comprueba cada cita antes de mostrarla. La tabla comparativa de esta página "
             "recoge lo que cada proveedor declara públicamente."),
            ("¿Es gratis?",
             "El código es abierto, con licencia MIT. Funciona dentro de Claude Code, así que necesitas una cuenta de "
             "Claude Code y el trabajo del modelo cuenta contra su plan. No hay clave de API ni suscripción aparte."),
            ("¿Qué países y leyes cubre?",
             f"España está indexada y probada: {n(TOTAL, 'es')} leyes, el derecho estatal del BOE y las 17 comunidades "
             "autónomas. Alemania, Austria, Bélgica, Francia, Italia, Portugal y otros 13 Estados miembros están "
             "disponibles como fuentes oficiales y se pueden añadir con un comando, pero aún no se han probado. Los "
             "reglamentos de la UE (EUR-Lex) no están indexados."),
            ("¿Adónde va mi contrato?",
             "Las leyes, los embeddings y el índice se quedan en tu ordenador. El texto de un contrato que revises y "
             "tus preguntas los lee Claude a través de tu sesión de Claude Code, con las condiciones de datos de esa "
             "cuenta. La herramienta no tiene servidor, cuenta, telemetría ni analítica. Guarda los contratos fuera de la carpeta del repositorio para que no acaben en un commit."),
            ("¿Cómo sé si una respuesta es correcta?",
             "Abre el artículo citado con su enlace oficial y léelo, y revisa el estado y la fecha de actualización de "
             "la ley. En la revisión de contratos las citas se comprueban contra el índice antes de escribir el PDF, "
             "así que una referencia inventada detiene la ejecución; eso prueba que el artículo existe, no que respalde "
             "lo que se dice."),
            ("¿Usa jurisprudencia?",
             "Sí, cuando la pides. /caselaw hace una búsqueda en el CENDOJ, la base de datos pública del Poder Judicial, "
             "añade hasta tres sentencias que eliges a una biblioteca en tu ordenador y responde citando la sentencia y "
             "su fundamento jurídico, como [STS 2462/2022, FJ 3], solo después de comprobar que ese fundamento existe. "
             "Nunca descarga en masa y se detiene si el CENDOJ rechaza una petición. Las sentencias se quedan en local y "
             "nunca se publican con el índice."),
            ("¿Puede escribir una carta a mi casero?",
             "Redacta una a partir de la revisión del contrato: /draft-letter cita cada cláusula discutida con el "
             "artículo que vulnera, lo que pides y una propuesta para negociar, en castellano o catalán, en texto y PDF. "
             "Desde abril de 2025 una demanda civil exige antes ese intento de negociación (Ley Orgánica 1/2025). Es un "
             "borrador para que lo lea un abogado."),
            ("¿Puede usarlo un inquilino sin abogado?",
             "Sí. Con /setup es client las respuestas se escriben en lenguaje llano, con un apartado sobre cuándo acudir "
             "a un abogado. Es información general sobre la ley, no asesoramiento sobre un caso concreto."),
            ("¿Qué detecta la revisión de un alquiler?",
             "Siete reglas fijas de la LAU (fianza, garantías adicionales, gastos de gestión, renta anticipada, renuncia "
             "a la prórroga, penalización por desistimiento y actualización de renta) y después una revisión cláusula a "
             "cláusula de Claude contra las leyes indexadas. No admite PDF escaneados sin capa de texto."),
            ("¿Necesito saber programar?",
             "Tienes que ejecutar unos pocos comandos en una terminal para instalarlo. Después todo son comandos con "
             "barra que escribes en Claude Code. La documentación explica cada paso."),
        ],
        "final_h": "Comprueba la ley en la fuente, no en un resumen",
        "final_p": "Gratis y de código abierto. Ponlo en marcha en una tarde con la guía paso a paso.",
        "updated": "Última actualización", "footer_docs": "Documentación", "footer_license": "Licencia MIT",
        "footer_issue": "Informar de un problema", "footer_source": "Fuentes legales: legalize-dev",
        "disclaimer": ("No es asesoramiento jurídico. Your AI Lawyer es una ayuda automatizada de investigación y "
                       "revisión que trabaja con las leyes de su índice; comprueba cada respuesta en el texto oficial y "
                       "consulta a un abogado antes de actuar. Este sitio no usa cookies ni analítica."),
        "term_title": "Sesiones de ejemplo", "term_tabs": "Comandos",
        "pv_label": "Privacidad y código abierto",
        "pv_h": "Privado por diseño.<br>Código abierto, todo.",
        "pv_p": ("No hay servidor, cuenta ni base de datos de Your AI Lawyer. La herramienta funciona en tu ordenador, y "
                 "el único texto que sale de él es el que Claude lee para responderte, a través de tu propia sesión de "
                 "Claude Code, y las palabras de búsqueda de una consulta de jurisprudencia que pidas."),
        "pv_flow": [("laptop", "Tu ordenador", "Leyes, índice de búsqueda, contratos y los PDF anotados"),
                    ("sparkle", "Tu Claude Code", "Tu propia sesión, con tu cuenta"),
                    ("cloud-arrow-up", "Anthropic", "Solo el texto que Claude lee para responder")],
        "pv_flow_note": ("Segunda ruta, solo cuando buscas jurisprudencia: tu ordenador envía las palabras de búsqueda, y "
                         "pide la sentencia que eliges, al CENDOJ (poderjudicial.es). Tu contrato nunca va allí."),
        "pv_stay_h": "Se queda en tu ordenador",
        "pv_stay": [("hard-drives", "Las leyes, los embeddings y el índice de búsqueda. La búsqueda funciona sin conexión."),
                    ("file-lock", "Tus contratos y las copias anotadas. Nunca se nos suben; no hay un «nosotros» al que subirlos."),
                    ("eye-slash", "Sin telemetría, analítica ni rastreo. Incluso la telemetría de uso del almacén vectorial está desactivada en el código."),
                    ("key", "Sin registro, sin cuenta y sin clave de API adicional.")],
        "pv_leave_h": "Sale de él, y adónde va",
        "pv_leave": [("sparkle", "Tu pregunta, los pasajes legales recuperados y el texto del contrato que pidas revisar van a Anthropic a través de tu sesión de Claude Code, con las condiciones de datos de esa cuenta."),
                     ("globe-hemisphere-west", "Solo cuando buscas jurisprudencia: tus palabras de búsqueda y filtros, y la sentencia que pides, van al CENDOJ (poderjudicial.es). Nunca tu contrato."),
                     ("download-simple", "Descargas únicas: las leyes desde legalize-dev, el modelo de embeddings la primera vez y el índice ya hecho si lo descargas."),
                     ("warning-circle", "Para expedientes confidenciales, usa un plan de Claude cuyas condiciones de datos encajen con tu deber profesional, y guarda los contratos fuera de la carpeta del repositorio.")],
        "os_h": "Licencia MIT. Lee cada línea, cambia cada regla.",
        "os": [("code", "Todo el proceso es legible: el analizador, las reglas de alquiler, las calculadoras y las instrucciones exactas que sigue Claude."),
               ("seal-check", "Cada umbral, tipo y fecha cita su fuente en el BOE. ¿No estás de acuerdo con alguno? Abre una incidencia."),
               ("git-fork", "Haz un fork, ejecútalo dentro de tu despacho, añade tus propias reglas o un país nuevo."),
               ("users-three", "Construido sobre datos jurídicos abiertos de legalize-dev, que publica los textos oficiales como archivos versionados.")],
        "os_cta": "Lee el código en GitHub",
        "cmp_label": "Comparativa", "cmp_h": "Cómo se compara",
        "cmp_p": ("Las plataformas comerciales de IA jurídica añaden grandes bases de jurisprudencia, redacción general "
                  "y espacios de equipo, funcionan en la nube y se venden por usuario. Your AI Lawyer indexa la "
                  "legislación y busca jurisprudencia cuando la pides, gratis, con el índice y las sentencias en tu ordenador y cada cita "
                  "comprobada antes de que la veas."),
        "cmp_us_h": "Elige Your AI Lawyer si", "cmp_us": [
            "Quieres respuestas y revisiones de alquiler citadas al artículo exacto de la ley española, sin coste de licencia",
            "Quieres las leyes y el índice de búsqueda en tu propio ordenador",
            "Te manejas escribiendo comandos en Claude Code, o quieres leer y cambiar el código"],
        "cmp_them_h": "Elige una plataforma comercial si", "cmp_them": [
            "Necesitas una base completa de jurisprudencia, doctrina o redactar más que la carta de un inquilino",
            "Quieres una aplicación web, espacios de equipo, integraciones y soporte del proveedor",
            "Tu despacho necesita un contrato, certificaciones y un nivel de servicio"],
        "cmp_foot": ("Los datos de los competidores proceden solo de sus páginas públicas, consultadas el 10 de diciembre de "
                     "2026; «No indicado» significa que no encontramos una declaración pública, no que falte la función. "
                     "Los nombres de producto son marcas de sus titulares; sin afiliación ni respaldo. ¿Algo desactualizado?"),
        "cmp_fix": "Avísanos", "cmp_sources": "Fuentes",
        "install_label": "Instalar", "install_tabs": [("Terminal", "terminal-window"), ("Con Claude Code", "sparkle")],
        "install_note": ["Comprueba git, uv y Claude Code, y lo instala en ~/your-ai-lawyer.",
                         "Tu propio Claude Code lee la guía y ejecuta cada paso, pidiendo permiso antes."],
        "copy": "Copiar", "copied": "Copiado",
        "read_script": "Lee el script antes",
    },
}

TERMINAL = {
    "en": {
        "qa": """<span class="prompt">›</span> /qa How much deposit can a landlord ask for when renting a flat in Spain?

<span class="dim">Searching 336,659 articles · reading Ley 29/1994, Art. 36</span>

For a lease of a dwelling the cash deposit (fianza) is <b>one month's rent</b>,
and it is mandatory <span class="cite">[BOE-A-1994-26003, Art. 36]</span>.

On top of it the landlord may ask for an extra guarantee, such as a bank
guarantee or a second deposit. For leases of up to five years, or seven
with a company landlord, it may not exceed <b>two months' rent</b>
<span class="cite">[BOE-A-1994-26003, Art. 36]</span>.

If the deposit is not returned within a month of handing back the keys,
it earns the legal interest rate <span class="cite">[BOE-A-1994-26003, Art. 36]</span>.

<span class="dim">Sources</span>
<span class="dim">· Ley 29/1994, de Arrendamientos Urbanos · in force · updated 2023-05-25</span>
<span class="dim">  https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003</span>""",
        "review_tail": """<span class="dim">Then Claude reviews every clause against the indexed laws,</span>
<span class="dim">checks each citation, and writes the highlighted copy:</span>""",
        "calc_q": "/calc 20 working days from a court notice served on 25 July 2025",
        "letter": """<span class="prompt">›</span> /draft-letter ~/Downloads/contrato-alquiler.pdf

<span class="dim">Claimable findings: 2 (high) · letter in Spanish, the contract's language</span>
<span class="dim">Checking every article the letter names against the review's citations</span>

<b>CLÁUSULAS Y EXTREMOS QUE SE CUESTIONAN</b>

1. <b>Cláusula:</b> «El arrendatario abona en este acto dos mensualidades
   de renta por adelantado…»
   <i>Fundamento:</i> artículo 17 de la Ley 29/1994, de 24 de noviembre,
   de Arrendamientos Urbanos.
   <i>Lo que solicito:</i> la devolución de la mensualidad pagada de más.

<b>PROPUESTA DE ACUERDO</b> · <b>INVITACIÓN A NEGOCIAR</b> <span class="dim">(30 días naturales)</span>

<span class="k-ok">Wrote contrato-alquiler.letter.md</span>
<span class="k-ok">Wrote contrato-alquiler.letter.pdf (2 pages)</span>
Claims: 2 | blanks to fill: 3

<span class="k-med">Before sending (not part of the letter):</span>
- This is a draft. Have a lawyer read it; it is not legal advice.
- Fill every blank [__________] and check names, ids and addresses against the contract.
<span class="dim">…</span>""",
        "caselaw": """<span class="prompt">›</span> /caselaw Does a burofax count if the tenant never collects it?

<span class="dim">Case library: nothing on this yet · one CENDOJ search, 10 results</span>
<span class="dim">Added STS 2462/2022 (Tribunal Supremo, Sala de lo Civil) · 7 legal grounds</span>
<span class="dim">Checked: STS 2462/2022, FJ 3 · ok</span>

Yes, when not collecting it is the tenant's own doing. The Supreme Court
held that a burofax left with a delivery notice, which the tenant chose
not to pick up, is a valid formal demand <span class="cite">[STS 2462/2022, FJ 3]</span>.
A burofax proves the text sent, who sent it, to whom and where, and the
result of delivery <span class="cite">[STS 2462/2022, FJ 3]</span>. It would not count if it went
to a wrong address, or the tenant showed a justified reason.

Law applied: <span class="cite">[BOE-A-2000-323, Art. 22]</span> <span class="cite">[BOE-A-1889-4763, Art. 1119]</span>

<span class="dim">Sources</span>
<span class="dim">· STS 2462/2022 · ECLI:ES:TS:2022:2462 · Tribunal Supremo · 2022-06-22</span>
<span class="dim">  Appeal dismissed. Supreme Court doctrine; later rulings may refine it.</span>""",
    },
    "es": {
        "qa": """<span class="prompt">›</span> /qa ¿Cuánto puede pedir el casero de fianza en un alquiler de vivienda?

<span class="dim">Buscando en 336.659 artículos · leyendo Ley 29/1994, art. 36</span>

En el arrendamiento de vivienda la fianza en metálico es de <b>una mensualidad</b>
de renta, y es obligatoria <span class="cite">[BOE-A-1994-26003, Art. 36]</span>.

Además, el casero puede pedir una garantía adicional, como un aval bancario
o un depósito. En contratos de hasta cinco años, o siete si el arrendador es
una empresa, no puede superar <b>dos mensualidades</b>
<span class="cite">[BOE-A-1994-26003, Art. 36]</span>.

Si la fianza no se devuelve en el mes siguiente a la entrega de llaves,
devenga el interés legal <span class="cite">[BOE-A-1994-26003, Art. 36]</span>.

<span class="dim">Fuentes</span>
<span class="dim">· Ley 29/1994, de Arrendamientos Urbanos · vigente · actualizada 2023-05-25</span>
<span class="dim">  https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003</span>""",
        "review_tail": """<span class="dim">Después Claude revisa cada cláusula contra las leyes indexadas,</span>
<span class="dim">comprueba cada cita y escribe la copia resaltada:</span>""",
        "calc_q": "/calc plazo de 20 días hábiles desde una notificación del 25 de julio de 2025",
        "letter": """<span class="prompt">›</span> /draft-letter ~/Downloads/contrato-alquiler.pdf

<span class="dim">Hallazgos reclamables: 2 (alta) · carta en castellano, el idioma del contrato</span>
<span class="dim">Comprobando cada artículo que nombra la carta contra las citas de la revisión</span>

<b>CLÁUSULAS Y EXTREMOS QUE SE CUESTIONAN</b>

1. <b>Cláusula:</b> «El arrendatario abona en este acto dos mensualidades
   de renta por adelantado…»
   <i>Fundamento:</i> artículo 17 de la Ley 29/1994, de 24 de noviembre,
   de Arrendamientos Urbanos.
   <i>Lo que solicito:</i> la devolución de la mensualidad pagada de más.

<b>PROPUESTA DE ACUERDO</b> · <b>INVITACIÓN A NEGOCIAR</b> <span class="dim">(30 días naturales)</span>

<span class="k-ok">Wrote contrato-alquiler.letter.md</span>
<span class="k-ok">Wrote contrato-alquiler.letter.pdf (2 pages)</span>
Claims: 2 | blanks to fill: 3

<span class="k-med">Before sending (not part of the letter):</span>
- This is a draft. Have a lawyer read it; it is not legal advice.
- Fill every blank [__________] and check names, ids and addresses against the contract.
<span class="dim">…</span>""",
        "caselaw": """<span class="prompt">›</span> /caselaw ¿Vale un burofax que el inquilino no recoge?

<span class="dim">Biblioteca: nada sobre esto todavía · una búsqueda en el CENDOJ, 10 resultados</span>
<span class="dim">Añadida STS 2462/2022 (Tribunal Supremo, Sala de lo Civil) · 7 fundamentos</span>
<span class="dim">Comprobado: STS 2462/2022, FJ 3 · ok</span>

Sí, cuando no recogerlo depende de la voluntad del inquilino. El Tribunal
Supremo consideró requerimiento fehaciente el burofax del que Correos dejó
aviso y que el arrendatario optó por no recoger <span class="cite">[STS 2462/2022, FJ 3]</span>.
El burofax acredita el texto enviado, el remitente, el destinatario, el
domicilio y el resultado de la entrega <span class="cite">[STS 2462/2022, FJ 3]</span>. No valdría
si se envió a un domicilio erróneo o hubo una causa justificada.

Leyes aplicadas: <span class="cite">[BOE-A-2000-323, Art. 22]</span> <span class="cite">[BOE-A-1889-4763, Art. 1119]</span>

<span class="dim">Fuentes</span>
<span class="dim">· STS 2462/2022 · ECLI:ES:TS:2022:2462 · Tribunal Supremo · 2022-06-22</span>
<span class="dim">  Recurso desestimado. Doctrina del Supremo; sentencias posteriores pueden matizarla.</span>""",
    },
}

# Competitor facts: only what each vendor's own pages state, accessed 2026-12-10 (sources below).
# Cell = (kind, en, es); kind: yes | no | part | ns (not stated) | txt.
COMPETITORS = ["Your AI Lawyer", "Lexroom", "Harvey", "Vincent AI", "Maite.ai", "GenIA-L"]
COMPETITOR_SUB = {"en": ["open source", "", "", "vLex · Clio", "Doctrine", "Lefebvre"],
                  "es": ["código abierto", "", "", "vLex · Clio", "Doctrine", "Lefebvre"]}
NS = ("ns", "Not stated", "No indicado")
COMPARE = [
    ({"en": "Price", "es": "Precio"}, [
        ("yes", "Free, MIT license. Uses your Claude Code plan", "Gratis, licencia MIT. Usa tu plan de Claude Code"),
        ("txt", "From €99/month, multi year contract (Italian list); Spain on request", "Desde 99 €/mes con contrato plurianual (tarifa italiana); España, a consultar"),
        ("txt", "On request", "A consultar"),
        ("txt", "Not public; free trial", "No público; prueba gratuita"),
        ("txt", "€125 per user/month + VAT; 20 free interactions", "125 € por usuario/mes + IVA; 20 interacciones gratis"),
        ("txt", "On request, per user", "A consultar, por usuario"),
    ]),
    ({"en": "Open source", "es": "Código abierto"}, [("yes", "Yes", "Sí"), NS, NS, NS, NS, NS]),
    ({"en": "Where it runs", "es": "Dónde funciona"}, [
        ("yes", "Laws and index on your computer; reasoning through your Claude Code", "Leyes e índice en tu ordenador; el razonamiento, en tu Claude Code"),
        ("txt", "Cloud, EU servers", "Nube, servidores en la UE"),
        ("txt", "Cloud (Azure), EU, US or Australia data regions", "Nube (Azure), datos en la UE, EE. UU. o Australia"),
        ("txt", "Cloud", "Nube"),
        ("txt", "Cloud, servers in Europe", "Nube, servidores en Europa"),
        ("txt", "Cloud, data processed in the EU", "Nube, datos tratados en la UE"),
    ]),
    ({"en": "Spanish legislation", "es": "Legislación española"}, [
        ("yes", "All 12,244 national and regional laws, article by article", "Las 12.244 leyes estatales y autonómicas, artículo a artículo"),
        ("yes", "Yes, BOE named as a source", "Sí, cita el BOE como fuente"),
        NS,
        ("part", "Legislation in general; Spain not specified", "Normas en general; España no especificada"),
        ("part", "“3 million legal documents”; legislation not specified", "«3 millones de documentos legales»; legislación no especificada"),
        ("yes", "Yes", "Sí"),
    ]),
    ({"en": "Case law", "es": "Jurisprudencia"}, [
        ("part", "On demand from CENDOJ: up to 3 judgments per question, kept locally; no database",
         "A demanda desde el CENDOJ: hasta 3 sentencias por pregunta, guardadas en local; sin base de datos"),
        ("yes", "Yes, CENDOJ named as a source", "Sí, cita el CENDOJ como fuente"),
        ("part", "US case law through LexisNexis", "De EE. UU., mediante LexisNexis"),
        ("yes", "Yes", "Sí"),
        ("yes", "Yes, 2.5 million decisions", "Sí, 2,5 millones de resoluciones"),
        ("yes", "Yes", "Sí"),
    ]),
    ({"en": "Contract review", "es": "Revisión de contratos"}, [
        ("yes", "Annotated PDF, plus 7 fixed lease checks", "PDF anotado, más 7 reglas fijas de alquiler"),
        ("yes", "Yes", "Sí"), ("yes", "Yes", "Sí"), ("yes", "Yes", "Sí"), ("yes", "Yes", "Sí"), ("yes", "Yes", "Sí"),
    ]),
    ({"en": "Drafting", "es": "Redacción"}, [
        ("part", "Tenant's letter to the landlord from a lease review", "Carta del inquilino al arrendador a partir de la revisión"),
        ("yes", "Yes", "Sí"), ("yes", "Yes", "Sí"), ("yes", "Yes", "Sí"), ("yes", "Yes", "Sí"), ("yes", "Yes", "Sí"),
    ]),
    ({"en": "Legal calculators", "es": "Calculadoras legales"}, [
        ("yes", "Deposit interest, rent update, legal interest, dismissal pay, deadlines", "Intereses de fianza, renta, interés legal, despido, plazos"),
        NS, NS, NS, NS, NS,
    ]),
]
COMPARE_SOURCES = [
    ("Lexroom", "https://www.lexroom.ai/"), ("Lexroom ES", "https://lexroom.ai/es"),
    ("Harvey", "https://www.harvey.ai/"), ("Harvey security", "https://www.harvey.ai/security"),
    ("Harvey × LexisNexis", "https://www.harvey.ai/blog/introducing-ask-lexisnexis"),
    ("Vincent AI", "https://vlex.es/vincent-ai"), ("Maite.ai", "https://maite.ai/"),
    ("Maite.ai pricing", "https://maite.ai/precios"), ("GenIA-L", "https://lefebvre.es/genia-l/"),
    ("GenIA-L sources", "https://elderecho.com/lefebvre-convierte-genia-l-en-la-plataforma-de-ia-juridica-que-cubre-desde-la-investigacion-hasta-la-gestion-del-despacho"),
]

RULE_ICONS = ["coins", "shield-check", "handshake", "calendar-check", "arrows-clockwise", "sign-out", "trend-up"]
STEP_ICONS = ["download-simple", "database", "chat-circle-dots"]
STAT_ICONS = ["books", "article", "map-trifold", "translate"]

REVIEW = """<span class="prompt">›</span> /review-contract ~/Downloads/contrato-alquiler.pdf

<span class="dim">Passages: 15 (pages: 2, skipped: 0)</span>

<span class="dim">Facts read:</span>
- monthly_rent = 900.0     <span class="dim">(passage 9: "900 €")</span>
- deposit_months = 2.0     <span class="dim">(passage 12: "dos mensualidades")</span>
- guarantee_months = 2.0   <span class="dim">(passage 13: "dos mensualidades")</span>
- term_months = 36.0       <span class="dim">(passage 8: "tres años")</span>
- signing_date = 2023-09-11
- landlord_type = company  <span class="dim">(passage 4: "S.L.")</span>

<span class="dim">Rule findings: 2</span>
<span class="k-high">● high</span>  passage 13  Extra guarantee above two months' rent    <span class="cite">[Art. 36]</span>
<span class="k-high">● high</span>  passage 10  More than one month's rent in advance     <span class="cite">[Art. 17]</span>

{tail}

<span class="k-ok">Wrote contrato-alquiler.reviewed.pdf</span>"""

CALC = """<span class="prompt">›</span> {q}

Deadline: <b>2025-09-22</b>

Formula: working days from the day after notification, excluding
weekends, holidays, August and 24 Dec to 6 Jan

Steps:
- Counting starts the day after 2025-07-25.
- 20 working days end on 2025-09-22; 39 non-working days skipped.
- Skipped 2025-08-01 to 2025-08-31: August <span class="cite">(LEC art. 130.2)</span>
- Skipped 2025-08-15: national holiday (Asunción de la Virgen)

Law:
- <span class="cite">[BOE-A-2000-323, Art. 133]</span> start the day after; non-working days excluded
- <span class="cite">[BOE-A-2000-323, Art. 130]</span> weekends, holidays, August, 24 Dec to 6 Jan

<span class="k-med">Check:</span> regional and local holidays are not known unless you give them.
A missing holiday can only make this date too early, never too late."""


def url(lang: str, page: str) -> str:
    return SITE + ("es/" if lang == "es" else "") + ("documentation/" if page == "docs" else "")


def head(lang: str, page: str, title: str, description: str, prefix: str, jsonld: list[dict]) -> str:
    t = T[lang]
    alt = "es" if lang == "en" else "en"
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{url(lang, page)}">
<link rel="alternate" hreflang="{lang}" href="{url(lang, page)}">
<link rel="alternate" hreflang="{alt}" href="{url(alt, page)}">
<link rel="alternate" hreflang="x-default" href="{url('en', page)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Your AI Lawyer">
<meta property="og:locale" content="{t['locale']}">
<meta property="og:locale:alternate" content="{T[alt]['locale']}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{url(lang, page)}">
<meta property="og:image" content="{SITE}knowledge-graph.png">
<meta name="twitter:card" content="summary_large_image">
<meta name="robots" content="index, follow, max-snippet:-1">
<meta name="theme-color" content="#000000">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%23000'/%3E%3Ctext x='16' y='22' text-anchor='middle' font-family='Georgia,serif' font-size='17' font-weight='700' fill='%23ef4444'%3EAL%3C/text%3E%3C/svg%3E">
<link rel="preload" href="{prefix}assets/fonts/Geist-Variable.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}assets/site.css">
<link rel="alternate" type="text/plain" href="{SITE}llms.txt" title="llms.txt">
{''.join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in jsonld)}
</head>
"""


def nav(lang: str, page: str, prefix: str) -> str:
    t = T[lang]
    home = prefix + ("es/" if lang == "es" else "")
    def href(h):
        if h.startswith("#"):
            return h if page == "home" else home + h
        return home + h
    links = "".join(
        f'<a href="{href(h)}"{" aria-current=\"page\"" if page == "docs" and not h.startswith("#") else ""}>{label}</a>'
        for label, h in t["nav"])
    other = prefix + ("" if lang == "es" else "es/") + ("documentation/" if page == "docs" else "")
    this = prefix + ("es/" if lang == "es" else "") + ("documentation/" if page == "docs" else "")
    en_href, es_href = (this, other) if lang == "en" else (other, this)
    switch = (f'<div class="lang caption-3" role="group" aria-label="Language / Idioma">'
              f'<a href="{en_href}" hreflang="en" lang="en"{" aria-current=\"page\"" if lang == "en" else ""}>EN</a>'
              f'<a href="{es_href}" hreflang="es" lang="es"{" aria-current=\"page\"" if lang == "es" else ""}>ES</a></div>')
    return f"""<body>
<a class="skip button-sm" href="#main">{t['skip']}</a>
<header>
  <div class="backdrop" aria-hidden="true"><span class="orb orb-a"></span><span class="orb orb-b"></span></div>
  <nav class="nav glass" aria-label="Main">
    <a class="brand" href="{home}" aria-label="Your AI Lawyer, home">Your AI Lawyer</a>
    <div class="nav-links title-4">{links}</div>
    {switch}
    <a class="btn btn-primary button-sm" href="{REPO}"><i class="ph ph-github-logo" aria-hidden="true"></i>GitHub</a>
    <button class="menu-toggle" aria-label="{t['menu_open']}" data-open="{t['menu_open']}" data-close="{t['menu_close']}" aria-expanded="false" aria-controls="mobile-menu"><span></span><span></span><span></span></button>
  </nav>
  <div class="mobile-menu" id="mobile-menu">
    {links.replace(' aria-current="page"', '')}
    <a href="{REPO}">GitHub</a>
    {switch}
  </div>
</header>
"""


def footer(lang: str, prefix: str) -> str:
    t = T[lang]
    home = prefix + ("es/" if lang == "es" else "")
    return f"""<footer>
  <div class="wrap">
    <div class="foot">
      <div style="display:flex;gap:16px;align-items:center;flex-wrap:wrap">
        <a class="brand" href="{home}">Your AI Lawyer</a>
        <span class="eu caption-3">{EU_FLAG}{t['made_eu']}</span>
      </div>
      <nav aria-label="Footer" class="body-6">
        <a href="{home}documentation/">{t['footer_docs']}</a>
        <a href="{REPO}">GitHub</a>
        <a href="https://github.com/legalize-dev">{t['footer_source']}</a>
        <a href="{REPO}/blob/main/LICENSE">{t['footer_license']}</a>
        <a href="{REPO}/issues">{t['footer_issue']}</a>
      </nav>
    </div>
    <p class="disclaimer caption-5 dim">{t['disclaimer']} {t['updated']}: <time datetime="{UPDATED}">{UPDATED_TEXT[lang]}</time>.</p>
  </div>
</footer>
<script src="{prefix}assets/site.js"></script>
</body>
</html>
"""


def software_ld(lang: str) -> dict:
    t = T[lang]
    return {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "Your AI Lawyer",
        "url": url(lang, "home"),
        "inLanguage": lang,
        "description": t["description"],
        "applicationCategory": "BusinessApplication",
        "applicationSubCategory": "Legal research",
        "operatingSystem": "macOS, Linux, Windows (WSL)",
        "softwareRequirements": "Claude Code, Python 3.12, uv",
        "license": "https://opensource.org/licenses/MIT",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
        "codeRepository": REPO,
        "author": {"@type": "Person", "name": "Arnab Dey", "url": "https://github.com/arnabdeypolimi"},
        "dateModified": UPDATED,
        "countryOfOrigin": "EU",
        "featureList": [f[2] for f in t["features"]],
        "about": [{"@type": "Thing", "name": "Spanish law"}, {"@type": "Thing", "name": "European Union law"},
                  {"@type": "Legislation", "name": "Ley 29/1994, de Arrendamientos Urbanos",
                   "legislationIdentifier": "BOE-A-1994-26003", "url": "https://www.boe.es/eli/es/l/1994/11/24/29"}],
    }


def faq_ld(lang: str) -> dict:
    return {
        "@context": "https://schema.org", "@type": "FAQPage", "inLanguage": lang,
        "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                       for q, a in T[lang]["faq"]],
    }


def install_box(lang: str) -> str:
    t = T[lang]
    cmds = [INSTALL_CMD, CLAUDE_CMD[lang]]
    tabs = "".join(
        f'<button class="itab caption-3" role="tab" id="it-{i}" aria-controls="ip-{i}" aria-selected="{str(i == 0).lower()}"'
        f'{"" if i == 0 else " tabindex=\"-1\""}><i class="ph ph-{icon}" aria-hidden="true"></i>{label}</button>'
        for i, (label, icon) in enumerate(t["install_tabs"]))
    panels = "".join(
        f'<div class="ipanel" role="tabpanel" id="ip-{i}" aria-labelledby="it-{i}"{"" if i == 0 else " hidden"}>'
        f'<div class="cmd"><span class="prompt" aria-hidden="true">$</span><code>{escape(c)}</code>'
        f'<button class="copy button-sm" data-copy="{escape(c)}" data-copied="{t["copied"]}" aria-label="{t["copy"]}">'
        f'<i class="ph ph-copy" aria-hidden="true"></i><span>{t["copy"]}</span></button></div>'
        f'<p class="caption-5 muted inote">{t["install_note"][i]}'
        + (f' <a href="{REPO}/blob/main/docs/install.sh">{t["read_script"]}</a>' if i == 0 else "")
        + "</p></div>"
        for i, c in enumerate(cmds))
    return (f'<div class="install glass" role="region" aria-label="{t["install_label"]}">'
            f'<div class="itabs" role="tablist" aria-label="{t["install_label"]}">{tabs}</div>{panels}</div>')


def privacy_section(lang: str) -> str:
    t = T[lang]
    flow = '<span class="flow-arrow" aria-hidden="true"><i class="ph ph-arrow-right" aria-hidden="true"></i></span>'.join(
        f'<div class="flow-node glass"><span class="icon"><i class="ph ph-{ic}" aria-hidden="true"></i></span>'
        f'<div><div class="title-3">{h}</div><div class="caption-5 muted">{d}</div></div></div>'
        for ic, h, d in t["pv_flow"])
    def items(rows):
        return "".join(f'<li><span class="mini"><i class="ph ph-{ic}" aria-hidden="true"></i></span><span>{x}</span></li>' for ic, x in rows)
    return f"""
  <section id="privacy">
    <div class="wrap">
      <div class="sec-head reveal">
        <span class="label caption-3">{t['pv_label']}</span>
        <h2 class="heading-3">{t['pv_h']}</h2>
        <p class="body-3 muted">{t['pv_p']}</p>
      </div>
      <div class="flow reveal">{flow}</div>
      <p class="flow-note caption-5 muted reveal"><i class="ph ph-globe-hemisphere-west" aria-hidden="true"></i>{t['pv_flow_note']}</p>
      <div class="pv-grid">
        <div class="pv glass reveal"><h3 class="title-2"><i class="ph ph-lock-key" style="color:var(--ok)" aria-hidden="true"></i>{t['pv_stay_h']}</h3><ul class="pv-list body-6">{items(t['pv_stay'])}</ul></div>
        <div class="pv glass reveal"><h3 class="title-2"><i class="ph ph-cloud-arrow-up" style="color:#93C5FD" aria-hidden="true"></i>{t['pv_leave_h']}</h3><ul class="pv-list body-6">{items(t['pv_leave'])}</ul></div>
      </div>
      <div class="os glass reveal">
        <div class="os-head">
          <h3 class="heading-5"><i class="ph ph-code" style="color:var(--accent-soft)" aria-hidden="true"></i>{t['os_h']}</h3>
          <a class="btn btn-ghost button-sm" href="{REPO}"><i class="ph ph-github-logo" aria-hidden="true"></i>{t['os_cta']}</a>
        </div>
        <ul class="pv-list os-list body-6">{items(t['os'])}</ul>
      </div>
    </div>
  </section>"""


def compare_section(lang: str) -> str:
    t = T[lang]
    li = 1 if lang == "en" else 2
    icons = {"yes": "check-circle", "no": "x-circle", "part": "minus-circle"}
    head_cells = "".join(
        f'<th scope="col"{" class=\"us\"" if i == 0 else ""}>{name}{f"<span>{sub}</span>" if sub else ""}</th>'
        for i, (name, sub) in enumerate(zip(COMPETITORS, COMPETITOR_SUB[lang])))
    def cell(i, c):
        kind, text = c[0], c[li]
        cls = (' class="us"' if i == 0 else "")
        if kind == "ns":
            return f'<td{cls}><span class="ns">{text}</span></td>'
        if kind == "txt":
            return f'<td{cls}>{text}</td>'
        return f'<td{cls}><span class="v {kind}"><i class="ph ph-{icons[kind]}" aria-hidden="true"></i>{text}</span></td>'
    rows = "".join(f'<tr><th scope="row">{label[lang]}</th>{"".join(cell(i, c) for i, c in enumerate(cells))}</tr>'
                   for label, cells in COMPARE)
    sources = ", ".join(f'<a href="{u}">{n}</a>' for n, u in COMPARE_SOURCES)
    us = "".join(f"<li>{x}</li>" for x in t["cmp_us"])
    them = "".join(f"<li>{x}</li>" for x in t["cmp_them"])
    return f"""
  <section id="compare">
    <div class="wrap">
      <div class="sec-head reveal">
        <span class="label caption-3">{t['cmp_label']}</span>
        <h2 class="heading-3">{t['cmp_h']}</h2>
        <p class="body-3 muted">{t['cmp_p']}</p>
      </div>
      <div class="compare-wrap glass reveal">
        <table class="compare">
          <caption class="sr-only">{t['cmp_h']}</caption>
          <thead><tr><th scope="col"></th>{head_cells}</tr></thead>
          <tbody>{rows}</tbody>
        </table>
      </div>
      <div class="pick">
        <div class="glass reveal"><h3 class="title-2"><i class="ph ph-check-circle" style="color:var(--ok)" aria-hidden="true"></i>{t['cmp_us_h']}</h3><ul class="body-6">{us}</ul></div>
        <div class="glass reveal"><h3 class="title-2"><i class="ph ph-scales" style="color:var(--muted)" aria-hidden="true"></i>{t['cmp_them_h']}</h3><ul class="body-6">{them}</ul></div>
      </div>
      <p class="compare-foot caption-5 muted">{t['cmp_foot']} <a href="{REPO}/issues">{t['cmp_fix']}</a>. {t['cmp_sources']}: {sources}.</p>
    </div>
  </section>"""


def home_page(lang: str) -> str:
    t, term = T[lang], TERMINAL[lang]
    prefix = "../" if lang == "es" else ""
    features = "".join(
        f'<article class="card glass {cls} reveal"><div class="icon"><i class="ph {icon}" aria-hidden="true"></i></div>'
        f'<h3 class="title-2">{h}</h3><p class="body-6 muted">{p}</p></article>'
        for cls, icon, h, p in t["features"])
    regions = "".join(f'<li class="body-6"><span>{name}</span><span>{n(c, lang)}</span></li>' for name, c in REGIONS)
    eu = "".join(f'<li class="caption-5">{c}</li>' for c in EU_SOURCES[lang])
    rules = "".join(f'<div class="rule" role="listitem"><span class="rule-name body-6"><span class="mini"><i class="ph ph-{ic}" aria-hidden="true"></i></span>{r}</span><span class="tag">{a}</span></div>'
                    for (r, a), ic in zip(t["rules"], RULE_ICONS))
    checks = "".join(f'<li><i class="ph ph-check-circle" aria-hidden="true"></i><span>{c}</span></li>' for c in t["rules_checks"])
    steps = "".join(
        f'<div class="step glass reveal"><div class="step-top"><span class="icon"><i class="ph ph-{STEP_ICONS[i - 1]}" aria-hidden="true"></i></span>'
        f'<span class="n caption-3">0{i}</span></div><h3 class="title-2">{h}</h3>'
        f'<p class="body-6 muted" style="margin-top:8px">{p}</p><code>{escape(c)}</code></div>'
        for i, (h, p, c) in enumerate(t["steps"], 1))
    stats = "".join(f'<div class="stat glass reveal"><span class="mini"><i class="ph ph-{ic}" aria-hidden="true"></i></span><div class="v">{v}</div><div class="l body-6 muted">{l}</div></div>'
                    for (v, l), ic in zip(t["stats"], STAT_ICONS))
    faq = "".join(f'<details><summary class="title-2">{q}<i class="ph ph-plus" aria-hidden="true"></i></summary>'
                  f'<p class="body-3 muted">{a}</p></details>' for q, a in t["faq"])
    good = "".join(f"<li>{x}</li>" for x in t["good"])
    bad = "".join(f"<li>{x}</li>" for x in t["not"])
    proof = "".join(f'<span><i class="ph {i}" aria-hidden="true"></i>{x}</span>' for i, x in t["proof"])
    start = f"{prefix}{'es/' if lang == 'es' else ''}documentation/"
    return head(lang, "home", t["title"], t["description"], prefix, [software_ld(lang), faq_ld(lang)]) + nav(lang, "home", prefix) + f"""
<main id="main">
  <section class="hero" id="top">
    <div class="wrap">
      <div class="badges">
        <span class="eu glass caption-3">{EU_FLAG}{t['made_eu']}</span>
        <span class="eyebrow glass caption-5"><span class="dot" aria-hidden="true"></span>{t['eyebrow']}</span>
      </div>
      <h1 class="heading-1">{t['h1']}</h1>
      <p class="sub muted" style="font-size:18px;line-height:28px">{t['sub']}</p>
      <div class="ctas">
        <a class="btn btn-primary btn-lg button-md" href="{start}"><i class="ph ph-terminal-window" aria-hidden="true"></i>{t['cta']}</a>
      </div>
      {install_box(lang)}
      <div class="proof caption-5 muted">{proof}</div>

      <div class="terminal glass" role="region" aria-label="{t['term_title']}">
        <div class="term-bar">
          <div class="lights" aria-hidden="true"><i></i><i></i><i></i></div>
          <div class="tabs" role="tablist" aria-label="{t['term_tabs']}">
            <button class="tab" role="tab" aria-selected="true" aria-controls="p-qa" id="t-qa">/qa</button>
            <button class="tab" role="tab" aria-selected="false" aria-controls="p-review" id="t-review" tabindex="-1">/review-contract</button>
            <button class="tab" role="tab" aria-selected="false" aria-controls="p-letter" id="t-letter" tabindex="-1">/draft-letter</button>
            <button class="tab" role="tab" aria-selected="false" aria-controls="p-caselaw" id="t-caselaw" tabindex="-1">/caselaw</button>
            <button class="tab" role="tab" aria-selected="false" aria-controls="p-calc" id="t-calc" tabindex="-1">/calc</button>
          </div>
        </div>
        <div class="term-body">
          <div class="panel" role="tabpanel" id="p-qa" aria-labelledby="t-qa"><pre>{term['qa']}</pre></div>
          <div class="panel" role="tabpanel" id="p-review" aria-labelledby="t-review" hidden><pre>{REVIEW.format(tail=term['review_tail'])}</pre></div>
          <div class="panel" role="tabpanel" id="p-letter" aria-labelledby="t-letter" hidden><pre>{term['letter']}</pre></div>
          <div class="panel" role="tabpanel" id="p-caselaw" aria-labelledby="t-caselaw" hidden><pre>{term['caselaw']}</pre></div>
          <div class="panel" role="tabpanel" id="p-calc" aria-labelledby="t-calc" hidden><pre>{CALC.format(q=term['calc_q'])}</pre></div>
        </div>
      </div>
    </div>
  </section>

  <section aria-label="Your AI Lawyer" style="padding-top:0">
    <div class="wrap"><p class="definition body-3 muted" style="font-size:18px;line-height:28px">{t['definition']}</p></div>
  </section>

  <section class="tagline" aria-label="{t['features_label']}">
    <div class="wrap"><p class="heading-2" data-words>{t['tagline']}</p></div>
  </section>

  <section id="features">
    <div class="wrap">
      <div class="sec-head reveal">
        <span class="label caption-3">{t['features_label']}</span>
        <h2 class="heading-3">{t['features_h']}</h2>
        <p class="body-3 muted">{t['features_p']}</p>
      </div>
      <div class="grid">{features}</div>
    </div>
  </section>

{privacy_section(lang)}

  <section id="coverage">
    <div class="wrap">
      <div class="sec-head reveal">
        <span class="label caption-3">{t['cov_label']}</span>
        <h2 class="heading-3">{t['cov_h']}</h2>
        <p class="body-3 muted">{t['cov_p']}</p>
      </div>
      <div class="coverage">
        <div class="cov glass reveal">
          <h3 class="title-2"><span class="icon"><i class="ph ph-map-pin" aria-hidden="true"></i></span>{t['spain_h']} <span class="status ok">{t['spain_status']}</span></h3>
          <p class="body-6 muted">{t['spain_p']}</p>
          <ul class="regions">
            <li class="body-6" style="grid-column:1/-1"><span>{t['national']}</span><span>{n(NATIONAL, lang)}</span></li>
            {regions}
          </ul>
        </div>
        <div class="cov glass reveal">
          <h3 class="title-2"><span class="icon"><i class="ph ph-globe-hemisphere-west" aria-hidden="true"></i></span>{t['eu_h']} <span class="status src">{t['eu_status']}</span></h3>
          <p class="body-6 muted">{t['eu_p']}</p>
          <ul class="countries">{eu}</ul>
          <p class="note caption-5 muted">{t['beyond']} {', '.join(OTHER_SOURCES[lang])}.</p>
          <p class="note caption-5 muted">{t['cov_note']}</p>
        </div>
      </div>
    </div>
  </section>

  <section id="rules">
    <div class="wrap rules">
      <div class="reveal">
        <span class="label caption-3" style="color:var(--accent);display:block;margin-bottom:12px">{t['rules_label']}</span>
        <h2 class="heading-3">{t['rules_h']}</h2>
        <p class="body-3 muted" style="margin-top:16px">{t['rules_p']}</p>
        <ul class="checks body-3">{checks}</ul>
      </div>
      <div class="rule-list glass reveal" role="list">{rules}</div>
    </div>
  </section>

{compare_section(lang)}

  <section id="how">
    <div class="wrap">
      <div class="sec-head reveal">
        <span class="label caption-3">{t['how_label']}</span>
        <h2 class="heading-3">{t['how_h']}</h2>
      </div>
      <div class="steps">{steps}</div>
    </div>
  </section>

  <section aria-label="{t['stats_source']}">
    <div class="wrap">
      <div class="stats">{stats}</div>
      <p class="caption-5 dim updated">{t['stats_source']}</p>
    </div>
  </section>

  <section aria-labelledby="limits-h">
    <div class="wrap">
      <div class="sec-head reveal">
        <span class="label caption-3">{t['limits_label']}</span>
        <h2 class="heading-3" id="limits-h">{t['limits_h']}</h2>
        <p class="body-3 muted">{t['limits_p']}</p>
      </div>
      <div class="limits">
        <div class="limit glass reveal"><h3 class="title-2"><i class="ph ph-check-circle" style="color:var(--ok)" aria-hidden="true"></i>{t['good_h']}</h3><ul class="body-6">{good}</ul></div>
        <div class="limit glass reveal"><h3 class="title-2"><i class="ph ph-warning-circle" style="color:var(--medium)" aria-hidden="true"></i>{t['not_h']}</h3><ul class="body-6">{bad}</ul></div>
      </div>
    </div>
  </section>

  <section id="faq">
    <div class="wrap">
      <div class="sec-head reveal">
        <span class="label caption-3">{t['faq_label']}</span>
        <h2 class="heading-3">{t['faq_h']}</h2>
      </div>
      <div class="faq">{faq}</div>
    </div>
  </section>

  <section>
    <div class="wrap">
      <div class="final glass reveal">
        <h2 class="heading-3">{t['final_h']}</h2>
        <p class="body-3 muted">{t['final_p']}</p>
        <div class="ctas"><a class="btn btn-primary btn-lg button-md" href="{start}"><i class="ph ph-terminal-window" aria-hidden="true"></i>{t['cta']}</a></div>
      </div>
    </div>
  </section>
</main>
""" + footer(lang, prefix)


# --- documentation ----------------------------------------------------------------------------------

DOC = {
    "en": {
        "title": "Documentation · Your AI Lawyer",
        "description": ("How to install Your AI Lawyer, build or download the index, ask questions with citations, "
                        "review a contract, draft a letter to the landlord, look up case law, run the lease checks and legal "
                        "calculators, and check the results."),
        "h1": "Documentation",
        "intro": ("Everything you need to install Your AI Lawyer, get answers cited to the article, review a contract, "
                  "draft a letter to the landlord, look up case law and run the calculators. Commands are typed into Claude Code unless they start with "
                  "<code>uv</code> or <code>git</code>, which go in a terminal."),
        "sections": [
            ("install", "Install", """
<h3>One command</h3>
<pre><code>curl -fsSL https://arnabdeypolimi.github.io/your-ai-lawyer/install.sh | bash</code></pre>
<p>It checks for git, uv and Claude Code (offering to install uv), clones the repository into <code>~/your-ai-lawyer</code>, downloads the Spanish laws, installs the dependencies and downloads the prebuilt index when one is published. <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/docs/install.sh">Read the script</a> before running it. Settings: <code>YAL_DIR</code> (install folder), <code>YAL_INDEX=build</code> (build the index locally) or <code>YAL_INDEX=skip</code>, <code>YAL_LAWS=skip</code>.</p>
<p>Or let your own Claude Code do it, step by step, asking before each command:</p>
<pre><code>claude "Set up Your AI Lawyer for me: clone https://github.com/arnabdeypolimi/your-ai-lawyer into ~/your-ai-lawyer and follow its docs/getting-started.md"</code></pre>
<h3>Step by step</h3>
<p>You need macOS or Linux (Windows through WSL), <a href="https://git-scm.com/downloads">git</a>, <a href="https://docs.astral.sh/uv/">uv</a> and <a href="https://claude.com/claude-code">Claude Code</a>, signed in. No API key is needed. Plan for about 10 GB of disk: under 1 GB of Spanish law and about 9 GB of index, and about 15 GB free while a prebuilt index downloads.</p>
<ol>
<li>Get the code and install its dependencies:
<pre><code>git clone https://github.com/arnabdeypolimi/your-ai-lawyer.git
cd your-ai-lawyer
uv sync</code></pre></li>
<li>Get the laws. Spain ships as a git submodule:
<pre><code>git submodule update --init --recursive</code></pre></li>
<li>Open Claude Code in the folder:
<pre><code>claude</code></pre></li>
</ol>"""),
            ("index", "Build or download the index", """
<p>The index holds every article of every law, about 685,000 pieces for Spain, in two parts: vectors from a local multilingual model (about 470 MB, downloaded once from Hugging Face) and a keyword index. Search merges both.</p>
<h3>Download a prebuilt index</h3>
<pre><code>uv run python -m src.indexer.fetch</code></pre>
<p>It downloads the index from the latest release in parts under 2 GB, checks every SHA-256 checksum, and unpacks it into <code>data/chroma/</code> and <code>knowledge/</code>. An existing index stops it; <code>--force</code> moves the old one to <code>data/chroma.old-&lt;date&gt;</code>. Notes you already have are never overwritten.</p>
<h3>Build it yourself</h3>
<pre><code>/index</code></pre>
<p>Or from a terminal, <code>uv run python -m src.indexer.embed --country es --raw-only</code>. This takes about five hours on a laptop CPU.</p>
<h3>Update from an earlier version</h3>
<p>After <code>git pull &amp;&amp; uv sync</code>, rebuild the keyword index (about 2 minutes):</p>
<pre><code>uv run python -m src.indexer.embed --keyword-only</code></pre>
<p>An index built before v0.5.0 also uses the old English-only embedding model, and <code>/index</code> refuses to add to it. Replace it with <code>uv run python -m src.indexer.fetch --force</code>, or re-embed it with <code>uv run python -m src.indexer.embed --rebuild</code> (about five hours).</p>"""),
            ("setup", "Language and audience", """
<pre><code>/setup es client</code></pre>
<p>The language code sets the language of answers and compiled notes: <code>en</code>, <code>es</code>, <code>ca</code>, <code>fr</code>, <code>it</code>, <code>de</code> or <code>pt</code>. The audience is <code>lawyer</code> (legal register, citations inline, the default) or <code>client</code> (plain language: what it means, what to do next, when to see a lawyer, sources at the end).</p>"""),
            ("ask", "Ask a question", """
<pre><code>/qa ¿Cuánto puede pedir el casero de fianza en un alquiler de vivienda?</code></pre>
<p>Claude searches the index, reads the matching articles and answers with citations such as <code>[BOE-A-1994-26003, Art. 36]</code>. Each source shows its status (in force, repealed) and the date its consolidated text was last updated, with a link to the official text. For a search with no model in the loop:</p>
<pre><code>/search derecho a la vivienda --country es --n 10</code></pre>
<p>Results are listed best first. The score next to each one is a rank-fusion score (about 0.005 to 0.035), not a percentage: compare it only within one list. Write searches in the language of the laws (Spanish for Spain): the keyword index matches Spanish words, and the multilingual vectors only partly make up for a question in another language.</p>"""),
            ("review", "Review a contract", """
<pre><code>/review-contract ~/Downloads/contrato-alquiler.pdf
/contract-qa ~/Downloads/contrato-alquiler.pdf ¿Me tienen que devolver la fianza con intereses?</code></pre>
<p>For <code>&lt;stem&gt;.pdf</code> you get:</p>
<table><thead><tr><th>File</th><th>Contents</th></tr></thead><tbody>
<tr><td><code>&lt;stem&gt;.reviewed.pdf</code></td><td>A copy with one highlight per finding (red high, orange medium, yellow low confidence), each with its explanation and citation, and a summary note on page 1</td></tr>
<tr><td><code>&lt;stem&gt;.summary.md</code></td><td>Client mode only: a plain language summary</td></tr>
<tr><td><code>&lt;stem&gt;.review/findings.json</code></td><td>The findings, missing terms and topics the index does not cover</td></tr>
<tr><td><code>&lt;stem&gt;.review/passages.txt</code></td><td>The contract split into numbered passages, which findings refer to</td></tr>
</tbody></table>
<p>Every citation is checked against the index before the PDF is written; an unknown law or article stops the run. Your contract is never modified. Only PDFs with a text layer work; there is no OCR. Keep contracts outside the repository folder so they are never committed.</p>"""),
            ("letter", "Draft a letter to the landlord", """
<pre><code>/draft-letter ~/Downloads/contrato-alquiler.pdf</code></pre>
<p>After a review, this writes <code>&lt;stem&gt;.letter.md</code> and <code>&lt;stem&gt;.letter.pdf</code>: a letter from the tenant to the landlord or the renting company, in the contract's language (Spanish or Catalan; <code>--ca</code> forces Catalan). Use <code>--findings 1,3</code> to claim only some findings.</p>
<p>The letter follows how a lawyer writes a pre-claim letter in Spain: sender and recipient, the contract, numbered facts, then each disputed clause quoted with the reason, the legal basis and what is asked, a concrete proposal, and an invitation to negotiate with 30 days to answer. Since April 2025 a civil claim is admitted only after an attempt to negotiate (Ley Orgánica 1/2025, arts. 5, 7 and 10), and a bare demand with a threat to sue is not one, so a letter without a proposal is refused.</p>
<table><thead><tr><th>Rule</th><th>Why</th></tr></thead><tbody>
<tr><td>Every claim is a finding of the review; yellow (low confidence) findings cannot be claimed</td><td>A letter asserts; a weak point is one to look at, not to send</td></tr>
<tr><td>The clause text and the citations are copied from the review, and laws are named by their official title</td><td>Nothing is retyped, so nothing is misquoted</td></tr>
<tr><td>An article or judgment named anywhere else in the text must be one that finding cites</td><td>No authority the review did not check</td></tr>
<tr><td>Names, ids, addresses and dates the contract does not state are left as blanks</td><td>Never guessed</td></tr>
</tbody></table>
<div class="callout"><i class="ph ph-warning-circle" aria-hidden="true"></i><p class="body-6">It is a draft for a lawyer to read, not a letter ready to send. The command also prints how to send it (burofax with certified text and acknowledgement of receipt, one per landlord who signed) and the deadlines that follow.</p></div>
<p>To change the wording, ask Claude: it edits <code>letter.json</code> and writes both files again. Sources and rules: <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/docs/rules/letter.md">docs/rules/letter.md</a>.</p>"""),
            ("caselaw", "Look up case law", """
<pre><code>/caselaw Does a burofax count if the tenant never collects it?
/qa Can the landlord keep the deposit for wear and tear? --arguments</code></pre>
<p><code>/caselaw</code> first searches your local case library. If nothing there answers the question, it runs <strong>one</strong> search on <a href="https://www.poderjudicial.es/search/indexAN.jsp">CENDOJ</a>, the Spanish judiciary's public database, shows you the results and adds up to three judgments you choose. Each one is parsed into its header, facts, numbered legal grounds and ruling, with the outcome and the laws it cites. The answer cites the legal ground, such as <code>[STS 2462/2022, FJ 3]</code> (FJ 3 is the third ground, TERCERO), and each citation is checked against the library before you see it.</p>
<p><code>/qa --arguments</code> does the same lookup and sets out the arguments for and against, with the line of authority: Tribunal Supremo first, a lower court only to show a contrary line.</p>
<table><thead><tr><th>Command</th><th>What it does</th></tr></thead><tbody>
<tr><td><code>/caselaw add &lt;ROJ or pdf&gt;</code></td><td>Add one judgment by its ROJ (<code>STS 6063/2025</code>) or from a PDF you downloaded from CENDOJ</td></tr>
<tr><td><code>/caselaw show &lt;ROJ&gt; [FJ N]</code></td><td>Read a judgment, or one of its legal grounds</td></tr>
<tr><td><code>/caselaw list</code></td><td>The judgments in your library, with court, date and outcome</td></tr>
</tbody></table>
<p>Lookups need a headless browser, because CENDOJ refuses requests that do not come from one. Install it once (about 100 MB):</p>
<pre><code>uv sync --extra caselaw &amp;&amp; uv run playwright install chromium</code></pre>
<div class="callout"><i class="ph ph-warning-circle" aria-hidden="true"></i><p class="body-6">CENDOJ allows consultation but forbids bulk downloads, so lookups are made only when you ask: one search per question, at most three judgments, at least 3 seconds between requests, never a second page of results. If CENDOJ refuses a request or asks for a CAPTCHA, the command stops and gives you the link to open in your browser; download the PDF there and add it with <code>/caselaw add</code>. Judgments stay in <code>data/cases/</code> on your computer and are never published with the prebuilt index.</p></div>
<p>A contract review can cite a judgment next to the law, but never as the only support for a high confidence finding. Check the date of every judgment: later rulings or changes in the law may have moved the position.</p>"""),
            ("rules", "Lease checks", """
<p>For a Spanish residential lease, fixed rules run before Claude's review. They read the facts below and apply the wording of the LAU (<a href="https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003">Ley 29/1994</a>) in force on the signing date. A fact they cannot read is reported as “could not check”, never guessed.</p>
<table><thead><tr><th>Check</th><th>Article</th><th>Fires when</th></tr></thead><tbody>
<tr><td>Deposit</td><td>36.1</td><td>Cash deposit above one month's rent</td></tr>
<tr><td>Extra guarantee</td><td>36.5</td><td>Guarantees beyond the deposit exceed two months (leases up to 5 years, 7 with a company landlord, signed from 6 March 2019)</td></tr>
<tr><td>Agency fees</td><td>20.1</td><td>Agency or formalisation costs on the tenant (any landlord from 26 May 2023; company landlords from 6 March 2019)</td></tr>
<tr><td>Advance rent</td><td>17.2</td><td>More than one month's rent required in advance</td></tr>
<tr><td>Extension waiver</td><td>6, 9.1</td><td>The tenant waives the yearly extension of a lease shorter than the legal minimum</td></tr>
<tr><td>Early termination</td><td>11</td><td>Penalty of all remaining rent or above one month per remaining year; notice over 30 days</td></tr>
<tr><td>Rent update</td><td>18.1</td><td>Update above the IPC change</td></tr>
</tbody></table>
<p>Facts read: use (dwelling or other), monthly rent, deposit, guarantees, term, advance payment, signing date and landlord type. Leases of other uses and seasonal leases are skipped. Full specification with BOE links: <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/docs/rules/lau.md">docs/rules/lau.md</a>.</p>"""),
            ("calc", "Calculators", """
<pre><code>/calc 20 working days from a court notice served on 25 July 2025</code></pre>
<table><thead><tr><th>Calculator</th><th>Law</th></tr></thead><tbody>
<tr><td>Deposit returned late, with legal interest from one month after the keys</td><td>LAU art. 36.4</td></tr>
<tr><td>Legal interest on a debt, at each year's rate from the budget laws</td><td>Código Civil art. 1108</td></tr>
<tr><td>Rent update with the IPC cap, the 2022 to 2024 temporary caps and the INE reference index</td><td>LAU art. 18, RDL 6/2022 art. 46, LAU DA 11</td></tr>
<tr><td>Dismissal compensation, unfair (33 days, or 45/33 for service before 2012) and objective (20 days)</td><td>Estatuto de los Trabajadores arts. 53, 56, DT 11ª</td></tr>
<tr><td>Deadlines: civil, court and administrative</td><td>CC art. 5, LEC arts. 130, 133, Ley 39/2015 art. 30</td></tr>
</tbody></table>
<div class="callout"><i class="ph ph-warning-circle" aria-hidden="true"></i><p class="body-6">The deadline calculator only knows the national holidays no region can replace. Give regional and local holidays with <code>--holiday YYYY-MM-DD</code>, or treat its date as the earliest possible one: a missing holiday can only make it too early, never too late.</p></div>
<p>Sources for every rate and rule: <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/docs/rules/calc.md">docs/rules/calc.md</a>.</p>"""),
            ("commands", "All commands", """
<table><thead><tr><th>Command</th><th>What it does</th></tr></thead><tbody>
<tr><td><code>/setup [lang] [lawyer|client]</code></td><td>Output language and audience</td></tr>
<tr><td><code>/compile es [--limit N] [--rank R]</code></td><td>Compile laws into Obsidian notes with summaries and concept links</td></tr>
<tr><td><code>/index [--country X] [--raw-only] [--keyword-only] [--rebuild]</code></td><td>Build or update the search index; <code>--keyword-only</code> rebuilds only the keyword index, <code>--rebuild</code> re-embeds everything</td></tr>
<tr><td><code>/search &lt;query&gt; [--country X]</code></td><td>Keyword and vector search with citations, no model in the loop</td></tr>
<tr><td><code>/qa &lt;question&gt; [--arguments]</code></td><td>Answer with citations; <code>--arguments</code> adds the arguments for and against from case law</td></tr>
<tr><td><code>/review-contract &lt;pdf&gt; [--force]</code></td><td>Check a contract and write a highlighted copy</td></tr>
<tr><td><code>/contract-qa &lt;pdf&gt; &lt;question&gt;</code></td><td>Follow-up questions about a reviewed contract</td></tr>
<tr><td><code>/draft-letter &lt;pdf&gt; [--findings 1,3] [--ca]</code></td><td>Draft the tenant's letter to the landlord from a reviewed contract</td></tr>
<tr><td><code>/caselaw &lt;question&gt;</code> · <code>add</code> · <code>show</code> · <code>list</code></td><td>Look up judgments on CENDOJ and answer citing their legal grounds</td></tr>
<tr><td><code>/calc &lt;request&gt;</code></td><td>Run a legal calculator</td></tr>
<tr><td><code>/lint</code></td><td>Check the knowledge base for broken links and orphans</td></tr>
</tbody></table>"""),
            ("countries", "Add a country", """
<p>Laws come from <a href="https://github.com/legalize-dev">legalize-dev</a>, one repository per country. To add one (France as an example):</p>
<pre><code>git submodule add https://github.com/legalize-dev/legalize-fr.git legalize-fr
/compile fr --limit 20
/index --country fr</code></pre>
<p>Only Spain has been indexed and tested so far. Lease checks and calculators are written for Spanish law and do not apply to other countries.</p>"""),
            ("accuracy", "How accurate it is", """
<p>Search is measured on 71 Spanish questions whose answer (law and article) is checked against the current text, on the full Spain index (685,216 pieces), with keyword and multilingual vector search combined (v0.5.0) and no model in the loop.</p>
<table><thead><tr><th>Found in the first</th><th>1 result</th><th>5 results</th><th>10 results</th></tr></thead><tbody>
<tr><td>Right law</td><td>44%</td><td>72%</td><td>78%</td></tr>
<tr><td>Right article</td><td>31%</td><td>56%</td><td>66%</td></tr>
</tbody></table>
<p>So the right article is in the first ten results for about two questions in three, and first for about one in three. Search is weakest on civil law (right article first 9% of the time): the Código Civil competes with many regional and sectoral laws that use the same words. This is why <code>/qa</code> reads several results before it answers, and why you should open every cited article.</p>
<p>The lease checks are measured on 32 synthetic leases, 12 of them written blind from the specification: 100% precision (every flag right) and 100% recall (every problem found, 23 of 23).</p>
<div class="callout"><i class="ph ph-warning-circle" aria-hidden="true"></i><p class="body-6">Limits: no lawyer has reviewed the 71 questions yet, the in-force and rank preference was chosen while looking at them (about +2 points), all test leases are synthetic and the rules were corrected against them, and answers from <code>/qa</code> are not scored yet. Method, per-area scores and how to rerun: <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/eval/README.md">eval/README.md</a>.</p></div>"""),
            ("verify", "Check an answer", """
<ol>
<li>Open every cited law with its official link and read the article itself. Check it says what the answer says.</li>
<li>Check the status and last updated date shown with each law. A repealed law or an old consolidated text can be wrong today.</li>
<li>Check regional law where the facts are tied to a region.</li>
<li>For a calculation, check every input and the warnings under “Check:”.</li>
<li>Note when and for what you used the tool, and tell your client when automated tools were involved.</li>
</ol>
<p>This follows the Spanish bar council's 2026 guidance on AI: an aid under human supervision, every output checked against reliable legal sources, full responsibility with the professional.</p>"""),
            ("troubleshooting", "Troubleshooting", """
<table><thead><tr><th>Message</th><th>What to do</th></tr></thead><tbody>
<tr><td><code>Index not found. Run /index first.</code></td><td>Build or download the index</td></tr>
<tr><td><code>legalize-es/... not found</code></td><td><code>git submodule update --init --recursive</code></td></tr>
<tr><td><code>Checksum mismatch</code> when fetching</td><td>Run the fetch again; the download was damaged</td></tr>
<tr><td><code>No keyword index</code>, or <code>The keyword index ... is incomplete or damaged</code></td><td><code>uv run python -m src.indexer.embed --keyword-only</code></td></tr>
<tr><td><code>... was built with the old English embedding model</code></td><td><code>uv run python -m src.indexer.fetch --force</code>, or <code>--rebuild</code></td></tr>
<tr><td><code>The contract changed since it was read</code></td><td>Run <code>/review-contract</code> again</td></tr>
<tr><td>A scanned PDF gives no passages</td><td>Only PDFs with a text layer work</td></tr>
</tbody></table>"""),
        ],
    },
    "es": {
        "title": "Documentación · Your AI Lawyer",
        "description": ("Cómo instalar Your AI Lawyer, construir o descargar el índice, hacer consultas con citas, "
                        "revisar un contrato, redactar una carta al arrendador, buscar jurisprudencia, usar las reglas de "
                        "alquiler y las calculadoras legales, y comprobar los resultados."),
        "h1": "Documentación",
        "intro": ("Todo lo necesario para instalar Your AI Lawyer, obtener respuestas citadas al artículo, revisar un "
                  "contrato, redactar una carta al arrendador, buscar jurisprudencia y usar las calculadoras. Los comandos se escriben en Claude Code salvo los que empiezan "
                  "por <code>uv</code> o <code>git</code>, que van en una terminal."),
        "sections": [
            ("install", "Instalación", """
<h3>Con un comando</h3>
<pre><code>curl -fsSL https://arnabdeypolimi.github.io/your-ai-lawyer/install.sh | bash</code></pre>
<p>Comprueba git, uv y Claude Code (y ofrece instalar uv), clona el repositorio en <code>~/your-ai-lawyer</code>, descarga las leyes españolas, instala las dependencias y descarga el índice ya hecho cuando esté publicado. <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/docs/install.sh">Lee el script</a> antes de ejecutarlo. Ajustes: <code>YAL_DIR</code> (carpeta), <code>YAL_INDEX=build</code> (construir el índice en local) o <code>YAL_INDEX=skip</code>, <code>YAL_LAWS=skip</code>.</p>
<p>O deja que tu propio Claude Code lo haga, paso a paso, pidiendo permiso antes de cada comando:</p>
<pre><code>claude "Instala Your AI Lawyer: clona https://github.com/arnabdeypolimi/your-ai-lawyer en ~/your-ai-lawyer y sigue su docs/getting-started.es.md"</code></pre>
<h3>Paso a paso</h3>
<p>Necesitas macOS o Linux (Windows mediante WSL), <a href="https://git-scm.com/downloads">git</a>, <a href="https://docs.astral.sh/uv/">uv</a> y <a href="https://claude.com/claude-code">Claude Code</a> con sesión iniciada. No hace falta clave de API. Calcula unos 10 GB de disco: menos de 1 GB de leyes españolas y unos 9 GB de índice, y unos 15 GB libres mientras se descarga un índice ya hecho.</p>
<ol>
<li>Descarga el código e instala sus dependencias:
<pre><code>git clone https://github.com/arnabdeypolimi/your-ai-lawyer.git
cd your-ai-lawyer
uv sync</code></pre></li>
<li>Descarga las leyes. España viene como submódulo de git:
<pre><code>git submodule update --init --recursive</code></pre></li>
<li>Abre Claude Code en la carpeta:
<pre><code>claude</code></pre></li>
</ol>"""),
            ("index", "Construir o descargar el índice", """
<p>El índice contiene cada artículo de cada ley, unos 685.000 fragmentos para España, en dos partes: vectores de un modelo multilingüe local (unos 470 MB, se descarga una vez de Hugging Face) y un índice de palabras clave. La búsqueda combina ambos.</p>
<h3>Descargar un índice ya hecho</h3>
<pre><code>uv run python -m src.indexer.fetch</code></pre>
<p>Descarga el índice de la última versión en partes de menos de 2 GB, comprueba cada suma SHA-256 y lo descomprime en <code>data/chroma/</code> y <code>knowledge/</code>. Si ya tienes un índice, se detiene; <code>--force</code> mueve el anterior a <code>data/chroma.old-&lt;fecha&gt;</code>. Nunca sobrescribe tus notas.</p>
<h3>Construirlo tú</h3>
<pre><code>/index</code></pre>
<p>O desde una terminal, <code>uv run python -m src.indexer.embed --country es --raw-only</code>. Tarda unas cinco horas en la CPU de un portátil.</p>
<h3>Actualizar desde una versión anterior</h3>
<p>Después de <code>git pull &amp;&amp; uv sync</code>, reconstruye el índice de palabras clave (unos 2 minutos):</p>
<pre><code>uv run python -m src.indexer.embed --keyword-only</code></pre>
<p>Un índice anterior a la v0.5.0 usa además el antiguo modelo de vectores solo en inglés, y <code>/index</code> se niega a ampliarlo. Sustitúyelo con <code>uv run python -m src.indexer.fetch --force</code>, o recalcúlalo con <code>uv run python -m src.indexer.embed --rebuild</code> (unas cinco horas).</p>"""),
            ("setup", "Idioma y público", """
<pre><code>/setup es client</code></pre>
<p>El código de idioma fija el idioma de las respuestas y las notas: <code>en</code>, <code>es</code>, <code>ca</code>, <code>fr</code>, <code>it</code>, <code>de</code> o <code>pt</code>. El público es <code>lawyer</code> (registro jurídico, citas en línea, por defecto) o <code>client</code> (lenguaje llano: qué significa, qué hacer, cuándo acudir a un abogado, fuentes al final).</p>"""),
            ("ask", "Hacer una consulta", """
<pre><code>/qa ¿Cuánto puede pedir el casero de fianza en un alquiler de vivienda?</code></pre>
<p>Claude busca en el índice, lee los artículos que encajan y responde con citas como <code>[BOE-A-1994-26003, Art. 36]</code>. Cada fuente muestra su estado (vigente, derogada) y la fecha de su última actualización, con enlace al texto oficial. Para buscar sin modelo de por medio:</p>
<pre><code>/search derecho a la vivienda --country es --n 10</code></pre>
<p>Los resultados salen del mejor al peor. La puntuación de cada uno es de fusión de rangos (entre 0,005 y 0,035 aprox.), no un porcentaje: compárala solo dentro de una misma lista. Escribe las búsquedas en el idioma de las leyes (español para España): el índice de palabras clave busca palabras en español, y los vectores multilingües solo compensan en parte una pregunta en otro idioma.</p>"""),
            ("review", "Revisar un contrato", """
<pre><code>/review-contract ~/Downloads/contrato-alquiler.pdf
/contract-qa ~/Downloads/contrato-alquiler.pdf ¿Me tienen que devolver la fianza con intereses?</code></pre>
<p>Para <code>&lt;nombre&gt;.pdf</code> obtienes:</p>
<table><thead><tr><th>Archivo</th><th>Contenido</th></tr></thead><tbody>
<tr><td><code>&lt;nombre&gt;.reviewed.pdf</code></td><td>Una copia con un resaltado por hallazgo (rojo alta, naranja media, amarillo baja confianza), cada uno con su explicación y su cita, y una nota de resumen en la página 1</td></tr>
<tr><td><code>&lt;nombre&gt;.summary.md</code></td><td>Solo en modo <code>client</code>: un resumen en lenguaje llano</td></tr>
<tr><td><code>&lt;nombre&gt;.review/findings.json</code></td><td>Los hallazgos, las cláusulas que faltan y los temas que el índice no cubre</td></tr>
<tr><td><code>&lt;nombre&gt;.review/passages.txt</code></td><td>El contrato dividido en pasajes numerados, a los que remiten los hallazgos</td></tr>
</tbody></table>
<p>Cada cita se comprueba contra el índice antes de escribir el PDF; una ley o artículo desconocido detiene la ejecución. Tu contrato nunca se modifica. Solo funcionan PDF con capa de texto; no hay OCR. Guarda los contratos fuera de la carpeta del repositorio para que nunca acaben en un commit.</p>"""),
            ("letter", "Redactar una carta al arrendador", """
<pre><code>/draft-letter ~/Downloads/contrato-alquiler.pdf</code></pre>
<p>Después de una revisión, escribe <code>&lt;nombre&gt;.letter.md</code> y <code>&lt;nombre&gt;.letter.pdf</code>: una carta del inquilino al arrendador o a la empresa que alquila, en el idioma del contrato (castellano o catalán; <code>--ca</code> fuerza el catalán). Con <code>--findings 1,3</code> se reclaman solo algunos hallazgos.</p>
<p>La carta sigue la forma en que un abogado redacta un requerimiento previo en España: remitente y destinatario, el contrato, hechos numerados, y después cada cláusula discutida citada con el motivo, el fundamento legal y lo que se pide, una propuesta concreta y una invitación a negociar con 30 días para responder. Desde abril de 2025 una demanda civil solo se admite tras un intento de negociación (Ley Orgánica 1/2025, arts. 5, 7 y 10), y un simple requerimiento con amenaza de demanda no lo es, así que una carta sin propuesta se rechaza.</p>
<table><thead><tr><th>Regla</th><th>Por qué</th></tr></thead><tbody>
<tr><td>Cada reclamación es un hallazgo de la revisión; los amarillos (confianza baja) no se pueden reclamar</td><td>Una carta afirma; un punto débil es para mirarlo, no para enviarlo</td></tr>
<tr><td>El texto de la cláusula y las citas se copian de la revisión, y las leyes se nombran por su título oficial</td><td>Nada se vuelve a escribir, así que nada se cita mal</td></tr>
<tr><td>Un artículo o una sentencia que aparezca en cualquier otra parte del texto tiene que estar citado en ese hallazgo</td><td>Ninguna autoridad que la revisión no haya comprobado</td></tr>
<tr><td>Los nombres, documentos, direcciones y fechas que el contrato no indica se dejan en blanco</td><td>Nunca se inventan</td></tr>
</tbody></table>
<div class="callout"><i class="ph ph-warning-circle" aria-hidden="true"></i><p class="body-6">Es un borrador para que lo lea un abogado, no una carta lista para enviar. El comando también indica cómo enviarla (burofax con certificación de texto y acuse de recibo, uno por cada arrendador firmante) y los plazos que siguen.</p></div>
<p>Para cambiar la redacción, pídeselo a Claude: edita <code>letter.json</code> y vuelve a escribir los dos archivos. Fuentes y reglas: <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/docs/rules/letter.md">docs/rules/letter.md</a>.</p>"""),
            ("caselaw", "Buscar jurisprudencia", """
<pre><code>/caselaw ¿Vale un burofax que el inquilino no recoge?
/qa ¿Puede el casero quedarse la fianza por el desgaste normal del piso? --arguments</code></pre>
<p><code>/caselaw</code> busca primero en tu biblioteca local de sentencias. Si allí nada responde a la pregunta, hace <strong>una</strong> búsqueda en el <a href="https://www.poderjudicial.es/search/indexAN.jsp">CENDOJ</a>, la base de datos pública del Poder Judicial, te muestra los resultados y añade hasta tres sentencias que eliges. Cada una se divide en encabezamiento, hechos, fundamentos jurídicos numerados y fallo, con el resultado y las leyes que cita. La respuesta cita el fundamento, como <code>[STS 2462/2022, FJ 3]</code> (FJ 3 es el fundamento TERCERO), y cada cita se comprueba contra la biblioteca antes de que la veas.</p>
<p><code>/qa --arguments</code> hace la misma búsqueda y expone los argumentos a favor y en contra, con la línea jurisprudencial: primero el Tribunal Supremo, y un tribunal inferior solo para mostrar una línea contraria.</p>
<table><thead><tr><th>Comando</th><th>Qué hace</th></tr></thead><tbody>
<tr><td><code>/caselaw add &lt;ROJ o pdf&gt;</code></td><td>Añade una sentencia por su ROJ (<code>STS 6063/2025</code>) o desde un PDF descargado del CENDOJ</td></tr>
<tr><td><code>/caselaw show &lt;ROJ&gt; [FJ N]</code></td><td>Lee una sentencia, o uno de sus fundamentos jurídicos</td></tr>
<tr><td><code>/caselaw list</code></td><td>Las sentencias de tu biblioteca, con tribunal, fecha y resultado</td></tr>
</tbody></table>
<p>Las búsquedas necesitan un navegador sin ventana, porque el CENDOJ rechaza las peticiones que no vienen de uno. Instálalo una vez (unos 100 MB):</p>
<pre><code>uv sync --extra caselaw &amp;&amp; uv run playwright install chromium</code></pre>
<div class="callout"><i class="ph ph-warning-circle" aria-hidden="true"></i><p class="body-6">El CENDOJ permite la consulta pero prohíbe la descarga masiva, así que solo se busca cuando lo pides: una búsqueda por pregunta, tres sentencias como máximo, al menos 3 segundos entre peticiones y nunca una segunda página de resultados. Si el CENDOJ rechaza una petición o pide un CAPTCHA, el comando se detiene y te da el enlace para abrirlo en tu navegador; descarga allí el PDF y añádelo con <code>/caselaw add</code>. Las sentencias se quedan en <code>data/cases/</code>, en tu ordenador, y nunca se publican con el índice.</p></div>
<p>La revisión de un contrato puede citar una sentencia junto a la ley, pero nunca como único apoyo de un hallazgo de confianza alta. Mira la fecha de cada sentencia: resoluciones posteriores o cambios en la ley pueden haber movido el criterio.</p>"""),
            ("rules", "Reglas de alquiler", """
<p>En un arrendamiento de vivienda español se aplican reglas fijas antes de la revisión de Claude. Leen los datos de abajo y aplican la redacción de la LAU (<a href="https://www.boe.es/buscar/act.php?id=BOE-A-1994-26003">Ley 29/1994</a>) vigente en la fecha de firma. Un dato que no pueden leer aparece como «no comprobado», nunca se supone.</p>
<table><thead><tr><th>Regla</th><th>Artículo</th><th>Se activa cuando</th></tr></thead><tbody>
<tr><td>Fianza</td><td>36.1</td><td>Fianza en metálico superior a una mensualidad</td></tr>
<tr><td>Garantía adicional</td><td>36.5</td><td>Las garantías además de la fianza superan dos mensualidades (contratos de hasta 5 años, 7 con arrendador persona jurídica, firmados desde el 6 de marzo de 2019)</td></tr>
<tr><td>Gastos de gestión</td><td>20.1</td><td>Gastos de gestión inmobiliaria o formalización a cargo del inquilino (cualquier arrendador desde el 26 de mayo de 2023; personas jurídicas desde el 6 de marzo de 2019)</td></tr>
<tr><td>Renta anticipada</td><td>17.2</td><td>Se exige más de una mensualidad por adelantado</td></tr>
<tr><td>Renuncia a la prórroga</td><td>6, 9.1</td><td>El inquilino renuncia a la prórroga anual de un contrato más corto que el mínimo legal</td></tr>
<tr><td>Desistimiento</td><td>11</td><td>Penalización de todas las rentas pendientes o de más de una mensualidad por año restante; preaviso de más de 30 días</td></tr>
<tr><td>Actualización de renta</td><td>18.1</td><td>Actualización por encima de la variación del IPC</td></tr>
</tbody></table>
<p>Datos que leen: uso (vivienda u otro), renta mensual, fianza, garantías, duración, pago anticipado, fecha de firma y tipo de arrendador. Los contratos de uso distinto y de temporada se omiten. Especificación completa con enlaces al BOE: <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/docs/rules/lau.md">docs/rules/lau.md</a>.</p>"""),
            ("calc", "Calculadoras", """
<pre><code>/calc plazo de 20 días hábiles desde una notificación del 25 de julio de 2025</code></pre>
<table><thead><tr><th>Calculadora</th><th>Ley</th></tr></thead><tbody>
<tr><td>Devolución tardía de la fianza, con interés legal desde un mes después de la entrega de llaves</td><td>LAU art. 36.4</td></tr>
<tr><td>Interés legal de una deuda, al tipo de cada año según las leyes de presupuestos</td><td>Código Civil art. 1108</td></tr>
<tr><td>Actualización de renta con el tope del IPC, los topes temporales de 2022 a 2024 y el índice de referencia del INE</td><td>LAU art. 18, RDL 6/2022 art. 46, LAU DA 11</td></tr>
<tr><td>Indemnización por despido improcedente (33 días, o 45/33 para servicios anteriores a 2012) y objetivo (20 días)</td><td>Estatuto de los Trabajadores arts. 53, 56, DT 11ª</td></tr>
<tr><td>Plazos civiles, procesales y administrativos</td><td>CC art. 5, LEC arts. 130, 133, Ley 39/2015 art. 30</td></tr>
</tbody></table>
<div class="callout"><i class="ph ph-warning-circle" aria-hidden="true"></i><p class="body-6">La calculadora de plazos solo conoce las fiestas nacionales que ninguna comunidad puede sustituir. Indica las autonómicas y locales con <code>--holiday AAAA-MM-DD</code>, o toma su fecha como la más temprana posible: una fiesta que falte solo puede adelantar la fecha, nunca retrasarla.</p></div>
<p>Fuentes de cada tipo y regla: <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/docs/rules/calc.md">docs/rules/calc.md</a>.</p>"""),
            ("commands", "Todos los comandos", """
<table><thead><tr><th>Comando</th><th>Qué hace</th></tr></thead><tbody>
<tr><td><code>/setup [idioma] [lawyer|client]</code></td><td>Idioma de salida y público</td></tr>
<tr><td><code>/compile es [--limit N] [--rank R]</code></td><td>Compila leyes en notas de Obsidian con resúmenes y enlaces a conceptos</td></tr>
<tr><td><code>/index [--country X] [--raw-only] [--keyword-only] [--rebuild]</code></td><td>Construye o actualiza el índice de búsqueda; <code>--keyword-only</code> reconstruye solo el de palabras clave, <code>--rebuild</code> recalcula todos los vectores</td></tr>
<tr><td><code>/search &lt;consulta&gt; [--country X]</code></td><td>Búsqueda por palabras clave y vectorial con citas, sin modelo</td></tr>
<tr><td><code>/qa &lt;pregunta&gt; [--arguments]</code></td><td>Respuesta con citas; <code>--arguments</code> añade los argumentos a favor y en contra según la jurisprudencia</td></tr>
<tr><td><code>/review-contract &lt;pdf&gt; [--force]</code></td><td>Revisa un contrato y escribe una copia resaltada</td></tr>
<tr><td><code>/contract-qa &lt;pdf&gt; &lt;pregunta&gt;</code></td><td>Preguntas de seguimiento sobre un contrato revisado</td></tr>
<tr><td><code>/draft-letter &lt;pdf&gt; [--findings 1,3] [--ca]</code></td><td>Redacta la carta del inquilino al arrendador a partir de un contrato revisado</td></tr>
<tr><td><code>/caselaw &lt;pregunta&gt;</code> · <code>add</code> · <code>show</code> · <code>list</code></td><td>Busca sentencias en el CENDOJ y responde citando sus fundamentos jurídicos</td></tr>
<tr><td><code>/calc &lt;petición&gt;</code></td><td>Ejecuta una calculadora legal</td></tr>
<tr><td><code>/lint</code></td><td>Revisa la base de conocimiento: enlaces rotos y notas huérfanas</td></tr>
</tbody></table>"""),
            ("countries", "Añadir un país", """
<p>Las leyes vienen de <a href="https://github.com/legalize-dev">legalize-dev</a>, un repositorio por país. Para añadir uno (Francia como ejemplo):</p>
<pre><code>git submodule add https://github.com/legalize-dev/legalize-fr.git legalize-fr
/compile fr --limit 20
/index --country fr</code></pre>
<p>Por ahora solo España está indexada y probada. Las reglas de alquiler y las calculadoras están escritas para el derecho español y no se aplican a otros países.</p>"""),
            ("accuracy", "Qué precisión tiene", """
<p>La búsqueda se mide con 71 preguntas en español cuya respuesta (ley y artículo) se comprueba contra el texto vigente, sobre el índice completo de España (685.216 fragmentos), con la búsqueda por palabras clave y vectores multilingües combinada (v0.5.0) y sin modelo de por medio.</p>
<table><thead><tr><th>Encontrado entre los primeros</th><th>1 resultado</th><th>5 resultados</th><th>10 resultados</th></tr></thead><tbody>
<tr><td>Ley correcta</td><td>44&nbsp;%</td><td>72&nbsp;%</td><td>78&nbsp;%</td></tr>
<tr><td>Artículo correcto</td><td>31&nbsp;%</td><td>56&nbsp;%</td><td>66&nbsp;%</td></tr>
</tbody></table>
<p>Es decir, el artículo correcto está entre los diez primeros resultados en unas dos de cada tres preguntas, y en primer lugar en una de cada tres. Donde peor funciona es en derecho civil (artículo correcto en primer lugar el 9&nbsp;% de las veces): el Código Civil compite con muchas leyes autonómicas y sectoriales que usan las mismas palabras. Por eso <code>/qa</code> lee varios resultados antes de responder, y por eso conviene abrir cada artículo citado.</p>
<p>Las reglas de alquiler se miden con 32 contratos sintéticos, 12 de ellos escritos a ciegas a partir de la especificación: 100&nbsp;% de precisión (todos los avisos correctos) y 100&nbsp;% de exhaustividad (todos los problemas encontrados, 23 de 23).</p>
<div class="callout"><i class="ph ph-warning-circle" aria-hidden="true"></i><p class="body-6">Límites: ningún abogado ha revisado aún las 71 preguntas, la preferencia por leyes vigentes y de mayor rango se eligió viéndolas (unos +2 puntos), todos los contratos de prueba son sintéticos y las reglas se corrigieron con ellos, y las respuestas de <code>/qa</code> aún no se puntúan. Método, resultados por área y cómo repetirlo: <a href="https://github.com/arnabdeypolimi/your-ai-lawyer/blob/main/eval/README.md">eval/README.md</a>.</p></div>"""),
            ("verify", "Comprobar una respuesta", """
<ol>
<li>Abre cada ley citada con su enlace oficial y lee el artículo. Comprueba que dice lo que afirma la respuesta.</li>
<li>Revisa el estado y la fecha de actualización de cada ley. Una ley derogada o un texto consolidado antiguo puede no valer hoy.</li>
<li>Revisa la normativa autonómica cuando los hechos estén ligados a una comunidad.</li>
<li>En un cálculo, comprueba cada dato y las advertencias de «Check:».</li>
<li>Anota cuándo y para qué usaste la herramienta, e informa a tu cliente cuando hayan intervenido herramientas automatizadas.</li>
</ol>
<p>Sigue las pautas de 2026 de la Abogacía Española sobre IA: una función auxiliar bajo supervisión humana, cada resultado contrastado con fuentes jurídicas fiables y toda la responsabilidad en el profesional.</p>"""),
            ("troubleshooting", "Si algo falla", """
<table><thead><tr><th>Mensaje</th><th>Qué hacer</th></tr></thead><tbody>
<tr><td><code>Index not found. Run /index first.</code></td><td>Construye o descarga el índice</td></tr>
<tr><td><code>legalize-es/... not found</code></td><td><code>git submodule update --init --recursive</code></td></tr>
<tr><td><code>Checksum mismatch</code> al descargar</td><td>Repite la descarga; llegó dañada</td></tr>
<tr><td><code>No keyword index</code>, o <code>The keyword index ... is incomplete or damaged</code></td><td><code>uv run python -m src.indexer.embed --keyword-only</code></td></tr>
<tr><td><code>... was built with the old English embedding model</code></td><td><code>uv run python -m src.indexer.fetch --force</code>, o <code>--rebuild</code></td></tr>
<tr><td><code>The contract changed since it was read</code></td><td>Ejecuta <code>/review-contract</code> de nuevo</td></tr>
<tr><td>Un PDF escaneado no da pasajes</td><td>Solo funcionan PDF con capa de texto</td></tr>
</tbody></table>"""),
        ],
    },
}


def docs_page(lang: str) -> str:
    d, t = DOC[lang], T[lang]
    prefix = "../../" if lang == "es" else "../"
    toc = "".join(f'<a class="body-6" href="#{sid}">{title}</a>' for sid, title, _ in d["sections"])
    body = "".join(f'<h2 class="heading-5" id="{sid}">{title}</h2>{html}' for sid, title, html in d["sections"])
    article_ld = {
        "@context": "https://schema.org", "@type": "TechArticle", "headline": d["title"], "inLanguage": lang,
        "description": d["description"], "url": url(lang, "docs"), "dateModified": UPDATED,
        "author": {"@type": "Person", "name": "Arnab Dey", "url": "https://github.com/arnabdeypolimi"},
        "about": {"@type": "SoftwareApplication", "name": "Your AI Lawyer", "url": url(lang, "home")},
    }
    howto_ld = {
        "@context": "https://schema.org", "@type": "HowTo", "inLanguage": lang,
        "name": d["sections"][0][1] + " · Your AI Lawyer",
        "step": [{"@type": "HowToStep", "name": s[1]} for s in d["sections"][:4]],
    }
    return head(lang, "docs", d["title"], d["description"], prefix, [article_ld, howto_ld]) + nav(lang, "docs", prefix) + f"""
<main id="main">
  <div class="wrap doc">
    <nav class="toc glass" aria-label="{d['h1']}">{toc}</nav>
    <article class="doc-body">
      <h1 class="heading-2">{d['h1']}</h1>
      <p class="body-3" style="margin-top:16px">{d['intro']}</p>
      <p class="caption-5 dim updated">{t['updated']}: <time datetime="{UPDATED}">{UPDATED_TEXT[lang]}</time></p>
      {body}
    </article>
  </div>
</main>
""" + footer(lang, prefix)


def sitemap() -> str:
    entries = []
    for page in ("home", "docs"):
        for lang in ("en", "es"):
            alts = "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{url(l, page)}"/>' for l in ("en", "es"))
            alts += f'<xhtml:link rel="alternate" hreflang="x-default" href="{url("en", page)}"/>'
            entries.append(f"<url><loc>{url(lang, page)}</loc><lastmod>{UPDATED}</lastmod>{alts}</url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "\n".join(entries) + "\n</urlset>\n")


ROBOTS = f"""# Search engines and AI assistants are welcome to read and cite this site.
User-agent: *
Allow: /

User-agent: GPTBot
Allow: /
User-agent: ChatGPT-User
Allow: /
User-agent: OAI-SearchBot
Allow: /
User-agent: PerplexityBot
Allow: /
User-agent: ClaudeBot
Allow: /
User-agent: Claude-SearchBot
Allow: /
User-agent: anthropic-ai
Allow: /
User-agent: Google-Extended
Allow: /
User-agent: Bingbot
Allow: /

Sitemap: {SITE}sitemap.xml
"""


def llms() -> str:
    eu = ", ".join(EU_SOURCES["en"])
    regions = ", ".join(f"{r} ({c})" for r, c in REGIONS)
    return f"""# Your AI Lawyer

> Free, open source legal research and contract review assistant for European law. It runs inside Claude Code, indexes each country's official consolidated legislation article by article, answers legal questions with citations to the exact article, checks contracts against the law and runs legal calculations. Spain is fully indexed: {TOTAL:,} laws. MIT license. Made in the EU. Not legal advice.

Last updated: {UPDATED}

## Key facts

- Install: `{INSTALL_CMD}`, or in Claude Code: `{CLAUDE_CMD['en']}`.
- What it is: a set of Claude Code commands (/qa, /search, /review-contract, /contract-qa, /draft-letter, /caselaw, /calc, /setup, /compile, /index, /lint) over a local search index of official legislation, plus a local library of judgments looked up on demand.
- Price: free and open source (MIT). Requires a Claude Code account; no separate API key.
- Privacy: no server, account, telemetry or analytics; the vector store's telemetry is disabled in code. Laws, embeddings, the search index, contracts and annotated PDFs stay on the user's computer. The text Claude reads to answer (question, retrieved law passages, contract text under review) goes to Anthropic through the user's Claude Code session, under that account's data terms. Only when the user looks up case law, the search words and filters, and the judgment requested, go to CENDOJ (poderjudicial.es); the contract never does.
- Open source: MIT license; the parser, rules, calculators and Claude's command instructions are all in the repository.
- Coverage, indexed and tested: Spain, {NATIONAL:,} national laws from the BOE plus the laws of all 17 autonomous communities: {regions}. Total {TOTAL:,} laws; 336,659 articles and 86,074 dispositions indexed individually.
- Coverage, source available but not yet tested: {eu} (EU member states published by legalize-dev). EU regulations and directives (EUR-Lex) are not indexed.
- Citations: every answer cites the law identifier and article, e.g. [BOE-A-1994-26003, Art. 36], with the law's in-force status, last-updated date and a link to the official BOE text. Contract review citations are checked against the index before the annotated PDF is written.
- Lease checks (Spanish residential leases, Ley 29/1994 de Arrendamientos Urbanos): deposit above one month (art. 36.1), extra guarantees above two months (art. 36.5), agency fees on the tenant (art. 20.1), more than one month's rent in advance (art. 17.2), waiver of the mandatory extension (arts. 6, 9.1), early-termination penalty above the limit (art. 11), rent update above the IPC (art. 18.1). Each applies the wording in force on the signing date.
- Draft letter: /draft-letter turns a contract review into a draft letter from the tenant to the landlord (Spanish or Catalan, Markdown and PDF): each disputed clause quoted with its legal basis and request, a concrete proposal and an invitation to negotiate with 30 days to answer, as Ley Orgánica 1/2025 (arts. 5, 7, 10) asks before a civil claim. It can only claim medium and high confidence findings of the review, with the citations the review checked. It is a draft for a lawyer to read.
- Case law: /caselaw searches the local case library and, when it has nothing relevant, runs one search on CENDOJ (the Spanish judiciary's public database), adds up to 3 judgments the user chooses and answers citing the judgment and legal ground ([STS 2462/2022, FJ 3]), each checked against the library first. /qa --arguments gives the arguments for and against with the line of authority. No bulk download (CENDOJ forbids it): one search per question, at least 3 seconds between requests, stop on refusal or CAPTCHA. Judgments stay local in data/cases/ and are never published with the prebuilt index.
- Calculators: deposit return with interest (LAU 36.4), legal interest (Código Civil 1108), rent update (LAU 18, RDL 6/2022 art. 46), dismissal compensation (Estatuto de los Trabajadores 53, 56, DT 11ª), deadlines (CC 5, LEC 130/133, Ley 39/2015 art. 30).
- Languages: answers in English, Spanish, Catalan, French, Italian, German, Portuguese. Plain-language mode for non-lawyers.
- Compared with commercial legal AI platforms (Lexroom, Harvey, vLex Vincent AI, Maite.ai, Lefebvre GenIA-L): those are cloud services sold per user with large case law databases and general drafting; Your AI Lawyer is free, open source, indexes legislation, looks up case law on CENDOJ only on request, drafts a tenant's letter to the landlord, keeps the index and judgments locally and checks citations before output. Comparison based on each vendor's public pages, accessed {COMPARED}.
- Not for: advice on a particular case, a full case law database (judgments are looked up per question, at most 3), laws outside the index.

## Pages

- [Home (English)]({url('en', 'home')})
- [Inicio (español)]({url('es', 'home')})
- [Documentation]({url('en', 'docs')})
- [Documentación]({url('es', 'docs')})
- [Source code]({REPO})
- [Lease check specification]({REPO}/blob/main/docs/rules/lau.md)
- [Calculator specification]({REPO}/blob/main/docs/rules/calc.md)
- [Law sources: legalize-dev](https://github.com/legalize-dev)
"""


def main() -> None:
    outputs = {
        DOCS / "index.html": home_page("en"),
        DOCS / "es" / "index.html": home_page("es"),
        DOCS / "documentation" / "index.html": docs_page("en"),
        DOCS / "es" / "documentation" / "index.html": docs_page("es"),
        DOCS / "sitemap.xml": sitemap(),
        DOCS / "robots.txt": ROBOTS,
        DOCS / "llms.txt": llms(),
    }
    for path, text in outputs.items():
        if path.suffix == ".html":
            text = inline_icons(text)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
