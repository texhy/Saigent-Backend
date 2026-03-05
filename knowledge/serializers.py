from rest_framework import serializers
from .models import KnowledgeBase, KnowledgeChunk


class KnowledgeBaseSerializer(serializers.ModelSerializer):
    """Serializer for KnowledgeBase model"""
    
    chunk_count = serializers.SerializerMethodField()
    
    class Meta:
        model = KnowledgeBase
        fields = [
            'id',
            'source_type',
            'source_url',
            'source_title',
            'status',
            'total_chunks',
            'chunk_count',
            'error_message',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at', 'total_chunks']
    
    def get_chunk_count(self, obj):
        """Get actual chunk count from database"""
        return obj.chunks.count()


class KnowledgeChunkSerializer(serializers.ModelSerializer):
    """Serializer for KnowledgeChunk model"""
    
    knowledge_base_title = serializers.CharField(source='knowledge_base.source_title', read_only=True)
    
    class Meta:
        model = KnowledgeChunk
        fields = [
            'id',
            'chunk_index',
            'content',
            'metadata',
            'knowledge_base_title',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']
    
    def to_representation(self, instance):
        """Customize output - don't include embedding vector"""
        data = super().to_representation(instance)
        # Embeddings are not included in serialization (too large)
        return data

