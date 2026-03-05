# AI Response System Implementation Plan

## Overview

This document outlines the implementation plan for an AI-powered message response system with human-in-the-loop approval. The system will:

1. **Receive inbound messages** via webhooks from Instagram/Messenger
2. **Generate AI draft responses** using RAG + LangGraph
3. **Queue drafts for human approval** in the frontend
4. **Send approved messages** back to the customer
5. **Provide comprehensive debugging** for RAG retrieval metrics

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              MESSAGE FLOW                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   Customer          Webhook           Celery            AI Engine           │
│   Message   ──►    Received   ──►    Task Queue  ──►   RAG + LLM            │
│                                                              │              │
│                                                              ▼              │
│                                                        Draft Response       │
│                                                              │              │
│                                                              ▼              │
│   Customer  ◄──   Message Sent  ◄──  Approve   ◄──    Frontend UI          │
│                                                        (Draft Queue)        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Data Models

### New Model: `AIResponseDraft`

```python
class AIResponseDraft(models.Model):
    """Stores AI-generated draft responses pending human approval"""
    
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('edited', 'Edited & Sent'),
        ('expired', 'Expired'),
    ]
    
    id = models.AutoField(primary_key=True)
    conversation = models.ForeignKey('Conversation', on_delete=models.CASCADE)
    inbound_message = models.ForeignKey('Message', on_delete=models.CASCADE, related_name='ai_drafts')
    
    # Draft content
    draft_content = models.TextField()
    edited_content = models.TextField(null=True, blank=True)  # If user edited before sending
    
    # AI Generation Metadata
    model_name = models.CharField(max_length=100)  # e.g., "saigent:latest"
    generation_time_ms = models.IntegerField()  # LLM generation time
    total_latency_ms = models.IntegerField()  # Total time (retrieval + generation)
    
    # RAG Retrieval Metrics
    rag_query = models.TextField()  # The query used for retrieval
    rag_chunks_retrieved = models.IntegerField()
    rag_top_k = models.IntegerField(default=5)
    
    # Retrieval Quality Metrics (JSON)
    retrieval_metrics = models.JSONField(default=dict)
    # Contains: {
    #   "mrr": float,  # Mean Reciprocal Rank
    #   "ndcg": float,  # Normalized Discounted Cumulative Gain
    #   "relevance_scores": [float],  # Per-chunk relevance
    #   "vector_scores": [float],  # Cosine similarity scores
    #   "bm25_scores": [float],  # BM25 keyword scores
    #   "rrf_scores": [float],  # Reciprocal Rank Fusion scores
    #   "rerank_scores": [float],  # Optional reranking scores
    # }
    
    # RAG Sources Used (JSON array)
    rag_sources = models.JSONField(default=list)
    # Contains: [{
    #   "chunk_id": int,
    #   "kb_id": int,
    #   "kb_title": str,
    #   "content_preview": str,
    #   "score": float,
    #   "source_type": str  # "vector", "bm25", "hybrid"
    # }]
    
    # Intent Classification
    detected_intent = models.CharField(max_length=100, null=True)
    intent_confidence = models.FloatField(null=True)
    
    # Generation Confidence
    response_confidence = models.FloatField(null=True)  # 0-1 confidence in response
    
    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Sent message reference (if approved)
    sent_message = models.ForeignKey('Message', on_delete=models.SET_NULL, null=True, related_name='source_draft')
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True)
    reviewed_by = models.CharField(max_length=255, null=True)  # Session ID who reviewed
    
    # Debug logs (detailed processing info)
    debug_logs = models.JSONField(default=list)
    # Contains: [{
    #   "step": str,
    #   "timestamp": str,
    #   "duration_ms": int,
    #   "details": dict
    # }]
    
    class Meta:
        db_table = 'ai_response_drafts'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['conversation', 'status']),
            models.Index(fields=['status', 'created_at']),
        ]
```

---

## Implementation Phases

### Phase 1: Backend - AI Draft Generation Pipeline

**Goal:** When an inbound message is received, generate an AI draft response with full debugging.

#### 1.1 Create the AIResponseDraft Model
- Add model to `messaging/models.py`
- Create and run migrations

#### 1.2 Update AI Engine with Debug Metrics

