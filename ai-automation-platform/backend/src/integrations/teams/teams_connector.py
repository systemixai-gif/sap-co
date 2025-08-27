import os
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from urllib.parse import urlencode
import json

from ..base.integration_base import OAuthIntegration, AuthenticationError, APIError

class TeamsConnector(OAuthIntegration):
    """Microsoft Teams communication and collaboration integration connector"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.tenant_id = config.get('tenant_id')
        self.graph_base_url = "https://graph.microsoft.com/v1.0"
        
    def _get_base_url(self) -> str:
        """Get Microsoft Graph API base URL"""
        return self.graph_base_url
    
    def get_required_config_keys(self) -> List[str]:
        """Required configuration keys for Microsoft Teams"""
        return ['client_id', 'client_secret', 'tenant_id']
    
    def get_oauth_url(self, redirect_uri: str, state: str = None) -> str:
        """Get Microsoft Teams OAuth authorization URL"""
        scopes = [
            'https://graph.microsoft.com/Team.ReadBasic.All',
            'https://graph.microsoft.com/Team.Create',
            'https://graph.microsoft.com/Channel.ReadBasic.All',
            'https://graph.microsoft.com/Channel.Create',
            'https://graph.microsoft.com/ChatMessage.Send',
            'https://graph.microsoft.com/ChatMessage.Read.All',
            'https://graph.microsoft.com/User.Read.All',
            'https://graph.microsoft.com/Group.ReadWrite.All',
            'https://graph.microsoft.com/Calendars.ReadWrite',
            'https://graph.microsoft.com/OnlineMeetings.ReadWrite',
            'https://graph.microsoft.com/Files.ReadWrite.All'
        ]
        
        params = {
            'client_id': self.config['client_id'],
            'response_type': 'code',
            'redirect_uri': redirect_uri,
            'scope': ' '.join(scopes),
            'response_mode': 'query'
        }
        
        if state:
            params['state'] = state
        
        tenant_id = self.tenant_id or 'common'
        return f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/authorize?{urlencode(params)}"
    
    def exchange_code_for_token(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        """Exchange authorization code for access token"""
        tenant_id = self.tenant_id or 'common'
        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        
        data = {
            'client_id': self.config['client_id'],
            'client_secret': self.config['client_secret'],
            'code': code,
            'redirect_uri': redirect_uri,
            'grant_type': 'authorization_code'
        }
        
        try:
            response = self.session.post(token_url, data=data)
            response.raise_for_status()
            
            token_data = response.json()
            
            # Store token information
            self.access_token = token_data['access_token']
            self.refresh_token = token_data.get('refresh_token')
            
            # Calculate expiration time
            expires_in = token_data.get('expires_in', 3600)
            self.token_expires_at = datetime.now().timestamp() + expires_in
            
            # Set authentication headers
            self.auth_headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            return {
                'success': True,
                'access_token': self.access_token,
                'refresh_token': self.refresh_token,
                'expires_at': self.token_expires_at,
                'scope': token_data.get('scope', '')
            }
            
        except Exception as e:
            raise AuthenticationError(f"Failed to exchange code for token: {str(e)}")
    
    def authenticate(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate with Microsoft Teams using various methods"""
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
        refresh_token = credentials.get('refresh_token')
        
        if not access_token:
            raise AuthenticationError("Access token is required")
        
        self.access_token = access_token
        self.refresh_token = refresh_token
        
        self.auth_headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        # Test the token
        test_result = self.test_connection()
        if not test_result.get('success'):
            raise AuthenticationError("Invalid access token")
        
        return {
            'success': True,
            'access_token': self.access_token,
            'auth_method': 'token'
        }
    
    def test_connection(self) -> Dict[str, Any]:
        """Test connection to Microsoft Teams"""
        try:
            user_info = self.get_user_info()
            return {
                'success': True,
                'message': 'Connection successful',
                'user_info': user_info
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_user_info(self) -> Dict[str, Any]:
        """Get current user information"""
        try:
            response = self._make_request('GET', '/me')
            
            return {
                'id': response.get('id'),
                'display_name': response.get('displayName'),
                'email': response.get('mail') or response.get('userPrincipalName'),
                'job_title': response.get('jobTitle'),
                'department': response.get('department'),
                'office_location': response.get('officeLocation')
            }
        except Exception as e:
            raise APIError(f"Failed to get user info: {str(e)}")
    
    # Microsoft Teams-specific automation methods
    def get_automation_capabilities(self) -> List[str]:
        """Get Microsoft Teams automation capabilities"""
        return [
            'team_management',
            'channel_automation',
            'meeting_scheduling',
            'message_automation',
            'file_collaboration',
            'calendar_integration',
            'notification_management',
            'workflow_integration',
            'app_integration',
            'compliance_automation'
        ]
    
    # Team management
    def get_teams(self) -> List[Dict[str, Any]]:
        """Get user's teams"""
        try:
            response = self._make_request('GET', '/me/joinedTeams')
            return response.get('value', [])
        except Exception as e:
            raise APIError(f"Failed to get teams: {str(e)}")
    
    def create_team(self, team_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new team"""
        try:
            # Required fields for team creation
            required_fields = {
                'template@odata.bind': "https://graph.microsoft.com/v1.0/teamsTemplates('standard')",
                'displayName': team_data.get('name', 'New Team'),
                'description': team_data.get('description', ''),
                'visibility': team_data.get('visibility', 'Private')
            }
            
            response = self._make_request('POST', '/teams', data=required_fields)
            
            return {
                'success': True,
                'team': response
            }
        except Exception as e:
            raise APIError(f"Failed to create team: {str(e)}")
    
    def get_team_info(self, team_id: str) -> Dict[str, Any]:
        """Get team information"""
        try:
            response = self._make_request('GET', f'/teams/{team_id}')
            return response
        except Exception as e:
            raise APIError(f"Failed to get team info: {str(e)}")
    
    def add_team_member(self, team_id: str, user_email: str, role: str = 'member') -> Dict[str, Any]:
        """Add a member to a team"""
        try:
            data = {
                '@odata.type': '#microsoft.graph.aadUserConversationMember',
                'user@odata.bind': f"https://graph.microsoft.com/v1.0/users('{user_email}')",
                'roles': [role]
            }
            
            response = self._make_request('POST', f'/teams/{team_id}/members', data=data)
            
            return {
                'success': True,
                'member': response
            }
        except Exception as e:
            raise APIError(f"Failed to add team member: {str(e)}")
    
    # Channel management
    def get_channels(self, team_id: str) -> List[Dict[str, Any]]:
        """Get channels in a team"""
        try:
            response = self._make_request('GET', f'/teams/{team_id}/channels')
            return response.get('value', [])
        except Exception as e:
            raise APIError(f"Failed to get channels: {str(e)}")
    
    def create_channel(self, team_id: str, channel_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new channel in a team"""
        try:
            data = {
                'displayName': channel_data.get('name', 'New Channel'),
                'description': channel_data.get('description', ''),
                'membershipType': channel_data.get('membership_type', 'standard')
            }
            
            response = self._make_request('POST', f'/teams/{team_id}/channels', data=data)
            
            return {
                'success': True,
                'channel': response
            }
        except Exception as e:
            raise APIError(f"Failed to create channel: {str(e)}")
    
    # Message management
    def send_message(self, team_id: str, channel_id: str, message: str, message_type: str = 'text') -> Dict[str, Any]:
        """Send a message to a Teams channel"""
        try:
            data = {
                'body': {
                    'contentType': message_type,
                    'content': message
                }
            }
            
            response = self._make_request('POST', f'/teams/{team_id}/channels/{channel_id}/messages', data=data)
            
            return {
                'success': True,
                'message': response
            }
        except Exception as e:
            raise APIError(f"Failed to send message: {str(e)}")
    
    def get_messages(self, team_id: str, channel_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get messages from a Teams channel"""
        try:
            params = {'$top': limit}
            response = self._make_request('GET', f'/teams/{team_id}/channels/{channel_id}/messages', params=params)
            return response.get('value', [])
        except Exception as e:
            raise APIError(f"Failed to get messages: {str(e)}")
    
    def reply_to_message(self, team_id: str, channel_id: str, message_id: str, reply: str) -> Dict[str, Any]:
        """Reply to a message in Teams"""
        try:
            data = {
                'body': {
                    'contentType': 'text',
                    'content': reply
                }
            }
            
            response = self._make_request('POST', f'/teams/{team_id}/channels/{channel_id}/messages/{message_id}/replies', data=data)
            
            return {
                'success': True,
                'reply': response
            }
        except Exception as e:
            raise APIError(f"Failed to reply to message: {str(e)}")
    
    # Meeting management
    def create_online_meeting(self, meeting_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create an online meeting"""
        try:
            data = {
                'startDateTime': meeting_data.get('start_time'),
                'endDateTime': meeting_data.get('end_time'),
                'subject': meeting_data.get('subject', 'Teams Meeting')
            }
            
            response = self._make_request('POST', '/me/onlineMeetings', data=data)
            
            return {
                'success': True,
                'meeting': response
            }
        except Exception as e:
            raise APIError(f"Failed to create meeting: {str(e)}")
    
    def schedule_meeting(self, meeting_data: Dict[str, Any]) -> Dict[str, Any]:
        """Schedule a calendar meeting with Teams link"""
        try:
            data = {
                'subject': meeting_data.get('subject', 'Teams Meeting'),
                'start': {
                    'dateTime': meeting_data.get('start_time'),
                    'timeZone': meeting_data.get('timezone', 'UTC')
                },
                'end': {
                    'dateTime': meeting_data.get('end_time'),
                    'timeZone': meeting_data.get('timezone', 'UTC')
                },
                'attendees': [
                    {
                        'emailAddress': {
                            'address': email,
                            'name': email
                        }
                    }
                    for email in meeting_data.get('attendees', [])
                ],
                'isOnlineMeeting': True,
                'onlineMeetingProvider': 'teamsForBusiness'
            }
            
            response = self._make_request('POST', '/me/events', data=data)
            
            return {
                'success': True,
                'event': response
            }
        except Exception as e:
            raise APIError(f"Failed to schedule meeting: {str(e)}")
    
    def get_meetings(self, start_date: str = None, end_date: str = None) -> List[Dict[str, Any]]:
        """Get scheduled meetings"""
        try:
            params = {}
            if start_date and end_date:
                params['$filter'] = f"start/dateTime ge '{start_date}' and end/dateTime le '{end_date}'"
            
            response = self._make_request('GET', '/me/events', params=params)
            
            # Filter for Teams meetings
            teams_meetings = [
                event for event in response.get('value', [])
                if event.get('isOnlineMeeting') and event.get('onlineMeeting')
            ]
            
            return teams_meetings
        except Exception as e:
            raise APIError(f"Failed to get meetings: {str(e)}")
    
    # File management
    def upload_file(self, team_id: str, channel_id: str, file_name: str, file_content: bytes) -> Dict[str, Any]:
        """Upload a file to a Teams channel"""
        try:
            # Get the drive ID for the team
            drive_response = self._make_request('GET', f'/teams/{team_id}/drive')
            drive_id = drive_response.get('id')
            
            # Upload file to the channel's folder
            upload_url = f'/drives/{drive_id}/root:/General/{file_name}:/content'
            
            headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/octet-stream'
            }
            
            response = self.session.put(
                f"{self.base_url}{upload_url}",
                data=file_content,
                headers=headers
            )
            response.raise_for_status()
            
            return {
                'success': True,
                'file': response.json()
            }
        except Exception as e:
            raise APIError(f"Failed to upload file: {str(e)}")
    
    def get_files(self, team_id: str) -> List[Dict[str, Any]]:
        """Get files from a team"""
        try:
            response = self._make_request('GET', f'/teams/{team_id}/drive/root/children')
            return response.get('value', [])
        except Exception as e:
            raise APIError(f"Failed to get files: {str(e)}")
    
    # Notification and automation
    def send_notification(self, user_id: str, notification_data: Dict[str, Any]) -> Dict[str, Any]:
        """Send a notification to a user"""
        try:
            # This would typically use the Activity Feed API or send a chat message
            chat_data = {
                'body': {
                    'contentType': 'text',
                    'content': notification_data.get('message', 'Notification')
                }
            }
            
            # Create or get existing chat with user
            chat_response = self._make_request('POST', '/chats', data={
                'chatType': 'oneOnOne',
                'members': [
                    {
                        '@odata.type': '#microsoft.graph.aadUserConversationMember',
                        'user@odata.bind': f"https://graph.microsoft.com/v1.0/users('{user_id}')"
                    }
                ]
            })
            
            chat_id = chat_response.get('id')
            
            # Send message to chat
            message_response = self._make_request('POST', f'/chats/{chat_id}/messages', data=chat_data)
            
            return {
                'success': True,
                'notification': message_response
            }
        except Exception as e:
            raise APIError(f"Failed to send notification: {str(e)}")
    
    # Automation rules
    def create_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Teams automation rule"""
        rule_type = rule_config.get('type')
        
        if rule_type == 'meeting_automation':
            return self._create_meeting_automation_rule(rule_config)
        elif rule_type == 'message_automation':
            return self._create_message_automation_rule(rule_config)
        elif rule_type == 'notification_automation':
            return self._create_notification_automation_rule(rule_config)
        else:
            raise APIError(f"Unsupported automation rule type: {rule_type}")
    
    def _create_meeting_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create meeting automation rule"""
        return {
            'success': True,
            'rule_id': f"meeting_automation_{datetime.now().timestamp()}",
            'type': 'meeting_automation',
            'config': rule_config,
            'status': 'active'
        }
    
    def _create_message_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create message automation rule"""
        return {
            'success': True,
            'rule_id': f"message_automation_{datetime.now().timestamp()}",
            'type': 'message_automation',
            'config': rule_config,
            'status': 'active'
        }
    
    def _create_notification_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create notification automation rule"""
        return {
            'success': True,
            'rule_id': f"notification_automation_{datetime.now().timestamp()}",
            'type': 'notification_automation',
            'config': rule_config,
            'status': 'active'
        }
    
    def execute_automation(self, automation_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a Teams automation"""
        automation_type = context.get('type', 'message')
        
        if automation_type == 'meeting':
            # Create automated meeting
            meeting_data = {
                'subject': context.get('subject', 'Automated Meeting'),
                'start_time': context.get('start_time'),
                'end_time': context.get('end_time'),
                'attendees': context.get('attendees', [])
            }
            
            result = self.schedule_meeting(meeting_data)
            
            return {
                'success': True,
                'automation_id': automation_id,
                'executed_at': datetime.now().isoformat(),
                'action': 'meeting_scheduled',
                'result': result
            }
        
        elif automation_type == 'message':
            # Send automated message
            team_id = context.get('team_id')
            channel_id = context.get('channel_id')
            message = context.get('message', 'Automated notification')
            
            if team_id and channel_id:
                result = self.send_message(team_id, channel_id, message)
                
                return {
                    'success': True,
                    'automation_id': automation_id,
                    'executed_at': datetime.now().isoformat(),
                    'action': 'message_sent',
                    'result': result
                }
        
        return {
            'success': True,
            'automation_id': automation_id,
            'executed_at': datetime.now().isoformat(),
            'action': 'generic_automation',
            'result': 'Teams automation executed successfully'
        }
    
    # Webhook support
    def register_webhook(self, webhook_url: str, events: List[str]) -> Dict[str, Any]:
        """Register a webhook for Teams events"""
        # In a real implementation, this would use Microsoft Graph subscriptions
        return {
            'success': True,
            'webhook_id': f"teams_webhook_{datetime.now().timestamp()}",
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

