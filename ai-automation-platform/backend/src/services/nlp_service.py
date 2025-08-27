import re
import json
import numpy as np
from typing import Dict, List, Any, Tuple
from collections import Counter
import nltk
from nltk.tokenize import word_tokenize, sent_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tag import pos_tag
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import openai
import os
from datetime import datetime

class NLPService:
    def __init__(self):
        self.lemmatizer = WordNetLemmatizer()
        self.stop_words = set(stopwords.words('english'))
        self.vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
        
        # Business-specific keyword categories
        self.business_categories = {
            'automation': ['automate', 'automatic', 'schedule', 'trigger', 'workflow', 'process', 'batch'],
            'communication': ['email', 'message', 'notify', 'alert', 'send', 'receive', 'communicate'],
            'data': ['data', 'information', 'record', 'database', 'file', 'document', 'report'],
            'sales': ['sales', 'lead', 'customer', 'deal', 'opportunity', 'revenue', 'quote'],
            'marketing': ['marketing', 'campaign', 'promotion', 'brand', 'advertisement', 'social'],
            'finance': ['finance', 'budget', 'cost', 'expense', 'profit', 'invoice', 'payment'],
            'operations': ['operations', 'logistics', 'supply', 'inventory', 'production', 'delivery'],
            'hr': ['employee', 'staff', 'hiring', 'training', 'performance', 'payroll', 'benefits']
        }
        
        # Automation intent patterns
        self.automation_patterns = {
            'scheduling': [
                r'schedule\s+\w+',
                r'every\s+(day|week|month)',
                r'at\s+\d+:\d+',
                r'recurring\s+\w+'
            ],
            'data_processing': [
                r'process\s+\w+\s+data',
                r'extract\s+from\s+\w+',
                r'convert\s+\w+\s+to\s+\w+',
                r'import\s+\w+\s+file'
            ],
            'notification': [
                r'send\s+\w+\s+when',
                r'notify\s+\w+\s+if',
                r'alert\s+when\s+\w+',
                r'email\s+\w+\s+about'
            ],
            'integration': [
                r'connect\s+\w+\s+to\s+\w+',
                r'sync\s+\w+\s+with\s+\w+',
                r'integrate\s+\w+',
                r'link\s+\w+\s+and\s+\w+'
            ]
        }

    def analyze_text(self, text: str) -> Dict[str, Any]:
        """Comprehensive text analysis for automation insights"""
        try:
            # Basic text statistics
            stats = self._get_text_statistics(text)
            
            # Extract entities and keywords
            entities = self._extract_entities(text)
            keywords = self._extract_keywords(text)
            
            # Categorize content
            categories = self._categorize_content(text)
            
            # Detect automation intent
            automation_intent = self._detect_automation_intent(text)
            
            # Sentiment analysis
            sentiment = self._analyze_sentiment(text)
            
            # Extract action items
            action_items = self._extract_action_items(text)
            
            # Identify automation opportunities
            opportunities = self._identify_automation_opportunities(text)
            
            return {
                'success': True,
                'analysis': {
                    'statistics': stats,
                    'entities': entities,
                    'keywords': keywords,
                    'categories': categories,
                    'automation_intent': automation_intent,
                    'sentiment': sentiment,
                    'action_items': action_items,
                    'automation_opportunities': opportunities
                },
                'processed_at': datetime.now().isoformat()
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    def _get_text_statistics(self, text: str) -> Dict[str, Any]:
        """Get basic text statistics"""
        sentences = sent_tokenize(text)
        words = word_tokenize(text)
        
        return {
            'character_count': len(text),
            'word_count': len(words),
            'sentence_count': len(sentences),
            'average_words_per_sentence': len(words) / len(sentences) if sentences else 0,
            'complexity_score': self._calculate_complexity_score(text)
        }

    def _calculate_complexity_score(self, text: str) -> float:
        """Calculate text complexity score (0-1)"""
        words = word_tokenize(text.lower())
        
        # Factors that increase complexity
        long_words = sum(1 for word in words if len(word) > 6)
        technical_terms = sum(1 for word in words if word in ['api', 'database', 'integration', 'workflow', 'automation'])
        
        complexity = (long_words + technical_terms) / len(words) if words else 0
        return min(complexity, 1.0)

    def _extract_entities(self, text: str) -> List[Dict[str, Any]]:
        """Extract named entities and important terms"""
        words = word_tokenize(text)
        pos_tags = pos_tag(words)
        
        entities = []
        
        # Extract proper nouns (potential company/product names)
        proper_nouns = [word for word, pos in pos_tags if pos in ['NNP', 'NNPS']]
        
        # Extract important business terms
        business_terms = []
        text_lower = text.lower()
        
        for category, terms in self.business_categories.items():
            found_terms = [term for term in terms if term in text_lower]
            if found_terms:
                business_terms.extend([(term, category) for term in found_terms])
        
        # Combine entities
        for noun in set(proper_nouns):
            entities.append({
                'text': noun,
                'type': 'proper_noun',
                'category': 'organization'
            })
        
        for term, category in business_terms:
            entities.append({
                'text': term,
                'type': 'business_term',
                'category': category
            })
        
        return entities[:20]  # Limit to top 20 entities

    def _extract_keywords(self, text: str) -> List[Dict[str, Any]]:
        """Extract important keywords with relevance scores"""
        words = word_tokenize(text.lower())
        
        # Remove stop words and short words
        filtered_words = [
            self.lemmatizer.lemmatize(word) 
            for word in words 
            if word not in self.stop_words and len(word) > 3 and word.isalpha()
        ]
        
        # Count word frequencies
        word_freq = Counter(filtered_words)
        
        # Calculate TF-IDF-like scores
        total_words = len(filtered_words)
        keywords = []
        
        for word, freq in word_freq.most_common(15):
            score = freq / total_words
            
            # Boost score for business-relevant terms
            for category, terms in self.business_categories.items():
                if word in terms:
                    score *= 1.5
                    break
            
            keywords.append({
                'word': word,
                'frequency': freq,
                'relevance_score': round(score, 3),
                'category': self._get_word_category(word)
            })
        
        return keywords

    def _get_word_category(self, word: str) -> str:
        """Get the business category for a word"""
        for category, terms in self.business_categories.items():
            if word in terms:
                return category
        return 'general'

    def _categorize_content(self, text: str) -> Dict[str, float]:
        """Categorize content by business domain"""
        text_lower = text.lower()
        category_scores = {}
        
        for category, terms in self.business_categories.items():
            matches = sum(1 for term in terms if term in text_lower)
            score = matches / len(terms) if terms else 0
            category_scores[category] = round(score, 3)
        
        return category_scores

    def _detect_automation_intent(self, text: str) -> Dict[str, Any]:
        """Detect automation intent in text"""
        text_lower = text.lower()
        intent_scores = {}
        matched_patterns = {}
        
        for intent, patterns in self.automation_patterns.items():
            matches = []
            for pattern in patterns:
                found = re.findall(pattern, text_lower)
                matches.extend(found)
            
            score = len(matches) / len(patterns) if patterns else 0
            intent_scores[intent] = round(score, 3)
            matched_patterns[intent] = matches
        
        # Determine primary intent
        primary_intent = max(intent_scores.items(), key=lambda x: x[1]) if intent_scores else ('none', 0)
        
        return {
            'primary_intent': primary_intent[0],
            'confidence': primary_intent[1],
            'all_intents': intent_scores,
            'matched_patterns': matched_patterns,
            'has_automation_intent': primary_intent[1] > 0.3
        }

    def _analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """Simple sentiment analysis"""
        positive_words = ['good', 'great', 'excellent', 'amazing', 'perfect', 'love', 'like', 'best', 'awesome']
        negative_words = ['bad', 'terrible', 'awful', 'hate', 'worst', 'horrible', 'poor', 'disappointing']
        
        words = word_tokenize(text.lower())
        
        positive_count = sum(1 for word in words if word in positive_words)
        negative_count = sum(1 for word in words if word in negative_words)
        
        total_sentiment_words = positive_count + negative_count
        
        if total_sentiment_words == 0:
            sentiment = 'neutral'
            score = 0.0
        elif positive_count > negative_count:
            sentiment = 'positive'
            score = positive_count / total_sentiment_words
        elif negative_count > positive_count:
            sentiment = 'negative'
            score = -(negative_count / total_sentiment_words)
        else:
            sentiment = 'neutral'
            score = 0.0
        
        return {
            'sentiment': sentiment,
            'score': round(score, 3),
            'positive_indicators': positive_count,
            'negative_indicators': negative_count
        }

    def _extract_action_items(self, text: str) -> List[Dict[str, Any]]:
        """Extract potential action items from text"""
        action_patterns = [
            r'need to \w+',
            r'should \w+',
            r'must \w+',
            r'have to \w+',
            r'will \w+',
            r'going to \w+',
            r'plan to \w+',
            r'want to \w+'
        ]
        
        action_items = []
        sentences = sent_tokenize(text)
        
        for sentence in sentences:
            for pattern in action_patterns:
                matches = re.findall(pattern, sentence.lower())
                for match in matches:
                    action_items.append({
                        'text': sentence.strip(),
                        'action_phrase': match,
                        'priority': self._estimate_priority(sentence),
                        'automation_potential': self._estimate_automation_potential(sentence)
                    })
        
        return action_items[:10]  # Limit to top 10 action items

    def _estimate_priority(self, sentence: str) -> str:
        """Estimate priority of an action item"""
        high_priority_words = ['urgent', 'asap', 'immediately', 'critical', 'important']
        medium_priority_words = ['soon', 'quickly', 'priority', 'needed']
        
        sentence_lower = sentence.lower()
        
        if any(word in sentence_lower for word in high_priority_words):
            return 'high'
        elif any(word in sentence_lower for word in medium_priority_words):
            return 'medium'
        else:
            return 'low'

    def _estimate_automation_potential(self, sentence: str) -> float:
        """Estimate how suitable a task is for automation"""
        automation_indicators = ['repeat', 'regular', 'daily', 'weekly', 'monthly', 'automatic', 'schedule']
        manual_indicators = ['creative', 'decision', 'judgment', 'personal', 'custom']
        
        sentence_lower = sentence.lower()
        
        automation_score = sum(1 for word in automation_indicators if word in sentence_lower)
        manual_score = sum(1 for word in manual_indicators if word in sentence_lower)
        
        total_indicators = automation_score + manual_score
        
        if total_indicators == 0:
            return 0.5  # Neutral
        
        return automation_score / total_indicators

    def _identify_automation_opportunities(self, text: str) -> List[Dict[str, Any]]:
        """Identify specific automation opportunities in text"""
        opportunities = []
        
        # Check for repetitive task indicators
        repetitive_patterns = [
            r'every (day|week|month|hour)',
            r'daily \w+',
            r'weekly \w+',
            r'monthly \w+',
            r'repeatedly \w+',
            r'again and again'
        ]
        
        for pattern in repetitive_patterns:
            matches = re.finditer(pattern, text.lower())
            for match in matches:
                opportunities.append({
                    'type': 'repetitive_task',
                    'description': f'Detected repetitive pattern: {match.group()}',
                    'confidence': 0.8,
                    'automation_type': 'scheduling'
                })
        
        # Check for data processing opportunities
        data_patterns = [
            r'copy \w+ from \w+ to \w+',
            r'export \w+ to \w+',
            r'import \w+ from \w+',
            r'update \w+ with \w+'
        ]
        
        for pattern in data_patterns:
            matches = re.finditer(pattern, text.lower())
            for match in matches:
                opportunities.append({
                    'type': 'data_processing',
                    'description': f'Data processing opportunity: {match.group()}',
                    'confidence': 0.7,
                    'automation_type': 'data_entry'
                })
        
        # Check for communication automation
        comm_patterns = [
            r'send \w+ to \w+',
            r'notify \w+ when \w+',
            r'email \w+ about \w+'
        ]
        
        for pattern in comm_patterns:
            matches = re.finditer(pattern, text.lower())
            for match in matches:
                opportunities.append({
                    'type': 'communication',
                    'description': f'Communication automation: {match.group()}',
                    'confidence': 0.75,
                    'automation_type': 'email_automation'
                })
        
        return opportunities[:5]  # Limit to top 5 opportunities

    def compare_texts(self, text1: str, text2: str) -> Dict[str, Any]:
        """Compare two texts for similarity and differences"""
        try:
            # Vectorize texts
            texts = [text1, text2]
            tfidf_matrix = self.vectorizer.fit_transform(texts)
            
            # Calculate similarity
            similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
            
            # Extract keywords from both texts
            keywords1 = set(word['word'] for word in self._extract_keywords(text1))
            keywords2 = set(word['word'] for word in self._extract_keywords(text2))
            
            # Find common and unique keywords
            common_keywords = keywords1.intersection(keywords2)
            unique_to_text1 = keywords1 - keywords2
            unique_to_text2 = keywords2 - keywords1
            
            return {
                'similarity_score': round(similarity, 3),
                'common_keywords': list(common_keywords),
                'unique_to_text1': list(unique_to_text1),
                'unique_to_text2': list(unique_to_text2),
                'comparison_summary': self._generate_comparison_summary(similarity, common_keywords, unique_to_text1, unique_to_text2)
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

    def _generate_comparison_summary(self, similarity: float, common: set, unique1: set, unique2: set) -> str:
        """Generate a human-readable comparison summary"""
        if similarity > 0.8:
            return "The texts are very similar with high content overlap."
        elif similarity > 0.6:
            return "The texts share significant common themes but have distinct differences."
        elif similarity > 0.4:
            return "The texts have some similarities but are largely different."
        else:
            return "The texts are quite different with minimal content overlap."

