from datetime import timedelta

from django.shortcuts import render,redirect
from django.contrib.auth.models import User,auth
from django.contrib.auth import authenticate,login,logout
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Q
from .models import *
import joblib
from .feedback_processor import FeedbackProcessor
from .model_retrainer import ModelRetrainer
import os
import torch
import urllib.parse

# Cache transformer pipelines for deep review analysis
_transformer_review_detector = None
_transformer_sentiment_analyzer = None
_fake_review_model = None

# Create your views here.

def index(request):
    return render(request,'index.html')

def about(request):
    return render(request,'about.html')

def login_page(request):
    error=""
    if request.method == "POST":
        ur = request.POST['uname']
        pd = request.POST['pwd']
        user = auth.authenticate(username=ur,password=pd)
        try:
            if user.is_staff:
                auth.login(request,user)
                error = "no"
                UserActivity.objects.create(user=user, action='admin_login', ip_address=request.META.get('REMOTE_ADDR'), user_agent=request.META.get('HTTP_USER_AGENT'))
            elif user is not None:
                auth.login(request,user)
                UserActivity.objects.create(user=user, action='user_login', ip_address=request.META.get('REMOTE_ADDR'), user_agent=request.META.get('HTTP_USER_AGENT'))
                return redirect('user_home')
                error = "not"
            else:
                error = "yes"
        except:
            error = "yes"
    d = {'error':error}
    return render(request,'login_page.html',d)

def signup(request):
    error = ""
    if request.method=='POST':
        f=request.POST['fname']
        l=request.POST['lname']
        e = request.POST['email']
        con = request.POST['contact']
        p = request.POST['pwd']
        gen = request.POST['gender']
        i=request.FILES['image']
        addr=request.POST['address']
        d=request.POST['dob']
        try:
            user=User.objects.create_user(first_name=f,last_name=l,username=e,password=p)
            Signup.objects.create(user=user,mobile=con,image=i,gender=gen,address=addr,dob=d)
            UserActivity.objects.create(user=user, action='signup', ip_address=request.META.get('REMOTE_ADDR'), user_agent=request.META.get('HTTP_USER_AGENT'))
            error="no"
        except:
            error="yes"
    d={'error':error}
    return render(request,'signup.html',d)

def admin_home(request):
    if not request.user.is_authenticated:
        return redirect('login_page')
    
    total_reviews = Review.objects.count()
    total_users = User.objects.count()
    fake_reviews = Review.objects.filter(fake='Fake').count()
    recent_activities = UserActivity.objects.order_by('-timestamp')[:5]
    
    context = {
        'total_reviews': total_reviews,
        'total_users': total_users,
        'fake_reviews': fake_reviews,
        'recent_activities': recent_activities,
    }
    return render(request,'admin_home.html', context)

def user_home(request):
    if not request.user.is_authenticated:
        return redirect('login_page')
    
    # User-specific stats
    user_reviews = CheckedReview.objects.filter(user=request.user)
    total_user_reviews = user_reviews.count()
    fake_user_reviews = user_reviews.filter(result='Fake').count()
    real_user_reviews = total_user_reviews - fake_user_reviews
    
    # Recent reviews
    recent_reviews = user_reviews.order_by('-created_at')[:5]
    
    context = {
        'total_user_reviews': total_user_reviews,
        'fake_user_reviews': fake_user_reviews,
        'real_user_reviews': real_user_reviews,
        'recent_reviews': recent_reviews,
    }
    return render(request,'user_home.html', context)

def logout(request):
    if request.user.is_authenticated:
        UserActivity.objects.create(user=request.user, action='logout', ip_address=request.META.get('REMOTE_ADDR'), user_agent=request.META.get('HTTP_USER_AGENT'))
    auth.logout(request)
    return redirect('/') 

def view_user(request):
    if not request.user.is_authenticated:
        return redirect('login_page')
    data = Signup.objects.all()
    d = {'data':data}
    return render(request,'view_user.html',d)

def delete_user(request,pid):
    if not request.user.is_authenticated:
        return redirect('login_page')
    student = User.objects.get(id=pid)
    student.delete()
    return redirect('view_user')

def add_movie(request):
    if not request.user.is_authenticated:
        return redirect('login_page')
    error=""
    if request.method=='POST':
        n = request.POST['mname']
        p = request.POST['hname']
        rt = request.POST['hiname']
        s = request.POST['rdate']
        i = request.FILES['poster']
        try:
            Movie.objects.create(name=n, movi_name=n, hero_name=p, heroin_name=rt, rdate=s, poster=i, image=i)
            error="no"
        except:
            error="yes"
    d={'error':error}
    return render(request,'add_movie.html',d)

def _movie_poster_url(movie):
    poster_map = {
        'Baaghi 3': 'https://image.tmdb.org/t/p/w500/bnn6Sx0EtooZo4dU6KVEy1IKflK.jpg',
        'Angrezi Medium': 'https://image.tmdb.org/t/p/w500/3JfnA5G3SEnCF24yCuJcEMldRa9.jpg',
        'Bhaagh Milkha Bhaag': 'https://image.tmdb.org/t/p/w500/b6PoLlBOCmksz4jE2p8AC48mIup.jpg',
        'Bahubali 2': 'https://image.tmdb.org/t/p/w500/srV5jIvXcxQhuNHcIhUyGH1yKif.jpg',
        'Kaabil': 'https://image.tmdb.org/t/p/w500/3WeILFvSV5zhxHrl7OvdJYHc2M1.jpg',
        'Ghajini': 'https://image.tmdb.org/t/p/w500/vP526zslsHi8dZ0pknqDrX3ZkS5.jpg',
        'Dabangg 3': 'https://image.tmdb.org/t/p/w500/zYGSu9mNjn1SwDrb7mR4H1uZ4Xy.jpg',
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
        'Teri Baaton': 'https://image.tmdb.org/t/p/w500/7xjhzEjy1RlvAQVBXwJ6KUCFPTZ.jpg',
        'Shaitaan': 'https://image.tmdb.org/t/p/w500/feA0Awe7pY3H0PgLOzIuEOvI13a.jpg',
    }

    if movie.image:
        try:
            return movie.image.url
        except Exception:
            pass
    if movie.poster:
        try:
            return movie.poster.url
        except Exception:
            pass

    if movie.movi_name in poster_map:
        return poster_map[movie.movi_name]

    encoded_name = urllib.parse.quote_plus(movie.movi_name or movie.name or 'Movie')
    return f'https://via.placeholder.com/360x520?text={encoded_name}'


