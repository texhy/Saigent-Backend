import requests
import urllib.parse
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class InstagramService:
    """Service class for Instagram Business API interactions"""
    
    GRAPH_VERSION = "v21.0"
    GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
    
    SCOPES = [
        "pages_show_list",
        "pages_read_engagement",
        "pages_manage_metadata",
        "pages_messaging",
        "instagram_basic",
        "instagram_manage_messages",
        "business_management",
    ]
    
    def __init__(self):
        self.app_id = settings.FB_APP_ID
        self.app_secret = settings.FB_APP_SECRET
        self.redirect_uri = settings.FB_REDIRECT_URI
    
    def get_auth_url(self, state):
        """Generate Instagram OAuth URL"""
        scope_str = ",".join(self.SCOPES)
        params = {
            "client_id": self.app_id,
            "redirect_uri": self.redirect_uri,
            "scope": scope_str,
            "response_type": "code",
            "state": state,
        }
        auth_url = f"https://www.facebook.com/{self.GRAPH_VERSION}/dialog/oauth?" + urllib.parse.urlencode(params)
        logger.info(f"Generated Instagram OAuth URL for state: {state}")
        return auth_url
    
    def exchange_code_for_token(self, code):
        """Exchange authorization code for access token"""
        logger.info("Exchanging authorization code for access token")
        response = requests.get(
            f"{self.GRAPH_BASE}/oauth/access_token",
            params={
                "client_id": self.app_id,
                "client_secret": self.app_secret,
                "redirect_uri": self.redirect_uri,
                "code": code,
            },
            timeout=10,
        )
        
        if response.status_code != 200:
            logger.error(f"Token exchange failed: {response.text}")
            raise Exception(f"Token exchange failed: {response.text}")
        
        logger.info("Successfully exchanged code for token")
        return response.json()
    
    def get_user_pages(self, access_token):
        """Fetch user's Facebook pages with Instagram accounts"""
        logger.info("Fetching user pages with Instagram accounts")
        response = requests.get(
            f"{self.GRAPH_BASE}/me/accounts",
            params={
                "access_token": access_token,
                "fields": "id,name,access_token,instagram_business_account{id,username}",
            },
            timeout=10,
        )
        response.raise_for_status()
        pages = response.json().get("data", [])
        logger.info(f"Found {len(pages)} pages")
        
        # For each Instagram account, fetch the user_id (Professional Account ID)
        # This is the ID that webhooks send in recipient.id
        for page in pages:
            ig_account = page.get('instagram_business_account')
            if ig_account:
                ig_id = ig_account.get('id')
                if ig_id:
                    try:
                        # Fetch Instagram account details including user_id
                        ig_response = requests.get(
                            f"https://graph.instagram.com/{ig_id}",
                            params={
                                "fields": "id,username,account_type,user_id",
                                "access_token": page.get('access_token'),
                            },
                            timeout=10,
                        )
                        if ig_response.status_code == 200:
                            ig_data = ig_response.json()
                            # Store both IDs: id (app-scoped) and user_id (professional account ID)
                            ig_account['id'] = ig_data.get('id')  # App-scoped ID
                            ig_account['user_id'] = ig_data.get('user_id')  # Professional Account ID (for webhooks)
                            ig_account['username'] = ig_data.get('username')
                            logger.info(f"Fetched Instagram user_id for {ig_data.get('username')}: {ig_data.get('user_id')}")
                        else:
                            logger.warning(f"Failed to fetch Instagram user_id for {ig_id}: {ig_response.text}")
                    except Exception as e:
                        logger.warning(f"Error fetching Instagram user_id for {ig_id}: {e}")
        
        return pages
    
    def get_instagram_conversations(self, page_id, page_token):
        """Fetch Instagram conversations for a page"""
        logger.info(f"Fetching Instagram conversations for page {page_id}")
        response = requests.get(
            f"{self.GRAPH_BASE}/{page_id}/conversations",
            params={
                "access_token": page_token,
                "platform": "instagram",
                "limit": 50,
                "fields": "id,updated_time,participants{id,name,username}",
            },
            timeout=10,
        )
        
        if response.status_code != 200:
            logger.error(f"Failed to fetch conversations: {response.text}")
            raise Exception(f"Failed to fetch conversations: {response.text}")
        
        conversations = response.json().get("data", [])
        logger.info(f"Found {len(conversations)} conversations")
        return conversations
    
    def get_conversation_messages(self, conversation_id, page_token):
        """Fetch messages for a conversation"""
        logger.info(f"Fetching messages for conversation {conversation_id}")
        response = requests.get(
            f"{self.GRAPH_BASE}/{conversation_id}/messages",
            params={
                "access_token": page_token,
                "limit": 50,
                "fields": "id,message,from{id,name,username},created_time",
            },
            timeout=10,
        )
        
        if response.status_code == 200:
            messages = response.json().get("data", [])
            logger.info(f"Found {len(messages)} messages")
            return messages
        else:
            logger.warning(f"Failed to fetch messages: {response.text}")
            return []
    
    def get_user_info(self, user_id, page_token):
        """
        Fetch user information (name, username) from Graph API for Instagram.
        
        Note: Instagram Graph API may not always return user names due to privacy.
        We try to get it from conversation participants instead.
        
        Args:
            user_id: Instagram user ID (PSID)
            page_token: Page access token
            
        Returns:
            dict with 'name', 'username', and 'id' if successful, None otherwise
        """
        try:
            logger.info(f"Fetching user info for Instagram user {user_id}")
            # Try to get user info directly (may not work for all Instagram users)
            response = requests.get(
                f"{self.GRAPH_BASE}/{user_id}",
                params={
                    "access_token": page_token,
                    "fields": "name,username,id",
                },
                timeout=10,
            )
            
            if response.status_code == 200:
                user_data = response.json()
                logger.info(f"✅ Retrieved Instagram user info: {user_data.get('name') or user_data.get('username', 'Unknown')} ({user_id})")
                return user_data
            else:
                # Instagram API often doesn't allow direct user lookup
                logger.debug(f"Direct user lookup failed for {user_id} (this is normal for Instagram): {response.text}")
                return None
        except Exception as e:
            logger.debug(f"Error fetching Instagram user info for {user_id}: {e}")
            return None
    
    def send_message(self, page_id, recipient_id, text, page_token):
        """Send Instagram message"""
        logger.info(f"Sending Instagram message from page {page_id} to {recipient_id}")
        url = f"{self.GRAPH_BASE}/{page_id}/messages"
        payload = {
            "recipient": {"id": recipient_id},
            "message": {"text": text},
            "messaging_type": "RESPONSE",
        }
        
        response = requests.post(
            url, 
            params={"access_token": page_token}, 
            json=payload, 
            timeout=10
        )
        
        # Handle 24-hour window error with HUMAN_AGENT tag
        if not response.ok:
            resp_json = response.json()
            error_code = resp_json.get("error", {}).get("code")
            
            if error_code == 10:  # Outside messaging window
                logger.info("Outside 24-hour window, trying with HUMAN_AGENT tag")
                payload_tag = {
                    "recipient": {"id": recipient_id},
                    "message": {"text": text},
                    "messaging_type": "MESSAGE_TAG",
                    "tag": "HUMAN_AGENT",
                }
                
                response = requests.post(
                    url, 
                    params={"access_token": page_token}, 
                    json=payload_tag, 
                    timeout=10
                )
        
        if response.ok:
            logger.info("Message sent successfully")
        else:
            logger.error(f"Failed to send message: {response.text}")
        
        return response.json()

