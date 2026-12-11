# BM25 and Keyword Search

## How BM25 Works
BM25 is a keyword scoring function used in search engines for decades. It scores a document by how often the query terms appear in it, weighted by how rare each term is across the whole corpus. A rare term that appears several times is a strong signal. Common terms count for little.

## Term Frequency and Saturation
BM25 includes a saturation effect: the tenth occurrence of a term adds far less than the first. It also normalizes for document length, so a long document does not win just by containing more words. Two parameters, usually called k1 and b, control saturation and length normalization.

## Tokenization for Japanese
Keyword search depends on tokenization, splitting text into searchable units. Japanese text has no spaces, so a morphological tokenizer such as Lindera is normally used to find word boundaries. A lightweight fallback is character bigrams, which index every overlapping pair of characters. Bigrams work without a dictionary but produce larger indexes and noisier matches than a real tokenizer.
