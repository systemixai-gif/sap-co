from flask import Blueprint, request, jsonify
from datetime import datetime, timedelta
import json
import random
from src.services.learning_service import LearningService

integrations_bp = Blueprint('integrations', __name__)
learning_service = LearningService()

# In-memory storage for demo (in production, use database)
integrations_storage = {}
integration_logs = {}

# Initialize default integrations
def _initialize_default_integrations():
    """Initialize default integration configurations"""
    default_integrations = [
        {
            'id': 'salesforce',
            'name': 'Salesforce',
            'type': 'salesforce',
            'category': 'crm',
            'description': 'Customer Relationship Management and Sales Automation',
            'status': 'disconnected',
            'capabilities': [
                'Lead Management',
                'Opportunity Tracking',
                'Contact Synchronization',
                'Report Generation',
                'Workflow Automation'
            ],
            'configuration': {},
            'last_sync': None,
            'created_at': datetime.now().isoformat()
        },
        {
            'id': 'hubspot',
            'name': 'HubSpot',
            'type': 'hubspot',
            'category': 'marketing',
            'description': 'Marketing Automation and Customer Relationship Management',
            'status': 'disconnected',
            'capabilities': [
                'Email Marketing',
                'Lead Scoring',
                'Contact Management',
                'Analytics Dashboard',
                'Campaign Automation'
            ],
            'configuration': {},
            'last_sync': None,
            'created_at': datetime.now().isoformat()
        },
        {
            'id': 'slack',
            'name': 'Slack',
            'type': 'slack',
            'category': 'communication',
            'description': 'Team Communication and Collaboration Platform',
            'status': 'disconnected',
            'capabilities': [
                'Message Automation',
                'Channel Management',
                'Notification Routing',
                'File Sharing',
                'Bot Integration'
            ],
            'configuration': {},
            'last_sync': None,
            'created_at': datetime.now().isoformat()
        },
        {
            'id': 'teams',
            'name': 'Microsoft Teams',
            'type': 'teams',
            'category': 'communication',
            'description': 'Microsoft Teams for Business Communication',
            'status': 'disconnected',
            'capabilities': [
                'Meeting Automation',
                'Team Notifications',
                'File Collaboration',
                'Calendar Integration',
                'Task Management'
            ],
            'configuration': {},
            'last_sync': None,
            'created_at': datetime.now().isoformat()
        },
        {
            'id': 'zoom',
            'name': 'Zoom',
            'type': 'zoom',
            'category': 'video_conferencing',
            'description': 'Video Conferencing and Meeting Management',
            'status': 'disconnected',
            'capabilities': [
                'Meeting Scheduling',
                'Participant Management',
                'Recording Automation',
                'Webinar Setup',
                'Calendar Sync'
            ],
            'configuration': {},
            'last_sync': None,
            'created_at': datetime.now().isoformat()
        }
    ]
    
    for integration in default_integrations:
        integrations_storage[integration['id']] = integration

# Initialize on module load
_initialize_default_integrations()

