from datetime import timedelta
import random

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone

from review.models import Review, Feedback, DetectionFeedback


class Command(BaseCommand):
    help = "Seed feedback dataset from existing reviews so analytics pages have usable data."

    def add_arguments(self, parser):
        parser.add_argument('--user-feedback', type=int, default=20, help='Number of Feedback rows to create')
        parser.add_argument('--detection-feedback', type=int, default=20, help='Number of DetectionFeedback rows to create')

    def handle(self, *args, **options):
        user_feedback_target = max(options['user_feedback'], 0)
        detection_feedback_target = max(options['detection_feedback'], 0)

        reviews = list(Review.objects.all())
        users = list(User.objects.all())

        if not reviews:
            self.stdout.write(self.style.ERROR('No reviews found. Add reviews first, then run seed_feedback_dataset.'))
            return

        if not users:
            demo_user = User.objects.create_user(
                username='feedback_demo_user@example.com',
                password='demo12345',
                first_name='Feedback',
                last_name='Demo'
            )
            users = [demo_user]
            self.stdout.write(self.style.WARNING('No users found. Created demo user: feedback_demo_user@example.com / demo12345'))

        feedback_comments = [
            'Great project, very helpful detection.',
            'Prediction looked accurate for this review.',
            'Please improve handling of short reviews.',
            'UI is simple and easy to use.',
            'Model seems strong for obvious fake reviews.',
            'Need better explanation for final score.',
            'Fast response and good overall experience.',
            'Sometimes confidence is high but result is off.',
        ]

        created_feedback = 0
        for i in range(user_feedback_target):
            chosen_user = random.choice(users)
            name = f"{chosen_user.first_name} {chosen_user.last_name}".strip() or chosen_user.username.split('@')[0]
            contact = f"98{random.randint(10000000, 99999999)}"
            comment = random.choice(feedback_comments)

            created = Feedback.objects.create(
                feedback_name=name[:20],
                feedback_contact=contact,
                feedback_email=chosen_user.username[:100],
                feedback_comment=comment,
                is_processed=False,
            )
            created.created_at = timezone.now() - timedelta(days=random.randint(0, 30), hours=random.randint(0, 23))
            created.save(update_fields=['created_at'])
            created_feedback += 1

        created_detection_feedback = 0
        for _ in range(detection_feedback_target):
            review = random.choice(reviews)
            user = random.choice(users)

            predicted_label = review.fake if review.fake in ('Real', 'Fake') else random.choice(['Real', 'Fake'])
            # Keep mostly correct labels, with some wrong labels to simulate real usage.
            actual_label = predicted_label if random.random() < 0.75 else ('Fake' if predicted_label == 'Real' else 'Real')
            is_correct = predicted_label == actual_label
            confidence = round(random.uniform(0.45, 0.98), 2)

            row = DetectionFeedback.objects.create(
                review=review,
                user=user,
                predicted_label=predicted_label,
                actual_label=actual_label,
                is_correct=is_correct,
                confidence_score=confidence,
                user_comment='Auto-seeded feedback for analytics testing.',
                used_for_retraining=False,
            )
            row.created_at = timezone.now() - timedelta(days=random.randint(0, 30), hours=random.randint(0, 23))
            row.save(update_fields=['created_at'])
            created_detection_feedback += 1

        self.stdout.write(self.style.SUCCESS(
            f'Seed complete: Feedback +{created_feedback}, DetectionFeedback +{created_detection_feedback}'
        ))
