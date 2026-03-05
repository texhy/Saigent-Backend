"""
Query router for deciding retrieval strategy
"""
import logging

logger = logging.getLogger(__name__)


class QueryRouter:
    """
    Routes queries to appropriate retrieval strategy
    
    Determines:
    - Should we use RAG?
    - What type of retrieval?
    - How many chunks to retrieve?
    """
    
    def __init__(self):
        self.greeting_keywords = ['hello', 'hi', 'hey', 'good morning', 'good afternoon', 'good evening']
        self.thank_you_keywords = ['thank', 'thanks', 'appreciate']
    
    def route(self, message_text, intent):
        """
        Route query to appropriate strategy
        
        Returns:
            dict with strategy, top_k, should_use_rag
        """
        message_lower = message_text.lower()
        
        # Simple greetings - no RAG needed
        if intent == 'greeting' or any(kw in message_lower for kw in self.greeting_keywords):
            logger.info("🔀 Route: Simple greeting, no RAG needed")
            return {
                'strategy': 'simple_response',
                'top_k': 0,
                'should_use_rag': False,
                'reason': 'Simple greeting'
            }
        
        # Thank you messages - no RAG needed
        if intent == 'thank_you' or any(kw in message_lower for kw in self.thank_you_keywords):
            logger.info("🔀 Route: Thank you message, no RAG needed")
            return {
                'strategy': 'simple_response',
                'top_k': 0,
                'should_use_rag': False,
                'reason': 'Thank you message'
            }
        
        # Pricing queries - need specific info
        if intent == 'pricing_inquiry':
            logger.info("🔀 Route: Pricing inquiry, use RAG with high precision")
            return {
                'strategy': 'rag_retrieval',
                'top_k': 3,
                'should_use_rag': True,
                'reason': 'Pricing requires specific information'
            }
        
        # Product inquiries - need detailed info
        if intent == 'product_inquiry':
            logger.info("🔀 Route: Product inquiry, use RAG with broad search")
            return {
                'strategy': 'rag_retrieval',
                'top_k': 5,
                'should_use_rag': True,
                'reason': 'Product question needs knowledge base'
            }
        
        # Support requests - might need troubleshooting info
        if intent == 'support_request':
            logger.info("🔀 Route: Support request, use RAG")
            return {
                'strategy': 'rag_retrieval',
                'top_k': 5,
                'should_use_rag': True,
                'reason': 'Support might need documentation'
            }
        
        # Default: Use RAG with moderate settings
        logger.info("🔀 Route: General inquiry, use RAG with default settings")
        return {
            'strategy': 'rag_retrieval',
            'top_k': 5,
            'should_use_rag': True,
            'reason': 'General query'
        }
    
    def get_simple_response(self, message_text, intent):
        """Get simple response without RAG"""
        message_lower = message_text.lower()
        
        # Greetings
        if intent == 'greeting' or any(kw in message_lower for kw in self.greeting_keywords):
            return "Hello! 👋 How can I help you today?"
        
        # Thank you
        if intent == 'thank_you' or any(kw in message_lower for kw in self.thank_you_keywords):
            return "You're welcome! Is there anything else I can help you with?"
        
        # Default
        return None

