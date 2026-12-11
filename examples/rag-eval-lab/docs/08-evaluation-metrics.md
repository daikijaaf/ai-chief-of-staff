# Evaluating Retrieval Quality

## Recall at K
Recall at K measures how often the correct source appears within the top K results. If the expected document is anywhere in the first five results, the question counts as a hit for Recall at 5. Recall ignores position inside the top K, so it answers only whether the source was found at all.

## Mean Reciprocal Rank
Mean reciprocal rank, or MRR, rewards putting the correct source early. A correct source at rank one contributes one point, at rank two a half, at rank three a third, and the scores are averaged over all questions. MRR is the better metric when the top result matters most, as it does when only a few passages are shown to a model.

## Labeled Questions and Unanswerable Questions
An evaluation needs labeled questions, where the expected source document is known in advance, and unanswerable questions, where the corpus holds no answer. Unanswerable questions test whether the system admits it found no reliable source instead of citing an irrelevant document. Small question sets produce wide confidence intervals, so small differences between systems should not be over interpreted.
