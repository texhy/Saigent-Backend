from celery import shared_task
from django.utils import timezone
from .models import KnowledgeBase, KnowledgeChunk
from .services.scraper import WebsiteScraper
from .services.embedder import TextEmbedder
import logging

logger = logging.getLogger(__name__)


@shared_task
def process_website_upload(kb_id, url, max_pages=50):
    """Process website scraping and embedding"""
    try:
        kb = KnowledgeBase.objects.get(id=kb_id)
        
        logger.info(f"🚀 Starting website processing for KB {kb_id}: {url}")
        
        # Scrape website
        scraper = WebsiteScraper(url, max_pages=max_pages)
        pages = scraper.scrape()
        
        if not pages:
            logger.warning(f"⚠️ No pages scraped from {url}")
            kb.status = 'failed'
            kb.error_message = 'No pages could be scraped from the website'
            kb.save()
            return
        
        logger.info(f"✅ Scraped {len(pages)} pages from {url}")
        
        # Update title from first page
        if pages:
            kb.source_title = pages[0].get('title', url)
            kb.save()
        
        # Process each page
        embedder = TextEmbedder()
        total_chunks = 0
        
        for page_idx, page in enumerate(pages):
            logger.info(f"📄 Processing page {page_idx + 1}/{len(pages)}: {page['url']}")
            
            # Chunk text
            chunks = embedder.chunk_text(
                page['content'],
                metadata={
                    'url': page['url'],
                    'title': page['title'],
                    'description': page.get('description', ''),
                    'word_count': page.get('word_count', 0)
                }
            )
            
            if not chunks:
                logger.warning(f"⚠️ No chunks generated for {page['url']}")
                continue
            
            # Generate embeddings in batches
            try:
                chunks_with_embeddings = embedder.embed_chunks(chunks)
            except Exception as e:
                logger.error(f"❌ Error generating embeddings for {page['url']}: {e}")
                continue
            
            # Save to database
            for chunk in chunks_with_embeddings:
                try:
                    KnowledgeChunk.objects.create(
                        knowledge_base=kb,
                        chunk_index=total_chunks,
                        content=chunk['text'],
                        embedding=chunk['embedding'],
                        metadata=chunk['metadata']
                    )
                    total_chunks += 1
                except Exception as e:
                    logger.error(f"❌ Error saving chunk: {e}")
                    continue
            
            logger.info(f"✅ Saved {len(chunks_with_embeddings)} chunks from page {page_idx + 1}")
        
        # Update knowledge base status
        kb.status = 'ready'
        kb.total_chunks = total_chunks
        kb.save()
        
        logger.info(f"🎉 Successfully processed {total_chunks} chunks for KB {kb_id}")
        
    except KnowledgeBase.DoesNotExist:
        logger.error(f"❌ Knowledge base {kb_id} not found")
    except Exception as e:
        logger.error(f"❌ Error processing website {url}: {e}", exc_info=True)
        try:
            kb = KnowledgeBase.objects.get(id=kb_id)
            kb.status = 'failed'
            kb.error_message = str(e)
            kb.save()
        except:
            pass


@shared_task
def reprocess_failed_knowledge_bases():
    """Retry processing failed knowledge bases (periodic task)"""
    failed_kbs = KnowledgeBase.objects.filter(status='failed')
    
    logger.info(f"🔄 Found {failed_kbs.count()} failed knowledge bases to retry")
    
    for kb in failed_kbs:
        # Only retry if failure was recent (within 24 hours)
        hours_since_creation = (timezone.now() - kb.created_at).total_seconds() / 3600
        if hours_since_creation < 24:
            logger.info(f"🔄 Retrying KB {kb.id}: {kb.source_url}")
            kb.status = 'processing'
            kb.error_message = None
            kb.save()
            
            process_website_upload.delay(kb.id, kb.source_url)


@shared_task
def cleanup_old_knowledge_bases():
    """Clean up old knowledge bases (run weekly)"""
    from datetime import timedelta
    
    cutoff_date = timezone.now() - timedelta(days=30)
    
    old_kbs = KnowledgeBase.objects.filter(created_at__lt=cutoff_date)
    count = old_kbs.count()
    
    logger.info(f"🧹 Cleaning up {count} knowledge bases older than 30 days")
    
    old_kbs.delete()
    
    return count


@shared_task
def process_document_upload(kb_id, file_path):
    """Process document upload - parse, chunk, and embed.
    
    Args:
        kb_id: Knowledge base ID
        file_path: Path to the uploaded document
    """
    from .services.document_parser import DocumentParser
    import os
    
    try:
        kb = KnowledgeBase.objects.get(id=kb_id)
        
        logger.info(f"🚀 Starting document processing for KB {kb_id}: {file_path}")
        
        # Parse document
        parser = DocumentParser()
        
        try:
            text_content = parser.parse(file_path)
        except Exception as e:
            logger.error(f"❌ Failed to parse document: {e}")
            kb.status = 'failed'
            kb.error_message = f"Failed to parse document: {e}"
            kb.save()
            return
        
        if not text_content or len(text_content.strip()) < 50:
            logger.warning(f"⚠️ Document has insufficient content: {len(text_content) if text_content else 0} chars")
            kb.status = 'failed'
            kb.error_message = 'Document has insufficient text content'
            kb.save()
            return
        
        logger.info(f"✅ Parsed document: {len(text_content)} characters extracted")
        
        # Chunk text
        embedder = TextEmbedder()
        
        chunks = embedder.chunk_text(
            text_content,
            metadata={
                'source': kb.source_title,
                'type': 'document',
                'file_path': file_path
            }
        )
        
        if not chunks:
            logger.warning(f"⚠️ No chunks generated from document")
            kb.status = 'failed'
            kb.error_message = 'Could not generate text chunks from document'
            kb.save()
            return
        
        logger.info(f"✅ Generated {len(chunks)} chunks from document")
        
        # Generate embeddings
        try:
            chunks_with_embeddings = embedder.embed_chunks(chunks)
        except Exception as e:
            logger.error(f"❌ Error generating embeddings: {e}")
            kb.status = 'failed'
            kb.error_message = f"Failed to generate embeddings: {e}"
            kb.save()
            return
        
        # Save chunks to database
        total_chunks = 0
        for chunk in chunks_with_embeddings:
            try:
                KnowledgeChunk.objects.create(
                    knowledge_base=kb,
                    chunk_index=total_chunks,
                    content=chunk['text'],
                    embedding=chunk['embedding'],
                    metadata=chunk['metadata']
                )
                total_chunks += 1
            except Exception as e:
                logger.error(f"❌ Error saving chunk {total_chunks}: {e}")
                continue
        
        # Update knowledge base status
        kb.status = 'ready'
        kb.total_chunks = total_chunks
        kb.save()
        
        logger.info(f"🎉 Successfully processed document for KB {kb_id}: {total_chunks} chunks")
        
        # Clean up uploaded file (optional - comment out to keep files)
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"🗑️ Cleaned up uploaded file: {file_path}")
        except Exception as e:
            logger.warning(f"⚠️ Could not delete uploaded file: {e}")
        
    except KnowledgeBase.DoesNotExist:
        logger.error(f"❌ Knowledge base {kb_id} not found")
    except Exception as e:
        logger.error(f"❌ Error processing document: {e}", exc_info=True)
        try:
            kb = KnowledgeBase.objects.get(id=kb_id)
            kb.status = 'failed'
            kb.error_message = str(e)
            kb.save()
        except:
            pass

