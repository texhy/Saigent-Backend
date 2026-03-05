from django.urls import path
from . import views

app_name = 'knowledge'

urlpatterns = [
    # Knowledge base management
    path('upload/website/', views.upload_website, name='upload-website'),
    path('upload/document/', views.upload_document, name='upload-document'),
    path('supported-types/', views.get_supported_file_types, name='supported-file-types'),
    path('bases/', views.get_knowledge_bases, name='get-knowledge-bases'),
    path('bases/<int:kb_id>/', views.get_knowledge_base, name='get-knowledge-base'),
    path('bases/<int:kb_id>/delete/', views.delete_knowledge_base, name='delete-knowledge-base'),
    
    # RAG functionality
    path('test-retrieval/', views.test_retrieval, name='test-retrieval'),
    path('stats/', views.get_knowledge_stats, name='get-knowledge-stats'),
]

