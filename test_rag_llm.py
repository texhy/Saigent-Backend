#!/usr/bin/env python
"""
Terminal-based testing script for RAG and LLM query generation.

Usage:
    python test_rag_llm.py

This script allows you to:
1. Test RAG retrieval with different queries
2. Test LLM response generation
3. View retrieved chunks
4. Test with or without conversation history
"""

import os
import sys
import django

# Setup Django
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'saigent_core.settings.development')
django.setup()

from knowledge.services.retriever import RAGRetriever
from knowledge.models import KnowledgeBase
from ai_engine.agents.response_generator import ResponseGenerator
from messaging.models import Conversation, Message
from connectors.models import ConnectedAccount
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


def print_separator():
    print("\n" + "=" * 80 + "\n")


def test_rag_retrieval(session_id, query, top_k=5):
    """Test RAG retrieval only"""
    print_separator()
    print(f"🔍 Testing RAG Retrieval")
    print(f"Query: {query}")
    print(f"Session ID: {session_id}")
    print(f"Top K: {top_k}")
    print_separator()
    
    retriever = RAGRetriever(session_id, use_simple_vector=True)
    result = retriever.retrieve_with_metrics(query, top_k=top_k)
    
    chunks = result['chunks']
    metrics = result['metrics']
    
    print(f"✅ Retrieved {len(chunks)} chunks in {metrics['retrieval_time_ms']}ms")
    print(f"📊 Metrics: {json.dumps(metrics, indent=2)}")
    print_separator()
    
    print("📚 Retrieved Chunks (Complete):")
    for i, chunk in enumerate(chunks, 1):
        print(f"\n--- Chunk {i} ---")
        print(f"ID: {chunk['id']}")
        print(f"Source: {chunk.get('source_title', 'Unknown')}")
        print(f"Similarity: {chunk.get('similarity', 0):.4f}")
        print(f"Content (full):\n{chunk['content']}")
        print("-" * 80)
    
    return chunks, metrics


def test_llm_generation(query, chunks=None, conversation_history=None):
    """Test LLM response generation"""
    print_separator()
    print(f"🤖 Testing LLM Generation")
    print(f"Query: {query}")
    print_separator()
    
    generator = ResponseGenerator()
    
    # Format RAG context if chunks provided
    rag_context = None
    if chunks and len(chunks) > 0:
        rag_context = generator._format_rag_context(chunks)
        print("📚 Using RAG context:")
        print(rag_context[:500] + "..." if len(rag_context) > 500 else rag_context)
    else:
        print("⚠️ No RAG context - using fallback")
    
    # Build conversation context
    conv_context = "No previous conversation history."
    if conversation_history:
        conv_context = generator._build_conversation_context(conversation_history)
        print("\n💬 Conversation History:")
        print(conv_context)
    
    print_separator()
    
    # Generate response
    if rag_context:
        platform = "Instagram"  # Default
        response = generator._generate_with_context(
            query, rag_context, conv_context, platform
        )
    else:
        response = generator._generate_without_context(query)
    
    print("✅ Generated Response:")
    print(response)
    print_separator()
    
    return response


def test_full_pipeline(session_id, query, conversation_id=None):
    """Test full RAG + LLM pipeline"""
    print_separator()
    print(f"🚀 Testing Full Pipeline")
    print(f"Query: {query}")
    print(f"Session ID: {session_id}")
    if conversation_id:
        print(f"Conversation ID: {conversation_id}")
    print_separator()
    
    # Step 1: RAG Retrieval
    retriever = RAGRetriever(session_id, use_simple_vector=True)
    retrieval_result = retriever.retrieve_with_metrics(query, top_k=5)
    chunks = retrieval_result['chunks']
    
    print(f"✅ RAG: Retrieved {len(chunks)} chunks")
    print(f"   Top similarity: {chunks[0].get('similarity', 0):.4f if chunks else 0}")
    
    # Step 2: Get conversation history if provided
    conversation_history = None
    if conversation_id:
        try:
            conversation = Conversation.objects.get(id=conversation_id)
            conversation_history = conversation.messages.all()[:10]
            print(f"✅ Found conversation with {len(list(conversation_history))} messages")
        except Conversation.DoesNotExist:
            print(f"⚠️ Conversation {conversation_id} not found, using no history")
    
    # Step 3: LLM Generation
    generator = ResponseGenerator()
    
    if chunks and len(chunks) > 0:
        rag_context = generator._format_rag_context(chunks)
        conv_context = generator._build_conversation_context(conversation_history) if conversation_history else "No previous conversation history."
        platform = "Instagram"
        response = generator._generate_with_context(query, rag_context, conv_context, platform)
    else:
        response = generator._generate_without_context(query)
    
    print_separator()
    print("✅ Final Response:")
    print(response)
    print_separator()
    
    return {
        'chunks': chunks,
        'response': response,
        'metrics': retrieval_result['metrics']
    }


