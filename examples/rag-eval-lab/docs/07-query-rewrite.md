# Query Rewrite and Expansion

## Why Questions Need Rewriting
People ask questions in words that may not match the words used in the documents. Query rewrite transforms the question before search: clarifying ambiguous phrasing, expanding abbreviations, and adding synonyms for key terms. The original question is kept for the answer stage; only the search uses the rewritten form.

## Rule Based Expansion
A simple rewrite method uses a synonym map. When the question contains a known term, related terms are appended, for example expanding an abbreviation into its full form. Rule based expansion is predictable and easy to inspect, but it only covers the terms someone remembered to add to the map.

## Model Based Rewrite
A language model can rewrite a question more flexibly, splitting a compound question into sub questions or restating it in document language. The risk is drift: a rewritten question can quietly change the meaning. Logging both versions of the question makes drift visible during evaluation.
