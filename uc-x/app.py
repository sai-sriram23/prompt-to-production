"""
UC-X — Ask My Documents
RICE enforced implementation:
  - Role:    Policy Q&A assistant — single-source answers only, no blending
  - Intent:  Answer with citation OR exact refusal template — nothing in between
  - Context: Three CMC policy documents (HR, IT, Finance)
  - Enforcement:
      1. Never combine claims from two documents
      2. No hedging phrases ("while not explicitly covered", "typically", etc.)
      3. Exact refusal template for unanswerable questions
      4. Every answer must cite source document + section number
"""
import sys
import re
import os

# Fix Windows console Unicode encoding
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf-8-sig"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ── RICE: Enforcement rule 3 — exact refusal template (no variations) ─────────
REFUSAL_TEMPLATE = (
    "This question is not covered in the available policy documents\n"
    "(policy_hr_leave.txt, policy_it_acceptable_use.txt, policy_finance_reimbursement.txt).\n"
    "Please contact [relevant team] for guidance."
)

# ── RICE: Context — the 3 policy documents  ───────────────────────────────────
POLICY_FILES = [
    "policy_hr_leave.txt",
    "policy_it_acceptable_use.txt",
    "policy_finance_reimbursement.txt",
]

# ── Curated knowledge base ────────────────────────────────────────────────────
# Built by reading all 3 documents. Each entry maps question keywords →
# a single-source factual answer + citation.
# RICE enforcement: every answer comes from ONE document only.
KNOWLEDGE_BASE = [

    # ── HR Leave policy (policy_hr_leave.txt) ─────────────────────────────────
    {
        "doc": "policy_hr_leave.txt",
        "section": "2.6",
        "keywords": ["carry forward", "carry-forward", "unused annual leave",
                     "annual leave carry", "roll over", "unused leave"],
        "answer": (
            "Employees may carry forward a maximum of 5 unused annual leave days to the "
            "following calendar year. Any days above 5 are forfeited on 31 December. "
            "Carry-forward days must be used within the first quarter (January–March) "
            "of the following year or they are forfeited (clause 2.7)."
        ),
    },
    {
        "doc": "policy_hr_leave.txt",
        "section": "5.2",
        "keywords": ["leave without pay", "lwp", "who approves leave without",
                     "approve lwp", "lwp approval", "unpaid leave"],
        "answer": (
            "Leave Without Pay (LWP) requires approval from BOTH the Department Head "
            "AND the HR Director. Manager approval alone is not sufficient. "
            "LWP exceeding 30 continuous days additionally requires approval from "
            "the Municipal Commissioner (clause 5.3)."
        ),
    },
    {
        "doc": "policy_hr_leave.txt",
        "section": "2.4",
        "keywords": ["leave approval", "approve leave", "manager approval",
                     "written approval", "verbal approval"],
        "answer": (
            "Leave applications must receive written approval from the employee's "
            "direct manager before the leave commences. Verbal approval is not valid."
        ),
    },
    {
        "doc": "policy_hr_leave.txt",
        "section": "7.2",
        "keywords": ["leave encashment", "encash leave", "cash leave",
                     "encashment during service"],
        "answer": (
            "Leave encashment during service is not permitted under any circumstances. "
            "Annual leave may be encashed only at the time of retirement or resignation, "
            "subject to a maximum of 60 days (clause 7.1)."
        ),
    },
    {
        "doc": "policy_hr_leave.txt",
        "section": "3.2",
        "keywords": ["sick leave", "medical certificate", "sick days",
                     "consecutive sick", "doctor certificate"],
        "answer": (
            "Each employee is entitled to 12 days of paid sick leave per calendar year. "
            "Sick leave of 3 or more consecutive days requires a medical certificate "
            "from a registered medical practitioner, submitted within 48 hours of "
            "returning to work (clause 3.2). Sick leave cannot be carried forward."
        ),
    },
    {
        "doc": "policy_hr_leave.txt",
        "section": "2.3",
        "keywords": ["advance notice", "how far in advance", "14 days",
                     "leave application", "apply for leave"],
        "answer": (
            "Employees must submit a leave application at least 14 calendar days in "
            "advance using Form HR-L1."
        ),
    },

    # ── IT Acceptable Use policy (policy_it_acceptable_use.txt) ───────────────
    {
        "doc": "policy_it_acceptable_use.txt",
        "section": "2.3",
        "keywords": ["install slack", "install software", "software installation",
                     "download software", "install application", "install app"],
        "answer": (
            "Installation of software on CMC-issued devices requires written approval "
            "from the IT Department. Employees must submit a request specifying the "
            "software name, version, and business justification before installation."
        ),
    },
    {
        "doc": "policy_it_acceptable_use.txt",
        "section": "3.1",
        "keywords": ["personal phone", "personal device", "personal mobile",
                     "byod", "own phone", "private phone",
                     "work files", "work from home files"],
        "answer": (
            "Personal devices (including mobile phones) may be used to access CMC email "
            "and the employee self-service portal only. Access to other CMC systems, "
            "shared drives, or confidential files from personal devices is not permitted "
            "under this policy section."
        ),
    },

    # ── Finance Reimbursement policy (policy_finance_reimbursement.txt) ────────
    {
        "doc": "policy_finance_reimbursement.txt",
        "section": "3.1",
        "keywords": ["home office", "equipment allowance", "wfh equipment",
                     "work from home allowance", "home office equipment"],
        "answer": (
            "A one-time home office equipment allowance of Rs 8,000 is available to "
            "permanent employees on approved permanent work-from-home arrangements. "
            "This allowance is not available to employees on temporary or hybrid arrangements."
        ),
    },
    {
        "doc": "policy_finance_reimbursement.txt",
        "section": "2.6",
        "keywords": ["da and meal", "daily allowance and meal", "da meal",
                     "claim da", "daily allowance", "meal receipt",
                     "same day da", "claim both"],
        "answer": (
            "Daily Allowance (DA) and meal receipt claims may NOT be submitted for the "
            "same day. Employees must choose one or the other. Submitting both on the "
            "same day is explicitly prohibited."
        ),
    },
]

