"""
RAG Debugger Service

Captures detailed metrics during RAG retrieval and LLM generation
for monitoring, debugging, and quality assessment.

Metrics captured:
- MRR (Mean Reciprocal Rank)
- NDCG (Normalized Discounted Cumulative Gain)
- RRF (Reciprocal Rank Fusion) scores
- Vector similarity scores
- BM25 keyword scores
- Generation timing
- Step-by-step timeline
"""

import time
import math
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
import logging

logger = logging.getLogger(__name__)


class RAGDebugger:
    """
    Captures detailed metrics during RAG retrieval for debugging and quality assessment.
    
    Usage:
        debugger = RAGDebugger()
        debugger.start()
        
        # During processing...
        debugger.log("step_name", {"key": "value"})
        
        # After retrieval...
        metrics = debugger.calculate_retrieval_metrics(results)
        
        # Get all logs
        logs = debugger.get_logs()
    """
    
    def __init__(self):
        self.logs: List[Dict[str, Any]] = []
        self.start_time: Optional[float] = None
        self._step_times: Dict[str, float] = {}
    
    def start(self):
        """Start the debugging session"""
        self.start_time = time.time()
        self.logs = []
        self._step_times = {}
        self.log("pipeline_start", {
            "timestamp": datetime.now().isoformat(),
            "message": "AI response generation pipeline started"
        })
        logger.debug("🔍 RAGDebugger started")
    
    def log(self, step: str, details: Dict[str, Any]):
        """
        Log a step in the pipeline
        
        Args:
            step: Name of the step (e.g., "query_extracted", "rag_retrieval")
            details: Dictionary of relevant details for this step
        """
        elapsed_ms = self._get_elapsed_ms()
        
        log_entry = {
            "step": step,
            "timestamp": datetime.now().isoformat(),
            "elapsed_ms": elapsed_ms,
            "details": details
        }
        
        self.logs.append(log_entry)
        self._step_times[step] = elapsed_ms
        
        # Log to console for debugging
        logger.debug(f"  📝 [{step}] @ {elapsed_ms}ms: {details}")
    
    def _get_elapsed_ms(self) -> int:
        """Get elapsed time since start in milliseconds"""
        if self.start_time is None:
            return 0
        return int((time.time() - self.start_time) * 1000)
    
    def get_logs(self) -> List[Dict[str, Any]]:
        """Get all logged steps"""
        return self.logs
    
    def get_total_time_ms(self) -> int:
        """Get total elapsed time in milliseconds"""
        return self._get_elapsed_ms()
    
    # ============ Retrieval Metrics ============
    
    def calculate_mrr(self, relevance_scores: List[float], threshold: float = 0.5) -> float:
        """
        Calculate Mean Reciprocal Rank (MRR)
        
        MRR measures where the first relevant result appears in the ranking.
        MRR = 1/rank_of_first_relevant_result
        
        Args:
            relevance_scores: List of relevance/similarity scores (higher = more relevant)
            threshold: Minimum score to consider a result "relevant"
        
        Returns:
            MRR score between 0 and 1
        """
        for i, score in enumerate(relevance_scores):
            if score >= threshold:
                mrr = 1.0 / (i + 1)
                logger.debug(f"  📊 MRR: {mrr:.3f} (first relevant at rank {i+1})")
                return mrr
        logger.debug("  📊 MRR: 0.000 (no relevant results found)")
        return 0.0
    
    def calculate_ndcg(self, relevance_scores: List[float], k: int = 5) -> float:
        """
        Calculate Normalized Discounted Cumulative Gain (NDCG@k)
        
        NDCG measures the quality of the ranking considering position.
        Higher ranked relevant results contribute more to the score.
        
        Args:
            relevance_scores: List of relevance/similarity scores
            k: Number of top results to consider
        
        Returns:
            NDCG@k score between 0 and 1
        """
        if not relevance_scores:
            return 0.0
        
        # Ensure we don't exceed available results
        k = min(k, len(relevance_scores))
        
        # DCG (Discounted Cumulative Gain)
        dcg = sum(
            (2**rel - 1) / math.log2(i + 2) 
            for i, rel in enumerate(relevance_scores[:k])
        )
        
        # Ideal DCG (sorted by relevance, best case)
        ideal_scores = sorted(relevance_scores, reverse=True)[:k]
        idcg = sum(
            (2**rel - 1) / math.log2(i + 2) 
            for i, rel in enumerate(ideal_scores)
        )
        
        ndcg = dcg / idcg if idcg > 0 else 0.0
        logger.debug(f"  📊 NDCG@{k}: {ndcg:.3f} (DCG={dcg:.3f}, IDCG={idcg:.3f})")
        return ndcg
    
    def calculate_rrf_scores(
        self, 
        vector_results: List[Tuple[int, float]], 
        bm25_results: List[Tuple[int, float]], 
        k: int = 60
    ) -> Dict[int, float]:
        """
        Calculate Reciprocal Rank Fusion (RRF) scores
        
        RRF combines rankings from multiple sources (vector + BM25)
        using the formula: RRF(d) = sum(1 / (k + rank(d)))
        
        Args:
            vector_results: List of (doc_id, score) from vector search
            bm25_results: List of (doc_id, score) from BM25 search
            k: Smoothing constant (default 60)
        
        Returns:
            Dictionary of doc_id -> RRF score
        """
        rrf_scores: Dict[int, float] = {}
        
        # Add RRF contribution from vector search
        for rank, (doc_id, _) in enumerate(vector_results):
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0) + 1 / (k + rank + 1)
        
        # Add RRF contribution from BM25 search
        for rank, (doc_id, _) in enumerate(bm25_results):
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0) + 1 / (k + rank + 1)
        
        logger.debug(f"  📊 RRF calculated for {len(rrf_scores)} unique documents")
        return rrf_scores
    
    def calculate_retrieval_metrics(
        self, 
        results: List[Dict[str, Any]],
        vector_scores: Optional[List[float]] = None,
        bm25_scores: Optional[List[float]] = None,
        retrieval_time_ms: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Calculate comprehensive retrieval metrics
        
        Args:
            results: List of retrieval results with 'score' or 'similarity' key
            vector_scores: Optional list of vector similarity scores
            bm25_scores: Optional list of BM25 scores
            retrieval_time_ms: Time taken for retrieval
        
        Returns:
            Dictionary with all retrieval metrics
        """
        # Extract relevance scores from results
        relevance_scores = [
            r.get('score', r.get('similarity', r.get('rrf_score', 0.0))) 
            for r in results
        ]
        
        # Calculate metrics
        mrr = self.calculate_mrr(relevance_scores)
        ndcg = self.calculate_ndcg(relevance_scores)
        
        metrics = {
            "mrr": round(mrr, 4),
            "ndcg": round(ndcg, 4),
            "num_results": len(results),
            "relevance_scores": [round(s, 4) for s in relevance_scores[:10]],  # Top 10
            "retrieval_time_ms": retrieval_time_ms or 0,
        }
        
        # Add individual score types if provided
        if vector_scores:
            metrics["vector_scores"] = [round(s, 4) for s in vector_scores[:10]]
            metrics["avg_vector_score"] = round(sum(vector_scores) / len(vector_scores), 4) if vector_scores else 0
        
        if bm25_scores:
            metrics["bm25_scores"] = [round(s, 4) for s in bm25_scores[:10]]
            metrics["avg_bm25_score"] = round(sum(bm25_scores) / len(bm25_scores), 4) if bm25_scores else 0
        
        # Calculate score distribution stats
        if relevance_scores:
            metrics["score_stats"] = {
                "min": round(min(relevance_scores), 4),
                "max": round(max(relevance_scores), 4),
                "mean": round(sum(relevance_scores) / len(relevance_scores), 4),
            }
        
        self.log("metrics_calculated", {
            "mrr": metrics["mrr"],
            "ndcg": metrics["ndcg"],
            "num_results": metrics["num_results"]
        })
        
        return metrics
    
    # ============ Confidence Estimation ============
    
    def estimate_response_confidence(
        self,
        retrieval_metrics: Dict[str, Any],
        num_sources: int,
        response_length: int,
        intent: Optional[str] = None
    ) -> float:
        """
        Estimate overall confidence in the AI response
        
        Factors considered:
        - RAG retrieval quality (MRR, NDCG)
        - Number of supporting sources
        - Response length (too short = uncertain)
        - Intent type (some intents are easier)
        
        Args:
            retrieval_metrics: Metrics from calculate_retrieval_metrics
            num_sources: Number of RAG sources used
            response_length: Length of generated response in characters
            intent: Detected intent type
        
        Returns:
            Confidence score between 0 and 1
        """
        # Start with retrieval quality
        mrr = retrieval_metrics.get('mrr', 0)
        ndcg = retrieval_metrics.get('ndcg', 0)
        
        # Base confidence from retrieval quality
        confidence = (mrr * 0.4 + ndcg * 0.4) / 0.8  # Normalize to 0-1
        
        # Boost for multiple sources
        if num_sources >= 3:
            confidence = min(confidence + 0.1, 1.0)
        elif num_sources >= 2:
            confidence = min(confidence + 0.05, 1.0)
        elif num_sources == 0:
            confidence *= 0.5  # Significant penalty for no sources
        
        # Penalize very short responses
        if response_length < 50:
            confidence *= 0.8
        elif response_length < 20:
            confidence *= 0.6
        
        # Intent-based adjustments
        easy_intents = ['greeting', 'thank_you']
        hard_intents = ['complaint', 'technical_support']
        
        if intent in easy_intents:
            confidence = min(confidence + 0.1, 1.0)
        elif intent in hard_intents:
            confidence *= 0.9
        
        # Clamp to reasonable range
        confidence = max(0.2, min(0.95, confidence))
        
        self.log("confidence_estimated", {
            "confidence": round(confidence, 3),
            "factors": {
                "mrr": mrr,
                "ndcg": ndcg,
                "num_sources": num_sources,
                "response_length": response_length,
                "intent": intent
            }
        })
        
        return round(confidence, 3)
    
    # ============ Formatting ============
    
    def format_sources(self, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Format RAG chunks into a standardized source format for storage
        
        Args:
            chunks: List of retrieved chunks with their scores
        
        Returns:
            List of formatted source dictionaries
        """
        sources = []
        for chunk in chunks:
            source = {
                "chunk_id": chunk.get('id'),
                "kb_id": chunk.get('kb_id', chunk.get('knowledge_base_id')),
                "kb_title": chunk.get('source_title', 'Unknown'),
                "content_preview": (chunk.get('content', '')[:200] + '...') if len(chunk.get('content', '')) > 200 else chunk.get('content', ''),
                "score": round(chunk.get('score', chunk.get('similarity', chunk.get('rrf_score', 0))), 4),
                "source_type": chunk.get('source_type', 'hybrid'),
                "source_url": chunk.get('source_url', ''),
            }
            sources.append(source)
        
        return sources
    
    def get_summary(self) -> str:
        """
        Get a human-readable summary of the debug session
        
        Returns:
            Formatted string summary
        """
        total_time = self.get_total_time_ms()
        
        lines = [
            f"🔍 RAG Debug Summary",
            f"├─ Total time: {total_time}ms",
            f"├─ Steps: {len(self.logs)}",
        ]
        
        for log in self.logs:
            step = log['step']
            elapsed = log['elapsed_ms']
            lines.append(f"│  ├─ {step}: {elapsed}ms")
        
        lines.append(f"└─ Complete")
        
        return "\n".join(lines)
    
    def print_summary(self):
        """Print the debug summary to the logger"""
        logger.info(self.get_summary())

