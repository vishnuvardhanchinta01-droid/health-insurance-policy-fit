"""E2 plot only: reads eval/phase8/risk_coverage.csv (final system R1). Needs matplotlib, which the project venv lacks, so run it with the system python3 (read-only use, nothing installed)."""
import csv
from pathlib import Path
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parent.parent.parent
rows = list(csv.DictReader(open(ROOT / "eval/phase8/risk_coverage.csv")))
fig, ax = plt.subplots(figsize=(6, 4))
for var, label in (("top_retrieval_score", "top retrieval score"), ("verifier_plus_cited", "Verifier pass + cited chunks")):
    r = [x for x in rows if x["variant"] == var]
    ax.plot([float(x["coverage"]) for x in r], [float(x["accuracy"]) for x in r], "o-", label=label)
n = rows[0]["n_population"]
ax.set_title(f"Final system, 65 final questions ({n} answered)"); ax.set_xlabel("coverage (share of answers kept)")
ax.set_ylabel("accuracy among answered (correct only)"); ax.legend(fontsize=8); plt.tight_layout(); plt.savefig(ROOT / "eval/phase8/risk_coverage.png", dpi=120)
