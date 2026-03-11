"""
UC-0A — Complaint Classifier
RICE enforced implementation:
  - Role:   Civic complaint classifier — uses description text only
  - Intent: Produce category, priority, reason, flag for every row
  - Context: Only the 10 allowed categories; severity keywords trigger Urgent
  - Enforcement:
      1. Category must be exactly one of 10 allowed values
      2. Priority = Urgent if any severity keyword found (case-insensitive)
      3. Every row must have a reason citing words from the description
      4. Ambiguous category → Other + NEEDS_REVIEW flag
"""
import argparse
import csv
import re

# ── RICE: Context — allowed taxonomy (exact strings only) ──────────────────────
ALLOWED_CATEGORIES = [
    "Pothole", "Flooding", "Streetlight", "Waste", "Noise",
    "Road Damage", "Heritage Damage", "Heat Hazard", "Drain Blockage", "Other"
]

# ── RICE: Enforcement rule 2 — severity keywords that force Urgent ─────────────
SEVERITY_KEYWORDS = [
    "injury", "child", "school", "hospital", "ambulance",
    "fire", "hazard", "fell", "collapse", "risk"
]

# ── Category keyword map: description keywords → category ─────────────────────
# Ordered from most-specific to most-general to avoid false matches
CATEGORY_RULES = [
    ("Heritage Damage",  ["heritage", "monument", "historical", "ancient"]),
    ("Heat Hazard",      ["heat", "temperature", "hot", "summer"]),
    ("Drain Blockage",   ["drain blocked", "drain blockage", "blocked drain", "drain"]),
    ("Flooding",         ["flood", "flooded", "waterlog", "waterlogged", "submerged", "inundated"]),
    ("Pothole",          ["pothole", "pot hole", "potholes"]),
    ("Streetlight",      ["streetlight", "street light", "lamp post", "light out",
                          "lights out", "dark", "flickering", "sparking"]),
    ("Waste",            ["garbage", "waste", "rubbish", "litter", "overflowing bin",
                          "dumped", "dead animal", "smell"]),
    ("Noise",            ["noise", "sound", "music", "loud", "midnight"]),
    ("Road Damage",      ["road surface", "cracked road", "sinking", "footpath",
                          "broken tiles", "manhole", "utility"]),
]


def detect_category(description: str) -> tuple[str, bool]:
    """
    Match description text against keyword rules.
    Returns (category, is_ambiguous).
    Ambiguous = no rule matched → 'Other' + NEEDS_REVIEW.
    """
    desc_lower = description.lower()
    matches = []
    for category, keywords in CATEGORY_RULES:
        if any(kw in desc_lower for kw in keywords):
            matches.append(category)

    if len(matches) == 1:
        return matches[0], False
    elif len(matches) > 1:
        # Multiple matches → use the first (most specific) but flag for review
        return matches[0], True
    else:
        return "Other", True


def detect_priority(description: str) -> tuple[str, list[str]]:
    """
    RICE enforcement rule 2:
    Return 'Urgent' if any severity keyword is found (case-insensitive).
    Returns (priority, triggered_keywords).
    """
    desc_lower = description.lower()
    triggered = [kw for kw in SEVERITY_KEYWORDS if kw in desc_lower]
    priority = "Urgent" if triggered else "Standard"
    return priority, triggered


def build_reason(description: str, category: str, triggered_keywords: list[str]) -> str:
    """
    RICE enforcement rule 3:
    Reason must cite specific words from the description.
    """
    if triggered_keywords:
        # Quote the triggering words in context
        kw_str = ", ".join(f'"{kw}"' for kw in triggered_keywords)
        return (
            f'Classified as {category} and marked Urgent because the description '
            f'contains severity keyword(s) {kw_str}.'
        )
    # Extract a meaningful fragment from the description (first ~10 words)
    words = description.split()
    fragment = " ".join(words[:10]) + ("..." if len(words) > 10 else "")
    return f'Classified as {category} based on description: "{fragment}"'


