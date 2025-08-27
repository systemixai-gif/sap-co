import os
import json
import numpy as np
from datetime import datetime
from typing import Dict, List, Any, Optional
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.cluster import KMeans
import nltk
from nltk.tokenize import word_tokenize, sent_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
import openai
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class AIService:
    def __init__(self):
        self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
        self.lemmatizer = WordNetLemmatizer()
        self.knowledge_base = {}
        self.user_patterns = {}
        self.automation_templates = self._load_automation_templates()
        
        # Initialize OpenAI if API key is available
        if os.getenv('OPENAI_API_KEY'):
            openai.api_key = os.getenv('OPENAI_API_KEY')
            self.openai_available = True
        else:
            self.openai_available = False
        
        # Download required NLTK data
        try:
            nltk.data.find('tokenizers/punkt')
        except LookupError:
            nltk.download('punkt')
        
        try:
            nltk.data.find('corpora/stopwords')
        except LookupError:
            nltk.download('stopwords')
        
        try:
            nltk.data.find('corpora/wordnet')
        except LookupError:
            nltk.download('wordnet')

    def _load_automation_templates(self) -> Dict[str, Any]:
        """Load predefined automation templates"""
        return {
            'email_automation': {
                'patterns': ['email', 'inbox', 'reply', 'forward', 'sort'],
                'confidence_threshold': 0.7,
                'estimated_time_savings': 0.8,
                'complexity': 'medium'
            },
            'report_generation': {
                'patterns': ['report', 'generate', 'data', 'analysis', 'chart'],
                'confidence_threshold': 0.75,
                'estimated_time_savings': 0.9,
                'complexity': 'high'
            },
            'data_entry': {
                'patterns': ['data', 'entry', 'input', 'form', 'field'],
                'confidence_threshold': 0.8,
                'estimated_time_savings': 0.85,
                'complexity': 'low'
            },
            'meeting_scheduling': {
                'patterns': ['meeting', 'schedule', 'calendar', 'appointment'],
                'confidence_threshold': 0.75,
                'estimated_time_savings': 0.7,
                'complexity': 'medium'
            },
            'document_processing': {
                'patterns': ['document', 'file', 'process', 'convert', 'format'],
                'confidence_threshold': 0.7,
                'estimated_time_savings': 0.75,
                'complexity': 'medium'
            }
        }

    def process_document(self, file_path: str, file_type: str) -> Dict[str, Any]:
        """Process a document and extract knowledge"""
        try:
            # Simulate document processing
            content = f"Processed content from {file_path}"
            
            # Extract key information
            analysis = {
                'file_path': file_path,
                'file_type': file_type,
                'processed_at': datetime.now().isoformat(),
                'content_summary': self._summarize_content(content),
                'key_entities': self._extract_entities(content),
                'topics': self._extract_topics(content),
                'automation_opportunities': self._identify_automation_opportunities(content)
            }
            
            # Store in knowledge base
            doc_id = f"{file_type}_{datetime.now().timestamp()}"
            self.knowledge_base[doc_id] = analysis
            
            return {
                'success': True,
                'document_id': doc_id,
                'analysis': analysis
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    def _summarize_content(self, content: str) -> str:
        """Generate a summary of the content"""
        if self.openai_available and len(content) > 100:
            try:
                response = openai.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant that summarizes documents for business automation purposes."},
                        {"role": "user", "content": f"Summarize this content in 2-3 sentences: {content[:1000]}"}
                    ],
                    max_tokens=150
                )
                return response.choices[0].message.content
            except:
                pass
        
        # Fallback to simple summarization
        sentences = sent_tokenize(content)
        return ' '.join(sentences[:2]) if sentences else "No content to summarize"

    def _extract_entities(self, content: str) -> List[str]:
        """Extract key entities from content"""
        # Simple entity extraction using keywords
        words = word_tokenize(content.lower())
        stop_words = set(stopwords.words('english'))
        
        # Filter out stop words and short words
        entities = [word for word in words if word not in stop_words and len(word) > 3]
        
        # Return top 10 most relevant entities
        return list(set(entities))[:10]

    def _extract_topics(self, content: str) -> List[str]:
        """Extract main topics from content"""
        # Simple topic extraction
        business_keywords = {
            'sales': ['sales', 'revenue', 'customer', 'lead', 'deal'],
            'marketing': ['marketing', 'campaign', 'brand', 'promotion'],
            'operations': ['process', 'workflow', 'operation', 'procedure'],
            'finance': ['finance', 'budget', 'cost', 'expense', 'profit'],
            'hr': ['employee', 'staff', 'hiring', 'training', 'performance']
        }
        
        content_lower = content.lower()
        topics = []
        
        for topic, keywords in business_keywords.items():
            if any(keyword in content_lower for keyword in keywords):
                topics.append(topic)
        
        return topics

    def _identify_automation_opportunities(self, content: str) -> List[Dict[str, Any]]:
        """Identify potential automation opportunities in content"""
        opportunities = []
        content_lower = content.lower()
        
        for template_name, template in self.automation_templates.items():
            score = 0
            matched_patterns = []
            
            for pattern in template['patterns']:
                if pattern in content_lower:
                    score += 1
                    matched_patterns.append(pattern)
            
            confidence = score / len(template['patterns'])
            
            if confidence >= template['confidence_threshold']:
                opportunities.append({
                    'type': template_name,
                    'confidence': confidence,
                    'matched_patterns': matched_patterns,
                    'estimated_time_savings': template['estimated_time_savings'],
                    'complexity': template['complexity']
                })
        
        return sorted(opportunities, key=lambda x: x['confidence'], reverse=True)

    def generate_recommendations(self, user_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Generate personalized automation recommendations"""
        try:
            # Get user patterns
            user_patterns = self.user_patterns.get(user_id, {})
            
            recommendations = []
            
            # Analyze recent activities
            recent_activities = context.get('recent_activities', [])
            if recent_activities:
                recommendations.extend(self._analyze_activity_patterns(recent_activities))
            
            # Check knowledge base for relevant automation opportunities
            if self.knowledge_base:
                recommendations.extend(self._get_knowledge_based_recommendations())
            
            # Add template-based recommendations
            recommendations.extend(self._get_template_recommendations(user_patterns))
            
            # Sort by priority and confidence
            recommendations = sorted(recommendations, key=lambda x: (x.get('priority', 0), x.get('confidence', 0)), reverse=True)
            
            return {
                'success': True,
                'recommendations': recommendations[:5],  # Top 5 recommendations
                'user_id': user_id,
                'generated_at': datetime.now().isoformat()
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    def _analyze_activity_patterns(self, activities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Analyze user activity patterns for automation opportunities"""
        recommendations = []
        
        # Group activities by type
        activity_counts = {}
        for activity in activities:
            activity_type = activity.get('type', 'unknown')
            activity_counts[activity_type] = activity_counts.get(activity_type, 0) + 1
        
        # Recommend automation for frequently repeated activities
        for activity_type, count in activity_counts.items():
            if count >= 3:  # Threshold for repetitive tasks
                recommendations.append({
                    'type': 'activity_automation',
                    'title': f'Automate {activity_type} tasks',
                    'description': f'You\'ve performed {count} {activity_type} tasks recently. Consider automating this workflow.',
                    'confidence': min(count / 10, 1.0),
                    'priority': count,
                    'estimated_time_savings': 0.6,
                    'automation_type': activity_type
                })
        
        return recommendations

    def _get_knowledge_based_recommendations(self) -> List[Dict[str, Any]]:
        """Get recommendations based on knowledge base analysis"""
        recommendations = []
        
        for doc_id, analysis in self.knowledge_base.items():
            opportunities = analysis.get('automation_opportunities', [])
            for opportunity in opportunities:
                recommendations.append({
                    'type': 'knowledge_based',
                    'title': f'Automate {opportunity["type"].replace("_", " ").title()}',
                    'description': f'Based on your documents, we found opportunities for {opportunity["type"]} automation.',
                    'confidence': opportunity['confidence'],
                    'priority': opportunity['confidence'] * 10,
                    'estimated_time_savings': opportunity['estimated_time_savings'],
                    'automation_type': opportunity['type'],
                    'source_document': doc_id
                })
        
        return recommendations

    def _get_template_recommendations(self, user_patterns: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get template-based recommendations"""
        recommendations = []
        
        for template_name, template in self.automation_templates.items():
            # Check if user hasn't already automated this type
            if template_name not in user_patterns.get('automated_types', []):
                recommendations.append({
                    'type': 'template_based',
                    'title': f'Try {template_name.replace("_", " ").title()} Automation',
                    'description': f'Automate your {template_name.replace("_", " ")} workflows to save time.',
                    'confidence': 0.5,  # Default confidence for templates
                    'priority': 5,
                    'estimated_time_savings': template['estimated_time_savings'],
                    'automation_type': template_name,
                    'complexity': template['complexity']
                })
        
        return recommendations

    def predict_automation_opportunity(self, task_description: str, user_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Predict automation opportunity for a given task"""
        try:
            # Analyze task description
            task_lower = task_description.lower()
            
            best_match = None
            best_score = 0
            
            for template_name, template in self.automation_templates.items():
                score = 0
                matched_patterns = []
                
                for pattern in template['patterns']:
                    if pattern in task_lower:
                        score += 1
                        matched_patterns.append(pattern)
                
                confidence = score / len(template['patterns'])
                
                if confidence > best_score:
                    best_score = confidence
                    best_match = {
                        'automation_type': template_name,
                        'confidence': confidence,
                        'matched_patterns': matched_patterns,
                        'estimated_time_savings': template['estimated_time_savings'],
                        'complexity': template['complexity']
                    }
            
            # Enhance prediction with user history
            if user_history and best_match:
                similar_tasks = [task for task in user_history if any(pattern in task.get('description', '').lower() for pattern in best_match['matched_patterns'])]
                if similar_tasks:
                    best_match['historical_frequency'] = len(similar_tasks)
                    best_match['confidence'] = min(best_match['confidence'] + 0.1, 1.0)
            
            return {
                'success': True,
                'task_description': task_description,
                'prediction': best_match,
                'recommended': best_match['confidence'] > 0.6 if best_match else False
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    def optimize_workflow(self, workflow_steps: List[Dict[str, Any]], performance_data: Dict[str, Any]) -> Dict[str, Any]:
        """Optimize workflow based on performance data"""
        try:
            optimizations = []
            
            # Analyze step durations
            for i, step in enumerate(workflow_steps):
                step_time = step.get('duration', 0)
                if step_time > performance_data.get('average_step_time', 30):
                    optimizations.append({
                        'step_index': i,
                        'step_name': step.get('name', f'Step {i+1}'),
                        'issue': 'high_duration',
                        'current_time': step_time,
                        'suggested_improvement': 'Consider automating this step or breaking it into smaller tasks',
                        'potential_savings': step_time * 0.5
                    })
            
            # Look for repetitive patterns
            step_names = [step.get('name', '') for step in workflow_steps]
            for i, name in enumerate(step_names):
                if step_names.count(name) > 1:
                    optimizations.append({
                        'step_index': i,
                        'step_name': name,
                        'issue': 'repetitive_task',
                        'suggestion': 'Consolidate repetitive steps or create a reusable template',
                        'potential_savings': 'High'
                    })
            
            # Calculate overall optimization potential
            total_time = sum(step.get('duration', 0) for step in workflow_steps)
            potential_savings = sum(opt.get('potential_savings', 0) for opt in optimizations if isinstance(opt.get('potential_savings'), (int, float)))
            
            return {
                'success': True,
                'workflow_analysis': {
                    'total_steps': len(workflow_steps),
                    'total_time': total_time,
                    'optimization_opportunities': len(optimizations),
                    'potential_time_savings': potential_savings,
                    'efficiency_score': max(0, 100 - (len(optimizations) * 10))
                },
                'optimizations': optimizations,
                'recommendations': self._generate_workflow_recommendations(optimizations)
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    def _generate_workflow_recommendations(self, optimizations: List[Dict[str, Any]]) -> List[str]:
        """Generate high-level workflow recommendations"""
        recommendations = []
        
        if any(opt['issue'] == 'high_duration' for opt in optimizations):
            recommendations.append("Consider automating time-consuming steps to improve efficiency")
        
        if any(opt['issue'] == 'repetitive_task' for opt in optimizations):
            recommendations.append("Create templates or macros for repetitive tasks")
        
        if len(optimizations) > 3:
            recommendations.append("This workflow has multiple optimization opportunities - consider a comprehensive redesign")
        
        if not optimizations:
            recommendations.append("Your workflow is already well-optimized!")
        
        return recommendations

