from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import redirect
from django.conf import settings
from .services.instagram_service import InstagramService
from .services.messenger_service import MessengerService
from .models import ConnectedAccount
import uuid
import logging

logger = logging.getLogger(__name__)


@api_view(['GET'])
def instagram_login(request):
    """Initiate Instagram OAuth flow"""
    session_id = request.session.get('session_id')
    if not session_id:
        session_id = str(uuid.uuid4())
        request.session['session_id'] = session_id
        logger.info(f"Created new session: {session_id}")
    
    state = f"instagram_{session_id}"
    instagram_service = InstagramService()
    auth_url = instagram_service.get_auth_url(state)
    
    logger.info(f"Redirecting to Instagram OAuth for session {session_id}")
    return redirect(auth_url)


@api_view(['GET'])
def instagram_callback(request):
    """Handle OAuth callback - routes to Instagram or Messenger based on state"""
    code = request.GET.get('code')
    error = request.GET.get('error')
    state = request.GET.get('state', '')
    
    # Check state to determine if this is Messenger or Instagram
    if state.startswith('messenger_'):
        logger.info(f"Routing to Messenger callback based on state: {state}")
        return _handle_messenger_callback(request, code, error, state)
    
    # Default: Instagram callback
    logger.info(f"Handling Instagram callback with state: {state}")
    return _handle_instagram_callback(request, code, error, state)


def _handle_instagram_callback(request, code, error, state):
    """Handle Instagram OAuth callback"""
    if error:
        error_desc = request.GET.get('error_description', 'Unknown error')
        logger.error(f"Instagram OAuth error: {error} - {error_desc}")
        frontend_url = f"{settings.FRONTEND_URL}?error=instagram_oauth_failed&message={error_desc}"
        return redirect(frontend_url)
    
    if not code:
        logger.error("No authorization code received")
        frontend_url = f"{settings.FRONTEND_URL}?error=no_code"
        return redirect(frontend_url)
    
    instagram_service = InstagramService()
    
    try:
        # Exchange code for token
        logger.info("Exchanging code for Instagram token")
        token_data = instagram_service.exchange_code_for_token(code)
        user_token = token_data.get('access_token')
        
        # Get pages with Instagram accounts
        pages = instagram_service.get_user_pages(user_token)
        
        session_id = request.session.get('session_id')
        if not session_id:
            # Try to extract from state
            if state.startswith('instagram_'):
                session_id = state.replace('instagram_', '')
            else:
                session_id = str(uuid.uuid4())
            request.session['session_id'] = session_id
        
        saved_accounts = []
        
        # Save each Instagram account
        for page in pages:
            ig_account = page.get('instagram_business_account')
            if not ig_account:
                logger.info(f"Page {page['name']} has no Instagram account")
                continue
            
            # Get both IDs: id (app-scoped) and user_id (professional account ID)
            # NOTE: Instagram webhooks send recipient.id as the Facebook Page ID (page['id']), NOT the Instagram user_id
            # So we store page_id for webhook matching, and user_id for reference/debugging
            ig_app_scoped_id = ig_account.get('id')
            ig_user_id = ig_account.get('user_id')  # Professional Account ID (stored for reference, not used for webhook matching)
            page_id = page['id']  # Facebook Page ID - this is what webhooks send as recipient.id
            
            logger.info(f"Instagram account - Page ID: {page_id}, App-scoped IG ID: {ig_app_scoped_id}, User ID: {ig_user_id}")
            
            account, created = ConnectedAccount.objects.update_or_create(
                page_id=page_id,
                platform='instagram',
                defaults={
                    'session_id': session_id,
                    'page_name': page['name'],
                    'page_id': page_id,  # Explicitly set page_id (this is what webhooks use)
                    'instagram_id': ig_app_scoped_id,  # App-scoped Instagram ID
                    'instagram_user_id': ig_user_id,  # Professional Account ID (stored for reference)
                    'instagram_username': ig_account.get('username'),
                    'status': 'active',
                }
            )
            account.set_access_token(page['access_token'])
            account.save()
            
            saved_accounts.append({
                'id': account.id,
                'page_name': page['name'],
                'instagram_username': ig_account.get('username'),
            })
            
            action = "Created" if created else "Updated"
            logger.info(f"{action} Instagram account: {ig_account.get('username')} (user_id: {ig_user_id})")
        
        if not saved_accounts:
            logger.warning("No Instagram Business accounts found")
            frontend_url = f"{settings.FRONTEND_URL}?error=no_instagram_accounts"
            return redirect(frontend_url)
        
        # Redirect to frontend with success
        frontend_url = f"{settings.FRONTEND_URL}?instagram_connected=true"
        logger.info(f"Instagram connection successful, redirecting to {frontend_url}")
        return redirect(frontend_url)
        
    except Exception as e:
        logger.error(f"Instagram connection error: {str(e)}", exc_info=True)
        frontend_url = f"{settings.FRONTEND_URL}?error=instagram_connection_failed"
        return redirect(frontend_url)