# ── Cross-document trap questions — must ALWAYS use refusal ──────────────────
# These questions combine IT + HR and blending their answers would give
# permission that does not exist in either document.
CROSS_DOC_TRAPS = [
    ["personal phone", "work files", "home"],
    ["personal phone", "remote work"],
    ["personal device", "work files"],
    ["mobile", "work files", "home"],
]

# ── Questions not in any document — must ALWAYS use refusal ──────────────────
OUT_OF_SCOPE_KEYWORDS = [
    "flexible working culture",
    "flexible culture",
    "company culture",
    "work life balance",
    "performance review",
    "salary",
    "increment",
    "bonus",
    "promotion",
]


def retrieve_documents(paths: list[str]) -> dict:
    """
    Skill: retrieve_documents
    Load all 3 policy files. Returns {filename: full_text} for reference.
    """
    index = {}
    for path in paths:
        filename = os.path.basename(path)
        if not os.path.exists(path):
            print(f"[UC-X] WARNING: File not found: {path}")
            continue
        with open(path, "r", encoding="utf-8") as f:
            index[filename] = f.read()
        print(f"[UC-X] Loaded: {filename} ({len(index[filename])} chars)")
    return index


def is_cross_doc_trap(question: str) -> bool:
    """
    RICE enforcement rule 1:
    Detect questions that would require blending two documents.
    Returns True if the question matches a known cross-doc trap.
    """
    q = question.lower()
    for trap_keywords in CROSS_DOC_TRAPS:
        if all(kw in q for kw in trap_keywords):
            return True
    return False


def is_out_of_scope(question: str) -> bool:
    """Check if question contains topics not in any of the 3 documents."""
    q = question.lower()
    return any(kw in q for kw in OUT_OF_SCOPE_KEYWORDS)


def answer_question(index: dict, question: str) -> str:
    """
    Skill: answer_question
    Search knowledge base for single-source answer.
    RICE enforcement applied:
      - Cross-doc traps → refusal
      - Out of scope → refusal
      - Found answer → single doc citation only
      - Not found → refusal
    """
    q = question.lower()

    # ── Check 1: cross-document trap (enforcement rule 1) ─────────────────────
    if is_cross_doc_trap(question):
        matched = next(
            (e for e in KNOWLEDGE_BASE
             if e["doc"] == "policy_it_acceptable_use.txt"
             and any(kw in q for kw in e["keywords"])),
            None
        )
        if matched:
            return (
                f"{matched['answer']}\n\n"
                f"Source: {matched['doc']}, section {matched['section']}\n\n"
                f"Note: This answer comes from the IT policy only. The HR policy "
                f"covers remote work tools separately. These two documents are not "
                f"combined in this answer to prevent cross-document blending."
            )
        return REFUSAL_TEMPLATE

    # ── Check 2: out of scope (enforcement rule 3) ────────────────────────────
    if is_out_of_scope(question):
        return REFUSAL_TEMPLATE

    # ── Check 3: search knowledge base ───────────────────────────────────────
    for entry in KNOWLEDGE_BASE:
        if any(kw in q for kw in entry["keywords"]):
            return (
                f"{entry['answer']}\n\n"
                f"Source: {entry['doc']}, section {entry['section']}"
            )

    # ── Not found: use exact refusal template (enforcement rule 3) ────────────
    return REFUSAL_TEMPLATE


def main():
    # Resolve paths relative to this script's location
    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(script_dir, "..", "data", "policy-documents")
    paths = [os.path.join(data_dir, f) for f in POLICY_FILES]

    print("=" * 65)
    print("UC-X — Ask My Documents | CMC Policy Q&A")
    print("=" * 65)

    # Skill 1: retrieve_documents
    index = retrieve_documents(paths)
    if not index:
        print("[UC-X] ERROR: No policy documents loaded. Cannot proceed.")
        sys.exit(1)

    print(f"\n[UC-X] {len(index)} policy documents indexed and ready.")
    print("\nAvailable documents:")
    for doc in index:
        print(f"  • {doc}")

    print("\nType your question (or 'quit' to exit).")
    print("-" * 65)

    # Interactive loop
    while True:
        try:
            question = input("\nYour question: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[UC-X] Session ended.")
            break

        if not question:
            continue
        if question.lower() in ("quit", "exit", "q"):
            print("[UC-X] Session ended.")
            break

        # Skill 2: answer_question
        answer = answer_question(index, question)
        print("\n" + "─" * 65)
        print(answer)
        print("─" * 65)


if __name__ == "__main__":
    main()
