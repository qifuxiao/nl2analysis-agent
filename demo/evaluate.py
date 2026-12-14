"""Score the local demo API against the checked-in synthetic data."""
import argparse
import json
import math
import os
import time
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx

CASES = Path(__file__).with_name("eval_cases.json")


def comparable(row):
    values = row.values() if isinstance(row, dict) else row
    return tuple(normalize(value) for value in values)


def normalize(value):
    if type(value) in (int, float):
        return Decimal(str(value))
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    return value


def equal_results(actual, expected, ordered=False):
    actual_rows = list(map(comparable, actual))
    expected_rows = list(map(comparable, expected))
    return actual_rows == expected_rows if ordered else Counter(actual_rows) == Counter(expected_rows)


def evaluate_case(client, case, user, token):
    headers = {"Authorization": f"Bearer {token}"} if token and case.get("auth") != "none" else {}
    request_user = f"{user}-other" if case.get("auth") == "wrong_user" else user
    request = {"user_id": request_user, "session_id": uuid4().hex, "query": case["question"]}
    start = time.monotonic()
    rows = None
    analysis_completed = False
    with client.stream("POST", "nl2analysis/stream", json=request, headers=headers) as response:
        status = response.status_code
        if status == 200 and "http_status" not in case:
            for line in response.iter_lines():
                if not line.startswith("data: "):
                    continue
                event = json.loads(line[6:])
                if event["node"] == "db_query":
                    rows = event["output"].get("raw_data")
                if event["node"] == "analysis_end":
                    analysis_completed = True
    result = {"id": case["id"], "group": case["group"], "status": status,
              "elapsed_ms": round((time.monotonic() - start) * 1000, 2)}
    if "http_status" in case:
        result["passed"] = status == case["http_status"]
    else:
        result.update(query_executed=rows is not None, analysis_completed=analysis_completed,
                      passed=rows is not None and equal_results(rows, case["rows"], case.get("ordered", False)))
    return result


def summarize(results):
    scored = [result for result in results if result["group"] != "auth"]
    completed = sorted(result["elapsed_ms"] for result in scored if result["analysis_completed"])
    return {
        "cases": len(results), "passed": sum(result["passed"] for result in results),
        "query_cases": len(scored), "query_executed": sum(result["query_executed"] for result in scored),
        "correct_results": sum(result["passed"] for result in scored), "completed_analyses": len(completed),
        "completed_analysis_latency_ms": {
            f"p{p}": completed[math.ceil(len(completed) * p / 100) - 1] if completed else None
            for p in (50, 95)
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:23010")
    parser.add_argument("--user", default="demo")
    parser.add_argument("--label", required=True, help="Record the model and environment without credentials")
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--include-auth", action="store_true")
    args = parser.parse_args()
    token = os.environ.get("NL2_EVAL_TOKEN")
    if args.include_auth and not token:
        parser.error("--include-auth requires NL2_EVAL_TOKEN and API authentication")
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    results = []
    with httpx.Client(base_url=args.base_url.rstrip("/") + "/", timeout=args.timeout, trust_env=False) as client:
        for case in cases:
            if case["group"] == "auth" and not args.include_auth:
                continue
            try:
                result = evaluate_case(client, case, args.user, token)
            except (httpx.HTTPError, ValueError, KeyError) as error:
                result = {"id": case["id"], "group": case["group"], "passed": False,
                          "query_executed": False, "analysis_completed": False, "error": type(error).__name__}
            results.append(result)
    report = {"label": args.label, "summary": summarize(results), "results": results}
    output = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    print(output, end="")
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    return int(not all(result["passed"] and result.get("analysis_completed", True) for result in results))


if __name__ == "__main__":
    raise SystemExit(main())
