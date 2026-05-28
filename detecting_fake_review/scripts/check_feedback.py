from review.models import Movie, DetectionFeedback
import sys

movies = Movie.objects.all()
for m in movies:
    count = DetectionFeedback.objects.filter(review__movie=m).count()
    print(f"{m.id}: {m.display_name} — {count} feedbacks")

print('--- sample feedback ---')
qs = DetectionFeedback.objects.select_related('review','user').order_by('-created_at')[:10]
for fb in qs:
    user_name = fb.user.get_full_name() if fb.user else str(fb.user)
    comment = (fb.user_comment or '').replace('\n',' ')[:200]
    print(f"{fb.created_at} | movie:{fb.review.movie_id} review:{fb.review.id} user:{user_name} label:{fb.actual_label} comment:{comment}")
