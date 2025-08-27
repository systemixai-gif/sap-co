from flask import Blueprint, request, jsonify
from datetime import datetime
import os
import json
from src.services.ai_service import AIService
from src.services.nlp_service import NLPService
from src.services.learning_service import LearningService

kb_bp = Blueprint('knowledge_base', __name__)
ai_service = AIService()
nlp_service = NLPService()
learning_service = LearningService()

# In-memory storage for demo (in production, use database)
knowledge_files = {}

@kb_bp.route('/files', methods=['GET'])
def get_knowledge_files():
    """Get all knowledge base files for a user"""
    try:
        user_id = request.args.get('user_id', 'default')
        user_files = [file for file in knowledge_files.values() if file.get('user_id') == user_id]
        
        return jsonify({
            'success': True,
            'files': user_files,
            'count': len(user_files),
            'total_size': sum(file.get('size', 0) for file in user_files)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@kb_bp.route('/upload', methods=['POST'])
def upload_file():
    """Process uploaded file for knowledge base"""
    try:
        data = request.get_json()
        
        file_id = f"kb_{datetime.now().timestamp()}"
        file_info = {
            'id': file_id,
            'user_id': data.get('user_id', 'default'),
            'name': data.get('name', 'Unknown File'),
            'path': data.get('path', ''),
            'type': data.get('type', ''),
            'size': data.get('size', 0),
            'uploaded_at': datetime.now().isoformat(),
            'processed': False,
            'processing_status': 'pending',
            'analysis': None
        }
        
        knowledge_files[file_id] = file_info
        
        # Start processing (simulate async processing)
        processing_result = _process_knowledge_file(file_info)
        
        # Update file with processing results
        file_info.update(processing_result)
        
        # Learn from file upload
        learning_service.learn_from_action(
            file_info['user_id'],
            'file_uploaded',
            {
                'file_type': file_info['type'],
                'file_size': file_info['size']
            }
        )
        
        return jsonify({
            'success': True,
            'file': file_info
        }), 201
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def _process_knowledge_file(file_info):
    """Process a knowledge base file"""
    try:
        # Simulate file content extraction based on type
        content = _extract_file_content(file_info)
        
        # Analyze content with NLP service
        nlp_analysis = nlp_service.analyze_text(content)
        
        # Process with AI service
        ai_analysis = ai_service.process_document(file_info['path'], file_info['type'])
        
        # Generate insights
        insights = _generate_file_insights(content, nlp_analysis, ai_analysis)
        
        return {
            'processed': True,
            'processing_status': 'completed',
            'processed_at': datetime.now().isoformat(),
            'content_preview': content[:500] + '...' if len(content) > 500 else content,
            'analysis': {
                'nlp_analysis': nlp_analysis.get('analysis', {}),
                'ai_analysis': ai_analysis.get('analysis', {}),
                'insights': insights
            }
        }
    
    except Exception as e:
        return {
            'processed': False,
            'processing_status': 'failed',
            'error': str(e)
        }

def _extract_file_content(file_info):
    """Extract content from file based on type"""
    file_type = file_info['type'].lower()
    file_name = file_info['name']
    
    # Simulate content extraction based on file type
    if file_type == 'pdf':
        return f"""
        Business Process Documentation - {file_name}
        
        This document outlines the standard operating procedures for customer onboarding and account management.
        
        1. Customer Onboarding Process
        - Initial contact and qualification
        - Documentation collection and verification
        - Account setup and configuration
        - Welcome communication and training
        
        2. Account Management Workflow
        - Regular check-ins and status updates
        - Performance monitoring and reporting
        - Issue resolution and escalation procedures
        - Renewal and expansion opportunities
        
        3. Automation Opportunities
        - Email notifications for status updates
        - Automated document collection workflows
        - Performance report generation
        - Renewal reminder scheduling
        """
    
    elif file_type in ['doc', 'docx']:
        return f"""
        Standard Operating Procedures - {file_name}
        
        Email Management Guidelines:
        - Check email every 2 hours during business hours
        - Respond to urgent emails within 1 hour
        - Sort emails into appropriate folders
        - Archive completed conversations
        
        Report Generation Process:
        - Collect data from CRM and analytics tools
        - Generate weekly performance reports
        - Distribute reports to stakeholders
        - Schedule monthly review meetings
        
        Data Entry Procedures:
        - Validate all incoming data for accuracy
        - Enter data into CRM system daily
        - Update customer records with new information
        - Generate data quality reports weekly
        """
    
    elif file_type == 'txt':
        return f"""
        Meeting Notes - {file_name}
        
        Weekly Team Standup - Key Points:
        - Current project status and blockers
        - Upcoming deadlines and deliverables
        - Resource allocation and capacity planning
        - Process improvement opportunities
        
        Action Items:
        - Automate weekly report generation
        - Set up automated project status updates
        - Implement automated meeting scheduling
        - Create workflow for task assignment
        
        Automation Ideas:
        - Email templates for common responses
        - Automated data backup procedures
        - Integration between project management tools
        - Automated time tracking and reporting
        """
    
    else:
        return f"""
        Document Content - {file_name}
        
        This is a sample document containing business process information.
        The content includes workflows, procedures, and potential automation opportunities.
        
        Key areas identified for automation:
        - Repetitive data entry tasks
        - Email communication workflows
        - Report generation processes
        - Meeting scheduling and coordination
        """

def _generate_file_insights(content, nlp_analysis, ai_analysis):
    """Generate insights from file analysis"""
    insights = {
        'content_type': 'business_process',
        'automation_readiness': 0.8,
        'key_themes': [],
        'automation_opportunities': [],
        'knowledge_gaps': [],
        'recommendations': []
    }
    
    # Extract key themes from NLP analysis
    if nlp_analysis.get('success'):
        analysis_data = nlp_analysis.get('analysis', {})
        
        # Get categories with high scores
        categories = analysis_data.get('categories', {})
        high_score_categories = [cat for cat, score in categories.items() if score > 0.3]
        insights['key_themes'] = high_score_categories
        
        # Get automation opportunities from NLP
        nlp_opportunities = analysis_data.get('automation_opportunities', [])
        insights['automation_opportunities'].extend(nlp_opportunities)
    
    # Extract insights from AI analysis
    if ai_analysis.get('success'):
        ai_data = ai_analysis.get('analysis', {})
        ai_opportunities = ai_data.get('automation_opportunities', [])
        insights['automation_opportunities'].extend(ai_opportunities)
    
    # Generate recommendations based on content
    content_lower = content.lower()
    
    if 'email' in content_lower:
        insights['recommendations'].append({
            'type': 'email_automation',
            'title': 'Email Workflow Automation',
            'description': 'Set up automated email sorting and response workflows',
            'priority': 'high'
        })
    
    if 'report' in content_lower:
        insights['recommendations'].append({
            'type': 'report_automation',
            'title': 'Report Generation Automation',
            'description': 'Automate report generation and distribution processes',
            'priority': 'medium'
        })
    
    if 'data entry' in content_lower or 'data' in content_lower:
        insights['recommendations'].append({
            'type': 'data_automation',
            'title': 'Data Processing Automation',
            'description': 'Implement automated data entry and validation workflows',
            'priority': 'high'
        })
    
    if 'meeting' in content_lower or 'schedule' in content_lower:
        insights['recommendations'].append({
            'type': 'scheduling_automation',
            'title': 'Meeting Scheduling Automation',
            'description': 'Set up automated meeting scheduling and coordination',
            'priority': 'medium'
        })
    
    # Identify knowledge gaps
    if len(insights['automation_opportunities']) < 2:
        insights['knowledge_gaps'].append('Limited automation opportunities identified - consider uploading more detailed process documentation')
    
    if not insights['key_themes']:
        insights['knowledge_gaps'].append('Business domain not clearly identified - add more domain-specific documentation')
    
    return insights

@kb_bp.route('/files/<file_id>', methods=['GET'])
def get_file_details(file_id):
    """Get detailed information about a specific file"""
    try:
        file_info = knowledge_files.get(file_id)
        
        if not file_info:
            return jsonify({'error': 'File not found'}), 404
        
        return jsonify({
            'success': True,
            'file': file_info
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@kb_bp.route('/files/<file_id>', methods=['DELETE'])
def delete_file(file_id):
    """Delete a file from knowledge base"""
    try:
        file_info = knowledge_files.get(file_id)
        
        if not file_info:
            return jsonify({'error': 'File not found'}), 404
        
        # Learn from file deletion
        learning_service.learn_from_action(
            file_info['user_id'],
            'file_deleted',
            {
                'file_id': file_id,
                'file_type': file_info.get('type')
            }
        )
        
        del knowledge_files[file_id]
        
        return jsonify({
            'success': True,
            'message': 'File deleted successfully'
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@kb_bp.route('/search', methods=['POST'])
def search_knowledge_base():
    """Search through knowledge base content"""
    try:
        data = request.get_json()
        query = data.get('query', '')
        user_id = data.get('user_id', 'default')
        
        if not query:
            return jsonify({'error': 'No search query provided'}), 400
        
        # Get user's files
        user_files = [file for file in knowledge_files.values() if file.get('user_id') == user_id and file.get('processed')]
        
        # Simple search implementation
        results = []
        query_lower = query.lower()
        
        for file_info in user_files:
            relevance_score = 0
            matched_content = []
            
            # Search in file name
            if query_lower in file_info['name'].lower():
                relevance_score += 0.3
                matched_content.append(f"Filename: {file_info['name']}")
            
            # Search in content preview
            content_preview = file_info.get('content_preview', '')
            if query_lower in content_preview.lower():
                relevance_score += 0.5
                # Find the sentence containing the query
                sentences = content_preview.split('.')
                for sentence in sentences:
                    if query_lower in sentence.lower():
                        matched_content.append(sentence.strip())
                        break
            
            # Search in analysis data
            analysis = file_info.get('analysis', {})
            if analysis:
                # Search in keywords
                nlp_analysis = analysis.get('nlp_analysis', {})
                keywords = nlp_analysis.get('keywords', [])
                for keyword_info in keywords:
                    if query_lower in keyword_info.get('word', '').lower():
                        relevance_score += 0.2
                        matched_content.append(f"Keyword: {keyword_info['word']}")
            
            if relevance_score > 0:
                results.append({
                    'file_id': file_info['id'],
                    'file_name': file_info['name'],
                    'file_type': file_info['type'],
                    'relevance_score': relevance_score,
                    'matched_content': matched_content[:3],  # Limit to top 3 matches
                    'uploaded_at': file_info['uploaded_at']
                })
        
        # Sort by relevance score
        results.sort(key=lambda x: x['relevance_score'], reverse=True)
        
        return jsonify({
            'success': True,
            'query': query,
            'results': results[:10],  # Limit to top 10 results
            'total_results': len(results)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@kb_bp.route('/insights', methods=['GET'])
def get_knowledge_insights():
    """Get insights from the knowledge base"""
    try:
        user_id = request.args.get('user_id', 'default')
        user_files = [file for file in knowledge_files.values() if file.get('user_id') == user_id and file.get('processed')]
        
        if not user_files:
            return jsonify({
                'success': True,
                'insights': {
                    'total_files': 0,
                    'message': 'No processed files found'
                }
            })
        
        # Aggregate insights
        total_files = len(user_files)
        total_size = sum(file.get('size', 0) for file in user_files)
        
        # Collect all themes and opportunities
        all_themes = []
        all_opportunities = []
        all_recommendations = []
        
        for file_info in user_files:
            analysis = file_info.get('analysis', {})
            insights = analysis.get('insights', {})
            
            all_themes.extend(insights.get('key_themes', []))
            all_opportunities.extend(insights.get('automation_opportunities', []))
            all_recommendations.extend(insights.get('recommendations', []))
        
        # Count theme frequencies
        from collections import Counter
        theme_counts = Counter(all_themes)
        top_themes = dict(theme_counts.most_common(5))
        
        # Count opportunity types
        opportunity_types = Counter(opp.get('type', 'unknown') for opp in all_opportunities)
        
        # Group recommendations by type
        recommendation_types = Counter(rec.get('type', 'unknown') for rec in all_recommendations)
        
        # Calculate knowledge coverage
        coverage_areas = {
            'business_processes': sum(1 for theme in all_themes if theme in ['operations', 'automation']),
            'communication': sum(1 for theme in all_themes if theme in ['communication', 'email']),
            'data_management': sum(1 for theme in all_themes if theme in ['data', 'analytics']),
            'sales_marketing': sum(1 for theme in all_themes if theme in ['sales', 'marketing'])
        }
        
        total_coverage = sum(coverage_areas.values())
        coverage_percentages = {
            area: round((count / total_coverage * 100), 1) if total_coverage > 0 else 0
            for area, count in coverage_areas.items()
        }
        
        insights = {
            'summary': {
                'total_files': total_files,
                'total_size_mb': round(total_size / (1024 * 1024), 2),
                'processing_completion': 100.0,  # All files are processed in this demo
                'knowledge_score': min(total_files * 10, 100)  # Simple scoring
            },
            'content_analysis': {
                'top_themes': top_themes,
                'automation_opportunities': len(all_opportunities),
                'opportunity_types': dict(opportunity_types),
                'recommendations_count': len(all_recommendations),
                'recommendation_types': dict(recommendation_types)
            },
            'knowledge_coverage': {
                'areas': coverage_percentages,
                'strengths': [area for area, pct in coverage_percentages.items() if pct > 20],
                'gaps': [area for area, pct in coverage_percentages.items() if pct < 10]
            },
            'automation_readiness': {
                'overall_score': min(len(all_opportunities) * 15, 100),
                'ready_areas': list(opportunity_types.keys())[:3],
                'next_steps': _generate_next_steps(all_recommendations)
            }
        }
        
        return jsonify({
            'success': True,
            'insights': insights,
            'generated_at': datetime.now().isoformat()
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def _generate_next_steps(recommendations):
    """Generate next steps based on recommendations"""
    if not recommendations:
        return ['Upload more documents to get personalized recommendations']
    
    # Group by priority
    high_priority = [rec for rec in recommendations if rec.get('priority') == 'high']
    medium_priority = [rec for rec in recommendations if rec.get('priority') == 'medium']
    
    next_steps = []
    
    if high_priority:
        next_steps.append(f"Start with high-priority automation: {high_priority[0].get('title', 'Unknown')}")
    
    if medium_priority:
        next_steps.append(f"Consider implementing: {medium_priority[0].get('title', 'Unknown')}")
    
    next_steps.append("Review and configure automation templates in the Tasks section")
    
    return next_steps[:3]

@kb_bp.route('/export', methods=['POST'])
def export_knowledge_base():
    """Export knowledge base data"""
    try:
        data = request.get_json()
        user_id = data.get('user_id', 'default')
        export_format = data.get('format', 'json')
        
        user_files = [file for file in knowledge_files.values() if file.get('user_id') == user_id]
        
        if export_format == 'json':
            export_data = {
                'exported_at': datetime.now().isoformat(),
                'user_id': user_id,
                'total_files': len(user_files),
                'files': user_files
            }
            
            return jsonify({
                'success': True,
                'export_data': export_data,
                'format': 'json'
            })
        
        else:
            return jsonify({'error': 'Unsupported export format'}), 400
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

