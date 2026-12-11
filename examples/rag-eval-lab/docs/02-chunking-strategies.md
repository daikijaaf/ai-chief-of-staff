# Chunking Strategies for Documents

## Why Chunking Exists
Documents are usually too long to index or quote as a whole, so they are divided into smaller pieces called chunks. Chunking, also described as splitting or segmentation, decides the unit that retrieval will return. A chunk that is too small loses context, and a chunk that is too large dilutes the signal with unrelated text.

## Heading Aware Splitting
Heading aware splitting respects the structure of a document. A chunk never spans two sections, because a section is written about one topic. Short sections are kept whole. Long sections are divided into windows of roughly five hundred to eight hundred tokens with about one hundred tokens of overlap, so a sentence near a boundary still appears in full somewhere.

## Overlap and Metadata
Overlap costs storage but protects boundary sentences. Every chunk should carry metadata: the source document name, the heading it came from, and a position marker. Without metadata, citations cannot point a reader back to the right place.
