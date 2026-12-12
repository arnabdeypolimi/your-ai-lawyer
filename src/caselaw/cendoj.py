"""On-demand lookup of Spanish judgments on CENDOJ (poderjudicial.es).

CENDOJ's legal notice allows consulting judgments but forbids bulk download and building databases,
so this module only ever runs one search, or fetches one judgment, because the user asked for it:
- at most MAX_RESULTS hits per search, never a loop over pages or over the hits;
- at least MIN_INTERVAL seconds between requests, also across separate runs (a stamp file);
- a fetched judgment is cached in data/cases/ and never downloaded again;
- a refusal (HTTP 403/429) or a CAPTCHA stops the lookup with the link to open in a browser.
  A CAPTCHA is never solved or bypassed.

CENDOJ refuses clients that are not browsers, so requests go through a headless Chromium
(Playwright, optional extra: `uv sync --extra caselaw && uv run playwright install chromium`).
The browser sits behind a small transport interface so tests run on recorded responses.
"""

import argparse
import base64
import html
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import urlencode

try:
    import fcntl
except ImportError:  # Windows: no lock, the stamp alone spaces requests of one run
    fcntl = None

ROOT = Path(__file__).parents[2]
CASES_DIR = ROOT / "data" / "cases"
BASE = "https://www.poderjudicial.es"
SEARCH_PAGE = f"{BASE}/search/indexAN.jsp"
SEARCH_PATH = "/search/search.action"
MAX_RESULTS = 10
PAGE_SIZE = 10  # the form accepts 10, 20, 30 or 50; never more than MAX_RESULTS
MIN_INTERVAL = 3.0  # seconds between two requests to CENDOJ
STAMP_FILE = ".last_request"
LAST_SEARCH = ".last_search.json"  # hits of recent searches, so `fetch_roj` needs no second search
MAX_REMEMBERED = 50
TIMEOUT_MS = 45000  # per browser call
INSTALL_HINT = "uv sync --extra caselaw && uv run playwright install chromium"

# Values of the search form's TIPOORGANOPUB select (court and chamber).
COURTS = {
    "ts": "11|12|13|14|15|16",
    "ts-civil": "11",
    "ts-penal": "12",
    "ts-contencioso": "13",
    "ts-social": "14",
    "an": "22|2264|23|24|25|26|27|28|29",
    "tsj": "31|31201202|33|34",
    "tsj-civil-penal": "31",
    "tsj-contencioso": "33",
    "tsj-social": "34",
    "ap": "37",
    "jpi": "42",
}
JURISDICTIONS = {"civil": "CIVIL", "penal": "PENAL", "contencioso": "CONTENCIOSO", "social": "SOCIAL"}

_DOC_URL = re.compile(r"^https://www\.poderjudicial\.es/search/AN/openDocument/([0-9a-f]{32})/(\d{8})$")
_CAPTCHA = re.compile(r"captcha", re.I)


class CendojError(RuntimeError):
    """CENDOJ did not answer as expected; the message says what to do."""


class Transport(Protocol):
    def post(self, path: str, body: str) -> tuple[int, str, str]: ...
    def get_bytes(self, url: str) -> tuple[int, str, bytes]: ...


@dataclass
class Hit:
    roj: str
    ecli: str
    title: str
    date: str  # YYYY-MM-DD
    resolution: str
    municipality: str
    ponente: str
    appeal: str
    summary: str
    url: str


def build_query(text: str = "", *, court: str | None = None, jurisdiction: str | None = None,
                date_from: str | None = None, date_to: str | None = None, roj: str | None = None) -> str:
    """Form body for one search (one page of PAGE_SIZE hits), newest first. Dates are YYYY-MM-DD.

    The form only accepts page sizes of 10, 20, 30 or 50, and sends select values wrapped in
    pipes ("|11|", "|CIVIL|"); anything else gets "La búsqueda no es válida".
    """
    if not (text.strip() or roj):
        raise ValueError("give search text or a ROJ")
    fields: list[tuple[str, str]] = [
        ("action", "query"), ("sort", "IN_FECHARESOLUCION:decreasing"),
        ("recordsPerPage", str(PAGE_SIZE)), ("databasematch", "AN"), ("start", "1"),
    ]
    if text.strip():
        fields.append(("TEXT", text.strip()))
    if roj:
        fields.append(("ROJ", " ".join(roj.split()).upper()))
    if court:
        if court not in COURTS:
            raise ValueError(f"unknown court {court!r}; one of: {', '.join(COURTS)}")
        fields.append(("TIPOORGANOPUB", f"|{COURTS[court]}|"))
    if jurisdiction:
        if jurisdiction not in JURISDICTIONS:
            raise ValueError(f"unknown jurisdiction {jurisdiction!r}; one of: {', '.join(JURISDICTIONS)}")
        fields.append(("JURISDICCION", f"|{JURISDICTIONS[jurisdiction]}|"))
    for name, value in (("FECHARESOLUCIONDESDE", date_from), ("FECHARESOLUCIONHASTA", date_to)):
        if value:
            y, m, d = _iso_date(value)
            fields.append((name, f"{d}/{m}/{y}"))
    return urlencode(fields)


