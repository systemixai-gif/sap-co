import json
import logging
import threading
import time
from typing import Dict, List, Any, Optional, Set
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
from concurrent.futures import ThreadPoolExecutor
import hashlib
import uuid

class SyncDirection(Enum):
    """Data synchronization direction"""
    BIDIRECTIONAL = "bidirectional"
    SOURCE_TO_TARGET = "source_to_target"
    TARGET_TO_SOURCE = "target_to_source"

class SyncStatus(Enum):
    """Synchronization status"""
    IDLE = "idle"
    SYNCING = "syncing"
    COMPLETED = "completed"
    FAILED = "failed"
    CONFLICT = "conflict"
    PAUSED = "paused"

class ConflictResolution(Enum):
    """Conflict resolution strategies"""
    MANUAL = "manual"
    SOURCE_WINS = "source_wins"
    TARGET_WINS = "target_wins"
    LATEST_WINS = "latest_wins"
    MERGE = "merge"

@dataclass
class SyncMapping:
    """Field mapping between integrations"""
    source_field: str
    target_field: str
    transformation: Optional[str] = None  # Transformation function name
    required: bool = False

@dataclass
class SyncRule:
    """Synchronization rule configuration"""
    rule_id: str
    name: str
    source_integration: str
    target_integration: str
    source_object_type: str
    target_object_type: str
    direction: SyncDirection
    field_mappings: List[SyncMapping]
    filters: Dict[str, Any]
    conflict_resolution: ConflictResolution
    sync_frequency: int  # seconds
    enabled: bool = True
    created_at: datetime = None
    updated_at: datetime = None

@dataclass
class SyncRecord:
    """Individual record synchronization tracking"""
    sync_id: str
    rule_id: str
    source_id: str
    target_id: Optional[str]
    source_hash: str
    target_hash: Optional[str]
    last_synced: datetime
    sync_count: int = 0
    conflict_count: int = 0
    status: SyncStatus = SyncStatus.IDLE

@dataclass
class SyncConflict:
    """Data synchronization conflict"""
    conflict_id: str
    rule_id: str
    source_id: str
    target_id: str
    source_data: Dict[str, Any]
    target_data: Dict[str, Any]
    conflicted_fields: List[str]
    created_at: datetime
    resolved: bool = False
    resolution: Optional[str] = None

