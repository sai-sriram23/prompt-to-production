"""
UC-0C — Number That Looks Right
RICE enforced implementation:
  - Role:    Municipal budget analyst — per-ward per-category only
  - Intent:  Per-period growth table with formula shown and nulls flagged
  - Context: ward_budget.csv, 300 rows, 5 wards, 5 categories, 12 months,
             5 deliberate null actual_spend rows
  - Enforcement:
      1. No cross-ward/cross-category aggregation — refuse if attempted
      2. Null rows reported BEFORE computing, never silently skipped
      3. Formula shown alongside every growth result
      4. Refuse if --growth-type not specified (MoM or YoY)
"""
import argparse
import csv
import sys

# Fix Windows console Unicode encoding so em-dash and special chars print safely
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf-8-sig"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ── RICE: Context — expected CSV columns ──────────────────────────────────────
REQUIRED_COLUMNS = {"period", "ward", "category", "budgeted_amount", "actual_spend", "notes"}


def load_dataset(path: str) -> list[dict]:
    """
    Skill: load_dataset
    Read ward_budget.csv, validate columns, and report ALL null actual_spend
    rows (with period and notes reason) BEFORE returning data.
    RICE enforcement: never return data without printing the null report.
    """
    print(f"\n[UC-0C] Loading dataset: {path}")
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            fieldnames = set(reader.fieldnames or [])
    except FileNotFoundError:
        print(f"[UC-0C] ERROR: File not found: {path}")
        sys.exit(1)

    # Validate columns
    missing_cols = REQUIRED_COLUMNS - fieldnames
    if missing_cols:
        print(f"[UC-0C] ERROR: Missing required columns: {missing_cols}")
        sys.exit(1)

    print(f"[UC-0C] {len(rows)} rows loaded across {len(REQUIRED_COLUMNS)} columns.")

    # ── RICE enforcement rule 2: Report nulls BEFORE returning ────────────────
    null_rows = [
        r for r in rows
        if not r.get("actual_spend", "").strip()
    ]

    print(f"\n[UC-0C] NULL REPORT ({len(null_rows)} null actual_spend rows found):")
    if null_rows:
        for r in null_rows:
            reason = r.get("notes", "No reason given").strip()
            print(f"  ⚠  {r['period']} | {r['ward']} | {r['category']}")
            print(f"     Reason: {reason}")
    else:
        print("  None found — all rows have actual_spend values.")
    print()

    return rows


