import requests
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class MessengerService:
    """Service class for Facebook Messenger API interactions"""
    
    GRAPH_VERSION = "v21.0"
    GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"
    
    SCOPES = [
        "pages_show_list",
        "pages_read_engagement",
        "pages_manage_metadata",
        "pages_messaging",
        "business_management",
    ]
    
    def __init__(self):
        self.app_id = settings.FB_APP_ID
        self.app_secret = settings.FB_APP_SECRET
    
    def get_conversations(self, page_id, page_token):
        """Fetch Messenger conversations"""
        logger.info(f"Fetching Messenger conversations for page {page_id}")
        response = requests.get(
            f"{self.GRAPH_BASE}/{page_id}/conversations",
            params={
                "access_token": page_token,
                "limit": 50,
                "fields": "id,updated_time,participants",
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
                "fields": "id,message,from,created_time",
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
        Fetch user information (name) from Graph API.
        
        Args:
            user_id: Facebook user ID (PSID)
            page_token: Page access token
            
        Returns:
            dict with 'name' and 'id' if successful, None otherwise
        """
        try:
            logger.info(f"Fetching user info for Messenger user {user_id}")
            response = requests.get(
                f"{self.GRAPH_BASE}/{user_id}",
                params={
                    "access_token": page_token,
                    "fields": "name,id",
                },
                timeout=10,
            )
            
            if response.status_code == 200:
                user_data = response.json()
                logger.info(f"✅ Retrieved user info: {user_data.get('name', 'Unknown')} ({user_id})")
                return user_data
            else:
                logger.warning(f"Failed to fetch user info for {user_id}: {response.text}")
                return None
        except Exception as e:
            logger.error(f"Error fetching user info for {user_id}: {e}")
            return None
    
    def send_message(self, page_token, recipient_id, text):
        """Send Messenger message"""
        logger.info(f"Sending Messenger message to {recipient_id}")
        url = f"{self.GRAPH_BASE}/me/messages"
        payload = {
            "messaging_type": "RESPONSE",
            "recipient": {"id": recipient_id},
            "message": {"text": text},
        }
        
        response = requests.post(
            url, 
            params={"access_token": page_token}, 
            json=payload, 
            timeout=10
        )
        
        # Handle 24-hour window error
        if not response.ok:
            resp_json = response.json()
            error_code = resp_json.get("error", {}).get("code")
            
            if error_code == 10:  # Outside messaging window
                logger.info("Outside 24-hour window, trying with HUMAN_AGENT tag")
                payload_tag = {
                    "messaging_type": "MESSAGE_TAG",
                    "tag": "HUMAN_AGENT",
                    "recipient": {"id": recipient_id},
                    "message": {"text": text},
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

