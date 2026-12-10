"""Publish aggregate catalog health only. Never queries or exports user tables."""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


def main():
    with psycopg.connect(os.environ["WORKER_DATABASE_URL"], row_factory=dict_row) as conn:
        total = conn.execute("select count(*) as n from internships where status='open'").fetchone()["n"]
        rows = conn.execute("""select distinct on(source_id) source_id,status,finished_at,fetched,created,updated,closed,errors
            from ingest_runs where finished_at is not null order by source_id,finished_at desc""").fetchall()
        latest = conn.execute("select max(finished_at) as at from ingest_runs where status in ('ok','partial') and fetched>0").fetchone()["at"]
    age = (datetime.now(UTC) - latest).total_seconds() if latest else None
    healthy = total > 0 and age is not None and age < 5400
    data = {"healthy": healthy, "checkedAt": datetime.now(UTC).isoformat(), "openListings": total, "lastSuccessfulIngest": latest, "sources": rows}
    Path("data").mkdir(exist_ok=True)
    Path("data/health.json").write_text(json.dumps(data, default=str, indent=2) + "\n", encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"## Catalog health\n\nOpen listings: {total:,}. Fresh: {healthy}.\n\n| Source | Result | Fetched | Errors |\n|---|---|---:|---:|\n")
            for r in rows:
                f.write(f"| {r['source_id']} | {r['status']} | {r['fetched']} | {r['errors']} |\n")
    print(json.dumps({"healthy": healthy, "openListings": total, "ageSeconds": age}))


if __name__ == "__main__":
    main()