**File: `ai_engine/services/rag_debugger.py`** (NEW)
```python
class RAGDebugger:
    """Captures detailed metrics during RAG retrieval"""
    
    def __init__(self):
        self.logs = []
        self.start_time = None
    
    def start(self):
        self.start_time = time.time()
        self.log("rag_start", {"timestamp": datetime.now().isoformat()})
    
    def log(self, step: str, details: dict):
        elapsed = (time.time() - self.start_time) * 1000 if self.start_time else 0
        self.logs.append({
            "step": step,
            "timestamp": datetime.now().isoformat(),
            "duration_ms": round(elapsed),
            "details": details
        })
    
    def calculate_mrr(self, relevance_scores: List[float], threshold: float = 0.5) -> float:
        """Calculate Mean Reciprocal Rank"""
        for i, score in enumerate(relevance_scores):
            if score >= threshold:
                return 1.0 / (i + 1)
        return 0.0
    
    def calculate_ndcg(self, relevance_scores: List[float], k: int = 5) -> float:
        """Calculate Normalized Discounted Cumulative Gain"""
        # DCG
        dcg = sum((2**rel - 1) / np.log2(i + 2) for i, rel in enumerate(relevance_scores[:k]))
        # Ideal DCG (sorted relevance)
        ideal_scores = sorted(relevance_scores, reverse=True)[:k]
        idcg = sum((2**rel - 1) / np.log2(i + 2) for i, rel in enumerate(ideal_scores))
        return dcg / idcg if idcg > 0 else 0.0
    
    def calculate_rrf(self, vector_ranks: List[int], bm25_ranks: List[int], k: int = 60) -> List[float]:
        """Calculate Reciprocal Rank Fusion scores"""
        rrf_scores = {}
        for rank, doc_id in enumerate(vector_ranks):
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0) + 1 / (k + rank + 1)
        for rank, doc_id in enumerate(bm25_ranks):
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0) + 1 / (k + rank + 1)
        return rrf_scores
```

#### 1.3 Update RAG Retriever with Metrics

**File: `knowledge/services/retriever.py`** (UPDATE)
```python
class RAGRetriever:
    def retrieve_with_metrics(self, query: str, session_id: str, top_k: int = 5) -> dict:
        """
        Retrieve relevant chunks with full metrics for debugging.
        
        Returns:
            {
                "chunks": [...],
                "metrics": {
                    "vector_scores": [...],
                    "bm25_scores": [...],
                    "rrf_scores": [...],
                    "mrr": float,
                    "ndcg": float,
                    "retrieval_time_ms": int
                }
            }
        """
        start_time = time.time()
        
        # 1. Vector search
        vector_results = self._vector_search(query, session_id, top_k * 2)
        
        # 2. BM25 search
        bm25_results = self._bm25_search(query, session_id, top_k * 2)
        
        # 3. RRF Fusion
        fused_results = self._rrf_fusion(vector_results, bm25_results, top_k)
        
        # 4. Calculate metrics
        metrics = {
            "vector_scores": [r['score'] for r in vector_results[:top_k]],
            "bm25_scores": [r['score'] for r in bm25_results[:top_k]],
            "rrf_scores": [r['rrf_score'] for r in fused_results],
            "mrr": self._calculate_mrr(fused_results),
            "ndcg": self._calculate_ndcg(fused_results),
            "retrieval_time_ms": int((time.time() - start_time) * 1000)
        }
        
        return {
            "chunks": fused_results,
            "metrics": metrics
        }
```

#### 1.4 Update Response Generator with Draft Creation

