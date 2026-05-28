from review.models import DetectionFeedback, Review

qs = DetectionFeedback.objects.select_related('review').all()
rev_ids = sorted({fb.review.id for fb in qs})
print('DetectionFeedback references', len(rev_ids), 'unique reviews')
for rid in rev_ids:
    r = Review.objects.get(id=rid)
    print(f'ID:{r.id} rid:"{r.rid}" movie_fk:{r.movie_id} mname:"{r.mname}" rname:"{r.rname}" review_snippet:"{(r.review or '')[:80]}"')
