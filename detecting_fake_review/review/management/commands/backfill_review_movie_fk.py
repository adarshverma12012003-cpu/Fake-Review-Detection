from django.core.management.base import BaseCommand
import csv
import re
import difflib

from django.db import models
from review.models import Review, Movie


class Command(BaseCommand):
    help = 'Backfill Review.movie from numeric prefix in Review.rid when movie FK is null, or by fuzzy title match.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Show what would change without saving')
        parser.add_argument('--threshold', type=float, default=0.80, help='Fuzzy match threshold for title matching (default 0.80)')
        parser.add_argument('--output-csv', type=str, default='', help='Write detailed match candidates to CSV')

    def _normalize(self, s):
        if not s:
            return ''
        return re.sub(r'[^a-z0-9]', '', s.lower())

    def handle(self, *args, **options):
        dry_run = options.get('dry_run', False)
        threshold = options.get('threshold', 0.80)
        output_csv = options.get('output_csv', '').strip()

        qs = Review.objects.filter(movie__isnull=True).filter(models.Q(rid__isnull=False) | models.Q(mname__isnull=False))
        total = qs.count()
        self.stdout.write(f'Found {total} reviews with null movie and candidate rid/mname')
        changed = 0
        assignments = []
        rows = []

        movies = list(Movie.objects.all())
        movie_names = [m.display_name or m.name or m.movi_name or '' for m in movies]
        movie_norms = [self._normalize(n) for n in movie_names]

        for r in qs:
            assigned_movie = None
            assignment_reason = 'none'
            best_score = 0.0
            rid = (r.rid or '').strip()
            mname = (r.mname or '').strip()
            review_text = (r.review or '').strip().replace('\n', ' ')

            # 1) Try numeric prefix
            mnum = re.match(r'^(\d+)', rid)
            if mnum:
                mid = int(mnum.group(1))
                try:
                    assigned_movie = Movie.objects.get(id=mid)
                    assignment_reason = 'rid_prefix'
                except Movie.DoesNotExist:
                    assigned_movie = None

            # 2) Try exact title match
            if not assigned_movie and mname:
                matched = Movie.objects.filter(models.Q(name__iexact=mname) | models.Q(movi_name__iexact=mname)).first()
                if matched:
                    assigned_movie = matched
                    assignment_reason = 'exact_title'

            # 3) Fuzzy title match
            if not assigned_movie and mname:
                norm = self._normalize(mname)
                if norm:
                    best_idx = None
                    best_score = 0.0
                    for idx, mn in enumerate(movie_norms):
                        if not mn:
                            continue
                        score = difflib.SequenceMatcher(None, norm, mn).ratio()
                        if score > best_score:
                            best_score = score
                            best_idx = idx
                    if best_idx is not None and best_score >= threshold:
                        assigned_movie = movies[best_idx]
                        assignment_reason = 'fuzzy_title'

            assigned_movie_id = assigned_movie.id if assigned_movie else None
            assigned_movie_name = assigned_movie.display_name if assigned_movie else ''
            assigned = 'yes' if assigned_movie else 'no'

            rows.append({
                'review_id': r.id,
                'rid': rid,
                'mname': mname,
                'review_snippet': review_text[:120],
                'assigned_movie_id': assigned_movie_id,
                'assigned_movie_name': assigned_movie_name,
                'best_score': best_score,
                'reason': assignment_reason,
                'assigned': assigned,
            })

            if assigned_movie and not dry_run:
                r.movie = assigned_movie
                try:
                    r.save(update_fields=['movie'])
                    changed += 1
                except Exception:
                    continue
                assignments.append((r.id, rid or mname, assigned_movie_id, assigned_movie_name, assignment_reason, best_score))

        if output_csv:
            with open(output_csv, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['review_id', 'rid', 'mname', 'review_snippet', 'assigned_movie_id', 'assigned_movie_name', 'best_score', 'reason', 'assigned']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            self.stdout.write(self.style.SUCCESS(f'Wrote detailed match report to {output_csv}'))

        for ex in assignments[:50]:
            self.stdout.write(f'Review {ex[0]} rid/mname="{ex[1]}" -> movie {ex[2]} "{ex[3]}" ({ex[4]}, score={ex[5]:.2f})')

        self.stdout.write(self.style.SUCCESS(f'Backfill complete. Updated {changed} reviews (dry_run={dry_run}, threshold={threshold}).'))
