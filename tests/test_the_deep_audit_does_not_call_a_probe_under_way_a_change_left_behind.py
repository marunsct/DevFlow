"""`loop.sh deep-audit` does not call a mutation probe still under way a change left behind."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("deep_audit_t", ROOT / "scripts" / "loop" / "deep_audit.py")
deep_audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deep_audit)


def test_a_probe_under_way_is_not_a_change_left_behind():
    assert deep_audit.mutation_left_behind("running", written_at=1000, now=1060) is False
    assert deep_audit.mutation_left_behind("running", written_at=1000, now=1000 + 11 * 60) is True
    assert deep_audit.mutation_left_behind("completed", written_at=1000, now=1060) is True
