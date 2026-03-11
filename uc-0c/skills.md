skills:
  - name: load_dataset
    description: Reads ward_budget.csv, validates required columns, reports null actual_spend rows (with period and notes reason) before returning the dataset.
    input: A string file path pointing to ward_budget.csv.
    output: A list of row dictionaries with all columns. Before returning, prints a null report to stdout listing every row where actual_spend is blank, including the period and the notes column value.
    error_handling: Raises FileNotFoundError if path is invalid. Raises ValueError if required columns (period, ward, category, budgeted_amount, actual_spend, notes) are missing. Never returns data without first printing the null report — even if there are zero nulls.

  - name: compute_growth
    description: Filters the dataset to exactly one ward and one category, then computes either Month-over-Month (MoM) or Year-over-Year (YoY) growth per period, showing the formula alongside each result and flagging null rows rather than computing over them.
    input: Four values — data (list of row dicts from load_dataset), ward (string), category (string), growth_type (string: "MoM" or "YoY").
    output: A list of result dictionaries per period with keys: period, actual_spend, growth_rate, formula, null_flag. Rows with null actual_spend are included with null_flag=True and growth_rate="N/A — NULL row, not computed".
    error_handling: Refuses and exits with an error message if ward or category not found in data. Refuses if growth_type is not exactly "MoM" or "YoY". Refuses cross-ward/cross-category computation if ward="ALL" or category="ALL".