def _iso_date(value: str) -> tuple[str, str, str]:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", value)
    if not m:
        raise ValueError(f"date must be YYYY-MM-DD: {value!r}")
    return m.group(1), m.group(2), m.group(3)


def _text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def _field(block: str, label: str) -> str:
    m = re.search(rf"<li>\s*{label}\s*<b>(.*?)</b>", block, re.S)
    return _text(m.group(1)) if m else ""


def parse_results(page: str) -> tuple[int, list[Hit]]:
    """(total hits CENDOJ reports, hits on this page) from a search.action response."""
    if "La búsqueda no es válida" in page:
        raise CendojError("CENDOJ rejected the search as invalid; its search form may have changed.")
    if 'class="row searchresults"' not in page and "data-totalhits" not in page:
        if _CAPTCHA.search(page):
            raise CendojError(f"CENDOJ asked for a CAPTCHA. Search in your browser instead: {SEARCH_PAGE}")
        raise CendojError("CENDOJ returned a page without search results; its format may have changed.")
    total = re.search(r'data-totalhits="(\d+)"', page)
    hits = []
    for block in page.split('<div class="row searchresult doc"')[1:]:
        link = re.search(r'<a href="(https://www\.poderjudicial\.es/search/AN/openDocument/[^"]+)"[^>]*'
                         r'data-roj="([^"]*)"[^>]*data-fechares="(\d{8})"[^>]*>(.*?)</a>', block, re.S)
        if not link:
            continue
        url, roj, fecha, title = link.groups()
        ecli = re.search(r"<b>(ECLI:[^<]+)</b>", block)
        summary = re.search(r'<div class="summary"[^>]*>(.*?)</div>', block, re.S)
        hits.append(Hit(
            roj=html.unescape(roj), ecli=ecli.group(1).strip() if ecli else "", title=_text(title),
            date=f"{fecha[:4]}-{fecha[4:6]}-{fecha[6:]}",
            resolution=_field(block, r"N&ordm; de Resoluci&oacute;n:"),
            municipality=_field(block, "Municipio:"), ponente=_field(block, "Ponente:"),
            appeal=_field(block, r"N&ordm; Recurso:"),
            summary=re.sub(r"^Resumen Automático:\s*", "", _text(summary.group(1))) if summary else "",
            url=url))
    return (int(total.group(1)) if total else len(hits)), hits


def pdf_url(doc_url: str) -> str:
    """The PDF behind a judgment's openDocument page."""
    m = _DOC_URL.match(doc_url)
    if not m:
        raise ValueError(f"not a CENDOJ document link: {doc_url}")
    ref, optimize = m.groups()
    return (f"{BASE}/search/contenidos.action?action=accessToPDF&publicinterface=true&tab=AN"
            f"&reference={ref}&encode=true&optimize={optimize}&databasematch=AN")


def case_slug(roj: str) -> str:
    """File name stem for a ROJ, as CENDOJ names its PDFs: 'STS 4404/2026' -> 'STS_4404_2026'."""
    slug = re.sub(r"[^A-Za-z0-9]+", "_", roj.upper()).strip("_")  # "sts 1/2026" is "STS 1/2026"
    if not slug:
        raise ValueError(f"bad ROJ: {roj!r}")
    return slug


def wait_turn(cases_dir: Path = CASES_DIR, clock=time.time, sleep=time.sleep) -> None:
    """Wait until MIN_INTERVAL after the last request to CENDOJ (by any run), then stamp this one.

    The read, wait and write happen under an exclusive lock, so two runs started together still
    send their requests MIN_INTERVAL apart."""
    cases_dir.mkdir(parents=True, exist_ok=True)
    stamp = cases_dir / STAMP_FILE
    with open(cases_dir / f"{STAMP_FILE}.lock", "a") as lock:
        if fcntl is not None:
            fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            last = float(stamp.read_text())
        except (FileNotFoundError, ValueError):
            last = 0.0
        wait = last + MIN_INTERVAL - clock()
        if wait > 0:
            sleep(min(wait, MIN_INTERVAL))
        stamp.write_text(str(clock()))


