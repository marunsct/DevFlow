"""Scaffold stack packs for real: install, unit smoke test, acceptance smoke test, and the golden example's unit tests.

Runs INSIDE the worker (or a container of a candidate image), piped in on stdin:

    docker compose exec -T worker python - [pack ...] < scripts/loop/verify_packs.py

With no names, every pack. `<pack>@<line>` (`java-spring-api@3`) checks the pack on a release line its families
declare, as a brief asking for that line gets it: the newest release of the line the toolchain here runs, read from
the registry (`app.stacks.stated_releases`, LF.1311). Each is scaffolded into a throwaway workspace under
`/app/data/workspaces/default/pack-check/`, with the run's toolchain marker set
as a run would set it, through exactly the commands a run uses. A pack whose
smoke tests do not pass here leaves every run built on it "left to the agents";
run this after changing a pack, the image's toolchains or a pinned version.
"""
import os
import shutil
import stat
import sys
import time
from pathlib import Path

base = Path("/app/data/workspaces/default/pack-check")


def clear(root: Path) -> None:
    """Remove a previous check's folder, read-only files included (HR2.SS.5: an installed tree left read-only made
    `rmtree(ignore_errors=True)` leave it, and the next `mkdir` stopped the whole night's check)."""
    def writable_then_again(function, path, _):
        try:
            os.chmod(path, stat.S_IWUSR | stat.S_IRUSR | stat.S_IXUSR)
            parent = os.path.dirname(path)
            os.chmod(parent, os.stat(parent).st_mode | stat.S_IWUSR)
            function(path)
        except OSError:
            pass

    if root.exists():
        shutil.rmtree(root, onerror=writable_then_again)
    root.mkdir(parents=True, exist_ok=True)


def check(names: list[str]) -> list[str]:
    """Scaffold each pack; one pack that raises is a failure, and the rest are still checked. The failed names."""
    from app.stacks import pack_named
    from app.stacks.scaffold import scaffold
    from app.tools.sandbox import STACK_MARKER, _toolchain_keys

    failed: list[str] = []
    for name in names:
        started = time.time()
        try:
            pack = pack_named(name.partition("@")[0])
            if "@" in name:
                from app.stacks.stated_releases import on_line

                line = tuple(int(part) for part in name.partition("@")[2].split("."))
                choice = on_line(pack, pack.release_families[0], line)
                print(f"=== {name}: {choice.said}", flush=True)
                pack = choice.pack
            root = base / name.replace("@", "-at-")
            clear(root)
            keys = _toolchain_keys(pack.language, "javascript")
            (root / STACK_MARKER).write_text("\n".join(sorted(keys)) + "\n")
            result = scaffold(root, pack, "demo-app", "Demo App", package="demo_app")
        except Exception as error:  # noqa: BLE001 - one pack's crash is that pack's failure, not the night's
            print(f"=== {name}: ok=False in {time.time() - started:.0f}s the check raised: {error!r}", flush=True)
            failed.append(name)
            continue
        print(f"=== {name}: ok={result.ok} in {time.time() - started:.0f}s {result.problem}", flush=True)
        if not result.ok:
            failed.append(name)
            for step in result.steps:
                print(f"--- {step['command']} -> exit {step['exit_code']}\n{step['output'][-2500:]}", flush=True)
            continue
        # Its type check runs here and is clean on the scaffold: one that cannot run checks nothing, in silence (M2.43).
        if getattr(pack, "typecheck", ()):
            from app.stacks.type_check import prove

            typed, problem = prove(root, pack, "demo-app")
            print(f"=== {name} type check: ok={typed} {problem}", flush=True)
            if not typed:
                failed.append(name)
                continue
        # The pack's golden example is shown to every stage as code that compiles on the pinned versions: it must
        # compile and its unit tests pass here, on the project the scaffold just proved (deep review 2026-11-18, E4).
        if getattr(pack, "golden_example", None):
            from app.stacks.scaffold import prove_the_golden_example

            started = time.time()
            try:
                ok, problem = prove_the_golden_example(root, pack, "demo-app", "Demo App", package="demo_app")
            except Exception as error:  # noqa: BLE001 - one pack's crash is that pack's failure
                ok, problem = False, f"the check raised: {error!r}"
            print(f"=== {name} golden example: ok={ok} in {time.time() - started:.0f}s {problem}", flush=True)
            if not ok:
                failed.append(name)
    return failed


def main() -> None:
    from app.stacks.packs import ALL_PACKS

    names = sys.argv[1:] or [pack.name for pack in ALL_PACKS]
    failed = check(names)
    print(f"{len(names) - len(failed)} of {len(names)} packs scaffolded; failed: {failed or 'none'}", flush=True)

    # The proven-setup library too (scaffolding plan SF.0b): each entry replayed on an empty project and proven; one that
    # no longer proves is set aside here instead of costing the next run that replays it.
    if not sys.argv[1:]:
        from app.stacks.custom_setup import check_the_library

        checked = check_the_library(base / "library")
        for entry, ok, problem in checked:
            print(f"=== library {entry[:90]}: ok={ok} {problem[:300]}", flush=True)
        print(f"{sum(1 for _, ok, _ in checked if ok)} of {len(checked)} library setups proved; "
              f"set aside: {[e for e, ok, _ in checked if not ok] or 'none'}")


if __name__ == "__main__":
    main()