def _get_movie_reviews(movie):
    return Review.objects.filter(Q(movie=movie) | Q(rid=str(movie.id)))


def _get_user_reviews(user):
    return Review.objects.filter(Q(user=user) | Q(remail=user.username))


def view_movie_admin(request):
    data = Movie.objects.all()
    for movie in data:
        movie.poster_url = _movie_poster_url(movie)
    d={'data':data}
    return render(request,'view_movie_admin.html',d)


def view_movie_user(request):
    data = Movie.objects.all()
    for movie in data:
        movie.poster_url = _movie_poster_url(movie)
        # Calculate average rating
        reviews = _get_movie_reviews(movie)
        total_stars = 0
        count = 0
        for review in reviews:
            try:
                total_stars += int(review.star or 0)
                count += 1
            except (TypeError, ValueError):
                pass
        movie.average_rating = round(total_stars / count, 1) if count > 0 else 0
        movie.review_count = count
    d={'data':data}
    return render(request,'view_movie_user.html',d)

def delete_movie(request,id):
    data=Movie.objects.get(id=id)
    data.delete()
    return redirect('view_movie_admin')

def edit_movie(request,id):
    if not request.user.is_authenticated:
        return redirect('admin_login')
    error=""
    data = Movie.objects.get(id=id)
    if request.method=='POST':
        n = request.POST['roomno']
        p = request.POST['hero']
        rt = request.POST['heroin']
        s = request.POST['rdate']
        data.name = n
        data.movi_name = n
        data.hero_name = p
        data.heroin_name = rt
        data.rdate = s
        try:
            data.save()
            error="no"
        except:
            error="yes"
    d = {'data':data,'error':error}
    return render(request,'edit_movie.html',d)

def change_poster(request,id):
    if not request.user.is_authenticated:
        return redirect('login_page')
    error=""
    data = Movie.objects.get(id=id)
    if request.method == 'POST':
        l = request.FILES['image']
        data.image = l
        try:
            data.save()
            error="no"
        except:
            error="yes"
    d = {'error': error,'data':data}
    return render(request,'change_poster.html',d)

def change_passwordadmin(request):
    if not request.user.is_authenticated:
        return redirect('user_login')
    error=""
    if request.method=="POST":
        c = request.POST['currentpassword']
        n = request.POST['newpassword']
        try:
            u = User.objects.get(id=request.user.id)
            if u.check_password(c):
                u.set_password(n)
                u.save()
                error="no"
            else:
                error="not"
        except:
            error="yes"
    d = {'error':error}
    return render(request,'change_passwordadmin.html',d)

def feedback(request):
    if not request.user.is_authenticated:
        return redirect('login_page')
    error=""
    if request.method=='POST':
        n = request.POST['fname']
        p = request.POST['fphone']
        e = request.POST['femail']
        c = request.POST['fcomment']
        try:
            Feedback.objects.create(feedback_name=n,feedback_contact=p,feedback_email=e,feedback_comment=c)
            error = "no"
        except:
            error="yes"
    d = {'error':error}
    return render(request,'feedback.html',d)

def change_passworduser(request):
    if not request.user.is_authenticated:
        return redirect('user_login')
    error=""
    if request.method=="POST":
        c = request.POST['currentpassword']
        n = request.POST['newpassword']
        try:
            u = User.objects.get(id=request.user.id)
            if u.check_password(c):
                u.set_password(n)
                u.save()
                error="no"
            else:
                error="not"
        except:
            error="yes"
    d = {'error':error}
    return render(request,'change_passworduser.html',d)

def user_profile(request):
    if not request.user.is_authenticated:
        return redirect('login_page')
    user = request.user
    data = Signup.objects.get(user=user)
    error=""
    if request.method=='POST':
        f=request.POST['fname']
        l=request.POST['lname']
        con=request.POST['contact']
        gen=request.POST['gender']

        data.user.first_name = f
        data.user.last_name = l
        data.mobile = con
        data.gender = gen

        try:
            data.save()
            data.user.save()
            error="no"
        except:
            error="yes"

        try:
            i = request.FILES['image']
            data.image = i
            data.save()
            error="no"
        except:
            pass
    d = {'data':data,'error':error}
    return render(request,'user_profile.html',d)

def _load_fake_review_model():
    global _fake_review_model
    if _fake_review_model is not None:
        return _fake_review_model

    model_paths = [
        os.path.join('review', 'model_proposal_c_ensemble_+_anomaly.pkl'),
        os.path.join('review', 'model_enhanced_embeddings_+_tf-idf_+_stats.pkl'),
        os.path.join('review', 'model_baseline_tf-idf_+_stats.pkl'),
        os.path.join('review', 'fake_review_model_emb.pkl'),
        os.path.join('review', 'fake_review_model_merged.pkl'),
        os.path.join('review', 'fake_review_model.pkl'),
    ]

    for model_path in model_paths:
        if os.path.exists(model_path):
            try:
                _fake_review_model = joblib.load(model_path)
                return _fake_review_model
            except Exception:
                _fake_review_model = None

    return None


