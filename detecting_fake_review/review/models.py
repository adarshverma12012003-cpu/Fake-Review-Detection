from django.db import models
from django.contrib.auth.models import User
from django.templatetags.static import static
from django.conf import settings
import urllib.parse
import re
import os

class Signup(models.Model):
    user=models.ForeignKey(User,on_delete=models.CASCADE)
    mobile = models.CharField(max_length=20,null=True)
    image = models.FileField(null=True)
    gender = models.CharField(max_length=10,null=True)
    dob = models.DateField()
    address = models.CharField(max_length=50,null=True)

    def __str__(self):
        return self.user.username

class Movie(models.Model):
    name = models.CharField(max_length=100, null=True, blank=True)
    movi_name = models.CharField(max_length=20, null=True, blank=True)
    hero_name = models.CharField(max_length=30, null=True, blank=True)
    heroin_name = models.CharField(max_length=10, null=True, blank=True)
    rdate = models.CharField(max_length=15, null=True, blank=True)
    poster = models.FileField(null=True, blank=True)
    image = models.FileField(null=True, blank=True)

    def __str__(self):
        return self.name or self.movi_name or 'Movie'

    @property
    def display_name(self):
        return self.name or self.movi_name or 'Unknown Movie'

    @property
    def display_image(self):
        return self.poster or self.image
    
    @property
    def poster_url(self):
        """Generate poster URL with fallback to local/remote maps or placeholder"""
        # Priority 1: Use uploaded image if available
        if self.image:
            try:
                return self.image.url
            except Exception:
                pass

        # Priority 2: Use uploaded poster if available
        if self.poster:
            try:
                return self.poster.url
            except Exception:
                pass

        def normalize(title):
            if not title:
                return ''
            value = title.strip().lower()
            value = re.sub(r'[^a-z0-9]+', ' ', value)
            return value.strip()

        def media_candidate_url(title):
            if not title or not settings.MEDIA_ROOT or not settings.MEDIA_URL:
                return None
            target_norm = normalize(title)
            valid_exts = ('.jpg', '.jpeg', '.png', '.webp', '.gif')
            for root, _, files in os.walk(settings.MEDIA_ROOT):
                for filename in files:
                    name, ext = os.path.splitext(filename)
                    if ext.lower() not in valid_exts:
                        continue
                    file_norm = normalize(name)
                    if file_norm == target_norm:
                        rel_path = os.path.relpath(os.path.join(root, filename), settings.MEDIA_ROOT)
                        return settings.MEDIA_URL + rel_path.replace('\\', '/')
            return None

        # Priority 3: Use matching poster files from media folder based on movie name
        for title in [self.movi_name, self.name]:
            candidate_url = media_candidate_url(title)
            if candidate_url:
                return candidate_url

        raw_local_map = {
            'Baaghi 3': 'images/Baaghi-3.jpg',
            'Angrezi Medium': 'images/Angrezi-Medium-1-165x212.jpg',
            'Bhaagh Milkha Bhaag': 'images/Bhaagh-Milkha-Bhaag.jpg',
            'Bahubali 2': 'images/Bahubali-2.jpg',
            'Kaabil': 'images/kaabil.jpg',
            'Ghajini': 'images/Ghajini_Hindi.jpg',
            'Dabangg 3': 'images/Dabangg-3.jpg',
            'Kabir Singh': 'images/Kabir-Singh.jpg',
            'Rustom': 'images/Rustom.jpg',
            'Sanju': 'images/Sanju.jpg',
            'Sholay': 'images/Sholay.jpg',
        }

        raw_remote_map = {
            'Baaghi 3': 'https://image.tmdb.org/t/p/w500/bnn6Sx0EtooZo4dU6KVEy1IKflK.jpg',
            'Angrezi Medium': 'https://image.tmdb.org/t/p/w500/3JfnA5G3SEnCF24yCuJcEMldRa9.jpg',
            'Bhaagh Milkha Bhaagh': 'https://image.tmdb.org/t/p/w500/b6PoLlBOCmksz4jE2p8AC48mIup.jpg',
            'Bahubali 2': 'https://image.tmdb.org/t/p/w500/srV5jIvXcxQhuNHcIhUyGH1yKf.jpg',
            'Kaabil': 'https://image.tmdb.org/t/p/w500/3WeILvSV5zhxHrl7OvdJYHc2M1.jpg',
            'Ghajini': 'https://image.tmdb.org/t/p/w500/vP526zslsHi8dZ0pknqDrX3ZkS5.jpg',
            'Dabangg 3': 'https://image.tmdb.org/t/p/w500/zYGSu9mNjn1SwDrb7rM4H1uZ4Xy.jpg',
            'Kabir Singh': 'https://image.tmdb.org/t/p/w500/qF80VzaDIvJbS9VvxcZQlqUOyE5.jpg',
            'Rustom': 'https://image.tmdb.org/t/p/w500/4lyE2VzVddvtbZcEaCZQMI3Si0H.jpg',
            'Sanju': 'https://image.tmdb.org/t/p/w500/iKRzj2k8rUq2vV3nHqKOX10EfJ4.jpg',
            'Sholay': 'https://image.tmdb.org/t/p/w500/tprsvZsU4dJ6rGGtDteLZj29tB4.jpg',
            'Pushpa 2': 'https://image.tmdb.org/t/p/w500/0PcwDnmhPqAYpC2G5tHn7e2SknN.jpg',
            'Khel Khel': 'https://image.tmdb.org/t/p/w500/aAf3oToW6qY0Fio1mGklH8CZgAR.jpg',
            'Bhaiyya Ji': 'https://image.tmdb.org/t/p/w500/n8B1z1Pbdx8yw7rJ641zFQsHP9j.jpg',
            'Article 370': 'https://image.tmdb.org/t/p/w500/5q0jS8EWbqJpFasOIwE9P1XMBbJ.jpg',
            'Fighter': 'https://image.tmdb.org/t/p/w500/4pyH9K1TWQqTP0lO7HfEH5babmU.jpg',
            'Bade Miyan': 'https://image.tmdb.org/t/p/w500/rS3t48M5DK3DC0olFxTTDz5pJJy.jpg',
            'Teri Baaton': 'https://image.tmdb.org/t/p/w500/7xjhzEjy1RlvAQVBXoN6KUCFPTZ.jpg',
            'Shaitaan': 'https://image.tmdb.org/t/p/w500/feA0Awe7pY3H0PgLOzIuEOvI13a.jpg',
        }

        local_map = {normalize(k): v for k, v in raw_local_map.items()}
        remote_map = {normalize(k): v for k, v in raw_remote_map.items()}

        for lookup_key in [self.movi_name, self.name]:
            normalized_key = normalize(lookup_key)
            if normalized_key in local_map:
                return static(local_map[normalized_key])
            if normalized_key in remote_map:
                return remote_map[normalized_key]

        # Priority 4: Placeholder
        fallback_name = self.movi_name or self.name or 'Movie'
        encoded_name = urllib.parse.quote_plus(fallback_name.strip())
        return f'https://via.placeholder.com/360x520?text={encoded_name}'

    def get_poster_image(self):
        return self.poster_url

