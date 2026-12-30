"""Write, or check, the egress proxy's list of hosts from the stack layer (`app.tools.egress_hosts`, LF.2395).

    python scripts/loop/egress_list.py           # write deploy/sandbox-egress/allowed-hosts.txt
    python scripts/loop/egress_list.py --check   # exit 1 when the file is not what the stack layer gives

The proxy reads the list when it starts: rebuild and restart it to apply a change (docs/HANDOVER.md, "Sandbox").
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def main(argv: list[str]) -> int:
    from app.tools.egress_hosts import LIST_FILE, render

    path = ROOT / LIST_FILE
    wanted = render()
    if "--check" in argv:
        if path.read_text(encoding="utf-8") != wanted:
            print(f"{LIST_FILE} is not what the stack layer gives: run python scripts/loop/egress_list.py")
            return 1
        print(f"{LIST_FILE} is up to date")
        return 0
    path.write_text(wanted, encoding="utf-8")
    print(f"Wrote {LIST_FILE}; rebuild the egress proxy to apply it")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
