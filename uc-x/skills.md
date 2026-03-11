skills:
  - name: retrieve_documents
    description: Loads all three policy .txt files and indexes each one into a dictionary of sections keyed by section number, preserving exact source text for citation.
    input: A list of three file paths (strings) pointing to the policy .txt documents.
    output: A nested dictionary: {doc_filename: {section_number: section_text}} — each doc's content split by numbered sections (e.g., "3.1", "5.2") with exact original wording preserved.
    error_handling: If a file cannot be found, logs a WARNING and continues with remaining files. If no numbered sections are found in a document, stores the full document body under key "0.0" and logs a WARNING. Never returns an empty index silently.

  - name: answer_question
    description: Searches the indexed policy documents for content relevant to a question and returns either a single-source factual answer with section citation, or the exact refusal template if the answer is not found or requires cross-document blending.
    input: Two values — index (the nested dict from retrieve_documents) and question (a user question string).
    output: A string containing either (a) the answer with "Source: [filename], section [X.X]" citation, with only ONE document cited, or (b) the exact refusal template verbatim if not covered or if multiple documents conflict.
    error_handling: If the question matches content in two different documents and merging would change meaning, use the refusal template rather than blending. Never crash — always return a string (either answer or refusal). Hedging phrases are forbidden in all outputs.
