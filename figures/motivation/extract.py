"""Export measured trace volumes, staging decisions and context-parallel reads."""

import ast
import csv
import json
import sys
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MIB = 2**20
GIB = 2**30


def load_json(path):
    return json.loads(path.read_text())


def records(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def equal(a, b):
    assert isclose(float(a), float(b), abs_tol=1e-6), (a, b)


def replay_volumes(experiments, archive):
    # The CP summary counts repeated reads by different ranks. Match the
    # workload against its raw control to count each expert ID exactly once.
    previous = experiments.parent / "02-previous-experiments"
    (cp32,) = [
        row for row in records(previous / "06-cp-r3/results.csv") if row["condition"] == "CP32"
    ]
    rows = records(archive.parent / "01-results/tables/02-r3-e2e.csv")
    runs = {r["run"]: r for r in rows if r["mode"] == "routed"}
    control, raw = (runs["uncut-cp32-" + codec] for codec in ("zstd", "raw"))
    equal(control["read_GiB"], cp32["baseline_read_gib"])
    equal(control["read_s"], cp32["baseline_read_s"])
    for key in ("samples", "tokens", "micro_batches", "docs_per_batch", "window_s"):
        assert raw[key] == control[key]
    n = int(raw["samples"])
    tokens = int(raw["tokens"])
    size = int(raw["stored_bytes"])
    receipt = load_json(archive.parent / "05-evidence/r3/uncut-cp32-raw/routed.json")
    assert size == sum(receipt["read_bytes"].values()) == tokens * 40 * 8
    assert n == int(raw["micro_batches"]) * int(raw["docs_per_batch"]) == 512

    (single,) = [r for r in records(archive / "tables/volume.csv") if r["depth"] == "1"]
    fixed_n = int(single["samples"])
    fixed_tokens = fixed_n * 524288
    fixed_size = fixed_tokens * 40 * 8
    equal(fixed_size / GIB, single["r3_gib"])
    for depth, r in zip((5, 6), records(experiments / "02-oldest-first/results.csv"), strict=True):
        equal(depth * fixed_size / GIB, r["r3_gib"])
    return [
        {"traces": fixed_n, "tokens": fixed_tokens, "r3_bytes": fixed_size},
        {"traces": n, "tokens": tokens, "r3_bytes": size, "window_s": float(raw["window_s"])},
    ]


def cp_reads(archive, batch):
    """Independent readers of every sample, unlike the packed control in replay_volumes."""
    rows = records(archive.parent / "01-results/tables/02-r3-e2e.csv")
    evidence = archive.parent / "05-evidence/r3"
    source = archive.parent / "03-code/prime-rl-sii/dev/setup/qwen36-r3-rdma"
    plans = load_json(source / "uncut-results.json")
    trials = []
    for cp in (4, 32):
        pair = plans[str(cp)]
        assert pair["raw"]["plan_sha256"] == pair["zstd"]["plan_sha256"]
        for codec in ("raw", "zstd"):
            name = f"uncut-cp{cp}-{codec}"
            (run,) = [r for r in rows if r["run"] == name and r["mode"] == "zigzag"]
            log = load_json(evidence / name / "zigzag.json")
            assert log["mode"] == "zigzag" and int(run["cp"]) == cp and run["codec"] == codec
            assert int(run["tokens"]) == batch["tokens"]
            assert int(run["samples"]) == int(run["storage_chunks"]) == batch["traces"]
            assert int(run["chunking"]) == 1
            # Each rank verifies two token ranges. Both occupy a single frame
            # for a compressed sample, but raw storage permits two range reads.
            checks = 2 * cp * batch["traces"]
            assert int(run["verified"]) == log["verified"] == checks
            requests = log["requests"]["regions"]
            assert int(run["regions"]) == requests == (checks if codec == "raw" else checks // 2)
            stored = int(run["stored_bytes"])
            assert stored == pair[codec]["encoded_bytes"]
            read = sum(log["read_bytes"].values())
            equal(read / GIB, run["read_GiB"])
            if codec == "raw":
                assert read == stored == batch["r3_bytes"]
            else:
                assert read == cp * stored
            trials.append(
                {
                    "cp": cp,
                    "codec": codec,
                    "stored_bytes": stored,
                    "read_bytes": read,
                    "regions": requests,
                }
            )
    return trials


def delivery(archive):
    """Check the local vs. mixed replay and the independent GPFS write rates."""
    raw = archive / "results"
    cases = {}
    identities = {}
    for row in records(archive / "tables/paced.csv"):
        name = row["case"]
        run = load_json(raw / "paced" / (name + ".json"))
        assert run["verified"] and len(run["samples"]) == 256
        equal(run["wall_s"], row["wall_s"])
        by_site = {}
        for site in run["mib_s"]:
            samples = [s for s in run["samples"] if s["site"] == site]
            by_site[site] = {
                "count": len(samples),
                "bytes": sum(s["bytes"] for s in samples),
                "last_ready_s": max(s["ready_s"] for s in samples),
            }
        cases[name] = {"wall_s": run["wall_s"], "sites": by_site}
        identities[name] = {s["id"]: (s["bytes"], s["crc"]) for s in run["samples"]}
    assert identities["onsite"] == identities["mixed"]

    # Each GPFS write served both read tests. Count the write only once.
    writes = []
    for row in records(archive / "tables/fast-gpfs.csv"):
        if row["path"] != "gpfs":
            continue
        folder = "paced" if row["target_mib_s"] == "1024" else "fast3072"
        run = load_json(raw / folder / f"fast-{row['lanes']}-write.json")
        size = sum(s["bytes"] for s in run["samples"])
        assert size == int(row["bytes"]) and len(run["samples"]) == 85
        equal(run["wall_s"], row["write_through_s"])
        writes.append({"bytes": size, "write_s": run["wall_s"]})
    assert len(writes) == 4
    return {"replay": cases, "gpfs_writes": writes}


def export(experiments, archive):
    raw = archive / "results"

    def baseline(index):
        (directory,) = experiments.glob(f"{index:02d}-*")
        return records(directory / "results.csv")

    def trial(name, samples, time, key="read_s"):
        d = load_json(raw / (name + ".json"))
        assert d["verified"] and len(d["samples"]) == samples
        assert sum(r["bytes"] for r in d["samples"]) == d["bytes"]
        assert len({r["id"] for r in d["samples"]}) == samples
        equal(d[key], time)
        assert 0 < max(s["ready_s"] for s in d["samples"]) <= d["read_s"]
        return d

    def completions(d):
        return sorted(round(s["ready_s"] * 1000) for s in d["samples"])

    (route,) = baseline(1)
    links = load_json(raw / "route/train-host.json")["links"]
    network = {l["src"] + "-" + l["dst"]: [l["mib_s"], l["latency_ms"]] for l in links}
    waves = []
    for j, row in enumerate(records(experiments / "01-trainer-routing/waves.csv")):
        d = load_json(raw / f"route/wave-{j}-nearest.json")
        assert d["strategy"] == "nearest" and len(d["samples"]) == 64
        equal(d["wall_s"], row["baseline_time"])
        equal(d["first_hop_s"] + d["read_s"], d["wall_s"])
        equal(d["bytes"] * 2 / GIB, row["baseline_wire_gib"])
        waves.append({"bytes": d["bytes"], "stage_s": d["first_hop_s"], "read_s": d["read_s"]})
    assert len(waves) == 4
    equal(sum(w["stage_s"] + w["read_s"] for w in waves), route["baseline_time"])
    equal(sum(w["bytes"] * 2 for w in waves) / GIB, route["baseline_wire_gib"])
    data = {
        "batches": replay_volumes(experiments, archive),
        "delivery": delivery(archive),
        "route": {"links_mib_s_ms": network, "free_gib": 12, "waves": waves},
    }
    queue = []
    for depth, row in enumerate(baseline(2), 5):
        d = trial(f"main/age-{depth}", 256, row["baseline_time"])
        assert d["counts"]["slow"] == int(row["baseline_old_remote"])
        roster = load_json(raw / f"main/roster-{depth}-stratified.json")
        assert roster["n_old_far"] == d["counts"]["slow"]
        assert len(roster["near"]) == 768 and len(roster["far"]) == depth * 256 - 768
        equal(sum(roster["used"]) / GIB, row["queue_gib"])
        equal(roster["capacity"][0] / GIB, row["near_gib"])
        last_local = max(s["ready_s"] for s in d["samples"] if s["site"] == "local")
        assert last_local < min(s["ready_s"] for s in d["samples"] if s["site"] == "slow")
        queue.append(
            {
                "batches": depth,
                "queue_gib": float(row["queue_gib"]),
                "local_slots": len(roster["near"]),
                "local_gib": float(row["near_gib"]),
                "slow": d["counts"]["slow"],
                "read_s": d["read_s"],
                "last_local_s": last_local,
                "ready_ms": completions(d),
            }
        )
    data["queue"] = queue
    (memory,) = baseline(3)
    d = trial("main/remote", 256, memory["baseline_read_s"])
    assert d["counts"] == {"slow": 256}
    # Confirm the saved objects are the same batch. Persistence ran in a
    # separate shared-mount setup, so only the remote read is timed here.
    persisted = load_json(raw / "main/persist.json")
    assert {s["id"]: s["bytes"] for s in persisted["samples"]} == {
        s["id"]: s["bytes"] for s in d["samples"]
    }
    assert sum(w["bytes"] for w in waves) == d["bytes"]
    links = load_json(raw / "main/slow-host.json")["links"]
    network = {l["src"] + "-" + l["dst"]: [l["mib_s"], l["latency_ms"]] for l in links}
    data["memory"] = {
        "bytes": d["bytes"],
        "read_s": d["read_s"],
        "slow_mib_s_ms": network["slow-train"],
        "ready_ms": completions(d),
    }
    # Slow holds the original buffers throughout. Its pool limit in source.py
    # applies across the whole run, unlike the per-trace Local and Fast quotas.
    slow = load_json(raw / "main/slow-tail.json")
    base = load_json(raw / "main/slow-base.json")
    assert sum(s["bytes"] for s in base["samples"] + slow["samples"]) == slow["used"]
    source = ast.parse((archive / "source.py").read_text())
    (limit,) = [
        stmt.value
        for stmt in source.body
        if isinstance(stmt, ast.Assign) and getattr(stmt.targets[0], "id", None) == "limit"
    ]
    pool_gib = ast.literal_eval(limit.value)["slow"]
    assert 0 < slow["used"] < pool_gib * GIB
    layouts = []
    # The zero-padded file is the completed re-run on the replacement host.
    pairs = [("096-96-k2", "96-96-k16"), ("106-86-k16", "106-86-k64")]
    for (case, other), row in zip(pairs, baseline(5), strict=True):
        a, b, _ = case.split("-")
        d = trial("main/split-" + case, 256, row["baseline_time"], "e2e_s")
        equal(d["read_s"], row["baseline_read_s"])
        equal(d["by_site"]["slow"] / GIB, row["baseline_slow_gib"])
        used = [d["by_site"][site] // 256 // MIB for site in ("local", "fast")]
        assert all(
            [s["by_site"][site] / MIB for site in ("local", "fast")] == used for s in d["samples"]
        )
        assert sum(used) == 160 and all(s["by_site"]["slow"] / MIB > 16 for s in d["samples"])
        assert [int(a) - used[0], int(b) - used[1]] == [16, 16]
        # Only compare the two measured runs for this quota pair. Export the
        # faster run's per-site volumes and tail location, never its timings.
        fast = trial("main/split-" + other, 256, row["optimized_time"], "e2e_s")
        assert fast["e2e_s"] < d["e2e_s"]
        assert {s["id"]: (s["bytes"], s["crc"]) for s in d["samples"]} == {
            s["id"]: (s["bytes"], s["crc"]) for s in fast["samples"]
        }
        sites = ["local", "fast", "slow"]
        assigned = [fast["by_site"].get(site, 0) for site in sites]
        assert sum(assigned) == fast["bytes"]
        equal(assigned[2] / GIB, row["optimized_slow_gib"])
        # stage.py keeps all non-R3 fields in a single tail. Identify it
        # from the frame counts and check the decision for every sample.
        block = 160 * MIB // int(other.split("-k")[1])
        tails = set()
        for sample in fast["samples"]:
            sizes = sample["by_site"]
            assert sizes["local"] <= int(a) * MIB and sizes["fast"] <= int(b) * MIB
            tail = sample["bytes"] - 160 * MIB
            (site,) = [k for k in sites if sizes[k] - (sample["frames"][k] - 1) * block == tail]
            tails.add(site)
        (tail_site,) = tails
        layouts.append(
            {
                "capacity_mib": [int(a), int(b)],
                "resident_mib": used,
                "slow_bytes": d["by_site"]["slow"],
                "best_read_bytes": assigned,
                "tail_site": tail_site,
                "stage_s": d["plan_and_stage_s"],
                "read_s": d["read_s"],
                "total_s": d["e2e_s"],
            }
        )
    data["space"] = {
        "slow_free_bytes": pool_gib * GIB - slow["used"],
        "links_mib_s_ms": network,
        "cases": layouts,
    }
    data["cp_reads"] = cp_reads(archive, data["batches"][1])
    return data


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python3 extract.py /path/to/01-new-experiments /path/to/06-simulation")
    data = export(Path(sys.argv[1]), Path(sys.argv[2]))
    (ROOT / "observations.json").write_text(json.dumps(data, indent=2) + "\n")
