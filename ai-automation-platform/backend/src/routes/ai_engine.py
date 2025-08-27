from flask import Blueprint, request, jsonify
import os
import json
import numpy as np
from datetime import datetime
from src.services.ai_service import AIService
from src.services.nlp_service import NLPService
from src.services.learning_service import LearningService

ai_bp = Blueprint('ai', __name__)
ai_service = AIService()
nlp_service = NLPService()
learning_service = LearningService()

@ai_bp.route('/analyze-text', methods=['POST'])
def analyze_text():
    """Analyze text content using NLP"""
    try:
        data = request.get_json()
        text = data.get('text', '')
        
        if not text:
            return jsonify({'error': 'No text provided'}), 400
        
        analysis = nlp_service.analyze_text(text)
        return jsonify(analysis)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@ai_bp.route('/process-document', methods=['POST'])
def process_document():
    """Process uploaded document for knowledge base"""
    try:
        data = request.get_json()
        file_path = data.get('file_path', '')
        file_type = data.get('file_type', '')
        
        if not file_path:
            return jsonify({'error': 'No file path provided'}), 400
        
        result = ai_service.process_document(file_path, file_type)
        return jsonify(result)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@ai_bp.route('/generate-recommendations', methods=['POST'])
def generate_recommendations():
    """Generate automation recommendations based on user patterns"""
    try:
        data = request.get_json()
        user_id = data.get('user_id', 'default')
        context = data.get('context', {})
        
        recommendations = ai_service.generate_recommendations(user_id, context)
        return jsonify(recommendations)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@ai_bp.route('/learn-pattern', methods=['POST'])
def learn_pattern():
    """Learn from user behavior patterns"""
    try:
        data = request.get_json()
        user_id = data.get('user_id', 'default')
        action = data.get('action', '')
        context = data.get('context', {})
        
        result = learning_service.learn_from_action(user_id, action, context)
        return jsonify(result)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@ai_bp.route('/predict-automation', methods=['POST'])
def predict_automation():
    """Predict automation opportunities"""
    try:
        data = request.get_json()
        task_description = data.get('task_description', '')
        user_history = data.get('user_history', [])
        
        prediction = ai_service.predict_automation_opportunity(task_description, user_history)
        return jsonify(prediction)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@ai_bp.route('/optimize-workflow', methods=['POST'])
def optimize_workflow():
    """Optimize existing workflow based on AI analysis"""
    try:
        data = request.get_json()
        workflow_steps = data.get('workflow_steps', [])
        performance_data = data.get('performance_data', {})
        
        optimization = ai_service.optimize_workflow(workflow_steps, performance_data)
        return jsonify(optimization)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@ai_bp.route('/status', methods=['GET'])
def ai_status():
    """Get AI engine status and capabilities"""
    try:
        status = {
            'status': 'active',
            'capabilities': {
                'nlp_processing': True,
                'document_analysis': True,
                'pattern_learning': True,
                'recommendation_engine': True,
                'workflow_optimization': True
            },
            'models': {
                'text_analysis': 'active',
                'pattern_recognition': 'active',
                'recommendation_engine': 'active'
            },
            'performance': {
                'accuracy': 94.2,
                'learning_progress': 78,
                'processed_documents': learning_service.get_processed_documents_count(),
                'learned_patterns': learning_service.get_learned_patterns_count()
            },
            'last_updated': datetime.now().isoformat()
        }
        return jsonify(status)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@ai_bp.route('/retrain', methods=['POST'])
def retrain_models():
    """Retrain AI models with latest data"""
    try:
        data = request.get_json()
        model_type = data.get('model_type', 'all')
        
        result = learning_service.retrain_models(model_type)
        return jsonify(result)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

