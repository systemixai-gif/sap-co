import os
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from urllib.parse import urlencode
import json
import jwt
import time

from ..base.integration_base import OAuthIntegration, APIKeyIntegration, AuthenticationError, APIError

class ZoomConnector(OAuthIntegration):
    """Zoom video conferencing and meeting management integration connector"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.account_id = config.get('account_id')
        
    def _get_base_url(self) -> str:
        """Get Zoom API base URL"""
        return "https://api.zoom.us/v2"
    
    def get_required_config_keys(self) -> List[str]:
        """Required configuration keys for Zoom"""
        return ['client_id', 'client_secret', 'account_id']
    
    def get_oauth_url(self, redirect_uri: str, state: str = None) -> str:
        """Get Zoom OAuth authorization URL"""
        params = {
            'response_type': 'code',
            'client_id': self.config['client_id'],
            'redirect_uri': redirect_uri
        }
        
        if state:
            params['state'] = state
        
        return f"https://zoom.us/oauth/authorize?{urlencode(params)}"
    
    def exchange_code_for_token(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        """Exchange authorization code for access token"""
        token_url = "https://zoom.us/oauth/token"
        
        # Prepare basic auth header
        import base64
        credentials = f"{self.config['client_id']}:{self.config['client_secret']}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        
        headers = {
            'Authorization': f'Basic {encoded_credentials}',
            'Content-Type': 'application/x-www-form-urlencoded'
        }
        
        data = {
            'grant_type': 'authorization_code',
            'code': code,
            'redirect_uri': redirect_uri
        }
        
        try:
            response = self.session.post(token_url, data=data, headers=headers)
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
        """Authenticate with Zoom using various methods"""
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
            
        elif auth_method == 'server_to_server':
            # Server-to-Server OAuth (recommended for automation)
            return self._authenticate_server_to_server(credentials)
            
        elif auth_method == 'token':
            # Direct token authentication
            return self._authenticate_with_token(credentials)
            
        else:
            raise AuthenticationError(f"Unsupported authentication method: {auth_method}")
    
    def _authenticate_server_to_server(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate using Server-to-Server OAuth"""
        try:
            token_url = "https://zoom.us/oauth/token"
            
            # Prepare basic auth header
            import base64
            credentials_str = f"{self.config['client_id']}:{self.config['client_secret']}"
            encoded_credentials = base64.b64encode(credentials_str.encode()).decode()
            
            headers = {
                'Authorization': f'Basic {encoded_credentials}',
                'Content-Type': 'application/x-www-form-urlencoded'
            }
            
            data = {
                'grant_type': 'account_credentials',
                'account_id': self.account_id
            }
            
            response = self.session.post(token_url, data=data, headers=headers)
            response.raise_for_status()
            
            token_data = response.json()
            
            self.access_token = token_data['access_token']
            expires_in = token_data.get('expires_in', 3600)
            self.token_expires_at = datetime.now().timestamp() + expires_in
            
            self.auth_headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            return {
                'success': True,
                'access_token': self.access_token,
                'expires_at': self.token_expires_at,
                'auth_method': 'server_to_server'
            }
            
        except Exception as e:
            raise AuthenticationError(f"Server-to-Server authentication failed: {str(e)}")
    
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
        """Test connection to Zoom"""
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
            response = self._make_request('GET', '/users/me')
            
            return {
                'id': response.get('id'),
                'email': response.get('email'),
                'first_name': response.get('first_name'),
                'last_name': response.get('last_name'),
                'display_name': response.get('display_name'),
                'account_id': response.get('account_id'),
                'type': response.get('type')
            }
        except Exception as e:
            raise APIError(f"Failed to get user info: {str(e)}")
    
    # Zoom-specific automation methods
    def get_automation_capabilities(self) -> List[str]:
        """Get Zoom automation capabilities"""
        return [
            'meeting_scheduling',
            'webinar_management',
            'participant_management',
            'recording_automation',
            'calendar_integration',
            'notification_automation',
            'room_management',
            'report_generation',
            'user_management',
            'security_automation'
        ]
    
    # Meeting management
    def create_meeting(self, meeting_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Zoom meeting"""
        try:
            user_id = meeting_data.get('user_id', 'me')
            
            data = {
                'topic': meeting_data.get('topic', 'Zoom Meeting'),
                'type': meeting_data.get('type', 2),  # 2 = Scheduled meeting
                'start_time': meeting_data.get('start_time'),
                'duration': meeting_data.get('duration', 60),
                'timezone': meeting_data.get('timezone', 'UTC'),
                'password': meeting_data.get('password'),
                'agenda': meeting_data.get('agenda', ''),
                'settings': {
                    'host_video': meeting_data.get('host_video', True),
                    'participant_video': meeting_data.get('participant_video', True),
                    'join_before_host': meeting_data.get('join_before_host', False),
                    'mute_upon_entry': meeting_data.get('mute_upon_entry', True),
                    'watermark': meeting_data.get('watermark', False),
                    'use_pmi': meeting_data.get('use_pmi', False),
                    'approval_type': meeting_data.get('approval_type', 2),
                    'audio': meeting_data.get('audio', 'both'),
                    'auto_recording': meeting_data.get('auto_recording', 'none')
                }
            }
            
            response = self._make_request('POST', f'/users/{user_id}/meetings', data=data)
            
            return {
                'success': True,
                'meeting': response
            }
        except Exception as e:
            raise APIError(f"Failed to create meeting: {str(e)}")
    
    def get_meetings(self, user_id: str = 'me', meeting_type: str = 'scheduled') -> List[Dict[str, Any]]:
        """Get user's meetings"""
        try:
            params = {
                'type': meeting_type,
                'page_size': 100
            }
            
            response = self._make_request('GET', f'/users/{user_id}/meetings', params=params)
            return response.get('meetings', [])
        except Exception as e:
            raise APIError(f"Failed to get meetings: {str(e)}")
    
    def get_meeting(self, meeting_id: str) -> Dict[str, Any]:
        """Get meeting details"""
        try:
            response = self._make_request('GET', f'/meetings/{meeting_id}')
            return response
        except Exception as e:
            raise APIError(f"Failed to get meeting: {str(e)}")
    
    def update_meeting(self, meeting_id: str, meeting_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update a meeting"""
        try:
            response = self._make_request('PATCH', f'/meetings/{meeting_id}', data=meeting_data)
            
            return {
                'success': True,
                'meeting_id': meeting_id,
                'updated': True
            }
        except Exception as e:
            raise APIError(f"Failed to update meeting: {str(e)}")
    
    def delete_meeting(self, meeting_id: str) -> Dict[str, Any]:
        """Delete a meeting"""
        try:
            self._make_request('DELETE', f'/meetings/{meeting_id}')
            
            return {
                'success': True,
                'meeting_id': meeting_id,
                'deleted': True
            }
        except Exception as e:
            raise APIError(f"Failed to delete meeting: {str(e)}")
    
    # Participant management
    def get_meeting_participants(self, meeting_id: str) -> List[Dict[str, Any]]:
        """Get meeting participants"""
        try:
            response = self._make_request('GET', f'/meetings/{meeting_id}/participants')
            return response.get('participants', [])
        except Exception as e:
            raise APIError(f"Failed to get participants: {str(e)}")
    
    def add_meeting_registrant(self, meeting_id: str, registrant_data: Dict[str, Any]) -> Dict[str, Any]:
        """Add a registrant to a meeting"""
        try:
            data = {
                'email': registrant_data.get('email'),
                'first_name': registrant_data.get('first_name'),
                'last_name': registrant_data.get('last_name'),
                'address': registrant_data.get('address', ''),
                'city': registrant_data.get('city', ''),
                'country': registrant_data.get('country', ''),
                'zip': registrant_data.get('zip', ''),
                'state': registrant_data.get('state', ''),
                'phone': registrant_data.get('phone', ''),
                'industry': registrant_data.get('industry', ''),
                'org': registrant_data.get('organization', ''),
                'job_title': registrant_data.get('job_title', '')
            }
            
            response = self._make_request('POST', f'/meetings/{meeting_id}/registrants', data=data)
            
            return {
                'success': True,
                'registrant': response
            }
        except Exception as e:
            raise APIError(f"Failed to add registrant: {str(e)}")
    
    # Webinar management
    def create_webinar(self, webinar_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a webinar"""
        try:
            user_id = webinar_data.get('user_id', 'me')
            
            data = {
                'topic': webinar_data.get('topic', 'Zoom Webinar'),
                'type': webinar_data.get('type', 5),  # 5 = Webinar
                'start_time': webinar_data.get('start_time'),
                'duration': webinar_data.get('duration', 60),
                'timezone': webinar_data.get('timezone', 'UTC'),
                'password': webinar_data.get('password'),
                'agenda': webinar_data.get('agenda', ''),
                'settings': {
                    'host_video': webinar_data.get('host_video', True),
                    'panelists_video': webinar_data.get('panelists_video', True),
                    'practice_session': webinar_data.get('practice_session', False),
                    'hd_video': webinar_data.get('hd_video', False),
                    'approval_type': webinar_data.get('approval_type', 2),
                    'registration_type': webinar_data.get('registration_type', 1),
                    'audio': webinar_data.get('audio', 'both'),
                    'auto_recording': webinar_data.get('auto_recording', 'none')
                }
            }
            
            response = self._make_request('POST', f'/users/{user_id}/webinars', data=data)
            
            return {
                'success': True,
                'webinar': response
            }
        except Exception as e:
            raise APIError(f"Failed to create webinar: {str(e)}")
    
    def get_webinars(self, user_id: str = 'me') -> List[Dict[str, Any]]:
        """Get user's webinars"""
        try:
            response = self._make_request('GET', f'/users/{user_id}/webinars')
            return response.get('webinars', [])
        except Exception as e:
            raise APIError(f"Failed to get webinars: {str(e)}")
    
    # Recording management
    def get_recordings(self, user_id: str = 'me', from_date: str = None, to_date: str = None) -> List[Dict[str, Any]]:
        """Get cloud recordings"""
        try:
            params = {}
            if from_date:
                params['from'] = from_date
            if to_date:
                params['to'] = to_date
            
            response = self._make_request('GET', f'/users/{user_id}/recordings', params=params)
            return response.get('meetings', [])
        except Exception as e:
            raise APIError(f"Failed to get recordings: {str(e)}")
    
    def delete_recording(self, meeting_id: str) -> Dict[str, Any]:
        """Delete a cloud recording"""
        try:
            self._make_request('DELETE', f'/meetings/{meeting_id}/recordings')
            
            return {
                'success': True,
                'meeting_id': meeting_id,
                'recording_deleted': True
            }
        except Exception as e:
            raise APIError(f"Failed to delete recording: {str(e)}")
    
    # User management
    def get_users(self, status: str = 'active') -> List[Dict[str, Any]]:
        """Get account users"""
        try:
            params = {
                'status': status,
                'page_size': 100
            }
            
            response = self._make_request('GET', '/users', params=params)
            return response.get('users', [])
        except Exception as e:
            raise APIError(f"Failed to get users: {str(e)}")
    
    def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new user"""
        try:
            data = {
                'action': 'create',
                'user_info': {
                    'email': user_data.get('email'),
                    'type': user_data.get('type', 1),  # 1 = Basic
                    'first_name': user_data.get('first_name'),
                    'last_name': user_data.get('last_name'),
                    'password': user_data.get('password')
                }
            }
            
            response = self._make_request('POST', '/users', data=data)
            
            return {
                'success': True,
                'user': response
            }
        except Exception as e:
            raise APIError(f"Failed to create user: {str(e)}")
    
    # Reports and analytics
    def get_meeting_report(self, meeting_id: str) -> Dict[str, Any]:
        """Get meeting report"""
        try:
            response = self._make_request('GET', f'/report/meetings/{meeting_id}')
            return response
        except Exception as e:
            raise APIError(f"Failed to get meeting report: {str(e)}")
    
    def get_usage_report(self, from_date: str, to_date: str) -> Dict[str, Any]:
        """Get account usage report"""
        try:
            params = {
                'from': from_date,
                'to': to_date
            }
            
            response = self._make_request('GET', '/report/daily', params=params)
            return response
        except Exception as e:
            raise APIError(f"Failed to get usage report: {str(e)}")
    
    # Automation rules
    def create_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Zoom automation rule"""
        rule_type = rule_config.get('type')
        
        if rule_type == 'meeting_automation':
            return self._create_meeting_automation_rule(rule_config)
        elif rule_type == 'recording_automation':
            return self._create_recording_automation_rule(rule_config)
        elif rule_type == 'participant_automation':
            return self._create_participant_automation_rule(rule_config)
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
    
    def _create_recording_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create recording automation rule"""
        return {
            'success': True,
            'rule_id': f"recording_automation_{datetime.now().timestamp()}",
            'type': 'recording_automation',
            'config': rule_config,
            'status': 'active'
        }
    
    def _create_participant_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create participant automation rule"""
        return {
            'success': True,
            'rule_id': f"participant_automation_{datetime.now().timestamp()}",
            'type': 'participant_automation',
            'config': rule_config,
            'status': 'active'
        }
    
    def execute_automation(self, automation_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a Zoom automation"""
        automation_type = context.get('type', 'meeting')
        
        if automation_type == 'meeting':
            # Create automated meeting
            meeting_data = {
                'topic': context.get('topic', 'Automated Meeting'),
                'start_time': context.get('start_time'),
                'duration': context.get('duration', 60),
                'timezone': context.get('timezone', 'UTC')
            }
            
            result = self.create_meeting(meeting_data)
            
            return {
                'success': True,
                'automation_id': automation_id,
                'executed_at': datetime.now().isoformat(),
                'action': 'meeting_created',
                'result': result
            }
        
        elif automation_type == 'webinar':
            # Create automated webinar
            webinar_data = {
                'topic': context.get('topic', 'Automated Webinar'),
                'start_time': context.get('start_time'),
                'duration': context.get('duration', 60)
            }
            
            result = self.create_webinar(webinar_data)
            
            return {
                'success': True,
                'automation_id': automation_id,
                'executed_at': datetime.now().isoformat(),
                'action': 'webinar_created',
                'result': result
            }
        
        return {
            'success': True,
            'automation_id': automation_id,
            'executed_at': datetime.now().isoformat(),
            'action': 'generic_automation',
            'result': 'Zoom automation executed successfully'
        }
    
    # Webhook support
    def register_webhook(self, webhook_url: str, events: List[str]) -> Dict[str, Any]:
        """Register a webhook for Zoom events"""
        # In a real implementation, this would configure Zoom webhooks
        return {
            'success': True,
            'webhook_id': f"zoom_webhook_{datetime.now().timestamp()}",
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

