import json
import os
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from collections import defaultdict, Counter
import pickle
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier
import sqlite3

class LearningService:
    def __init__(self):
        self.data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        self.models_dir = os.path.join(self.data_dir, 'models')
        self.patterns_file = os.path.join(self.data_dir, 'user_patterns.json')
        self.learning_data_file = os.path.join(self.data_dir, 'learning_data.json')
        
        # Create directories if they don't exist
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.models_dir, exist_ok=True)
        
        # Initialize data structures
        self.user_patterns = self._load_user_patterns()
        self.learning_data = self._load_learning_data()
        
        # ML models
        self.pattern_classifier = None
        self.habit_analyzer = None
        self.scaler = StandardScaler()
        
        # Learning parameters
        self.min_pattern_occurrences = 3
        self.learning_window_days = 30
        self.confidence_threshold = 0.7

    def _load_user_patterns(self) -> Dict[str, Any]:
        """Load user patterns from storage"""
        try:
            if os.path.exists(self.patterns_file):
                with open(self.patterns_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Error loading user patterns: {e}")
        
        return {
            'users': {},
            'global_patterns': {},
            'last_updated': datetime.now().isoformat()
        }

    def _save_user_patterns(self):
        """Save user patterns to storage"""
        try:
            self.user_patterns['last_updated'] = datetime.now().isoformat()
            with open(self.patterns_file, 'w') as f:
                json.dump(self.user_patterns, f, indent=2)
        except Exception as e:
            print(f"Error saving user patterns: {e}")

    def _load_learning_data(self) -> Dict[str, Any]:
        """Load learning data from storage"""
        try:
            if os.path.exists(self.learning_data_file):
                with open(self.learning_data_file, 'r') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Error loading learning data: {e}")
        
        return {
            'actions': [],
            'feedback': [],
            'performance_metrics': {},
            'model_versions': {}
        }

    def _save_learning_data(self):
        """Save learning data to storage"""
        try:
            with open(self.learning_data_file, 'w') as f:
                json.dump(self.learning_data, f, indent=2)
        except Exception as e:
            print(f"Error saving learning data: {e}")

    def learn_from_action(self, user_id: str, action: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Learn from user actions and update patterns"""
        try:
            # Record the action
            action_record = {
                'user_id': user_id,
                'action': action,
                'context': context,
                'timestamp': datetime.now().isoformat(),
                'day_of_week': datetime.now().weekday(),
                'hour_of_day': datetime.now().hour
            }
            
            self.learning_data['actions'].append(action_record)
            
            # Update user patterns
            if user_id not in self.user_patterns['users']:
                self.user_patterns['users'][user_id] = {
                    'action_history': [],
                    'preferences': {},
                    'habits': {},
                    'performance_metrics': {}
                }
            
            user_data = self.user_patterns['users'][user_id]
            user_data['action_history'].append(action_record)
            
            # Analyze patterns
            patterns = self._analyze_user_patterns(user_id)
            user_data['habits'] = patterns
            
            # Update global patterns
            self._update_global_patterns(action_record)
            
            # Save data
            self._save_user_patterns()
            self._save_learning_data()
            
            return {
                'success': True,
                'patterns_detected': len(patterns),
                'learning_confidence': self._calculate_learning_confidence(user_id),
                'recommendations': self._generate_pattern_based_recommendations(user_id)
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    def _analyze_user_patterns(self, user_id: str) -> Dict[str, Any]:
        """Analyze patterns in user behavior"""
        user_data = self.user_patterns['users'].get(user_id, {})
        actions = user_data.get('action_history', [])
        
        if len(actions) < self.min_pattern_occurrences:
            return {}
        
        patterns = {}
        
        # Time-based patterns
        patterns['time_patterns'] = self._analyze_time_patterns(actions)
        
        # Action sequence patterns
        patterns['sequence_patterns'] = self._analyze_sequence_patterns(actions)
        
        # Context-based patterns
        patterns['context_patterns'] = self._analyze_context_patterns(actions)
        
        # Frequency patterns
        patterns['frequency_patterns'] = self._analyze_frequency_patterns(actions)
        
        return patterns

    def _analyze_time_patterns(self, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze time-based behavior patterns"""
        time_patterns = {
            'hourly_distribution': defaultdict(int),
            'daily_distribution': defaultdict(int),
            'peak_hours': [],
            'peak_days': []
        }
        
        for action in actions:
            hour = action.get('hour_of_day', 0)
            day = action.get('day_of_week', 0)
            
            time_patterns['hourly_distribution'][hour] += 1
            time_patterns['daily_distribution'][day] += 1
        
        # Find peak hours (top 3)
        hourly_sorted = sorted(time_patterns['hourly_distribution'].items(), key=lambda x: x[1], reverse=True)
        time_patterns['peak_hours'] = [hour for hour, count in hourly_sorted[:3]]
        
        # Find peak days (top 3)
        daily_sorted = sorted(time_patterns['daily_distribution'].items(), key=lambda x: x[1], reverse=True)
        time_patterns['peak_days'] = [day for day, count in daily_sorted[:3]]
        
        return time_patterns

    def _analyze_sequence_patterns(self, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze action sequence patterns"""
        sequences = []
        
        # Create sequences of consecutive actions
        for i in range(len(actions) - 1):
            current_action = actions[i]['action']
            next_action = actions[i + 1]['action']
            sequences.append((current_action, next_action))
        
        # Count sequence frequencies
        sequence_counts = Counter(sequences)
        
        # Find common sequences (appearing at least 2 times)
        common_sequences = {seq: count for seq, count in sequence_counts.items() if count >= 2}
        
        return {
            'common_sequences': common_sequences,
            'total_sequences': len(sequences),
            'unique_sequences': len(sequence_counts)
        }

    def _analyze_context_patterns(self, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze context-based patterns"""
        context_patterns = defaultdict(lambda: defaultdict(int))
        
        for action in actions:
            action_type = action['action']
            context = action.get('context', {})
            
            # Analyze context keys and values
            for key, value in context.items():
                if isinstance(value, (str, int, float, bool)):
                    context_patterns[action_type][f"{key}:{value}"] += 1
        
        # Convert to regular dict for JSON serialization
        return {action: dict(contexts) for action, contexts in context_patterns.items()}

    def _analyze_frequency_patterns(self, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze action frequency patterns"""
        action_counts = Counter(action['action'] for action in actions)
        
        # Calculate frequencies
        total_actions = len(actions)
        frequencies = {action: count / total_actions for action, count in action_counts.items()}
        
        # Identify high-frequency actions (top 20%)
        sorted_frequencies = sorted(frequencies.items(), key=lambda x: x[1], reverse=True)
        high_frequency_threshold = 0.2  # Top 20%
        high_frequency_actions = sorted_frequencies[:max(1, int(len(sorted_frequencies) * high_frequency_threshold))]
        
        return {
            'action_frequencies': frequencies,
            'most_common_actions': [action for action, freq in high_frequency_actions],
            'total_unique_actions': len(action_counts)
        }

    def _update_global_patterns(self, action_record: Dict[str, Any]):
        """Update global patterns across all users"""
        global_patterns = self.user_patterns['global_patterns']
        
        # Update global action counts
        if 'action_counts' not in global_patterns:
            global_patterns['action_counts'] = defaultdict(int)
        
        global_patterns['action_counts'][action_record['action']] += 1
        
        # Update global time patterns
        if 'time_patterns' not in global_patterns:
            global_patterns['time_patterns'] = {
                'hourly': defaultdict(int),
                'daily': defaultdict(int)
            }
        
        global_patterns['time_patterns']['hourly'][action_record['hour_of_day']] += 1
        global_patterns['time_patterns']['daily'][action_record['day_of_week']] += 1

    def _calculate_learning_confidence(self, user_id: str) -> float:
        """Calculate confidence in learned patterns for a user"""
        user_data = self.user_patterns['users'].get(user_id, {})
        actions = user_data.get('action_history', [])
        
        if len(actions) < self.min_pattern_occurrences:
            return 0.0
        
        # Base confidence on number of actions and pattern consistency
        base_confidence = min(len(actions) / 50, 1.0)  # Max confidence at 50 actions
        
        # Adjust based on pattern strength
        habits = user_data.get('habits', {})
        pattern_strength = 0.0
        
        if habits:
            # Check time pattern consistency
            time_patterns = habits.get('time_patterns', {})
            if time_patterns.get('peak_hours'):
                pattern_strength += 0.3
            
            # Check sequence pattern consistency
            sequence_patterns = habits.get('sequence_patterns', {})
            if sequence_patterns.get('common_sequences'):
                pattern_strength += 0.3
            
            # Check frequency pattern consistency
            frequency_patterns = habits.get('frequency_patterns', {})
            if frequency_patterns.get('most_common_actions'):
                pattern_strength += 0.4
        
        return min(base_confidence + pattern_strength, 1.0)

    def _generate_pattern_based_recommendations(self, user_id: str) -> List[Dict[str, Any]]:
        """Generate recommendations based on learned patterns"""
        user_data = self.user_patterns['users'].get(user_id, {})
        habits = user_data.get('habits', {})
        
        recommendations = []
        
        # Time-based recommendations
        time_patterns = habits.get('time_patterns', {})
        if time_patterns.get('peak_hours'):
            recommendations.append({
                'type': 'time_optimization',
                'title': 'Optimize Your Peak Hours',
                'description': f'You\'re most active during hours {time_patterns["peak_hours"]}. Consider scheduling important tasks during these times.',
                'confidence': 0.8,
                'automation_potential': 0.6
            })
        
        # Sequence-based recommendations
        sequence_patterns = habits.get('sequence_patterns', {})
        common_sequences = sequence_patterns.get('common_sequences', {})
        if common_sequences:
            for (action1, action2), count in list(common_sequences.items())[:3]:
                recommendations.append({
                    'type': 'workflow_automation',
                    'title': f'Automate {action1} → {action2} Workflow',
                    'description': f'You often perform "{action2}" after "{action1}". This could be automated.',
                    'confidence': min(count / 10, 1.0),
                    'automation_potential': 0.9
                })
        
        # Frequency-based recommendations
        frequency_patterns = habits.get('frequency_patterns', {})
        most_common = frequency_patterns.get('most_common_actions', [])
        if most_common:
            for action in most_common[:2]:
                recommendations.append({
                    'type': 'repetitive_task_automation',
                    'title': f'Automate Frequent {action} Tasks',
                    'description': f'"{action}" is one of your most frequent activities. Consider setting up automation.',
                    'confidence': 0.7,
                    'automation_potential': 0.8
                })
        
        return recommendations

    def get_user_insights(self, user_id: str) -> Dict[str, Any]:
        """Get comprehensive insights for a user"""
        try:
            user_data = self.user_patterns['users'].get(user_id, {})
            
            if not user_data:
                return {
                    'success': False,
                    'message': 'No data available for this user'
                }
            
            actions = user_data.get('action_history', [])
            habits = user_data.get('habits', {})
            
            # Calculate insights
            insights = {
                'activity_summary': {
                    'total_actions': len(actions),
                    'unique_actions': len(set(action['action'] for action in actions)),
                    'learning_confidence': self._calculate_learning_confidence(user_id),
                    'data_collection_period': self._get_data_collection_period(actions)
                },
                'behavioral_patterns': habits,
                'productivity_metrics': self._calculate_productivity_metrics(actions),
                'automation_readiness': self._assess_automation_readiness(user_id),
                'recommendations': self._generate_pattern_based_recommendations(user_id)
            }
            
            return {
                'success': True,
                'insights': insights,
                'generated_at': datetime.now().isoformat()
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    def _get_data_collection_period(self, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Get the period over which data has been collected"""
        if not actions:
            return {'days': 0, 'start_date': None, 'end_date': None}
        
        timestamps = [datetime.fromisoformat(action['timestamp']) for action in actions]
        start_date = min(timestamps)
        end_date = max(timestamps)
        
        return {
            'days': (end_date - start_date).days + 1,
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat()
        }

    def _calculate_productivity_metrics(self, actions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate productivity metrics from user actions"""
        if not actions:
            return {}
        
        # Group actions by day
        daily_actions = defaultdict(int)
        for action in actions:
            date = datetime.fromisoformat(action['timestamp']).date()
            daily_actions[date] += 1
        
        daily_counts = list(daily_actions.values())
        
        return {
            'average_daily_actions': np.mean(daily_counts) if daily_counts else 0,
            'peak_daily_actions': max(daily_counts) if daily_counts else 0,
            'consistency_score': 1 - (np.std(daily_counts) / np.mean(daily_counts)) if daily_counts and np.mean(daily_counts) > 0 else 0,
            'active_days': len(daily_actions),
            'productivity_trend': self._calculate_productivity_trend(daily_actions)
        }

    def _calculate_productivity_trend(self, daily_actions: Dict) -> str:
        """Calculate productivity trend over time"""
        if len(daily_actions) < 7:
            return 'insufficient_data'
        
        # Get last 7 days vs previous 7 days
        sorted_dates = sorted(daily_actions.keys())
        
        if len(sorted_dates) < 14:
            return 'stable'
        
        recent_week = sorted_dates[-7:]
        previous_week = sorted_dates[-14:-7]
        
        recent_avg = np.mean([daily_actions[date] for date in recent_week])
        previous_avg = np.mean([daily_actions[date] for date in previous_week])
        
        if recent_avg > previous_avg * 1.1:
            return 'increasing'
        elif recent_avg < previous_avg * 0.9:
            return 'decreasing'
        else:
            return 'stable'

    def _assess_automation_readiness(self, user_id: str) -> Dict[str, Any]:
        """Assess how ready a user is for automation"""
        user_data = self.user_patterns['users'].get(user_id, {})
        actions = user_data.get('action_history', [])
        habits = user_data.get('habits', {})
        
        readiness_score = 0.0
        factors = []
        
        # Factor 1: Data sufficiency
        if len(actions) >= 20:
            readiness_score += 0.3
            factors.append('Sufficient data collected')
        
        # Factor 2: Pattern consistency
        if habits.get('sequence_patterns', {}).get('common_sequences'):
            readiness_score += 0.25
            factors.append('Consistent behavior patterns detected')
        
        # Factor 3: Repetitive actions
        frequency_patterns = habits.get('frequency_patterns', {})
        if frequency_patterns.get('most_common_actions'):
            readiness_score += 0.25
            factors.append('Repetitive tasks identified')
        
        # Factor 4: Time regularity
        time_patterns = habits.get('time_patterns', {})
        if time_patterns.get('peak_hours'):
            readiness_score += 0.2
            factors.append('Regular time patterns observed')
        
        # Determine readiness level
        if readiness_score >= 0.8:
            level = 'high'
        elif readiness_score >= 0.5:
            level = 'medium'
        elif readiness_score >= 0.3:
            level = 'low'
        else:
            level = 'not_ready'
        
        return {
            'readiness_score': round(readiness_score, 2),
            'readiness_level': level,
            'contributing_factors': factors,
            'recommendations': self._get_readiness_recommendations(level)
        }

    def _get_readiness_recommendations(self, level: str) -> List[str]:
        """Get recommendations based on automation readiness level"""
        recommendations = {
            'high': [
                'You\'re ready for advanced automation workflows',
                'Consider setting up multi-step automation sequences',
                'Explore integration with multiple business applications'
            ],
            'medium': [
                'Start with simple automation tasks',
                'Focus on your most repetitive activities',
                'Gradually expand automation as patterns become clearer'
            ],
            'low': [
                'Continue using the platform to establish patterns',
                'Focus on consistent daily usage',
                'Try manual workflows before automating'
            ],
            'not_ready': [
                'Use the platform more regularly to establish patterns',
                'Focus on learning the available features',
                'Manual task management is recommended for now'
            ]
        }
        
        return recommendations.get(level, [])

    def retrain_models(self, model_type: str = 'all') -> Dict[str, Any]:
        """Retrain ML models with latest data"""
        try:
            results = {}
            
            if model_type in ['all', 'pattern_classifier']:
                results['pattern_classifier'] = self._retrain_pattern_classifier()
            
            if model_type in ['all', 'habit_analyzer']:
                results['habit_analyzer'] = self._retrain_habit_analyzer()
            
            return {
                'success': True,
                'retrained_models': list(results.keys()),
                'results': results,
                'retrained_at': datetime.now().isoformat()
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    def _retrain_pattern_classifier(self) -> Dict[str, Any]:
        """Retrain the pattern classification model"""
        # This is a simplified implementation
        # In a real system, you would use actual ML training
        
        return {
            'model_type': 'pattern_classifier',
            'training_samples': len(self.learning_data['actions']),
            'accuracy': 0.85,  # Simulated accuracy
            'status': 'completed'
        }

    def _retrain_habit_analyzer(self) -> Dict[str, Any]:
        """Retrain the habit analysis model"""
        # This is a simplified implementation
        # In a real system, you would use actual ML training
        
        return {
            'model_type': 'habit_analyzer',
            'training_samples': len(self.user_patterns['users']),
            'accuracy': 0.78,  # Simulated accuracy
            'status': 'completed'
        }

    def get_processed_documents_count(self) -> int:
        """Get count of processed documents"""
        return len([action for action in self.learning_data['actions'] if action.get('action') == 'document_processed'])

    def get_learned_patterns_count(self) -> int:
        """Get count of learned patterns across all users"""
        total_patterns = 0
        for user_data in self.user_patterns['users'].values():
            habits = user_data.get('habits', {})
            for pattern_type, patterns in habits.items():
                if isinstance(patterns, dict):
                    total_patterns += len(patterns)
        return total_patterns

