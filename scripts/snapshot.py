"""Write the open listings to data/listings.json and data/README.md (a plain table, newest first)."""

import json
import os
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SQL = """
select i.id::text, i.title, coalesce(c.name, i.company_name) as company, i.locations, i.apply_url,
       i.season, i.year, i.fields, to_char(coalesce(i.posted_at, i.first_seen_at), 'YYYY-MM-DD') as posted
from internships i left join companies c on c.id = i.company_id
where i.status = 'open'
order by coalesce(i.posted_at, i.first_seen_at) desc
"""


def place(locs) -> str:
    labels = [(x.get("raw") if isinstance(x, dict) else str(x)) for x in (locs or [])]
    return labels[0] + (f" +{len(labels) - 1}" if len(labels) > 1 else "") if labels else ""


def main(out: str) -> None:
    with psycopg.connect(os.environ["WORKER_DATABASE_URL"], row_factory=dict_row) as conn:
        rows = conn.execute(SQL).fetchall()
    d = Path(out)
    d.mkdir(exist_ok=True)
    (d / "listings.json").write_text(json.dumps(rows, default=str, ensure_ascii=False, indent=0), encoding="utf-8")
    lines = [f"# Open internships ({len(rows):,})", "", "| Company | Role | Location | Posted |", "|---|---|---|---|"]
    for r in rows[:1500]:
        cell = lambda s: str(s or "").replace("|", "/").replace("\n", " ")  # noqa: E731
        lines.append(f"| {cell(r['company'])} | [{cell(r['title'])}]({r['apply_url']}) | {cell(place(r['locations']))} | {r['posted']} |")
    (d / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(rows)} open listings written")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data")
