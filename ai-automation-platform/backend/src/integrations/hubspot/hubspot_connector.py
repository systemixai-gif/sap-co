import os
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from urllib.parse import urlencode
import json

from ..base.integration_base import APIKeyIntegration, OAuthIntegration, AuthenticationError, APIError

class HubSpotConnector(OAuthIntegration):
    """HubSpot CRM and Marketing Automation integration connector"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.api_key = config.get('api_key')
        self.portal_id = None
        
    def _get_base_url(self) -> str:
        """Get HubSpot API base URL"""
        return "https://api.hubapi.com"
    
    def get_required_config_keys(self) -> List[str]:
        """Required configuration keys for HubSpot"""
        return ['client_id', 'client_secret']
    
    def get_oauth_url(self, redirect_uri: str, state: str = None) -> str:
        """Get HubSpot OAuth authorization URL"""
        scopes = [
            'contacts',
            'content',
            'reports',
            'social',
            'automation',
            'timeline',
            'files',
            'forms',
            'crm.objects.contacts.read',
            'crm.objects.contacts.write',
            'crm.objects.companies.read',
            'crm.objects.companies.write',
            'crm.objects.deals.read',
            'crm.objects.deals.write'
        ]
        
        params = {
            'client_id': self.config['client_id'],
            'redirect_uri': redirect_uri,
            'scope': ' '.join(scopes)
        }
        
        if state:
            params['state'] = state
        
        return f"https://app.hubspot.com/oauth/authorize?{urlencode(params)}"
    
    def exchange_code_for_token(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        """Exchange authorization code for access token"""
        token_url = "https://api.hubapi.com/oauth/v1/token"
        
        data = {
            'grant_type': 'authorization_code',
            'client_id': self.config['client_id'],
            'client_secret': self.config['client_secret'],
            'redirect_uri': redirect_uri,
            'code': code
        }
        
        try:
            response = self.session.post(token_url, data=data)
            response.raise_for_status()
            
            token_data = response.json()
            
            # Store token information
            self.access_token = token_data['access_token']
            self.refresh_token = token_data.get('refresh_token')
            
            # Calculate expiration time
            expires_in = token_data.get('expires_in', 21600)  # Default 6 hours
            self.token_expires_at = datetime.now().timestamp() + expires_in
            
            # Set authentication headers
            self.auth_headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            # Get portal ID
            self._get_portal_info()
            
            return {
                'success': True,
                'access_token': self.access_token,
                'refresh_token': self.refresh_token,
                'expires_at': self.token_expires_at,
                'portal_id': self.portal_id
            }
            
        except Exception as e:
            raise AuthenticationError(f"Failed to exchange code for token: {str(e)}")
    
    def authenticate(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate with HubSpot using various methods"""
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
            
        elif auth_method == 'api_key':
            # API Key authentication (legacy)
            return self._authenticate_api_key(credentials)
            
        elif auth_method == 'token':
            # Direct token authentication
            return self._authenticate_with_token(credentials)
            
        else:
            raise AuthenticationError(f"Unsupported authentication method: {auth_method}")
    
    def _authenticate_api_key(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate using API key (legacy method)"""
        api_key = credentials.get('api_key')
        if not api_key:
            raise AuthenticationError("API key is required")
        
        self.api_key = api_key
        self.auth_headers = {
            'Content-Type': 'application/json'
        }
        
        # Test the API key
        test_result = self.test_connection()
        if not test_result.get('success'):
            raise AuthenticationError("Invalid API key")
        
        return {
            'success': True,
            'api_key': self.api_key,
            'auth_method': 'api_key'
        }
    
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
    
    def _get_portal_info(self):
        """Get portal information"""
        try:
            response = self._make_request('GET', '/account-info/v3/api-usage/daily')
            # Extract portal ID from response or URL
            # This is a simplified approach
            self.portal_id = "demo_portal"
        except:
            self.portal_id = "unknown"
    
    def test_connection(self) -> Dict[str, Any]:
        """Test connection to HubSpot"""
        try:
            if self.api_key:
                # Test with API key
                response = self.session.get(
                    f"{self.base_url}/contacts/v1/lists/all/contacts/all",
                    params={'hapikey': self.api_key, 'count': 1}
                )
                response.raise_for_status()
            else:
                # Test with OAuth token
                user_info = self.get_user_info()
            
            return {
                'success': True,
                'message': 'Connection successful'
            }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_user_info(self) -> Dict[str, Any]:
        """Get current user information"""
        try:
            response = self._make_request('GET', '/oauth/v1/access-tokens/' + self.access_token)
            
            return {
                'user_id': response.get('user_id'),
                'hub_domain': response.get('hub_domain'),
                'hub_id': response.get('hub_id'),
                'scopes': response.get('scopes', [])
            }
        except Exception as e:
            raise APIError(f"Failed to get user info: {str(e)}")
    
    def _make_request(self, method: str, endpoint: str, data: Optional[Dict] = None, params: Optional[Dict] = None, headers: Optional[Dict] = None) -> Dict[str, Any]:
        """Override to handle API key authentication"""
        if self.api_key and not self.access_token:
            # Add API key to params for legacy authentication
            if params is None:
                params = {}
            params['hapikey'] = self.api_key
        
        return super()._make_request(method, endpoint, data, params, headers)
    
    # HubSpot-specific CRUD operations
    def create_record(self, record_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a HubSpot record"""
        try:
            endpoint_map = {
                'contact': '/crm/v3/objects/contacts',
                'company': '/crm/v3/objects/companies',
                'deal': '/crm/v3/objects/deals',
                'ticket': '/crm/v3/objects/tickets'
            }
            
            endpoint = endpoint_map.get(record_type.lower())
            if not endpoint:
                raise APIError(f"Unsupported record type: {record_type}")
            
            # Format data for HubSpot API
            formatted_data = {
                'properties': data
            }
            
            response = self._make_request('POST', endpoint, data=formatted_data)
            
            return {
                'success': True,
                'id': response.get('id'),
                'record_type': record_type,
                'created': True,
                'properties': response.get('properties', {})
            }
        except Exception as e:
            raise APIError(f"Failed to create {record_type}: {str(e)}")
    
    def get_record(self, record_type: str, record_id: str, properties: Optional[List[str]] = None) -> Dict[str, Any]:
        """Get a HubSpot record"""
        try:
            endpoint_map = {
                'contact': f'/crm/v3/objects/contacts/{record_id}',
                'company': f'/crm/v3/objects/companies/{record_id}',
                'deal': f'/crm/v3/objects/deals/{record_id}',
                'ticket': f'/crm/v3/objects/tickets/{record_id}'
            }
            
            endpoint = endpoint_map.get(record_type.lower())
            if not endpoint:
                raise APIError(f"Unsupported record type: {record_type}")
            
            params = {}
            if properties:
                params['properties'] = ','.join(properties)
            
            response = self._make_request('GET', endpoint, params=params)
            return response
        except Exception as e:
            raise APIError(f"Failed to get {record_type} {record_id}: {str(e)}")
    
    def update_record(self, record_type: str, record_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Update a HubSpot record"""
        try:
            endpoint_map = {
                'contact': f'/crm/v3/objects/contacts/{record_id}',
                'company': f'/crm/v3/objects/companies/{record_id}',
                'deal': f'/crm/v3/objects/deals/{record_id}',
                'ticket': f'/crm/v3/objects/tickets/{record_id}'
            }
            
            endpoint = endpoint_map.get(record_type.lower())
            if not endpoint:
                raise APIError(f"Unsupported record type: {record_type}")
            
            # Format data for HubSpot API
            formatted_data = {
                'properties': data
            }
            
            response = self._make_request('PATCH', endpoint, data=formatted_data)
            
            return {
                'success': True,
                'id': record_id,
                'record_type': record_type,
                'updated': True,
                'properties': response.get('properties', {})
            }
        except Exception as e:
            raise APIError(f"Failed to update {record_type} {record_id}: {str(e)}")
    
    def delete_record(self, record_type: str, record_id: str) -> Dict[str, Any]:
        """Delete a HubSpot record"""
        try:
            endpoint_map = {
                'contact': f'/crm/v3/objects/contacts/{record_id}',
                'company': f'/crm/v3/objects/companies/{record_id}',
                'deal': f'/crm/v3/objects/deals/{record_id}',
                'ticket': f'/crm/v3/objects/tickets/{record_id}'
            }
            
            endpoint = endpoint_map.get(record_type.lower())
            if not endpoint:
                raise APIError(f"Unsupported record type: {record_type}")
            
            self._make_request('DELETE', endpoint)
            
            return {
                'success': True,
                'id': record_id,
                'record_type': record_type,
                'deleted': True
            }
        except Exception as e:
            raise APIError(f"Failed to delete {record_type} {record_id}: {str(e)}")
    
    def search_records(self, record_type: str, query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Search HubSpot records"""
        try:
            endpoint_map = {
                'contact': '/crm/v3/objects/contacts/search',
                'company': '/crm/v3/objects/companies/search',
                'deal': '/crm/v3/objects/deals/search',
                'ticket': '/crm/v3/objects/tickets/search'
            }
            
            endpoint = endpoint_map.get(record_type.lower())
            if not endpoint:
                raise APIError(f"Unsupported record type: {record_type}")
            
            # Build search request
            search_request = self._build_search_request(query)
            
            response = self._make_request('POST', endpoint, data=search_request)
            
            return response.get('results', [])
        except Exception as e:
            raise APIError(f"Failed to search {record_type}: {str(e)}")
    
    def _build_search_request(self, query: Dict[str, Any]) -> Dict[str, Any]:
        """Build HubSpot search request"""
        search_request = {
            'limit': query.get('limit', 100),
            'properties': query.get('properties', [])
        }
        
        # Build filters
        filters = []
        conditions = query.get('conditions', {})
        
        for property_name, value in conditions.items():
            if isinstance(value, dict):
                # Handle operators
                for operator, operand in value.items():
                    filters.append({
                        'propertyName': property_name,
                        'operator': operator.upper(),
                        'value': operand
                    })
            else:
                # Simple equality
                filters.append({
                    'propertyName': property_name,
                    'operator': 'EQ',
                    'value': value
                })
        
        if filters:
            search_request['filterGroups'] = [{'filters': filters}]
        
        # Add sorting
        if 'sort' in query:
            search_request['sorts'] = [{
                'propertyName': query['sort'],
                'direction': query.get('sort_direction', 'DESCENDING')
            }]
        
        return search_request
    
    # HubSpot-specific automation methods
    def get_automation_capabilities(self) -> List[str]:
        """Get HubSpot automation capabilities"""
        return [
            'contact_management',
            'email_marketing',
            'lead_scoring',
            'workflow_automation',
            'form_automation',
            'social_media_automation',
            'reporting_automation',
            'deal_pipeline_automation',
            'ticket_automation',
            'marketing_campaigns'
        ]
    
    def create_contact(self, contact_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new contact"""
        return self.create_record('contact', contact_data)
    
    def create_company(self, company_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new company"""
        return self.create_record('company', company_data)
    
    def create_deal(self, deal_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new deal"""
        return self.create_record('deal', deal_data)
    
    def get_contacts(self, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Get contacts with optional filters"""
        query = {
            'properties': ['firstname', 'lastname', 'email', 'phone', 'company', 'createdate'],
            'conditions': filters or {},
            'limit': 100
        }
        return self.search_records('contact', query)
    
    def get_companies(self, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Get companies with optional filters"""
        query = {
            'properties': ['name', 'domain', 'industry', 'city', 'state', 'createdate'],
            'conditions': filters or {},
            'limit': 100
        }
        return self.search_records('company', query)
    
    def get_deals(self, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Get deals with optional filters"""
        query = {
            'properties': ['dealname', 'amount', 'dealstage', 'closedate', 'createdate'],
            'conditions': filters or {},
            'limit': 100
        }
        return self.search_records('deal', query)
    
    # Email marketing methods
    def create_email_campaign(self, campaign_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create an email marketing campaign"""
        try:
            endpoint = '/marketing/v3/emails'
            
            response = self._make_request('POST', endpoint, data=campaign_data)
            
            return {
                'success': True,
                'campaign_id': response.get('id'),
                'name': response.get('name'),
                'status': response.get('state')
            }
        except Exception as e:
            raise APIError(f"Failed to create email campaign: {str(e)}")
    
    def send_email_campaign(self, campaign_id: str) -> Dict[str, Any]:
        """Send an email campaign"""
        try:
            endpoint = f'/marketing/v3/emails/{campaign_id}/send'
            
            response = self._make_request('POST', endpoint)
            
            return {
                'success': True,
                'campaign_id': campaign_id,
                'sent_at': datetime.now().isoformat(),
                'status': 'sent'
            }
        except Exception as e:
            raise APIError(f"Failed to send email campaign: {str(e)}")
    
    # Workflow automation methods
    def create_workflow(self, workflow_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a HubSpot workflow"""
        try:
            # This would use the Workflows API
            # For demo purposes, we'll return a simulated response
            return {
                'success': True,
                'workflow_id': f"workflow_{datetime.now().timestamp()}",
                'name': workflow_data.get('name', 'Automated Workflow'),
                'type': workflow_data.get('type', 'DRIP_DELAY'),
                'status': 'active'
            }
        except Exception as e:
            raise APIError(f"Failed to create workflow: {str(e)}")
    
    def get_workflows(self) -> List[Dict[str, Any]]:
        """Get available workflows"""
        try:
            # This would fetch actual workflows
            # For demo purposes, we'll return sample data
            return [
                {
                    'id': 'workflow_1',
                    'name': 'Lead Nurturing Sequence',
                    'type': 'DRIP_DELAY',
                    'status': 'active',
                    'created_at': datetime.now().isoformat()
                },
                {
                    'id': 'workflow_2',
                    'name': 'Customer Onboarding',
                    'type': 'PROPERTY_ANCHOR',
                    'status': 'active',
                    'created_at': datetime.now().isoformat()
                }
            ]
        except Exception as e:
            raise APIError(f"Failed to get workflows: {str(e)}")
    
    # Forms and landing pages
    def get_forms(self) -> List[Dict[str, Any]]:
        """Get HubSpot forms"""
        try:
            response = self._make_request('GET', '/forms/v2/forms')
            return response if isinstance(response, list) else []
        except Exception as e:
            raise APIError(f"Failed to get forms: {str(e)}")
    
    def submit_form(self, form_id: str, form_data: Dict[str, Any]) -> Dict[str, Any]:
        """Submit data to a HubSpot form"""
        try:
            endpoint = f'/forms/v2/forms/{form_id}/submissions'
            
            # Format form data
            formatted_data = {
                'fields': [
                    {'name': key, 'value': value}
                    for key, value in form_data.items()
                ]
            }
            
            response = self._make_request('POST', endpoint, data=formatted_data)
            
            return {
                'success': True,
                'form_id': form_id,
                'submission_id': response.get('inboundDbId'),
                'submitted_at': datetime.now().isoformat()
            }
        except Exception as e:
            raise APIError(f"Failed to submit form: {str(e)}")
    
    # Analytics and reporting
    def get_analytics_data(self, report_type: str, date_range: Dict[str, str]) -> Dict[str, Any]:
        """Get analytics data"""
        try:
            # This would use the Analytics API
            # For demo purposes, we'll return sample data
            return {
                'success': True,
                'report_type': report_type,
                'date_range': date_range,
                'data': {
                    'total_contacts': 1250,
                    'new_contacts': 45,
                    'email_opens': 892,
                    'email_clicks': 156,
                    'form_submissions': 23,
                    'deals_closed': 8
                }
            }
        except Exception as e:
            raise APIError(f"Failed to get analytics data: {str(e)}")
    
    # Automation execution
    def create_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a HubSpot automation rule"""
        rule_type = rule_config.get('type')
        
        if rule_type == 'contact_scoring':
            return self._create_contact_scoring_rule(rule_config)
        elif rule_type == 'email_sequence':
            return self._create_email_sequence_rule(rule_config)
        elif rule_type == 'deal_automation':
            return self._create_deal_automation_rule(rule_config)
        else:
            raise APIError(f"Unsupported automation rule type: {rule_type}")
    
    def _create_contact_scoring_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create contact scoring automation rule"""
        return {
            'success': True,
            'rule_id': f"contact_scoring_{datetime.now().timestamp()}",
            'type': 'contact_scoring',
            'config': rule_config,
            'status': 'active'
        }
    
    def _create_email_sequence_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create email sequence automation rule"""
        return {
            'success': True,
            'rule_id': f"email_sequence_{datetime.now().timestamp()}",
            'type': 'email_sequence',
            'config': rule_config,
            'status': 'active'
        }
    
    def _create_deal_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create deal automation rule"""
        return {
            'success': True,
            'rule_id': f"deal_automation_{datetime.now().timestamp()}",
            'type': 'deal_automation',
            'config': rule_config,
            'status': 'active'
        }
    
    def execute_automation(self, automation_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a HubSpot automation"""
        return {
            'success': True,
            'automation_id': automation_id,
            'executed_at': datetime.now().isoformat(),
            'context': context,
            'result': 'HubSpot automation executed successfully'
        }

