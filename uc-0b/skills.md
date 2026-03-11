skills:
  - name: retrieve_policy
    description: Loads a .txt policy file and returns its content parsed into a list of numbered sections, each with a section number, heading, and body text.
    input: A string file path pointing to a .txt policy document.
    output: A list of dictionaries, each with keys "section" (e.g. "2.3"), "heading" (section title if present), and "body" (the full text of that clause). Preserves original wording exactly.
    error_handling: If the file cannot be read, raises FileNotFoundError with the path. If no numbered sections are found, returns the whole document as a single section "0.0" and logs a warning. Never returns an empty list silently.

  - name: summarize_policy
    description: Takes the structured sections from retrieve_policy and produces a compliant summary that preserves every numbered clause, all binding obligations, and all multi-condition requirements — with no scope bleed.
    input: A list of section dictionaries as returned by retrieve_policy.
    output: A formatted string (written to a .txt file) where each clause is summarised on its own line with its clause number, binding verb preserved, and all conditions intact. Verbatim quotes used for clauses that cannot be safely paraphrased.
    error_handling: If a critical clause (2.3, 2.4, 2.5, 2.6, 2.7, 3.2, 3.4, 5.2, 5.3, 7.2) is not found in the input sections, logs a WARNING and includes a placeholder "[MISSING: clause X.X not found in source]" rather than silently omitting it.
