# Prompts and Memory Implementation Explained

This document explains how the prompt system works and how conversation memory is implemented in the Saigent backend.

---

## 📋 Table of Contents

1. [Prompt System Architecture](#prompt-system-architecture)
2. [How Prompts Are Linked](#how-prompts-are-linked)
3. [Memory Implementation](#memory-implementation)
4. [Complete Flow Diagram](#complete-flow-diagram)
5. [Code Examples](#code-examples)

---

## 🏗️ Prompt System Architecture

### Prompt Files Location

All prompts are defined in:
```
ai_engine/prompts/system_prompts.py
```

### Available Prompts

1. **`SYSTEM_PROMPT`** - Base system instructions
2. **`RAG_PROMPT`** - Prompt for RAG-based responses
3. **`NO_CONTEXT_PROMPT`** - Fallback when no knowledge base context
4. **`INTENT_DETECTION_PROMPT`** - For detecting customer intent (currently keyword-based)
5. **`CONFIDENCE_PROMPT`** - For estimating response confidence (currently heuristic-based)

---

## 🔗 How Prompts Are Linked

### 1. Prompt Import Chain

```
response_generator.py
    ↓ imports
system_prompts.py
    ↓ contains
SYSTEM_PROMPT, RAG_PROMPT, NO_CONTEXT_PROMPT, etc.
```

**Code:**
```python
# ai_engine/agents/response_generator.py
from ..prompts.system_prompts import (
    SYSTEM_PROMPT, 
    RAG_PROMPT, 
    NO_CONTEXT_PROMPT,
    INTENT_DETECTION_PROMPT,
    CONFIDENCE_PROMPT
)
```

### 2. Prompt Assembly Flow

The prompts are assembled in a **layered approach**:

#### **Step 1: System Instructions (Base Layer)**
```python
system_instructions = SYSTEM_PROMPT.format(
    business_name="Your Business",
    platform=platform  # "Instagram" or "Messenger"
)
```

**Result:**
```
You are a helpful AI customer service assistant for Your Business. 

Your role is to:
1. Answer customer questions accurately based on the provided knowledge base
2. Be friendly, professional, and empathetic
...
Current conversation platform: Instagram
```

#### **Step 2: RAG Context Layer**
```python
rag_prompt = RAG_PROMPT.format(
    context=rag_context,              # Retrieved knowledge base chunks
    conversation_history=conv_context,  # Previous messages
    query=query                      # Current customer message
)
```

**Result:**
```
Given the following context from the knowledge base and the customer's question, provide a helpful response.

Context from Knowledge Base:
[Source 1: Product Catalog]
Water bottles available in 500ml and 1L sizes...

Conversation History:
Customer: What sizes do you have?
Assistant: We have 500ml and 1L sizes available.

Customer Question: What is your whatsapp number. I need information
```

#### **Step 3: Final Prompt Assembly**
```python
full_prompt = f"{system_instructions}\n\n{rag_prompt}"
```

**Final Prompt Structure:**
```
[SYSTEM_PROMPT with business name and platform]
↓
[RAG_PROMPT with context, history, and query]
↓
[Sent to Ollama LLM]
↓
[Generated Response]
```

### 3. Prompt Selection Logic

The system chooses which prompt to use based on **context availability**:

```python
if rag_results and len(rag_results) > 0:
    # Use RAG_PROMPT (with knowledge base context)
    response_text = self._generate_with_context(...)
else:
    # Use NO_CONTEXT_PROMPT (fallback)
    response_text = self._generate_without_context(...)
```

**Flow:**
```
Incoming Message
    ↓
Retrieve from Knowledge Base (RAG)
    ↓
    ├─→ Has Context? → Use RAG_PROMPT
    │
    └─→ No Context? → Use NO_CONTEXT_PROMPT
```

---

## 🧠 Memory Implementation

### Memory Types

The system implements **conversation memory** (short-term context) but **NOT persistent memory** across sessions.

### 1. Conversation History Memory

**Location:** `_build_conversation_context()` method

**How it works:**
```python
def _build_conversation_context(self, messages):
    """Build conversation history context"""
    if not messages or len(messages) == 0:
        return "No previous conversation history."
    
    context = []
    # Get last 10 messages (most recent first in queryset)
    for msg in list(messages)[:10][::-1]:  # Reverse to chronological order
        role = "Customer" if msg.direction == "inbound" else "Assistant"
        context.append(f"{role}: {msg.content}")
    
    return "\n".join(context)
```

**What it does:**
1. **Fetches last 10 messages** from the database for the conversation
2. **Reverses order** to show chronological (oldest → newest)
3. **Formats as text** with role labels:
   ```
   Customer: Hello
   Assistant: Hi! How can I help you?
   Customer: What sizes do you have?
   Assistant: We have 500ml and 1L sizes.
   Customer: What is your whatsapp number?
   ```

### 2. Memory Storage

**Database Models:**
- **`Conversation`** - Stores conversation metadata
- **`Message`** - Stores individual messages (inbound/outbound)

**Schema:**
```python
# messaging/models.py
class Conversation(models.Model):
    participant_id = models.CharField(...)  # Customer ID
    participant_name = models.CharField(...)
    account = models.ForeignKey(ConnectedAccount, ...)
    # ... other fields

class Message(models.Model):
    conversation = models.ForeignKey(Conversation, ...)
    direction = models.CharField(...)  # "inbound" or "outbound"
    content = models.TextField(...)
    created_at = models.DateTimeField(...)
    # ... other fields
```

### 3. Memory Retrieval

**When generating a response:**
```python
# In generate_draft() method
conversation_history = conversation.messages.all()[:10]
conv_context = self._build_conversation_context(conversation_history)
```

**Query:**
- Gets all messages for the conversation
- Limits to last 10 messages
- Orders by `created_at` (newest first, then reversed)

### 4. Memory Injection into Prompts

The conversation history is **injected into the RAG_PROMPT**:

```python
rag_prompt = RAG_PROMPT.format(
    context=rag_context,              # Knowledge base chunks
    conversation_history=conv_context,  # ← Memory injected here
    query=query                       # Current message
)
```

**In the prompt template:**
```python
RAG_PROMPT = """Given the following context from the knowledge base and the customer's question, provide a helpful response.

Context from Knowledge Base:
{context}

Conversation History:
{conversation_history}  ← Memory appears here

Customer Question: {query}
...
"""
```

---

## 🔄 Complete Flow Diagram

```
┌─────────────────────────────────────────────────────────────┐
│ 1. Incoming Message Received                                │
│    - Webhook receives message                               │
│    - Celery task: process_instagram_message()               │
│    - Creates Message record in DB                           │
└────────────────────┬──────────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────────┐
│ 2. AI Draft Generation Triggered                            │
│    - Celery task: generate_ai_draft()                       │
│    - Calls: ResponseGenerator.generate_draft()              │
└────────────────────┬──────────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────────┐
│ 3. Memory Retrieval                                         │
│    conversation_history = conversation.messages.all()[:10]    │
│    conv_context = _build_conversation_context(history)       │
│                                                              │
│    Result: "Customer: Hello\nAssistant: Hi!\n..."           │
└────────────────────┬──────────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────────┐
│ 4. RAG Context Retrieval                                    │
│    retriever = RAGRetriever(session_id)                      │
│    chunks = retriever.retrieve_with_metrics(query, top_k=5)  │
│                                                              │
│    Result: [Chunk1, Chunk2, ...] from knowledge base         │
└────────────────────┬──────────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────────┐
│ 5. Prompt Assembly                                          │
│                                                              │
│    system_instructions = SYSTEM_PROMPT.format(               │
│        business_name="Your Business",                       │
│        platform="Instagram"                                  │
│    )                                                         │
│                                                              │
│    rag_context = _format_rag_context(chunks)                │
│                                                              │
│    rag_prompt = RAG_PROMPT.format(                           │
│        context=rag_context,          ← Knowledge base        │
│        conversation_history=conv_context, ← MEMORY         │
│        query=query                    ← Current message      │
│    )                                                         │
│                                                              │
│    full_prompt = system_instructions + "\n\n" + rag_prompt   │
└────────────────────┬──────────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────────┐
│ 6. LLM Generation                                           │
│    response = llm.invoke(full_prompt)                        │
│                                                              │
│    The LLM sees:                                             │
│    - System instructions (role, guidelines)                 │
│    - Knowledge base context (RAG chunks)                    │
│    - Conversation history (last 10 messages) ← MEMORY       │
│    - Current customer question                              │
└────────────────────┬──────────────────────────────────────┘
                      ↓
┌─────────────────────────────────────────────────────────────┐
│ 7. Draft Creation                                           │
│    - Creates AIResponseDraft record                        │
│    - Stores response, metrics, debug logs                   │
│    - Status: 'pending' (waits for human approval)           │
└─────────────────────────────────────────────────────────────┘
```

---

## 💻 Code Examples

### Example 1: Full Prompt Assembly

```python
# In response_generator.py

def _build_full_prompt(self, query, rag_context, conv_context, platform):
    """Build the complete prompt for the LLM"""
    
    # Step 1: System instructions
    system_instructions = SYSTEM_PROMPT.format(
        business_name="Your Business",
        platform=platform  # "Instagram" or "Messenger"
    )
    
    # Step 2: RAG prompt with memory
    rag_prompt = RAG_PROMPT.format(
        context=rag_context,              # Knowledge base chunks
        conversation_history=conv_context,  # Memory (last 10 messages)
        query=query                       # Current message
    )
    
    # Step 3: Combine
    return f"{system_instructions}\n\n{rag_prompt}"
```

### Example 2: Memory Building

```python
# In response_generator.py

def _build_conversation_context(self, messages):
    """Build conversation history context"""
    if not messages or len(messages) == 0:
        return "No previous conversation history."
    
    context = []
    # Get last 10 messages, reverse to chronological order
    for msg in list(messages)[:10][::-1]:
        role = "Customer" if msg.direction == "inbound" else "Assistant"
        context.append(f"{role}: {msg.content}")
    
    return "\n".join(context)
```

**Example Output:**
```
Customer: Hello
Assistant: Hi! How can I help you today?
Customer: What sizes do you have?
Assistant: We have 500ml and 1L sizes available.
Customer: What is your whatsapp number?
```

### Example 3: Complete Generation Flow

```python
# In generate_draft() method

# 1. Get conversation history (MEMORY)
conversation_history = conversation.messages.all()[:10]
conv_context = self._build_conversation_context(conversation_history)

# 2. Retrieve RAG context
chunks = retriever.retrieve_with_metrics(query, top_k=5)
rag_context = self._format_rag_context(chunks)

# 3. Build full prompt (with memory)
prompt = self._build_full_prompt(
    query=query,
    rag_context=rag_context,
    conv_context=conv_context,  # ← Memory injected here
    platform=platform
)

# 4. Generate response
response = self.llm.invoke(prompt)
```

---

## 🎯 Key Points

### Prompt Linking
1. **Prompts are imported** from `system_prompts.py` into `response_generator.py`
2. **Layered assembly**: System prompt → RAG prompt → Full prompt
3. **Conditional selection**: RAG_PROMPT (with context) or NO_CONTEXT_PROMPT (fallback)
4. **Dynamic formatting**: Prompts use `.format()` to inject variables

### Memory Implementation
1. **Short-term only**: Last 10 messages per conversation
2. **Database-backed**: Messages stored in PostgreSQL
3. **Text-based**: Memory formatted as plain text in prompts
4. **Chronological order**: Oldest → newest in context
5. **Role-aware**: Labels messages as "Customer" or "Assistant"

### Memory Limitations
- **No persistent memory** across sessions (each conversation starts fresh)
- **Fixed window**: Only last 10 messages (configurable)
- **No semantic memory**: Doesn't remember facts about the customer
- **No long-term context**: Previous conversations not accessible

### Future Enhancements
- **Semantic memory**: Store customer preferences, past interactions
- **Long-term context**: Access to previous conversations
- **Memory summarization**: Compress old messages into summaries
- **Personalization**: Remember customer details across sessions

---

## 📊 Memory vs. RAG Context

| Aspect | Memory (Conversation History) | RAG Context (Knowledge Base) |
|--------|-------------------------------|------------------------------|
| **Source** | Previous messages in same conversation | Uploaded documents/websites |
| **Scope** | Last 10 messages | All knowledge base chunks |
| **Lifespan** | Per conversation | Persistent across all conversations |
| **Purpose** | Maintain conversation flow | Provide factual information |
| **Format** | "Customer: ...\nAssistant: ..." | "[Source 1: ...]\nContent..." |
| **Retrieval** | Database query (Message.objects) | Vector similarity search |

---

## 🔍 Debugging Memory

To see what memory is being used:

1. **Check debug logs** in `AIResponseDraft.debug_logs`:
   ```python
   draft = AIResponseDraft.objects.get(id=draft_id)
   for log in draft.debug_logs:
       if log['step'] == 'context_built':
           print(log['details'])  # Shows history_messages count
   ```

2. **View conversation history**:
   ```python
   conversation = Conversation.objects.get(id=conv_id)
   messages = conversation.messages.all()[:10]
   for msg in messages:
       print(f"{msg.direction}: {msg.content}")
   ```

3. **Check the actual prompt** (add logging):
   ```python
   logger.debug(f"Full prompt:\n{full_prompt}")
   ```

---

## 📝 Summary

**Prompts:**
- Defined in `system_prompts.py`
- Imported into `response_generator.py`
- Assembled in layers (system → RAG → full)
- Dynamically formatted with context and memory

**Memory:**
- Stored in PostgreSQL (`Message` model)
- Retrieved as last 10 messages per conversation
- Formatted as text with role labels
- Injected into `RAG_PROMPT` as `conversation_history`
- **Short-term only** (no persistent memory across sessions)

**Flow:**
```
Message → Retrieve Memory → Retrieve RAG → Assemble Prompt → Generate Response
```

---

**End of Document**

