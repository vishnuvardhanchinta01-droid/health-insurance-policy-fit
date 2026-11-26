"""E3: rate-table sanity. Inside every (policy, variant, zone, family type, tenure) group the premium must not fall (a) as the age band rises at a fixed sum insured, (b) as the sum insured rises at a fixed age band.
Equal premiums are not a violation. Each violation is one row: the lower-ranked cell and the higher-ranked cell with their pages."""
import csv, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "cost"))
from premium import band_range

groups = defaultdict(list); n_cells = 0
for pol in ("tata_medicare_plus", "care_classic", "niva_reassure", "niva_aspire"):
    for r in csv.DictReader(open(ROOT / f"data/parsed/rates/{pol}.csv", newline="")):
        groups[(pol, r["plan_or_variant"], r["zone"], r["family_type"], r["tenure_years"])].append(r); n_cells += 1
rows, n_pairs = [], 0
for g, rs in groups.items():
    for axis in ("age", "si"):
        lines = defaultdict(list)
        for r in rs:
            lines[(r["sum_insured"] if axis == "age" else r["age_band"])].append(r)
        for key, cells in lines.items():
            cells.sort(key=lambda r: band_range(r["age_band"])[0] if axis == "age" else int(r["sum_insured"]))
            for lo, hi in zip(cells, cells[1:]):
                n_pairs += 1
                if int(hi["premium"]) < int(lo["premium"]):
                    rows.append(dict(policy=g[0], variant=g[1], zone=g[2], family_type=g[3], tenure=g[4], axis="age_band" if axis == "age" else "sum_insured", fixed=("SI=" + key) if axis == "age" else ("band=" + key),
                                     lower_cell=f"{lo['age_band']}|SI {lo['sum_insured']}|Rs {lo['premium']}|p{lo['source_page']}", higher_cell=f"{hi['age_band']}|SI {hi['sum_insured']}|Rs {hi['premium']}|p{hi['source_page']}", fall_rs=int(lo["premium"]) - int(hi["premium"])))
with open(ROOT / "eval/phase8/rate_monotonicity.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["policy", "variant", "zone", "family_type", "tenure", "axis", "fixed", "lower_cell", "higher_cell", "fall_rs"]); w.writeheader(); w.writerows(rows)
print("cells", n_cells, "groups", len(groups), "adjacent pairs", n_pairs, "violations", len(rows))
from collections import Counter
print(Counter((r["policy"], r["axis"]) for r in rows)); print(Counter((r["policy"], r["variant"], r["family_type"], r["axis"]) for r in rows).most_common(15))
for r in rows[:12]: print(r)