**File: `ai_engine/agents/response_generator.py`** (UPDATE)
```python
class ResponseGenerator:
    def generate_draft(self, message: Message, conversation: Conversation) -> AIResponseDraft:
        """
        Generate an AI draft response with full debugging metrics.
        """
        debugger = RAGDebugger()
        debugger.start()
        
        # 1. Extract query from message
        query = message.content
        debugger.log("query_extracted", {"query": query, "message_id": message.id})
        
        # 2. Detect intent
        intent, intent_confidence = self._detect_intent(query)
        debugger.log("intent_detected", {
            "intent": intent,
            "confidence": intent_confidence
        })
        
        # 3. Retrieve context with metrics
        session_id = conversation.account.session_id
        retrieval_result = self.retriever.retrieve_with_metrics(query, session_id)
        debugger.log("rag_retrieval", {
            "chunks_retrieved": len(retrieval_result['chunks']),
            "metrics": retrieval_result['metrics']
        })
        
        # 4. Build prompt with context
        context = self._build_context(retrieval_result['chunks'])
        prompt = self._build_prompt(query, context, conversation)
        debugger.log("prompt_built", {"prompt_length": len(prompt)})
        
        # 5. Generate response with LLM
        gen_start = time.time()
        response, confidence = self._generate_with_ollama(prompt)
        gen_time = int((time.time() - gen_start) * 1000)
        debugger.log("llm_generated", {
            "model": self.model_name,
            "generation_time_ms": gen_time,
            "response_length": len(response),
            "confidence": confidence
        })
        
        # 6. Create draft
        draft = AIResponseDraft.objects.create(
            conversation=conversation,
            inbound_message=message,
            draft_content=response,
            model_name=self.model_name,
            generation_time_ms=gen_time,
            total_latency_ms=int((time.time() - debugger.start_time) * 1000),
            rag_query=query,
            rag_chunks_retrieved=len(retrieval_result['chunks']),
            retrieval_metrics=retrieval_result['metrics'],
            rag_sources=self._format_sources(retrieval_result['chunks']),
            detected_intent=intent,
            intent_confidence=intent_confidence,
            response_confidence=confidence,
            debug_logs=debugger.logs
        )
        
        return draft
```

#### 1.5 Update Webhook Task to Generate Drafts

**File: `messaging/tasks.py`** (UPDATE)
```python
@shared_task
def process_instagram_message(webhook_data):
    """Process incoming Instagram message and generate AI draft"""
    # ... existing message saving logic ...
    
    # After saving inbound message, generate AI draft
    if message.direction == 'inbound':
        generate_ai_draft.delay(message.id, conversation.id)


@shared_task
def generate_ai_draft(message_id: int, conversation_id: int):
    """Generate AI draft response for an inbound message"""
    try:
        message = Message.objects.get(id=message_id)
        conversation = Conversation.objects.get(id=conversation_id)
        
        generator = ResponseGenerator()
        draft = generator.generate_draft(message, conversation)
        
        logger.info(f"✅ Generated AI draft {draft.id} for message {message_id}")
        logger.info(f"   Intent: {draft.detected_intent} ({draft.intent_confidence:.2%})")
        logger.info(f"   RAG chunks: {draft.rag_chunks_retrieved}")
        logger.info(f"   MRR: {draft.retrieval_metrics.get('mrr', 0):.3f}")
        logger.info(f"   Total latency: {draft.total_latency_ms}ms")
        
    except Exception as e:
        logger.error(f"❌ Failed to generate AI draft: {e}", exc_info=True)
```

---

### Phase 2: Backend - Draft Management API

**Goal:** API endpoints to list, approve, reject, and edit drafts.

#### 2.1 Draft Serializer

**File: `messaging/serializers.py`** (UPDATE)
```python
class AIResponseDraftSerializer(serializers.ModelSerializer):
    inbound_message = MessageSerializer(read_only=True)
    conversation_preview = serializers.SerializerMethodField()
    
    class Meta:
        model = AIResponseDraft
        fields = [
            'id', 'conversation_id', 'inbound_message',
            'draft_content', 'edited_content',
            'model_name', 'generation_time_ms', 'total_latency_ms',
            'rag_query', 'rag_chunks_retrieved', 'rag_top_k',
            'retrieval_metrics', 'rag_sources',
            'detected_intent', 'intent_confidence', 'response_confidence',
            'status', 'created_at', 'reviewed_at',
            'conversation_preview', 'debug_logs'
        ]
    
    def get_conversation_preview(self, obj):
        return {
            'participant_name': obj.conversation.participant_name,
            'platform': obj.conversation.account.platform,
        }
```

#### 2.2 Draft API Endpoints

