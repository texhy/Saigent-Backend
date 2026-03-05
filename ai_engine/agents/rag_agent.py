"""
RAG Agent - Orchestrates retrieval and response generation
"""
from openai import OpenAI
from knowledge.services.retriever import RAGRetriever
from ..prompts.system_prompts import UNIFIED_PROMPT
from .router import QueryRouter
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class RAGAgent:
    """
    RAG Agent that combines routing, retrieval, and generation
    
    This is the main orchestrator for AI responses
    Uses Qwen LLM via DashScope API
    """
    
    def __init__(self):
        self.router = QueryRouter()
        self.model_name = getattr(settings, 'QWEN_MODEL', 'qwen-plus')
        self.client = OpenAI(
            api_key=getattr(settings, 'DASHSCOPE_API_KEY', ''),
            base_url=getattr(settings, 'DASHSCOPE_BASE_URL', 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1'),
        )
    
    def process(self, message_text, conversation_history, session_id, platform="Instagram"):
        """
        Main processing pipeline
        
        Returns:
            dict with response and metadata
        """
        logger.info(f"🎬 RAG Agent processing message: '{message_text[:50]}...'")
        
        # Step 1: Detect intent
        from .response_generator import ResponseGenerator
        generator = ResponseGenerator()
        intent = generator._detect_intent(message_text)
        
        # Step 2: Route query
        routing = self.router.route(message_text, intent)
        
        logger.info(f"📍 Routing: {routing['strategy']} - {routing['reason']}")
        
        # Step 3: Handle simple responses
        if not routing['should_use_rag']:
            simple_response = self.router.get_simple_response(message_text, intent)
            if simple_response:
                return {
                    'text': simple_response,
                    'intent': intent,
                    'confidence': 0.99,
                    'latency_ms': 50,
                    'sources': [],
                    'used_rag': False
                }
        
        # Step 4: Use full RAG pipeline
        retriever = RAGRetriever(session_id)
        rag_results = retriever.retrieve_hybrid(message_text, top_k=routing['top_k'])
        
        # Step 5: Generate response
        if rag_results:
            rag_context = retriever.format_context(rag_results)
        else:
            rag_context = "No relevant information found in knowledge base."
        
        conv_context = self._build_conversation_context(conversation_history)
        
        prompt = UNIFIED_PROMPT.format(
            context=rag_context,
            conversation_history=conv_context if conv_context else "No previous conversation history.",
            query=message_text
        )
        
        # Debug logging - show complete prompt
        logger.debug("=" * 80)
        logger.debug("📝 COMPLETE PROMPT BEING SENT TO LLM (RAG Agent):")
        logger.debug("=" * 80)
        logger.debug(prompt)
        logger.debug("=" * 80)
        logger.debug(f"Prompt length: {len(prompt)} characters")
        
        completion = self.client.chat.completions.create(
            model=self.model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
        )
        response_text = completion.choices[0].message.content.strip()
        
        return {
            'text': response_text,
            'intent': intent,
            'confidence': generator._estimate_confidence(message_text, response_text, rag_results),
            'latency_ms': 0,  # Calculated by caller
            'sources': [
                {
                    'title': r['source_title'],
                    'url': r.get('source_url', ''),
                    'similarity': r.get('similarity', 0.0)
                }
                for r in rag_results[:3]
            ],
            'used_rag': len(rag_results) > 0
        }
    
    def _build_conversation_context(self, messages):
        """Build conversation history"""
        if not messages or len(messages) == 0:
            return "No previous conversation."
        
        context = []
        for msg in list(messages)[:10][::-1]:
            role = "Customer" if msg.direction == "inbound" else "Assistant"
            context.append(f"{role}: {msg.content}")
        
        return "\n".join(context)

