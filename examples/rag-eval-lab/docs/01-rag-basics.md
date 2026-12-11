# Retrieval Augmented Generation Basics

## What RAG Is
Retrieval augmented generation, usually shortened to RAG, is a pattern where a language model answers a question using documents that a retriever fetched first. Instead of relying only on what the model memorized during training, the system searches a corpus, selects the most relevant passages, and places those passages into the prompt as evidence. The model then writes an answer grounded in the retrieved text.

## Why Grounding Matters
Grounding reduces hallucination because the answer can be checked against the cited passages. A well built RAG system shows its sources, so a reader can open the exact document and heading behind each claim. When the corpus contains no reliable evidence, the correct behavior is to say so plainly rather than invent an answer.

## The Basic Pipeline
The pipeline has four stages: ingest the documents, index them for search, retrieve candidate passages for a question, and generate an answer from the top passages. Each stage can be measured separately, which is what makes RAG practical to improve over time.