class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='reviews')
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, null=True, blank=True, related_name='reviews')
    mname = models.CharField(max_length=20, null=True, blank=True)
    fake = models.CharField(max_length=20, null=True, blank=True)
    result = models.CharField(max_length=20, null=True, blank=True)
    star = models.CharField(max_length=20, null=True, blank=True)
    review = models.TextField(null=True, blank=True)
    rname = models.CharField(max_length=30, null=True, blank=True)
    remail = models.CharField(max_length=30, null=True, blank=True)
    rid = models.CharField(max_length=30, null=True, blank=True)
    detection_confidence = models.FloatField(null=True, blank=True)
    detected_keywords = models.TextField(null=True, blank=True)
    detection_method = models.CharField(max_length=50, null=True, blank=True)
    suspicious_burst_flag = models.BooleanField(default=False)
    suspicious_burst_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    # Feedback tracking fields
    user_agreed_with_detection = models.BooleanField(null=True, blank=True)
    user_feedback_date = models.DateTimeField(null=True, blank=True)
    user_feedback_comment = models.TextField(null=True, blank=True)

    @property
    def movie_title(self):
        return self.movie.name if self.movie and self.movie.name else self.mname

    @property
    def reviewer_name(self):
        return self.user.get_full_name() if self.user else self.rname

    def __str__(self):
        name = self.reviewer_name or self.rname or 'Unknown'
        movie_name = self.movie_title or self.mname or 'Unknown Movie'
        return f"Review by {name} for {movie_name}: {self.review}"
    
