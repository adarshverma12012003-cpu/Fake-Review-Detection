from django.db.models import Q
from review.models import Movie, Review, DetectionFeedback

for m in Movie.objects.all():
    print(f"Movie {m.id}: {m.display_name}")
    reviews = Review.objects.filter(Q(movie=m) | Q(rid=str(m.id)))
    if not reviews.exists():
        print('  No reviews')
    for r in reviews:
        fb_count = DetectionFeedback.objects.filter(review=r).count()
        print(f"  Review id:{r.id} movie_fk:{r.movie_id} rid:{r.rid} feedbacks:{fb_count}")

# Also list any DetectionFeedbacks whose review has no movie FK but whose review.rid matches a movie
print('\nOrphan feedbacks attached to reviews without movie FK but rid present:')
for fb in DetectionFeedback.objects.select_related('review','user').filter(review__movie__isnull=True).order_by('-created_at')[:20]:
    r = fb.review
    print(f"fb:{fb.id} review:{r.id} rid:{r.rid} movie_fk:{r.movie_id} user:{fb.user.get_full_name()} label:{fb.actual_label}")
