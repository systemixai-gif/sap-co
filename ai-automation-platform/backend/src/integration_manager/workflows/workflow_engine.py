import json
import logging
from typing import Dict, List, Any, Optional, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, Future

class WorkflowStatus(Enum):
    """Workflow execution status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"
    CANCELLED = "cancelled"

class TriggerType(Enum):
    """Types of workflow triggers"""
    MANUAL = "manual"
    SCHEDULED = "scheduled"
    EVENT = "event"
    WEBHOOK = "webhook"
    DATA_CHANGE = "data_change"
    TIME_BASED = "time_based"

class ActionType(Enum):
    """Types of workflow actions"""
    CREATE_RECORD = "create_record"
    UPDATE_RECORD = "update_record"
    DELETE_RECORD = "delete_record"
    SEND_MESSAGE = "send_message"
    SEND_EMAIL = "send_email"
    CREATE_MEETING = "create_meeting"
    UPLOAD_FILE = "upload_file"
    GENERATE_REPORT = "generate_report"
    CUSTOM_API_CALL = "custom_api_call"
    CONDITIONAL = "conditional"
    LOOP = "loop"
    DELAY = "delay"

@dataclass
class WorkflowTrigger:
    """Workflow trigger configuration"""
    trigger_id: str
    trigger_type: TriggerType
    integration_id: Optional[str]
    conditions: Dict[str, Any]
    schedule: Optional[str] = None  # Cron expression for scheduled triggers
    webhook_url: Optional[str] = None

@dataclass
class WorkflowAction:
    """Workflow action configuration"""
    action_id: str
    action_type: ActionType
    integration_id: str
    method_name: str
    parameters: Dict[str, Any]
    conditions: Optional[Dict[str, Any]] = None
    retry_count: int = 3
    timeout: int = 300  # seconds
    on_success: Optional[List[str]] = None  # Next action IDs
    on_failure: Optional[List[str]] = None  # Failure action IDs

@dataclass
class WorkflowDefinition:
    """Complete workflow definition"""
    workflow_id: str
    name: str
    description: str
    triggers: List[WorkflowTrigger]
    actions: List[WorkflowAction]
    variables: Dict[str, Any]
    settings: Dict[str, Any]
    created_at: datetime
    updated_at: datetime
    enabled: bool = True
    version: str = "1.0"

@dataclass
class WorkflowExecution:
    """Workflow execution instance"""
    execution_id: str
    workflow_id: str
    status: WorkflowStatus
    started_at: datetime
    completed_at: Optional[datetime]
    trigger_data: Dict[str, Any]
    execution_context: Dict[str, Any]
    action_results: List[Dict[str, Any]]
    error_message: Optional[str] = None
    current_action: Optional[str] = None

class WorkflowEngine:
    """Advanced workflow automation engine for cross-platform integrations"""
    
    def __init__(self, integration_manager):
        self.integration_manager = integration_manager
        self.workflows: Dict[str, WorkflowDefinition] = {}
        self.executions: Dict[str, WorkflowExecution] = {}
        self.executor = ThreadPoolExecutor(max_workers=20)
        self.running_executions: Dict[str, Future] = {}
        
        # Set up logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # Load existing workflows
        self.load_workflows()
        
        # Start background scheduler
        self.scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self.scheduler_thread.start()
    
    def create_workflow(self, workflow_data: Dict[str, Any]) -> str:
        """Create a new workflow"""
        workflow_id = workflow_data.get('workflow_id', f"workflow_{uuid.uuid4().hex[:8]}")
        
        # Parse triggers
        triggers = []
        for trigger_data in workflow_data.get('triggers', []):
            trigger = WorkflowTrigger(
                trigger_id=trigger_data.get('trigger_id', f"trigger_{uuid.uuid4().hex[:8]}"),
                trigger_type=TriggerType(trigger_data['trigger_type']),
                integration_id=trigger_data.get('integration_id'),
                conditions=trigger_data.get('conditions', {}),
                schedule=trigger_data.get('schedule'),
                webhook_url=trigger_data.get('webhook_url')
            )
            triggers.append(trigger)
        
        # Parse actions
        actions = []
        for action_data in workflow_data.get('actions', []):
            action = WorkflowAction(
                action_id=action_data.get('action_id', f"action_{uuid.uuid4().hex[:8]}"),
                action_type=ActionType(action_data['action_type']),
                integration_id=action_data['integration_id'],
                method_name=action_data['method_name'],
                parameters=action_data.get('parameters', {}),
                conditions=action_data.get('conditions'),
                retry_count=action_data.get('retry_count', 3),
                timeout=action_data.get('timeout', 300),
                on_success=action_data.get('on_success'),
                on_failure=action_data.get('on_failure')
            )
            actions.append(action)
        
        # Create workflow definition
        workflow = WorkflowDefinition(
            workflow_id=workflow_id,
            name=workflow_data['name'],
            description=workflow_data.get('description', ''),
            triggers=triggers,
            actions=actions,
            variables=workflow_data.get('variables', {}),
            settings=workflow_data.get('settings', {}),
            created_at=datetime.now(),
            updated_at=datetime.now(),
            enabled=workflow_data.get('enabled', True),
            version=workflow_data.get('version', '1.0')
        )
        
        self.workflows[workflow_id] = workflow
        self.save_workflows()
        
        self.logger.info(f"Created workflow: {workflow.name} ({workflow_id})")
        return workflow_id
    
    def execute_workflow(self, workflow_id: str, trigger_data: Dict[str, Any] = None) -> str:
        """Execute a workflow"""
        if workflow_id not in self.workflows:
            raise ValueError(f"Workflow {workflow_id} not found")
        
        workflow = self.workflows[workflow_id]
        
        if not workflow.enabled:
            raise ValueError(f"Workflow {workflow_id} is disabled")
        
        execution_id = f"exec_{uuid.uuid4().hex[:8]}"
        
        execution = WorkflowExecution(
            execution_id=execution_id,
            workflow_id=workflow_id,
            status=WorkflowStatus.PENDING,
            started_at=datetime.now(),
            completed_at=None,
            trigger_data=trigger_data or {},
            execution_context=workflow.variables.copy(),
            action_results=[]
        )
        
        self.executions[execution_id] = execution
        
        # Submit execution to thread pool
        future = self.executor.submit(self._execute_workflow_async, execution)
        self.running_executions[execution_id] = future
        
        self.logger.info(f"Started workflow execution: {execution_id}")
        return execution_id
    
    def _execute_workflow_async(self, execution: WorkflowExecution):
        """Execute workflow asynchronously"""
        try:
            execution.status = WorkflowStatus.RUNNING
            workflow = self.workflows[execution.workflow_id]
            
            self.logger.info(f"Executing workflow: {workflow.name}")
            
            # Execute actions in sequence
            for action in workflow.actions:
                execution.current_action = action.action_id
                
                # Check if action should be executed based on conditions
                if not self._evaluate_conditions(action.conditions, execution.execution_context):
                    self.logger.info(f"Skipping action {action.action_id} due to conditions")
                    continue
                
                # Execute action with retry logic
                action_result = self._execute_action_with_retry(action, execution)
                execution.action_results.append(action_result)
                
                # Update execution context with action result
                if action_result.get('success'):
                    execution.execution_context[f"action_{action.action_id}_result"] = action_result.get('result')
                else:
                    # Handle failure
                    if action.on_failure:
                        # Execute failure actions
                        for failure_action_id in action.on_failure:
                            failure_action = next((a for a in workflow.actions if a.action_id == failure_action_id), None)
                            if failure_action:
                                self._execute_action_with_retry(failure_action, execution)
                    
                    # Stop execution on critical failure
                    if not action_result.get('continue_on_failure', False):
                        execution.status = WorkflowStatus.FAILED
                        execution.error_message = action_result.get('error', 'Action failed')
                        execution.completed_at = datetime.now()
                        return
            
            # Workflow completed successfully
            execution.status = WorkflowStatus.COMPLETED
            execution.completed_at = datetime.now()
            execution.current_action = None
            
            self.logger.info(f"Workflow execution completed: {execution.execution_id}")
            
        except Exception as e:
            execution.status = WorkflowStatus.FAILED
            execution.error_message = str(e)
            execution.completed_at = datetime.now()
            execution.current_action = None
            
            self.logger.error(f"Workflow execution failed: {execution.execution_id} - {str(e)}")
        
        finally:
            # Clean up running execution
            if execution.execution_id in self.running_executions:
                del self.running_executions[execution.execution_id]
    
    def _execute_action_with_retry(self, action: WorkflowAction, execution: WorkflowExecution) -> Dict[str, Any]:
        """Execute an action with retry logic"""
        last_error = None
        
        for attempt in range(action.retry_count + 1):
            try:
                self.logger.info(f"Executing action {action.action_id} (attempt {attempt + 1})")
                
                # Prepare parameters with context substitution
                parameters = self._substitute_variables(action.parameters, execution.execution_context)
                
                # Execute the action
                result = self._execute_single_action(action, parameters, execution)
                
                if result.get('success'):
                    return {
                        'action_id': action.action_id,
                        'success': True,
                        'result': result.get('result'),
                        'attempt': attempt + 1,
                        'executed_at': datetime.now().isoformat()
                    }
                else:
                    last_error = result.get('error', 'Unknown error')
                    
            except Exception as e:
                last_error = str(e)
                self.logger.warning(f"Action {action.action_id} failed on attempt {attempt + 1}: {str(e)}")
            
            # Wait before retry (exponential backoff)
            if attempt < action.retry_count:
                wait_time = min(2 ** attempt, 60)  # Max 60 seconds
                time.sleep(wait_time)
        
        return {
            'action_id': action.action_id,
            'success': False,
            'error': last_error,
            'attempts': action.retry_count + 1,
            'executed_at': datetime.now().isoformat()
        }
    
    def _execute_single_action(self, action: WorkflowAction, parameters: Dict[str, Any], execution: WorkflowExecution) -> Dict[str, Any]:
        """Execute a single action"""
        if action.action_type == ActionType.DELAY:
            # Special handling for delay action
            delay_seconds = parameters.get('seconds', 1)
            time.sleep(delay_seconds)
            return {
                'success': True,
                'result': f'Delayed for {delay_seconds} seconds'
            }
        
        elif action.action_type == ActionType.CONDITIONAL:
            # Special handling for conditional action
            condition = parameters.get('condition')
            if self._evaluate_conditions(condition, execution.execution_context):
                # Execute success actions
                success_actions = parameters.get('success_actions', [])
                for success_action_id in success_actions:
                    success_action = next((a for a in self.workflows[execution.workflow_id].actions if a.action_id == success_action_id), None)
                    if success_action:
                        self._execute_action_with_retry(success_action, execution)
            else:
                # Execute failure actions
                failure_actions = parameters.get('failure_actions', [])
                for failure_action_id in failure_actions:
                    failure_action = next((a for a in self.workflows[execution.workflow_id].actions if a.action_id == failure_action_id), None)
                    if failure_action:
                        self._execute_action_with_retry(failure_action, execution)
            
            return {
                'success': True,
                'result': 'Conditional action executed'
            }
        
        else:
            # Execute integration method
            return self.integration_manager.execute_integration_method(
                action.integration_id,
                action.method_name,
                **parameters
            )
    
    def _substitute_variables(self, parameters: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        """Substitute variables in parameters with context values"""
        def substitute_value(value):
            if isinstance(value, str) and value.startswith('${') and value.endswith('}'):
                var_name = value[2:-1]
                return context.get(var_name, value)
            elif isinstance(value, dict):
                return {k: substitute_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [substitute_value(item) for item in value]
            else:
                return value
        
        return {k: substitute_value(v) for k, v in parameters.items()}
    
    def _evaluate_conditions(self, conditions: Optional[Dict[str, Any]], context: Dict[str, Any]) -> bool:
        """Evaluate conditions against execution context"""
        if not conditions:
            return True
        
        # Simple condition evaluation (can be extended)
        for key, expected_value in conditions.items():
            actual_value = context.get(key)
            
            if isinstance(expected_value, dict):
                # Handle operators
                for operator, operand in expected_value.items():
                    if operator == 'equals' and actual_value != operand:
                        return False
                    elif operator == 'not_equals' and actual_value == operand:
                        return False
                    elif operator == 'greater_than' and (actual_value is None or actual_value <= operand):
                        return False
                    elif operator == 'less_than' and (actual_value is None or actual_value >= operand):
                        return False
                    elif operator == 'contains' and (actual_value is None or operand not in str(actual_value)):
                        return False
            else:
                # Simple equality check
                if actual_value != expected_value:
                    return False
        
        return True
    
    def get_workflow(self, workflow_id: str) -> Optional[WorkflowDefinition]:
        """Get workflow definition"""
        return self.workflows.get(workflow_id)
    
    def get_all_workflows(self) -> List[WorkflowDefinition]:
        """Get all workflow definitions"""
        return list(self.workflows.values())
    
    def get_execution(self, execution_id: str) -> Optional[WorkflowExecution]:
        """Get workflow execution"""
        return self.executions.get(execution_id)
    
    def get_workflow_executions(self, workflow_id: str) -> List[WorkflowExecution]:
        """Get all executions for a workflow"""
        return [
            execution for execution in self.executions.values()
            if execution.workflow_id == workflow_id
        ]
    
    def cancel_execution(self, execution_id: str) -> Dict[str, Any]:
        """Cancel a running workflow execution"""
        if execution_id not in self.executions:
            return {'success': False, 'error': 'Execution not found'}
        
        execution = self.executions[execution_id]
        
        if execution.status not in [WorkflowStatus.PENDING, WorkflowStatus.RUNNING]:
            return {'success': False, 'error': 'Execution cannot be cancelled'}
        
        # Cancel the future if it's running
        if execution_id in self.running_executions:
            future = self.running_executions[execution_id]
            future.cancel()
            del self.running_executions[execution_id]
        
        execution.status = WorkflowStatus.CANCELLED
        execution.completed_at = datetime.now()
        execution.current_action = None
        
        self.logger.info(f"Cancelled workflow execution: {execution_id}")
        return {'success': True, 'execution_id': execution_id}
    
    def pause_execution(self, execution_id: str) -> Dict[str, Any]:
        """Pause a running workflow execution"""
        if execution_id not in self.executions:
            return {'success': False, 'error': 'Execution not found'}
        
        execution = self.executions[execution_id]
        
        if execution.status != WorkflowStatus.RUNNING:
            return {'success': False, 'error': 'Execution is not running'}
        
        execution.status = WorkflowStatus.PAUSED
        
        self.logger.info(f"Paused workflow execution: {execution_id}")
        return {'success': True, 'execution_id': execution_id}
    
    def resume_execution(self, execution_id: str) -> Dict[str, Any]:
        """Resume a paused workflow execution"""
        if execution_id not in self.executions:
            return {'success': False, 'error': 'Execution not found'}
        
        execution = self.executions[execution_id]
        
        if execution.status != WorkflowStatus.PAUSED:
            return {'success': False, 'error': 'Execution is not paused'}
        
        execution.status = WorkflowStatus.RUNNING
        
        # Resume execution
        future = self.executor.submit(self._execute_workflow_async, execution)
        self.running_executions[execution_id] = future
        
        self.logger.info(f"Resumed workflow execution: {execution_id}")
        return {'success': True, 'execution_id': execution_id}
    
    def delete_workflow(self, workflow_id: str) -> Dict[str, Any]:
        """Delete a workflow"""
        if workflow_id not in self.workflows:
            return {'success': False, 'error': 'Workflow not found'}
        
        # Cancel any running executions
        running_executions = [
            execution for execution in self.executions.values()
            if execution.workflow_id == workflow_id and execution.status in [WorkflowStatus.PENDING, WorkflowStatus.RUNNING]
        ]
        
        for execution in running_executions:
            self.cancel_execution(execution.execution_id)
        
        # Delete workflow
        workflow = self.workflows[workflow_id]
        del self.workflows[workflow_id]
        self.save_workflows()
        
        self.logger.info(f"Deleted workflow: {workflow.name}")
        return {'success': True, 'workflow_id': workflow_id}
    
    def _scheduler_loop(self):
        """Background scheduler for time-based triggers"""
        while True:
            try:
                current_time = datetime.now()
                
                # Check all workflows for scheduled triggers
                for workflow in self.workflows.values():
                    if not workflow.enabled:
                        continue
                    
                    for trigger in workflow.triggers:
                        if trigger.trigger_type == TriggerType.SCHEDULED and trigger.schedule:
                            # Simple cron-like scheduling (can be enhanced)
                            if self._should_trigger_now(trigger.schedule, current_time):
                                self.logger.info(f"Triggering scheduled workflow: {workflow.name}")
                                self.execute_workflow(workflow.workflow_id, {
                                    'trigger_type': 'scheduled',
                                    'trigger_time': current_time.isoformat()
                                })
                
                # Sleep for 1 minute
                time.sleep(60)
                
            except Exception as e:
                self.logger.error(f"Scheduler error: {str(e)}")
                time.sleep(60)
    
    def _should_trigger_now(self, schedule: str, current_time: datetime) -> bool:
        """Check if a scheduled trigger should fire now (simplified cron)"""
        # This is a simplified implementation
        # In a real system, you'd use a proper cron parser
        
        if schedule == '@hourly':
            return current_time.minute == 0
        elif schedule == '@daily':
            return current_time.hour == 0 and current_time.minute == 0
        elif schedule.startswith('*/'):
            # Handle */N minute intervals
            try:
                interval = int(schedule[2:])
                return current_time.minute % interval == 0
            except:
                return False
        
        return False
    
    def load_workflows(self):
        """Load workflows from file"""
        try:
            workflows_file = "workflows.json"
            if os.path.exists(workflows_file):
                with open(workflows_file, 'r') as f:
                    data = json.load(f)
                
                for workflow_data in data.get('workflows', []):
                    # Reconstruct workflow object
                    triggers = [
                        WorkflowTrigger(
                            trigger_id=t['trigger_id'],
                            trigger_type=TriggerType(t['trigger_type']),
                            integration_id=t.get('integration_id'),
                            conditions=t.get('conditions', {}),
                            schedule=t.get('schedule'),
                            webhook_url=t.get('webhook_url')
                        )
                        for t in workflow_data.get('triggers', [])
                    ]
                    
                    actions = [
                        WorkflowAction(
                            action_id=a['action_id'],
                            action_type=ActionType(a['action_type']),
                            integration_id=a['integration_id'],
                            method_name=a['method_name'],
                            parameters=a.get('parameters', {}),
                            conditions=a.get('conditions'),
                            retry_count=a.get('retry_count', 3),
                            timeout=a.get('timeout', 300),
                            on_success=a.get('on_success'),
                            on_failure=a.get('on_failure')
                        )
                        for a in workflow_data.get('actions', [])
                    ]
                    
                    workflow = WorkflowDefinition(
                        workflow_id=workflow_data['workflow_id'],
                        name=workflow_data['name'],
                        description=workflow_data.get('description', ''),
                        triggers=triggers,
                        actions=actions,
                        variables=workflow_data.get('variables', {}),
                        settings=workflow_data.get('settings', {}),
                        created_at=datetime.fromisoformat(workflow_data['created_at']),
                        updated_at=datetime.fromisoformat(workflow_data['updated_at']),
                        enabled=workflow_data.get('enabled', True),
                        version=workflow_data.get('version', '1.0')
                    )
                    
                    self.workflows[workflow.workflow_id] = workflow
                    
        except Exception as e:
            self.logger.error(f"Failed to load workflows: {str(e)}")
    
    def save_workflows(self):
        """Save workflows to file"""
        try:
            workflows_file = "workflows.json"
            
            data = {
                'workflows': [
                    {
                        **asdict(workflow),
                        'created_at': workflow.created_at.isoformat(),
                        'updated_at': workflow.updated_at.isoformat(),
                        'triggers': [
                            {
                                **asdict(trigger),
                                'trigger_type': trigger.trigger_type.value
                            }
                            for trigger in workflow.triggers
                        ],
                        'actions': [
                            {
                                **asdict(action),
                                'action_type': action.action_type.value
                            }
                            for action in workflow.actions
                        ]
                    }
                    for workflow in self.workflows.values()
                ]
            }
            
            with open(workflows_file, 'w') as f:
                json.dump(data, f, indent=2)
                
        except Exception as e:
            self.logger.error(f"Failed to save workflows: {str(e)}")
    
    def get_workflow_analytics(self, workflow_id: str) -> Dict[str, Any]:
        """Get analytics for a workflow"""
        if workflow_id not in self.workflows:
            return {'success': False, 'error': 'Workflow not found'}
        
        workflow = self.workflows[workflow_id]
        executions = self.get_workflow_executions(workflow_id)
        
        total_executions = len(executions)
        successful_executions = len([e for e in executions if e.status == WorkflowStatus.COMPLETED])
        failed_executions = len([e for e in executions if e.status == WorkflowStatus.FAILED])
        
        # Calculate average execution time
        completed_executions = [e for e in executions if e.completed_at]
        avg_execution_time = 0
        if completed_executions:
            total_time = sum([
                (e.completed_at - e.started_at).total_seconds()
                for e in completed_executions
            ])
            avg_execution_time = total_time / len(completed_executions)
        
        return {
            'success': True,
            'analytics': {
                'workflow_id': workflow_id,
                'workflow_name': workflow.name,
                'total_executions': total_executions,
                'successful_executions': successful_executions,
                'failed_executions': failed_executions,
                'success_rate': (successful_executions / total_executions * 100) if total_executions > 0 else 0,
                'average_execution_time': avg_execution_time,
                'last_execution': executions[-1].started_at.isoformat() if executions else None,
                'enabled': workflow.enabled
            }
        }

