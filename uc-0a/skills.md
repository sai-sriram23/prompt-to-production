skills:
  - name: classify_complaint
    description: Classifies a single civic complaint row into category, priority, reason, and flag using keyword matching against the allowed taxonomy and severity triggers.
    input: A dictionary with at least a "description" key containing the complaint text string.
    output: A dictionary with keys complaint_id, category (one of 10 allowed values), priority (Urgent/Standard/Low), reason (one sentence citing description words), flag (NEEDS_REVIEW or blank).
    error_handling: If description is empty or None, returns category=Other, priority=Low, reason="No description provided", flag=NEEDS_REVIEW. Never crashes on missing fields.

  - name: batch_classify
    description: Reads an input CSV of complaint rows, applies classify_complaint to each row, and writes a structured results CSV with classification outputs.
    input: Two strings — input_path (path to test_[city].csv) and output_path (path to write results_[city].csv).
    output: A CSV file at output_path with columns: complaint_id, category, priority, reason, flag. Rows that fail are written with an error note rather than crashing the whole batch.
    error_handling: Reports null or malformed rows to stdout before processing. Continues processing remaining rows if one row fails. Never silently skips rows — every input row produces exactly one output row.
