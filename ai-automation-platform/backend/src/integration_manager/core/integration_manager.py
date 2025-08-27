import os
import json
import logging
from typing import Dict, List, Any, Optional, Type
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

# Import all integration connectors
from integrations.salesforce.salesforce_connector import SalesforceConnector
from integrations.hubspot.hubspot_connector import HubSpotConnector
from integrations.slack.slack_connector import SlackConnector
from integrations.teams.teams_connector import TeamsConnector
from integrations.zoom.zoom_connector import ZoomConnector
from integrations.base.integration_base import IntegrationBase, AuthenticationError, APIError

class IntegrationStatus(Enum):
    """Integration connection status"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"
    SYNCING = "syncing"
    RATE_LIMITED = "rate_limited"

class IntegrationType(Enum):
    """Supported integration types"""
    SALESFORCE = "salesforce"
    HUBSPOT = "hubspot"
    SLACK = "slack"
    TEAMS = "teams"
    ZOOM = "zoom"

@dataclass
class IntegrationConfig:
    """Integration configuration data"""
    integration_id: str
    integration_type: IntegrationType
    name: str
    config: Dict[str, Any]
    credentials: Dict[str, Any]
    status: IntegrationStatus
    created_at: datetime
    updated_at: datetime
    last_sync: Optional[datetime] = None
    error_message: Optional[str] = None
    sync_enabled: bool = True
    automation_enabled: bool = True
    webhook_url: Optional[str] = None

class IntegrationManager:
    """Central manager for all platform integrations"""
    
    def __init__(self, config_file: str = "integrations.json"):
        self.config_file = config_file
        self.integrations: Dict[str, IntegrationConfig] = {}
        self.connectors: Dict[str, IntegrationBase] = {}
        self.executor = ThreadPoolExecutor(max_workers=10)
        
        # Integration type to connector class mapping
        self.connector_classes = {
            IntegrationType.SALESFORCE: SalesforceConnector,
            IntegrationType.HUBSPOT: HubSpotConnector,
            IntegrationType.SLACK: SlackConnector,
            IntegrationType.TEAMS: TeamsConnector,
            IntegrationType.ZOOM: ZoomConnector
        }
        
        # Set up logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # Load existing integrations
        self.load_integrations()
        
        # Start background sync process
        self.sync_thread = threading.Thread(target=self._background_sync, daemon=True)
        self.sync_thread.start()
    
    def load_integrations(self):
        """Load integration configurations from file"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    data = json.load(f)
                    
                for integration_data in data.get('integrations', []):
                    config = IntegrationConfig(
                        integration_id=integration_data['integration_id'],
                        integration_type=IntegrationType(integration_data['integration_type']),
                        name=integration_data['name'],
                        config=integration_data['config'],
                        credentials=integration_data['credentials'],
                        status=IntegrationStatus(integration_data['status']),
                        created_at=datetime.fromisoformat(integration_data['created_at']),
                        updated_at=datetime.fromisoformat(integration_data['updated_at']),
                        last_sync=datetime.fromisoformat(integration_data['last_sync']) if integration_data.get('last_sync') else None,
                        error_message=integration_data.get('error_message'),
                        sync_enabled=integration_data.get('sync_enabled', True),
                        automation_enabled=integration_data.get('automation_enabled', True),
                        webhook_url=integration_data.get('webhook_url')
                    )
                    
                    self.integrations[config.integration_id] = config
                    
                    # Initialize connector if credentials are available
                    if config.credentials and config.status == IntegrationStatus.CONNECTED:
                        self._initialize_connector(config)
                        
        except Exception as e:
            self.logger.error(f"Failed to load integrations: {str(e)}")
    
    def save_integrations(self):
        """Save integration configurations to file"""
        try:
            data = {
                'integrations': [
                    {
                        **asdict(config),
                        'integration_type': config.integration_type.value,
                        'status': config.status.value,
                        'created_at': config.created_at.isoformat(),
                        'updated_at': config.updated_at.isoformat(),
                        'last_sync': config.last_sync.isoformat() if config.last_sync else None
                    }
                    for config in self.integrations.values()
                ]
            }
            
            with open(self.config_file, 'w') as f:
                json.dump(data, f, indent=2)
                
        except Exception as e:
            self.logger.error(f"Failed to save integrations: {str(e)}")
    
    def create_integration(self, integration_type: IntegrationType, name: str, config: Dict[str, Any]) -> str:
        """Create a new integration"""
        integration_id = f"{integration_type.value}_{datetime.now().timestamp()}"
        
        integration_config = IntegrationConfig(
            integration_id=integration_id,
            integration_type=integration_type,
            name=name,
            config=config,
            credentials={},
            status=IntegrationStatus.DISCONNECTED,
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        self.integrations[integration_id] = integration_config
        self.save_integrations()
        
        self.logger.info(f"Created integration: {name} ({integration_type.value})")
        return integration_id
    
    def authenticate_integration(self, integration_id: str, credentials: Dict[str, Any]) -> Dict[str, Any]:
        """Authenticate an integration"""
        if integration_id not in self.integrations:
            raise ValueError(f"Integration {integration_id} not found")
        
        config = self.integrations[integration_id]
        config.status = IntegrationStatus.CONNECTING
        config.error_message = None
        
        try:
            # Initialize connector
            connector = self._initialize_connector(config)
            
            # Authenticate
            auth_result = connector.authenticate(credentials)
            
            if auth_result.get('success'):
                config.credentials = credentials
                config.status = IntegrationStatus.CONNECTED
                config.updated_at = datetime.now()
                
                # Store connector
                self.connectors[integration_id] = connector
                
                # Test connection
                test_result = connector.test_connection()
                if not test_result.get('success'):
                    config.status = IntegrationStatus.ERROR
                    config.error_message = test_result.get('error', 'Connection test failed')
                
                self.save_integrations()
                
                self.logger.info(f"Successfully authenticated integration: {config.name}")
                return {
                    'success': True,
                    'integration_id': integration_id,
                    'status': config.status.value,
                    'auth_result': auth_result
                }
            else:
                config.status = IntegrationStatus.ERROR
                config.error_message = auth_result.get('error', 'Authentication failed')
                self.save_integrations()
                
                return {
                    'success': False,
                    'error': config.error_message
                }
                
        except Exception as e:
            config.status = IntegrationStatus.ERROR
            config.error_message = str(e)
            self.save_integrations()
            
            self.logger.error(f"Authentication failed for {config.name}: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _initialize_connector(self, config: IntegrationConfig) -> IntegrationBase:
        """Initialize a connector for an integration"""
        connector_class = self.connector_classes.get(config.integration_type)
        if not connector_class:
            raise ValueError(f"Unsupported integration type: {config.integration_type}")
        
        return connector_class(config.config)
    
    def get_integration(self, integration_id: str) -> Optional[IntegrationConfig]:
        """Get integration configuration"""
        return self.integrations.get(integration_id)
    
    def get_all_integrations(self) -> List[IntegrationConfig]:
        """Get all integration configurations"""
        return list(self.integrations.values())
    
    def get_connected_integrations(self) -> List[IntegrationConfig]:
        """Get all connected integrations"""
        return [
            config for config in self.integrations.values()
            if config.status == IntegrationStatus.CONNECTED
        ]
    
    def disconnect_integration(self, integration_id: str) -> Dict[str, Any]:
        """Disconnect an integration"""
        if integration_id not in self.integrations:
            return {'success': False, 'error': 'Integration not found'}
        
        config = self.integrations[integration_id]
        config.status = IntegrationStatus.DISCONNECTED
        config.credentials = {}
        config.updated_at = datetime.now()
        
        # Remove connector
        if integration_id in self.connectors:
            del self.connectors[integration_id]
        
        self.save_integrations()
        
        self.logger.info(f"Disconnected integration: {config.name}")
        return {'success': True, 'integration_id': integration_id}
    
    def delete_integration(self, integration_id: str) -> Dict[str, Any]:
        """Delete an integration"""
        if integration_id not in self.integrations:
            return {'success': False, 'error': 'Integration not found'}
        
        config = self.integrations[integration_id]
        
        # Disconnect first
        self.disconnect_integration(integration_id)
        
        # Remove from integrations
        del self.integrations[integration_id]
        self.save_integrations()
        
        self.logger.info(f"Deleted integration: {config.name}")
        return {'success': True, 'integration_id': integration_id}
    
    def execute_integration_method(self, integration_id: str, method_name: str, **kwargs) -> Dict[str, Any]:
        """Execute a method on an integration connector"""
        if integration_id not in self.connectors:
            return {'success': False, 'error': 'Integration not connected'}
        
        connector = self.connectors[integration_id]
        
        try:
            if hasattr(connector, method_name):
                method = getattr(connector, method_name)
                result = method(**kwargs)
                
                return {
                    'success': True,
                    'result': result,
                    'integration_id': integration_id,
                    'method': method_name
                }
            else:
                return {
                    'success': False,
                    'error': f'Method {method_name} not found on connector'
                }
                
        except Exception as e:
            self.logger.error(f"Method execution failed for {integration_id}.{method_name}: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_integration_capabilities(self, integration_id: str) -> List[str]:
        """Get automation capabilities for an integration"""
        if integration_id not in self.connectors:
            return []
        
        connector = self.connectors[integration_id]
        
        try:
            return connector.get_automation_capabilities()
        except Exception as e:
            self.logger.error(f"Failed to get capabilities for {integration_id}: {str(e)}")
            return []
    
    def create_cross_platform_automation(self, automation_config: Dict[str, Any]) -> Dict[str, Any]:
        """Create automation that spans multiple platforms"""
        automation_id = f"automation_{datetime.now().timestamp()}"
        
        try:
            # Validate that all required integrations are connected
            required_integrations = automation_config.get('integrations', [])
            for integration_id in required_integrations:
                if integration_id not in self.connectors:
                    return {
                        'success': False,
                        'error': f'Integration {integration_id} not connected'
                    }
            
            # Store automation configuration
            automation_data = {
                'automation_id': automation_id,
                'name': automation_config.get('name', 'Cross-Platform Automation'),
                'description': automation_config.get('description', ''),
                'integrations': required_integrations,
                'triggers': automation_config.get('triggers', []),
                'actions': automation_config.get('actions', []),
                'conditions': automation_config.get('conditions', []),
                'enabled': automation_config.get('enabled', True),
                'created_at': datetime.now().isoformat()
            }
            
            # Save automation (in a real implementation, this would go to a database)
            self._save_automation(automation_data)
            
            self.logger.info(f"Created cross-platform automation: {automation_data['name']}")
            return {
                'success': True,
                'automation_id': automation_id,
                'automation': automation_data
            }
            
        except Exception as e:
            self.logger.error(f"Failed to create automation: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def execute_automation(self, automation_id: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """Execute a cross-platform automation"""
        try:
            # Load automation configuration
            automation_data = self._load_automation(automation_id)
            if not automation_data:
                return {
                    'success': False,
                    'error': 'Automation not found'
                }
            
            if not automation_data.get('enabled', True):
                return {
                    'success': False,
                    'error': 'Automation is disabled'
                }
            
            # Execute automation actions
            results = []
            for action in automation_data.get('actions', []):
                integration_id = action.get('integration_id')
                method_name = action.get('method')
                parameters = action.get('parameters', {})
                
                # Merge context into parameters
                if context:
                    parameters.update(context)
                
                result = self.execute_integration_method(integration_id, method_name, **parameters)
                results.append({
                    'action': action,
                    'result': result
                })
            
            return {
                'success': True,
                'automation_id': automation_id,
                'executed_at': datetime.now().isoformat(),
                'results': results
            }
            
        except Exception as e:
            self.logger.error(f"Failed to execute automation {automation_id}: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def sync_integration_data(self, integration_id: str) -> Dict[str, Any]:
        """Sync data for a specific integration"""
        if integration_id not in self.integrations:
            return {'success': False, 'error': 'Integration not found'}
        
        config = self.integrations[integration_id]
        
        if not config.sync_enabled:
            return {'success': False, 'error': 'Sync disabled for this integration'}
        
        if integration_id not in self.connectors:
            return {'success': False, 'error': 'Integration not connected'}
        
        try:
            config.status = IntegrationStatus.SYNCING
            
            # Perform sync operations based on integration type
            sync_result = self._perform_sync(integration_id, config)
            
            config.last_sync = datetime.now()
            config.status = IntegrationStatus.CONNECTED
            config.error_message = None
            
            self.save_integrations()
            
            return {
                'success': True,
                'integration_id': integration_id,
                'sync_result': sync_result,
                'synced_at': config.last_sync.isoformat()
            }
            
        except Exception as e:
            config.status = IntegrationStatus.ERROR
            config.error_message = f"Sync failed: {str(e)}"
            self.save_integrations()
            
            self.logger.error(f"Sync failed for {integration_id}: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def _perform_sync(self, integration_id: str, config: IntegrationConfig) -> Dict[str, Any]:
        """Perform sync operations for an integration"""
        connector = self.connectors[integration_id]
        
        sync_result = {
            'integration_type': config.integration_type.value,
            'synced_data': {}
        }
        
        # Sync based on integration type
        if config.integration_type == IntegrationType.SALESFORCE:
            # Sync Salesforce data
            sync_result['synced_data'] = {
                'leads': len(connector.get_leads()),
                'opportunities': len(connector.get_opportunities()),
                'contacts': len(connector.get_contacts())
            }
            
        elif config.integration_type == IntegrationType.HUBSPOT:
            # Sync HubSpot data
            sync_result['synced_data'] = {
                'contacts': len(connector.get_contacts()),
                'companies': len(connector.get_companies()),
                'deals': len(connector.get_deals())
            }
            
        elif config.integration_type == IntegrationType.SLACK:
            # Sync Slack data
            sync_result['synced_data'] = {
                'channels': len(connector.get_channels()),
                'users': len(connector.get_users())
            }
            
        elif config.integration_type == IntegrationType.TEAMS:
            # Sync Teams data
            sync_result['synced_data'] = {
                'teams': len(connector.get_teams()),
                'meetings': len(connector.get_meetings())
            }
            
        elif config.integration_type == IntegrationType.ZOOM:
            # Sync Zoom data
            sync_result['synced_data'] = {
                'meetings': len(connector.get_meetings()),
                'users': len(connector.get_users())
            }
        
        return sync_result
    
    def _background_sync(self):
        """Background process for periodic sync"""
        while True:
            try:
                # Sync all connected integrations every 30 minutes
                for integration_id, config in self.integrations.items():
                    if (config.status == IntegrationStatus.CONNECTED and 
                        config.sync_enabled and
                        integration_id in self.connectors):
                        
                        # Check if sync is needed (every 30 minutes)
                        if (not config.last_sync or 
                            datetime.now() - config.last_sync > timedelta(minutes=30)):
                            
                            self.logger.info(f"Background sync for {config.name}")
                            self.sync_integration_data(integration_id)
                
                # Sleep for 5 minutes before next check
                threading.Event().wait(300)
                
            except Exception as e:
                self.logger.error(f"Background sync error: {str(e)}")
                threading.Event().wait(60)  # Wait 1 minute on error
    
    def get_integration_analytics(self, integration_id: str, date_range: Dict[str, str] = None) -> Dict[str, Any]:
        """Get analytics data for an integration"""
        if integration_id not in self.connectors:
            return {'success': False, 'error': 'Integration not connected'}
        
        connector = self.connectors[integration_id]
        config = self.integrations[integration_id]
        
        try:
            analytics_data = {
                'integration_id': integration_id,
                'integration_name': config.name,
                'integration_type': config.integration_type.value,
                'status': config.status.value,
                'last_sync': config.last_sync.isoformat() if config.last_sync else None,
                'data': {}
            }
            
            # Get analytics based on integration type
            if hasattr(connector, 'get_analytics_data'):
                analytics_data['data'] = connector.get_analytics_data('overview', date_range or {})
            
            return {
                'success': True,
                'analytics': analytics_data
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get analytics for {integration_id}: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get overall system health status"""
        total_integrations = len(self.integrations)
        connected_integrations = len([
            config for config in self.integrations.values()
            if config.status == IntegrationStatus.CONNECTED
        ])
        error_integrations = len([
            config for config in self.integrations.values()
            if config.status == IntegrationStatus.ERROR
        ])
        
        return {
            'total_integrations': total_integrations,
            'connected_integrations': connected_integrations,
            'error_integrations': error_integrations,
            'health_score': (connected_integrations / total_integrations * 100) if total_integrations > 0 else 100,
            'status': 'healthy' if error_integrations == 0 else 'degraded' if error_integrations < total_integrations / 2 else 'critical',
            'last_updated': datetime.now().isoformat()
        }
    
    def _save_automation(self, automation_data: Dict[str, Any]):
        """Save automation configuration (placeholder for database)"""
        # In a real implementation, this would save to a database
        automations_file = "automations.json"
        
        try:
            automations = []
            if os.path.exists(automations_file):
                with open(automations_file, 'r') as f:
                    automations = json.load(f)
            
            automations.append(automation_data)
            
            with open(automations_file, 'w') as f:
                json.dump(automations, f, indent=2)
                
        except Exception as e:
            self.logger.error(f"Failed to save automation: {str(e)}")
    
    def _load_automation(self, automation_id: str) -> Optional[Dict[str, Any]]:
        """Load automation configuration (placeholder for database)"""
        automations_file = "automations.json"
        
        try:
            if os.path.exists(automations_file):
                with open(automations_file, 'r') as f:
                    automations = json.load(f)
                
                for automation in automations:
                    if automation.get('automation_id') == automation_id:
                        return automation
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to load automation: {str(e)}")
            return None

