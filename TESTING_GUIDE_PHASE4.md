# Phase 4 Testing Guide - RAG System

Complete guide to testing the RAG (Retrieval-Augmented Generation) implementation.

---

## Prerequisites

### 1. OpenAI API Key
You **MUST** have an OpenAI API key for Phase 4 to work.

**Get API Key:**
1. Go to https://platform.openai.com/api-keys
2. Create new secret key
3. Copy the key (sk-...)

**Add to .env:**
```bash
nano .env
# Add this line:
OPENAI_API_KEY=sk-your-actual-api-key-here
```

### 2. Install tiktoken
```bash
source sai_venv/bin/activate
pip install tiktoken==0.5.2
```

### 3. Ensure Services Running
```bash
# Terminal 1: Django
python manage.py runserver

# Terminal 2: Celery
celery -A saigent_core worker -l info

# Terminal 3: Redis
redis-server
```

---

## Test Sequence

### Test 1: Upload a Website

```bash
# Get your session ID first by connecting Instagram/Messenger
# Or just visit http://localhost:8000/connectors/accounts/

curl -X POST http://localhost:8000/knowledge/upload/website/ \
  -b "sessionid=YOUR_SESSION_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://en.wikipedia.org/wiki/Artificial_intelligence",
    "max_pages": 5
  }'
```

**Expected Response:**
```json
{
  "knowledge_base_id": 1,
  "status": "processing",
  "message": "Website is being processed. This may take a few minutes."
}
```

**What Happens:**
1. Knowledge base created with status='processing'
2. Celery task queued
3. Immediate 202 response returned
4. Background processing starts

---

### Test 2: Monitor Processing

**Check Celery Logs** (Terminal 2):
```
[2025-12-10 10:30:00] INFO 🚀 Starting website processing for KB 1: https://en.wikipedia.org/...
[2025-12-10 10:30:01] INFO 🕷️ Starting scrape of https://en.wikipedia.org/... (max 5 pages)
[2025-12-10 10:30:02] INFO ✅ Scraped page 1/5: https://en.wikipedia.org/.../Artificial_intelligence
[2025-12-10 10:30:03] INFO 📄 Processing page 1/5: https://en.wikipedia.org/.../Artificial_intelligence
[2025-12-10 10:30:04] INFO 🔢 Generating embeddings for 8 chunks
[2025-12-10 10:30:05] INFO ✅ Generated 8 embeddings
[2025-12-10 10:30:06] INFO ✅ Saved 8 chunks from page 1
...
[2025-12-10 10:32:00] INFO 🎉 Successfully processed 42 chunks for KB 1
```

**Check Status via API:**
```bash
curl http://localhost:8000/knowledge/bases/ \
  -b "sessionid=YOUR_SESSION_ID"
```

**Expected (while processing):**
```json
{
  "knowledge_bases": [
    {
      "id": 1,
      "status": "processing",
      "total_chunks": 0,
      ...
    }
  ]
}
```

**Expected (after completion):**
```json
{
  "knowledge_bases": [
    {
      "id": 1,
      "source_type": "website",
      "source_url": "https://en.wikipedia.org/wiki/Artificial_intelligence",
      "source_title": "Artificial intelligence - Wikipedia",
      "status": "ready",
      "total_chunks": 42,
      "chunk_count": 42,
      "error_message": null,
      "created_at": "2025-12-10T10:30:00Z"
    }
  ],
  "count": 1
}
```

---

### Test 3: Test Retrieval

```bash
curl -X POST http://localhost:8000/knowledge/test-retrieval/ \
  -b "sessionid=YOUR_SESSION_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is artificial intelligence?",
    "top_k": 3
  }'
```

