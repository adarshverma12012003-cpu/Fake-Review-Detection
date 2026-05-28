"""
Django Management Command: Retrain Model with User Feedback
"""
from django.core.management.base import BaseCommand
from review.feedback_processor import FeedbackProcessor
from review.model_retrainer import ModelRetrainer
from review.models import DetectionFeedback


class Command(BaseCommand):
    help = 'Retrain ML models using user feedback for improved detection accuracy'

    def add_arguments(self, parser):
        parser.add_argument(
            '--stats',
            action='store_true',
            help='Show feedback statistics only',
        )
        parser.add_argument(
            '--check',
            action='store_true',
            help='Check if retraining is recommended',
        )
        parser.add_argument(
            '--retrain',
            action='store_true',
            help='Perform retraining with feedback',
        )

    def handle(self, *args, **options):
        processor = FeedbackProcessor()
        retrainer = ModelRetrainer()
        
        if options['stats']:
            self.show_statistics(processor)
        elif options['check']:
            self.check_retraining_needs(processor, retrainer)
        elif options['retrain']:
            self.perform_retraining(processor, retrainer)
        else:
            # Default: show all info
            self.show_statistics(processor)
            self.check_retraining_needs(processor, retrainer)

    def show_statistics(self, processor):
        """Display feedback statistics."""
        self.stdout.write(self.style.SUCCESS('\n📊 FEEDBACK STATISTICS'))
        self.stdout.write('=' * 50)
        
        stats = processor.get_feedback_statistics()
        
        self.stdout.write(f"Total Feedback: {stats.get('total_feedback', 0)}")
        self.stdout.write(f"Model Accuracy: {stats.get('accuracy_percentage', 'N/A')}")
        self.stdout.write(f"Correct Predictions: {stats.get('correct_predictions', 0)}")
        self.stdout.write(f"Incorrect Predictions: {stats.get('incorrect_predictions', 0)}")
        
        # Improvement metrics
        improvement = processor.get_model_improvement_metrics()
        if improvement:
            self.stdout.write(f"\n📈 IMPROVEMENT METRICS (Last 30 days)")
            self.stdout.write('=' * 50)
            self.stdout.write(f"Recent Accuracy (30d): {improvement['recent_accuracy_30days']}%")
            self.stdout.write(f"Overall Accuracy: {improvement['overall_accuracy']}%")
            self.stdout.write(f"Trend: {improvement['trend'].upper()}")
            self.stdout.write(f"Change: {improvement['improvement']:+.2f}%")
            self.stdout.write(f"Feedback in 30d: {improvement['feedback_in_30days']}")
        
        # Unprocessed feedback
        unprocessed = processor.get_unprocessed_feedback().count()
        self.stdout.write(f"\n⏳ Unprocessed Feedback: {unprocessed}")

    def check_retraining_needs(self, processor, retrainer):
        """Check if retraining is recommended."""
        self.stdout.write(self.style.SUCCESS('\n🔍 RETRAINING ANALYSIS'))
        self.stdout.write('=' * 50)
        
        recommendation = retrainer.get_retraining_recommendations(processor)
        
        if recommendation['should_retrain']:
            self.stdout.write(self.style.WARNING(f"Priority: {recommendation['priority'].upper()}"))
            self.stdout.write(self.style.SUCCESS("✅ Retraining RECOMMENDED"))
        else:
            self.stdout.write(self.style.SUCCESS("❌ Retraining NOT needed"))
        
        if recommendation['reasoning']:
            self.stdout.write("\nReasons:")
            for reason in recommendation['reasoning']:
                self.stdout.write(f"  • {reason}")
        
        self.stdout.write(f"Available feedback: {recommendation['feedback_available']} samples")

    def perform_retraining(self, processor, retrainer):
        """Perform actual retraining."""
        self.stdout.write(self.style.SUCCESS('\n🚀 STARTING RETRAINING'))
        self.stdout.write('=' * 50)
        
        # Check if sufficient feedback
        feedback_data = processor.prepare_retraining_data(min_feedback_count=5)
        
        if not feedback_data:
            self.stdout.write(self.style.WARNING("Insufficient feedback for retraining"))
            return
        
        self.stdout.write(f"Using {feedback_data['feedback_count']} feedback samples for retraining")
        
        # Load model
        model = retrainer.load_base_model()
        if not model:
            self.stdout.write(self.style.ERROR("Failed to load base model"))
            return
        
        # Perform retraining
        result = retrainer.retrain_with_feedback(model, None, feedback_data)
        
        if result['status'] == 'success':
            self.stdout.write(self.style.SUCCESS("✅ Retraining completed successfully"))
            self.stdout.write(f"Samples used: {result['feedback_samples_used']}")
            self.stdout.write(f"Epochs: {result['epochs']}")
            
            # Mark feedback as processed
            processor.mark_feedback_as_processed(feedback_data['feedback_ids'])
            self.stdout.write(self.style.SUCCESS("✅ Feedback marked as processed"))
            
            # Save model
            model_path = retrainer.save_retrained_model(model)
            if model_path:
                self.stdout.write(self.style.SUCCESS(f"✅ Model saved: {model_path}"))
        else:
            self.stdout.write(self.style.ERROR(f"Retraining failed: {result.get('error', 'Unknown error')}"))