def chatbot_mode(session_id):
    """Simple chatbot mode - just ask questions and get answers"""
    print("\n" + "=" * 80)
    print("🤖 Simple Chatbot Mode")
    print("=" * 80)
    print(f"Session: {session_id[:30]}...")
    print("\nType your questions. Type 'exit' to quit, 'help' for commands.")
    print("=" * 80 + "\n")
    
    generator = ResponseGenerator()
    retriever = RAGRetriever(session_id, use_simple_vector=True)
    conversation_history = []
    last_chunks = []  # Store last retrieved chunks
    
    while True:
        try:
            query = input("💬 You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            break
        
        if not query:
            continue
        
        if query.lower() == 'exit':
            print("👋 Goodbye!")
            break
        
        if query.lower() == 'help':
            print("\nCommands:")
            print("  exit          - Exit the chatbot")
            print("  clear         - Clear conversation history")
            print("  history       - Show conversation history")
            print("  chunks        - Show last retrieved chunks")
            print("  <question>    - Ask a question")
            print()
            continue
        
        if query.lower() == 'clear':
            conversation_history = []
            print("✅ Conversation history cleared\n")
            continue
        
        if query.lower() == 'history':
            if conversation_history:
                print("\n📜 Conversation History:")
                for msg in conversation_history[-10:]:
                    role = "You" if msg['direction'] == 'inbound' else "Bot"
                    print(f"  {role}: {msg['content']}")
            else:
                print("📜 No conversation history yet")
            print()
            continue
        
        if query.lower() == 'chunks':
            if last_chunks:
                print("\n📚 Last Retrieved Chunks:")
                print("=" * 80)
                for i, chunk in enumerate(last_chunks, 1):
                    print(f"\n--- Chunk {i} ---")
                    print(f"ID: {chunk['id']}")
                    print(f"Source: {chunk.get('source_title', 'Unknown')}")
                    print(f"Similarity: {chunk.get('similarity', 0):.4f}")
                    print(f"Content:\n{chunk['content']}")
                    print("-" * 80)
                print()
            else:
                print("📚 No chunks retrieved yet. Ask a question first.\n")
            continue
        
        # Check if it's a simple greeting/thanks that doesn't need RAG
        # Only skip RAG for very simple greetings, not for questions or follow-ups
        query_lower = query.lower().strip()
        is_simple_greeting = query_lower in ['hello', 'hi', 'hey'] or query_lower in ['good morning', 'good afternoon', 'good evening']
        is_simple_thanks = query_lower in ['thank you', 'thanks', 'thank']
        
        # Get RAG context (always search unless it's a very simple greeting/thanks)
        chunks = []
        if not is_simple_greeting and not is_simple_thanks:
            print("🔍 Searching knowledge base...", end=" ", flush=True)
            retrieval_result = retriever.retrieve_with_metrics(query, top_k=5)
            chunks = retrieval_result['chunks']
            last_chunks = chunks  # Store for 'chunks' command
            
            if chunks:
                print(f"✅ Found {len(chunks)} relevant chunks (top similarity: {chunks[0].get('similarity', 0):.3f})")
            else:
                print("⚠️ No relevant chunks found")
        else:
            print("💬 Processing...", end=" ", flush=True)
            last_chunks = []  # No chunks for simple greetings
        
        # Build conversation context from dict format
        # IMPORTANT: Include full conversation history for context
        if conversation_history:
            # Convert dict format to text (chronological order)
            conv_parts = []
            for msg in conversation_history[-10:]:  # Last 10 messages
                role = "Customer" if msg['direction'] == 'inbound' else "Assistant"
                conv_parts.append(f"{role}: {msg['content']}")
            conv_context = "\n".join(conv_parts)
            logger.debug(f"Conversation context ({len(conversation_history)} messages):\n{conv_context}")
        else:
            conv_context = "No previous conversation history."
        
        # Generate response using unified prompt
        print("🤖 Generating response...", end=" ", flush=True)
        if chunks and len(chunks) > 0:
            rag_context = generator._format_rag_context(chunks)
        else:
            rag_context = "No relevant information found in knowledge base."
        
        # Build prompt for debugging
        from ai_engine.prompts.system_prompts import UNIFIED_PROMPT
        full_prompt = UNIFIED_PROMPT.format(
            context=rag_context,
            conversation_history=conv_context if conv_context else "No previous conversation history.",
            query=query
        )
        
        # Debug: Show complete prompt
        print("\n" + "=" * 80)
        print("📝 COMPLETE PROMPT BEING SENT TO LLM:")
        print("=" * 80)
        print(full_prompt)
        print("=" * 80)
        print(f"Prompt length: {len(full_prompt)} characters\n")
        
        platform = "Instagram"
        response = generator._generate_with_context(query, rag_context, conv_context, platform)
        
        print("✅\n")
        print(f"🤖 Bot: {response}\n")
        
        # Add to history
        conversation_history.append({
            'direction': 'inbound',
            'content': query
        })
        conversation_history.append({
            'direction': 'outbound',
            'content': response
        })
        
        # Keep only last 10 messages
        if len(conversation_history) > 10:
            conversation_history = conversation_history[-10:]


def interactive_mode():
    """Interactive testing mode"""
    print("\n" + "=" * 80)
    print("🤖 RAG & LLM Chatbot")
    print("=" * 80)
    
    # Get session ID
    print("\n📋 Available Sessions:")
    accounts = ConnectedAccount.objects.filter(status='active').values('session_id').distinct()
    session_list = [acc['session_id'] for acc in accounts[:10]]
    
    if not session_list:
        print("  ⚠️ No active sessions found!")
        try:
            session_id = input("\nEnter session ID manually: ").strip()
            if not session_id:
                print("❌ No session ID provided!")
                return
            chatbot_mode(session_id)
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            return
    else:
        for i, session_id in enumerate(session_list, 1):
            kb_count = KnowledgeBase.objects.filter(session_id=session_id, status='ready').count()
            print(f"  {i}. Session: {session_id[:20]}... ({kb_count} KBs)")
        
        try:
            session_input = input("\nEnter session ID (or press Enter to use first): ").strip()
            if not session_input:
                session_id = session_list[0]
                print(f"Using session: {session_id[:20]}...")
            else:
                session_id = session_input
            
            # Start chatbot mode
            chatbot_mode(session_id)
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            return


if __name__ == '__main__':
    if len(sys.argv) > 1:
        # Command-line mode
        if sys.argv[1] == 'rag' and len(sys.argv) >= 4:
            session_id = sys.argv[2]
            query = ' '.join(sys.argv[3:])
            test_rag_retrieval(session_id, query)
        elif sys.argv[1] == 'llm' and len(sys.argv) >= 3:
            query = ' '.join(sys.argv[2:])
            test_llm_generation(query)
        elif sys.argv[1] == 'full' and len(sys.argv) >= 4:
            session_id = sys.argv[2]
            query = ' '.join(sys.argv[3:])
            conversation_id = int(sys.argv[4]) if len(sys.argv) > 4 else None
            test_full_pipeline(session_id, query, conversation_id)
        else:
            print("Usage:")
            print("  python test_rag_llm.py                    # Interactive mode")
            print("  python test_rag_llm.py rag <session_id> <query>")
            print("  python test_rag_llm.py llm <query>")
            print("  python test_rag_llm.py full <session_id> <query> [conversation_id]")
    else:
        # Interactive mode
        interactive_mode()

