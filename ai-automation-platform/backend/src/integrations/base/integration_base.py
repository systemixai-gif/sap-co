from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import json
import logging
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

class IntegrationError(Exception):
    """Custom exception for integration errors"""
    pass

class AuthenticationError(IntegrationError):
    """Authentication-related errors"""
    pass

class RateLimitError(IntegrationError):
    """Rate limiting errors"""
    pass

class APIError(IntegrationError):
    """General API errors"""
    pass

class BaseIntegration(ABC):
    """Base class for all platform integrations"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.logger = logging.getLogger(f"{self.__class__.__name__}")
        self.session = self._create_session()
        self.base_url = self._get_base_url()
        self.auth_headers = {}
        self.rate_limit_info = {}
        
    def _create_session(self) -> requests.Session:
        """Create a requests session with retry strategy"""
        session = requests.Session()
        
        # Retry strategy
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        return session
    
    @abstractmethod
    def _get_base_url(self) -> str:
        """Get the base URL for the API"""
        pass
    
    @abstractmethod
    def authenticate(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate with the platform"""
        pass
    
    @abstractmethod
    def test_connection(self) -> Dict[str, Any]:
        """Test the connection to the platform"""
        pass
    
    @abstractmethod
    def get_user_info(self) -> Dict[str, Any]:
        """Get current user information"""
        pass
    
    def _make_request(
        self, 
        method: str, 
        endpoint: str, 
        data: Optional[Dict] = None,
        params: Optional[Dict] = None,
        headers: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Make an authenticated API request"""
        
        url = f"{self.base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        
        # Merge headers
        request_headers = {**self.auth_headers}
        if headers:
            request_headers.update(headers)
        
        try:
            response = self.session.request(
                method=method,
                url=url,
                json=data,
                params=params,
                headers=request_headers,
                timeout=30
            )
            
            # Update rate limit info if available
            self._update_rate_limit_info(response)
            
            # Handle different response codes
            if response.status_code == 401:
                raise AuthenticationError("Authentication failed - invalid credentials")
            elif response.status_code == 429:
                raise RateLimitError("Rate limit exceeded")
            elif response.status_code >= 400:
                error_msg = f"API error {response.status_code}: {response.text}"
                raise APIError(error_msg)
            
            # Try to parse JSON response
            try:
                return response.json()
            except json.JSONDecodeError:
                return {"raw_response": response.text, "status_code": response.status_code}
                
        except requests.exceptions.RequestException as e:
            raise IntegrationError(f"Request failed: {str(e)}")
    
    def _update_rate_limit_info(self, response: requests.Response):
        """Update rate limit information from response headers"""
        rate_limit_headers = [
            'X-RateLimit-Limit',
            'X-RateLimit-Remaining', 
            'X-RateLimit-Reset',
            'Retry-After'
        ]
        
        for header in rate_limit_headers:
            if header in response.headers:
                self.rate_limit_info[header.lower().replace('-', '_')] = response.headers[header]
    
    def get_rate_limit_info(self) -> Dict[str, Any]:
        """Get current rate limit information"""
        return self.rate_limit_info.copy()
    
    def is_authenticated(self) -> bool:
        """Check if the integration is authenticated"""
        return bool(self.auth_headers)
    
    # Common CRUD operations that can be overridden
    def create_record(self, record_type: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new record"""
        raise NotImplementedError("create_record not implemented for this integration")
    
    def get_record(self, record_type: str, record_id: str) -> Dict[str, Any]:
        """Get a specific record"""
        raise NotImplementedError("get_record not implemented for this integration")
    
    def update_record(self, record_type: str, record_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing record"""
        raise NotImplementedError("update_record not implemented for this integration")
    
    def delete_record(self, record_type: str, record_id: str) -> Dict[str, Any]:
        """Delete a record"""
        raise NotImplementedError("delete_record not implemented for this integration")
    
    def search_records(self, record_type: str, query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Search for records"""
        raise NotImplementedError("search_records not implemented for this integration")
    
    # Automation-specific methods
    def get_automation_capabilities(self) -> List[str]:
        """Get list of automation capabilities supported by this integration"""
        return [
            'data_sync',
            'webhook_notifications',
            'scheduled_tasks',
            'real_time_updates'
        ]
    
    def create_automation_rule(self, rule_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create an automation rule"""
        raise NotImplementedError("create_automation_rule not implemented for this integration")
    
    def execute_automation(self, automation_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute an automation"""
        raise NotImplementedError("execute_automation not implemented for this integration")
    
    # Webhook support
    def register_webhook(self, webhook_url: str, events: List[str]) -> Dict[str, Any]:
        """Register a webhook for real-time notifications"""
        raise NotImplementedError("register_webhook not implemented for this integration")
    
    def unregister_webhook(self, webhook_id: str) -> Dict[str, Any]:
        """Unregister a webhook"""
        raise NotImplementedError("unregister_webhook not implemented for this integration")
    
    # Bulk operations
    def bulk_create(self, record_type: str, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Create multiple records in bulk"""
        results = []
        for record in records:
            try:
                result = self.create_record(record_type, record)
                results.append({"success": True, "data": result})
            except Exception as e:
                results.append({"success": False, "error": str(e)})
        
        return {
            "total": len(records),
            "successful": sum(1 for r in results if r["success"]),
            "failed": sum(1 for r in results if not r["success"]),
            "results": results
        }
    
    def bulk_update(self, record_type: str, updates: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Update multiple records in bulk"""
        results = []
        for update in updates:
            try:
                record_id = update.pop('id')
                result = self.update_record(record_type, record_id, update)
                results.append({"success": True, "data": result})
            except Exception as e:
                results.append({"success": False, "error": str(e)})
        
        return {
            "total": len(updates),
            "successful": sum(1 for r in results if r["success"]),
            "failed": sum(1 for r in results if not r["success"]),
            "results": results
        }
    
    # Data export/import
    def export_data(self, record_type: str, filters: Optional[Dict] = None) -> Dict[str, Any]:
        """Export data from the platform"""
        try:
            records = self.search_records(record_type, filters or {})
            return {
                "success": True,
                "record_type": record_type,
                "count": len(records),
                "data": records,
                "exported_at": datetime.now().isoformat()
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def import_data(self, record_type: str, data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Import data to the platform"""
        return self.bulk_create(record_type, data)
    
    # Utility methods
    def get_integration_info(self) -> Dict[str, Any]:
        """Get integration information and status"""
        return {
            "integration_type": self.__class__.__name__,
            "base_url": self.base_url,
            "authenticated": self.is_authenticated(),
            "rate_limit_info": self.get_rate_limit_info(),
            "capabilities": self.get_automation_capabilities(),
            "config_keys": list(self.config.keys())
        }
    
    def validate_config(self) -> Tuple[bool, List[str]]:
        """Validate integration configuration"""
        errors = []
        
        # Check required config keys (to be overridden by subclasses)
        required_keys = self.get_required_config_keys()
        for key in required_keys:
            if key not in self.config:
                errors.append(f"Missing required configuration: {key}")
        
        return len(errors) == 0, errors
    
    def get_required_config_keys(self) -> List[str]:
        """Get list of required configuration keys"""
        return []  # To be overridden by subclasses
    
    def cleanup(self):
        """Cleanup resources"""
        if hasattr(self, 'session'):
            self.session.close()

class OAuthIntegration(BaseIntegration):
    """Base class for OAuth-based integrations"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.access_token = None
        self.refresh_token = None
        self.token_expires_at = None
    
    @abstractmethod
    def get_oauth_url(self, redirect_uri: str, state: str = None) -> str:
        """Get OAuth authorization URL"""
        pass
    
    @abstractmethod
    def exchange_code_for_token(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        """Exchange authorization code for access token"""
        pass
    
    def refresh_access_token(self) -> Dict[str, Any]:
        """Refresh the access token"""
        if not self.refresh_token:
            raise AuthenticationError("No refresh token available")
        
        # To be implemented by subclasses
        raise NotImplementedError("refresh_access_token not implemented")
    
    def is_token_expired(self) -> bool:
        """Check if the access token is expired"""
        if not self.token_expires_at:
            return False
        
        return datetime.now().timestamp() >= self.token_expires_at
    
    def ensure_valid_token(self):
        """Ensure we have a valid access token"""
        if self.is_token_expired():
            self.refresh_access_token()

class APIKeyIntegration(BaseIntegration):
    """Base class for API key-based integrations"""
    
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.api_key = config.get('api_key')
    
    def authenticate(self, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate using API key"""
        api_key = credentials.get('api_key')
        if not api_key:
            raise AuthenticationError("API key is required")
        
        self.api_key = api_key
        self._set_auth_headers()
        
        # Test the connection
        return self.test_connection()
    
    @abstractmethod
    def _set_auth_headers(self):
        """Set authentication headers for API key"""
        pass