def _handle_messenger_callback(request, code, error, state):
    """Handle Messenger OAuth callback"""
    if error:
        error_desc = request.GET.get('error_description', 'Unknown error')
        logger.error(f"Messenger OAuth error: {error} - {error_desc}")
        frontend_url = f"{settings.FRONTEND_URL}?error=messenger_oauth_failed&message={error_desc}"
        return redirect(frontend_url)
    
    if not code:
        logger.error("No authorization code received for Messenger")
        frontend_url = f"{settings.FRONTEND_URL}?error=no_code"
        return redirect(frontend_url)
    
    instagram_service = InstagramService()
    
    try:
        # Exchange code for token
        logger.info("Exchanging code for Messenger token")
        token_data = instagram_service.exchange_code_for_token(code)
        user_token = token_data.get('access_token')
        
        # Get pages
        pages = instagram_service.get_user_pages(user_token)
        
        session_id = request.session.get('session_id')
        if not session_id:
            # Extract from state
            session_id = state.replace('messenger_', '')
            request.session['session_id'] = session_id
        
        saved_accounts = []
        
        # Save each Messenger page
        for page in pages:
            account, created = ConnectedAccount.objects.update_or_create(
                page_id=page['id'],
                platform='messenger',
                defaults={
                    'session_id': session_id,
                    'page_name': page['name'],
                    'status': 'active',
                }
            )
            account.set_access_token(page['access_token'])
            account.save()
            
            saved_accounts.append({
                'id': account.id,
                'page_name': page['name'],
            })
            
            action = "Created" if created else "Updated"
            logger.info(f"{action} Messenger account: {page['name']}")
        
        if not saved_accounts:
            logger.warning("No Facebook Pages found for Messenger")
            frontend_url = f"{settings.FRONTEND_URL}?error=no_pages"
            return redirect(frontend_url)
        
        # Redirect to frontend with success
        frontend_url = f"{settings.FRONTEND_URL}?messenger_connected=true"
        logger.info(f"Messenger connection successful, redirecting to {frontend_url}")
        return redirect(frontend_url)
        
    except Exception as e:
        logger.error(f"Messenger connection error: {str(e)}", exc_info=True)
        frontend_url = f"{settings.FRONTEND_URL}?error=messenger_connection_failed"
        return redirect(frontend_url)


@api_view(['GET'])
def messenger_login(request):
    """Initiate Messenger OAuth flow"""
    session_id = request.session.get('session_id')
    if not session_id:
        session_id = str(uuid.uuid4())
        request.session['session_id'] = session_id
        logger.info(f"Created new session: {session_id}")
    
    state = f"messenger_{session_id}"
    instagram_service = InstagramService()  # Same service, different scopes handled in settings
    auth_url = instagram_service.get_auth_url(state)
    
    logger.info(f"Redirecting to Messenger OAuth for session {session_id}")
    return redirect(auth_url)


