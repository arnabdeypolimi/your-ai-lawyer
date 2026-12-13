from pathlib import Path
from urllib.parse import parse_qs

import pytest

from src.caselaw import cendoj
from src.caselaw.cendoj import CendojError, Client, Hit

FIXTURE = Path(__file__).parent / "fixtures" / "cendoj_search.html"
DOC = "https://www.poderjudicial.es/search/AN/openDocument/7275d51a1a2a59f2a0a8778d75e36f0d/20261211"


class FakeTransport:
    def __init__(self, page="", pdf=(200, "application/pdf", b"%PDF-1.4 test"), status=200):
        self.page, self.pdf, self.status = page, pdf, status
        self.calls = []

    def post(self, path, body):
        self.calls.append(("post", path, body))
        return self.status, "text/html", self.page

    def get_bytes(self, url):
        self.calls.append(("get", url))
        return self.pdf


class Clock:
    def __init__(self):
        self.now = 1000.0
        self.slept = []

    def __call__(self):
        return self.now

    def sleep(self, s):
        self.slept.append(s)
        self.now += s


def client(tmp_path, transport, clock=None):
    clock = clock or Clock()
    return Client(transport, cases_dir=tmp_path, clock=clock, sleep=clock.sleep)


def hit(roj="STS 4404/2026", url=DOC):
    return Hit(roj=roj, ecli="ECLI:ES:TS:2026:4404", title="STS", date="2026-11-12", resolution="",
               municipality="", ponente="", appeal="", summary="", url=url)


def test_parse_results_reads_every_field():
    total, hits = cendoj.parse_results(FIXTURE.read_text())
    assert total == 9301
    assert [h.roj for h in hits] == ["SAP B 8625/2026", "STSJ CAT 9966/2026"]
    h = hits[0]
    assert h.ecli == "ECLI:ES:APB:2026:8625"
    assert h.date == "2026-12-03"
    assert h.resolution == "893/2026"
    assert h.municipality == "Barcelona"
    assert h.ponente == "FERNANDO UTRILLAS CARBONELL"
    assert h.appeal == "1242/2024"
    assert h.title == "SAP Barcelona, a 03 de diciembre de 2026 - ROJ: SAP B 8625/2026"
    assert h.url == DOC
    assert h.summary.startswith("1196 del Código Civil") and "<" not in h.summary


def test_parse_results_captcha_and_unknown_page():
    with pytest.raises(CendojError, match="CAPTCHA"):
        cendoj.parse_results('<html><div class="g-recaptcha"></div></html>')
    with pytest.raises(CendojError, match="format may have changed"):
        cendoj.parse_results("<html>maintenance</html>")


def test_parse_results_invalid_search():
    with pytest.raises(CendojError, match="invalid"):
        cendoj.parse_results('<div class="error"><span class="errorMessage">La búsqueda no es válida!</span></div>')


def test_parse_results_empty_result_list():
    assert cendoj.parse_results('<li data-totalhits="0"></li><div class="row searchresults"></div>') == (0, [])


def test_build_query_fields_and_caps():
    q = parse_qs(cendoj.build_query("fianza", court="ts-civil", jurisdiction="civil",
                                    date_from="2020-01-31", date_to="2026-12-01"))
    assert q["TEXT"] == ["fianza"]
    assert q["TIPOORGANOPUB"] == ["|11|"]
    assert q["JURISDICCION"] == ["|CIVIL|"]
    assert q["FECHARESOLUCIONDESDE"] == ["31/01/2020"]
    assert q["FECHARESOLUCIONHASTA"] == ["01/12/2026"]
    assert q["recordsPerPage"] == ["10"]
    assert q["start"] == ["1"]
    assert q["sort"] == ["IN_FECHARESOLUCION:decreasing"]


@pytest.mark.parametrize("kwargs", [dict(court="moon"), dict(jurisdiction="x"), dict(date_from="1/2/2020")])
def test_build_query_rejects_bad_filters(kwargs):
    with pytest.raises(ValueError):
        cendoj.build_query("fianza", **kwargs)


