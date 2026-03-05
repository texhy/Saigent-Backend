"""
Root view for API information
"""
from django.http import JsonResponse
from django.conf import settings


def api_root(request):
    """
    API root endpoint - provides information about available endpoints
    """
    return JsonResponse({
        'name': 'Saigent Backend API',
        'version': '1.0.0',
        'status': 'running',
        'endpoints': {
            'admin': '/admin/',
            'connectors': {
                'instagram_login': '/connectors/instagram/login/',
                'instagram_callback': '/connectors/instagram/callback/',
                'messenger_login': '/connectors/messenger/login/',
                'messenger_callback': '/connectors/messenger/callback/',
                'connected_accounts': '/connectors/accounts/',
            },
            'messaging': {
                'conversations': '/messaging/conversations/',
                'messages': '/messaging/messages/',
                'send_message': '/messaging/send/',
                'instagram_webhook': '/messaging/webhook/instagram/',
                'messenger_webhook': '/messaging/webhook/messenger/',
            },
            'knowledge': {
                'upload_website': '/knowledge/upload/website/',
                'knowledge_bases': '/knowledge/bases/',
                'search': '/knowledge/search/',
            }
        },
        'docs': 'See README.md or documentation files for API details'
    })

