# Complete RAG Implementation Guide

**LifeGuard-Pro Backend - Advanced RAG System Documentation**

This document provides a comprehensive overview of how the Retrieval-Augmented Generation (RAG) system works in this codebase, including its hierarchical structure, all components, code locations, and how everything integrates together.

---

## Table of Contents

1. [Overview](#overview)
2. [Hierarchical Data Structure](#hierarchical-data-structure)
3. [Complete RAG Pipeline](#complete-rag-pipeline)
4. [Component Details](#component-details)
5. [Code Locations](#code-locations)
6. [Database Schema](#database-schema)
7. [Configuration](#configuration)
8. [Data Flow](#data-flow)
9. [Example Execution](#example-execution)

---

## Overview

This RAG system implements an **advanced multi-phase retrieval pipeline** that combines:

- **Multi-Query Expansion (MQE)** - Generates 3-5 query variations
- **Hybrid Retrieval** - Combines keyword (BM25) and semantic (Vector) search
- **RRF Fusion** - Merges results from multiple retrieval methods
- **MMR Diversity** - Selects diverse chunks to avoid redundancy
- **CoVe Verification** (optional) - Verifies claims against evidence

The system supports **two data hierarchies**:
1. **Website Content** - Scraped web pages (documents → chunks)
2. **Internal Content** - Internal documents like FAQs, pricing rules (internal_documents → internal_chunks)

---

## Hierarchical Data Structure

### Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    DATABASE: vector_db                       │
│                    (PostgreSQL + pgvector)                   │
└─────────────────────────────────────────────────────────────┘

┌──────────────────────────┐         ┌──────────────────────────┐
│   WEBSITE HIERARCHY       │         │   INTERNAL HIERARCHY     │
│                           │         │                           │
│  documents (parent)       │         │  internal_documents       │
│  ├─ document_id (PK)      │         │  ├─ document_id (PK)      │
│  ├─ document_type        │         │  ├─ document_type        │
│  ├─ url                   │         │  ├─ title                │
│  ├─ title                 │         │  ├─ source_file          │
│  └─ description           │         │  └─ metadata              │
│                           │         │                           │
│         │                 │         │         │                 │
│         │ (1:N)           │         │         │ (1:N)           │
│         ▼                 │         │         ▼                 │
│                           │         │                           │
│  chunks (children)        │         │  internal_chunks          │
│  ├─ id (PK)               │         │  ├─ id (PK)               │
│  ├─ document_id (FK)      │         │  ├─ document_id (FK)      │
│  ├─ chunk_index           │         │  ├─ chunk_index          │
│  ├─ content               │         │  ├─ content               │
│  ├─ embedding (1536-dim)  │         │  ├─ embedding (1536-dim)  │
│  └─ content_tsv (BM25)    │         │  └─ content_tsv (BM25)    │
│                           │         │                           │
│         │                 │         │         │                 │
│         │ (1:N)           │         │         │ (1:N)            │
│         ▼                 │         │         ▼                  │
│                           │         │                           │
│  links                    │         │  (No links table)         │
│  ├─ document_id (FK)      │         │                           │
│  ├─ href                  │         │                           │
│  └─ anchor_text           │         │                           │
└──────────────────────────┘         └──────────────────────────┘
```

### Key Relationships

1. **One Document → Many Chunks**
   - Each document is split into multiple chunks (typically 5-20 chunks per document)
   - Chunks are indexed by `chunk_index` (0, 1, 2, ...)
   - Each chunk has its own embedding vector (1536 dimensions)

2. **One Document → Many Links**
   - Each document can have multiple links (navigation, related pages)
   - Links are stored separately for context enrichment

3. **Two Parallel Hierarchies**
   - **Website**: `documents` → `chunks` → `links`
   - **Internal**: `internal_documents` → `internal_chunks`
   - Both use the same embedding model and search strategies
   - Unified search queries both hierarchies simultaneously

### Why Hierarchical?

1. **Document-Level Context**: Metadata (title, URL, type) is stored once per document
2. **Chunk-Level Search**: Individual chunks are searchable units (400-600 tokens each)
3. **Efficient Storage**: Embeddings stored per chunk, not per document
4. **Flexible Retrieval**: Can retrieve chunks from multiple documents
5. **Source Attribution**: Each chunk knows its parent document for citations

---

## Complete RAG Pipeline

### Pipeline Flow Diagram

```
User Query: "What is CPO?"
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 1: Query Processing                                    │
│ - Extract intent                                             │
│ - Validate query                                             │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 2: Multi-Query Expansion (MQE)                       │
│ Location: retrieval/mq_expander.py                           │
│                                                              │
│ Input:  "What is CPO?"                                      │
│ Output: [                                                    │
│   "Certified Pool Operator certification requirements",     │
│   "Pool operator training program overview",                │
│   "CPO online certification process content"                │
│ ]                                                            │
│                                                              │
│ - Uses LLM (gpt-4o-mini) to generate variations            │
│ - Expands acronyms (CPO → Certified Pool Operator)         │
│ - Adds synonyms (course/training/program)                    │
│ - Varies specificity                                         │
│ - Deduplicates similar queries                              │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 3: Hybrid Retrieval                                   │
│                                                              │
│ ┌──────────────────────┐  ┌──────────────────────┐        │
│ │ 3.1: BM25 Search     │  │ 3.2: Vector Search   │        │
│ │ Location:            │  │ Location:            │        │
│ │ retrieval/bm25_      │  │ retrieval/vector_    │        │
│ │   search.py          │  │   search.py          │        │
│ │                      │  │                      │        │
│ │ - Keyword-based      │  │ - Semantic search    │        │
│ │ - PostgreSQL         │  │ - OpenAI embeddings  │        │
│ │   ts_rank()          │  │ - pgvector <=>       │        │
│ │ - Fast, exact match  │  │ - Handles synonyms   │        │
│ │                      │  │ - Context-aware     │        │
│ │ Returns: 15-20       │  │ Returns: 20-25       │        │
│ │   chunks per query   │  │   chunks per query   │        │
│ └──────────────────────┘  └──────────────────────┘        │
│                                                              │
│ Searches BOTH hierarchies:                                  │
│ - Website chunks (documents → chunks)                        │
│ - Internal chunks (internal_documents → internal_chunks)    │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 3.3: RRF Fusion                                       │
│ Location: retrieval/rrf_fusion.py                          │
│                                                              │
│ Input:                                                       │
│   - BM25 results: [chunk_1, chunk_2, chunk_3, ...]          │
│   - Vector results: [chunk_1, chunk_4, chunk_2, ...]        │
│                                                              │
│ Algorithm:                                                  │
│   RRF_score = Σ(1 / (k + rank_i))                           │
│   where k=60, rank_i = position in method i                │
│                                                              │
│ Example:                                                    │
│   Chunk_1: rank_bm25=1, rank_vector=1                     │
│   → RRF = 1/(60+1) + 1/(60+1) = 0.0328 (HIGHEST!)         │
│                                                              │
│ Output:                                                      │
│   - Fused list sorted by RRF score                          │
│   - Chunks in BOTH methods get highest scores               │
│   - Typically 30-90 unique chunks                          │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 3.4: MMR Diversity Selection                          │
│ Location: retrieval/mmr_diversity.py                        │
│                                                              │
│ Input: 80-90 fused chunks                                   │
│                                                              │
│ Algorithm:                                                  │
│   MMR = λ × relevance - (1-λ) × max_similarity            │
│   where:                                                    │
│     - λ = 0.7 (favor relevance)                             │
│     - relevance = RRF score                                 │
│     - max_similarity = cosine similarity to selected chunks │
│                                                              │
│ Output:                                                      │
│   - 10-12 diverse chunks                                    │
│   - 70-100% unique documents (avoids redundancy)          │
│   - Balanced relevance + diversity                          │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 4: CoVe Verification (Optional)                       │
│ Loction: verification/cove.py                             │
│                                                              │
│ Steps:                                                       │
│   1. Generate draft response from chunks                    │
│   2. Extract claims from draft                             │
│   3. Map claims to evidence (chunks)                        │
│   4. Verify each claim (supported/partial/unresolved)      │
│   5. Calculate CoVe confidence score                       │
│                                                              │
│ Output:                                                      │
│   - Verified claims only                                    │
│   - Confidence scores per claim                             │
│   - Overall CoVe confidence    a                             │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 5: Response Generation                                │
│ Location: nodes/llm_refine.py                               │
│                                                              │
│ - Formats verified chunks into context                      │
│ - Generates final response with citations                   │
│ - Includes source URLs and titles                           │
│ - Adds confidence indicators                                │
└─────────────────────────────────────────────────────────────┘
```

---

## Component Details

### 1. Multi-Query Expansion (MQE)

**File**: `lifeguard-pro-api/retrieval/mq_expander.py`

**Purpose**: Generate multiple query variations to improve retrieval coverage.

**How It Works**:
1. Takes original query (e.g., "What is CPO?")
2. Uses LLM (gpt-4o-mini) to generate 3-5 variations
3. Strategies:
   - Expand acronyms (CPO → Certified Pool Operator)
   - Add synonyms (course/training/program)
   - Vary specificity (broad → narrow)
   - Include related topics
4. Deduplicates similar queries
5. Assigns weights to each variation

**Example**:
```python
Input: "What is CPO?"

Output: [
    {
        "query": "Certified Pool Operator certification requirements and course details",
        "weight": 1.0,
        "variation_type": "acronym_expansion"
    },
    {
        "query": "Pool operator training program overview and qualifications",
        "weight": 0.9,
        "variation_type": "synonym"
    },
    {
        "query": "CPO online certification process content and exam",
        "weight": 0.85,
        "variation_type": "specificity"
    }
]
```

**Key Functions**:
- `expand_query(query, num_queries=3)` - Main expansion function
- `calculate_coverage_score(original, expanded)` - Assesses coverage quality
- `validate_query_quality(original, expanded)` - Filters too-similar queries

---

### 2. BM25 Keyword Search

**File**: `lifeguard-pro-api/retrieval/bm25_search.py`

**Purpose**: Fast keyword-based retrieval using PostgreSQL full-text search.

**How It Works**:
1. Uses PostgreSQL `ts_rank()` function (BM25-like algorithm)
2. Searches `content_tsv` column (auto-generated tsvector)
3. Returns chunks ranked by keyword relevance
4. Fast (no API calls, native PostgreSQL)

**SQL Query**:
```sql
SELECT 
    c.id,
    c.content,
    ts_rank(c.content_tsv, plainto_tsquery('english', %s)) as bm25_score
FROM chunks c
WHERE c.content_tsv @@ plainto_tsquery('english', %s)
ORDER BY bm25_score DESC
LIMIT 20
```

**Key Functions**:
- `bm25_search(query, limit=20)` - Search website chunks
- `bm25_search_internal(query, limit=20)` - Search internal chunks
- `bm25_search_unified(query, website_limit=10, internal_limit=10)` - Search both

---

### 3. Vector Semantic Search

**File**: `lifeguard-pro-api/retrieval/vector_search.py`

**Purpose**: Semantic search using OpenAI embeddings + pgvector.

**How It Works**:
1. Generates query embedding using OpenAI `text-embedding-3-small` (1536 dimensions)
2. Searches PostgreSQL using pgvector `<=>` operator (cosine distance)
3. Converts distance to similarity: `similarity = 1 - distance`
4. Returns chunks ranked by semantic similarity

**SQL Query**:
```sql
SELECT 
    c.id,
    c.content,
    c.embedding <=> %s::vector as distance,
    c.embedding
FROM chunks c
WHERE c.embedding IS NOT NULL
ORDER BY distance ASC
LIMIT 20
```

**Key Functions**:
- `vector_search(query, limit=20, include_embeddings=True)` - Search website chunks
- `vector_search_internal(query, limit=20)` - Search internal chunks
- `vector_search_unified(query, website_limit=10, internal_limit=10)` - Search both

**Embedding Model**:
- Model: `text-embedding-3-small`
- Dimensions: 1536
- Provider: OpenAI API

---

### 4. RRF Fusion

**File**: `lifeguard-pro-api/retrieval/rrf_fusion.py`

**Purpose**: Merge BM25 and Vector results into a single ranked list.

**Algorithm**:
```
RRF_score = Σ(1 / (k + rank_i))

where:
  - k = 60 (standard constant)
  - rank_i = position in retrieval method i (1, 2, 3, ...)
```

**Example**:
```
Chunk appears in:
  - BM25 rank 3 → RRF += 1/(60+3) = 0.0159
  - Vector rank 5 → RRF += 1/(60+5) = 0.0154
  - Total RRF = 0.0313 ← High score (in both methods!)
```

**Key Functions**:
- `rrf_fusion(bm25_results, vector_results, k=60)` - Main fusion function
- `analyze_rrf_distribution(fused_results)` - Analyze distribution stats

**Why RRF?**:
- Chunks appearing in BOTH methods get highest scores
- Robust across different query types
- Research-backed algorithm (Reciprocal Rank Fusion)

---

### 5. MMR Diversity Selection

**File**: `lifeguard-pro-api/retrieval/mmr_diversity.py`

**Purpose**: Select diverse chunks to avoid redundancy while maintaining relevance.

**Algorithm**:
```
MMR = λ × relevance - (1-λ) × max_similarity

where:
  - λ = 0.7 (favor relevance)
  - relevance = RRF score
  - max_similarity = highest cosine similarity to already-selected chunks
```

**How It Works**:
1. Select first chunk (highest RRF score)
2. For each subsequent chunk:
   - Calculate relevance (RRF score)
   - Calculate max similarity to already-selected chunks (using embeddings)
   - Calculate MMR score
   - Select chunk with highest MMR score
3. Repeat until n chunks selected (default: 10)

**Key Functions**:
- `mmr_select(candidates, n=10, lambda_param=0.7)` - Main selection function
- `cosine_similarity(vec1, vec2)` - Calculate similarity between embeddings
- `analyze_mmr_diversity(selected)` - Analyze diversity stats

**Why MMR?**:
- Avoids returning 10 chunks from same document
- Balances relevance (RRF score) vs diversity (novelty)
- Ensures comprehensive information coverage
- Typically achieves 70-100% unique documents

---

### 6. CoVe Verification (Optional)

**File**: `lifeguard-pro-api/verification/cove.py`

**Purpose**: Verify claims in the response against retrieved evidence.

**Steps**:
1. Generate draft response from retrieved chunks
2. Extract claims from draft response
3. Map each claim to supporting evidence (chunks)
4. Verify each claim:
   - **SUPPORTED**: Strong evidence (similarity > 65%)
   - **PARTIALLY_SUPPORTED**: Weak evidence (similarity 50-65%)
   - **UNRESOLVED**: No evidence (similarity < 50%)
5. Calculate overall CoVe confidence

**Key Functions**:
- `verify_rag_response(query, chunks)` - Main verification function
- Uses claim extraction and evidence mapping modules

**Note**: CoVe is disabled by default (adds 30-60 seconds). Enable with `COVE_ENABLED=true`.

---

## Code Locations

### Main RAG Executor

**File**: `lifeguard-pro-api/core/rag_executor.py`

**Function**: `execute_rag_search(args, state)`

This is the **main entry point** that orchestrates the entire pipeline:
- Phase 2: Multi-Query Expansion
- Phase 3: Hybrid Retrieval (BM25 + Vector)
- Phase 3.3: RRF Fusion
- Phase 3.4: MMR Diversity
- Phase 4: CoVe Verification (optional)

### Retrieval Modules

All retrieval modules are in `lifeguard-pro-api/retrieval/`:

| Module | File | Purpose |
|--------|------|---------|
| MQE | `mq_expander.py` | Query expansion |
| BM25 | `bm25_search.py` | Keyword search |
| Vector | `vector_search.py` | Semantic search |
| RRF | `rrf_fusion.py` | Result fusion |
| MMR | `mmr_diversity.py` | Diversity selection |

### Configuration

**File**: `lifeguard-pro-api/config/rag_config.py`

Contains all tunable parameters:
- MQE settings (num_queries, model, temperature)
- BM25 settings (top_k, language)
- Vector settings (top_k, model)
- RRF settings (k_parameter)
- MMR settings (lambda_param, final_chunks)

### Simple RAG Node (Legacy)

**File**: `lifeguard-pro-api/nodes/rag_retrieval.py`

**Function**: `rag_retrieval(state)`

Simpler version that does basic vector search only (top 5 chunks). Used in some graph workflows.

### RAG Tool (Agent Integration)

**File**: `lifeguard-pro-api/tools/rag_search_tool.py`

**Function**: `rag_search(query)`

LangChain tool that agents can use. Returns comprehensive context including:
- Relevant chunks
- Document metadata
- Related links

---

## Database Schema

### Website Hierarchy

#### `documents` Table

```sql
CREATE TABLE documents (
  document_id       TEXT PRIMARY KEY,
  document_type     TEXT NOT NULL,  -- 'state', 'faq', 'pricing', 'course', etc.
  url               TEXT NOT NULL,
  title             TEXT,
  description       TEXT,
  last_updated      TIMESTAMPTZ,
  raw_json          JSONB,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

**Indexes**:
- `documents_type_idx` - Filter by document_type
- `documents_url_trgm_idx` - Fuzzy URL search

#### `chunks` Table

```sql
CREATE TABLE chunks (
  id             BIGSERIAL PRIMARY KEY,
  document_id    TEXT NOT NULL REFERENCES documents(document_id),
  chunk_index    INT NOT NULL,
  content        TEXT NOT NULL,
  token_count    INT,
  embedding      vector(1536),  -- OpenAI text-embedding-3-small
  content_tsv    tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(document_id, chunk_index)
);
```

**Indexes**:
- `chunks_embedding_hnsw_idx` - HNSW index for vector search (fast ANN)
- `chunks_tsv_gin_idx` - GIN index for full-text search (BM25)
- `chunks_doc_idx` - B-tree for document joins

#### `links` Table

```sql
CREATE TABLE links (
  id            BIGSERIAL PRIMARY KEY,
  document_id   TEXT NOT NULL REFERENCES documents(document_id),
  href          TEXT NOT NULL,
  anchor_text   TEXT,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

**Indexes**:
- `links_doc_idx` - Join to documents
- `links_href_trgm_idx` - Fuzzy href search

### Internal Hierarchy

#### `internal_documents` Table

```sql
CREATE TABLE internal_documents (
  document_id       TEXT PRIMARY KEY,
  document_type     TEXT NOT NULL,  -- 'internal_faq', 'internal_pricing_rules', etc.
  title             TEXT NOT NULL,
  description       TEXT,
  source_file       TEXT NOT NULL,
  version           TEXT DEFAULT '1.0',
  last_updated      TIMESTAMPTZ DEFAULT NOW(),
  metadata          JSONB DEFAULT '{}',
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

#### `internal_chunks` Table

```sql
CREATE TABLE internal_chunks (
  id                BIGSERIAL PRIMARY KEY,
  document_id       TEXT NOT NULL REFERENCES internal_documents(document_id),
  chunk_index       INT NOT NULL,
  content           TEXT NOT NULL,
  token_count       INT,
  document_type     TEXT NOT NULL,  -- Denormalized for faster filtering
  embedding         vector(1536),   -- Same as chunks table
  content_tsv       tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
  metadata          JSONB DEFAULT '{}',
  created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(document_id, chunk_index)
);
```

**Indexes**: Same as `chunks` table (HNSW, GIN, B-tree)

---

## Configuration

### Environment Variables

All configuration is done via environment variables (with defaults in `rag_config.py`):

```bash
# Multi-Query Expansion
MQE_ENABLED=true
MQE_NUM_QUERIES=3

# BM25 Search
BM25_ENABLED=true
BM25_TOP_K=15

# Vector Search
VECTOR_ENABLED=true
VECTOR_TOP_K=25

# RRF Fusion
RRF_ENABLED=true
RRF_K=60

# MMR Diversity
MMR_ENABLED=true
MMR_LAMBDA=0.7
MMR_FINAL=12

# Internal Content
INTERNAL_CONTENT_ENABLED=true
INTERNAL_TOP_K=5
WEBSITE_TOP_K=5

# CoVe Verification (optional, slow)
COVE_ENABLED=false
```

### Config File

**File**: `lifeguard-pro-api/config/rag_config.py`

```python
RAG_CONFIG = {
    "mq_expansion": {
        "enabled": True,
        "num_queries": 3,
        "model": "gpt-4o-mini",
        "temperature": 0.7
    },
    "bm25": {
        "enabled": True,
        "top_k_per_query": 15,
        "language": "english"
    },
    "vector": {
        "enabled": True,
        "top_k_per_query": 25,
        "model": "text-embedding-3-small"
    },
    "rrf": {
        "enabled": True,
        "k_parameter": 60
    },
    "mmr": {
        "enabled": True,
        "lambda_param": 0.7,
        "final_chunks": 12
    }
}
```

---

## Data Flow

### Complete Flow Diagram

```
┌─────────────────────────────────────────────────────────────┐
│ USER QUERY: "What is CPO?"                                  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 2: MQE                                                │
│                                                              │
│ Input:  "What is CPO?"                                      │
│ Process: LLM generates 3 variations                          │
│ Output: [                                                    │
│   "Certified Pool Operator certification...",              │
│   "Pool operator training program...",                      │
│   "CPO online certification process..."                     │
│ ]                                                            │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 3: HYBRID RETRIEVAL                                   │
│                                                              │
│ For EACH expanded query:                                     │
│                                                              │
│   ┌──────────────────────┐  ┌──────────────────────┐      │
│   │ BM25 Search           │  │ Vector Search        │      │
│   │                       │  │                      │      │
│   │ Query: "Certified..." │  │ Query: "Certified..."│      │
│   │                       │  │                      │      │
│   │ 1. PostgreSQL         │  │ 1. OpenAI API       │      │
│   │    ts_rank()          │  │    embedding         │      │
│   │ 2. Search content_tsv │  │ 2. pgvector <=>      │      │
│   │ 3. Return top 15      │  │ 3. Return top 25     │      │
│   │                       │  │                      │      │
│   │ Results:              │  │ Results:            │      │
│   │ - website: 10 chunks  │  │ - website: 15 chunks│      │
│   │ - internal: 5 chunks   │  │ - internal: 10 chunks│     │
│   └──────────────────────┘  └──────────────────────┘      │
│                                                              │
│ Combined:                                                    │
│ - All BM25 results: 45 chunks (3 queries × 15)            │
│ - All Vector results: 75 chunks (3 queries × 25)          │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 3.3: RRF FUSION                                       │
│                                                              │
│ Input:                                                       │
│   - BM25: 45 chunks                                         │
│   - Vector: 75 chunks                                       │
│                                                              │
│ Process:                                                     │
│   1. Calculate RRF score for each chunk                     │
│   2. Chunks in both methods get higher scores               │
│   3. Sort by RRF score DESC                                 │
│                                                              │
│ Output:                                                      │
│   - 87 unique chunks (some overlap)                         │
│   - 15 chunks found in BOTH methods (highest scores)      │
│   - 30 chunks from Vector only                              │
│   - 42 chunks from BM25 only                                │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 3.4: MMR DIVERSITY                                    │
│                                                              │
│ Input: 87 fused chunks                                      │
│                                                              │
│ Process:                                                     │
│   1. Select first chunk (highest RRF)                      │
│   2. For each remaining:                                     │
│      - Calculate MMR score                                  │
│      - Select highest MMR (relevance - similarity)           │
│   3. Repeat until 12 chunks selected                        │
│                                                              │
│ Output:                                                      │
│   - 12 diverse chunks                                       │
│   - 10 unique documents (83% diversity)                     │
│   - Balanced relevance + novelty                             │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 4: COVE VERIFICATION (Optional)                       │
│                                                              │
│ Process:                                                     │
│   1. Generate draft response                                │
│   2. Extract 13 claims                                      │
│   3. Map claims to evidence                                 │
│   4. Verify: 1 supported, 8 partial, 4 unresolved          │
│   5. Calculate CoVe confidence: 5.05%                       │
│                                                              │
│ Output:                                                      │
│   - Verified claims only                                    │
│   - Confidence scores                                        │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│ PHASE 5: RESPONSE GENERATION                                │
│                                                              │
│ Format:                                                      │
│   [Source 1: CPO Certification]                             │
│   URL: https://lifeguard-pro.org/cpo                        │
│   Content: Certified Pool Operator (CPO) is a...             │
│                                                              │
│   [Source 2: Pool Operator Training]                        │
│   URL: https://lifeguard-pro.org/training                   │
│   Content: The CPO program covers...                        │
│                                                              │
│ Final Response:                                              │
│   "CPO stands for Certified Pool Operator.                  │
│    It is a certification program that covers..."             │
│    [Citations: Source 1, Source 2]                          │
└─────────────────────────────────────────────────────────────┘
```

---

## Example Execution

### Complete Example: "What is CPO?"

**Step 1: Query Input**
```python
query = "What is CPO?"
```

**Step 2: MQE Expansion**
```python
expanded_queries = [
    {"query": "Certified Pool Operator certification requirements", "weight": 1.0},
    {"query": "Pool operator training program overview", "weight": 0.9},
    {"query": "CPO online certification process", "weight": 0.85}
]
```

**Step 3: Hybrid Retrieval**

For each expanded query:
- **BM25**: Searches `content_tsv` using PostgreSQL `ts_rank()`
- **Vector**: Generates embedding, searches using pgvector `<=>`

Results:
- BM25: 45 total chunks (15 per query × 3 queries)
- Vector: 75 total chunks (25 per query × 3 queries)

**Step 4: RRF Fusion**
```python
fused_chunks = rrf_fusion(bm25_results, vector_results, k=60)
# Result: 87 unique chunks, sorted by RRF score
```

**Step 5: MMR Diversity**
```python
final_chunks = mmr_select(fused_chunks, n=12, lambda_param=0.7)
# Result: 12 diverse chunks from 10 unique documents
```

**Step 6: Response Generation**
```python
context = format_chunks(final_chunks)
response = llm.generate(context + user_query)
# Result: "CPO stands for Certified Pool Operator..."
```

---

## Key Design Decisions

### Why Hierarchical?

1. **Efficiency**: Store document metadata once, not per chunk
2. **Context**: Each chunk knows its parent document (for citations)
3. **Flexibility**: Can retrieve chunks from multiple documents
4. **Scalability**: Easy to add new documents without restructuring

### Why Two Hierarchies?

1. **Separation of Concerns**: Website content vs internal documents
2. **Different Sources**: Scraped web pages vs internal files
3. **Unified Search**: Same embedding model and search strategies
4. **Flexible Filtering**: Can search one or both hierarchies

### Why Multi-Phase Pipeline?

1. **Coverage**: MQE ensures multiple query angles
2. **Robustness**: Hybrid search (BM25 + Vector) catches different patterns
3. **Quality**: RRF prioritizes chunks found by both methods
4. **Diversity**: MMR avoids redundant information
5. **Verification**: CoVe ensures factual accuracy (optional)

### Why These Algorithms?

1. **RRF**: Research-backed, robust across query types
2. **MMR**: Balances relevance and diversity effectively
3. **BM25**: Fast, exact keyword matching
4. **Vector**: Semantic understanding, handles synonyms

---

## Performance Metrics

### Typical Execution Times

| Phase | Time | Notes |
|-------|------|-------|
| MQE | ~600ms | 3 LLM calls (gpt-4o-mini) |
| BM25 | ~50ms | Native PostgreSQL |
| Vector | ~800ms | OpenAI API + pgvector search |
| RRF | ~10ms | Pure computation |
| MMR | ~40ms | Embedding similarity calculations |
| CoVe | ~1.5s | Optional, disabled by default |
| **Total** | **~1.5-2s** | Without CoVe |

### Retrieval Quality

| Metric | Value | Notes |
|--------|-------|-------|
| Queries per search | 3-5 | MQE expansion |
| Candidates retrieved | 60-120 | BM25 + Vector |
| Fused chunks | 30-90 | After RRF |
| Final chunks | 10-12 | After MMR |
| Document diversity | 70-100% | Unique documents in final set |

---

## Summary

This RAG system implements a **sophisticated multi-phase retrieval pipeline** with:

1. **Hierarchical Data Structure**: Documents → Chunks (website + internal)
2. **Multi-Query Expansion**: 3-5 query variations for better coverage
3. **Hybrid Retrieval**: BM25 (keyword) + Vector (semantic) search
4. **RRF Fusion**: Merges results prioritizing chunks in both methods
5. **MMR Diversity**: Selects diverse chunks to avoid redundancy
6. **CoVe Verification**: Optional claim verification for accuracy

**Key Files**:
- Main executor: `lifeguard-pro-api/core/rag_executor.py`
- Retrieval modules: `lifeguard-pro-api/retrieval/*.py`
- Configuration: `lifeguard-pro-api/config/rag_config.py`
- Database schema: `backup_data_code/db/001_init.sql` and `006_add_internal_content_tables.sql`

**Database**: PostgreSQL with pgvector extension
- Website: `documents` → `chunks` → `links`
- Internal: `internal_documents` → `internal_chunks`

This architecture provides **robust, diverse, and accurate retrieval** for the LifeGuard-Pro chatbot system.