def test_build_query_needs_text_or_roj():
    with pytest.raises(ValueError):
        cendoj.build_query("  ")
    assert parse_qs(cendoj.build_query(roj="STS 1/2026"))["ROJ"] == ["STS 1/2026"]


def test_pdf_url_and_slug():
    assert cendoj.pdf_url(DOC).endswith(
        "reference=7275d51a1a2a59f2a0a8778d75e36f0d&encode=true&optimize=20261211&databasematch=AN")
    with pytest.raises(ValueError):
        cendoj.pdf_url("https://evil.example/search/AN/openDocument/7275d51a1a2a59f2a0a8778d75e36f0d/20261211")
    assert cendoj.case_slug("STS 4404/2026") == "STS_4404_2026"
    assert cendoj.case_slug("SAP B 8625/2026") == "SAP_B_8625_2026"
    with pytest.raises(ValueError):
        cendoj.case_slug("../")


def test_search_posts_one_request_and_trims_to_n(tmp_path):
    t = FakeTransport(FIXTURE.read_text())
    total, hits = client(tmp_path, t).search("fianza", court="ts")
    assert total == 9301 and len(hits) == 2
    assert len(client(tmp_path, t).search("fianza", n=1)[1]) == 1
    assert parse_qs(t.calls[0][2])["TIPOORGANOPUB"] == ["|11|12|13|14|15|16|"]
    t.calls = t.calls[:1]
    assert len(t.calls) == 1 and t.calls[0][1] == cendoj.SEARCH_PATH


@pytest.mark.parametrize("status", [403, 429])
def test_refusal_stops_with_browser_link(tmp_path, status):
    with pytest.raises(CendojError, match=f"HTTP {status}.*open it in your browser"):
        client(tmp_path, FakeTransport(status=status)).search("fianza")


def test_rate_limit_waits_between_requests_across_clients(tmp_path):
    clock = Clock()
    page = FIXTURE.read_text()
    client(tmp_path, FakeTransport(page), clock).search("a")
    clock.now += 1.0
    client(tmp_path, FakeTransport(page), clock).search("b")  # a new run reads the stamp file
    assert clock.slept == [pytest.approx(cendoj.MIN_INTERVAL - 1.0)]


def test_fetch_saves_pdf_and_metadata_then_uses_cache(tmp_path):
    t = FakeTransport()
    c = client(tmp_path, t)
    path = c.fetch(hit())
    assert path == tmp_path / "STS_4404_2026.pdf"
    assert path.read_bytes().startswith(b"%PDF-")
    assert '"ecli": "ECLI:ES:TS:2026:4404"' in (tmp_path / "STS_4404_2026.json").read_text()
    assert c.fetch(hit()) == path
    assert [call[0] for call in t.calls] == ["get"]  # the second fetch made no request


def test_fetch_refuses_non_pdf(tmp_path):
    t = FakeTransport(pdf=(200, "text/html", b"<html>please solve this captcha</html>"))
    with pytest.raises(CendojError, match="CAPTCHA"):
        client(tmp_path, t).fetch(hit())
    t = FakeTransport(pdf=(200, "text/html", b"<html>error</html>"))
    with pytest.raises(CendojError, match="did not return a PDF"):
        client(tmp_path, t).fetch(hit())
    assert not list(tmp_path.glob("*.pdf"))


def test_fetch_roj_searches_by_roj_then_fetches(tmp_path):
    t = FakeTransport(FIXTURE.read_text())
    path = client(tmp_path, t).fetch_roj("SAP B 8625/2026")
    assert path.name == "SAP_B_8625_2026.pdf"
    assert parse_qs(t.calls[0][2])["ROJ"] == ["SAP B 8625/2026"]
    assert t.calls[1] == ("get", cendoj.pdf_url(DOC))


def test_fetch_roj_unknown(tmp_path):
    with pytest.raises(CendojError, match="No judgment"):
        client(tmp_path, FakeTransport(FIXTURE.read_text())).fetch_roj("STS 1/1999")


def test_missing_playwright_gives_install_hint(monkeypatch):
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name.startswith("playwright"):
            raise ImportError(name)
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(CendojError, match="uv sync --extra caselaw"):
        cendoj.BrowserTransport()


