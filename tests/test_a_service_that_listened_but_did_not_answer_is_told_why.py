"""A service that started and listened, but not as the suite asked, is told what is wrong rather than how it starts.

Measured on two runs:
- gunicorn listened, the readiness request to the health route answered 404 for thirty seconds, the suite said "did
  not start", and four fixes in two sprint attempts rewrote start-up code - each reverted - while the routes were
  never registered. The 404 sat in the output past the six cause lines the excerpt keeps.
- a Java service listened on 8080, not the port in `PORT`; the suite asked on its port until it timed out, and the
  defect said "how it starts is not what is wrong".
"""
from __future__ import annotations

import re

from app.acceptance.suite import PRODUCT_DID_NOT_START, the_product_did_not_start

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

ANSWERED_404 = """failed on setup with "Failed: The service did not start:
[2026-10-23 00:15:01 +0000] [2920] [INFO] Starting gunicorn 22.0.0
[2026-10-23 00:15:01 +0000] [2920] [INFO] Listening at: http://127.0.0.1:33947 (2920)
[2026-10-23 00:15:01 +0000] [2920] [INFO] Using worker: sync
[2026-10-23 00:15:31 +0000] [2923] [INFO] Worker exiting (pid: 2923)
[2026-10-23 00:15:31 +0000] [2920] [ERROR] Worker (pid:2923) was sent SIGTERM!
[2026-10-23 00:15:31 +0000] [2920] [ERROR] Worker failed to boot again
error: one
error: two
error: three
error: four
failed: five
failed: six
E   urllib.error.HTTPError: HTTP Error 404: NOT FOUND
acceptance/conftest.py:56: in start
""" + "\\n".join(f"frame {n}" for n in range(12))

ITS_OWN_PORT = """Error: Timed out waiting 300000ms from config.webServer.
[WebServer] 2026-12-01T09:11:49.093Z  INFO 30 --- [main] o.s.boot.tomcat.TomcatWebServer : Tomcat started on port 8080 (http) with context path '/'
[WebServer] 2026-12-01T09:11:49.103Z  INFO 30 --- [main] app.notes_api.Application : Started Application in 1.186 seconds (process running for 1.417)
"""


def test_a_listening_service_answering_404_is_told_its_route_is_not_served_ahead_of_the_excerpt():
    problem = the_product_did_not_start(ANSWERED_404)

    assert problem.startswith(PRODUCT_DID_NOT_START)
    lead = problem[:1500]
    assert "answered 404" in lead and "the route that request asks for is not served" in lead
    assert "registered with the application" in lead
    assert not BANNED.search(lead)


def test_a_service_that_never_listened_keeps_the_old_wording():
    crashed = 'failed on setup with "Failed: The service did not start:\nTraceback ...\nImportError: no module named x\n'
    problem = the_product_did_not_start(crashed)
    assert problem and "the route that request asks for" not in problem


def test_a_port_of_its_own_is_named_as_the_cause():
    said = the_product_did_not_start(ITS_OWN_PORT)

    assert "listens on port 8080" in said and "`PORT`" in said
    assert "How it starts is not what is wrong" not in said


def test_a_service_on_the_port_it_was_given_is_not_told_that():
    said = the_product_did_not_start(ITS_OWN_PORT.replace("port 8080", "port 51853"))

    assert "a port of its own" not in said and "How it starts is not what is wrong" in said
