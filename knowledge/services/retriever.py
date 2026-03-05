from django.db import connection
from knowledge.models import KnowledgeChunk, KnowledgeBase
from .embedder import TextEmbedder
import time
import logging

logger = logging.getLogger(__name__)


class RAGRetriever:
    """
    RAG retrieval service using vector similarity search
    
    Features:
    - Vector similarity search using pgvector
    - Simple cosine similarity ranking
    - Chunk logging for debugging
    """
    
    def __init__(self, session_id, use_simple_vector=True):
        self.session_id = session_id
        self.embedder = TextEmbedder()
        self.use_simple_vector = use_simple_vector  # Flag to use simple vector only
    
    def retrieve(self, query, top_k=5):
        """Retrieve relevant chunks using vector similarity search"""
        try:
            logger.info(f"🔍 Retrieving chunks for query: {query[:100]}...")
            
            # Generate query embedding
            query_embedding = self.embedder.embed_text(query)
            
            # Use raw SQL for pgvector cosine similarity
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        kc.id,
                        kc.content,
                        kc.metadata,
                        kb.source_url,
                        kb.source_title,
                        kb.id as kb_id,
                        1 - (kc.embedding <=> %s::vector) AS similarity
                    FROM knowledge_chunks kc
                    INNER JOIN knowledge_base kb ON kc.knowledge_base_id = kb.id
                    WHERE kb.session_id = %s
                      AND kb.status = 'ready'
                    ORDER BY kc.embedding <=> %s::vector
                    LIMIT %s
                """, [query_embedding, self.session_id, query_embedding, top_k])
                
                rows = cursor.fetchall()
            
            results = []
            for row in rows:
                results.append({
                    'id': row[0],
                    'content': row[1],
                    'metadata': row[2],
                    'source_url': row[3],
                    'source_title': row[4],
                    'kb_id': row[5],
                    'similarity': float(row[6]) if row[6] is not None else 0.0,
                    'score': float(row[6]) if row[6] is not None else 0.0,
                    'source_type': 'vector',
                })
            
            logger.info(f"✅ Retrieved {len(results)} chunks (top similarity: {results[0]['similarity']:.3f if results else 0})")
            return results
            
        except Exception as e:
            logger.error(f"❌ Error retrieving chunks: {e}", exc_info=True)
            return []
    
    def _vector_search(self, query, top_k=10):
        """
        Vector similarity search using pgvector
        
        Returns:
            List of (chunk_id, score, chunk_data) tuples
        """
        try:
            query_embedding = self.embedder.embed_text(query)
            
            logger.debug(f"  Searching with session_id: {self.session_id} (type: {type(self.session_id).__name__})")
            
            with connection.cursor() as cursor:
                # First check if knowledge bases exist for this session
                cursor.execute("""
                    SELECT COUNT(*) FROM knowledge_base 
                    WHERE session_id = %s AND status = 'ready'
                """, [self.session_id])
                kb_count = cursor.fetchone()[0]
                logger.debug(f"  Found {kb_count} ready knowledge bases for session_id: {self.session_id}")
                
                if kb_count == 0:
                    logger.warning(f"⚠️ No ready knowledge bases found for session_id: {self.session_id}")
                    # Try to find what session_ids exist
                    cursor.execute("SELECT DISTINCT session_id FROM knowledge_base WHERE status = 'ready' LIMIT 5")
                    existing_sessions = [row[0] for row in cursor.fetchall()]
                    logger.warning(f"  Available session_ids: {existing_sessions}")
                
                cursor.execute("""
                    SELECT 
                        kc.id,
                        kc.content,
                        kc.metadata,
                        kb.source_url,
                        kb.source_title,
                        kb.id as kb_id,
                        1 - (kc.embedding <=> %s::vector) AS similarity
                    FROM knowledge_chunks kc
                    INNER JOIN knowledge_base kb ON kc.knowledge_base_id = kb.id
                    WHERE kb.session_id = %s
                      AND kb.status = 'ready'
                    ORDER BY kc.embedding <=> %s::vector
                    LIMIT %s
                """, [query_embedding, self.session_id, query_embedding, top_k])
                
                rows = cursor.fetchall()
                logger.debug(f"  SQL query returned {len(rows)} rows")
            
            results = []
            for row in rows:
                results.append({
                    'id': row[0],
                    'content': row[1],
                    'metadata': row[2],
                    'source_url': row[3],
                    'source_title': row[4],
                    'kb_id': row[5],
                    'vector_score': float(row[6]) if row[6] is not None else 0.0,
                })
            
            return results
            
        except Exception as e:
            logger.error(f"❌ Vector search error: {e}", exc_info=True)
            return []
    
    def _bm25_search(self, query, top_k=10):
        """
        BM25 keyword search using PostgreSQL full-text search
        
        Returns:
            List of chunks with BM25 scores
        """
        try:
            # Clean query for full-text search
            search_query = ' & '.join(query.split())
            
            with connection.cursor() as cursor:
                # Use PostgreSQL ts_rank for BM25-like scoring
                cursor.execute("""
                    SELECT 
                        kc.id,
                        kc.content,
                        kc.metadata,
                        kb.source_url,
                        kb.source_title,
                        kb.id as kb_id,
                        ts_rank_cd(
                            to_tsvector('english', kc.content),
                            plainto_tsquery('english', %s)
                        ) AS bm25_score
                    FROM knowledge_chunks kc
                    INNER JOIN knowledge_base kb ON kc.knowledge_base_id = kb.id
                    WHERE kb.session_id = %s
                      AND kb.status = 'ready'
                      AND to_tsvector('english', kc.content) @@ plainto_tsquery('english', %s)
                    ORDER BY bm25_score DESC
                    LIMIT %s
                """, [query, self.session_id, query, top_k])
                
                rows = cursor.fetchall()
            
            results = []
            for row in rows:
                results.append({
                    'id': row[0],
                    'content': row[1],
                    'metadata': row[2],
                    'source_url': row[3],
                    'source_title': row[4],
                    'kb_id': row[5],
                    'bm25_score': float(row[6]) if row[6] is not None else 0.0,
                })
            
            return results
            
        except Exception as e:
            logger.error(f"❌ BM25 search error: {e}", exc_info=True)
            return []
    
    def _rrf_fusion(self, vector_results, bm25_results, top_k=5, k=60):
        """
        Reciprocal Rank Fusion to combine vector and BM25 results
        
        RRF formula: score(d) = sum(1 / (k + rank(d)))
        
        Args:
            vector_results: Results from vector search
            bm25_results: Results from BM25 search
            top_k: Number of final results
            k: Smoothing constant (default 60)
        
        Returns:
            Fused results sorted by RRF score
        """
        rrf_scores = {}
        chunk_data = {}
        
        # Add vector search contributions
        for rank, chunk in enumerate(vector_results):
            chunk_id = chunk['id']
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0) + 1 / (k + rank + 1)
            chunk_data[chunk_id] = chunk
            chunk_data[chunk_id]['vector_rank'] = rank + 1
        
        # Add BM25 search contributions
        for rank, chunk in enumerate(bm25_results):
            chunk_id = chunk['id']
            rrf_scores[chunk_id] = rrf_scores.get(chunk_id, 0) + 1 / (k + rank + 1)
            if chunk_id not in chunk_data:
                chunk_data[chunk_id] = chunk
            chunk_data[chunk_id]['bm25_rank'] = rank + 1
            chunk_data[chunk_id]['bm25_score'] = chunk.get('bm25_score', 0)
        
        # Sort by RRF score
        sorted_ids = sorted(rrf_scores.keys(), key=lambda x: rrf_scores[x], reverse=True)
        
        results = []
        for chunk_id in sorted_ids[:top_k]:
            chunk = chunk_data[chunk_id]
            chunk['rrf_score'] = rrf_scores[chunk_id]
            chunk['score'] = rrf_scores[chunk_id]
            chunk['source_type'] = 'hybrid'
            results.append(chunk)
        
        return results
    
    def retrieve_with_metrics(self, query, top_k=5):
        """
        Retrieve relevant chunks using simple vector similarity.
        
        This method performs vector-only retrieval and captures basic metrics
        for RAG quality assessment.
        
        Args:
            query: The search query
            top_k: Number of results to return
        
        Returns:
            {
                "chunks": [...],
                "metrics": {
                    "vector_scores": [...],
                    "retrieval_time_ms": int,
                    "num_results": int
                }
            }
        """
        start_time = time.time()
        
        logger.info(f"🔍 Vector retrieval for: '{query[:80]}...' (session_id: {self.session_id})")
        
        # Use simple vector search only
        vector_results = self._vector_search(query, top_k=top_k)
        
        logger.debug(f"  Vector search returned {len(vector_results)} results")
        vector_scores = [r.get('vector_score', 0) for r in vector_results]
        
        # Format results with similarity score
        chunks = []
        for result in vector_results:
            chunk = {
                'id': result['id'],
                'content': result['content'],
                'metadata': result.get('metadata', {}),
                'source_url': result.get('source_url', ''),
                'source_title': result.get('source_title', 'Unknown Source'),
                'kb_id': result.get('kb_id'),
                'similarity': result.get('vector_score', 0),
                'score': result.get('vector_score', 0),
                'source_type': 'vector',
            }
            chunks.append(chunk)
        
        # Calculate metrics
        retrieval_time = int((time.time() - start_time) * 1000)
        
        metrics = {
            "vector_scores": [round(s, 4) for s in vector_scores],
            "retrieval_time_ms": retrieval_time,
            "num_results": len(chunks),
        }
        
        top_sim = vector_scores[0] if vector_scores else 0.0
        logger.info(f"✅ Retrieved {len(chunks)} chunks in {retrieval_time}ms (top similarity: {top_sim:.3f})")
        
        # Log chunks to file
        self._log_chunks(query, chunks)
        
        return {
            "chunks": chunks,
            "metrics": metrics
        }
    
    def _log_chunks(self, query, chunks):
        """
        Log retrieved chunks to chunk_logs file for debugging.
        
        Args:
            query: The search query
            chunks: List of retrieved chunks
        """
        import os
        from datetime import datetime
        
        log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'chunk_logs')
        os.makedirs(log_dir, exist_ok=True)
        
        log_file = os.path.join(log_dir, f"chunks_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        
        try:
            with open(log_file, 'w', encoding='utf-8') as f:
                f.write(f"Query: {query}\n")
                f.write(f"Session ID: {self.session_id}\n")
                f.write(f"Timestamp: {datetime.now().isoformat()}\n")
                f.write(f"Number of chunks retrieved: {len(chunks)}\n")
                f.write("=" * 80 + "\n\n")
                
                for i, chunk in enumerate(chunks, 1):
                    f.write(f"Chunk {i}:\n")
                    f.write(f"  ID: {chunk['id']}\n")
                    f.write(f"  Source: {chunk.get('source_title', 'Unknown')}\n")
                    f.write(f"  Similarity Score: {chunk.get('similarity', 0):.4f}\n")
                    f.write(f"  Content:\n{chunk['content']}\n")
                    f.write("-" * 80 + "\n\n")
            
            logger.info(f"📝 Logged {len(chunks)} chunks to {log_file}")
        except Exception as e:
            logger.error(f"❌ Failed to log chunks: {e}", exc_info=True)
    
    def retrieve_with_reranking(self, query, top_k=5, initial_k=20):
        """
        Retrieve chunks with reranking (legacy method, now uses hybrid search)
        """
        result = self.retrieve_with_metrics(query, top_k=top_k)
        return result['chunks']
    
    def retrieve_hybrid(self, query, top_k=5):
        """
        Simple vector retrieval (hybrid mode disabled for simplicity)
        """
        result = self.retrieve_with_metrics(query, top_k=top_k)
        return result['chunks']
    
    def format_context(self, chunks):
        """Format retrieved chunks as context for LLM"""
        if not chunks:
            return "No relevant information found in the knowledge base."
        
        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            source = chunk.get('source_title', 'Unknown Source')
            url = chunk.get('source_url', '')
            content = chunk['content']
            score = chunk.get('score', chunk.get('rrf_score', chunk.get('similarity', 0)))
            
            context_parts.append(
                f"[Source {i}: {source} (relevance: {score:.2f})]\n{content}\n"
            )
        
        return "\n---\n\n".join(context_parts)