def test_browser_timeout_becomes_cendoj_error():
    playwright = pytest.importorskip("playwright.sync_api")

    def slow():
        raise playwright.TimeoutError("Timeout 45000ms exceeded.")

    with pytest.raises(CendojError, match="did not answer in time.*open it in your browser: u"):
        cendoj.BrowserTransport._guard(slow, "u")


def test_roj_matching_ignores_case(tmp_path):
    assert cendoj.case_slug("sts 4404/2026") == "STS_4404_2026"
    t = FakeTransport(FIXTURE.read_text())
    path = client(tmp_path, t).fetch_roj("sap b 8625/2026")
    assert path.name == "SAP_B_8625_2026.pdf"
    assert parse_qs(t.calls[0][2])["ROJ"] == ["SAP B 8625/2026"]


def test_wait_turn_is_shared_by_page_load_and_requests(tmp_path):
    clock = Clock()
    cendoj.wait_turn(tmp_path, clock, clock.sleep)  # e.g. the browser's first page load
    client(tmp_path, FakeTransport(FIXTURE.read_text()), clock).search("a")
    assert clock.slept == [pytest.approx(cendoj.MIN_INTERVAL)]


# --- review fixes (PR #31, second round) ---

def test_fetch_roj_picks_exact_roj_among_all_hits(tmp_path):
    """The ROJ search can return near matches first; the exact one must not be cut away."""
    t = FakeTransport(FIXTURE.read_text())
    path = client(tmp_path, t).fetch_roj("STSJ CAT 9966/2026")  # second hit in the fixture
    assert path.name == "STSJ_CAT_9966_2026.pdf"


def test_fetch_roj_reuses_hit_from_earlier_search(tmp_path):
    t = FakeTransport(FIXTURE.read_text())
    client(tmp_path, t).search("fianza", n=1)  # shows one, remembers the whole page
    t2 = FakeTransport(FIXTURE.read_text())
    path = client(tmp_path, t2).fetch_roj("stsj cat 9966/2026")
    assert path.name == "STSJ_CAT_9966_2026.pdf"
    assert [c[0] for c in t2.calls] == ["get"]  # no second search


def test_remembered_ignores_damaged_file(tmp_path):
    (tmp_path / cendoj.LAST_SEARCH).write_text("{not json")
    assert client(tmp_path, FakeTransport()).remembered("STS 1/2026") is None
    (tmp_path / cendoj.LAST_SEARCH).write_text('[{"roj": "STS 1/2026", "bogus": 1}]')
    assert client(tmp_path, FakeTransport()).remembered("STS 1/2026") is None


def test_wait_turn_is_locked_across_threads(tmp_path, monkeypatch):
    import threading
    monkeypatch.setattr(cendoj, "MIN_INTERVAL", 0.5)
    import time as _time
    stamps = []
    real_write = Path.write_text

    def record(self, data, *a, **k):
        if self.name == cendoj.STAMP_FILE:
            stamps.append(_time.monotonic())
        return real_write(self, data, *a, **k)

    Path.write_text = record
    try:
        threads = [threading.Thread(target=cendoj.wait_turn, args=(tmp_path,)) for _ in range(2)]
        [th.start() for th in threads]
        [th.join() for th in threads]
    finally:
        Path.write_text = real_write
    assert len(stamps) == 2 and abs(stamps[1] - stamps[0]) >= cendoj.MIN_INTERVAL - 0.1


def test_browser_closed_when_setup_fails(monkeypatch, tmp_path):
    pytest.importorskip("playwright.sync_api")
    import playwright.sync_api as sync_api
    closed = []

    class FakeBrowser:
        def new_page(self):
            raise PermissionError("boom")

        def close(self):
            closed.append("browser")

    class FakePW:
        chromium = type("C", (), {"launch": lambda self: FakeBrowser()})()

        def start(self):
            return self

        def stop(self):
            closed.append("pw")

    monkeypatch.setattr(sync_api, "sync_playwright", lambda: FakePW())
    with pytest.raises(PermissionError):
        cendoj.BrowserTransport(tmp_path)
    assert closed == ["browser", "pw"]