def _check_status(status: int, url: str) -> None:
    if status in (401, 403, 429):
        raise CendojError(f"CENDOJ refused the request (HTTP {status}). Stopped; open it in your browser: {url}")
    if status != 200:
        raise CendojError(f"CENDOJ answered HTTP {status} for {url}")


class Client:
    """Searches and fetches through a transport, with the rate limit and the cache."""

    def __init__(self, transport: Transport, cases_dir: Path = CASES_DIR, clock=time.time, sleep=time.sleep):
        self.transport = transport
        self.cases_dir = cases_dir
        self.clock, self.sleep = clock, sleep

    def _wait_turn(self) -> None:
        wait_turn(self.cases_dir, self.clock, self.sleep)

    def search(self, text: str = "", n: int = MAX_RESULTS, **filters) -> tuple[int, list[Hit]]:
        """One request: the first page of hits, newest first, at most n (and MAX_RESULTS) of them."""
        body = build_query(text, **filters)
        self._wait_turn()
        status, _, page = self.transport.post(SEARCH_PATH, body)
        _check_status(status, SEARCH_PAGE)
        total, hits = parse_results(page)
        self._remember(hits)
        return total, hits[:max(1, min(n, MAX_RESULTS))]

    def _remember(self, hits: list[Hit]) -> None:
        """Keep the hits of recent searches, so adding one of them makes no second search."""
        if not hits:
            return
        known = {_roj_key(h["roj"]): h for h in self._remembered()}
        for h in hits:
            known.pop(_roj_key(h.roj), None)
            known[_roj_key(h.roj)] = asdict(h)
        self.cases_dir.mkdir(parents=True, exist_ok=True)
        (self.cases_dir / LAST_SEARCH).write_text(
            json.dumps(list(known.values())[-MAX_REMEMBERED:], ensure_ascii=False, indent=1))

    def _remembered(self) -> list[dict]:
        try:
            data = json.loads((self.cases_dir / LAST_SEARCH).read_text())
            return [h for h in data if isinstance(h, dict) and h.get("roj")]
        except (FileNotFoundError, ValueError, TypeError):
            return []

    def remembered(self, roj: str) -> Hit | None:
        """The hit for this ROJ from a recent search, if any."""
        fields = set(Hit.__dataclass_fields__)
        for h in self._remembered():
            if _roj_key(h["roj"]) == _roj_key(roj):
                try:
                    return Hit(**{k: v for k, v in h.items() if k in fields})
                except TypeError:
                    return None
        return None

    def cached(self, roj: str) -> Path | None:
        path = self.cases_dir / f"{case_slug(roj)}.pdf"
        return path if path.exists() else None

    def fetch(self, hit: Hit) -> Path:
        """The judgment's PDF in the cache, downloading it only if it is not there yet."""
        if path := self.cached(hit.roj):
            return path
        self._wait_turn()
        status, ctype, data = self.transport.get_bytes(pdf_url(hit.url))
        _check_status(status, hit.url)
        if not data.startswith(b"%PDF-"):
            if _CAPTCHA.search(data[:20000].decode("latin-1")):
                raise CendojError(f"CENDOJ asked for a CAPTCHA. Open it in your browser: {hit.url}")
            raise CendojError(f"CENDOJ did not return a PDF ({ctype or 'no type'}) for {hit.url}")
        stem = self.cases_dir / case_slug(hit.roj)
        tmp = stem.with_suffix(".pdf.part")
        tmp.write_bytes(data)
        stem.with_suffix(".json").write_text(json.dumps(asdict(hit), ensure_ascii=False, indent=1))
        tmp.rename(stem.with_suffix(".pdf"))
        return stem.with_suffix(".pdf")

    def fetch_roj(self, roj: str) -> Path:
        """Fetch one judgment by its ROJ, or return the cached copy.

        A ROJ seen in a recent search is fetched from that hit; only an unknown one costs a search
        by ROJ (one page; the exact ROJ is picked from all its hits, not just the newest)."""
        if path := self.cached(roj):
            return path
        if hit := self.remembered(roj):
            return self.fetch(hit)
        _, hits = self.search(roj=roj, n=MAX_RESULTS)
        match = [h for h in hits if _roj_key(h.roj) == _roj_key(roj)]
        if not match:
            raise CendojError(f"No judgment with ROJ {roj} on CENDOJ.")
        return self.fetch(match[0])


