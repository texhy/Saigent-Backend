# RAG & LLM Testing Guide

This guide explains how to test the RAG retrieval and LLM response generation system.

---

## 📋 Table of Contents

1. [Overview](#overview)
2. [Recent Changes](#recent-changes)
3. [Testing Methods](#testing-methods)
4. [Understanding the Results](#understanding-the-results)
5. [Troubleshooting](#troubleshooting)
6. [Fine-tuning Issues](#fine-tuning-issues)

---

## 🎯 Overview

The system has been simplified to use **vector similarity only** (removed BM25, RRF, MRR, NDCG). This makes it:
- Faster
- Easier to debug
- More predictable

### Key Components

1. **RAG Retriever** (`knowledge/services/retriever.py`)
   - Uses simple vector similarity search
   - Logs retrieved chunks to `chunk_logs/` directory
   - Returns chunks with similarity scores

2. **Response Generator** (`ai_engine/agents/response_generator.py`)
   - Generates responses using Ollama LLM
   - Uses conversation history (last 10 messages per person)
   - Formats prompts with RAG context

3. **Prompts** (`ai_engine/prompts/system_prompts.py`)
   - Updated to be brief and concise
   - Removed greeting patterns
   - Direct, professional responses

---

## 🔄 Recent Changes

### 1. Simplified Retrieval

**Before:**
- Hybrid search (Vector + BM25)
- RRF fusion
- MRR and NDCG metrics

**After:**
- Simple vector similarity only
- Basic metrics (similarity scores, retrieval time)
- Faster and simpler

### 2. Chunk Logging

All retrieved chunks are now logged to `chunk_logs/` directory:
```
chunk_logs/
  chunks_20251210_143022.txt
  chunks_20251210_143045.txt
  ...
```

Each log file contains:
- Query text
- Session ID
- Timestamp
- Number of chunks retrieved
- Full content of each chunk with similarity scores

### 3. Improved Prompts

**Changes:**
- Removed greeting patterns ("Hey there", "Hello", etc.)
- Made responses more brief and direct
- Only greet if customer just greeted you
- Professional but friendly tone

### 4. Per-Person Conversation History

Each conversation maintains its own history:
- Last 10 messages per conversation
- Stored in PostgreSQL
- Retrieved automatically when generating responses
- Formatted as "Customer: ...\nAssistant: ..."

---

## 🧪 Testing Methods

### Method 1: Interactive Terminal Tool

**Start the interactive testing tool:**
```bash
cd saigent-backend
source sai_venv/bin/activate
python test_rag_llm.py
```

**Interactive Commands:**
```
💬 Query: rag What is your whatsapp number?
💬 Query: llm How are you?
💬 Query: full What sizes do you have?
💬 Query: What is your pricing?
💬 Query: exit
```

**Commands:**
- `rag <query>` - Test RAG retrieval only
- `llm <query>` - Test LLM generation only (no RAG)
- `full <query>` - Test full pipeline (RAG + LLM)
- `<query>` - Test full pipeline (default)
- `exit` - Quit

### Method 2: Command-Line Mode

**Test RAG retrieval:**
```bash
python test_rag_llm.py rag <session_id> "What is your whatsapp number?"
```

**Test LLM only:**
```bash
python test_rag_llm.py llm "How are you?"
```

**Test full pipeline:**
```bash
python test_rag_llm.py full <session_id> "What sizes do you have?" [conversation_id]
```

### Method 3: Python Script

```python
import os
import sys
import django

sys.path.append('/path/to/saigent-backend')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'saigent_core.settings.development')
django.setup()

from test_rag_llm import test_full_pipeline

result = test_full_pipeline(
    session_id="your-session-id",
    query="What is your pricing?",
    conversation_id=123  # Optional
)

print(result['response'])
```

### Method 4: Django Shell

```bash
python manage.py shell
```

```python
from knowledge.services.retriever import RAGRetriever
from ai_engine.agents.response_generator import ResponseGenerator

# Test RAG
retriever = RAGRetriever("your-session-id", use_simple_vector=True)
result = retriever.retrieve_with_metrics("What is your pricing?", top_k=5)
print(f"Retrieved {len(result['chunks'])} chunks")

# Test LLM
generator = ResponseGenerator()
response = generator._generate_without_context("What is your pricing?")
print(response)
```

---

## 📊 Understanding the Results

### RAG Retrieval Results

```python
{
    "chunks": [
        {
            "id": 123,
            "content": "Our pricing starts at $10/month...",
            "source_title": "Product Catalog",
            "similarity": 0.8523,  # Cosine similarity (0-1)
            "score": 0.8523
        },
        ...
    ],
    "metrics": {
        "vector_scores": [0.8523, 0.7891, 0.6543],
        "retrieval_time_ms": 45,
        "num_results": 3
    }
}
```

**Similarity Scores:**
- `0.8-1.0`: Very relevant
- `0.6-0.8`: Relevant
- `0.4-0.6`: Somewhat relevant
- `0.0-0.4`: Not very relevant

### LLM Response

The LLM generates a response based on:
1. System instructions (role, guidelines)
2. RAG context (retrieved chunks)
3. Conversation history (last 10 messages)
4. Current query

**Expected Format:**
- Brief (1-3 sentences)
- Direct (no unnecessary greetings)
- Professional but friendly
- Based on provided context

---

## 🔍 Troubleshooting

### Issue 1: No Chunks Retrieved

**Symptoms:**
- `retrieved 0 chunks`
- Empty `chunks` list

**Possible Causes:**
1. No knowledge base uploaded for this session
2. Knowledge base status is not 'ready'
3. Query embedding failed

**Solutions:**
```python
# Check knowledge bases
from knowledge.models import KnowledgeBase
kbs = KnowledgeBase.objects.filter(session_id="your-session-id", status='ready')
print(f"Found {kbs.count()} ready knowledge bases")

# Check chunks
from knowledge.models import KnowledgeChunk
chunks = KnowledgeChunk.objects.filter(knowledge_base__session_id="your-session-id")
print(f"Found {chunks.count()} chunks")
```

### Issue 2: Low Similarity Scores

**Symptoms:**
- Similarity scores < 0.5
- Irrelevant chunks retrieved

**Possible Causes:**
1. Query doesn't match knowledge base content
2. Embedding model mismatch
3. Knowledge base content is too different

**Solutions:**
1. Check chunk logs in `chunk_logs/` directory
2. Verify knowledge base content matches query domain
3. Try re-uploading knowledge base with better content

### Issue 3: LLM Always Greets

**Symptoms:**
- Responses start with "Hey there", "Hello", etc.

**Possible Causes:**
1. Prompt not updated
2. Fine-tuned model has greeting patterns
3. Conversation history shows greeting

**Solutions:**
1. Check `system_prompts.py` - should have "Do NOT start with greetings"
2. Test without conversation history:
   ```python
   response = generator._generate_without_context("What is pricing?")
   ```
3. Check if fine-tuned model needs retraining

### Issue 4: Short Responses

**Symptoms:**
- Responses are too brief (1 sentence)
- Missing important information

**Possible Causes:**
1. Prompt says "1-3 sentences"
2. LLM is being too concise
3. Context is insufficient

**Solutions:**
1. Adjust prompt in `system_prompts.py`:
   ```python
   - Keep it concise (1-3 sentences ideal for messaging platforms)
   + Provide complete but concise answers (2-4 sentences)
   ```
2. Check if RAG context has enough information
3. Verify conversation history is being used

### Issue 5: Fine-tuned Model Not Working Without RAG

**Symptoms:**
- Model works with RAG context
- Model fails/gives poor responses without RAG

**Possible Causes:**
1. Model was fine-tuned on RAG-augmented prompts
2. Model expects context format
3. Model needs system prompt structure

**Solutions:**
1. **Check fine-tuning data format:**
   - Was the model trained with RAG context?
   - Does it expect a specific prompt structure?

2. **Test with different prompts:**
   ```python
   # Test with minimal prompt
   prompt = f"Answer this question: {query}"
   response = generator.llm.invoke(prompt)
   ```

3. **Check model behavior:**
   ```python
   # Test raw model
   from langchain_community.llms import Ollama
   llm = Ollama(model="saigent:latest")
   response = llm.invoke("What is 2+2?")
   print(response)
   ```

4. **Possible fixes:**
   - Retrain model with diverse prompts (with and without context)
   - Use a base model for no-context scenarios
   - Add fallback logic to use different models

---

## 🎓 Fine-tuning Issues Explained

### Why Fine-tuned Model Fails Without RAG

**The Problem:**
Your fine-tuned model (`saigent:latest`) was likely trained on prompts that **always included RAG context**. When you test without RAG, the prompt structure is different, and the model doesn't know how to handle it.

**Example Training Data:**
```
Input: "Context: [RAG chunks]\n\nQuestion: What is pricing?\n\nResponse:"
Output: "Our pricing starts at $10/month..."
```

**When Testing Without RAG:**
```
Input: "Question: What is pricing?\n\nResponse:"
Output: [Model is confused, gives poor response]
```

### Solutions

#### Solution 1: Retrain with Diverse Prompts

Include both RAG and no-RAG examples in training:

```python
# Training examples
examples = [
    {
        "input": "Context: [chunks]\n\nQuestion: What is pricing?\n\nResponse:",
        "output": "Our pricing starts at $10/month..."
    },
    {
        "input": "Question: What is pricing? (No context available)\n\nResponse:",
        "output": "I don't have specific pricing information. Let me connect you with a human agent."
    },
    # ... more examples
]
```

#### Solution 2: Use Different Models

```python
class ResponseGenerator:
    def __init__(self):
        self.llm_with_context = Ollama(model="saigent:latest")  # Fine-tuned
        self.llm_no_context = Ollama(model="llama3.2:3b")  # Base model
    
    def _generate_with_context(self, ...):
        return self.llm_with_context.invoke(prompt)
    
    def _generate_without_context(self, ...):
        return self.llm_no_context.invoke(prompt)
```

#### Solution 3: Always Provide Context Structure

Even when no RAG chunks, provide empty context:

```python
def _generate_without_context(self, query):
    # Provide same structure as with context
    prompt = f"""Context from Knowledge Base:
No relevant information found.

Customer Question: {query}

Response:"""
    return self.llm.invoke(prompt)
```

---

## 📝 Testing Checklist

Before deploying, test:

- [ ] RAG retrieval returns relevant chunks
- [ ] Similarity scores are reasonable (> 0.5 for relevant queries)
- [ ] Chunk logs are created in `chunk_logs/` directory
- [ ] LLM responses are brief and direct
- [ ] LLM doesn't always greet
- [ ] Conversation history is used correctly
- [ ] Each person has separate conversation history
- [ ] Fine-tuned model works with RAG context
- [ ] Fallback works when no RAG context
- [ ] Responses are professional and helpful

---

## 🚀 Quick Test Commands

```bash
# Test RAG only
python test_rag_llm.py rag <session_id> "What is your pricing?"

# Test LLM only
python test_rag_llm.py llm "What is your pricing?"

# Test full pipeline
python test_rag_llm.py full <session_id> "What is your pricing?"

# Interactive mode
python test_rag_llm.py
```

---

## 📂 File Locations

- **Testing Script:** `test_rag_llm.py`
- **RAG Retriever:** `knowledge/services/retriever.py`
- **Response Generator:** `ai_engine/agents/response_generator.py`
- **Prompts:** `ai_engine/prompts/system_prompts.py`
- **Chunk Logs:** `chunk_logs/` (created automatically)

---

## 💡 Tips

1. **Check chunk logs first** - They show exactly what RAG retrieved
2. **Test with and without history** - Conversation context affects responses
3. **Compare similarity scores** - Higher scores = more relevant
4. **Test edge cases** - Empty queries, no context, etc.
5. **Monitor response length** - Should be 1-3 sentences for messaging

---

**End of Guide**