class Feedback(models.Model):
    feedback_name = models.CharField(max_length=20,null=True)
    feedback_contact = models.CharField(max_length=30, null=True)
    feedback_email = models.CharField(max_length=100,null=True)
    feedback_comment = models.TextField(null=True)
    helpful_reason = models.TextField(null=True, blank=True)
    review_helped = models.CharField(max_length=10, null=True, blank=True)
    review_trust_rating = models.IntegerField(null=True, blank=True)
    trust_likelihood = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    is_processed = models.BooleanField(default=False)  # Track if feedback was used for retraining


class DetectionFeedback(models.Model):
    """Track detection accuracy feedback to improve models over time."""
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name='detection_feedback')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    predicted_label = models.CharField(max_length=20)  # What model predicted (Real/Fake)
    actual_label = models.CharField(max_length=20)  # What user says is correct
    is_correct = models.BooleanField()  # True if model was correct
    confidence_score = models.FloatField(null=True, blank=True)  # Model's confidence
    user_comment = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    used_for_retraining = models.BooleanField(default=False)

    def __str__(self):
        return f"Feedback: {self.review.id} - {self.predicted_label} vs {self.actual_label} ({'Correct' if self.is_correct else 'Incorrect'})"

class Contact(models.Model):
    con_name = models.CharField(max_length=20,null=True)
    con_mobile = models.CharField(max_length=30, null=True)
    con_email = models.CharField(max_length=100,null=True)
    con_purpose = models.TextField(null=True)


class UserActivity(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    action = models.CharField(max_length=100)  # e.g., 'login', 'add_review', 'logout'
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(null=True, blank=True)
    details = models.JSONField(null=True, blank=True)  # Additional data like review_id, etc.

    def __str__(self):
        return f"{self.user.username} - {self.action} at {self.timestamp}"


class CheckedReview(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    review_text = models.TextField()
    result = models.CharField(max_length=20)  # Fake/Real
    confidence = models.FloatField()
    sentiment = models.CharField(max_length=20, null=True, blank=True)
    keywords = models.TextField(null=True, blank=True)  # Comma-separated
    pattern_labels = models.TextField(null=True, blank=True)  # Spam Review, Bot-like Activity, etc.
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} checked: {self.result} ({self.confidence}%)"


class PreloadProgress(models.Model):
    """Track async preload progress so multiple workers can share state."""
    key = models.CharField(max_length=100, unique=True, default='default')
    status = models.CharField(max_length=20, default='idle')
    current = models.IntegerField(default=0)
    total = models.IntegerField(default=0)
    current_model = models.CharField(max_length=200, null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    error = models.TextField(null=True, blank=True)

    def to_dict(self):
        return {
            'status': self.status,
            'current': self.current,
            'total': self.total,
            'current_model': self.current_model,
            'started_at': self.started_at.timestamp() if self.started_at else None,
            'finished_at': self.finished_at.timestamp() if self.finished_at else None,
            'error': self.error,
        }