# 0002 Exact vector search, no ANN index

Accepted 2026-11-29. The spike's HNSW query returned 40 of 1,500 true matches. The couple and family, whom we
most need to please, are exactly the people it fails. An exact scan is complete and fast at our size.
Numbers: [face search](../features/face-search.md). Revisit when a single event passes 200,000 faces or
search p95 passes one second.