def _roj_key(roj: str) -> str:
    return re.sub(r"\s+", "", roj).upper()


class BrowserTransport:
    """Requests made from inside a headless Chromium page on poderjudicial.es."""

    def __init__(self, cases_dir: Path = CASES_DIR):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise CendojError(f"Case-law lookup needs the browser extra: {INSTALL_HINT}") from None
        self._pw = sync_playwright().start()
        try:
            self._browser = self._pw.chromium.launch()
        except Exception as exc:
            self._pw.stop()
            raise CendojError(f"Could not start Chromium ({exc}). Install it: {INSTALL_HINT}") from None
        try:  # from here on, any failure must not leave Chromium running
            self._page = self._browser.new_page()
            self._page.set_default_timeout(TIMEOUT_MS)
            wait_turn(cases_dir)  # the page load is a request to CENDOJ too
            resp = self._guard(lambda: self._page.goto(SEARCH_PAGE, wait_until="domcontentloaded"), SEARCH_PAGE)
            _check_status(resp.status if resp else 0, SEARCH_PAGE)
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _guard(call, url: str):
        """Run one browser call; a timeout or network failure becomes a CendojError (never retried)."""
        from playwright.sync_api import Error as PlaywrightError
        try:
            return call()
        except PlaywrightError as exc:
            reason = "did not answer in time" if "Timeout" in type(exc).__name__ or "Timeout" in str(exc) \
                else "could not be reached"
            raise CendojError(f"CENDOJ {reason}. Try again later, or open it in your browser: {url}") from None

    def post(self, path: str, body: str) -> tuple[int, str, str]:
        return tuple(self._guard(lambda: self._page.evaluate(
            """async ([path, body]) => {
                const r = await fetch(path, {method: 'POST', body, headers: {
                    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                    'X-Requested-With': 'XMLHttpRequest'}});
                return [r.status, r.headers.get('content-type') || '', await r.text()];
            }""", [path, body]), SEARCH_PAGE))

    def get_bytes(self, url: str) -> tuple[int, str, bytes]:
        status, ctype, b64 = self._guard(lambda: self._page.evaluate(
            """async (url) => {
                const r = await fetch(url);
                const bytes = new Uint8Array(await r.arrayBuffer());
                let s = '';
                for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
                return [r.status, r.headers.get('content-type') || '', btoa(s)];
            }""", url), url)
        return status, ctype, base64.b64decode(b64)

    def close(self) -> None:
        try:
            self._browser.close()
        finally:
            self._pw.stop()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _print_hits(total: int, hits: list[Hit]) -> None:
    print(f"{total} results on CENDOJ (showing {len(hits)}, newest first)")
    for i, h in enumerate(hits, 1):
        print(f"\n{i}. {h.title}\n   {h.ecli} · Resolución {h.resolution or '-'} · Recurso {h.appeal or '-'}"
              f" · Ponente {h.ponente or '-'}\n   {h.url}")
        if h.summary:
            print(f"   {h.summary[:300]}{'…' if len(h.summary) > 300 else ''}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Look up Spanish judgments on CENDOJ, on demand")
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search", help="one search, newest first")
    s.add_argument("text")
    s.add_argument("--court", choices=sorted(COURTS))
    s.add_argument("--jurisdiction", choices=sorted(JURISDICTIONS))
    s.add_argument("--from", dest="date_from", metavar="YYYY-MM-DD")
    s.add_argument("--to", dest="date_to", metavar="YYYY-MM-DD")
    s.add_argument("--n", type=int, default=MAX_RESULTS, help=f"results (at most {MAX_RESULTS})")
    s.add_argument("--json", action="store_true")
    f = sub.add_parser("fetch", help="download one judgment's PDF into data/cases/ (cached)")
    f.add_argument("roj", help="e.g. 'STS 4404/2026'")
    args = parser.parse_args(argv)

    try:
        if args.cmd == "fetch" and (path := Client(None).cached(args.roj)):  # type: ignore[arg-type]
            print(path)
            return 0
        with BrowserTransport() as transport:
            client = Client(transport)
            if args.cmd == "search":
                total, hits = client.search(args.text, court=args.court, jurisdiction=args.jurisdiction,
                                            date_from=args.date_from, date_to=args.date_to, n=args.n)
                if args.json:
                    print(json.dumps({"total": total, "hits": [asdict(h) for h in hits]}, ensure_ascii=False, indent=1))
                else:
                    _print_hits(total, hits)
            else:
                print(client.fetch_roj(args.roj))
    except (CendojError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
