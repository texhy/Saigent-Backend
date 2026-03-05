from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework import status
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from django.conf import settings
from .models import KnowledgeBase, KnowledgeChunk
from .serializers import KnowledgeBaseSerializer, KnowledgeChunkSerializer
from .tasks import process_website_upload, process_document_upload
from .services.retriever import RAGRetriever
from .services.document_parser import get_supported_extensions, SUPPORTED_EXTENSIONS, MAX_FILE_SIZE
import logging
import os

logger = logging.getLogger(__name__)


@api_view(['POST'])
def upload_website(request):
    """Upload website URL for RAG processing"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    url = request.data.get('url')
    max_pages = request.data.get('max_pages', 50)
    
    if not url:
        return Response({"error": "URL is required"}, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate URL
    if not url.startswith('http://') and not url.startswith('https://'):
        return Response({"error": "URL must start with http:// or https://"}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # Create knowledge base entry
        kb = KnowledgeBase.objects.create(
            session_id=session_id,
            source_type='website',
            source_url=url,
            source_title=url,
            status='processing'
        )
        
        # Process website asynchronously
        process_website_upload.delay(kb.id, url, max_pages)
        
        logger.info(f"🌐 Website upload initiated: {url} (KB ID: {kb.id})")
        
        return Response({
            "knowledge_base_id": kb.id,
            "status": "processing",
            "message": "Website is being processed. This may take a few minutes."
        }, status=status.HTTP_202_ACCEPTED)
        
    except Exception as e:
        logger.error(f"❌ Error initiating website upload: {e}", exc_info=True)
        return Response({
            "error": "Failed to initiate website processing",
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@parser_classes([MultiPartParser, FormParser])
def upload_document(request):
    """Upload document file for RAG processing.
    
    Supported formats: PDF, DOCX, DOC, TXT, MD, CSV
    Max file size: 10MB
    """
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    # Get uploaded file
    file = request.FILES.get('file')
    if not file:
        return Response({"error": "No file provided"}, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate file extension
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        return Response({
            "error": f"File type '{ext}' not supported",
            "supported_types": list(SUPPORTED_EXTENSIONS.keys())
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # Validate file size
    if file.size > MAX_FILE_SIZE:
        return Response({
            "error": f"File too large: {file.size / (1024*1024):.1f}MB",
            "max_size_mb": MAX_FILE_SIZE / (1024 * 1024)
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # Create uploads directory if needed
        upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads', session_id)
        os.makedirs(upload_dir, exist_ok=True)
        
        # Save file with unique name to avoid conflicts
        import uuid
        unique_filename = f"{uuid.uuid4().hex[:8]}_{file.name}"
        file_path = os.path.join(upload_dir, unique_filename)
        
        # Write file to disk
        with open(file_path, 'wb+') as destination:
            for chunk in file.chunks():
                destination.write(chunk)
        
        logger.info(f"📄 File uploaded: {file.name} -> {file_path}")
        
        # Create knowledge base entry
        kb = KnowledgeBase.objects.create(
            session_id=session_id,
            source_type='document',
            source_url=file_path,  # Store local path
            source_title=file.name,
            status='processing'
        )
        
        # Process document asynchronously
        process_document_upload.delay(kb.id, file_path)
        
        logger.info(f"📄 Document upload initiated: {file.name} (KB ID: {kb.id})")
        
        return Response({
            "knowledge_base_id": kb.id,
            "filename": file.name,
            "size_mb": round(file.size / (1024 * 1024), 2),
            "status": "processing",
            "message": "Document is being processed. This may take a few minutes."
        }, status=status.HTTP_202_ACCEPTED)
        
    except Exception as e:
        logger.error(f"❌ Error uploading document: {e}", exc_info=True)
        return Response({
            "error": "Failed to upload document",
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_supported_file_types(request):
    """Get list of supported file types for document upload."""
    return Response({
        "supported_extensions": list(SUPPORTED_EXTENSIONS.keys()),
        "supported_mime_types": list(SUPPORTED_EXTENSIONS.values()),
        "max_file_size_mb": MAX_FILE_SIZE / (1024 * 1024)
    })


@api_view(['GET'])
def get_knowledge_bases(request):
    """Get all knowledge bases for current session"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    kbs = KnowledgeBase.objects.filter(
        session_id=session_id
    ).order_by('-created_at')
    
    serializer = KnowledgeBaseSerializer(kbs, many=True)
    
    logger.info(f"📚 Retrieved {len(kbs)} knowledge bases for session {session_id}")
    return Response({
        "knowledge_bases": serializer.data,
        "count": len(kbs)
    })


