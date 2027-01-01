"""No run starts on a nearly full disk, and the audit says how much is free (LR.3).

Measured twice: the disk the database lives on filled, Postgres stopped and every run failed; nothing checked the
space before a run started, and runs sat stopped for eleven hours.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
GB = 1024 ** 3


def _disk_ready():
    spec = importlib.util.spec_from_file_location("disk_ready", ROOT / "scripts" / "loop" / "disk_ready.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_under_the_floor_is_refused_near_it_warned_and_above_it_ok():
    verdict = _disk_ready().verdict
    assert verdict("/d", 1000 * GB, 30 * GB, min_gb=50, min_percent=5)[0] == 1
    assert verdict("/d", 10000 * GB, 300 * GB, min_gb=50, min_percent=5)[0] == 1  # 3% free
    code, line = verdict("/d", 1000 * GB, 80 * GB, min_gb=50, min_percent=5)
    assert code == 0 and line.startswith("DISK LOW")
    assert verdict("/d", 1000 * GB, 400 * GB, min_gb=50, min_percent=5) == (0, "DISK OK /d: 400 GB free (40%)")


REDIS_DF_FULL = """Filesystem           1024-blocks    Used Available Capacity Mounted on
/dev/vda1            527321528 521000000   5242880  99% /data
"""
SYSTEM_DF = ('{"Active":"0","Reclaimable":"19.93GB","Size":"129.5GB","TotalCount":"1098","Type":"Build Cache"}\n'
             '{"Active":"37","Reclaimable":"19.49GB (13%)","Size":"149.1GB","TotalCount":"127","Type":"Local Volumes"}\n')


class Docker:
    """Docker as `disk_ready` asks it: `df` inside a service, and `system df`; every command kept."""

    def __init__(self, df: str):
        self.df, self.asked = df, []

    def __call__(self, *args, timeout=30):
        self.asked.append(args)
        if args[:2] == ("compose", "exec"):
            return self.df
        if args[:2] == ("system", "df"):
            return SYSTEM_DF
        return ""


def _host_with_room(monkeypatch, module):
    """The host's disk 40% free (`shutil.disk_usage` is the edge), and the floors as they ship."""
    room = SimpleNamespace(total=1000 * GB, used=600 * GB, free=400 * GB)
    monkeypatch.setattr(module.shutil, "disk_usage", lambda path: room)
    for name in ("DISK_MIN_FREE_GB", "DISK_MIN_FREE_PERCENT", "DOCKER_DISKS"):
        monkeypatch.delenv(name, raising=False)


def test_a_nearly_full_containers_disk_blocks_a_run_while_the_host_disk_has_room(monkeypatch, capsys):
    """Measured: Docker Desktop's own disk reached 99% and Redis could not write, while the check read the host disk
    and said "DISK OK"."""
    module = _disk_ready()
    _host_with_room(monkeypatch, module)
    monkeypatch.setattr(module, "_docker", Docker(REDIS_DF_FULL))

    code = module.main([])

    out = capsys.readouterr().out
    assert code == 1
    containers = [line for line in out.splitlines() if "containers' disk" in line]
    assert len(containers) == 1 and containers[0].startswith("DISK FULL SOON") and "5 GB free (1%)" in containers[0]
    assert "build cache (19.93GB reclaimable)" in containers[0] and "never the volumes" in containers[0]


def test_one_containers_disk_read_through_two_services_is_one_line_and_says_nothing_of_pruning_when_ok(
        monkeypatch, capsys):
    module = _disk_ready()
    _host_with_room(monkeypatch, module)
    docker = Docker("Filesystem 1024-blocks Used Available Capacity Mounted on\n"
                    "/dev/vda1 527321528 346335104 154126548 69% /data\n")
    monkeypatch.setattr(module, "_docker", docker)

    code = module.main([])

    out = capsys.readouterr().out
    assert code == 0
    assert [line for line in out.splitlines() if "containers' disk" in line] == [
        "DISK OK the containers' disk (redis /data): 147 GB free (29%)"]
    assert not any(args[:2] == ("system", "df") for args in docker.asked)


def test_a_containers_disk_running_low_is_warned_of_without_asking_docker_what_its_cache_holds(monkeypatch, capsys):
    """Measured: at 97 GB free `docker system df` ran into its two-minute limit in every check, and one start makes
    three or more, so four empty lanes took ten minutes each to fill."""
    module = _disk_ready()
    _host_with_room(monkeypatch, module)
    docker = Docker("Filesystem 1024-blocks Used Available Capacity Mounted on\n"
                    "/dev/vda1 527321528 398363756 102097896 80% /data\n")
    monkeypatch.setattr(module, "_docker", docker)

    code = module.main([])

    out = capsys.readouterr().out
    assert code == 0
    assert "DISK LOW the containers' disk (redis /data): 97 GB free" in out and "docker builder prune" in out
    assert not any(args[:2] == ("system", "df") for args in docker.asked)


def test_a_containers_disk_no_service_answers_for_is_said_and_does_not_block(monkeypatch, capsys):
    module = _disk_ready()
    _host_with_room(monkeypatch, module)
    monkeypatch.setattr(module, "_docker", Docker(""))

    code = module.main([])

    assert code == 0 and "DISK NOT READ the containers' disk" in capsys.readouterr().out


def test_the_nightly_removes_only_build_cache_unused_for_a_week_and_reports_it():
    loop = (ROOT / "scripts" / "loop" / "loop.sh").read_text()
    nightly = loop[loop.index("\nnightly)"):]
    nightly = nightly[:nightly.index("\n  ;;")]
    assert 'docker builder prune -f --filter "until=${BUILD_CACHE_KEEP_HOURS:-168}h"' in nightly
    assert "volume prune" not in nightly and "system prune" not in nightly and "image prune" not in nightly
    assert nightly.index("builder prune") < nightly.index("disk_ready.py")


def test_ready_bench_and_audit_read_the_disk():
    loop = (ROOT / "scripts" / "loop" / "loop.sh").read_text()
    ready = loop[loop.index("\nready)"):loop.index("\nfitness)")]
    assert "disk_ready.py" in ready and 'echo "NOT ALL READY"' in ready
    bench = loop[loop.index("not starting: the disk is nearly full") - 200:]
    assert bench.index("disk_ready.py") < bench.index("model_ready.py")
    audit = loop[loop.index("\naudit)"):loop.index("\ndeep-audit)")]
    assert "disk_ready.py" in audit


def test_the_nightly_trims_only_the_model_server_s_old_or_huge_logs():
    loop = (ROOT / "scripts" / "loop" / "loop.sh").read_text()
    nightly = loop[loop.index("\nnightly)"):]
    nightly = nightly[:nightly.index("\n  ;;")]
    assert "-name '*.log'" in nightly and "-delete" in nightly and "server-logs" in nightly
    assert nightly.index("-delete") < nightly.index('"$0" backup')


def test_the_nightly_checks_its_backup_and_reports_old_runs_removing_them_only_when_asked():
    loop = (ROOT / "scripts" / "loop" / "loop.sh").read_text()
    nightly = loop[loop.index("\nnightly)"):]
    nightly = nightly[:nightly.index("\n  ;;")]
    assert '"$0" backup --check' in nightly
    assert 'if [ -n "${RETENTION_DAYS:-}" ]; then keep="--delete"; else keep=""; fi' in nightly
    assert "manage \"$what\" --older-than-days" in nightly and "docker compose exec -T worker" in nightly