**File: `messaging/views.py`** (UPDATE)
```python
@api_view(['GET'])
def get_pending_drafts(request):
    """Get all pending AI drafts for review"""
    session_id = request.session.get('session_id')
    
    drafts = AIResponseDraft.objects.filter(
        conversation__account__session_id=session_id,
        status='pending'
    ).select_related('conversation', 'inbound_message')
    
    return Response({
        "drafts": AIResponseDraftSerializer(drafts, many=True).data,
        "count": drafts.count()
    })


@api_view(['POST'])
def approve_draft(request, draft_id):
    """Approve and send an AI draft"""
    session_id = request.session.get('session_id')
    edited_content = request.data.get('edited_content')  # Optional edit
    
    draft = get_object_or_404(
        AIResponseDraft,
        id=draft_id,
        conversation__account__session_id=session_id,
        status='pending'
    )
    
    # Use edited content if provided
    content_to_send = edited_content or draft.draft_content
    
    # Send message
    account = draft.conversation.account
    service = InstagramService() if account.platform == 'instagram' else MessengerService()
    
    result = service.send_message(...)
    
    # Create sent message record
    sent_message = Message.objects.create(
        conversation=draft.conversation,
        direction='outbound',
        content=content_to_send,
        is_ai_generated=True,
        ai_intent=draft.detected_intent,
        ai_confidence=draft.response_confidence,
        ai_latency_ms=draft.total_latency_ms,
        rag_sources_used=draft.rag_sources,
    )
    
    # Update draft
    draft.status = 'edited' if edited_content else 'approved'
    draft.edited_content = edited_content
    draft.sent_message = sent_message
    draft.reviewed_at = timezone.now()
    draft.reviewed_by = session_id
    draft.save()
    
    return Response({"status": "sent", "message": MessageSerializer(sent_message).data})


@api_view(['POST'])
def reject_draft(request, draft_id):
    """Reject an AI draft"""
    draft = get_object_or_404(...)
    draft.status = 'rejected'
    draft.reviewed_at = timezone.now()
    draft.save()
    return Response({"status": "rejected"})


@api_view(['GET'])
def get_draft_debug(request, draft_id):
    """Get detailed debug information for a draft"""
    draft = get_object_or_404(...)
    return Response({
        "draft_id": draft.id,
        "debug_logs": draft.debug_logs,
        "retrieval_metrics": draft.retrieval_metrics,
        "rag_sources": draft.rag_sources,
        "model_name": draft.model_name,
        "generation_time_ms": draft.generation_time_ms,
        "total_latency_ms": draft.total_latency_ms,
    })
```

#### 2.3 URL Configuration

```python
urlpatterns = [
    # ... existing ...
    path('drafts/', views.get_pending_drafts, name='get-pending-drafts'),
    path('drafts/<int:draft_id>/approve/', views.approve_draft, name='approve-draft'),
    path('drafts/<int:draft_id>/reject/', views.reject_draft, name='reject-draft'),
    path('drafts/<int:draft_id>/debug/', views.get_draft_debug, name='draft-debug'),
]
```

---

### Phase 3: Frontend - Draft Approval Queue

**Goal:** UI component showing pending drafts with approve/edit/reject actions.

#### 3.1 Types

**File: `types/index.ts`** (UPDATE)
```typescript
interface AIResponseDraft {
  id: number;
  conversation_id: number;
  inbound_message: Message;
  draft_content: string;
  edited_content: string | null;
  model_name: string;
  generation_time_ms: number;
  total_latency_ms: number;
  rag_query: string;
  rag_chunks_retrieved: number;
  retrieval_metrics: {
    mrr: number;
    ndcg: number;
    vector_scores: number[];
    bm25_scores: number[];
    rrf_scores: number[];
    retrieval_time_ms: number;
  };
  rag_sources: Array<{
    chunk_id: number;
    kb_id: number;
    kb_title: string;
    content_preview: string;
    score: number;
  }>;
  detected_intent: string | null;
  intent_confidence: number | null;
  response_confidence: number | null;
  status: 'pending' | 'approved' | 'rejected' | 'edited' | 'expired';
  created_at: string;
  conversation_preview: {
    participant_name: string;
    platform: string;
  };
}
```

#### 3.2 Draft Queue Hook