@api_view(['GET'])
def get_knowledge_base(request, kb_id):
    """Get details of a specific knowledge base"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    try:
        kb = KnowledgeBase.objects.get(id=kb_id, session_id=session_id)
        serializer = KnowledgeBaseSerializer(kb)
        
        # Get sample chunks
        sample_chunks = kb.chunks.all()[:5]
        chunks_serializer = KnowledgeChunkSerializer(sample_chunks, many=True)
        
        return Response({
            "knowledge_base": serializer.data,
            "sample_chunks": chunks_serializer.data
        })
        
    except KnowledgeBase.DoesNotExist:
        logger.warning(f"⚠️ Knowledge base {kb_id} not found for session {session_id}")
        return Response({"error": "Knowledge base not found"}, status=status.HTTP_404_NOT_FOUND)


@api_view(['DELETE'])
def delete_knowledge_base(request, kb_id):
    """Delete a knowledge base and all its chunks"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    try:
        kb = KnowledgeBase.objects.get(id=kb_id, session_id=session_id)
        kb_title = kb.source_title
        kb.delete()
        
        logger.info(f"🗑️ Deleted knowledge base: {kb_title}")
        return Response({"message": "Knowledge base deleted successfully"})
        
    except KnowledgeBase.DoesNotExist:
        logger.warning(f"⚠️ Knowledge base {kb_id} not found for session {session_id}")
        return Response({"error": "Knowledge base not found"}, status=status.HTTP_404_NOT_FOUND)


@api_view(['POST'])
def test_retrieval(request):
    """Test RAG retrieval with a query"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    query = request.data.get('query')
    top_k = request.data.get('top_k', 5)
    
    if not query:
        return Response({"error": "Query is required"}, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        retriever = RAGRetriever(session_id)
        results = retriever.retrieve_hybrid(query, top_k=top_k)
        
        logger.info(f"🔍 Test retrieval for query: '{query}' - Found {len(results)} results")
        
        return Response({
            "query": query,
            "results": results,
            "count": len(results)
        })
        
    except Exception as e:
        logger.error(f"❌ Error in test retrieval: {e}", exc_info=True)
        return Response({
            "error": "Retrieval failed",
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def get_knowledge_stats(request):
    """Get statistics about knowledge base"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    try:
        total_bases = KnowledgeBase.objects.filter(session_id=session_id).count()
        ready_bases = KnowledgeBase.objects.filter(session_id=session_id, status='ready').count()
        processing_bases = KnowledgeBase.objects.filter(session_id=session_id, status='processing').count()
        failed_bases = KnowledgeBase.objects.filter(session_id=session_id, status='failed').count()
        
        total_chunks = KnowledgeChunk.objects.filter(
            knowledge_base__session_id=session_id
        ).count()
        
        return Response({
            "total_knowledge_bases": total_bases,
            "ready": ready_bases,
            "processing": processing_bases,
            "failed": failed_bases,
            "total_chunks": total_chunks
        })
        
    except Exception as e:
        logger.error(f"❌ Error getting knowledge stats: {e}", exc_info=True)
        return Response({
            "error": "Failed to get statistics",
            "details": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
