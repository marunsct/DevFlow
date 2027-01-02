"""How a product that exists already is measured: the commands that fit a project no pack laid out (M2.37, M2.22).

A pack's commands assume the pack's own manifests, folders and configuration. These assume none of them: the runner is
installed beside whatever the product declares, every unit test the project holds is collected wherever it sits, and a
served product is started by its own start script. Used by `app.stacks.existing_project`, which records one only after
it has proven it on the project.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from app.stacks.packs import _python, python_http_api


@dataclass(frozen=True)
class ExistingProject:
    """One language's commands for a project as it is."""

    language: str
    #: The source files that say the project is in this language.
    suffixes: tuple[str, ...]
    install: tuple[tuple[str, ...], ...]
    #: Further installs, each run when the named manifest is in the project at the time of the install.
    install_with: Mapping[str, tuple[str, ...]]
    unit_test: tuple[str, ...]
    acceptance_test: tuple[str, ...]
    unit_report: str
    acceptance_report: str
    unit_dir: str
    acceptance_dir: str
    unit_pattern: str
    acceptance_pattern: str
    guide: str
    acceptance_guide: str
    #: The kinds of product whose acceptance tests this runner can drive without more set up.
    drives: tuple[str, ...]
    #: For a served product: the files that start it for the suite, and one test that it answers.
    service_files: Mapping[str, str] = field(default_factory=dict)
    service_smoke: Mapping[str, str] = field(default_factory=dict)
    service_guide: str = ""


_ANY_ANSWER_IS_READY = """                with urllib.request.urlopen(f"{self.url}/health", timeout=1):
                    return
            except urllib.error.HTTPError:
                return  # It answered: a product that has no such route is running all the same.
            except OSError:
"""
_ONLY_A_HEALTH_ROUTE = """                with urllib.request.urlopen(f"{self.url}/health", timeout=1):
                    return
            except OSError:
"""
#: The service pack's own fixtures, which start `start.sh` on a free port with an empty data folder for every test
#: file; ready on any HTTP answer, since a product that exists need not have a health route.
SERVICE_CONFTEST = (
    python_http_api.CONFTEST
    .replace("import urllib.request\n", "import urllib.error\nimport urllib.request\n")
    .replace(_ONLY_A_HEALTH_ROUTE, _ANY_ANSWER_IS_READY)
    .replace("{{package}}.main:app", "main:app")
)

_RUNNER = (".venv/bin/python", "-m", "pytest")
_LIMITS = ("-q", "-p", "no:cacheprovider", "--timeout=90")
_PIP = (".venv/bin/python", "-m", "pip", "install", "--quiet", "--disable-pip-version-check")

PYTHON = ExistingProject(
    language="python",
    suffixes=(".py",),
    install=(
        ("python3", "-m", "venv", ".venv"),
        (*_PIP, "pytest>=8", _python.PER_TEST_TIMEOUT, "httpx>=0.27"),
    ),
    install_with={
        name: (*_PIP, "-r", name) for name in ("requirements.txt", "requirements-dev.txt")
    },
    unit_test=(*_RUNNER, *_LIMITS, "--ignore=acceptance", "--junitxml=test-results/unit.xml"),
    acceptance_test=(*_RUNNER, "acceptance", *_LIMITS, "--confcutdir=acceptance",
                     "--junitxml=test-results/acceptance.xml"),
    unit_report="test-results/unit.xml",
    acceptance_report="test-results/acceptance.xml",
    unit_dir=".",
    acceptance_dir="acceptance",
    unit_pattern="test_*.py",
    acceptance_pattern="test_*.py",
    guide=(
        "Unit tests are plain pytest functions in files named `test_<module>.py`, kept where the product keeps its "
        "tests (in `tests/` when it has none yet), importing the product's modules by name from the project folder. "
        "A dependency the product needs is declared in `requirements.txt`, one only the tests need in "
        "`requirements-dev.txt`; `.venv` is the harness's and is never committed. Anything a test writes goes to its "
        "own temporary folder (`tmp_path`), never to the product's data folder."
    ),
    acceptance_guide=_python.NAMING + _python.SHARED_HELPERS,
    drives=("cli", "library"),
    service_files={"acceptance/conftest.py": SERVICE_CONFTEST},
    service_smoke={"acceptance/test_harness_service_check.py": '''import httpx


def test_the_running_service_answers(base_url):
    assert httpx.get(f"{base_url}/").status_code
'''},
    service_guide=python_http_api.ACCEPTANCE_GUIDE,
)

EXISTING: dict[str, ExistingProject] = {PYTHON.language: PYTHON}
