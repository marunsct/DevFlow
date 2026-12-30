"""The dispute is shown the helpers the failing tests import, right after their own files (LF.2402).

Measured on a medium run: nine failing tests stopped at one line of the suite's shared sign-up helper; the helper's file
sorted after the other test files, fell past the 16,000 characters the judge is shown, and the dispute ruled for 505
minutes on tests whose cause it never saw.
"""
from __future__ import annotations

from pathlib import Path

from app.acceptance import suite

HELPER = "export async function signUp(request) {\n  const res = await request.post('/auth/register', {});\n}\n"


def _a_suite(root: Path) -> None:
    (root / ".project-directory").write_text("shop\n")
    folder = root / "shop" / "acceptance"
    (folder / "support").mkdir(parents=True)
    (folder / "orders.spec.js").write_text(
        "import { signUp } from './support/session';\n"
        "test('[AC-8] an order is placed', async ({ request }) => { await signUp(request); });\n")
    # Another file, sorted between the failing test's file and the helper's, long enough to fill the window.
    (folder / "products.spec.js").write_text(
        "test('[AC-2] a product is listed', async () => {});\n" + "// filler\n" * 400)
    (folder / "support" / "session.js").write_text(HELPER)


def test_the_helper_a_failing_test_imports_is_shown_before_the_other_files(tmp_path):
    _a_suite(tmp_path)
    room = len((tmp_path / "shop/acceptance/orders.spec.js").read_text()) + len(HELPER) + 200

    shown = suite.the_code_for_a_dispute(tmp_path, ["[AC-8] an order is placed"], most=room)

    assert "--- shop/acceptance/support/session.js ---" in shown and "/auth/register" in shown
    assert shown.index("orders.spec.js") < shown.index("support/session.js")


def test_a_python_test_s_helper_module_and_conftest_are_shown_next(tmp_path):
    (tmp_path / ".project-directory").write_text("shop\n")
    folder = tmp_path / "shop" / "acceptance"
    folder.mkdir(parents=True)
    (folder / "test_orders.py").write_text(
        "from utils.session import sign_up\n\ndef test_ac_8_an_order_is_placed(client):\n    sign_up(client)\n")
    (folder / "test_aaa.py").write_text("def test_ac_2_listed():\n    pass\n" + "# filler\n" * 400)
    (folder / "utils").mkdir()
    (folder / "utils" / "session.py").write_text("def sign_up(client):\n    return client.post('/auth/register')\n")
    (folder / "conftest.py").write_text("import pytest\n\n@pytest.fixture\ndef client():\n    return None\n")

    shown = suite.the_code_for_a_dispute(tmp_path, ["test_ac_8_an_order_is_placed"])

    assert shown.index("test_orders.py ---") < shown.index("utils/session.py ---") < shown.index("test_aaa.py ---")
    assert shown.index("conftest.py ---") < shown.index("test_aaa.py ---")