**File: `hooks/use-drafts.ts`** (NEW)
```typescript
export function useDrafts() {
  const [drafts, setDrafts] = useState<AIResponseDraft[]>([]);
  const [loading, setLoading] = useState(true);
  
  // Fetch pending drafts
  const fetchDrafts = useCallback(async () => {
    const data = await api.getPendingDrafts();
    setDrafts(data.drafts);
  }, []);
  
  // Approve draft
  const approveDraft = async (draftId: number, editedContent?: string) => {
    await api.approveDraft(draftId, editedContent);
    await fetchDrafts();
  };
  
  // Reject draft
  const rejectDraft = async (draftId: number) => {
    await api.rejectDraft(draftId);
    await fetchDrafts();
  };
  
  // Poll for new drafts
  useEffect(() => {
    fetchDrafts();
    const interval = setInterval(fetchDrafts, 3000);
    return () => clearInterval(interval);
  }, []);
  
  return { drafts, loading, approveDraft, rejectDraft, refresh: fetchDrafts };
}
```

#### 3.3 Draft Queue Component

**File: `components/messaging/draft-queue.tsx`** (NEW)
```typescript
export function DraftQueue() {
  const { drafts, approveDraft, rejectDraft } = useDrafts();
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editedContent, setEditedContent] = useState('');
  
  if (drafts.length === 0) return null;
  
  return (
    <div className="draft-queue">
      <div className="header">
        <Bot className="icon" />
        <span>AI Drafts Pending Review</span>
        <Badge>{drafts.length}</Badge>
      </div>
      
      {drafts.map(draft => (
        <DraftCard
          key={draft.id}
          draft={draft}
          onApprove={() => approveDraft(draft.id, editedContent)}
          onReject={() => rejectDraft(draft.id)}
          onEdit={(content) => setEditedContent(content)}
        />
      ))}
    </div>
  );
}
```

#### 3.4 Draft Card Component (with Debug Panel)

```typescript
function DraftCard({ draft, onApprove, onReject }) {
  const [showDebug, setShowDebug] = useState(false);
  
  return (
    <Card>
      {/* Inbound message preview */}
      <div className="inbound">
        <span>{draft.conversation_preview.participant_name}:</span>
        <p>{draft.inbound_message.content}</p>
      </div>
      
      {/* AI Draft */}
      <div className="draft">
        <Badge variant="ai">AI Draft</Badge>
        <Textarea defaultValue={draft.draft_content} />
      </div>
      
      {/* Quick Stats */}
      <div className="stats">
        <span>⏱️ {draft.total_latency_ms}ms</span>
        <span>📚 {draft.rag_chunks_retrieved} sources</span>
        <span>🎯 {(draft.response_confidence * 100).toFixed(0)}% confidence</span>
      </div>
      
      {/* Actions */}
      <div className="actions">
        <Button onClick={onApprove}>✓ Approve & Send</Button>
        <Button variant="outline" onClick={onReject}>✗ Reject</Button>
        <Button variant="ghost" onClick={() => setShowDebug(!showDebug)}>
          🔍 Debug
        </Button>
      </div>
      
      {/* Debug Panel */}
      {showDebug && <DraftDebugPanel draft={draft} />}
    </Card>
  );
}
```

#### 3.5 Debug Panel Component

```typescript
function DraftDebugPanel({ draft }) {
  return (
    <div className="debug-panel">
      <h4>RAG Retrieval Metrics</h4>
      <table>
        <tr><td>MRR</td><td>{draft.retrieval_metrics.mrr.toFixed(3)}</td></tr>
        <tr><td>NDCG</td><td>{draft.retrieval_metrics.ndcg.toFixed(3)}</td></tr>
        <tr><td>Retrieval Time</td><td>{draft.retrieval_metrics.retrieval_time_ms}ms</td></tr>
      </table>
      
      <h4>LLM Generation</h4>
      <table>
        <tr><td>Model</td><td>{draft.model_name}</td></tr>
        <tr><td>Generation Time</td><td>{draft.generation_time_ms}ms</td></tr>
        <tr><td>Total Latency</td><td>{draft.total_latency_ms}ms</td></tr>
      </table>
      
      <h4>Sources Used ({draft.rag_sources.length})</h4>
      {draft.rag_sources.map((source, i) => (
        <div key={i} className="source">
          <span>📄 {source.kb_title}</span>
          <span>Score: {source.score.toFixed(3)}</span>
          <p>{source.content_preview}</p>
        </div>
      ))}
      
      <h4>Intent Detection</h4>
      <p>{draft.detected_intent} ({(draft.intent_confidence * 100).toFixed(0)}%)</p>
      
      <h4>Debug Timeline</h4>
      <pre>{JSON.stringify(draft.debug_logs, null, 2)}</pre>
    </div>
  );
}
```

