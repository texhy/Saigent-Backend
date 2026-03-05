from sentence_transformers import SentenceTransformer
from django.conf import settings
import logging
import re

logger = logging.getLogger(__name__)


class TextEmbedder:
    """
    Text embedding service using sentence-transformers (FREE - no API keys!)
    
    Uses: all-MiniLM-L6-v2 (384 dimensions)
    - Fast inference
    - Good quality
    - Completely free
    - No rate limits
    """
    
    def __init__(self):
        model_name = settings.EMBEDDING_MODEL
        logger.info(f"📊 Loading embedding model: {model_name}")
        
        # Load sentence-transformers model
        self.model = SentenceTransformer(model_name)
        self.dimensions = self.model.get_sentence_embedding_dimension()
        
        # Chunking settings
        self.chunk_size = 512  # characters (not tokens)
        self.chunk_overlap = 50  # characters
        
        logger.info(f"✅ Embedding model loaded: {model_name} ({self.dimensions} dimensions)")
    
    def chunk_text(self, text, metadata=None):
        """
        Split text into chunks with overlap
        
        Args:
            text: Text to chunk
            metadata: Optional metadata dict
        
        Returns:
            List of chunk dicts with text, metadata, chunk_idx
        """
        if not text or len(text.strip()) == 0:
            logger.warning("⚠️ Empty text provided for chunking")
            return []
        
        try:
            # Clean text
            text = text.strip()
            
            # Split into sentences for better chunking
            sentences = re.split(r'(?<=[.!?])\s+', text)
            
            chunks = []
            current_chunk = ""
            chunk_idx = 0
            
            logger.info(f"📄 Chunking text: {len(text)} characters, {len(sentences)} sentences")
            
            for sentence in sentences:
                # If adding this sentence exceeds chunk size
                if len(current_chunk) + len(sentence) > self.chunk_size and current_chunk:
                    # Save current chunk
                    chunks.append({
                        'text': current_chunk.strip(),
                        'metadata': metadata or {},
                        'char_count': len(current_chunk),
                        'chunk_idx': chunk_idx
                    })
                    chunk_idx += 1
                    
                    # Start new chunk with overlap (last few sentences)
                    overlap_text = current_chunk[-self.chunk_overlap:] if len(current_chunk) > self.chunk_overlap else ""
                    current_chunk = overlap_text + " " + sentence
                else:
                    # Add sentence to current chunk
                    current_chunk += " " + sentence if current_chunk else sentence
            
            # Add final chunk
            if current_chunk.strip():
                chunks.append({
                    'text': current_chunk.strip(),
                    'metadata': metadata or {},
                    'char_count': len(current_chunk),
                    'chunk_idx': chunk_idx
                })
            
            logger.info(f"✅ Created {len(chunks)} chunks")
            return chunks
            
        except Exception as e:
            logger.error(f"❌ Error chunking text: {e}", exc_info=True)
            return []
    
    def embed_chunks(self, chunks):
        """
        Generate embeddings for chunks in batches
        
        Args:
            chunks: List of chunk dicts
        
        Returns:
            List of chunks with 'embedding' field added
        """
        if not chunks:
            return []
        
        try:
            texts = [chunk['text'] for chunk in chunks]
            
            logger.info(f"🔢 Generating embeddings for {len(texts)} chunks")
            
            # Generate embeddings (batch mode is efficient)
            embeddings = self.model.encode(
                texts,
                show_progress_bar=len(texts) > 10,  # Show progress for large batches
                convert_to_numpy=True,
                normalize_embeddings=True  # Better for cosine similarity
            )
            
            # Add embeddings to chunks
            for i, embedding in enumerate(embeddings):
                chunks[i]['embedding'] = embedding.tolist()  # Convert numpy to list for JSON
            
            logger.info(f"✅ Generated {len(chunks)} embeddings ({self.dimensions}D)")
            return chunks
            
        except Exception as e:
            logger.error(f"❌ Error generating embeddings: {e}", exc_info=True)
            raise
    
    def embed_text(self, text):
        """
        Generate embedding for a single text
        
        Args:
            text: Text to embed
        
        Returns:
            List of floats (embedding vector)
        """
        try:
            embedding = self.model.encode(
                text,
                convert_to_numpy=True,
                normalize_embeddings=True
            )
            return embedding.tolist()
        except Exception as e:
            logger.error(f"❌ Error generating embedding: {e}", exc_info=True)
            raise
    
    def estimate_cost(self, text):
        """
        Estimate cost of embedding text
        
        Returns:
            Dict with character count and cost (FREE!)
        """
        return {
            'characters': len(text),
            'estimated_cost_usd': 0.0,  # FREE!
            'model': settings.EMBEDDING_MODEL,
            'dimensions': self.dimensions
        }