**Expected Response:**
```json
{
  "query": "What is artificial intelligence?",
  "results": [
    {
      "id": 5,
      "content": "Artificial intelligence (AI) is intelligence demonstrated by machines, as opposed to natural intelligence displayed by animals including humans...",
      "metadata": {
        "url": "https://en.wikipedia.org/wiki/Artificial_intelligence",
        "title": "Artificial intelligence - Wikipedia",
        "description": "...",
        "word_count": 1234
      },
      "source_url": "https://en.wikipedia.org/wiki/Artificial_intelligence",
      "source_title": "Artificial intelligence - Wikipedia",
      "similarity": 0.89,
      "rerank_score": 0.92
    },
    {
      "id": 12,
      "content": "Machine learning is a subset of artificial intelligence...",
      "metadata": {...},
      "similarity": 0.85,
      "rerank_score": 0.87
    },
    {
      "id": 8,
      "content": "AI research has tried to incorporate intelligence...",
      "metadata": {...},
      "similarity": 0.82,
      "rerank_score": 0.83
    }
  ],
  "count": 3
}
```

---

### Test 4: Get Knowledge Base Details

```bash
curl http://localhost:8000/knowledge/bases/1/ \
  -b "sessionid=YOUR_SESSION_ID"
```

**Expected Response:**
```json
{
  "knowledge_base": {
    "id": 1,
    "source_type": "website",
    "source_url": "https://en.wikipedia.org/wiki/Artificial_intelligence",
    "source_title": "Artificial intelligence - Wikipedia",
    "status": "ready",
    "total_chunks": 42,
    "chunk_count": 42,
    "error_message": null,
    "created_at": "2025-12-10T10:30:00Z"
  },
  "sample_chunks": [
    {
      "id": 1,
      "chunk_index": 0,
      "content": "Artificial intelligence (AI) is...",
      "metadata": {...},
      "knowledge_base_title": "Artificial intelligence - Wikipedia",
      "created_at": "2025-12-10T10:30:05Z"
    },
    ...
  ]
}
```

---

### Test 5: Get Statistics

```bash
curl http://localhost:8000/knowledge/stats/ \
  -b "sessionid=YOUR_SESSION_ID"
```

**Expected Response:**
```json
{
  "total_knowledge_bases": 1,
  "ready": 1,
  "processing": 0,
  "failed": 0,
  "total_chunks": 42
}
```

---

### Test 6: Test Multiple Queries

```bash
# Query 1: Machine Learning
curl -X POST http://localhost:8000/knowledge/test-retrieval/ \
  -b "sessionid=YOUR_SESSION_ID" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is machine learning?", "top_k": 2}'

# Query 2: Neural Networks
curl -X POST http://localhost:8000/knowledge/test-retrieval/ \
  -b "sessionid=YOUR_SESSION_ID" \
  -H "Content-Type: application/json" \
  -d '{"query": "How do neural networks work?", "top_k": 2}'

# Query 3: AI Applications
curl -X POST http://localhost:8000/knowledge/test-retrieval/ \
  -b "sessionid=YOUR_SESSION_ID" \
  -H "Content-Type: application/json" \
  -d '{"query": "What are applications of AI?", "top_k": 2}'
```

---

### Test 7: Upload Another Website

```bash
curl -X POST http://localhost:8000/knowledge/upload/website/ \
  -b "sessionid=YOUR_SESSION_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://python.org",
    "max_pages": 10
  }'
```

Then query both knowledge bases:
```bash
curl -X POST http://localhost:8000/knowledge/test-retrieval/ \
  -b "sessionid=YOUR_SESSION_ID" \
  -H "Content-Type: application/json" \
  -d '{"query": "What is Python?", "top_k": 5}'
```

**Should return results from both websites!**

---

### Test 8: Delete Knowledge Base

```bash
curl -X DELETE http://localhost:8000/knowledge/bases/1/delete/ \
  -b "sessionid=YOUR_SESSION_ID"
```

**Expected Response:**
```json
{
  "message": "Knowledge base deleted successfully"
}
```

**Verify deletion:**
```bash
curl http://localhost:8000/knowledge/bases/ \
  -b "sessionid=YOUR_SESSION_ID"
```

---

## Verify in Django Admin

1. **Login to admin:**
   ```
   http://localhost:8000/admin/
   ```