class SyncEngine:
    """Real-time data synchronization engine for cross-platform integrations"""
    
    def __init__(self, integration_manager):
        self.integration_manager = integration_manager
        self.sync_rules: Dict[str, SyncRule] = {}
        self.sync_records: Dict[str, SyncRecord] = {}
        self.sync_conflicts: Dict[str, SyncConflict] = {}
        self.executor = ThreadPoolExecutor(max_workers=10)
        self.active_syncs: Set[str] = set()
        
        # Set up logging
        logging.basicConfig(level=logging.INFO)
        self.logger = logging.getLogger(__name__)
        
        # Load existing sync rules and records
        self.load_sync_data()
        
        # Start background sync process
        self.sync_thread = threading.Thread(target=self._sync_loop, daemon=True)
        self.sync_thread.start()
    
    def create_sync_rule(self, rule_data: Dict[str, Any]) -> str:
        """Create a new synchronization rule"""
        rule_id = rule_data.get('rule_id', f"sync_rule_{uuid.uuid4().hex[:8]}")
        
        # Parse field mappings
        field_mappings = []
        for mapping_data in rule_data.get('field_mappings', []):
            mapping = SyncMapping(
                source_field=mapping_data['source_field'],
                target_field=mapping_data['target_field'],
                transformation=mapping_data.get('transformation'),
                required=mapping_data.get('required', False)
            )
            field_mappings.append(mapping)
        
        # Create sync rule
        sync_rule = SyncRule(
            rule_id=rule_id,
            name=rule_data['name'],
            source_integration=rule_data['source_integration'],
            target_integration=rule_data['target_integration'],
            source_object_type=rule_data['source_object_type'],
            target_object_type=rule_data['target_object_type'],
            direction=SyncDirection(rule_data.get('direction', 'bidirectional')),
            field_mappings=field_mappings,
            filters=rule_data.get('filters', {}),
            conflict_resolution=ConflictResolution(rule_data.get('conflict_resolution', 'manual')),
            sync_frequency=rule_data.get('sync_frequency', 300),  # 5 minutes default
            enabled=rule_data.get('enabled', True),
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        self.sync_rules[rule_id] = sync_rule
        self.save_sync_data()
        
        self.logger.info(f"Created sync rule: {sync_rule.name} ({rule_id})")
        return rule_id
    
    def execute_sync_rule(self, rule_id: str, force: bool = False) -> Dict[str, Any]:
        """Execute a specific synchronization rule"""
        if rule_id not in self.sync_rules:
            return {'success': False, 'error': 'Sync rule not found'}
        
        sync_rule = self.sync_rules[rule_id]
        
        if not sync_rule.enabled and not force:
            return {'success': False, 'error': 'Sync rule is disabled'}
        
        if rule_id in self.active_syncs:
            return {'success': False, 'error': 'Sync already in progress'}
        
        self.active_syncs.add(rule_id)
        
        try:
            self.logger.info(f"Starting sync for rule: {sync_rule.name}")
            
            # Get source and target connectors
            source_connector = self.integration_manager.connectors.get(sync_rule.source_integration)
            target_connector = self.integration_manager.connectors.get(sync_rule.target_integration)
            
            if not source_connector or not target_connector:
                return {'success': False, 'error': 'Source or target integration not connected'}
            
            sync_results = {
                'rule_id': rule_id,
                'started_at': datetime.now().isoformat(),
                'records_processed': 0,
                'records_created': 0,
                'records_updated': 0,
                'conflicts': 0,
                'errors': []
            }
            
            # Execute sync based on direction
            if sync_rule.direction in [SyncDirection.BIDIRECTIONAL, SyncDirection.SOURCE_TO_TARGET]:
                source_to_target_result = self._sync_source_to_target(sync_rule, source_connector, target_connector)
                sync_results.update(source_to_target_result)
            
            if sync_rule.direction in [SyncDirection.BIDIRECTIONAL, SyncDirection.TARGET_TO_SOURCE]:
                target_to_source_result = self._sync_target_to_source(sync_rule, source_connector, target_connector)
                # Merge results
                sync_results['records_processed'] += target_to_source_result.get('records_processed', 0)
                sync_results['records_created'] += target_to_source_result.get('records_created', 0)
                sync_results['records_updated'] += target_to_source_result.get('records_updated', 0)
                sync_results['conflicts'] += target_to_source_result.get('conflicts', 0)
                sync_results['errors'].extend(target_to_source_result.get('errors', []))
            
            sync_results['completed_at'] = datetime.now().isoformat()
            sync_results['success'] = True
            
            self.logger.info(f"Sync completed for rule: {sync_rule.name}")
            return sync_results
            
        except Exception as e:
            self.logger.error(f"Sync failed for rule {rule_id}: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'rule_id': rule_id
            }
        finally:
            self.active_syncs.discard(rule_id)
    
    def _sync_source_to_target(self, sync_rule: SyncRule, source_connector, target_connector) -> Dict[str, Any]:
        """Sync data from source to target"""
        results = {
            'records_processed': 0,
            'records_created': 0,
            'records_updated': 0,
            'conflicts': 0,
            'errors': []
        }
        
        try:
            # Get source records
            source_records = self._get_source_records(sync_rule, source_connector)
            
            for source_record in source_records:
                try:
                    results['records_processed'] += 1
                    
                    # Check if record already exists in sync tracking
                    source_id = str(source_record.get('id') or source_record.get('Id'))
                    sync_record = self._get_sync_record(sync_rule.rule_id, source_id)
                    
                    # Calculate record hash
                    source_hash = self._calculate_record_hash(source_record)
                    
                    # Check if record has changed
                    if sync_record and sync_record.source_hash == source_hash:
                        continue  # No changes, skip
                    
                    # Transform record for target
                    target_record = self._transform_record(source_record, sync_rule.field_mappings, 'source_to_target')
                    
                    if sync_record and sync_record.target_id:
                        # Update existing target record
                        update_result = self._update_target_record(sync_rule, target_connector, sync_record.target_id, target_record)
                        if update_result.get('success'):
                            results['records_updated'] += 1
                            self._update_sync_record(sync_record, source_hash, None)
                        else:
                            results['errors'].append(f"Failed to update record {source_id}: {update_result.get('error')}")
                    else:
                        # Create new target record
                        create_result = self._create_target_record(sync_rule, target_connector, target_record)
                        if create_result.get('success'):
                            target_id = str(create_result.get('id'))
                            results['records_created'] += 1
                            
                            # Create or update sync record
                            if sync_record:
                                sync_record.target_id = target_id
                                self._update_sync_record(sync_record, source_hash, None)
                            else:
                                self._create_sync_record(sync_rule.rule_id, source_id, target_id, source_hash)
                        else:
                            results['errors'].append(f"Failed to create record from {source_id}: {create_result.get('error')}")
                
                except Exception as e:
                    results['errors'].append(f"Error processing record {source_id}: {str(e)}")
        
        except Exception as e:
            results['errors'].append(f"Error getting source records: {str(e)}")
        
        return results
    
    def _sync_target_to_source(self, sync_rule: SyncRule, source_connector, target_connector) -> Dict[str, Any]:
        """Sync data from target to source"""
        results = {
            'records_processed': 0,
            'records_created': 0,
            'records_updated': 0,
            'conflicts': 0,
            'errors': []
        }
        
        try:
            # Get target records
            target_records = self._get_target_records(sync_rule, target_connector)
            
            for target_record in target_records:
                try:
                    results['records_processed'] += 1
                    
                    # Check if record already exists in sync tracking
                    target_id = str(target_record.get('id') or target_record.get('Id'))
                    sync_record = self._get_sync_record_by_target(sync_rule.rule_id, target_id)
                    
                    # Calculate record hash
                    target_hash = self._calculate_record_hash(target_record)
                    
                    # Check if record has changed
                    if sync_record and sync_record.target_hash == target_hash:
                        continue  # No changes, skip
                    
                    # Transform record for source
                    source_record = self._transform_record(target_record, sync_rule.field_mappings, 'target_to_source')
                    
                    if sync_record and sync_record.source_id:
                        # Update existing source record
                        update_result = self._update_source_record(sync_rule, source_connector, sync_record.source_id, source_record)
                        if update_result.get('success'):
                            results['records_updated'] += 1
                            self._update_sync_record(sync_record, None, target_hash)
                        else:
                            results['errors'].append(f"Failed to update record {target_id}: {update_result.get('error')}")
                    else:
                        # Create new source record
                        create_result = self._create_source_record(sync_rule, source_connector, source_record)
                        if create_result.get('success'):
                            source_id = str(create_result.get('id'))
                            results['records_created'] += 1
                            
                            # Create or update sync record
                            if sync_record:
                                sync_record.source_id = source_id
                                self._update_sync_record(sync_record, None, target_hash)
                            else:
                                self._create_sync_record(sync_rule.rule_id, source_id, target_id, None, target_hash)
                        else:
                            results['errors'].append(f"Failed to create record from {target_id}: {create_result.get('error')}")
                
                except Exception as e:
                    results['errors'].append(f"Error processing record {target_id}: {str(e)}")
        
        except Exception as e:
            results['errors'].append(f"Error getting target records: {str(e)}")
        
        return results
    
    def _get_source_records(self, sync_rule: SyncRule, source_connector) -> List[Dict[str, Any]]:
        """Get records from source integration"""
        # This would be customized based on the integration type and object type
        if hasattr(source_connector, 'search_records'):
            return source_connector.search_records(sync_rule.source_object_type, sync_rule.filters)
        elif sync_rule.source_object_type.lower() == 'contact':
            if hasattr(source_connector, 'get_contacts'):
                return source_connector.get_contacts(sync_rule.filters)
        elif sync_rule.source_object_type.lower() == 'lead':
            if hasattr(source_connector, 'get_leads'):
                return source_connector.get_leads(sync_rule.filters)
        elif sync_rule.source_object_type.lower() == 'opportunity':
            if hasattr(source_connector, 'get_opportunities'):
                return source_connector.get_opportunities(sync_rule.filters)
        
        return []
    
    def _get_target_records(self, sync_rule: SyncRule, target_connector) -> List[Dict[str, Any]]:
        """Get records from target integration"""
        # Similar to _get_source_records but for target
        if hasattr(target_connector, 'search_records'):
            return target_connector.search_records(sync_rule.target_object_type, sync_rule.filters)
        elif sync_rule.target_object_type.lower() == 'contact':
            if hasattr(target_connector, 'get_contacts'):
                return target_connector.get_contacts(sync_rule.filters)
        elif sync_rule.target_object_type.lower() == 'lead':
            if hasattr(target_connector, 'get_leads'):
                return target_connector.get_leads(sync_rule.filters)
        elif sync_rule.target_object_type.lower() == 'opportunity':
            if hasattr(target_connector, 'get_opportunities'):
                return target_connector.get_opportunities(sync_rule.filters)
        
        return []
    
    def _transform_record(self, record: Dict[str, Any], field_mappings: List[SyncMapping], direction: str) -> Dict[str, Any]:
        """Transform record based on field mappings"""
        transformed_record = {}
        
        for mapping in field_mappings:
            if direction == 'source_to_target':
                source_field = mapping.source_field
                target_field = mapping.target_field
            else:
                source_field = mapping.target_field
                target_field = mapping.source_field
            
            if source_field in record:
                value = record[source_field]
                
                # Apply transformation if specified
                if mapping.transformation:
                    value = self._apply_transformation(value, mapping.transformation)
                
                transformed_record[target_field] = value
            elif mapping.required:
                # Handle required field missing
                self.logger.warning(f"Required field {source_field} missing in record")
        
        return transformed_record
    
    def _apply_transformation(self, value: Any, transformation: str) -> Any:
        """Apply data transformation"""
        # Simple transformations (can be extended)
        if transformation == 'uppercase':
            return str(value).upper() if value else value
        elif transformation == 'lowercase':
            return str(value).lower() if value else value
        elif transformation == 'trim':
            return str(value).strip() if value else value
        elif transformation == 'phone_format':
            # Simple phone formatting
            if value:
                phone = ''.join(filter(str.isdigit, str(value)))
                if len(phone) == 10:
                    return f"({phone[:3]}) {phone[3:6]}-{phone[6:]}"
            return value
        else:
            return value
    
    def _calculate_record_hash(self, record: Dict[str, Any]) -> str:
        """Calculate hash for record to detect changes"""
        # Create a stable hash of the record
        record_str = json.dumps(record, sort_keys=True, default=str)
        return hashlib.md5(record_str.encode()).hexdigest()
    
    def _create_target_record(self, sync_rule: SyncRule, target_connector, record_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create record in target integration"""
        try:
            if hasattr(target_connector, 'create_record'):
                return target_connector.create_record(sync_rule.target_object_type, record_data)
            elif sync_rule.target_object_type.lower() == 'contact':
                if hasattr(target_connector, 'create_contact'):
                    return target_connector.create_contact(record_data)
            elif sync_rule.target_object_type.lower() == 'lead':
                if hasattr(target_connector, 'create_lead'):
                    return target_connector.create_lead(record_data)
            elif sync_rule.target_object_type.lower() == 'opportunity':
                if hasattr(target_connector, 'create_opportunity'):
                    return target_connector.create_opportunity(record_data)
            
            return {'success': False, 'error': 'Create method not found'}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _update_target_record(self, sync_rule: SyncRule, target_connector, record_id: str, record_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update record in target integration"""
        try:
            if hasattr(target_connector, 'update_record'):
                return target_connector.update_record(sync_rule.target_object_type, record_id, record_data)
            elif sync_rule.target_object_type.lower() == 'contact':
                if hasattr(target_connector, 'update_contact'):
                    return target_connector.update_contact(record_id, record_data)
            elif sync_rule.target_object_type.lower() == 'lead':
                if hasattr(target_connector, 'update_lead'):
                    return target_connector.update_lead(record_id, record_data)
            elif sync_rule.target_object_type.lower() == 'opportunity':
                if hasattr(target_connector, 'update_opportunity'):
                    return target_connector.update_opportunity(record_id, record_data)
            
            return {'success': False, 'error': 'Update method not found'}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _create_source_record(self, sync_rule: SyncRule, source_connector, record_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create record in source integration"""
        # Similar to _create_target_record but for source
        try:
            if hasattr(source_connector, 'create_record'):
                return source_connector.create_record(sync_rule.source_object_type, record_data)
            elif sync_rule.source_object_type.lower() == 'contact':
                if hasattr(source_connector, 'create_contact'):
                    return source_connector.create_contact(record_data)
            elif sync_rule.source_object_type.lower() == 'lead':
                if hasattr(source_connector, 'create_lead'):
                    return source_connector.create_lead(record_data)
            elif sync_rule.source_object_type.lower() == 'opportunity':
                if hasattr(source_connector, 'create_opportunity'):
                    return source_connector.create_opportunity(record_data)
            
            return {'success': False, 'error': 'Create method not found'}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _update_source_record(self, sync_rule: SyncRule, source_connector, record_id: str, record_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update record in source integration"""
        # Similar to _update_target_record but for source
        try:
            if hasattr(source_connector, 'update_record'):
                return source_connector.update_record(sync_rule.source_object_type, record_id, record_data)
            elif sync_rule.source_object_type.lower() == 'contact':
                if hasattr(source_connector, 'update_contact'):
                    return source_connector.update_contact(record_id, record_data)
            elif sync_rule.source_object_type.lower() == 'lead':
                if hasattr(source_connector, 'update_lead'):
                    return source_connector.update_lead(record_id, record_data)
            elif sync_rule.source_object_type.lower() == 'opportunity':
                if hasattr(source_connector, 'update_opportunity'):
                    return source_connector.update_opportunity(record_id, record_data)
            
            return {'success': False, 'error': 'Update method not found'}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _get_sync_record(self, rule_id: str, source_id: str) -> Optional[SyncRecord]:
        """Get sync record by rule and source ID"""
        sync_key = f"{rule_id}_{source_id}"
        return self.sync_records.get(sync_key)
    
    def _get_sync_record_by_target(self, rule_id: str, target_id: str) -> Optional[SyncRecord]:
        """Get sync record by rule and target ID"""
        for sync_record in self.sync_records.values():
            if sync_record.rule_id == rule_id and sync_record.target_id == target_id:
                return sync_record
        return None
    
    def _create_sync_record(self, rule_id: str, source_id: str, target_id: str, source_hash: str, target_hash: str = None):
        """Create a new sync record"""
        sync_id = f"{rule_id}_{source_id}"
        
        sync_record = SyncRecord(
            sync_id=sync_id,
            rule_id=rule_id,
            source_id=source_id,
            target_id=target_id,
            source_hash=source_hash,
            target_hash=target_hash,
            last_synced=datetime.now(),
            sync_count=1,
            status=SyncStatus.COMPLETED
        )
        
        self.sync_records[sync_id] = sync_record
        self.save_sync_data()
    
    def _update_sync_record(self, sync_record: SyncRecord, source_hash: str = None, target_hash: str = None):
        """Update an existing sync record"""
        if source_hash:
            sync_record.source_hash = source_hash
        if target_hash:
            sync_record.target_hash = target_hash
        
        sync_record.last_synced = datetime.now()
        sync_record.sync_count += 1
        sync_record.status = SyncStatus.COMPLETED
        
        self.save_sync_data()
    
    def _sync_loop(self):
        """Background sync loop"""
        while True:
            try:
                current_time = datetime.now()
                
                # Check all sync rules for scheduled execution
                for rule_id, sync_rule in self.sync_rules.items():
                    if not sync_rule.enabled or rule_id in self.active_syncs:
                        continue
                    
                    # Check if it's time to sync
                    last_sync_time = self._get_last_sync_time(rule_id)
                    if not last_sync_time or (current_time - last_sync_time).total_seconds() >= sync_rule.sync_frequency:
                        self.logger.info(f"Scheduled sync for rule: {sync_rule.name}")
                        
                        # Execute sync in background
                        self.executor.submit(self.execute_sync_rule, rule_id)
                
                # Sleep for 30 seconds before next check
                time.sleep(30)
                
            except Exception as e:
                self.logger.error(f"Sync loop error: {str(e)}")
                time.sleep(60)
    
    def _get_last_sync_time(self, rule_id: str) -> Optional[datetime]:
        """Get the last sync time for a rule"""
        rule_sync_records = [
            record for record in self.sync_records.values()
            if record.rule_id == rule_id
        ]
        
        if rule_sync_records:
            return max(record.last_synced for record in rule_sync_records)
        
        return None
    
    def get_sync_rule(self, rule_id: str) -> Optional[SyncRule]:
        """Get sync rule by ID"""
        return self.sync_rules.get(rule_id)
    
    def get_all_sync_rules(self) -> List[SyncRule]:
        """Get all sync rules"""
        return list(self.sync_rules.values())
    
    def delete_sync_rule(self, rule_id: str) -> Dict[str, Any]:
        """Delete a sync rule"""
        if rule_id not in self.sync_rules:
            return {'success': False, 'error': 'Sync rule not found'}
        
        # Remove associated sync records
        sync_records_to_remove = [
            sync_id for sync_id, record in self.sync_records.items()
            if record.rule_id == rule_id
        ]
        
        for sync_id in sync_records_to_remove:
            del self.sync_records[sync_id]
        
        # Remove sync rule
        sync_rule = self.sync_rules[rule_id]
        del self.sync_rules[rule_id]
        
        self.save_sync_data()
        
        self.logger.info(f"Deleted sync rule: {sync_rule.name}")
        return {'success': True, 'rule_id': rule_id}
    
    def get_sync_analytics(self, rule_id: str = None) -> Dict[str, Any]:
        """Get synchronization analytics"""
        if rule_id:
            # Analytics for specific rule
            if rule_id not in self.sync_rules:
                return {'success': False, 'error': 'Sync rule not found'}
            
            rule_records = [
                record for record in self.sync_records.values()
                if record.rule_id == rule_id
            ]
            
            total_records = len(rule_records)
            successful_syncs = len([r for r in rule_records if r.status == SyncStatus.COMPLETED])
            failed_syncs = len([r for r in rule_records if r.status == SyncStatus.FAILED])
            conflicts = len([r for r in rule_records if r.conflict_count > 0])
            
            return {
                'success': True,
                'rule_id': rule_id,
                'analytics': {
                    'total_records': total_records,
                    'successful_syncs': successful_syncs,
                    'failed_syncs': failed_syncs,
                    'conflicts': conflicts,
                    'success_rate': (successful_syncs / total_records * 100) if total_records > 0 else 0,
                    'last_sync': max([r.last_synced for r in rule_records]).isoformat() if rule_records else None
                }
            }
        else:
            # Overall analytics
            total_rules = len(self.sync_rules)
            enabled_rules = len([r for r in self.sync_rules.values() if r.enabled])
            total_records = len(self.sync_records)
            active_syncs = len(self.active_syncs)
            
            return {
                'success': True,
                'analytics': {
                    'total_rules': total_rules,
                    'enabled_rules': enabled_rules,
                    'total_records': total_records,
                    'active_syncs': active_syncs,
                    'total_conflicts': len(self.sync_conflicts)
                }
            }
    
    def load_sync_data(self):
        """Load sync rules and records from file"""
        try:
            # Load sync rules
            sync_rules_file = "sync_rules.json"
            if os.path.exists(sync_rules_file):
                with open(sync_rules_file, 'r') as f:
                    data = json.load(f)
                
                for rule_data in data.get('sync_rules', []):
                    # Reconstruct field mappings
                    field_mappings = [
                        SyncMapping(
                            source_field=m['source_field'],
                            target_field=m['target_field'],
                            transformation=m.get('transformation'),
                            required=m.get('required', False)
                        )
                        for m in rule_data.get('field_mappings', [])
                    ]
                    
                    sync_rule = SyncRule(
                        rule_id=rule_data['rule_id'],
                        name=rule_data['name'],
                        source_integration=rule_data['source_integration'],
                        target_integration=rule_data['target_integration'],
                        source_object_type=rule_data['source_object_type'],
                        target_object_type=rule_data['target_object_type'],
                        direction=SyncDirection(rule_data['direction']),
                        field_mappings=field_mappings,
                        filters=rule_data.get('filters', {}),
                        conflict_resolution=ConflictResolution(rule_data['conflict_resolution']),
                        sync_frequency=rule_data['sync_frequency'],
                        enabled=rule_data.get('enabled', True),
                        created_at=datetime.fromisoformat(rule_data['created_at']),
                        updated_at=datetime.fromisoformat(rule_data['updated_at'])
                    )
                    
                    self.sync_rules[sync_rule.rule_id] = sync_rule
            
            # Load sync records
            sync_records_file = "sync_records.json"
            if os.path.exists(sync_records_file):
                with open(sync_records_file, 'r') as f:
                    data = json.load(f)
                
                for record_data in data.get('sync_records', []):
                    sync_record = SyncRecord(
                        sync_id=record_data['sync_id'],
                        rule_id=record_data['rule_id'],
                        source_id=record_data['source_id'],
                        target_id=record_data.get('target_id'),
                        source_hash=record_data['source_hash'],
                        target_hash=record_data.get('target_hash'),
                        last_synced=datetime.fromisoformat(record_data['last_synced']),
                        sync_count=record_data.get('sync_count', 0),
                        conflict_count=record_data.get('conflict_count', 0),
                        status=SyncStatus(record_data.get('status', 'idle'))
                    )
                    
                    self.sync_records[sync_record.sync_id] = sync_record
                    
        except Exception as e:
            self.logger.error(f"Failed to load sync data: {str(e)}")
    
    def save_sync_data(self):
        """Save sync rules and records to file"""
        try:
            # Save sync rules
            sync_rules_file = "sync_rules.json"
            rules_data = {
                'sync_rules': [
                    {
                        **asdict(rule),
                        'direction': rule.direction.value,
                        'conflict_resolution': rule.conflict_resolution.value,
                        'created_at': rule.created_at.isoformat(),
                        'updated_at': rule.updated_at.isoformat(),
                        'field_mappings': [asdict(mapping) for mapping in rule.field_mappings]
                    }
                    for rule in self.sync_rules.values()
                ]
            }
            
            with open(sync_rules_file, 'w') as f:
                json.dump(rules_data, f, indent=2)
            
            # Save sync records
            sync_records_file = "sync_records.json"
            records_data = {
                'sync_records': [
                    {
                        **asdict(record),
                        'last_synced': record.last_synced.isoformat(),
                        'status': record.status.value
                    }
                    for record in self.sync_records.values()
                ]
            }
            
            with open(sync_records_file, 'w') as f:
                json.dump(records_data, f, indent=2)
                
        except Exception as e:
            self.logger.error(f"Failed to save sync data: {str(e)}")

