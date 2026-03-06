from rest_framework import serializers
from .models import Conversation, Message, WebhookEvent, AIResponseDraft
from connectors.serializers import ConnectedAccountSerializer


class ConversationSerializer(serializers.ModelSerializer):
    """Serializer for Conversation model"""
    
    account = ConnectedAccountSerializer(read_only=True)
    message_count = serializers.SerializerMethodField()
    platform = serializers.CharField(source='account.platform', read_only=True)
    page_name = serializers.CharField(source='account.page_name', read_only=True)
    last_message_preview = serializers.SerializerMethodField()
    
    class Meta:
        model = Conversation
        fields = [
            'id',
            'platform_conv_id',
            'participant_id',
            'participant_name',
            'participant_username',
            'last_message_at',
            'unread_count',
            'status',
            'account',
            'message_count',
            'platform',
            'page_name',
            'last_message_preview',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_message_count(self, obj):
        """Get total message count for conversation"""
        return obj.messages.count()
    
    def get_last_message_preview(self, obj):
        """Get preview of last message for conversation list"""
        last_msg = obj.messages.first()
        if last_msg:
            if last_msg.has_attachment and not last_msg.content:
                return f"[{last_msg.attachment_type or 'attachment'}]"
            content = last_msg.content[:100]
            return content + '...' if len(last_msg.content) > 100 else content
        return None


class MessageSerializer(serializers.ModelSerializer):
    """Serializer for Message model.
    
    attachment_url is returned as an absolute URL so the frontend can display
    images (e.g. https://your-api/media/attachments/2026/03/05/xxx.jpg).
    """

    message_type = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            'id',
            'platform_msg_id',
            'direction',
            'content',
            'sender_id',
            'sender_name',
            'attachment_type',
            'attachment_url',
            'attachments',
            'has_attachment',
            'is_ai_generated',
            'ai_intent',
            'ai_confidence',
            'ai_latency_ms',
            'rag_sources_used',
            'created_at',
            'message_type',
        ]
        read_only_fields = ['id', 'created_at']

    def to_representation(self, instance):
        data = super().to_representation(instance)
        url = data.get('attachment_url')
        if url and not url.startswith('http'):
            request = self.context.get('request')
            if request:
                data['attachment_url'] = request.build_absolute_uri(url)
        return data

    def get_message_type(self, obj):
        """Return message type for frontend styling.
        
        Returns:
            - 'customer': Inbound message from social media user
            - 'ai': Outbound AI-generated response
            - 'human': Outbound message sent manually from dashboard
        """
        if obj.direction == 'inbound':
            return 'customer'
        elif obj.is_ai_generated:
            return 'ai'
        else:
            return 'human'