def classify_complaint(row: dict) -> dict:
    """
    Classify a single complaint row.
    Returns: dict with keys: complaint_id, category, priority, reason, flag

    RICE enforcement applied:
      - Category from allowed taxonomy only
      - Urgency from severity keyword list
      - Reason cites description words
      - NEEDS_REVIEW flag for ambiguous cases
    """
    complaint_id = row.get("complaint_id", "UNKNOWN")
    description  = row.get("description", "").strip()

    # Handle empty/null descriptions
    if not description:
        print(f"  [WARNING] Row {complaint_id}: empty description → NEEDS_REVIEW")
        return {
            "complaint_id": complaint_id,
            "category":     "Other",
            "priority":     "Low",
            "reason":       "No description provided.",
            "flag":         "NEEDS_REVIEW",
        }

    # Step 1 — Category detection
    category, is_ambiguous = detect_category(description)

    # Step 2 — Priority detection (severity keywords override ambiguity)
    priority, triggered_keywords = detect_priority(description)

    # Step 3 — Build reason citing description words
    reason = build_reason(description, category, triggered_keywords)

    # Step 4 — NEEDS_REVIEW flag for ambiguous category
    flag = "NEEDS_REVIEW" if is_ambiguous else ""

    return {
        "complaint_id": complaint_id,
        "category":     category,
        "priority":     priority,
        "reason":       reason,
        "flag":         flag,
    }


def batch_classify(input_path: str, output_path: str):
    """
    Read input CSV, classify each row, write results CSV.

    RICE enforcement:
      - Null rows are reported before processing (not silently skipped)
      - Every input row produces exactly one output row
      - Bad rows: logged to stdout, written with ERROR note, processing continues
    """
    results = []
    null_rows = []
    error_rows = []

    # ── Phase 1: Load and validate ─────────────────────────────────────────────
    print(f"\n[UC-0A] Loading input: {input_path}")
    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    print(f"[UC-0A] {len(rows)} rows loaded.")

    # Report null/empty descriptions before classifying (enforcement rule)
    for i, row in enumerate(rows, start=1):
        if not row.get("description", "").strip():
            null_rows.append(row.get("complaint_id", f"row-{i}"))

    if null_rows:
        print(f"[UC-0A] NULL/empty descriptions found in: {null_rows}")
        print("[UC-0A] These rows will be classified as Other/Low/NEEDS_REVIEW.")
    else:
        print("[UC-0A] No null descriptions found.")

    # ── Phase 2: Classify each row ─────────────────────────────────────────────
    print(f"\n[UC-0A] Classifying {len(rows)} complaints...\n")
    for row in rows:
        try:
            result = classify_complaint(row)
            results.append(result)
            flag_note = f"  ⚑ flag={result['flag']}" if result['flag'] else ""
            print(f"  {result['complaint_id']:12s} → {result['category']:16s} | {result['priority']}{flag_note}")
        except Exception as e:
            complaint_id = row.get("complaint_id", "UNKNOWN")
            error_rows.append(complaint_id)
            print(f"  [ERROR] {complaint_id}: {e}")
            results.append({
                "complaint_id": complaint_id,
                "category":     "Other",
                "priority":     "Low",
                "reason":       f"Processing error: {e}",
                "flag":         "NEEDS_REVIEW",
            })

    # ── Phase 3: Write output ──────────────────────────────────────────────────
    fieldnames = ["complaint_id", "category", "priority", "reason", "flag"]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    # ── Summary report ─────────────────────────────────────────────────────────
    urgent_count   = sum(1 for r in results if r["priority"] == "Urgent")
    review_count   = sum(1 for r in results if r["flag"] == "NEEDS_REVIEW")
    print(f"\n[UC-0A] Done.")
    print(f"  Total rows   : {len(results)}")
    print(f"  Urgent       : {urgent_count}")
    print(f"  NEEDS_REVIEW : {review_count}")
    print(f"  Errors       : {len(error_rows)}")
    print(f"  Output       : {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UC-0A Complaint Classifier")
    parser.add_argument("--input",  required=True, help="Path to test_[city].csv")
    parser.add_argument("--output", required=True, help="Path to write results CSV")
    args = parser.parse_args()
    batch_classify(args.input, args.output)
    print(f"\nDone. Results written to {args.output}")
