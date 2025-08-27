from flask import Blueprint, request, jsonify
from datetime import datetime
import json
import os
from src.services.ai_service import AIService
from src.services.learning_service import LearningService

tasks_bp = Blueprint('tasks', __name__)
ai_service = AIService()
learning_service = LearningService()

# In-memory storage for demo (in production, use database)
tasks_storage = {}

@tasks_bp.route('/', methods=['GET'])
def get_tasks():
    """Get all tasks for a user"""
    try:
        user_id = request.args.get('user_id', 'default')
        user_tasks = [task for task in tasks_storage.values() if task.get('user_id') == user_id]
        
        return jsonify({
            'success': True,
            'tasks': user_tasks,
            'count': len(user_tasks)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@tasks_bp.route('/', methods=['POST'])
def create_task():
    """Create a new task"""
    try:
        data = request.get_json()
        
        task_id = f"task_{datetime.now().timestamp()}"
        task = {
            'id': task_id,
            'user_id': data.get('user_id', 'default'),
            'title': data.get('title', 'New Task'),
            'description': data.get('description', ''),
            'automation_type': data.get('automation_type', 'custom'),
            'status': 'pending',
            'created_at': datetime.now().isoformat(),
            'updated_at': datetime.now().isoformat(),
            'estimated_time': data.get('estimated_time', 30),
            'actual_time': None,
            'configuration': data.get('configuration', {}),
            'triggers': data.get('triggers', []),
            'actions': data.get('actions', [])
        }
        
        # Analyze task for automation opportunities
        if task['description']:
            prediction = ai_service.predict_automation_opportunity(
                task['description'], 
                []  # User history would be fetched from database
            )
            
            if prediction.get('success') and prediction.get('prediction'):
                task['ai_analysis'] = prediction['prediction']
        
        tasks_storage[task_id] = task
        
        # Learn from task creation
        learning_service.learn_from_action(
            task['user_id'],
            'task_created',
            {
                'task_type': task['automation_type'],
                'estimated_time': task['estimated_time']
            }
        )
        
        return jsonify({
            'success': True,
            'task': task
        }), 201
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@tasks_bp.route('/<task_id>', methods=['GET'])
def get_task(task_id):
    """Get a specific task"""
    try:
        task = tasks_storage.get(task_id)
        
        if not task:
            return jsonify({'error': 'Task not found'}), 404
        
        return jsonify({
            'success': True,
            'task': task
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@tasks_bp.route('/<task_id>', methods=['PUT'])
def update_task(task_id):
    """Update a task"""
    try:
        task = tasks_storage.get(task_id)
        
        if not task:
            return jsonify({'error': 'Task not found'}), 404
        
        data = request.get_json()
        
        # Update task fields
        for key, value in data.items():
            if key != 'id':  # Don't allow ID changes
                task[key] = value
        
        task['updated_at'] = datetime.now().isoformat()
        
        # Learn from task updates
        learning_service.learn_from_action(
            task['user_id'],
            'task_updated',
            {
                'task_id': task_id,
                'updates': list(data.keys())
            }
        )
        
        return jsonify({
            'success': True,
            'task': task
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@tasks_bp.route('/<task_id>', methods=['DELETE'])
def delete_task(task_id):
    """Delete a task"""
    try:
        task = tasks_storage.get(task_id)
        
        if not task:
            return jsonify({'error': 'Task not found'}), 404
        
        # Learn from task deletion
        learning_service.learn_from_action(
            task['user_id'],
            'task_deleted',
            {
                'task_id': task_id,
                'task_type': task.get('automation_type')
            }
        )
        
        del tasks_storage[task_id]
        
        return jsonify({
            'success': True,
            'message': 'Task deleted successfully'
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@tasks_bp.route('/<task_id>/execute', methods=['POST'])
def execute_task(task_id):
    """Execute a task"""
    try:
        task = tasks_storage.get(task_id)
        
        if not task:
            return jsonify({'error': 'Task not found'}), 404
        
        if task['status'] != 'pending':
            return jsonify({'error': 'Task is not in pending status'}), 400
        
        # Update task status
        task['status'] = 'in_progress'
        task['started_at'] = datetime.now().isoformat()
        task['updated_at'] = datetime.now().isoformat()
        
        # Simulate task execution based on type
        execution_result = _simulate_task_execution(task)
        
        # Update task with results
        task.update(execution_result)
        
        # Learn from task execution
        learning_service.learn_from_action(
            task['user_id'],
            'task_executed',
            {
                'task_id': task_id,
                'task_type': task.get('automation_type'),
                'execution_time': execution_result.get('actual_time', 0),
                'success': execution_result.get('status') == 'completed'
            }
        )
        
        return jsonify({
            'success': True,
            'task': task,
            'execution_result': execution_result
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def _simulate_task_execution(task):
    """Simulate task execution based on automation type"""
    import random
    import time
    
    automation_type = task.get('automation_type', 'custom')
    estimated_time = task.get('estimated_time', 30)
    
    # Simulate execution time (80-120% of estimated time)
    actual_time = int(estimated_time * random.uniform(0.8, 1.2))
    
    # Simulate success rate based on automation type
    success_rates = {
        'email': 0.95,
        'report': 0.90,
        'data_entry': 0.98,
        'meeting_scheduling': 0.85,
        'custom': 0.80
    }
    
    success_rate = success_rates.get(automation_type, 0.80)
    is_successful = random.random() < success_rate
    
    if is_successful:
        status = 'completed'
        result_message = f"Task completed successfully in {actual_time} minutes"
        
        # Generate type-specific results
        if automation_type == 'email':
            details = {
                'emails_processed': random.randint(5, 25),
                'responses_sent': random.randint(2, 8),
                'emails_sorted': random.randint(10, 50)
            }
        elif automation_type == 'report':
            details = {
                'data_points_analyzed': random.randint(100, 1000),
                'charts_generated': random.randint(3, 8),
                'report_pages': random.randint(5, 15)
            }
        elif automation_type == 'data_entry':
            details = {
                'records_processed': random.randint(50, 200),
                'fields_updated': random.randint(100, 500),
                'validation_errors': random.randint(0, 5)
            }
        else:
            details = {
                'operations_completed': random.randint(1, 10),
                'time_saved': f"{random.randint(10, 60)} minutes"
            }
    else:
        status = 'failed'
        result_message = f"Task failed after {actual_time} minutes"
        details = {
            'error_type': random.choice(['connection_error', 'validation_error', 'timeout', 'permission_error']),
            'retry_recommended': True
        }
    
    return {
        'status': status,
        'actual_time': actual_time,
        'completed_at': datetime.now().isoformat(),
        'result_message': result_message,
        'execution_details': details,
        'performance_score': random.randint(85, 98) if is_successful else random.randint(20, 60)
    }

@tasks_bp.route('/<task_id>/retry', methods=['POST'])
def retry_task(task_id):
    """Retry a failed task"""
    try:
        task = tasks_storage.get(task_id)
        
        if not task:
            return jsonify({'error': 'Task not found'}), 404
        
        if task['status'] != 'failed':
            return jsonify({'error': 'Task is not in failed status'}), 400
        
        # Reset task status
        task['status'] = 'pending'
        task['updated_at'] = datetime.now().isoformat()
        
        # Clear previous execution results
        for key in ['started_at', 'completed_at', 'actual_time', 'result_message', 'execution_details', 'performance_score']:
            task.pop(key, None)
        
        return jsonify({
            'success': True,
            'task': task,
            'message': 'Task reset for retry'
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@tasks_bp.route('/templates', methods=['GET'])
def get_task_templates():
    """Get available task templates"""
    try:
        templates = [
            {
                'id': 'email_automation',
                'name': 'Email Automation',
                'description': 'Automatically sort, respond to, and manage emails',
                'category': 'communication',
                'estimated_time': 15,
                'complexity': 'medium',
                'configuration_fields': [
                    {'name': 'email_filters', 'type': 'text', 'required': True},
                    {'name': 'auto_response', 'type': 'boolean', 'required': False},
                    {'name': 'sort_rules', 'type': 'text', 'required': False}
                ]
            },
            {
                'id': 'report_generation',
                'name': 'Report Generation',
                'description': 'Generate automated reports from data sources',
                'category': 'analytics',
                'estimated_time': 45,
                'complexity': 'high',
                'configuration_fields': [
                    {'name': 'data_source', 'type': 'select', 'required': True},
                    {'name': 'report_format', 'type': 'select', 'required': True},
                    {'name': 'schedule', 'type': 'text', 'required': False}
                ]
            },
            {
                'id': 'data_entry',
                'name': 'Data Entry Automation',
                'description': 'Automate repetitive data entry tasks',
                'category': 'data',
                'estimated_time': 20,
                'complexity': 'low',
                'configuration_fields': [
                    {'name': 'source_format', 'type': 'select', 'required': True},
                    {'name': 'target_system', 'type': 'select', 'required': True},
                    {'name': 'field_mapping', 'type': 'text', 'required': True}
                ]
            },
            {
                'id': 'meeting_scheduling',
                'name': 'Meeting Scheduling',
                'description': 'Automatically schedule and manage meetings',
                'category': 'productivity',
                'estimated_time': 10,
                'complexity': 'medium',
                'configuration_fields': [
                    {'name': 'calendar_integration', 'type': 'select', 'required': True},
                    {'name': 'default_duration', 'type': 'number', 'required': False},
                    {'name': 'meeting_preferences', 'type': 'text', 'required': False}
                ]
            }
        ]
        
        return jsonify({
            'success': True,
            'templates': templates
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@tasks_bp.route('/analytics', methods=['GET'])
def get_task_analytics():
    """Get task analytics and performance metrics"""
    try:
        user_id = request.args.get('user_id', 'default')
        user_tasks = [task for task in tasks_storage.values() if task.get('user_id') == user_id]
        
        if not user_tasks:
            return jsonify({
                'success': True,
                'analytics': {
                    'total_tasks': 0,
                    'message': 'No tasks found for analysis'
                }
            })
        
        # Calculate analytics
        total_tasks = len(user_tasks)
        completed_tasks = [task for task in user_tasks if task.get('status') == 'completed']
        failed_tasks = [task for task in user_tasks if task.get('status') == 'failed']
        
        # Time savings calculation
        total_estimated_time = sum(task.get('estimated_time', 0) for task in completed_tasks)
        total_actual_time = sum(task.get('actual_time', 0) for task in completed_tasks)
        time_saved = max(0, total_estimated_time - total_actual_time)
        
        # Success rate
        success_rate = len(completed_tasks) / total_tasks if total_tasks > 0 else 0
        
        # Performance by automation type
        type_performance = {}
        for task in completed_tasks:
            automation_type = task.get('automation_type', 'custom')
            if automation_type not in type_performance:
                type_performance[automation_type] = {
                    'count': 0,
                    'total_time_saved': 0,
                    'avg_performance_score': 0
                }
            
            type_performance[automation_type]['count'] += 1
            estimated = task.get('estimated_time', 0)
            actual = task.get('actual_time', 0)
            type_performance[automation_type]['total_time_saved'] += max(0, estimated - actual)
            
            performance_score = task.get('performance_score', 0)
            type_performance[automation_type]['avg_performance_score'] += performance_score
        
        # Calculate averages
        for type_data in type_performance.values():
            if type_data['count'] > 0:
                type_data['avg_performance_score'] /= type_data['count']
        
        analytics = {
            'total_tasks': total_tasks,
            'completed_tasks': len(completed_tasks),
            'failed_tasks': len(failed_tasks),
            'success_rate': round(success_rate * 100, 1),
            'time_savings': {
                'total_estimated_minutes': total_estimated_time,
                'total_actual_minutes': total_actual_time,
                'time_saved_minutes': time_saved,
                'efficiency_percentage': round((time_saved / total_estimated_time * 100), 1) if total_estimated_time > 0 else 0
            },
            'performance_by_type': type_performance,
            'recent_activity': user_tasks[-5:] if len(user_tasks) > 5 else user_tasks
        }
        
        return jsonify({
            'success': True,
            'analytics': analytics
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

