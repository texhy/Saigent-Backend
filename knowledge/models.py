from django.db import models
from pgvector.django import VectorField


class KnowledgeBase(models.Model):
    """Model for storing knowledge base sources"""
    
    SOURCE_TYPES = [
        ('website', 'Website'),
        ('document', 'Document'),
    ]
    STATUS_CHOICES = [
        ('processing', 'Processing'),
        ('ready', 'Ready'),
        ('failed', 'Failed'),
    ]
    
    id = models.AutoField(primary_key=True)
    session_id = models.CharField(max_length=255, db_index=True)
    source_type = models.CharField(max_length=20, choices=SOURCE_TYPES)
    source_url = models.URLField(null=True, blank=True, max_length=500)
    source_title = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='processing')
    total_chunks = models.IntegerField(default=0)
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'knowledge_base'
        indexes = [
            models.Index(fields=['session_id', 'status']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.source_title} ({self.status})"


class KnowledgeChunk(models.Model):
    """Model for storing individual chunks of knowledge with embeddings"""
    
    id = models.AutoField(primary_key=True)
    knowledge_base = models.ForeignKey(KnowledgeBase, on_delete=models.CASCADE, related_name='chunks')
    chunk_index = models.IntegerField()
    content = models.TextField()
    embedding = VectorField(dimensions=384)  # sentence-transformers all-MiniLM-L6-v2 dimension
    content_tsv = models.TextField(null=True, blank=True)  # For BM25 full-text search
    metadata = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'knowledge_chunks'
        indexes = [
            models.Index(fields=['knowledge_base', 'chunk_index']),
        ]
        unique_together = [['knowledge_base', 'chunk_index']]
        ordering = ['knowledge_base', 'chunk_index']
    
    def __str__(self):
        return f"Chunk {self.chunk_index} of {self.knowledge_base.source_title}"