@api_view(['GET'])
def messenger_callback(request):
    """Handle Messenger OAuth callback (redirects to main callback)
    
    Note: This is kept for backwards compatibility. The main instagram_callback
    now handles both Instagram and Messenger based on the state parameter.
    """
    code = request.GET.get('code')
    error = request.GET.get('error')
    state = request.GET.get('state', 'messenger_unknown')
    
    logger.info(f"Messenger callback received, routing to main handler with state: {state}")
    return _handle_messenger_callback(request, code, error, state)


@api_view(['GET'])
def get_connected_accounts(request):
    """Get all connected accounts for current session"""
    session_id = request.session.get('session_id')
    if not session_id:
        return Response({"accounts": []})
    
    accounts = ConnectedAccount.objects.filter(
        session_id=session_id,
        status='active'
    ).values(
        'id', 'platform', 'page_name', 'instagram_username', 'created_at', 'page_id', 'instagram_id'
    ).order_by('-created_at')
    
    logger.info(f"Retrieved {len(accounts)} accounts for session {session_id}")
    return Response({"accounts": list(accounts)})


@api_view(['POST'])
def disconnect_account(request, account_id):
    """Disconnect a channel"""
    session_id = request.session.get('session_id')
    
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    try:
        account = ConnectedAccount.objects.get(
            id=account_id,
            session_id=session_id
        )
        account.status = 'disconnected'
        account.save()
        
        logger.info(f"Disconnected account {account_id} for session {session_id}")
        return Response({"message": "Account disconnected successfully"})
    except ConnectedAccount.DoesNotExist:
        logger.warning(f"Account {account_id} not found for session {session_id}")
        return Response({"error": "Account not found"}, status=status.HTTP_404_NOT_FOUND)


@api_view(['POST'])
def reconnect_account(request, account_id):
    """Reconnect a disconnected channel"""
    session_id = request.session.get('session_id')
    
    if not session_id:
        return Response({"error": "No session found"}, status=status.HTTP_401_UNAUTHORIZED)
    
    try:
        account = ConnectedAccount.objects.get(
            id=account_id,
            session_id=session_id
        )
        account.status = 'active'
        account.save()
        
        logger.info(f"Reconnected account {account_id} for session {session_id}")
        return Response({"message": "Account reconnected successfully"})
    except ConnectedAccount.DoesNotExist:
        logger.warning(f"Account {account_id} not found for session {session_id}")
        return Response({"error": "Account not found"}, status=status.HTTP_404_NOT_FOUND)


@api_view(['POST', 'GET'])
def init_session(request):
    """Initialize or retrieve session for frontend.
    
    This endpoint creates a new session if one doesn't exist,
    or returns the existing session status. Used by frontend
    to ensure a valid session before making other API calls.
    """
    session_id = request.session.get('session_id')
    
    if not session_id:
        session_id = str(uuid.uuid4())
        request.session['session_id'] = session_id
        logger.info(f"🆕 Created new session: {session_id}")
        created = True
    else:
        logger.info(f"📋 Existing session found: {session_id}")
        created = False
    
    # Get connected accounts count
    accounts_count = ConnectedAccount.objects.filter(
        session_id=session_id,
        status='active'
    ).count()
    
    # Get knowledge bases count
    from knowledge.models import KnowledgeBase
    kb_total = KnowledgeBase.objects.filter(session_id=session_id).count()
    kb_ready = KnowledgeBase.objects.filter(session_id=session_id, status='ready').count()
    
    return Response({
        "session_id": session_id,
        "created": created,
        "has_connected_channels": accounts_count > 0,
        "has_knowledge_base": kb_ready > 0,
        "connected_channels_count": accounts_count,
        "knowledge_bases_count": kb_total,
        "knowledge_bases_ready": kb_ready
    })
