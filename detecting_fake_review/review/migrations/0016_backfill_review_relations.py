from django.db import migrations


def backfill_review_relations(apps, schema_editor):
    Review = apps.get_model('review', 'Review')
    Movie = apps.get_model('review', 'Movie')
    User = apps.get_model('auth', 'User')

    for review in Review.objects.all():
        changed = False
        if review.movie_id is None and review.rid:
            try:
                movie_id = int(review.rid)
                movie = Movie.objects.filter(id=movie_id).first()
                if movie:
                    review.movie = movie
                    changed = True
            except (ValueError, TypeError):
                pass

        if review.user_id is None and review.remail:
            user = User.objects.filter(username=review.remail).first()
            if user:
                review.user = user
                changed = True

        if changed:
            review.save(update_fields=['movie', 'user'])


class Migration(migrations.Migration):

    dependencies = [
        ('review', '0015_movie_name_movie_poster_review_movie_review_result_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill_review_relations, migrations.RunPython.noop),
    ]