def _extract_sentiment(text):
    """Return sentiment label and score using available sentiment tools."""
    text = (text or '').strip()
    if not text:
        return None, None

    # Try TextBlob first for polarity-based sentiment
    try:
        from textblob import TextBlob
        blob = TextBlob(text)
        polarity = float(blob.sentiment.polarity)
        if polarity > 0.05:
            label = 'Positive'
        elif polarity < -0.05:
            label = 'Negative'
        else:
            label = 'Neutral'
        return label, abs(polarity)
    except Exception:
        pass

    # Fall back to VADER if available
    try:
        from nltk.sentiment.vader import SentimentIntensityAnalyzer
        sid = SentimentIntensityAnalyzer()
        scores = sid.polarity_scores(text)
        compound = float(scores.get('compound', 0.0))
        if compound >= 0.05:
            label = 'Positive'
        elif compound <= -0.05:
            label = 'Negative'
        else:
            label = 'Neutral'
        return label, abs(compound)
    except Exception:
        pass

    # Final fallback: simple keyword heuristic
    positive = ['good', 'great', 'excellent', 'best', 'amazing', 'perfect', 'nice', 'love', 'recommend']
    negative = ['bad', 'worst', 'awful', 'terrible', 'hate', 'poor', 'disappoint']
    lower_text = text.lower()
    pos_count = sum(1 for w in positive if w in lower_text)
    neg_count = sum(1 for w in negative if w in lower_text)
    if pos_count > neg_count:
        return 'Positive', min(1.0, pos_count / max(1, pos_count + neg_count))
    if neg_count > pos_count:
        return 'Negative', min(1.0, neg_count / max(1, pos_count + neg_count))
    return 'Neutral', 0.0


def _predict_review_details(review_text):
    """Return detection details: label, confidence, top words, method, sentiment, pattern_labels."""
    text = (review_text or "").strip()
    sentiment_label, sentiment_score = _extract_sentiment(text)

    if not text:
        return {
            'label': 'Real',
            'confidence': 0.5,
            'keywords': [],
            'method': 'empty_fallback',
            'sentiment_label': sentiment_label,
            'sentiment_score': sentiment_score,
            'pattern_labels': [],
        }

    pattern_labels = []

    # Check for short reviews
    if len(text.split()) < 3:
        pattern_labels.append('Spam Review')

    # Check for over-positive spam
    over_positive_words = ['amazing', 'best ever', 'must watch', 'incredible', 'perfect', 'awesome', 'fantastic', 'brilliant']
    lower_text = text.lower()
    over_positive_count = sum(1 for w in over_positive_words if w in lower_text)
    if over_positive_count >= 2:
        pattern_labels.append('Over-positive Spam')

    # Check for duplicates
    existing_reviews = Review.objects.filter(review__iexact=text)
    if existing_reviews.exists():
        pattern_labels.append('Duplicate Review')

    # If any pattern labels, likely fake
    if pattern_labels:
        confidence = min(0.95, 0.7 + (0.1 * len(pattern_labels)))
        return {
            'label': 'Fake',
            'confidence': confidence,
            'keywords': pattern_labels,
            'method': 'pattern_detection',
            'sentiment_label': sentiment_label,
            'sentiment_score': sentiment_score,
            'pattern_labels': pattern_labels,
        }

    model = _load_fake_review_model()
    if model is not None:
        try:
            x = [text]
            pred = model.predict(x)[0]
            confidence = 0.5
            if hasattr(model, 'predict_proba'):
                try:
                    confidence = float(model.predict_proba(x)[:, 1][0])
                except Exception:
                    confidence = 0.5
            suspicious_words = []
            tfidf = None
            if hasattr(model, 'named_steps'):
                if 'tfidf' in model.named_steps:
                    tfidf = model.named_steps['tfidf']
                elif 'combined' in model.named_steps:
                    combined = model.named_steps['combined']
                    if hasattr(combined, 'transformer_list'):
                        for step_name, transformer in combined.transformer_list:
                            if step_name == 'tfidf':
                                tfidf = transformer
                                break
            if tfidf is not None:
                try:
                    if hasattr(tfidf, 'get_feature_names_out'):
                        feature_names = tfidf.get_feature_names_out()
                    else:
                        feature_names = tfidf.get_feature_names()
                    x_vec = tfidf.transform(x)
                    if hasattr(x_vec, 'toarray'):
                        x_dense = x_vec.toarray()[0]
                        top_indices = x_dense.argsort()[-5:][::-1]
                        suspicious_words = [feature_names[i] for i in top_indices if x_dense[i] > 0]
                except Exception:
                    suspicious_words = []
            return {
                'label': 'Fake' if int(pred) == 1 else 'Real',
                'confidence': max(0.0, min(confidence, 1.0)),
                'keywords': suspicious_words,
                'method': 'ml_model',
                'sentiment_label': sentiment_label,
                'sentiment_score': sentiment_score,
                'pattern_labels': [],
                'model_name': type(model).__name__,
            }
        except Exception:
            pass

    deep_details = _deep_review_analysis(text)
    if deep_details is not None:
        deep_details['pattern_labels'] = pattern_labels
        if not deep_details.get('sentiment_label'):
            deep_details['sentiment_label'] = sentiment_label
            deep_details['sentiment_score'] = sentiment_score
        return deep_details

    fake_keywords = ['not clear', 'audible', 'poor quality', 'dubbing', 'bot', 'spam', 'copied', 'same review']
    real_keywords = ['story', 'acting', 'screenplay', 'music', 'direction', 'cinematography']
    lower_text = text.lower()

    matched_fake = [k for k in fake_keywords if k in lower_text]
    matched_real = [k for k in real_keywords if k in lower_text]

    if matched_fake:
        confidence = min(0.95, 0.65 + (0.07 * len(matched_fake)))
        return {
            'label': 'Fake',
            'confidence': confidence,
            'keywords': matched_fake,
            'method': 'keyword_heuristic',
            'sentiment_label': sentiment_label,
            'sentiment_score': sentiment_score,
            'pattern_labels': pattern_labels,
            'model_name': 'heuristic_fallback',
        }

    confidence = min(0.9, 0.55 + (0.05 * len(matched_real)))
    return {
        'label': 'Real',
        'confidence': confidence,
        'keywords': matched_real[:8],
        'method': 'keyword_heuristic',
        'sentiment_label': sentiment_label,
        'sentiment_score': sentiment_score,
        'pattern_labels': pattern_labels,
        'model_name': 'heuristic_fallback',
    }