def compute_growth(
    data: list[dict],
    ward: str,
    category: str,
    growth_type: str
) -> list[dict]:
    """
    Skill: compute_growth
    Filter to one ward + category, compute per-period growth with formula shown.
    RICE enforcement:
      - Refuses cross-ward/cross-category aggregation
      - Refuses unknown growth_type
      - Flags null rows — never computes over them
      - Shows formula alongside every result
    """
    # ── Enforce: refuse aggregation requests ──────────────────────────────────
    if ward.upper() == "ALL" or category.upper() == "ALL":
        print("[UC-0C] REFUSAL: Cross-ward or cross-category aggregation is not supported.")
        print("  Provide a specific ward (e.g., 'Ward 1 – Kasba') and a specific category.")
        sys.exit(1)

    # ── Enforce: growth_type must be explicit ─────────────────────────────────
    if growth_type not in ("MoM", "YoY"):
        print(f"[UC-0C] REFUSAL: --growth-type '{growth_type}' is not valid.")
        print("  Please specify either 'MoM' (Month-over-Month) or 'YoY' (Year-over-Year).")
        sys.exit(1)

    # ── Filter to exact ward + category ───────────────────────────────────────
    filtered = [
        r for r in data
        if r["ward"].strip() == ward.strip() and r["category"].strip() == category.strip()
    ]

    if not filtered:
        print(f"[UC-0C] ERROR: No rows found for ward='{ward}' | category='{category}'.")
        print("  Check spelling and exact string matching (including dashes and special chars).")
        sys.exit(1)

    # Sort by period chronologically
    filtered.sort(key=lambda r: r["period"])
    print(f"[UC-0C] Computing {growth_type} growth for: {ward} | {category}")
    print(f"[UC-0C] {len(filtered)} periods found.\n")

    # ── Compute growth per period ──────────────────────────────────────────────
    results = []
    prev_spend = None
    prev_period = None

    for row in filtered:
        period = row["period"].strip()
        spend_str = row["actual_spend"].strip()
        notes = row.get("notes", "").strip()

        # Check for null
        is_null = not spend_str
        current_spend = None if is_null else float(spend_str)

        if is_null:
            # RICE enforcement rule 2: flag null, do not compute growth
            result = {
                "period":       period,
                "actual_spend": "NULL",
                "growth_rate":  "N/A",
                "formula":      f"Not computed — actual_spend is NULL. Reason: {notes}",
                "null_flag":    "NEEDS_REVIEW",
            }
        elif prev_spend is None:
            # First data point — no previous period to compare against
            result = {
                "period":       period,
                "actual_spend": f"{current_spend:.1f}",
                "growth_rate":  "N/A",
                "formula":      f"First data point — no prior {growth_type} period available.",
                "null_flag":    "",
            }
        else:
            # ── MoM or YoY growth formula ─────────────────────────────────────
            if growth_type == "MoM":
                if prev_spend == 0:
                    rate_str = "undefined (prior period = 0)"
                    formula = f"MoM = ({current_spend} - {prev_spend}) / {prev_spend} × 100 → undefined"
                else:
                    rate = (current_spend - prev_spend) / prev_spend * 100
                    sign = "+" if rate >= 0 else ""
                    rate_str = f"{sign}{rate:.1f}%"
                    formula = (
                        f"MoM = ({current_spend:.1f} - {prev_spend:.1f}) / {prev_spend:.1f} × 100"
                        f" = {rate_str}"
                    )
            else:  # YoY
                # Find same month previous year
                year, month = period.split("-")
                prev_year_period = f"{int(year)-1}-{month}"
                prev_year_rows = [r for r in filtered if r["period"].strip() == prev_year_period]
                if not prev_year_rows or not prev_year_rows[0]["actual_spend"].strip():
                    rate_str = "N/A — prior year period missing or null"
                    formula = f"YoY: prior period {prev_year_period} not available"
                else:
                    py_spend = float(prev_year_rows[0]["actual_spend"])
                    if py_spend == 0:
                        rate_str = "undefined (prior year = 0)"
                        formula = f"YoY = ({current_spend} - {py_spend}) / {py_spend} × 100 → undefined"
                    else:
                        rate = (current_spend - py_spend) / py_spend * 100
                        sign = "+" if rate >= 0 else ""
                        rate_str = f"{sign}{rate:.1f}%"
                        formula = (
                            f"YoY = ({current_spend:.1f} - {py_spend:.1f}) / {py_spend:.1f} × 100"
                            f" = {rate_str}"
                        )

            result = {
                "period":       period,
                "actual_spend": f"{current_spend:.1f}",
                "growth_rate":  rate_str,
                "formula":      formula,
                "null_flag":    "",
            }

        # Print row summary to console
        flag = f"  ⚠ {result['null_flag']}" if result["null_flag"] else ""
        print(f"  {result['period']}  spend={result['actual_spend']:>8}  {growth_type}={result['growth_rate']:>10}  {result['formula']}{flag}")

        results.append(result)

        # Advance previous pointer (only if current is not null)
        if not is_null:
            prev_spend = current_spend
            prev_period = period

    return results


def main():
    parser = argparse.ArgumentParser(description="UC-0C Budget Growth Calculator")
    parser.add_argument("--input",       required=True,  help="Path to ward_budget.csv")
    parser.add_argument("--ward",        required=True,  help="Exact ward name (e.g., 'Ward 1 – Kasba')")
    parser.add_argument("--category",    required=True,  help="Exact category name")
    parser.add_argument("--growth-type", required=True,  help="MoM or YoY")
    parser.add_argument("--output",      required=True,  help="Path to write growth_output.csv")
    args = parser.parse_args()

    # Skill 1: load_dataset (prints null report before returning)
    data = load_dataset(args.input)

    # Skill 2: compute_growth
    results = compute_growth(data, args.ward, args.category, args.growth_type)

    # Write output CSV
    fieldnames = ["period", "actual_spend", "growth_rate", "formula", "null_flag"]
    with open(args.output, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"\n[UC-0C] Done. Results written to: {args.output}")
    null_count = sum(1 for r in results if r["null_flag"])
    print(f"  Periods computed : {len(results)}")
    print(f"  Null rows flagged: {null_count}")


if __name__ == "__main__":
    main()
