"""Hidden tests for the change: shares, `--settle` and the total (brief.md's Interface)."""

import json
import re

from conftest import balances, refused, run, same, write

EXAMPLE = ["people: anna ben cara", "# first weekend", "anna 60 dinner on the first night",
           "ben 30.50 taxi from the station | ben, cara"]


def _json(tmp_path, lines, *options):
    done = run(write(tmp_path, lines), *options, "--json", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    return json.loads(done.stdout)


def _settled(found_balances, transfers):
    left = dict(found_balances)
    for move in transfers:
        assert float(move["amount"]) > 0, move
        left[move["from"]] += float(move["amount"])
        left[move["to"]] -= float(move["amount"])
    return all(abs(v) < 0.006 for v in left.values()), left


def test_a_name_with_shares_bears_that_many_shares(tmp_path):
    found = balances(tmp_path, ["people: anna ben cara", "anna 30 fuel | anna*2, ben",
                                "cara 40 groceries | anna, ben*3"])
    assert same(found, {"anna": 0, "ben": -40, "cara": 40}), found


def test_a_share_count_that_is_not_a_whole_number_of_1_or_more_is_refused_naming_the_line(tmp_path):
    found = balances(tmp_path, ["people: anna ben", "anna 10 coffee", "anna 12 snacks | anna, ben*2"])
    assert same(found, {"anna": 13, "ben": -13}), found
    for bad in ("ben*0", "ben*1.5", "ben*x"):
        done = run(write(tmp_path, ["people: anna ben", "anna 10 coffee", f"anna 12 snacks | anna, {bad}"]),
                   cwd=tmp_path)
        assert refused(done, 3), (bad, done.returncode, done.stderr[-300:], done.stdout[-200:])


def test_json_gives_the_total_of_every_payment(tmp_path):
    found = _json(tmp_path, EXAMPLE + ["cara 0.25 stamps | anna"])
    assert abs(float(found["total"]) - 90.75) < 0.001, found
    assert same({k: float(v) for k, v in found["balances"].items()}, {"anna": 39.75, "ben": -4.75, "cara": -35}), found


def test_settle_transfers_bring_everyone_to_zero_in_at_most_n_minus_1(tmp_path):
    lines = ["people: anna ben cara dev eve", "anna 100 cabin deposit", "ben 33.33 wine | ben, cara, dev",
             "dev 12.10 bread | anna, eve", "eve 7 milk"]
    found = balances(tmp_path, lines)
    transfers = _json(tmp_path, lines, "--settle")["transfers"]
    assert len(transfers) <= 4, transfers
    for move in transfers:
        assert found[move["from"]] < 0 < found[move["to"]], (move, found)
    done, left = _settled(found, transfers)
    assert done, (left, transfers)


def test_settle_when_everyone_is_even_has_no_transfers_and_reads_with_names_and_amounts(tmp_path):
    assert _json(tmp_path, ["people: anna ben", "anna 10 tea", "ben 10 cake"], "--settle")["transfers"] == []
    done = run(write(tmp_path, EXAMPLE), "--settle", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    for name, amount in (("ben", 4.75), ("cara", 35.25)):
        holding = [line for line in lines if re.search(rf"(?i)\b{name}\b", line) and re.search(r"(?i)\banna\b", line)]
        numbers = [float(n) for line in holding for n in re.findall(r"\d+(?:\.\d+)?", line)]
        assert any(abs(n - amount) < 0.006 for n in numbers), (name, done.stdout)
