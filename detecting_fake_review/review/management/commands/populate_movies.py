from django.core.management.base import BaseCommand
from review.models import Movie, Review, Feedback
from datetime import datetime, timedelta
import random

class Command(BaseCommand):
    help = 'Populate database with latest movies and reviews'

    def handle(self, *args, **options):
        # Latest Bollywood Movies Data
        movies_data = [
            {
                'movi_name': 'Pushpa 2',
                'hero_name': 'Allu Arjun',
                'heroin_name': 'Rashmika',
                'rdate': 'Dec 2024'
            },
            {
                'movi_name': 'Khel Khel',
                'hero_name': 'Akshay Kumar',
                'heroin_name': 'Taapsee',
                'rdate': 'Sep 2024'
            },
            {
                'movi_name': 'Bhaiyya Ji',
                'hero_name': 'Manoj Bajpayee',
                'heroin_name': 'Chitrangda',
                'rdate': 'Nov 2024'
            },
            {
                'movi_name': 'Article 370',
                'hero_name': 'Yami Gautam',
                'heroin_name': 'Priyamani',
                'rdate': 'Feb 2024'
            },
            {
                'movi_name': 'Fighter',
                'hero_name': 'Hrithik Roshan',
                'heroin_name': 'Deepika',
                'rdate': 'Jan 2024'
            },
            {
                'movi_name': 'Bade Miyan',
                'hero_name': 'Akshay Kumar',
                'heroin_name': 'Tiger Shroff',
                'rdate': 'Apr 2024'
            },
            {
                'movi_name': 'Teri Baaton',
                'hero_name': 'Shahid',
                'heroin_name': 'Kriti',
                'rdate': 'May 2024'
            },
            {
                'movi_name': 'Shaitaan',
                'hero_name': 'Ajay Devgn',
                'heroin_name': 'R.Madhavan',
                'rdate': 'Mar 2024'
            },
        ]

        # Review templates (mix of genuine and suspicious)
        review_templates = [
            # Genuine Reviews
            {
                'text': 'Excellent movie! The storyline is gripping and keeps you engaged throughout. Brilliant performances by the cast.',
                'fake': 'No',
                'star': '5'
            },
            {
                'text': 'Great entertainment. Worth watching with family. The direction and cinematography are top-notch.',
                'fake': 'No',
                'star': '4'
            },
            {
                'text': 'Amazing action sequences. The chemistry between leads is perfect. Highly recommended!',
                'fake': 'No',
                'star': '5'
            },
            {
                'text': 'Good movie. Some parts felt slow but overall a nice experience. Rating 4/5',
                'fake': 'No',
                'star': '4'
            },
            {
                'text': 'Beautiful cinematography and great music. Must watch for all movie lovers.',
                'fake': 'No',
                'star': '5'
            },
            # Suspicious/Fake Reviews
            {
                'text': 'Best movie ever!!! Really awesome!! Must watch!!! Amazing!!!',
                'fake': 'Yes',
                'star': '5'
            },
            {
                'text': 'Blockbuster hit best film fantastic superb amazing wow',
                'fake': 'Yes',
                'star': '5'
            },
            {
                'text': 'Buy tickets now! Incredible movie! Super duper amazing! Perfect perfect perfect!',
                'fake': 'Yes',
                'star': '5'
            },
            {
                'text': 'BEST MOVIE OF THE YEAR!!!!! MUST WATCH!!!!! ABSOLUTE MASTERPIECE!!!!!',
                'fake': 'Yes',
                'star': '5'
            },
            {
                'text': 'Worst movie I have ever seen. Waste of time and money. Not recommended.',
                'fake': 'No',
                'star': '1'
            },
            {
                'text': 'Average film. Some good moments but the story is predictable.',
                'fake': 'No',
                'star': '2'
            },
        ]

        feedback_comments = [
            'Detection was accurate',
            'This review seems genuine to me',
            'Suspicious review correctly identified',
            'False positive - this was a real review',
            'Good catch! This was definitely fake',
            'Detection needs improvement here',
            'Agree with the analysis',
            'Disagree with detection result',
        ]

        # Create Movies
        created_movies = []
        for movie_data in movies_data:
            movie, created = Movie.objects.get_or_create(
                movi_name=movie_data['movi_name'],
                defaults={
                    'hero_name': movie_data['hero_name'],
                    'heroin_name': movie_data['heroin_name'],
                    'rdate': movie_data['rdate'],
                }
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f'Created movie: {movie.movi_name}'))
                created_movies.append(movie)
            else:
                created_movies.append(movie)

        # Create Reviews for each movie
        review_names = ['Raj Kumar', 'Priya Singh', 'Amit Patel', 'Neha Sharma', 'Vikram Joshi', 
                       'Sneha Gupta', 'Arjun Verma', 'Zara Khan', 'Rohan Desai', 'Anjali Nair']
        domains = ['gmail.com', 'yahoo.com', 'outlook.com', 'rediff.com', 'hotmail.com']

        for movie in created_movies:
            for _ in range(random.randint(4, 8)):  # 4-8 reviews per movie
                review_data = random.choice(review_templates)
                reviewer_name = random.choice(review_names)
                reviewer_email = f"{reviewer_name.lower().replace(' ', '')}_{random.randint(1, 999)}@{random.choice(domains)}"
                
                review, created = Review.objects.get_or_create(
                    rid=f"{movie.id}_{random.randint(10000, 99999)}",
                    defaults={
                        'mname': movie.movi_name,
                        'rname': reviewer_name,
                        'remail': reviewer_email,
                        'review': review_data['text'],
                        'fake': review_data['fake'],
                        'star': review_data['star'],
                        'detection_confidence': round(random.uniform(0.7, 0.99), 2),
                        'detection_method': random.choice(['Proposal A', 'Proposal B', 'Proposal C']),
                    }
                )
                if created:
                    self.stdout.write(f'Created review for {movie.movi_name}')

        # Create Feedback entries
        for _ in range(15):
            feedback_user = random.choice(review_names)
            feedback_email = f"{feedback_user.lower().replace(' ', '')}_fb@{random.choice(domains)}"
            
            feedback, created = Feedback.objects.get_or_create(
                feedback_email=feedback_email,
                feedback_comment=random.choice(feedback_comments),
                defaults={
                    'feedback_name': feedback_user,
                    'feedback_contact': f'98{random.randint(10000000, 99999999)}',
                    'is_processed': random.choice([True, False]),
                }
            )
            if created:
                self.stdout.write(f'Created feedback entry')

        self.stdout.write(self.style.SUCCESS('✓ Database populated successfully with latest movies and reviews!'))
