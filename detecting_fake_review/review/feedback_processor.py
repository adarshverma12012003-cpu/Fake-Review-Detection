"""
Feedback Processor Module
=========================
Handles collection, analysis, and integration of user feedback to improve ML models.
Implements a continuous learning loop where user corrections improve detection accuracy.
"""

import logging
from datetime import datetime, timedelta
import numpy as np
from django.db.models import Q, Count
from review.models import Review, DetectionFeedback, Feedback

logger = logging.getLogger(__name__)


class FeedbackProcessor:
    """Process and analyze user feedback for model improvement."""
    
    @staticmethod
    def record_detection_feedback(review_id, user, predicted_label, actual_label, 
                                   confidence_score=None, user_comment=None):
        """
        Record user feedback about detection accuracy.
        
        Args:
            review_id: Review ID
            user: Django User object
            predicted_label: What the model predicted (Real/Fake)
            actual_label: What the user says is correct (Real/Fake)
            confidence_score: Model's confidence in prediction
            user_comment: User's explanation
            
        Returns:
            DetectionFeedback object
        """
        try:
            review = Review.objects.get(id=review_id)
            is_correct = (predicted_label.lower() == actual_label.lower())
            
            feedback = DetectionFeedback.objects.create(
                review=review,
                user=user,
                predicted_label=predicted_label,
                actual_label=actual_label,
                is_correct=is_correct,
                confidence_score=confidence_score,
                user_comment=user_comment
            )
            
            logger.info(f"Recorded feedback for review {review_id}: {predicted_label} vs {actual_label}")
            return feedback
        except Review.DoesNotExist:
            logger.error(f"Review {review_id} not found")
            return None
        except Exception as e:
            logger.error(f"Error recording feedback: {str(e)}")
            return None
    
    @staticmethod
    def get_feedback_statistics():
        """Get statistics about model accuracy from user feedback."""
        try:
            detection_feedback_count = DetectionFeedback.objects.count()
            user_feedback_count = Feedback.objects.count()
            total_feedback = detection_feedback_count + user_feedback_count
            
            if detection_feedback_count == 0:
                return {
                    'total_feedback': total_feedback,
                    'detection_feedback_count': detection_feedback_count,
                    'user_feedback_count': user_feedback_count,
                    'accuracy': 0.0,
                    'correct_predictions': 0,
                    'incorrect_predictions': 0,
                    'accuracy_percentage': 'N/A'
                }
            
            correct = DetectionFeedback.objects.filter(is_correct=True).count()
            incorrect = DetectionFeedback.objects.filter(is_correct=False).count()
            accuracy = (correct / detection_feedback_count) * 100
            
            return {
                'total_feedback': total_feedback,
                'detection_feedback_count': detection_feedback_count,
                'user_feedback_count': user_feedback_count,
                'accuracy': round(accuracy, 2),
                'correct_predictions': correct,
                'incorrect_predictions': incorrect,
                'accuracy_percentage': f"{accuracy:.2f}%"
            }
        except Exception as e:
            logger.error(f"Error calculating feedback statistics: {str(e)}")
            return {}
    
    @staticmethod
    def get_unprocessed_feedback():
        """Get feedback that hasn't been used for retraining yet."""
        return DetectionFeedback.objects.filter(used_for_retraining=False)
    
    @staticmethod
    def get_feedback_by_period(days=7):
        """Get feedback from the last N days for analysis."""
        cutoff_date = datetime.now() - timedelta(days=days)
        return DetectionFeedback.objects.filter(created_at__gte=cutoff_date)
    
    @staticmethod
    def get_misclassified_reviews():
        """Get reviews that the model got wrong according to user feedback."""
        return DetectionFeedback.objects.filter(is_correct=False).select_related('review')
    
    @staticmethod
    def get_high_confidence_errors():
        """Get errors where model was highly confident but wrong."""
        return DetectionFeedback.objects.filter(
            is_correct=False,
            confidence_score__gte=0.7
        ).select_related('review')
    
    @staticmethod
    def prepare_retraining_data(min_feedback_count=10):
        """
        Prepare data for model retraining using corrected labels.
        
        Returns:
            dict with texts and corrected labels, or None if insufficient data
        """
        unprocessed = FeedbackProcessor.get_unprocessed_feedback()
        
        if unprocessed.count() < min_feedback_count:
            logger.info(f"Insufficient feedback for retraining: {unprocessed.count()} < {min_feedback_count}")
            return None
        
        texts = []
        labels = []
        
        for feedback in unprocessed:
            review_text = feedback.review.review
            label = 1 if feedback.actual_label.lower() == 'fake' else 0  # 1=fake, 0=real
            
            texts.append(review_text)
            labels.append(label)
        
        return {
            'texts': texts,
            'labels': labels,
            'feedback_count': len(texts),
            'feedback_ids': [f.id for f in unprocessed]
        }
    
    @staticmethod
    def mark_feedback_as_processed(feedback_ids):
        """Mark feedback records as used for retraining."""
        DetectionFeedback.objects.filter(id__in=feedback_ids).update(used_for_retraining=True)
        logger.info(f"Marked {len(feedback_ids)} feedback records as processed")
    
    @staticmethod
    def get_confidence_distribution():
        """Analyze confidence scores vs accuracy."""
        feedback = DetectionFeedback.objects.all()
        
        confidence_bins = {
            'very_low': {'range': (0, 0.3), 'count': 0, 'errors': 0},
            'low': {'range': (0.3, 0.5), 'count': 0, 'errors': 0},
            'medium': {'range': (0.5, 0.7), 'count': 0, 'errors': 0},
            'high': {'range': (0.7, 0.85), 'count': 0, 'errors': 0},
            'very_high': {'range': (0.85, 1.0), 'count': 0, 'errors': 0},
        }
        
        for fb in feedback:
            if fb.confidence_score is None:
                continue
                
            for bin_name, bin_info in confidence_bins.items():
                min_conf, max_conf = bin_info['range']
                if min_conf <= fb.confidence_score < max_conf:
                    bin_info['count'] += 1
                    if not fb.is_correct:
                        bin_info['errors'] += 1
        
        return confidence_bins
    
    @staticmethod
    def get_model_improvement_metrics():
        """Calculate model improvement over time."""
        try:
            # Get feedback from last 30 days
            recent_feedback = FeedbackProcessor.get_feedback_by_period(days=30)
            
            if recent_feedback.count() == 0:
                return None
            
            correct = recent_feedback.filter(is_correct=True).count()
            total = recent_feedback.count()
            recent_accuracy = (correct / total) * 100
            
            # Get overall accuracy
            overall_stats = FeedbackProcessor.get_feedback_statistics()
            overall_accuracy = overall_stats.get('accuracy', 0)
            
            improvement = recent_accuracy - overall_accuracy
            
            return {
                'recent_accuracy_30days': round(recent_accuracy, 2),
                'overall_accuracy': overall_stats.get('accuracy', 0),
                'improvement': round(improvement, 2),
                'trend': 'improving' if improvement > 0 else 'declining' if improvement < 0 else 'stable',
                'feedback_in_30days': recent_feedback.count()
            }
        except Exception as e:
            logger.error(f"Error calculating improvement metrics: {str(e)}")
            return None
