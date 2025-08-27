import os
import base64
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from urllib.parse import urlencode
import json

from ..base.integration_base import OAuthIntegration, AuthenticationError, APIError

class SalesforceConnector(OAuthIntegration):
    """Salesforce CRM and CPQ integration connector"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.instance_url = None
        self.api_version = config.get('api_version', 'v58.0')
        
    def _get_base_url(self) -> str:
        """Get Salesforce API base URL"""
        if self.instance_url:
            return f"{self.instance_url}/services/data/{self.api_version}"
        return f"https://login.salesforce.com/services/data/{self.api_version}"
    
    def get_required_config_keys(self) -> List[str]:
        """Required configuration keys for Salesforce"""
        return ['client_id', 'client_secret', 'redirect_uri']
    
    def get_oauth_url(self, redirect_uri: str, state: str = None) -> str:
        """Get Salesforce OAuth authorization URL"""
        params = {
            'response_type': 'code',
            'client_id': self.config['client_id'],
            'redirect_uri': redirect_uri,
            'scope': 'full refresh_token offline_access'
        }
        
        if state:
            params['state'] = state
        
        return f"https://login.salesforce.com/services/oauth2/authorize?{urlencode(params)}"
    
    def exchange_code_for_token(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        """Exchange authorization code for access token"""
        token_url = "https://login.salesforce.com/services/oauth2/token"
        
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
            self.instance_url = token_data['instance_url']
            
            # Calculate expiration time (Salesforce tokens typically last 2 hours)
            expires_in = token_data.get('issued_at', datetime.now().timestamp())
            self.token_expires_at = float(expires_in) + 7200  # 2 hours
            
            # Set authentication headers
            self.auth_headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            # Update base URL with instance URL
            self.base_url = self._get_base_url()
            
            return {
                'success': True,
                'access_token': self.access_token,
                'instance_url': self.instance_url,
                'expires_at': self.token_expires_at
            }
            
        except Exception as e:
            raise AuthenticationError(f"Failed to exchange code for token: {str(e)}")
    
    def authenticate(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate with Salesforce using various methods"""
        auth_method = credentials.get('method', 'oauth')
        
        if auth_method == 'oauth':
            # OAuth flow - return authorization URL
            redirect_uri = credentials.get('redirect_uri', self.config['redirect_uri'])
            auth_url = self.get_oauth_url(redirect_uri)
            
            return {
                'success': True,
                'auth_method': 'oauth',
                'auth_url': auth_url,
                'message': 'Please visit the auth_url to complete OAuth flow'
            }
            
        elif auth_method == 'username_password':
            # Username/password flow (for development/testing)
            return self._authenticate_username_password(credentials)
            
        elif auth_method == 'token':
            # Direct token authentication
            return self._authenticate_with_token(credentials)
            
        else:
            raise AuthenticationError(f"Unsupported authentication method: {auth_method}")
    
    def _authenticate_username_password(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate using username/password flow"""
        username = credentials.get('username')
        password = credentials.get('password')
        security_token = credentials.get('security_token', '')
        
        if not username or not password:
            raise AuthenticationError("Username and password are required")
        
        token_url = "https://login.salesforce.com/services/oauth2/token"
        
        data = {
            'grant_type': 'password',
            'client_id': self.config['client_id'],
            'client_secret': self.config['client_secret'],
            'username': username,
            'password': password + security_token
        }
        
        try:
            response = self.session.post(token_url, data=data)
            response.raise_for_status()
            
            token_data = response.json()
            
            self.access_token = token_data['access_token']
            self.instance_url = token_data['instance_url']
            
            self.auth_headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            self.base_url = self._get_base_url()
            
            return {
                'success': True,
                'access_token': self.access_token,
                'instance_url': self.instance_url,
                'auth_method': 'username_password'
            }
            
        except Exception as e:
            raise AuthenticationError(f"Username/password authentication failed: {str(e)}")
    
    def _authenticate_with_token(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate with existing access token"""
        access_token = credentials.get('access_token')
        instance_url = credentials.get('instance_url')
        
        if not access_token or not instance_url:
            raise AuthenticationError("Access token and instance URL are required")
        
        self.access_token = access_token
        self.instance_url = instance_url
        
        self.auth_headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
        
        self.base_url = self._get_base_url()
        
        # Test the token
        test_result = self.test_connection()
        if not test_result.get('success'):
            raise AuthenticationError("Invalid access token")
        
        return {
            'success': True,
            'access_token': self.access_token,
            'instance_url': self.instance_url,
            'auth_method': 'token'
        }
    
    def test_connection(self) -> Dict[str, Any]:
        """Test connection to Salesforce"""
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
            # Get user identity
            identity_response = self._make_request('GET', '/sobjects/User/me')
            
            return {
                'id': identity_response.get('Id'),
                'name': identity_response.get('Name'),
                'email': identity_response.get('Email'),
                'username': identity_response.get('Username'),
                'profile': identity_response.get('Profile', {}).get('Name'),
                'organization': identity_response.get('CompanyName')
            }
        except Exception as e:
            raise APIError(f"Failed to get user info: {str(e)}")
    
    # Salesforce-specific CRUD operations
    def create_record(self, record_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Salesforce record"""
        try:
            response = self._make_request('POST', f'/sobjects/{record_type}/', data=data)
            return {
                'success': True,
                'id': response.get('id'),
                'record_type': record_type,
                'created': True
            }
        except Exception as e:
            raise APIError(f"Failed to create {record_type}: {str(e)}")
    
    def get_record(self, record_type: str, record_id: str, fields: Optional[List[str]] = None) -> Dict[str, Any]:
        """Get a Salesforce record"""
        try:
            endpoint = f'/sobjects/{record_type}/{record_id}'
            params = {}
            
            if fields:
                params['fields'] = ','.join(fields)
            
            response = self._make_request('GET', endpoint, params=params)
            return response
        except Exception as e:
            raise APIError(f"Failed to get {record_type} {record_id}: {str(e)}")
    
    def update_record(self, record_type: str, record_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Update a Salesforce record"""
        try:
            endpoint = f'/sobjects/{record_type}/{record_id}'
            self._make_request('PATCH', endpoint, data=data)
            
            return {
                'success': True,
                'id': record_id,
                'record_type': record_type,
                'updated': True
            }
        except Exception as e:
            raise APIError(f"Failed to update {record_type} {record_id}: {str(e)}")
    
    def delete_record(self, record_type: str, record_id: str) -> Dict[str, Any]:
        """Delete a Salesforce record"""
        try:
            endpoint = f'/sobjects/{record_type}/{record_id}'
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
        """Search Salesforce records using SOQL"""
        try:
            # Build SOQL query
            soql_query = self._build_soql_query(record_type, query)
            
            response = self._make_request('GET', '/query/', params={'q': soql_query})
            
            return response.get('records', [])
        except Exception as e:
            raise APIError(f"Failed to search {record_type}: {str(e)}")
    
    def _build_soql_query(self, record_type: str, query: Dict[str, Any]) -> str:
        """Build SOQL query from search parameters"""
        fields = query.get('fields', ['Id', 'Name'])
        conditions = query.get('conditions', {})
        limit = query.get('limit', 100)
        order_by = query.get('order_by', 'CreatedDate DESC')
        
        # Build SELECT clause
        select_clause = f"SELECT {','.join(fields)}"
        
        # Build FROM clause
        from_clause = f"FROM {record_type}"
        
        # Build WHERE clause
        where_conditions = []
        for field, value in conditions.items():
            if isinstance(value, str):
                where_conditions.append(f"{field} = '{value}'")
            elif isinstance(value, (int, float)):
                where_conditions.append(f"{field} = {value}")
            elif isinstance(value, dict):
                # Handle operators like {'>=': '2023-01-01'}
                for operator, operand in value.items():
                    if isinstance(operand, str):
                        where_conditions.append(f"{field} {operator} '{operand}'")
                    else:
                        where_conditions.append(f"{field} {operator} {operand}")
        
        where_clause = f"WHERE {' AND '.join(where_conditions)}" if where_conditions else ""
        
        # Build complete query
        query_parts = [select_clause, from_clause]
        if where_clause:
            query_parts.append(where_clause)
        
        query_parts.append(f"ORDER BY {order_by}")
        query_parts.append(f"LIMIT {limit}")
        
        return ' '.join(query_parts)
    
    # Salesforce-specific automation methods
    def get_automation_capabilities(self) -> List[str]:
        """Get Salesforce automation capabilities"""
        return [
            'lead_management',
            'opportunity_tracking',
            'contact_sync',
            'report_generation',
            'workflow_automation',
            'cpq_quote_generation',
            'email_automation',
            'task_automation',
            'data_import_export',
            'custom_object_management'
        ]
    
    def create_lead(self, lead_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new lead"""
        required_fields = ['LastName', 'Company']
        for field in required_fields:
            if field not in lead_data:
                raise APIError(f"Required field missing: {field}")
        
        return self.create_record('Lead', lead_data)
    
    def create_opportunity(self, opportunity_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new opportunity"""
        required_fields = ['Name', 'StageName', 'CloseDate']
        for field in required_fields:
            if field not in opportunity_data:
                raise APIError(f"Required field missing: {field}")
        
        return self.create_record('Opportunity', opportunity_data)
    
    def create_contact(self, contact_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new contact"""
        required_fields = ['LastName']
        for field in required_fields:
            if field not in contact_data:
                raise APIError(f"Required field missing: {field}")
        
        return self.create_record('Contact', contact_data)
    
    def get_leads(self, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Get leads with optional filters"""
        query = {
            'fields': ['Id', 'Name', 'Email', 'Company', 'Status', 'CreatedDate'],
            'conditions': filters or {},
            'limit': 200
        }
        return self.search_records('Lead', query)
    
    def get_opportunities(self, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Get opportunities with optional filters"""
        query = {
            'fields': ['Id', 'Name', 'Amount', 'StageName', 'CloseDate', 'CreatedDate'],
            'conditions': filters or {},
            'limit': 200
        }
        return self.search_records('Opportunity', query)
    
    def get_contacts(self, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Get contacts with optional filters"""
        query = {
            'fields': ['Id', 'Name', 'Email', 'Phone', 'Account.Name', 'CreatedDate'],
            'conditions': filters or {},
            'limit': 200
        }
        return self.search_records('Contact', query)
    
    # CPQ-specific methods
    def create_quote(self, quote_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a CPQ quote"""
        # This would integrate with Salesforce CPQ
        # For now, we'll create a basic quote record
        required_fields = ['Name', 'OpportunityId']
        for field in required_fields:
            if field not in quote_data:
                raise APIError(f"Required field missing: {field}")
        
        return self.create_record('Quote', quote_data)
    
    def get_quotes(self, filters: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """Get quotes with optional filters"""
        query = {
            'fields': ['Id', 'Name', 'Status', 'GrandTotal', 'CreatedDate'],
            'conditions': filters or {},
            'limit': 100
        }
        return self.search_records('Quote', query)
    
    # Reporting methods
    def run_report(self, report_id: str) -> Dict[str, Any]:
        """Run a Salesforce report"""
        try:
            endpoint = f'/analytics/reports/{report_id}'
            response = self._make_request('GET', endpoint)
            
            return {
                'success': True,
                'report_id': report_id,
                'data': response
            }
        except Exception as e:
            raise APIError(f"Failed to run report {report_id}: {str(e)}")
    
    def get_reports(self) -> List[Dict[str, Any]]:
        """Get available reports"""
        try:
            response = self._make_request('GET', '/analytics/reports')
            return response.get('reports', [])
        except Exception as e:
            raise APIError(f"Failed to get reports: {str(e)}")
    
    # Bulk operations
    def bulk_create_leads(self, leads_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Create multiple leads in bulk"""
        return self.bulk_create('Lead', leads_data)
    
    def bulk_update_opportunities(self, opportunities_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Update multiple opportunities in bulk"""
        return self.bulk_update('Opportunity', opportunities_data)
    
    # Automation workflows
    def create_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Salesforce automation rule"""
        rule_type = rule_config.get('type')
        
        if rule_type == 'lead_assignment':
            return self._create_lead_assignment_rule(rule_config)
        elif rule_type == 'opportunity_update':
            return self._create_opportunity_update_rule(rule_config)
        elif rule_type == 'email_alert':
            return self._create_email_alert_rule(rule_config)
        else:
            raise APIError(f"Unsupported automation rule type: {rule_type}")
    
    def _create_lead_assignment_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create lead assignment automation rule"""
        # This would typically create a Salesforce Flow or Process Builder rule
        # For demo purposes, we'll return a simulated response
        return {
            'success': True,
            'rule_id': f"lead_assignment_{datetime.now().timestamp()}",
            'type': 'lead_assignment',
            'config': rule_config,
            'status': 'active'
        }
    
    def _create_opportunity_update_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create opportunity update automation rule"""
        return {
            'success': True,
            'rule_id': f"opportunity_update_{datetime.now().timestamp()}",
            'type': 'opportunity_update',
            'config': rule_config,
            'status': 'active'
        }
    
    def _create_email_alert_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create email alert automation rule"""
        return {
            'success': True,
            'rule_id': f"email_alert_{datetime.now().timestamp()}",
            'type': 'email_alert',
            'config': rule_config,
            'status': 'active'
        }
    
    def execute_automation(self, automation_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a Salesforce automation"""
        # This would trigger the actual automation
        # For demo purposes, we'll simulate execution
        return {
            'success': True,
            'automation_id': automation_id,
            'executed_at': datetime.now().isoformat(),
            'context': context,
            'result': 'Automation executed successfully'
        }

