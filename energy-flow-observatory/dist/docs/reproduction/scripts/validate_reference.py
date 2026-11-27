"""Compare the browser allocation with independent linear programs.

Run from any directory with Python 3, Node.js, NumPy and SciPy installed.
The validator reads the shipped snapshot and constructs its own capacities
and constraints. No network access or API key is needed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess

import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, csr_matrix, hstack, vstack

ROOT = Path(__file__).resolve().parents[1]
OPTIONS = {"primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9}


def lp(c, A=None, b=None, E=None, e=None, bounds=None):
    result = linprog(c, A_ub=A, b_ub=b, A_eq=E, b_eq=e, bounds=bounds, method="highs", options=OPTIONS)
    if not result.success:
        raise AssertionError(f"Independent LP failed: {result.message}")
    return result


def construct(panel, options):
    """Build the transportation constraints without importing browser code."""
    base = np.asarray(panel["baseline"], dtype=float)
    sources = panel.get("sourceCodes") or [x["code"] for x in panel["sources"]]
    targets = panel.get("targetCodes") or [x["code"] for x in panel["targets"]]
    n, m = base.shape
    supply, demand = base.sum(axis=1), base.sum(axis=0)
    h, r = options["spareSupply"], options["linkExpansion"]
    cuts = {s["code"]: s["cut"] for s in options.get("shocks", [])}
    capacities = np.array([(1 - cuts[c]) * supply[i] if c in cuts else (1 + h) * supply[i] for i, c in enumerate(sources)])
    corridor = options.get("corridor")
    pairs, upper, baseline = [], [], []
    for i, source in enumerate(sources):
        for j, target in enumerate(targets):
            allowed = base[i, j] > 0 if options["routeMode"] == "existing" else source != target
            if not allowed:
                continue
            u = (1 + r) * base[i, j] if options["routeMode"] == "existing" else min((1 + h) * supply[i], demand[j])
            if corridor and source == corridor["sourceCode"] and target in corridor["targetCodes"]:
                u = (1 - corridor["cut"]) * base[i, j]
            pairs.append((i, j))
            upper.append(u)
            baseline.append(base[i, j])
    size = len(pairs)
    ix = np.arange(size)
    rows = coo_matrix((np.ones(size), ([i for i, _ in pairs], ix)), shape=(n, size)).tocsr()
    cols = coo_matrix((np.ones(size), ([j for _, j in pairs], ix)), shape=(m, size)).tocsr()
    return {
        "sources": sources, "targets": targets, "pairs": pairs, "baseline": np.array(baseline),
        "upper": np.array(upper), "supply": capacities, "demand": demand,
        "rows": rows, "cols": cols, "A": vstack([rows, cols], format="csr"),
        "b": np.r_[capacities, demand], "total": float(base.sum()), "size": size,
    }


def reference(problem):
    k = problem["size"]
    A, b = problem["A"], problem["b"]
    bounds = list(zip(np.zeros(k), problem["upper"]))
    E = csr_matrix(np.ones((1, k)))
    first = lp(-np.ones(k), A, b, bounds=bounds)
    served = float(-first.fun)
    fairness_A = vstack([
        hstack([A, csr_matrix((A.shape[0], 1))]),
        hstack([-problem["cols"], csr_matrix(problem["demand"].reshape(-1, 1))]),
    ], format="csr")
    second = lp(np.r_[np.zeros(k), -1], fairness_A, np.r_[b, np.zeros(len(problem["demand"]))],
                hstack([E, csr_matrix((1, 1))]), [served], bounds + [(0, 1)])
    fairness = float(second.x[-1])
    floor = max(0, fairness - 1e-9)
    identity = scipy.sparse.eye(k, format="csr")
    third_A = vstack([
        hstack([A, csr_matrix((A.shape[0], k))]),
        hstack([-problem["cols"], csr_matrix((len(problem["demand"]), k))]),
        hstack([identity, -identity]),
        hstack([-identity, -identity]),
    ], format="csr")
    third_b = np.r_[b, -floor * problem["demand"], problem["baseline"], -problem["baseline"]]
    third = lp(np.r_[np.zeros(k), np.ones(k)], third_A, third_b,
               hstack([E, csr_matrix((1, k))]), [served], bounds + [(0, None)] * k)
    return served, fairness, float(third.fun), bounds, E


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def validate_case(case, panel):
    problem = construct(panel, case["options"])
    served, fairness, l1, bounds, E = reference(problem)
    browser = case["result"]
    metrics = browser["metrics"]
    values = {(e["source"], e["target"]): e["flow"] for e in browser["edges"]}
    x = np.array([values[(problem["sources"][i], problem["targets"][j])] for i, j in problem["pairs"]])
    tolerance = max(1e-6, problem["total"] * 2e-9)
    errors = {
        "service_million_barrels": abs(metrics["served"] - served),
        "minimum_service_fraction": abs(metrics["minimumServiceFraction"] - fairness),
        "absolute_flow_change_million_barrels": abs(metrics["l1Change"] - l1),
    }
    floor = max(0, metrics["minimumServiceFraction"] - 1e-9)
    violation = max(0, float(np.max(problem["A"] @ x - problem["b"])),
                    float(np.max(-x)), float(np.max(x - problem["upper"])),
                    float(np.max(floor * problem["demand"] - problem["cols"] @ x)),
                    abs(float(x.sum()) - metrics["served"]))
    certificate = abs(sum(a["capacity"] for a in browser["cut"]) - served)
    l1_identity = abs(metrics["l1Change"] - (metrics["lost"] + 2 * metrics["positiveReallocation"]))
    require(errors["service_million_barrels"] < tolerance, f"Service disagreement: {case['id']}: {errors}")
    require(errors["minimum_service_fraction"] < 2e-8, f"Fairness disagreement: {case['id']}: {errors}")
    require(errors["absolute_flow_change_million_barrels"] < 10 * tolerance, f"L1 disagreement: {case['id']}: {errors}")
    require(violation < tolerance, f"Infeasible allocation: {case['id']}: {violation}")
    require(certificate < tolerance, f"Cut certificate failed: {case['id']}")
    require(l1_identity < tolerance, f"Flow-change identity failed: {case['id']}")
    result = {
        "id": case["id"], "edges": problem["size"],
        "baseline_million_barrels": problem["total"], "served_million_barrels": served,
        "minimum_service_fraction": fairness, "l1_change_million_barrels": l1,
        "objective_errors": errors, "maximum_primal_violation_million_barrels": violation,
        "cut_certificate_error_million_barrels": certificate, "l1_identity_error_million_barrels": l1_identity,
    }
    envelope_checks = []
    if "envelopes" in case:
        rows = case["envelopes"]["rows"]
        # Check all buyers for toy examples and three representative buyers in the real panel.
        selected = rows if case["product"] == "toy" else sorted(rows, key=lambda row: row["demand"], reverse=True)[:2] + [row for row in rows if row["code"] == 251]
        for item in selected:
            j = problem["targets"].index(item["code"])
            c = problem["cols"].getrow(j).toarray().ravel()
            minimum = lp(c, problem["A"], problem["b"], E, [served], bounds).fun
            maximum = -lp(-c, problem["A"], problem["b"], E, [served], bounds).fun
            error = max(abs(minimum - item["minimumService"]), abs(maximum - item["maximumService"]))
            require(error < tolerance, f"Envelope disagreement: {case['id']}, {item['code']}")
            envelope_checks.append({"country_code": item["code"], "error_million_barrels": error})
    result["envelope_checks"] = envelope_checks
    curve_checks = []
    if "curve" in case:
        curve = case["curve"]
        previous = {mode: problem["total"] for mode in ("existing", "complete")}
        for point in curve["directChecks"]:
            q = point["severity"]
            for mode in ("existing", "complete"):
                options = {**case["options"], "routeMode": mode}
                if options.get("corridor"):
                    options["corridor"] = {**options["corridor"], "cut": q}
                else:
                    options["shocks"] = [{**shock, "cut": q} for shock in options["shocks"]]
                check = construct(panel, options)
                maximum = -lp(-np.ones(check["size"]), check["A"], check["b"], bounds=list(zip(np.zeros(check["size"]), check["upper"]))).fun
                error = abs(maximum - point[mode])
                require(error < tolerance, f"Severity disagreement: {case['id']}, {q}, {mode}")
                require(maximum <= previous[mode] + tolerance, f"Severity monotonicity failed: {case['id']}")
                previous[mode] = maximum
                if len(options.get("shocks", [])) == 1:
                    source = options["shocks"][0]["code"]
                    i = check["sources"].index(source)
                    source_baseline = float(np.asarray(panel["baseline"])[i].sum())
                    full_loss = problem["total"] - curve["directChecks"][-1][mode]
                    hinge_loss = max(0, full_loss - (1 - q) * source_baseline)
                    require(abs((problem["total"] - maximum) - hinge_loss) < tolerance, f"Single-source hinge failed: {case['id']}")
                curve_checks.append({"severity": q, "route_mode": mode, "error_million_barrels": error})
    result["curve_checks"] = curve_checks
    result["status"] = "passed"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "review" / "validation-results.json")
    args = parser.parse_args()
    data_path = ROOT / "dist" / "data" / "energy-data.json"
    data = json.loads(data_path.read_text())
    generated = subprocess.run(["node", str(ROOT / "scripts" / "export_cases.mjs")], check=True, text=True, capture_output=True)
    fixtures = json.loads(generated.stdout)
    results = []
    for case in fixtures["cases"]:
        panel = case.get("panel") or data["products"][case["product"]]["panels"][str(case["year"]) ]
        results.append(validate_case(case, panel))
        print(f"Passed {case['id']}", flush=True)
    lookup = {item["id"]: item for item in results}
    comparisons = []
    for item in results:
        if not item["id"].endswith("-existing"):
            continue
        alternate = lookup.get(item["id"].removesuffix("-existing") + "-complete")
        if alternate:
            tolerance = max(1e-6, item["baseline_million_barrels"] * 2e-9)
            require(alternate["served_million_barrels"] + tolerance >= item["served_million_barrels"], f"Route-support monotonicity failed: {item['id']}")
            comparisons.append(item["id"].removesuffix("-existing"))
    report = {
        "schema_version": 1,
        "purpose": "Numerical verification of the shipped capacity model, not validation of historical predictions",
        "snapshot_sha256": hashlib.sha256(data_path.read_bytes()).hexdigest(),
        "solver_sha256": hashlib.sha256((ROOT / "dist" / "solver.js").read_bytes()).hexdigest(),
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "node": subprocess.check_output(["node", "--version"], text=True).strip()},
        "reference_solver": "SciPy linprog with HiGHS",
        "reference_solver_options": OPTIONS,
        "fairness_floor_relaxation": 1e-9,
        "comparison_tolerances": {
            "quantity_million_barrels": "max(1e-6, baseline_total * 2e-9)",
            "minimum_service_fraction": 2e-8,
            "absolute_flow_change_million_barrels": "10 * quantity_tolerance",
            "note": "Observed discrepancies are reported separately from acceptance tolerances",
        },
        "random_seed": fixtures["seed"],
        "case_count": len(results),
        "route_support_comparisons": comparisons,
        "maximum_errors": {
            "service_million_barrels": max(x["objective_errors"]["service_million_barrels"] for x in results),
            "minimum_service_fraction": max(x["objective_errors"]["minimum_service_fraction"] for x in results),
            "absolute_flow_change_million_barrels": max(x["objective_errors"]["absolute_flow_change_million_barrels"] for x in results),
            "primal_violation_million_barrels": max(x["maximum_primal_violation_million_barrels"] for x in results),
            "cut_certificate_million_barrels": max(x["cut_certificate_error_million_barrels"] for x in results),
            "l1_identity_million_barrels": max(x["l1_identity_error_million_barrels"] for x in results),
        },
        "cases": results,
        "status": "passed",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"case_count": report["case_count"], "maximum_errors": report["maximum_errors"], "status": report["status"]}, indent=2))


if __name__ == "__main__":
    main()
