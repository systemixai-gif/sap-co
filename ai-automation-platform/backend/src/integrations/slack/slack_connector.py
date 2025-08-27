import os
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from urllib.parse import urlencode
import json

from ..base.integration_base import OAuthIntegration, AuthenticationError, APIError

class SlackConnector(OAuthIntegration):
    """Slack team communication and automation integration connector"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.team_id = None
        self.user_id = None
        self.bot_user_id = None
        
    def _get_base_url(self) -> str:
        """Get Slack API base URL"""
        return "https://slack.com/api"
    
    def get_required_config_keys(self) -> List[str]:
        """Required configuration keys for Slack"""
        return ['client_id', 'client_secret']
    
    def get_oauth_url(self, redirect_uri: str, state: str = None) -> str:
        """Get Slack OAuth authorization URL"""
        scopes = [
            'channels:read',
            'channels:write',
            'chat:write',
            'chat:write.public',
            'users:read',
            'users:read.email',
            'files:read',
            'files:write',
            'groups:read',
            'groups:write',
            'im:read',
            'im:write',
            'mpim:read',
            'mpim:write',
            'reactions:read',
            'reactions:write',
            'team:read',
            'usergroups:read',
            'usergroups:write',
            'workflow.steps:execute'
        ]
        
        params = {
            'client_id': self.config['client_id'],
            'scope': ' '.join(scopes),
            'redirect_uri': redirect_uri
        }
        
        if state:
            params['state'] = state
        
        return f"https://slack.com/oauth/v2/authorize?{urlencode(params)}"
    
    def exchange_code_for_token(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        """Exchange authorization code for access token"""
        token_url = "https://slack.com/api/oauth.v2.access"
        
        data = {
            'client_id': self.config['client_id'],
            'client_secret': self.config['client_secret'],
            'code': code,
            'redirect_uri': redirect_uri
        }
        
        try:
            response = self.session.post(token_url, data=data)
            response.raise_for_status()
            
            token_data = response.json()
            
            if not token_data.get('ok'):
                raise AuthenticationError(f"OAuth error: {token_data.get('error', 'Unknown error')}")
            
            # Store token information
            self.access_token = token_data['access_token']
            self.team_id = token_data.get('team', {}).get('id')
            
            # Bot token for app functionality
            bot_info = token_data.get('bot', {})
            if bot_info:
                self.bot_user_id = bot_info.get('bot_user_id')
            
            # Set authentication headers
            self.auth_headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            return {
                'success': True,
                'access_token': self.access_token,
                'team_id': self.team_id,
                'bot_user_id': self.bot_user_id,
                'scopes': token_data.get('scope', '').split(',')
            }
            
        except Exception as e:
            raise AuthenticationError(f"Failed to exchange code for token: {str(e)}")
    
    def authenticate(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate with Slack using various methods"""
        auth_method = credentials.get('method', 'oauth')
        
        if auth_method == 'oauth':
            # OAuth flow - return authorization URL
            redirect_uri = credentials.get('redirect_uri', self.config.get('redirect_uri'))
            if not redirect_uri:
                raise AuthenticationError("Redirect URI is required for OAuth")
            
            auth_url = self.get_oauth_url(redirect_uri)
            
            return {
                'success': True,
                'auth_method': 'oauth',
                'auth_url': auth_url,
                'message': 'Please visit the auth_url to complete OAuth flow'
            }
            
        elif auth_method == 'token':
            # Direct token authentication
            return self._authenticate_with_token(credentials)
            
        else:
            raise AuthenticationError(f"Unsupported authentication method: {auth_method}")
    
    def _authenticate_with_token(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate with existing access token"""
        access_token = credentials.get('access_token')
        
        if not access_token:
            raise AuthenticationError("Access token is required")
        
        self.access_token = access_token
        
        self.auth_headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        # Test the token and get team info
        test_result = self.test_connection()
        if not test_result.get('success'):
            raise AuthenticationError("Invalid access token")
        
        return {
            'success': True,
            'access_token': self.access_token,
            'auth_method': 'token'
        }
    
    def test_connection(self) -> Dict[str, Any]:
        """Test connection to Slack"""
        try:
            response = self._make_request('GET', '/auth.test')
            
            if response.get('ok'):
                self.team_id = response.get('team_id')
                self.user_id = response.get('user_id')
                
                return {
                    'success': True,
                    'message': 'Connection successful',
                    'team': response.get('team'),
                    'user': response.get('user')
                }
            else:
                return {
                    'success': False,
                    'error': response.get('error', 'Unknown error')
                }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_user_info(self) -> Dict[str, Any]:
        """Get current user information"""
        try:
            response = self._make_request('GET', '/auth.test')
            
            if response.get('ok'):
                return {
                    'user_id': response.get('user_id'),
                    'user': response.get('user'),
                    'team_id': response.get('team_id'),
                    'team': response.get('team'),
                    'url': response.get('url')
                }
            else:
                raise APIError(f"Failed to get user info: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to get user info: {str(e)}")
    
    # Slack-specific automation methods
    def get_automation_capabilities(self) -> List[str]:
        """Get Slack automation capabilities"""
        return [
            'message_automation',
            'channel_management',
            'notification_routing',
            'file_sharing_automation',
            'workflow_integration',
            'bot_interactions',
            'reminder_automation',
            'status_updates',
            'meeting_coordination',
            'task_notifications'
        ]
    
    # Channel management
    def get_channels(self, types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """Get Slack channels"""
        try:
            if types is None:
                types = ['public_channel', 'private_channel']
            
            params = {
                'types': ','.join(types),
                'limit': 200
            }
            
            response = self._make_request('GET', '/conversations.list', params=params)
            
            if response.get('ok'):
                return response.get('channels', [])
            else:
                raise APIError(f"Failed to get channels: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to get channels: {str(e)}")
    
    def create_channel(self, name: str, is_private: bool = False) -> Dict[str, Any]:
        """Create a new Slack channel"""
        try:
            data = {
                'name': name,
                'is_private': is_private
            }
            
            response = self._make_request('POST', '/conversations.create', data=data)
            
            if response.get('ok'):
                return {
                    'success': True,
                    'channel': response.get('channel')
                }
            else:
                raise APIError(f"Failed to create channel: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to create channel: {str(e)}")
    
    def invite_to_channel(self, channel_id: str, user_ids: List[str]) -> Dict[str, Any]:
        """Invite users to a channel"""
        try:
            data = {
                'channel': channel_id,
                'users': ','.join(user_ids)
            }
            
            response = self._make_request('POST', '/conversations.invite', data=data)
            
            if response.get('ok'):
                return {
                    'success': True,
                    'channel': response.get('channel')
                }
            else:
                raise APIError(f"Failed to invite users: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to invite users: {str(e)}")
    
    # Message management
    def send_message(self, channel: str, text: str, attachments: Optional[List[Dict]] = None, blocks: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """Send a message to a Slack channel"""
        try:
            data = {
                'channel': channel,
                'text': text
            }
            
            if attachments:
                data['attachments'] = attachments
            
            if blocks:
                data['blocks'] = blocks
            
            response = self._make_request('POST', '/chat.postMessage', data=data)
            
            if response.get('ok'):
                return {
                    'success': True,
                    'message': response.get('message'),
                    'ts': response.get('ts')
                }
            else:
                raise APIError(f"Failed to send message: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to send message: {str(e)}")
    
    def update_message(self, channel: str, ts: str, text: str, attachments: Optional[List[Dict]] = None) -> Dict[str, Any]:
        """Update an existing message"""
        try:
            data = {
                'channel': channel,
                'ts': ts,
                'text': text
            }
            
            if attachments:
                data['attachments'] = attachments
            
            response = self._make_request('POST', '/chat.update', data=data)
            
            if response.get('ok'):
                return {
                    'success': True,
                    'message': response.get('message')
                }
            else:
                raise APIError(f"Failed to update message: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to update message: {str(e)}")
    
    def delete_message(self, channel: str, ts: str) -> Dict[str, Any]:
        """Delete a message"""
        try:
            data = {
                'channel': channel,
                'ts': ts
            }
            
            response = self._make_request('POST', '/chat.delete', data=data)
            
            if response.get('ok'):
                return {
                    'success': True,
                    'deleted': True
                }
            else:
                raise APIError(f"Failed to delete message: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to delete message: {str(e)}")
    
    def get_message_history(self, channel: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get message history from a channel"""
        try:
            params = {
                'channel': channel,
                'limit': limit
            }
            
            response = self._make_request('GET', '/conversations.history', params=params)
            
            if response.get('ok'):
                return response.get('messages', [])
            else:
                raise APIError(f"Failed to get message history: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to get message history: {str(e)}")
    
    # User management
    def get_users(self) -> List[Dict[str, Any]]:
        """Get team users"""
        try:
            response = self._make_request('GET', '/users.list')
            
            if response.get('ok'):
                return response.get('members', [])
            else:
                raise APIError(f"Failed to get users: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to get users: {str(e)}")
    
    def get_user_info_by_id(self, user_id: str) -> Dict[str, Any]:
        """Get user information by ID"""
        try:
            params = {'user': user_id}
            response = self._make_request('GET', '/users.info', params=params)
            
            if response.get('ok'):
                return response.get('user', {})
            else:
                raise APIError(f"Failed to get user info: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to get user info: {str(e)}")
    
    def set_user_status(self, status_text: str, status_emoji: str = None) -> Dict[str, Any]:
        """Set user status"""
        try:
            profile = {
                'status_text': status_text
            }
            
            if status_emoji:
                profile['status_emoji'] = status_emoji
            
            data = {
                'profile': json.dumps(profile)
            }
            
            response = self._make_request('POST', '/users.profile.set', data=data)
            
            if response.get('ok'):
                return {
                    'success': True,
                    'profile': response.get('profile')
                }
            else:
                raise APIError(f"Failed to set status: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to set status: {str(e)}")
    
    # File management
    def upload_file(self, file_path: str, channels: List[str], title: str = None, initial_comment: str = None) -> Dict[str, Any]:
        """Upload a file to Slack"""
        try:
            data = {
                'channels': ','.join(channels)
            }
            
            if title:
                data['title'] = title
            
            if initial_comment:
                data['initial_comment'] = initial_comment
            
            # For actual file upload, you would use files parameter
            # This is a simplified version
            response = self._make_request('POST', '/files.upload', data=data)
            
            if response.get('ok'):
                return {
                    'success': True,
                    'file': response.get('file')
                }
            else:
                raise APIError(f"Failed to upload file: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to upload file: {str(e)}")
    
    # Workflow and automation
    def create_reminder(self, text: str, time: str, user: str = None) -> Dict[str, Any]:
        """Create a reminder"""
        try:
            data = {
                'text': text,
                'time': time
            }
            
            if user:
                data['user'] = user
            
            response = self._make_request('POST', '/reminders.add', data=data)
            
            if response.get('ok'):
                return {
                    'success': True,
                    'reminder': response.get('reminder')
                }
            else:
                raise APIError(f"Failed to create reminder: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to create reminder: {str(e)}")
    
    def get_reminders(self) -> List[Dict[str, Any]]:
        """Get active reminders"""
        try:
            response = self._make_request('GET', '/reminders.list')
            
            if response.get('ok'):
                return response.get('reminders', [])
            else:
                raise APIError(f"Failed to get reminders: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to get reminders: {str(e)}")
    
    # Automation rules
    def create_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Slack automation rule"""
        rule_type = rule_config.get('type')
        
        if rule_type == 'message_automation':
            return self._create_message_automation_rule(rule_config)
        elif rule_type == 'notification_routing':
            return self._create_notification_routing_rule(rule_config)
        elif rule_type == 'status_automation':
            return self._create_status_automation_rule(rule_config)
        else:
            raise APIError(f"Unsupported automation rule type: {rule_type}")
    
    def _create_message_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create message automation rule"""
        return {
            'success': True,
            'rule_id': f"message_automation_{datetime.now().timestamp()}",
            'type': 'message_automation',
            'config': rule_config,
            'status': 'active'
        }
    
    def _create_notification_routing_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create notification routing rule"""
        return {
            'success': True,
            'rule_id': f"notification_routing_{datetime.now().timestamp()}",
            'type': 'notification_routing',
            'config': rule_config,
            'status': 'active'
        }
    
    def _create_status_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create status automation rule"""
        return {
            'success': True,
            'rule_id': f"status_automation_{datetime.now().timestamp()}",
            'type': 'status_automation',
            'config': rule_config,
            'status': 'active'
        }
    
    def execute_automation(self, automation_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a Slack automation"""
        # Simulate automation execution based on context
        automation_type = context.get('type', 'message')
        
        if automation_type == 'message':
            # Send automated message
            channel = context.get('channel', '#general')
            message = context.get('message', 'Automated notification')
            
            result = self.send_message(channel, message)
            
            return {
                'success': True,
                'automation_id': automation_id,
                'executed_at': datetime.now().isoformat(),
                'action': 'message_sent',
                'result': result
            }
        
        elif automation_type == 'reminder':
            # Create automated reminder
            text = context.get('text', 'Automated reminder')
            time = context.get('time', 'in 1 hour')
            
            result = self.create_reminder(text, time)
            
            return {
                'success': True,
                'automation_id': automation_id,
                'executed_at': datetime.now().isoformat(),
                'action': 'reminder_created',
                'result': result
            }
        
        else:
            return {
                'success': True,
                'automation_id': automation_id,
                'executed_at': datetime.now().isoformat(),
                'action': 'generic_automation',
                'result': 'Slack automation executed successfully'
            }
    
    # Webhook support
    def register_webhook(self, webhook_url: str, events: List[str]) -> Dict[str, Any]:
        """Register a webhook for Slack events"""
        # In a real implementation, this would configure Slack Event Subscriptions
        return {
            'success': True,
            'webhook_id': f"slack_webhook_{datetime.now().timestamp()}",
            'webhook_url': webhook_url,
            'events': events,
            'status': 'active'
        }
    
    def unregister_webhook(self, webhook_id: str) -> Dict[str, Any]:
        """Unregister a webhook"""
        return {
            'success': True,
            'webhook_id': webhook_id,
            'status': 'removed'
        }
    
    # Utility methods
    def search_messages(self, query: str, sort: str = 'timestamp') -> Dict[str, Any]:
        """Search messages in Slack"""
        try:
            params = {
                'query': query,
                'sort': sort
            }
            
            response = self._make_request('GET', '/search.messages', params=params)
            
            if response.get('ok'):
                return {
                    'success': True,
                    'messages': response.get('messages', {})
                }
            else:
                raise APIError(f"Failed to search messages: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to search messages: {str(e)}")
    
    def get_team_info(self) -> Dict[str, Any]:
        """Get team information"""
        try:
            response = self._make_request('GET', '/team.info')
            
            if response.get('ok'):
                return response.get('team', {})
            else:
                raise APIError(f"Failed to get team info: {response.get('error')}")
        except Exception as e:
            raise APIError(f"Failed to get team info: {str(e)}")