---

### Phase 4: Integration & Testing

#### 4.1 End-to-End Flow Test

1. Upload a knowledge base (website/document)
2. Connect Instagram/Messenger account
3. Receive a test message
4. Verify AI draft is generated
5. Review draft in UI
6. Approve/edit draft
7. Verify message is sent

#### 4.2 Debug Logging Format

```
🔄 Processing inbound message: "What are your opening hours?"
├─ 📝 Intent detected: inquiry_hours (87% confidence)
├─ 🔍 RAG Retrieval:
│   ├─ Query: "What are your opening hours?"
│   ├─ Chunks retrieved: 5
│   ├─ Vector scores: [0.89, 0.82, 0.78, 0.71, 0.65]
│   ├─ BM25 scores: [0.92, 0.78, 0.65, 0.54, 0.42]
│   ├─ RRF scores: [0.032, 0.028, 0.024, 0.021, 0.018]
│   ├─ MRR: 1.000
│   ├─ NDCG@5: 0.934
│   └─ Retrieval time: 45ms
├─ 🤖 LLM Generation:
│   ├─ Model: saigent:latest
│   ├─ Prompt length: 1,245 chars
│   ├─ Response length: 89 chars
│   ├─ Generation time: 1,234ms
│   └─ Confidence: 92%
├─ ✅ Draft created: ID 42
└─ ⏱️ Total latency: 1,289ms
```

---

## API Endpoints Summary

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/messaging/drafts/` | Get pending AI drafts |
| POST | `/messaging/drafts/{id}/approve/` | Approve and send draft |
| POST | `/messaging/drafts/{id}/reject/` | Reject draft |
| GET | `/messaging/drafts/{id}/debug/` | Get detailed debug info |
| POST | `/messaging/sync/` | Sync conversations from Graph API |

---

## Configuration Options

```python
# settings/base.py

# AI Response Settings
AI_RESPONSE_ENABLED = True
AI_DRAFT_AUTO_EXPIRE_HOURS = 24  # Auto-expire old drafts
AI_DRAFT_MAX_PENDING = 100  # Max pending drafts per session

# RAG Settings
RAG_TOP_K = 5  # Number of chunks to retrieve
RAG_VECTOR_WEIGHT = 0.5  # Weight for vector search
RAG_BM25_WEIGHT = 0.5  # Weight for BM25 search
RAG_MIN_CONFIDENCE = 0.3  # Min confidence to generate response

# LLM Settings
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "saigent:latest"
OLLAMA_TIMEOUT = 60  # seconds
```

---

## Metrics Dashboard (Future Enhancement)

Track and display:
- Average response latency
- RAG retrieval quality over time (MRR, NDCG trends)
- Approval rate (approved vs rejected drafts)
- Edit rate (how often drafts are edited)
- Model performance comparisons

---

## Implementation Order

1. **Phase 1.1**: Create AIResponseDraft model + migrations
2. **Phase 1.2**: Create RAGDebugger service
3. **Phase 1.3**: Update retriever with metrics
4. **Phase 1.4**: Update ResponseGenerator for draft creation
5. **Phase 1.5**: Update webhook tasks to generate drafts
6. **Phase 2**: Draft management API endpoints
7. **Phase 3**: Frontend draft queue UI
8. **Phase 4**: Integration testing

---

## Files to Create/Modify

### New Files
- `messaging/models.py` (add AIResponseDraft)
- `ai_engine/services/rag_debugger.py`
- `messaging/sync.py` (already created)
- `frontend/hooks/use-drafts.ts`
- `frontend/components/messaging/draft-queue.tsx`
- `frontend/components/messaging/draft-card.tsx`
- `frontend/components/messaging/draft-debug-panel.tsx`

### Files to Modify
- `knowledge/services/retriever.py` (add metrics)
- `ai_engine/agents/response_generator.py` (draft generation)
- `messaging/tasks.py` (trigger draft generation)
- `messaging/views.py` (draft API endpoints)
- `messaging/urls.py` (new routes)
- `messaging/serializers.py` (draft serializer)
- `frontend/lib/api.ts` (draft API calls)
- `frontend/types/index.ts` (draft types)

---

## Ready to Implement?

Reply with the phase number you want to start with, and I'll implement it step by step!

