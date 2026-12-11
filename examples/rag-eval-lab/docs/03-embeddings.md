# Embeddings and Vector Search

## What an Embedding Is
An embedding is a list of numbers that represents the meaning of a piece of text. A neural embedding model reads text and outputs a vector, and texts with similar meaning receive vectors that point in similar directions. Similarity between two vectors is commonly measured with cosine similarity.

## Vector Search
Vector search finds the passages whose vectors are closest to the vector of the question. This catches paraphrases, where the question and the passage share few exact words but mean the same thing. Dedicated embedding APIs such as Voyage and OpenAI provide these models, and local open weight models can produce embeddings on your own machine.

## Limits of Embeddings
Embeddings can miss exact terms such as product codes, rare names, and numbers, because meaning based matching blurs precise strings. That weakness is the main reason production systems often combine vector search with keyword search instead of using vectors alone.
