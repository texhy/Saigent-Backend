from django.urls import path
from . import views

app_name = 'connectors'

urlpatterns = [
    # Session management
    path('session/init/', views.init_session, name='init-session'),
    
    # Instagram OAuth
    path('instagram/login/', views.instagram_login, name='instagram-login'),
    path('instagram/callback/', views.instagram_callback, name='instagram-callback'),
    
    # Messenger OAuth
    path('messenger/login/', views.messenger_login, name='messenger-login'),
    path('messenger/callback/', views.messenger_callback, name='messenger-callback'),
    
    # Account management
    path('accounts/', views.get_connected_accounts, name='get-connected-accounts'),
    path('accounts/<int:account_id>/disconnect/', views.disconnect_account, name='disconnect-account'),
    path('accounts/<int:account_id>/reconnect/', views.reconnect_account, name='reconnect-account'),
]