class WebhookEventSerializer(serializers.ModelSerializer):
    """Serializer for WebhookEvent model"""
    
    class Meta:
        model = WebhookEvent
        fields = [
            'id',
            'platform',
            'event_type',
            'raw_payload',
            'processed',
            'processed_at',
            'error_message',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class AIResponseDraftSerializer(serializers.ModelSerializer):
    """
    Serializer for AI Response Drafts
    
    Includes full debugging information for RAG/LLM performance analysis.
    """
    
    # Nested serializers
    inbound_message = MessageSerializer(read_only=True)
    
    # Computed fields
    conversation_preview = serializers.SerializerMethodField()
    mrr = serializers.SerializerMethodField()
    ndcg = serializers.SerializerMethodField()
    retrieval_time = serializers.SerializerMethodField()
    
    class Meta:
        model = AIResponseDraft
        fields = [
            # IDs
            'id',
            'conversation_id',
            
            # Message reference
            'inbound_message',
            
            # Draft content
            'draft_content',
            'edited_content',
            
            # AI Generation Metadata
            'model_name',
            'generation_time_ms',
            'total_latency_ms',
            
            # RAG Retrieval Info
            'rag_query',
            'rag_chunks_retrieved',
            'rag_top_k',
            'retrieval_metrics',
            'rag_sources',
            
            # Computed metrics (shortcuts)
            'mrr',
            'ndcg',
            'retrieval_time',
            
            # Intent & Confidence
            'detected_intent',
            'intent_confidence',
            'response_confidence',
            
            # Status
            'status',
            
            # Timestamps
            'created_at',
            'reviewed_at',
            'reviewed_by',
            
            # Preview info
            'conversation_preview',
            
            # Debug logs (optional - can be large)
            'debug_logs',
        ]
        read_only_fields = ['id', 'created_at']
    
    def get_conversation_preview(self, obj):
        """Get preview info for the conversation"""
        return {
            'id': obj.conversation.id,
            'participant_name': obj.conversation.participant_name,
            'participant_username': obj.conversation.participant_username,
            'platform': obj.conversation.account.platform,
            'page_name': obj.conversation.account.page_name,
        }
    
    def get_mrr(self, obj):
        """Get MRR from retrieval metrics"""
        return obj.retrieval_metrics.get('mrr', 0.0) if obj.retrieval_metrics else 0.0
    
    def get_ndcg(self, obj):
        """Get NDCG from retrieval metrics"""
        return obj.retrieval_metrics.get('ndcg', 0.0) if obj.retrieval_metrics else 0.0
    
    def get_retrieval_time(self, obj):
        """Get retrieval time from metrics"""
        return obj.retrieval_metrics.get('retrieval_time_ms', 0) if obj.retrieval_metrics else 0


class AIResponseDraftListSerializer(serializers.ModelSerializer):
    """
    Lightweight serializer for listing drafts (without full debug logs)
    
    Used for the draft queue to avoid sending large debug payloads.
    """
    
    inbound_message_preview = serializers.SerializerMethodField()
    conversation_preview = serializers.SerializerMethodField()
    mrr = serializers.SerializerMethodField()
    ndcg = serializers.SerializerMethodField()
    
    class Meta:
        model = AIResponseDraft
        fields = [
            'id',
            'conversation_id',
            'inbound_message_preview',
            'draft_content',
            'model_name',
            'generation_time_ms',
            'total_latency_ms',
            'rag_chunks_retrieved',
            'mrr',
            'ndcg',
            'detected_intent',
            'intent_confidence',
            'response_confidence',
            'status',
            'created_at',
            'conversation_preview',
        ]
        read_only_fields = ['id', 'created_at']
    
    def get_inbound_message_preview(self, obj):
        """Get preview of the inbound message (includes attachment so admin can see images)."""
        msg = obj.inbound_message
        content = msg.content[:200] + '...' if len(msg.content) > 200 else msg.content
        attachment_url = msg.attachment_url
        if attachment_url and not attachment_url.startswith('http'):
            request = self.context.get('request')
            if request:
                attachment_url = request.build_absolute_uri(attachment_url)
        return {
            'id': msg.id,
            'content': content,
            'sender_name': msg.sender_name,
            'created_at': msg.created_at.isoformat(),
            'has_attachment': msg.has_attachment,
            'attachment_type': msg.attachment_type,
            'attachment_url': attachment_url,
        }
    
    def get_conversation_preview(self, obj):
        """Get preview info for the conversation"""
        return {
            'id': obj.conversation.id,
            'participant_name': obj.conversation.participant_name,
            'platform': obj.conversation.account.platform,
            'page_name': obj.conversation.account.page_name,
        }
    
    def get_mrr(self, obj):
        """Get MRR from retrieval metrics"""
        return obj.retrieval_metrics.get('mrr', 0.0) if obj.retrieval_metrics else 0.0
    
    def get_ndcg(self, obj):
        """Get NDCG from retrieval metrics"""
        return obj.retrieval_metrics.get('ndcg', 0.0) if obj.retrieval_metrics else 0.0

