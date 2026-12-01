"""A service that listens on a port of its own, not the one in `PORT`, is told that is what is wrong.

Measured on one Java run: it listened on 8080, the suite asked on the port it had given until it timed out, and the
defect said "how it starts is not what is wrong".
"""
from __future__ import annotations

from app.acceptance.suite import the_product_did_not_start

OUTPUT = """Error: Timed out waiting 300000ms from config.webServer.
[WebServer] 2026-12-01T09:11:49.093Z  INFO 30 --- [main] o.s.boot.tomcat.TomcatWebServer : Tomcat started on port 8080 (http) with context path '/'
[WebServer] 2026-12-01T09:11:49.103Z  INFO 30 --- [main] app.notes_api.Application : Started Application in 1.186 seconds (process running for 1.417)
"""


def test_a_port_of_its_own_is_named_as_the_cause():
    said = the_product_did_not_start(OUTPUT)

    assert "listens on port 8080" in said and "`PORT`" in said
    assert "How it starts is not what is wrong" not in said


def test_a_service_on_the_port_it_was_given_is_not_told_that():
    said = the_product_did_not_start(OUTPUT.replace("port 8080", "port 51853"))

    assert "a port of its own" not in said and "How it starts is not what is wrong" in said