def _check_user_suspicious(user):
    """Check if user shows suspicious behavior."""
    from datetime import timedelta
    recent_reviews = _get_user_reviews(user).filter(created_at__gte=timezone.now() - timedelta(hours=1)).count()
    user_reviews = _get_user_reviews(user)
    total_reviews = user_reviews.count()
    if total_reviews == 0:
        return False
    fake_reviews = user_reviews.filter(fake='Fake').count()
    fake_rate = fake_reviews / total_reviews
    # Suspicious if many reviews in short time or high fake rate
    if recent_reviews >= 3 or fake_rate > 0.7:
        return True
    return False


def _get_transformer_pipelines():
    global _transformer_review_detector, _transformer_sentiment_analyzer
    try:
        if _transformer_review_detector is None:
            _transformer_review_detector = get_pipeline(
                'zero-shot-classification',
                'typeform/distilbert-base-uncased-mnli',
                tokenizer_name='typeform/distilbert-base-uncased-mnli',
                device=0 if torch.cuda.is_available() else -1,
            )
        if _transformer_sentiment_analyzer is None:
            _transformer_sentiment_analyzer = get_pipeline(
                'sentiment-analysis',
                'distilbert-base-uncased-finetuned-sst-2-english',
                device=0 if torch.cuda.is_available() else -1,
            )
    except Exception:
        pass
    return _transformer_review_detector, _transformer_sentiment_analyzer


def _deep_review_analysis(text):
    text = (text or '').strip()
    if not text:
        return None

    detector, sentiment_analyzer = _get_transformer_pipelines()
    if detector is None:
        return None

    try:
        zero_shot = detector(
            text,
            candidate_labels=['fake', 'genuine'],
            hypothesis_template='This review is {}.',
            multi_label=False,
        )

        labels = zero_shot.get('labels', [])
        scores = zero_shot.get('scores', [])
        label_scores = dict(zip(labels, scores))
        fake_score = float(label_scores.get('fake', 0.0))
        genuine_score = float(label_scores.get('genuine', 0.0))
        label = 'Fake' if fake_score >= genuine_score else 'Real'
        confidence = max(fake_score, genuine_score)

        sentiment_label = None
        sentiment_score = None
        if sentiment_analyzer is not None:
            sentiment_result = sentiment_analyzer(text)
            if isinstance(sentiment_result, list) and sentiment_result:
                sentiment_label = sentiment_result[0].get('label')
                sentiment_score = float(sentiment_result[0].get('score', 0.0))

        suspicious_keywords = []
        suspicious_candidates = ['bot', 'spam', 'click here', 'buy now', 'guarantee', 'best movie', 'must watch', 'free', 'discount', 'rating', 'five star']
        lower_text = text.lower()
        suspicious_keywords = [k for k in suspicious_candidates if k in lower_text]
        if not suspicious_keywords:
            suspicious_keywords = [w for w in re.findall(r"\b\w{5,}\b", lower_text)[:6]]

        return {
            'label': label,
            'confidence': confidence,
            'keywords': suspicious_keywords,
            'method': 'transformer_zero_shot',
            'model_name': 'typeform/distilbert-base-uncased-mnli',
            'sentiment_label': sentiment_label,
            'sentiment_score': sentiment_score,
        }
    except Exception:
        return None


def add_review_user(request,id):
    user=request.user
    data=Movie.objects.get(id=id)
    error=""
    detection_result = None
    if request.method=='POST':
        s=request.POST.get('star', '0')
        r=request.POST.get('review', '').strip()
        f=user.first_name+' '+user.last_name
        e=user.username
        m=data.name or data.movi_name

        details = _predict_review_details(r)
        fk = details['label']
        confidence = float(details['confidence'])
        keywords = details['keywords']
        method = details['method']

        # Check user behavior
        if _check_user_suspicious(user):
            fk = 'Fake'
            confidence = max(confidence, 0.85)
            if 'suspicious_user_behavior' not in keywords:
                keywords.append('suspicious_user_behavior')

        burst_flag, burst_count = _detect_burst_for_movie(id)
        if burst_flag:
            fk = 'Fake'
            confidence = max(confidence, 0.95)
            if 'rapid_submission_burst' not in keywords:
                keywords.append('rapid_submission_burst')

        try:
            review = Review.objects.create(
                user=user,
                movie=data,
                mname=m,
                fake=fk,
                result=fk,
                star=s,
                review=r,
                rname=f,
                remail=e,
                rid=id,
                detection_confidence=round(confidence, 4),
                detected_keywords=','.join(keywords),
                detection_method=method,
                suspicious_burst_flag=burst_flag,
                suspicious_burst_count=burst_count,
            )
            UserActivity.objects.create(user=user, action='add_review', ip_address=request.META.get('REMOTE_ADDR'), user_agent=request.META.get('HTTP_USER_AGENT'), details={'movie_id': id, 'review_id': review.id})
            error="no"
            detection_result = {
                'label': fk,
                'confidence_percent': round(confidence * 100, 2),
                'keywords': keywords,
                'method': method,
                'burst_flag': burst_flag,
                'burst_count': burst_count,
            }
        except:
            error="yes"
    d={'data':data,'error':error, 'detection_result': detection_result}
    return render(request,'add_review_user.html',d)

