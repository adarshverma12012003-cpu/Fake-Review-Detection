from django.core.management.base import BaseCommand
from django.db import transaction
from review.models import Feedback
from django.db.models import Q

class Command(BaseCommand):
    help = 'Backfill Feedback survey fields using simple heuristics from existing comments'

    def handle(self, *args, **options):
        positive_keywords = ['accurate', 'agree', 'good', 'helpful', 'trust', 'useful']
        negative_keywords = ['need', 'needs', 'not', 'wrong', 'inaccurate', 'bad', 'poor', 'fake']

        qs = Feedback.objects.filter(
            Q(review_trust_rating__isnull=True) |
            Q(review_helped__isnull=True) |
            Q(helpful_reason__isnull=True) |
            Q(trust_likelihood__isnull=True)
        )
        total = qs.count()
        self.stdout.write(f'Found {total} Feedback records to backfill')
        updated = 0
        with transaction.atomic():
            for f in qs:
                comment = (f.feedback_comment or '') + ' ' + (f.helpful_reason or '')
                txt = comment.lower()

                # review_trust_rating
                if f.review_trust_rating is None:
                    rating = None
                    for kw in positive_keywords:
                        if kw in txt:
                            rating = 5
                            break
                    if rating is None:
                        for kw in negative_keywords:
                            if kw in txt:
                                rating = 2
                                break
                    if rating is None:
                        rating = 3
                    f.review_trust_rating = rating

                # review_helped
                if not f.review_helped:
                    f.review_helped = 'Yes' if ('help' in txt or 'decide' in txt or 'choose' in txt) else 'No'

                # helpful_reason
                if not f.helpful_reason:
                    f.helpful_reason = f.feedback_comment or '-'

                # trust_likelihood
                if f.trust_likelihood is None:
                    try:
                        f.trust_likelihood = int(f.review_trust_rating) if f.review_trust_rating else 3
                    except Exception:
                        f.trust_likelihood = 3

                f.save()
                updated += 1
        self.stdout.write(self.style.SUCCESS(f'Backfilled {updated} records'))
