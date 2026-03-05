from django.db import models


class Conversation(models.Model):
    """Model for storing conversations from social media platforms"""
    
    id = models.AutoField(primary_key=True)
    account = models.ForeignKey('connectors.ConnectedAccount', on_delete=models.CASCADE, related_name='conversations')
    platform_conv_id = models.CharField(max_length=255, unique=True)
    participant_id = models.CharField(max_length=255)
    participant_name = models.CharField(max_length=255)
    participant_username = models.CharField(max_length=255, null=True, blank=True)
    last_message_at = models.DateTimeField()
    unread_count = models.IntegerField(default=0)
    status = models.CharField(max_length=20, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'conversations'
        indexes = [
            models.Index(fields=['account', '-last_message_at']),
            models.Index(fields=['platform_conv_id']),
        ]
        ordering = ['-last_message_at']
    
    def __str__(self):
        return f"Conversation with {self.participant_name} on {self.account.platform}"


class Message(models.Model):
    """Model for storing individual messages in conversations"""
    
    DIRECTION_CHOICES = [
        ('inbound', 'Inbound'),
        ('outbound', 'Outbound'),
    ]
    
    ATTACHMENT_TYPE_CHOICES = [
        ('image', 'Image'),
        ('video', 'Video'),
        ('audio', 'Audio'),
        ('file', 'File'),
        ('reel', 'Reel'),
        ('ig_reel', 'Instagram Reel'),
        ('sticker', 'Sticker'),
        ('fallback', 'Fallback'),
    ]
    
    id = models.AutoField(primary_key=True)
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    platform_msg_id = models.CharField(max_length=255, unique=True)
    direction = models.CharField(max_length=10, choices=DIRECTION_CHOICES)
    content = models.TextField(blank=True, default='')
    sender_id = models.CharField(max_length=255)
    sender_name = models.CharField(max_length=255)
    
    # Attachment fields for images, videos, audio, files sent by users
    attachment_type = models.CharField(
        max_length=20,
        choices=ATTACHMENT_TYPE_CHOICES,
        null=True,
        blank=True,
    )
    attachment_url = models.URLField(max_length=2048, null=True, blank=True)
    attachments = models.JSONField(
        null=True,
        blank=True,
        help_text="Full attachment array from webhook (supports multiple attachments)"
    )
    has_attachment = models.BooleanField(default=False)
    
    is_ai_generated = models.BooleanField(default=False)
    ai_intent = models.CharField(max_length=100, null=True, blank=True)
    ai_confidence = models.FloatField(null=True, blank=True)
    ai_latency_ms = models.IntegerField(null=True, blank=True)
    rag_sources_used = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    raw_data = models.JSONField(null=True, blank=True)
    
    class Meta:
        db_table = 'messages'
        indexes = [
            models.Index(fields=['conversation', '-created_at']),
            models.Index(fields=['platform_msg_id']),
            models.Index(fields=['is_ai_generated']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Message from {self.sender_name} at {self.created_at}"


class WebhookEvent(models.Model):
    """Model for storing webhook events for debugging and processing"""
    
    id = models.AutoField(primary_key=True)
    platform = models.CharField(max_length=20)
    event_type = models.CharField(max_length=100)
    raw_payload = models.JSONField()
    processed = models.BooleanField(default=False)
    processed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'webhook_events'
        indexes = [
            models.Index(fields=['processed', 'created_at']),
            models.Index(fields=['platform', 'event_type']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.platform} - {self.event_type} ({'Processed' if self.processed else 'Pending'})"


class AIResponseDraft(models.Model):
    """
    Stores AI-generated draft responses pending human approval.
    
    This model captures the complete AI generation pipeline with full debugging:
    - RAG retrieval metrics (MRR, NDCG, scores)
    - LLM generation metrics (time, confidence)
    - Sources used for generation
    - Step-by-step debug logs
    """
    
    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('edited', 'Edited & Sent'),
        ('expired', 'Expired'),
        ('auto_sent', 'Auto Sent'),  # For high-confidence auto-send
    ]
    
    id = models.AutoField(primary_key=True)
    conversation = models.ForeignKey(
        'Conversation', 
        on_delete=models.CASCADE,
        related_name='ai_drafts'
    )
    inbound_message = models.ForeignKey(
        'Message', 
        on_delete=models.CASCADE, 
        related_name='ai_drafts'
    )
    
    # Draft content
    draft_content = models.TextField(help_text="AI-generated draft response")
    edited_content = models.TextField(
        null=True, 
        blank=True, 
        help_text="User-edited version before sending"
    )
    
    # AI Generation Metadata
    model_name = models.CharField(max_length=100, help_text="LLM model used (e.g., saigent:latest)")
    generation_time_ms = models.IntegerField(help_text="LLM generation time in milliseconds")
    total_latency_ms = models.IntegerField(help_text="Total pipeline time (retrieval + generation)")
    
    # RAG Retrieval Info
    rag_query = models.TextField(help_text="Query used for RAG retrieval")
    rag_chunks_retrieved = models.IntegerField(default=0, help_text="Number of chunks retrieved")
    rag_top_k = models.IntegerField(default=5, help_text="Top-k parameter used")
    
    # Retrieval Quality Metrics (JSON)
    # Contains: mrr, ndcg, vector_scores, bm25_scores, rrf_scores, retrieval_time_ms
    retrieval_metrics = models.JSONField(
        default=dict,
        help_text="Detailed RAG retrieval metrics (MRR, NDCG, scores)"
    )
    
    # RAG Sources Used (JSON array)
    # Contains: chunk_id, kb_id, kb_title, content_preview, score, source_type
    rag_sources = models.JSONField(
        default=list,
        help_text="Sources used for generating the response"
    )
    
    # Intent Classification
    detected_intent = models.CharField(
        max_length=100, 
        null=True, 
        blank=True,
        help_text="Classified intent of the inbound message"
    )
    intent_confidence = models.FloatField(
        null=True, 
        blank=True,
        help_text="Confidence score for intent classification (0-1)"
    )
    
    # Generation Confidence
    response_confidence = models.FloatField(
        null=True, 
        blank=True,
        help_text="Overall confidence in the AI response (0-1)"
    )
    
    # Status
    status = models.CharField(
        max_length=20, 
        choices=STATUS_CHOICES, 
        default='pending',
        db_index=True
    )
    
    # Sent message reference (if approved)
    sent_message = models.ForeignKey(
        'Message', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='source_draft'
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.CharField(
        max_length=255, 
        null=True, 
        blank=True,
        help_text="Session ID of the reviewer"
    )
    
    # Debug logs (detailed step-by-step processing info)
    # Contains: [{step, timestamp, duration_ms, details}, ...]
    debug_logs = models.JSONField(
        default=list,
        help_text="Step-by-step debug timeline of the generation process"
    )
    
    class Meta:
        db_table = 'ai_response_drafts'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['conversation', 'status']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['inbound_message']),
        ]
    
    def __str__(self):
        return f"Draft {self.id} for message {self.inbound_message_id} ({self.status})"
    
    @property
    def mrr(self):
        """Get MRR from retrieval metrics"""
        return self.retrieval_metrics.get('mrr', 0.0)
    
    @property
    def ndcg(self):
        """Get NDCG from retrieval metrics"""
        return self.retrieval_metrics.get('ndcg', 0.0)
    
    @property
    def retrieval_time(self):
        """Get retrieval time in ms"""
        return self.retrieval_metrics.get('retrieval_time_ms', 0)
    
    def get_debug_summary(self):
        """Get a human-readable summary of the debug logs"""
        if not self.debug_logs:
            return "No debug logs available"
        
        summary = []
        for log in self.debug_logs:
            step = log.get('step', 'unknown')
            duration = log.get('duration_ms', 0)
            summary.append(f"- {step}: {duration}ms")
        
        return "\n".join(summary)