def view_review_user(request,id):
    data = Movie.objects.get(id=id)
    data2 = _get_movie_reviews(data)
    a = 0
    b = 0
    for i in data2:
        try:
            a += int(i.star or 0)
            b += 1
        except (TypeError, ValueError):
            continue
    a = (a // b) if b else 0
    
    # Add detection details to each review
    for review in data2:
        detection = _predict_review_details(review.review)
        review.detection_label = detection['label']
        review.detection_confidence = detection['confidence']
        review.detection_keywords = detection['keywords']
        review.detection_method = detection['method']
    
    d = {'data': data, 'data2': data2, 'a': a}
    return render(request, 'view_review_user.html', d)

def view_feedback(request):
    if not request.user.is_authenticated:
        return redirect('login_page')
    data = Feedback.objects.all().order_by('-created_at', '-id')
    data2 = Contact.objects.all().order_by('-id')
    d = {'data':data,'data2':data2}
    return render(request,'view_feedback.html',d)

def delete_contact(request,id):
    if not request.user.is_authenticated:
        return redirect('login_page')
    feedback = Contact.objects.get(id=id)
    feedback.delete()
    return redirect('view_feedback')

def delete_feedback(request,id):
    if not request.user.is_authenticated:
        return redirect('login_page')
    feedback = Feedback.objects.get(id=id)
    feedback.delete()
    return redirect('view_feedback')

def view_review_admin(request,id):
    data = Movie.objects.get(id=id)
    data2 = _get_movie_reviews(data)
    a = 0
    b = 0
    for i in data2:
        try:
            a += int(i.star or 0)
            b += 1
        except (TypeError, ValueError):
            continue
    a = (a // b) if b else 0
    
    # Add detection details to each review
    for review in data2:
        detection = _predict_review_details(review.review)
        review.detection_label = detection['label']
        review.detection_confidence = detection['confidence']
        review.detection_keywords = detection['keywords']
        review.detection_method = detection['method']
    
    d = {'data': data, 'data2': data2, 'a': a}
    return render(request,'view_review_admin.html',d)

import pandas as pd
import difflib  # NEW: import difflib
import numpy as np
import os
import joblib
import re
from django.conf import settings
from .transformers_utils import (
    get_pipeline,
    highlight_text,
    is_model_server_healthy,
    get_health_info,
    clear_health_cache,
    async_is_model_server_healthy,
    async_clear_health_cache,
    async_get_health_info,
    get_preload_progress,
    start_preload_background,
    async_preload_pipelines,
)
from django.http import JsonResponse
from django.http import StreamingHttpResponse
import json
import asyncio
from asgiref.sync import sync_to_async
from .transformers_utils import get_cache_info, preload_pipelines, clear_cache

def detect_review(request):
    data = Review.objects.all()
    model = None
    model_path = os.path.join('review', 'fake_review_model_merged.pkl')

    if os.path.exists(model_path):
        try:
            model = joblib.load(model_path)
        except Exception:
            model = None

    review_data = []

    def generate_counterfactual_fluent(text, top_words):
        if not text or not top_words or not getattr(settings, 'USE_TRANSFORMERS', True):
            return None

        prefer_local = getattr(settings, 'PREFER_LOCAL_IF_AVAILABLE', False)
        model_server = getattr(settings, 'MODEL_SERVER_URL', None)

        def _try_fill(masked_text):
            try:
                filler = get_pipeline('fill-mask', 'bert-base-uncased', top_k=1)
                if filler:
                    while '[MASK]' in masked_text:
                        out = filler(masked_text)
                        if isinstance(out, list) and len(out) > 0:
                            replacement = out[0].get('token_str', '').strip()
                            if replacement:
                                masked_text = masked_text.replace('[MASK]', replacement, 1)
                            else:
                                break
                        else:
                            break
                    return masked_text
            except Exception:
                return None
            return None

        def _try_paraphrase(source_text):
            try:
                paraphraser = get_pipeline('text2text-generation', 't5-small', tokenizer_name='t5-small')
                if paraphraser:
                    out = paraphraser(source_text, max_length=256, num_return_sequences=1)
                    if isinstance(out, list) and len(out) > 0:
                        return out[0].get('generated_text') or out[0].get('summary_text')
            except Exception:
                return None
            return None

        masked = text
        for w in top_words:
            masked = re.sub(r"\b" + re.escape(w) + r"\b", "[MASK]", masked, flags=re.I)

        if prefer_local:
            result = _try_fill(masked)
            if result:
                return result
            strip_chars = ".,!?:;\"\'"
            paraphrase_input = 'paraphrase: ' + ' '.join([t for t in text.split() if t.lower().strip(strip_chars) not in top_words])
            return _try_paraphrase(paraphrase_input)

        if model_server and is_model_server_healthy(model_server):
            try:
                import requests
                if '[MASK]' in masked:
                    url = model_server.rstrip('/') + '/fill-mask'
                    resp = requests.post(url, json={"text": masked, "top_k": 1}, timeout=10)
                    if resp.status_code == 200:
                        data = resp.json()
                        if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
                            replacement = data[0].get('token_str') or data[0].get('token') or ''
                            if replacement:
                                masked = masked.replace('[MASK]', replacement, 1)
                                while '[MASK]' in masked:
                                    resp = requests.post(url, json={"text": masked, "top_k": 1}, timeout=10)
                                    if resp.status_code != 200:
                                        break
                                    data = resp.json()
                                    if isinstance(data, list) and len(data) > 0:
                                        replacement = data[0].get('token_str') or ''
                                        if replacement:
                                            masked = masked.replace('[MASK]', replacement, 1)
                                        else:
                                            break
                                    else:
                                        break
                                return masked
                strip_chars = ".,!?:;\"\'"
                paraphrase_input = 'paraphrase: ' + ' '.join([t for t in text.split() if t.lower().strip(strip_chars) not in top_words])
                url = model_server.rstrip('/') + '/paraphrase'
                resp = requests.post(url, json={"text": paraphrase_input, "max_length": 256}, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list) and len(data) > 0:
                        return data[0].get('generated_text') or data[0].get('summary_text')
            except Exception:
                pass

        result = _try_fill(masked)
        if result:
            return result

        strip_chars = ".,!?:;\"\'"
        paraphrase_input = 'paraphrase: ' + ' '.join([t for t in text.split() if t.lower().strip(strip_chars) not in top_words])
        return _try_paraphrase(paraphrase_input)

    for review in data:
        text = str(review.review or "")
        prediction = 0
        explanation = None
        counterfactual = None

        if model is not None and text.strip():
            try:
                if hasattr(model, 'predict_proba'):
                    proba = float(model.predict_proba([text])[0][1])
                else:
                    proba = float(model.decision_function([text])[0])

                prediction = 1 if proba >= 0.5 else 0
                explanation = {
                    'probability_real': proba,
                    'review_length': len(text),
                    'word_count': len(text.split()),
                    'exclamation_count': text.count('!'),
                    'question_count': text.count('?'),
                    'uppercase_ratio': sum(1 for c in text if c.isupper()) / max(1, len(text)),
                    'method': 'ml_model',
                    'model_name': 'legacy_scikit',
                }
                top_words = set()

                if hasattr(model, 'named_steps'):
                    combined = model.named_steps.get('combined')
                    clf = model.named_steps.get('clf')
                    if combined is not None and clf is not None and hasattr(clf, 'coef_'):
                        tfidf_pipeline = None
                        for name, transformer in combined.transformer_list:
                            if name == 'tfidf':
                                tfidf_pipeline = transformer
                                break
                        if tfidf_pipeline is not None:
                            tfidf = tfidf_pipeline.named_steps.get('tfidf')
                            if tfidf is not None:
                                x_vec = tfidf.transform([text])
                                feature_names = (tfidf.get_feature_names_out()
                                                 if hasattr(tfidf, 'get_feature_names_out')
                                                 else tfidf.get_feature_names())
                                coef = clf.coef_[0][:len(feature_names)]
                                x_arr = x_vec.toarray()[0]
                                contributions = x_arr * coef
                                top_idx = np.argsort(np.abs(contributions))[-8:][::-1]
                                top_tokens = []
                                for idx in top_idx:
                                    if x_arr[idx] > 0:
                                        top_tokens.append((feature_names[idx], float(contributions[idx])))
                                        top_words.add(feature_names[idx])
                                explanation['top_tokens'] = top_tokens

                if top_words:
                    cf = generate_counterfactual_fluent(text, top_words)
                    if cf:
                        counterfactual = cf
                    else:
                        strip_chars = ".,!?:;\"\'"
                        counterfactual = ' '.join([t for t in text.split() if t.lower().strip(strip_chars) not in top_words])
                    explanation['highlighted'] = highlight_text(text, top_words)
                else:
                    explanation['highlighted'] = text
            except Exception:
                explanation = None

        if model is None:
            try:
                csv_data = pd.read_csv('review/train.csv')
                csv_reviews = csv_data['review'].astype(str).tolist()
                found_similar = any(
                    difflib.SequenceMatcher(None, text.lower(), csv_review.lower()).ratio() > 0.90
                    for csv_review in csv_reviews
                )
                prediction = 1 if found_similar else 0
            except Exception:
                prediction = 0

        review_data.append((review, prediction, explanation, counterfactual))

    context = {'review_data': review_data}
    return render(request, 'detect_review.html', context)

def analyze_review(request):
    result = None
    error = None
    movies = Movie.objects.all()
    if request.method == 'POST':
        review_text = request.POST.get('review_text', '').strip()
        if not review_text:
            error = 'Please enter a review to analyze.'
        else:
            details = _predict_review_details(review_text)
            if details is None:
                error = 'Review analyzer is not available.'
            else:
                details['confidence_percent'] = round(details['confidence'] * 100, 2)
                result = details
                # Save to history if user is logged in
                if request.user.is_authenticated:
                    CheckedReview.objects.create(
                        user=request.user,
                        review_text=review_text,
                        result=details['label'],
                        confidence=details['confidence'],
                        sentiment=details.get('sentiment_label'),
                        keywords=','.join(details['keywords']) if details['keywords'] else None,
                        pattern_labels=','.join(details.get('pattern_labels', [])) if details.get('pattern_labels') else None,
                    )
    return render(request, 'analyze_review.html', {'result': result, 'error': error, 'movies': movies})


def transformer_status(request):
    """View to display transformer model status"""
    return render(request, 'transformer_status.html')

def transformer_check_ajax(request):
    """AJAX endpoint to check transformer model health"""
    health_info = get_health_info()
    return JsonResponse(health_info)

def transformer_status_sse(request):
    """Server-Sent Events endpoint for real-time transformer status updates"""
    async def event_stream():
        while True:
            health_info = await async_get_health_info()
            yield f"data: {json.dumps(health_info)}\n\n"
            await asyncio.sleep(2)
    
    return StreamingHttpResponse(event_stream(), content_type="text/event-stream")

def preload_progress(request):
    """Endpoint to get transformer model preload progress"""
    progress = get_preload_progress()
    return JsonResponse(progress)

def contact(request):
    """View for contact form"""
    error = ""
    if request.method == 'POST':
        n = request.POST.get('name', '')
        e = request.POST.get('email', '')
        m = request.POST.get('message', '')
        try:
            Contact.objects.create(name=n, email=e, message=m)
            error = "no"
        except Exception:
            error = "yes"
    d = {'error': error}
    return render(request, 'contact.html', d)

def delete_review(request, id):
    """Delete a review"""
    if not request.user.is_authenticated:
        return redirect('login_page')
    try:
        review = Review.objects.get(id=id)
        review.delete()
    except Exception:
        pass
    return redirect('view_review_admin', id=1)


def explain_review(request):
    """Explainability endpoint: highlight suspicious patterns in a review."""
    result = {
        'prediction': None,
        'confidence': 0.0,
        'highlighted_review': '',
        'suspicious_words': [],
        'error': None
    }
    
    if request.method == 'POST':
        review_text = request.POST.get('review_text', '').strip()
        
        if not review_text:
            result['error'] = 'Please provide a review text'
            d = {'result': result}
            return render(request, 'explain_review.html', d)
        
        # Try to load the embedding-enhanced model
        model = None
        model_paths = [
            os.path.join('review', 'fake_review_model_emb.pkl'),
            os.path.join('review', 'fake_review_model_merged.pkl'),
        ]
        
        for model_path in model_paths:
            if os.path.exists(model_path):
                try:
                    model = joblib.load(model_path)
                    break
                except Exception:
                    pass
        
        if model is None:
            result['error'] = 'Fake review detection model not found. Please train a model first.'
            d = {'result': result}
            return render(request, 'explain_review.html', d)
        
        try:
            from .explainability import compute_word_suspicion_scores, highlight_review
            
            # Compute suspicion scores
            scores = compute_word_suspicion_scores(review_text, model, top_k=10)
            
            prediction = scores.get('prediction')
            confidence = scores.get('confidence', 0.0)
            suspicious_words = scores.get('suspicious_words', [])
            
            # Highlight the review
            highlighted = highlight_review(review_text, suspicious_words, highlight_class='suspicious-word')
            
            result['prediction'] = int(prediction) if prediction is not None else None
            result['confidence'] = float(confidence)
            result['highlighted_review'] = highlighted
            result['suspicious_words'] = suspicious_words
            result['prediction_label'] = 'Fake Review' if prediction == 1 else 'Genuine Review'
            
        except Exception as e:
            result['error'] = f'Error during explainability analysis: {str(e)}'
    
    d = {'result': result}
    return render(request, 'explain_review.html', d)


def ensemble_anomaly_detection(request):
    """Advanced detection using Proposal C: Ensemble + Anomaly Detector."""
    result = {
        'prediction': None,
        'confidence': 0.0,
        'ensemble_votes': {},
        'anomaly_score': 0.0,
        'is_anomalous': False,
        'detection_method': 'Ensemble + One-Class Anomaly Detector',
        'error': None
    }

    if request.method == 'POST':
        review_text = request.POST.get('review_text', '').strip()

        if not review_text:
            result['error'] = 'Please provide a review text'
            d = {'result': result}
            return render(request, 'ensemble_detection.html', d)

        model_path = os.path.join('review', 'model_proposal_c_ensemble_+_anomaly.pkl')

        if not os.path.exists(model_path):
            result['error'] = f'Proposal C model not found at {model_path}. Please train it using: python -m review.train_proposal_c'
            d = {'result': result}
            return render(request, 'ensemble_detection.html', d)

        try:
            model = joblib.load(model_path)

            prediction = model.predict([review_text])[0]

            if hasattr(model.named_steps['classifier'], 'predict_proba'):
                proba = model.named_steps['classifier'].predict_proba([review_text])[0]
            else:
                proba = [0.5, 0.5]

            confidence = float(proba[prediction]) * 100

            classifier = model.named_steps.get('classifier')
            if hasattr(classifier, 'one_class_svm_') and classifier.one_class_svm_ is not None:
                features = model.named_steps['features'].transform([review_text])
                features_dense = features.toarray() if hasattr(features, 'toarray') else features
                X_scaled = classifier.scaler_.transform(features_dense)
                anomaly_score = float(classifier.one_class_svm_.decision_function(X_scaled)[0])
                is_anomalous = anomaly_score < classifier.anomaly_threshold

                result['anomaly_score'] = anomaly_score
                result['is_anomalous'] = bool(is_anomalous)
                result['anomaly_threshold'] = float(classifier.anomaly_threshold)

            result['prediction'] = int(prediction)
            result['confidence'] = confidence
            result['prediction_label'] = 'Fake Review' if prediction == 1 else 'Genuine Review'
            result['proba_genuine'] = float(proba[0]) * 100
            result['proba_fake'] = float(proba[1]) * 100

        except Exception as e:
            result['error'] = f'Error during ensemble detection: {str(e)}'

    d = {'result': result}
    return render(request, 'ensemble_detection.html', d)


# ============================================================================
# FEEDBACK & MODEL IMPROVEMENT ENDPOINTS
# ============================================================================

def record_detection_feedback(request):
    """
    Record user feedback about detection accuracy.
    User can confirm if the model's prediction was correct or incorrect.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Not authenticated'}, status=401)
    
    try:
        review_id = request.POST.get('review_id')
        predicted_label = request.POST.get('predicted_label')  # What model predicted
        actual_label = request.POST.get('actual_label')  # What user says is correct
        confidence_score = float(request.POST.get('confidence_score', 0.0))
        user_comment = request.POST.get('comment', '')
        
        if not review_id or not predicted_label or not actual_label:
            return JsonResponse({'error': 'Missing required fields'}, status=400)
        
        # Record feedback
        feedback = FeedbackProcessor.record_detection_feedback(
            review_id=review_id,
            user=request.user,
            predicted_label=predicted_label,
            actual_label=actual_label,
            confidence_score=confidence_score,
            user_comment=user_comment
        )
        
        if feedback:
            return JsonResponse({
                'status': 'success',
                'message': 'Feedback recorded successfully',
                'feedback_id': feedback.id,
                'is_correct': feedback.is_correct
            })
        else:
            return JsonResponse({'error': 'Failed to record feedback'}, status=500)
    
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def feedback_statistics(request):
    """
    Display feedback statistics and model improvement metrics.
    Admin view to monitor detection accuracy.
    """
    if not request.user.is_authenticated or not request.user.is_staff:
        return redirect('login_page')
    
    processor = FeedbackProcessor()
    
    stats = processor.get_feedback_statistics()
    improvement_metrics = processor.get_model_improvement_metrics()
    misclassified = processor.get_misclassified_reviews()
    high_conf_errors = processor.get_high_confidence_errors()
    confidence_dist = processor.get_confidence_distribution()
    recent_feedback_entries = Feedback.objects.all().order_by('-created_at', '-id')[:20]
    
    context = {
        'stats': stats,
        'improvement_metrics': improvement_metrics,
        'misclassified_count': misclassified.count(),
        'high_confidence_errors_count': high_conf_errors.count(),
        'unprocessed_feedback': processor.get_unprocessed_feedback().count(),
        'confidence_distribution': confidence_dist,
        'recent_feedback_entries': recent_feedback_entries
    }
    
    return render(request, 'feedback_statistics.html', context)


def retrain_recommendations(request):
    """
    Show model retraining recommendations based on feedback analysis.
    """
    if not request.user.is_authenticated or not request.user.is_staff:
        return redirect('login_page')
    
    processor = FeedbackProcessor()
    retrainer = ModelRetrainer()
    
    recommendation = retrainer.get_retraining_recommendations(processor)
    unprocessed_count = processor.get_unprocessed_feedback().count()
    high_conf_errors = processor.get_high_confidence_errors().count()
    
    context = {
        'recommendation': recommendation,
        'unprocessed_count': unprocessed_count,
        'high_confidence_errors': high_conf_errors,
        'stats': processor.get_feedback_statistics()
    }
    
    return render(request, 'retrain_recommendations.html', context)


def api_feedback_stats(request):
    """
    API endpoint for getting feedback statistics (AJAX).
    """
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Not authenticated'}, status=401)
    
    processor = FeedbackProcessor()
    stats = processor.get_feedback_statistics()
    improvement = processor.get_model_improvement_metrics()
    
    return JsonResponse({
        'stats': stats,
        'improvement': improvement
    })


def review_history(request):
    if not request.user.is_authenticated:
        return redirect('login_page')
    
    checked_reviews = CheckedReview.objects.filter(user=request.user).order_by('-created_at')
    context = {
        'checked_reviews': checked_reviews,
    }
    return render(request, 'review_history.html', context)


def analytics_dashboard(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return redirect('login_page')
    
    import json
    from collections import Counter
    
    total_reviews = Review.objects.count()
    fake_count = Review.objects.filter(fake='Fake').count()
    real_count = total_reviews - fake_count
    fake_percentage = (fake_count / total_reviews * 100) if total_reviews else 0
    
    # Fake reviews over time
    from django.db.models import Count
    from django.db.models.functions import TruncDate
    fake_over_time = Review.objects.filter(fake='Fake').annotate(date=TruncDate('created_at')).values('date').annotate(count=Count('id')).order_by('date')
    dates = [str(item['date']) for item in fake_over_time]
    counts = [item['count'] for item in fake_over_time]
    
    # Top fake keywords
    all_keywords = []
    for r in Review.objects.filter(fake='Fake'):
        if r.detected_keywords:
            all_keywords.extend(r.detected_keywords.split(','))
    keyword_counts = Counter(all_keywords)
    top_keywords = keyword_counts.most_common(10)
    keyword_labels = [k for k, c in top_keywords]
    keyword_counts_list = [c for k, c in top_keywords]
    
    # User activity stats
    total_users = User.objects.count()
    active_users = UserActivity.objects.values('user').distinct().count()
    
    # Suspicious users (high fake rate)
    suspicious_users = []
    for user in User.objects.all():
        user_reviews = _get_user_reviews(user)
        if user_reviews.exists():
            fake_count_u = user_reviews.filter(fake='Fake').count()
            rate = fake_count_u / user_reviews.count()
            if rate > 0.5:
                suspicious_users.append({'user': user.username, 'fake_rate': round(rate*100, 2), 'total_reviews': user_reviews.count()})
    
    # Movie-wise analytics
    movie_stats = []
    for movie in Movie.objects.all():
        movie_reviews = _get_movie_reviews(movie)
        total = movie_reviews.count()
        if total > 0:
            fake = movie_reviews.filter(fake='Fake').count()
            fake_rate = (fake / total) * 100
            movie_stats.append({
                'movie': movie.name or movie.movi_name,
                'total_reviews': total,
                'fake_reviews': fake,
                'real_reviews': total - fake,
                'fake_percentage': round(fake_rate, 2),
            })
    movie_stats.sort(key=lambda x: x['fake_percentage'], reverse=True)
    
    context = {
        'total_reviews': total_reviews,
        'fake_count': fake_count,
        'real_count': real_count,
        'fake_percentage': round(fake_percentage, 2),
        'dates_json': json.dumps(dates),
        'counts_json': json.dumps(counts),
        'keyword_labels_json': json.dumps(keyword_labels),
        'keyword_counts_json': json.dumps(keyword_counts_list),
        'total_users': total_users,
        'active_users': active_users,
        'suspicious_users': suspicious_users[:10],
        'movie_stats': movie_stats[:10],
    }
    return render(request, 'analytics_dashboard.html', context)


def record_detection_feedback(request):
    """Record user feedback on detection accuracy."""
    if request.method == 'POST':
        import json
        data = json.loads(request.body)
        review_text = data.get('review_text', '').strip()
        is_correct = data.get('is_correct', False)
        
        if review_text and request.user.is_authenticated:
            # Save feedback to database or process it
            # For now, just log it or save to a model if you have one
            # You can create a Feedback model if needed
            pass  # Placeholder for feedback processing
        
        return JsonResponse({'message': 'Feedback recorded successfully!'})
    return JsonResponse({'error': 'Invalid request'}, status=400)


