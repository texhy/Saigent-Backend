from openai import OpenAI
from knowledge.services.retriever import RAGRetriever
from ..prompts.system_prompts import (
    UNIFIED_PROMPT,
    INTENT_DETECTION_PROMPT,
    CONFIDENCE_PROMPT,
    IMAGE_ANALYSIS_PROMPT,
    IMAGE_TEXT_ANALYSIS_PROMPT,
)
from ..services.rag_debugger import RAGDebugger
from django.conf import settings
import time
import logging

logger = logging.getLogger(__name__)


class ResponseGenerator:
    """
    AI Response Generator using RAG and Qwen LLM (via DashScope API)
    
    This class orchestrates the complete AI response generation:
    1. Retrieves relevant context from RAG
    2. Builds conversation context
    3. Detects intent
    4. Generates response
    5. Estimates confidence
    6. Creates draft for approval
    
    Supports text-only, image-only, and image+text messages:
    - Text only: RAG retrieval with text query -> Qwen-plus generates response
    - Image only: Vision model generates RAG queries from image -> RAG retrieval -> Qwen-plus generates response
    - Image + text: Text RAG + Vision RAG queries combined -> Qwen-plus generates response
    
    Uses Qwen model via DashScope OpenAI-compatible API
    """
    
    def __init__(self, model=None, temperature=0.7):
        """
        Initialize the response generator
        
        Args:
            model: Qwen model to use (defaults to settings.QWEN_MODEL)
            temperature: Response creativity (0.0-1.0)
        """
        self.model_name = model or getattr(settings, 'QWEN_MODEL', 'qwen-plus')
        self.vision_model_name = getattr(settings, 'QWEN_VL_MODEL', 'qwen-vl-max')
        self.temperature = temperature
        
        self.client = OpenAI(
            api_key=getattr(settings, 'DASHSCOPE_API_KEY', ''),
            base_url=getattr(settings, 'DASHSCOPE_BASE_URL', 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1'),
        )
        
        logger.info(f"🤖 Initialized ResponseGenerator with text={self.model_name}, vision={self.vision_model_name}")
    
    def generate(self, message_text, conversation_history, session_id, platform="Instagram"):
        """
        Generate AI response using RAG
        
        Args:
            message_text: The customer's message
            conversation_history: QuerySet of previous messages
            session_id: User's session ID for RAG retrieval
            platform: Platform name (Instagram/Messenger)
        
        Returns:
            dict with text, intent, confidence, latency_ms, sources
        """
        start_time = time.time()
        
        logger.info(f"🤖 Generating AI response for: '{message_text[:50]}...'")
        
        try:
            # Step 1: Detect intent first (helps with response strategy)
            intent = self._detect_intent(message_text)
            logger.info(f"🎯 Detected intent: {intent}")
            
            # Step 2: Retrieve relevant knowledge from RAG
            retriever = RAGRetriever(session_id)
            rag_results = retriever.retrieve_hybrid(message_text, top_k=5)
            
            logger.info(f"📚 Retrieved {len(rag_results)} chunks from knowledge base")
            
            # Step 3: Build conversation context
            conv_context = self._build_conversation_context(conversation_history)
            
            # Step 4: Generate response
            if rag_results and len(rag_results) > 0:
                # Use RAG context
                rag_context = self._format_rag_context(rag_results)
                response_text = self._generate_with_context(
                    message_text, 
                    rag_context, 
                    conv_context,
                    platform
                )
            else:
                # No relevant context - use fallback
                logger.warning("⚠️ No relevant context found, using fallback response")
                response_text = self._generate_without_context(message_text, conv_context)
            
            # Step 5: Estimate confidence
            confidence = self._estimate_confidence(
                message_text, 
                response_text, 
                rag_results
            )
            
            latency_ms = int((time.time() - start_time) * 1000)
            
            logger.info(f"✅ Generated response in {latency_ms}ms (confidence: {confidence:.2f})")
            
            return {
                'text': response_text,
                'intent': intent,
                'confidence': confidence,
                'latency_ms': latency_ms,
                'sources': [
                    {
                        'title': r['source_title'],
                        'url': r.get('source_url', ''),
                        'similarity': r.get('similarity', 0.0)
                    }
                    for r in rag_results[:3]
                ]
            }
            
        except Exception as e:
            logger.error(f"❌ Error generating response: {e}", exc_info=True)
            # Return fallback response
            return {
                'text': "I apologize, but I'm having trouble processing your message right now. Let me connect you with a human agent who can help.",
                'intent': 'error',
                'confidence': 0.0,
                'latency_ms': int((time.time() - start_time) * 1000),
                'sources': []
            }
    
    def _detect_intent(self, text):
        """Detect the intent of the customer message"""
        try:
            # Simple keyword-based detection (fast)
            text_lower = text.lower()
            
            # Greeting
            if any(word in text_lower for word in ['hello', 'hi', 'hey', 'good morning', 'good afternoon']):
                return 'greeting'
            
            # Thank you
            if any(word in text_lower for word in ['thank', 'thanks', 'appreciate']):
                return 'thank_you'
            
            # Pricing
            if any(word in text_lower for word in ['price', 'cost', 'how much', 'pricing', 'plan', 'fee']):
                return 'pricing_inquiry'
            
            # Support
            if any(word in text_lower for word in ['help', 'support', 'issue', 'problem', 'error', 'not working', 'broken']):
                return 'support_request'
            
            # Purchase
            if any(word in text_lower for word in ['buy', 'purchase', 'order', 'checkout', 'payment']):
                return 'purchase_intent'
            
            # Complaint
            if any(word in text_lower for word in ['complaint', 'disappointed', 'unsatisfied', 'angry', 'frustrated']):
                return 'complaint'
            
            # Product inquiry
            if any(word in text_lower for word in ['what is', 'how does', 'can you', 'do you have', 'tell me about']):
                return 'product_inquiry'
            
            return 'general_inquiry'
            
        except Exception as e:
            logger.error(f"Error detecting intent: {e}")
            return 'general_inquiry'
    
    def _build_conversation_context(self, messages):
        """Build conversation history context
        
        Args:
            messages: List of Message objects in chronological order (oldest first)
        """
        if not messages or len(messages) == 0:
            return "No previous conversation history."
        
        context = []
        # Messages should already be in chronological order (oldest first)
        for msg in messages:
            role = "Customer" if msg.direction == "inbound" else "Assistant"
            context.append(f"{role}: {msg.content}")
        
        return "\n".join(context)
    
    def _format_rag_context(self, rag_results):
        """Format RAG results as context for LLM"""
        if not rag_results:
            return "No relevant information found in knowledge base."
        
        context_parts = []
        for i, result in enumerate(rag_results, 1):
            source = result.get('source_title', 'Unknown Source')
            content = result['content']
            
            context_parts.append(
                f"[Source {i}: {source}]\n{content}"
            )
        
        return "\n\n---\n\n".join(context_parts)
    
    def _generate_with_context(self, query, rag_context, conv_context, platform):
        """Generate response with RAG context"""
        try:
            # Use unified prompt
            full_prompt = UNIFIED_PROMPT.format(
                context=rag_context if rag_context else "No relevant information found in knowledge base.",
                conversation_history=conv_context if conv_context else "No previous conversation history.",
                query=query
            )
            
            # Debug logging - show complete prompt
            logger.debug("=" * 80)
            logger.debug("📝 COMPLETE PROMPT BEING SENT TO LLM:")
            logger.debug("=" * 80)
            logger.debug(full_prompt)
            logger.debug("=" * 80)
            logger.debug(f"Prompt length: {len(full_prompt)} characters")
            
            # Invoke Qwen via DashScope API
            completion = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": full_prompt}],
                temperature=self.temperature,
            )
            response = completion.choices[0].message.content
            
            return response.strip()
            
        except Exception as e:
            logger.error(f"Error generating response with context: {e}", exc_info=True)
            raise
    
    def _generate_without_context(self, query, conv_context=None):
        """Generate response when no context is available"""
        try:
            prompt = UNIFIED_PROMPT.format(
                context="No relevant information found in knowledge base.",
                conversation_history=conv_context if conv_context else "No previous conversation history.",
                query=query
            )
            
            # Debug logging - show complete prompt
            logger.debug("=" * 80)
            logger.debug("📝 COMPLETE PROMPT BEING SENT TO LLM (NO CONTEXT):")
            logger.debug("=" * 80)
            logger.debug(prompt)
            logger.debug("=" * 80)
            logger.debug(f"Prompt length: {len(prompt)} characters")
            
            # Invoke Qwen via DashScope API
            completion = self.client.chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=self.temperature,
            )
            response = completion.choices[0].message.content
            
            return response.strip()
            
        except Exception as e:
            logger.error(f"Error generating response without context: {e}", exc_info=True)
            return "I don't have information about that right now. Would you like me to connect you with a human agent?"
    
    def _estimate_confidence(self, query, response, rag_results):
        """
        Estimate confidence in the response
        
        Uses multiple signals:
        - RAG similarity scores
        - Number of sources
        - Response length
        """
        try:
            # No context = low confidence
            if not rag_results or len(rag_results) == 0:
                return 0.3
            
            # Average similarity score
            avg_similarity = sum(r.get('similarity', 0) for r in rag_results) / len(rag_results)
            
            # Boost if top result is very similar
            top_similarity = rag_results[0].get('similarity', 0) if rag_results else 0
            
            # Start with average similarity
            confidence = avg_similarity
            
            # Boost if top result is strong
            if top_similarity > 0.85:
                confidence = min(confidence + 0.1, 1.0)
            
            # Boost if multiple sources agree (more results)
            if len(rag_results) >= 3:
                confidence = min(confidence + 0.05, 1.0)
            
            # Reduce if response is very short (might be uncertain)
            if len(response.split()) < 10:
                confidence *= 0.9
            
            # Clamp between 0.3 and 0.95
            confidence = max(0.3, min(0.95, confidence))
            
            return round(confidence, 2)
            
        except Exception as e:
            logger.error(f"Error estimating confidence: {e}")
            return 0.5
    
    def should_respond(self, message_text, intent):
        """
        Decide if AI should respond automatically
        
        Some intents might require human intervention
        """
        # Always respond for now (MVP)
        # Future: Add business logic for escalation
        
        # Complaints might need human touch
        if intent == 'complaint':
            return True  # For MVP, still respond but flag for review
        
        # Very short messages might be unclear
        if len(message_text.split()) < 2:
            return True  # Respond with clarification
        
        return True
    
    # ============ Image Analysis ============
    
    def _get_image_url_for_vision(self, message):
        """
        Get a URL the vision model can access for the given message.
        For locally stored files we need the original Meta CDN URL from raw_data
        since local file:// paths aren't accessible by the API.
        Returns the original CDN URL from the webhook payload, or the stored URL as fallback.
        """
        raw = message.raw_data or {}
        attachments = raw.get('message', {}).get('attachments', [])
        if attachments:
            url = attachments[0].get('payload', {}).get('url')
            if url:
                return url
        
        # Fallback: if attachment_url is a full http URL (not local media path)
        if message.attachment_url and message.attachment_url.startswith('http'):
            return message.attachment_url
        
        return None
    
    def _analyze_image_for_rag_queries(self, image_url, text=None):
        """
        Use vision model to analyze an image and generate a description + RAG search queries.
        
        Args:
            image_url: URL of the image (must be accessible by the API)
            text: Optional accompanying text from the user
        
        Returns:
            (description, queries) tuple — description of what the image shows,
            and a list of search query strings for RAG retrieval.
        """
        try:
            if text:
                prompt_text = IMAGE_TEXT_ANALYSIS_PROMPT.format(text=text)
            else:
                prompt_text = IMAGE_ANALYSIS_PROMPT
            
            logger.info(f"🖼️ Analyzing image with {self.vision_model_name}")
            
            completion = self.client.chat.completions.create(
                model=self.vision_model_name,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": image_url}},
                        {"type": "text", "text": prompt_text},
                    ]
                }],
                temperature=0.3,
            )
            
            raw_response = completion.choices[0].message.content.strip()
            
            description = ""
            queries = []
            
            if 'DESCRIPTION:' in raw_response and 'QUERIES:' in raw_response:
                desc_part, queries_part = raw_response.split('QUERIES:', 1)
                description = desc_part.replace('DESCRIPTION:', '').strip()
                queries = [q.strip() for q in queries_part.strip().split('\n') if q.strip()]
            else:
                lines = [l.strip() for l in raw_response.split('\n') if l.strip()]
                if lines:
                    description = lines[0]
                    queries = lines[1:] if len(lines) > 1 else lines
            
            logger.info(f"🖼️ Vision description: {description}")
            logger.info(f"🖼️ Vision RAG queries ({len(queries)}): {queries}")
            return description, queries
            
        except Exception as e:
            logger.error(f"❌ Vision model analysis failed: {e}", exc_info=True)
            return "", []
    
    def _retrieve_for_image_queries(self, queries, session_id, top_k=5):
        """
        Run RAG retrieval for each vision-generated query and deduplicate results.
        
        Returns:
            (chunks, metrics) tuple
        """
        retriever = RAGRetriever(session_id, use_simple_vector=True)
        all_chunks = []
        seen_ids = set()
        all_scores = []
        total_retrieval_time = 0
        
        for query in queries:
            result = retriever.retrieve_with_metrics(query, top_k=top_k)
            total_retrieval_time += result['metrics'].get('retrieval_time_ms', 0)
            
            for chunk in result['chunks']:
                if chunk['id'] not in seen_ids:
                    seen_ids.add(chunk['id'])
                    all_chunks.append(chunk)
                    all_scores.append(chunk.get('similarity', 0))
        
        # Sort by similarity descending and take top_k
        all_chunks.sort(key=lambda c: c.get('similarity', 0), reverse=True)
        all_chunks = all_chunks[:top_k]
        all_scores = [c.get('similarity', 0) for c in all_chunks]
        
        metrics = {
            "vector_scores": [round(s, 4) for s in all_scores],
            "retrieval_time_ms": total_retrieval_time,
            "num_results": len(all_chunks),
            "image_queries_used": queries,
        }
        
        return all_chunks, metrics
    
    # ============ Draft Generation (Human-in-the-Loop) ============
    
    def generate_draft(self, message, conversation):
        """
        Generate an AI draft response with full debugging metrics.
        
        This method creates an AIResponseDraft object that captures:
        - The generated response text
        - RAG retrieval metrics (MRR, NDCG, scores)
        - LLM generation metrics (time, confidence)
        - Step-by-step debug logs
        
        Args:
            message: Message model instance (the inbound message)
            conversation: Conversation model instance
        
        Returns:
            AIResponseDraft instance
        """
        from messaging.models import AIResponseDraft
        
        debugger = RAGDebugger()
        debugger.start()
        
        logger.info(f"🤖 Generating AI draft for message {message.id}: '{message.content[:50]}...'")
        
        try:
            # 1. Extract query from message
            query = message.content
            debugger.log("query_extracted", {
                "query": query[:200],
                "message_id": message.id,
                "conversation_id": conversation.id
            })
            
            # 2. Detect intent with confidence
            intent, intent_confidence = self._detect_intent_with_confidence(query)
            debugger.log("intent_detected", {
                "intent": intent,
                "confidence": intent_confidence
            })
            logger.info(f"  🎯 Intent: {intent} ({intent_confidence:.0%})")
            
            # 3. Retrieve context with metrics (using simple vector similarity)
            session_id = conversation.account.session_id
            retriever = RAGRetriever(session_id, use_simple_vector=True)
            retrieval_result = retriever.retrieve_with_metrics(query, top_k=5)
            
            chunks = retrieval_result['chunks']
            retrieval_metrics = retrieval_result['metrics']
            
            debugger.log("rag_retrieval", {
                "chunks_retrieved": len(chunks),
                "mrr": retrieval_metrics.get('mrr', 0),
                "ndcg": retrieval_metrics.get('ndcg', 0),
                "retrieval_time_ms": retrieval_metrics.get('retrieval_time_ms', 0)
            })
            logger.info(f"  📚 RAG: {len(chunks)} chunks, MRR={retrieval_metrics.get('mrr', 0):.3f}, NDCG={retrieval_metrics.get('ndcg', 0):.3f}")
            
            # 4. Build conversation context
            # Exclude the current message and only include messages that were actually sent
            # Get the most recent 10 messages before the current message (newest first, then reverse for chronological)
            conversation_history = conversation.messages.filter(
                created_at__lt=message.created_at
            ).order_by('-created_at')[:10]  # Get 10 most recent before current message
            
            # Convert to list and reverse to get chronological order (oldest first)
            conversation_history_list = list(conversation_history)
            conversation_history_list.reverse()
            
            conv_context = self._build_conversation_context(conversation_history_list)
            
            logger.debug(f"📝 Conversation context ({len(conversation_history_list)} messages):\n{conv_context}")
            debugger.log("context_built", {
                "history_messages": len(conversation_history_list),
                "context_length": len(conv_context)
            })
            
            # 5. Build prompt with context
            if chunks and len(chunks) > 0:
                rag_context = self._format_rag_context(chunks)
            else:
                rag_context = "No relevant information found in knowledge base."
            
            platform = conversation.account.platform.title()
            prompt = self._build_full_prompt(query, rag_context, conv_context, platform)
            
            debugger.log("prompt_built", {
                "prompt_length": len(prompt),
                "has_rag_context": len(chunks) > 0
            })
            
            # 6. Generate response with LLM
            gen_start = time.time()
            try:
                # Debug logging - show complete prompt
                logger.debug("=" * 80)
                logger.debug("📝 COMPLETE PROMPT BEING SENT TO LLM (generate_draft):")
                logger.debug("=" * 80)
                logger.debug(prompt)
                logger.debug("=" * 80)
                logger.debug(f"Prompt length: {len(prompt)} characters")
                
                completion = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=self.temperature,
                )
                response_text = completion.choices[0].message.content.strip()
                
                # Post-process: Remove any previous assistant responses that might have been included
                # Check if response contains previous assistant responses from conversation history
                if conversation_history:
                    for msg in conversation_history:
                        if msg.direction == 'outbound' and msg.content:
                            # If the response starts with or contains a previous assistant response, remove it
                            prev_response = msg.content.strip()
                            if prev_response and len(prev_response) > 20:  # Only check substantial responses
                                # Check if response starts with previous response
                                if response_text.startswith(prev_response):
                                    response_text = response_text[len(prev_response):].strip()
                                    # Remove common separators
                                    response_text = response_text.lstrip('.,;:-\n')
                                    logger.warning(f"⚠️ Removed previous assistant response from generated text")
                                # Check if previous response appears in the middle (likely concatenation)
                                elif prev_response in response_text and response_text.index(prev_response) < len(response_text) // 2:
                                    # Remove the previous response part
                                    response_text = response_text.replace(prev_response, '', 1).strip()
                                    response_text = response_text.lstrip('.,;:-\n')
                                    logger.warning(f"⚠️ Removed concatenated previous assistant response from generated text")
                
            except Exception as e:
                logger.error(f"❌ LLM generation failed: {e}")
                response_text = "I apologize, but I'm having trouble processing your message. Let me connect you with a human agent."
            
            gen_time = int((time.time() - gen_start) * 1000)
            
            debugger.log("llm_generated", {
                "model": self.model_name,
                "generation_time_ms": gen_time,
                "response_length": len(response_text),
                "temperature": self.temperature
            })
            logger.info(f"  🤖 LLM: {gen_time}ms, {len(response_text)} chars")
            
            # 7. Estimate confidence
            response_confidence = debugger.estimate_response_confidence(
                retrieval_metrics=retrieval_metrics,
                num_sources=len(chunks),
                response_length=len(response_text),
                intent=intent
            )
            logger.info(f"  🎯 Confidence: {response_confidence:.0%}")
            
            # 8. Format sources for storage
            rag_sources = debugger.format_sources(chunks)
            
            # 9. Create draft
            total_latency = debugger.get_total_time_ms()
            
            draft = AIResponseDraft.objects.create(
                conversation=conversation,
                inbound_message=message,
                draft_content=response_text,
                model_name=self.model_name,
                generation_time_ms=gen_time,
                total_latency_ms=total_latency,
                rag_query=query,
                rag_chunks_retrieved=len(chunks),
                rag_top_k=5,
                retrieval_metrics=retrieval_metrics,
                rag_sources=rag_sources,
                detected_intent=intent,
                intent_confidence=intent_confidence,
                response_confidence=response_confidence,
                debug_logs=debugger.get_logs(),
                status='pending'
            )
            
            debugger.log("draft_created", {
                "draft_id": draft.id,
                "total_latency_ms": total_latency
            })
            
            logger.info(f"✅ Created AI draft {draft.id} in {total_latency}ms")
            debugger.print_summary()
            
            return draft
            
        except Exception as e:
            logger.error(f"❌ Failed to generate draft: {e}", exc_info=True)
            
            # Create a failed draft with error info
            try:
                from messaging.models import AIResponseDraft
                draft = AIResponseDraft.objects.create(
                    conversation=conversation,
                    inbound_message=message,
                    draft_content="I apologize, but I'm having trouble processing your message. Please try again or wait for a human agent.",
                    model_name=self.model_name,
                    generation_time_ms=0,
                    total_latency_ms=debugger.get_total_time_ms(),
                    rag_query=message.content,
                    rag_chunks_retrieved=0,
                    retrieval_metrics={"error": str(e)},
                    rag_sources=[],
                    detected_intent="error",
                    intent_confidence=0.0,
                    response_confidence=0.1,
                    debug_logs=debugger.get_logs() + [{"step": "error", "error": str(e)}],
                    status='pending'
                )
                return draft
            except Exception as inner_e:
                logger.error(f"❌ Failed to create error draft: {inner_e}")
                raise
    
    def generate_draft_with_image(self, message, conversation):
        """
        Generate an AI draft for a message that contains an image (with or without text).
        
        Flow:
        1. Send image to vision model -> get RAG search queries
        2. Run RAG retrieval using those queries -> image_rag_chunks
        3. If text is also present, run normal text RAG -> text_rag_chunks
        4. Combine both sets of chunks (deduplicated)
        5. Generate final response using Qwen-plus with combined context
        """
        from messaging.models import AIResponseDraft
        
        debugger = RAGDebugger()
        debugger.start()
        
        has_text = bool(message.content and not message.content.startswith('['))
        query = message.content if has_text else ''
        
        logger.info(f"🖼️ Generating AI draft for image message {message.id}")
        logger.info(f"   Has text: {has_text}, Text: '{query[:50]}'" if has_text else f"   Image only (no text)")
        
        try:
            # 1. Get image URL for vision API
            image_url = self._get_image_url_for_vision(message)
            if not image_url:
                logger.error(f"❌ Cannot get accessible image URL for message {message.id}")
                return self._create_error_draft(message, conversation, debugger, "Could not access image URL")
            
            debugger.log("image_url_resolved", {"url": image_url[:100]})
            
            # 2. Vision model: analyze image -> description + RAG queries
            vision_start = time.time()
            image_description, image_queries = self._analyze_image_for_rag_queries(
                image_url, text=query if has_text else None
            )
            vision_time = int((time.time() - vision_start) * 1000)
            
            debugger.log("vision_analysis", {
                "model": self.vision_model_name,
                "time_ms": vision_time,
                "image_description": image_description,
                "queries_generated": image_queries,
            })
            
            if not image_queries:
                logger.warning("⚠️ Vision model returned no queries, using fallback")
                image_queries = ["What is this product?", "Tell me about this item"]
            if not image_description:
                image_description = "Customer sent an image"
            
            # 3. RAG retrieval from image queries
            session_id = conversation.account.session_id
            image_chunks, image_metrics = self._retrieve_for_image_queries(image_queries, session_id, top_k=5)
            
            debugger.log("image_rag_retrieval", {
                "chunks_retrieved": len(image_chunks),
                "queries_used": image_queries,
                "retrieval_time_ms": image_metrics.get('retrieval_time_ms', 0),
            })
            logger.info(f"  🖼️ Image RAG: {len(image_chunks)} chunks from {len(image_queries)} queries")
            
            # 4. If text present, also do normal text RAG
            text_chunks = []
            text_metrics = {}
            if has_text:
                retriever = RAGRetriever(session_id, use_simple_vector=True)
                text_result = retriever.retrieve_with_metrics(query, top_k=5)
                text_chunks = text_result['chunks']
                text_metrics = text_result['metrics']
                
                debugger.log("text_rag_retrieval", {
                    "chunks_retrieved": len(text_chunks),
                    "retrieval_time_ms": text_metrics.get('retrieval_time_ms', 0),
                })
                logger.info(f"  📝 Text RAG: {len(text_chunks)} chunks")
            
            # 5. Combine and deduplicate chunks
            seen_ids = set()
            combined_chunks = []
            for chunk in text_chunks + image_chunks:
                if chunk['id'] not in seen_ids:
                    seen_ids.add(chunk['id'])
                    combined_chunks.append(chunk)
            
            combined_chunks.sort(key=lambda c: c.get('similarity', 0), reverse=True)
            combined_chunks = combined_chunks[:7]
            
            debugger.log("chunks_combined", {
                "text_chunks": len(text_chunks),
                "image_chunks": len(image_chunks),
                "combined_unique": len(combined_chunks),
            })
            logger.info(f"  🔗 Combined: {len(combined_chunks)} unique chunks")
            
            # 6. Detect intent (from text if available, otherwise generic)
            if has_text:
                intent, intent_confidence = self._detect_intent_with_confidence(query)
            else:
                intent, intent_confidence = ('image_inquiry', 0.70)
            
            debugger.log("intent_detected", {"intent": intent, "confidence": intent_confidence})
            
            # 7. Build conversation context
            conversation_history = conversation.messages.filter(
                created_at__lt=message.created_at
            ).order_by('-created_at')[:10]
            conversation_history_list = list(conversation_history)
            conversation_history_list.reverse()
            conv_context = self._build_conversation_context(conversation_history_list)
            
            # 8. Build prompt with combined RAG context
            if combined_chunks:
                rag_context = self._format_rag_context(combined_chunks)
            else:
                rag_context = "No relevant information found in knowledge base."
            
            if has_text:
                effective_query = f"The customer sent an image showing: {image_description}\n\nTheir message: {query}"
            else:
                effective_query = f"The customer sent an image showing: {image_description}\n\nPlease respond helpfully about what they shared."
            
            platform = conversation.account.platform.title()
            prompt = self._build_full_prompt(effective_query, rag_context, conv_context, platform)
            
            debugger.log("prompt_built", {"prompt_length": len(prompt), "has_rag_context": len(combined_chunks) > 0})
            
            # 9. Generate response with Qwen-plus (text model)
            gen_start = time.time()
            try:
                completion = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=self.temperature,
                )
                response_text = completion.choices[0].message.content.strip()
            except Exception as e:
                logger.error(f"❌ LLM generation failed: {e}")
                response_text = "I apologize, but I'm having trouble processing your message. Let me connect you with a human agent."
            
            gen_time = int((time.time() - gen_start) * 1000)
            
            debugger.log("llm_generated", {
                "model": self.model_name,
                "generation_time_ms": gen_time,
                "response_length": len(response_text),
            })
            logger.info(f"  🤖 LLM: {gen_time}ms, {len(response_text)} chars")
            
            # 10. Estimate confidence
            combined_metrics = {
                **image_metrics,
                "text_vector_scores": text_metrics.get('vector_scores', []),
            }
            response_confidence = debugger.estimate_response_confidence(
                retrieval_metrics=combined_metrics,
                num_sources=len(combined_chunks),
                response_length=len(response_text),
                intent=intent,
            )
            logger.info(f"  🎯 Confidence: {response_confidence:.0%}")
            
            # 11. Format sources
            rag_sources = debugger.format_sources(combined_chunks)
            
            # 12. Create draft
            total_latency = debugger.get_total_time_ms()
            
            # Merge retrieval metrics
            full_retrieval_metrics = {
                "image_description": image_description,
                "image_queries": image_queries,
                "image_metrics": image_metrics,
                "text_metrics": text_metrics,
                "vision_time_ms": vision_time,
                "combined_chunks": len(combined_chunks),
            }
            
            rag_query_str = f"[IMAGE: {image_description}] {'; '.join(image_queries)}"
            if has_text:
                rag_query_str = f"{query} | {rag_query_str}"
            
            draft = AIResponseDraft.objects.create(
                conversation=conversation,
                inbound_message=message,
                draft_content=response_text,
                model_name=f"{self.model_name} + {self.vision_model_name}",
                generation_time_ms=gen_time + vision_time,
                total_latency_ms=total_latency,
                rag_query=rag_query_str,
                rag_chunks_retrieved=len(combined_chunks),
                rag_top_k=5,
                retrieval_metrics=full_retrieval_metrics,
                rag_sources=rag_sources,
                detected_intent=intent,
                intent_confidence=intent_confidence,
                response_confidence=response_confidence,
                debug_logs=debugger.get_logs(),
                status='pending',
            )
            
            logger.info(f"✅ Created image AI draft {draft.id} in {total_latency}ms")
            debugger.print_summary()
            return draft
            
        except Exception as e:
            logger.error(f"❌ Failed to generate image draft: {e}", exc_info=True)
            return self._create_error_draft(message, conversation, debugger, str(e))
    
    def _create_error_draft(self, message, conversation, debugger, error_msg):
        """Create a fallback draft when generation fails."""
        from messaging.models import AIResponseDraft
        return AIResponseDraft.objects.create(
            conversation=conversation,
            inbound_message=message,
            draft_content="I apologize, but I'm having trouble processing your message. Please try again or wait for a human agent.",
            model_name=self.model_name,
            generation_time_ms=0,
            total_latency_ms=debugger.get_total_time_ms(),
            rag_query=message.content or '[image]',
            rag_chunks_retrieved=0,
            retrieval_metrics={"error": error_msg},
            rag_sources=[],
            detected_intent="error",
            intent_confidence=0.0,
            response_confidence=0.1,
            debug_logs=debugger.get_logs() + [{"step": "error", "error": error_msg}],
            status='pending',
        )
    
    def _detect_intent_with_confidence(self, text):
        """
        Detect intent with confidence score
        
        Returns:
            Tuple of (intent_name, confidence_score)
        """
        text_lower = text.lower()
        
        # Define intent patterns with confidence weights
        intent_patterns = {
            'greeting': {
                'keywords': ['hello', 'hi', 'hey', 'good morning', 'good afternoon', 'good evening'],
                'confidence': 0.95
            },
            'thank_you': {
                'keywords': ['thank', 'thanks', 'appreciate', 'grateful'],
                'confidence': 0.90
            },
            'pricing_inquiry': {
                'keywords': ['price', 'cost', 'how much', 'pricing', 'plan', 'fee', 'charge', 'rate'],
                'confidence': 0.85
            },
            'support_request': {
                'keywords': ['help', 'support', 'issue', 'problem', 'error', 'not working', 'broken', 'bug'],
                'confidence': 0.80
            },
            'purchase_intent': {
                'keywords': ['buy', 'purchase', 'order', 'checkout', 'payment', 'subscribe'],
                'confidence': 0.85
            },
            'complaint': {
                'keywords': ['complaint', 'disappointed', 'unsatisfied', 'angry', 'frustrated', 'terrible', 'awful'],
                'confidence': 0.75
            },
            'product_inquiry': {
                'keywords': ['what is', 'how does', 'can you', 'do you have', 'tell me about', 'features', 'works'],
                'confidence': 0.80
            },
            'availability_inquiry': {
                'keywords': ['available', 'open', 'hours', 'when', 'schedule', 'timing'],
                'confidence': 0.80
            },
            'location_inquiry': {
                'keywords': ['where', 'location', 'address', 'directions', 'near me'],
                'confidence': 0.85
            },
            'farewell': {
                'keywords': ['bye', 'goodbye', 'see you', 'talk later', 'take care'],
                'confidence': 0.90
            }
        }
        
        # Find matching intent
        for intent, pattern in intent_patterns.items():
            matches = sum(1 for kw in pattern['keywords'] if kw in text_lower)
            if matches > 0:
                # Adjust confidence based on number of matches
                confidence = min(pattern['confidence'] + (matches - 1) * 0.05, 0.98)
                return (intent, confidence)
        
        # Default to general inquiry with lower confidence
        return ('general_inquiry', 0.60)
    
    def _build_full_prompt(self, query, rag_context, conv_context, platform):
        """Build the complete prompt for the LLM"""
        return UNIFIED_PROMPT.format(
            context=rag_context if rag_context else "No relevant information found in knowledge base.",
            conversation_history=conv_context if conv_context else "No previous conversation history.",
            query=query
        )

