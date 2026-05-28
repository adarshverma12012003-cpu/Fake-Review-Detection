from django.db.models import Q
from review.models import Movie, DetectionFeedback

for m in Movie.objects.all():
    count = DetectionFeedback.objects.filter(Q(review__movie=m) | Q(review__rid__startswith=str(m.id)) | Q(review__rid=str(m.id))).count()
    print(f"{m.id}: {m.display_name} — {count} movie_feedbacks")