2. **Check Knowledge Bases:**
   - Go to "Knowledge bases"
   - Should see your uploaded websites
   - Check status, chunk count

3. **Check Knowledge Chunks:**
   - Go to "Knowledge chunks"
   - Should see all chunks
   - Check content, metadata
   - **Note**: Embeddings not shown (too large)

---

## Check Database Directly

```bash
psql -U saigent_user -d saigent_db -h localhost

# List knowledge bases
SELECT id, source_title, status, total_chunks FROM knowledge_base;

# Count chunks
SELECT COUNT(*) FROM knowledge_chunks;

# Test vector similarity (sample query)
SELECT content, metadata 
FROM knowledge_chunks 
WHERE knowledge_base_id = 1 
LIMIT 5;
```

---

## Performance Testing

### Test Processing Speed

```bash
time curl -X POST http://localhost:8000/knowledge/upload/website/ \
  -b "sessionid=YOUR_SESSION_ID" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com", "max_pages": 20}'
```

**Watch Celery logs for timing:**
- Scraping: ~10-20 seconds for 20 pages
- Embedding: ~5-10 seconds total
- Total: ~20-40 seconds

### Test Retrieval Speed

```bash
time curl -X POST http://localhost:8000/knowledge/test-retrieval/ \
  -b "sessionid=YOUR_SESSION_ID" \
  -H "Content-Type: application/json" \
  -d '{"query": "test query", "top_k": 10}'
```

**Expected**: < 1 second

---

## Cost Estimation

### OpenAI Pricing
- **text-embedding-3-small**: $0.02 per 1M tokens
- **Average website** (20 pages, 50,000 words): ~70,000 tokens
- **Cost**: ~$0.0014 (less than a penny!)

### Check Costs

```python
from knowledge.services.embedder import TextEmbedder

embedder = TextEmbedder()

# Sample text
text = "Your website content here..." * 1000

# Estimate cost
estimate = embedder.estimate_cost(text)
print(f"Tokens: {estimate['tokens']}")
print(f"Cost: ${estimate['estimated_cost_usd']:.4f}")
```

---

## Troubleshooting

### Problem: "OpenAI API key not set"

**Solution:**
```bash
# Check .env
cat .env | grep OPENAI_API_KEY

# Set it
echo "OPENAI_API_KEY=sk-your-key" >> .env

# Restart server
python manage.py runserver
```

### Problem: "Processing stuck"

**Check Celery logs:**
```bash
# Celery should show processing
# If not, restart:
celery -A saigent_core worker -l info
```

### Problem: "No results from retrieval"

**Verify:**
1. Knowledge base status is 'ready'
2. total_chunks > 0
3. pgvector extension installed
4. Session ID matches

### Problem: "pgvector error"

**Fix:**
```bash
sudo -u postgres psql -d saigent_db -c "CREATE EXTENSION IF NOT EXISTS vector;"
python manage.py migrate
```

---

## Success Criteria

✅ Phase 4 is working if:
1. Website uploads without errors
2. Celery processes async
3. Chunks appear in database
4. Retrieval returns relevant results
5. Similarity scores make sense (0.7-0.9 for good matches)
6. Multiple knowledge bases work together
7. Delete works correctly

---

## Sample Test Websites

Good websites for testing:
- https://en.wikipedia.org/wiki/Artificial_intelligence (comprehensive)
- https://python.org (well-structured)
- https://docs.djangoproject.com/en/stable/ (documentation)
- https://example.com (simple test)

---

## Next Steps

Once Phase 4 is verified:
1. ✅ RAG retrieval working
2. ✅ Knowledge base management working
3. ✅ Embeddings generating correctly
4. ✅ Costs acceptable

**Ready for Phase 5: LangGraph AI Engine!**

This will connect:
- Phase 3: Incoming messages
- Phase 4: RAG retrieval
- Phase 5: AI response generation
- → Automatic intelligent replies! 🤖

---

**Happy Testing!** 🚀

