# Vector Databases and Index Storage

## What a Vector Database Stores
A vector database stores embeddings together with the text and metadata of each chunk, and answers nearest neighbor queries quickly. Products such as LanceDB can run embedded in a local application with data in local files, while hosted services trade local control for managed scaling.

## Index Freshness
An index is a snapshot. When documents change, their chunks must be re embedded and the index updated, or search will quietly return stale passages. Recording which document version produced each chunk makes stale entries identifiable.

## Local Versus Hosted
Keeping the index local keeps document content on your own machine, which matters for private notes. Hosted embedding and search services receive the text they process, so the choice of provider is also a choice about where your text is sent. That trade off should be written down before any provider is adopted.
