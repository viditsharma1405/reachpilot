"""Merge research batches into the canonical dataset (JSON + CSV exports).

Usage:  python3 data/build_dataset.py
Every record must carry source URLs; records without them are rejected.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).parent
VERIFIED_ON = "2026-12-05"
REQUIRED = ["slug", "name", "website", "domain", "description", "industry", "headquarters", "source_urls", "founders"]


def main() -> None:
    startups = []
    for path in sorted((HERE / "research").glob("batch*.json")):
        startups.extend(json.loads(path.read_text()))

    slugs = set()
    for s in startups:
        missing = [k for k in REQUIRED if not s.get(k)]
        assert not missing, f"{s.get('slug')}: missing {missing}"
        assert s["slug"] not in slugs, f"duplicate slug {s['slug']}"
        slugs.add(s["slug"])
        s.setdefault("verification_status", "verified")
        s["last_verified"] = VERIFIED_ON
        for f in s["founders"]:
            assert f.get("source_urls"), f"{s['slug']}/{f['full_name']}: founder without sources"
            f.setdefault("verification_status", "verified")
            f.setdefault("linkedin_url", None)
            f.setdefault("public_email", None)          # never guessed; only if publicly listed
            f.setdefault("email_status", "not_found")
            f.setdefault("email_source_url", None)
            f.setdefault("hometown", None)      # only when a cited source states it
            f.setdefault("activities", [])      # olympiads, teams, communities (cited)
            f["last_verified"] = VERIFIED_ON

    patterns = json.loads((HERE / "research" / "email_patterns.json").read_text())
    for s in startups:
        ev = patterns.get(s["slug"])
        s["email_pattern"] = ev  # company FORMAT evidence only (never an individual's address)
        if ev:
            for f in s["founders"]:
                if f.get("email_status", "not_found") == "not_found":
                    f["email_status"] = "pattern_evidence"

    startups.sort(key=lambda s: s["name"].lower())
    (HERE / "startups.json").write_text(json.dumps(startups, indent=2, ensure_ascii=False) + "\n")

    with open(HERE / "startups.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["slug", "name", "website", "industry", "headquarters", "founded_year", "funding_stage",
                    "tags", "technologies", "verification_status", "last_verified", "source_urls"])
        for s in startups:
            w.writerow([s["slug"], s["name"], s["website"], s["industry"], s["headquarters"], s.get("founded_year"),
                        s.get("funding_stage"), "; ".join(s.get("tags", [])), "; ".join(s.get("technologies", [])),
                        s["verification_status"], s["last_verified"], " ".join(s["source_urls"])])

    n_founders = 0
    with open(HERE / "founders.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["startup_slug", "full_name", "designation", "education", "previous_companies",
                    "public_email", "email_status", "verification_status", "source_urls"])
        for s in startups:
            for f in s["founders"]:
                n_founders += 1
                w.writerow([s["slug"], f["full_name"], f["designation"], "; ".join(f.get("education", [])),
                            "; ".join(f.get("previous_companies", [])), f["public_email"] or "",
                            f["email_status"], f["verification_status"], " ".join(f["source_urls"])])

    by_ind: dict[str, int] = {}
    for s in startups:
        by_ind[s["industry"]] = by_ind.get(s["industry"], 0) + 1
    partial = sum(1 for s in startups for f in s["founders"] if f["verification_status"] != "verified")
    print(f"{len(startups)} startups, {n_founders} founders ({partial} partially verified); "
          f"email-format evidence for {sum(1 for s in startups if s.get('email_pattern'))} companies")
    print("by industry:", dict(sorted(by_ind.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
