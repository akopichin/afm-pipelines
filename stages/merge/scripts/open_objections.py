"""Print what a reviewer never accepted: stages whose last check ended with review_patience, not with a pass."""

import json
import sys
from pathlib import Path


def main():
    checks = {}
    # A notice is any text a stage printed, so split on newlines only.
    for line in (Path(sys.argv[1]).parent / "notices.jsonl").read_text("utf-8", "replace").split("\n"):
        if '"verify_result"' not in line:
            continue
        try:
            notice = json.loads(line)
        except ValueError:
            continue
        if notice.get("type") == "verify_result":
            checks.setdefault(notice["stage_id"], []).append(notice["data"])
    disputed = {stage: seen for stage, seen in checks.items() if seen[-1].get("verdict") == "accepted_stalemate"}
    if not disputed:
        print("No open objections.")
    for stage, seen in disputed.items():
        objection = next((c for c in reversed(seen) if c.get("verdict") == "needs_changes"), {})
        print(f"Stage {stage}: {objection.get('reason', 'the objection is not recorded')}")
        print(f"  Full report: {objection.get('report_path', 'none')}")


if __name__ == "__main__":
    main()