@integrations_bp.route('/', methods=['GET'])
def get_integrations():
    """Get all available integrations"""
    try:
        user_id = request.args.get('user_id', 'default')
        
        # In a real system, you'd filter by user permissions
        integrations = list(integrations_storage.values())
        
        # Add usage statistics
        for integration in integrations:
            integration_id = integration['id']
            logs = integration_logs.get(integration_id, [])
            integration['usage_stats'] = {
                'total_operations': len(logs),
                'last_activity': logs[-1]['timestamp'] if logs else None,
                'success_rate': _calculate_success_rate(logs)
            }
        
        return jsonify({
            'success': True,
            'integrations': integrations,
            'count': len(integrations)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@integrations_bp.route('/<integration_id>', methods=['GET'])
def get_integration(integration_id):
    """Get specific integration details"""
    try:
        integration = integrations_storage.get(integration_id)
        
        if not integration:
            return jsonify({'error': 'Integration not found'}), 404
        
        # Add detailed logs
        logs = integration_logs.get(integration_id, [])
        integration['recent_logs'] = logs[-10:] if len(logs) > 10 else logs
        
        return jsonify({
            'success': True,
            'integration': integration
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@integrations_bp.route('/<integration_id>/connect', methods=['POST'])
def connect_integration(integration_id):
    """Connect to an integration"""
    try:
        integration = integrations_storage.get(integration_id)
        
        if not integration:
            return jsonify({'error': 'Integration not found'}), 404
        
        if integration['status'] == 'connected':
            return jsonify({'error': 'Integration already connected'}), 400
        
        data = request.get_json() or {}
        user_id = data.get('user_id', 'default')
        
        # Simulate connection process
        connection_result = _simulate_connection(integration, data.get('credentials', {}))
        
        if connection_result['success']:
            integration['status'] = 'connected'
            integration['last_sync'] = datetime.now().isoformat()
            integration['configuration'] = connection_result.get('configuration', {})
            
            # Log the connection
            _log_integration_activity(integration_id, 'connection', 'success', 'Integration connected successfully')
            
            # Learn from integration connection
            learning_service.learn_from_action(
                user_id,
                'integration_connected',
                {
                    'integration_type': integration['type'],
                    'integration_name': integration['name']
                }
            )
            
            return jsonify({
                'success': True,
                'integration': integration,
                'message': 'Integration connected successfully'
            })
        else:
            _log_integration_activity(integration_id, 'connection', 'failed', connection_result.get('error', 'Connection failed'))
            
            return jsonify({
                'success': False,
                'error': connection_result.get('error', 'Connection failed')
            }), 400
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@integrations_bp.route('/<integration_id>/disconnect', methods=['POST'])
def disconnect_integration(integration_id):
    """Disconnect from an integration"""
    try:
        integration = integrations_storage.get(integration_id)
        
        if not integration:
            return jsonify({'error': 'Integration not found'}), 404
        
        if integration['status'] != 'connected':
            return jsonify({'error': 'Integration not connected'}), 400
        
        data = request.get_json() or {}
        user_id = data.get('user_id', 'default')
        
        # Update integration status
        integration['status'] = 'disconnected'
        integration['last_sync'] = None
        integration['configuration'] = {}
        
        # Log the disconnection
        _log_integration_activity(integration_id, 'disconnection', 'success', 'Integration disconnected')
        
        # Learn from integration disconnection
        learning_service.learn_from_action(
            user_id,
            'integration_disconnected',
            {
                'integration_type': integration['type'],
                'integration_name': integration['name']
            }
        )
        
        return jsonify({
            'success': True,
            'integration': integration,
            'message': 'Integration disconnected successfully'
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@integrations_bp.route('/<integration_id>/sync', methods=['POST'])
def sync_integration(integration_id):
    """Manually sync an integration"""
    try:
        integration = integrations_storage.get(integration_id)
        
        if not integration:
            return jsonify({'error': 'Integration not found'}), 404
        
        if integration['status'] != 'connected':
            return jsonify({'error': 'Integration not connected'}), 400
        
        data = request.get_json() or {}
        user_id = data.get('user_id', 'default')
        
        # Simulate sync process
        sync_result = _simulate_sync(integration)
        
        if sync_result['success']:
            integration['last_sync'] = datetime.now().isoformat()
            
            # Log the sync
            _log_integration_activity(
                integration_id, 
                'sync', 
                'success', 
                f"Synced {sync_result.get('records_processed', 0)} records"
            )
            
            # Learn from sync activity
            learning_service.learn_from_action(
                user_id,
                'integration_synced',
                {
                    'integration_type': integration['type'],
                    'records_processed': sync_result.get('records_processed', 0)
                }
            )
            
            return jsonify({
                'success': True,
                'sync_result': sync_result,
                'integration': integration
            })
        else:
            _log_integration_activity(integration_id, 'sync', 'failed', sync_result.get('error', 'Sync failed'))
            
            return jsonify({
                'success': False,
                'error': sync_result.get('error', 'Sync failed')
            }), 400
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@integrations_bp.route('/<integration_id>/test', methods=['POST'])
def test_integration(integration_id):
    """Test integration connection"""
    try:
        integration = integrations_storage.get(integration_id)
        
        if not integration:
            return jsonify({'error': 'Integration not found'}), 404
        
        if integration['status'] != 'connected':
            return jsonify({'error': 'Integration not connected'}), 400
        
        # Simulate connection test
        test_result = _simulate_connection_test(integration)
        
        # Log the test
        _log_integration_activity(
            integration_id, 
            'test', 
            'success' if test_result['success'] else 'failed',
            test_result.get('message', 'Connection test completed')
        )
        
        return jsonify({
            'success': True,
            'test_result': test_result
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@integrations_bp.route('/<integration_id>/logs', methods=['GET'])
def get_integration_logs(integration_id):
    """Get integration activity logs"""
    try:
        integration = integrations_storage.get(integration_id)
        
        if not integration:
            return jsonify({'error': 'Integration not found'}), 404
        
        logs = integration_logs.get(integration_id, [])
        
        # Pagination
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        
        paginated_logs = logs[start_idx:end_idx]
        
        return jsonify({
            'success': True,
            'logs': paginated_logs,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': len(logs),
                'pages': (len(logs) + per_page - 1) // per_page
            }
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@integrations_bp.route('/analytics', methods=['GET'])
def get_integration_analytics():
    """Get integration usage analytics"""
    try:
        user_id = request.args.get('user_id', 'default')
        
        analytics = {
            'summary': {
                'total_integrations': len(integrations_storage),
                'connected_integrations': len([i for i in integrations_storage.values() if i['status'] == 'connected']),
                'total_operations': sum(len(logs) for logs in integration_logs.values()),
                'success_rate': _calculate_overall_success_rate()
            },
            'by_integration': {},
            'activity_timeline': _generate_activity_timeline(),
            'popular_integrations': _get_popular_integrations(),
            'recommendations': _generate_integration_recommendations()
        }
        
        # Per-integration analytics
        for integration_id, integration in integrations_storage.items():
            logs = integration_logs.get(integration_id, [])
            analytics['by_integration'][integration_id] = {
                'name': integration['name'],
                'status': integration['status'],
                'total_operations': len(logs),
                'success_rate': _calculate_success_rate(logs),
                'last_activity': logs[-1]['timestamp'] if logs else None,
                'most_common_operation': _get_most_common_operation(logs)
            }
        
        return jsonify({
            'success': True,
            'analytics': analytics,
            'generated_at': datetime.now().isoformat()
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def _simulate_connection(integration, credentials):
    """Simulate integration connection process"""
    integration_type = integration['type']
    
    # Simulate different connection scenarios
    success_rate = {
        'salesforce': 0.9,
        'hubspot': 0.95,
        'slack': 0.98,
        'teams': 0.85,
        'zoom': 0.92
    }.get(integration_type, 0.8)
    
    if random.random() < success_rate:
        return {
            'success': True,
            'configuration': {
                'api_version': '2.0',
                'endpoint': f'https://api.{integration_type}.com',
                'connected_at': datetime.now().isoformat(),
                'permissions': ['read', 'write', 'admin'] if integration_type == 'salesforce' else ['read', 'write']
            }
        }
    else:
        errors = [
            'Invalid credentials provided',
            'API rate limit exceeded',
            'Network connection timeout',
            'Insufficient permissions'
        ]
        return {
            'success': False,
            'error': random.choice(errors)
        }

def _simulate_sync(integration):
    """Simulate integration sync process"""
    integration_type = integration['type']
    
    # Simulate different sync results based on integration type
    if integration_type == 'salesforce':
        records = random.randint(50, 500)
        return {
            'success': True,
            'records_processed': records,
            'leads_synced': random.randint(10, 50),
            'opportunities_updated': random.randint(5, 25),
            'contacts_synchronized': random.randint(20, 100),
            'sync_duration': random.randint(30, 180)
        }
    elif integration_type == 'hubspot':
        return {
            'success': True,
            'records_processed': random.randint(30, 200),
            'contacts_synced': random.randint(15, 80),
            'campaigns_updated': random.randint(2, 10),
            'analytics_refreshed': True,
            'sync_duration': random.randint(20, 120)
        }
    elif integration_type in ['slack', 'teams']:
        return {
            'success': True,
            'records_processed': random.randint(10, 100),
            'messages_processed': random.randint(50, 300),
            'channels_synced': random.randint(5, 20),
            'notifications_sent': random.randint(0, 15),
            'sync_duration': random.randint(10, 60)
        }
    elif integration_type == 'zoom':
        return {
            'success': True,
            'records_processed': random.randint(5, 50),
            'meetings_synced': random.randint(3, 25),
            'recordings_processed': random.randint(0, 10),
            'participants_updated': random.randint(10, 100),
            'sync_duration': random.randint(15, 90)
        }
    else:
        return {
            'success': True,
            'records_processed': random.randint(10, 100),
            'sync_duration': random.randint(20, 120)
        }

def _simulate_connection_test(integration):
    """Simulate connection test"""
    integration_type = integration['type']
    
    # High success rate for tests
    if random.random() < 0.95:
        return {
            'success': True,
            'response_time': random.randint(50, 300),
            'api_status': 'healthy',
            'permissions_valid': True,
            'message': f'{integration["name"]} connection is working properly'
        }
    else:
        return {
            'success': False,
            'response_time': random.randint(1000, 5000),
            'api_status': 'error',
            'permissions_valid': False,
            'message': 'Connection test failed - please check credentials'
        }

def _log_integration_activity(integration_id, operation, status, message):
    """Log integration activity"""
    if integration_id not in integration_logs:
        integration_logs[integration_id] = []
    
    log_entry = {
        'timestamp': datetime.now().isoformat(),
        'operation': operation,
        'status': status,
        'message': message,
        'duration': random.randint(100, 2000)  # Simulated duration in ms
    }
    
    integration_logs[integration_id].append(log_entry)
    
    # Keep only last 100 logs per integration
    if len(integration_logs[integration_id]) > 100:
        integration_logs[integration_id] = integration_logs[integration_id][-100:]

def _calculate_success_rate(logs):
    """Calculate success rate from logs"""
    if not logs:
        return 0.0
    
    successful_operations = sum(1 for log in logs if log['status'] == 'success')
    return round((successful_operations / len(logs)) * 100, 1)

def _calculate_overall_success_rate():
    """Calculate overall success rate across all integrations"""
    all_logs = []
    for logs in integration_logs.values():
        all_logs.extend(logs)
    
    return _calculate_success_rate(all_logs)

def _generate_activity_timeline():
    """Generate activity timeline for the last 7 days"""
    timeline = []
    
    for i in range(7):
        date = datetime.now() - timedelta(days=i)
        day_logs = []
        
        # Collect logs for this day
        for logs in integration_logs.values():
            day_logs.extend([
                log for log in logs 
                if datetime.fromisoformat(log['timestamp']).date() == date.date()
            ])
        
        timeline.append({
            'date': date.date().isoformat(),
            'total_operations': len(day_logs),
            'successful_operations': sum(1 for log in day_logs if log['status'] == 'success'),
            'failed_operations': sum(1 for log in day_logs if log['status'] == 'failed')
        })
    
    return timeline

def _get_popular_integrations():
    """Get most popular integrations by usage"""
    integration_usage = []
    
    for integration_id, integration in integrations_storage.items():
        logs = integration_logs.get(integration_id, [])
        integration_usage.append({
            'id': integration_id,
            'name': integration['name'],
            'type': integration['type'],
            'usage_count': len(logs),
            'status': integration['status']
        })
    
    # Sort by usage count
    integration_usage.sort(key=lambda x: x['usage_count'], reverse=True)
    
    return integration_usage[:5]

def _get_most_common_operation(logs):
    """Get most common operation type from logs"""
    if not logs:
        return None
    
    from collections import Counter
    operations = Counter(log['operation'] for log in logs)
    
    if operations:
        return operations.most_common(1)[0][0]
    
    return None

def _generate_integration_recommendations():
    """Generate integration recommendations"""
    recommendations = []
    
    connected_integrations = [i for i in integrations_storage.values() if i['status'] == 'connected']
    disconnected_integrations = [i for i in integrations_storage.values() if i['status'] == 'disconnected']
    
    # Recommend connecting popular integrations
    if len(connected_integrations) < 2:
        recommendations.append({
            'type': 'connect_integration',
            'title': 'Connect Core Business Tools',
            'description': 'Connect Salesforce and Slack to automate your sales and communication workflows',
            'priority': 'high',
            'suggested_integrations': ['salesforce', 'slack']
        })
    
    # Recommend based on usage patterns
    if len(connected_integrations) >= 2:
        recommendations.append({
            'type': 'workflow_automation',
            'title': 'Create Cross-Platform Workflows',
            'description': 'Set up automated workflows between your connected integrations',
            'priority': 'medium',
            'suggested_workflows': ['lead_to_slack_notification', 'meeting_to_crm_update']
        })
    
    # Recommend sync optimization
    active_integrations = [i for i in connected_integrations if integration_logs.get(i['id'])]
    if active_integrations:
        recommendations.append({
            'type': 'sync_optimization',
            'title': 'Optimize Sync Frequency',
            'description': 'Adjust sync schedules based on your usage patterns to improve performance',
            'priority': 'low',
            'affected_integrations': [i['id'] for i in active_integrations]
        })
    
    return recommendations

