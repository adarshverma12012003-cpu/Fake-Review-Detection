import base64
import io
import json
import os
import re
from urllib.parse import urlparse

from PIL import Image, ImageOps
import numpy as np
import requests

from django.conf import settings
from .models import Movie


def load_image_from_upload(uploaded_file):
    try:
        return Image.open(uploaded_file).convert('RGB')
    except Exception as e:
        raise ValueError(f'Unable to read uploaded image: {e}')


def load_image_from_url(image_url, timeout=10):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36',
        'Accept': 'image/avif,image/webp,image/apng,image/*,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
    }
    try:
        response = requests.get(image_url, timeout=timeout, headers=headers)
        response.raise_for_status()
        content_type = response.headers.get('Content-Type', '')
        if not content_type.startswith('image/'):
            raise ValueError(f'URL did not return an image. Content-Type: {content_type}')
        return Image.open(io.BytesIO(response.content)).convert('RGB')
    except requests.exceptions.HTTPError as e:
        raise ValueError(f'Unable to download image from URL: {e}')
    except Exception as e:
        raise ValueError(f'Unable to load poster from URL: {e}')


def image_to_data_url(image, format='JPEG'):
    buffer = io.BytesIO()
    image.save(buffer, format=format, quality=80)
    data_bytes = base64.b64encode(buffer.getvalue()).decode('utf-8')
    return f'data:image/{format.lower()};base64,{data_bytes}'


def perform_ocr(image):
    try:
        import pytesseract
        text = pytesseract.image_to_string(image, lang='eng')
        if not text.strip():
            return 'No text detected.', False
        return text.strip(), True
    except Exception as e:
        return ('OCR unavailable. Install pytesseract and Tesseract OCR for text extraction.', False)


def average_hash(image, hash_size=8):
    image = ImageOps.grayscale(image)
    image = image.resize((hash_size, hash_size), Image.LANCZOS)
    pixels = np.asarray(image, dtype=np.float32).reshape(-1)
    avg = pixels.mean()
    bits = pixels > avg
    return ''.join('1' if bit else '0' for bit in bits)


def hamming_distance(hash1, hash2):
    if not hash1 or not hash2 or len(hash1) != len(hash2):
        return max(len(hash1 or ''), len(hash2 or ''))
    return sum(ch1 != ch2 for ch1, ch2 in zip(hash1, hash2))


def compute_visual_metrics(image):
    width, height = image.size
    aspect_ratio = round(width / height, 2) if height else 0
    grayscale = np.asarray(ImageOps.grayscale(image), dtype=np.float32)
    gx, gy = np.gradient(grayscale)
    edge_strength = np.mean(np.hypot(gx, gy))
    sharpness = round(float(edge_strength), 2)

    rgb = np.asarray(image, dtype=np.float32)
    rg = np.abs(rgb[:, :, 0] - rgb[:, :, 1])
    yb = np.abs(0.5 * (rgb[:, :, 0] + rgb[:, :, 1]) - rgb[:, :, 2])
    colorfulness = round(float(np.sqrt(np.mean(rg) ** 2 + np.mean(yb) ** 2)), 2)

    dominant = np.asarray(image.resize((1, 1))).reshape(3).tolist()
    dominant_color = f'rgb({int(dominant[0])}, {int(dominant[1])}, {int(dominant[2])})'

    anomaly_score = 0
    flags = []
    if sharpness < 8:
        flags.append('Low edge strength suggests blur or compression artifacts.')
        anomaly_score += 35
    if colorfulness < 15:
        flags.append('Low color variation may indicate an edited or reused image.')
        anomaly_score += 20
    if aspect_ratio < 0.55 or aspect_ratio > 1.9:
        flags.append('Poster aspect ratio is unusual for standard movie artwork.')
        anomaly_score += 20
    if len(flags) == 0:
        flags.append('Poster appears visually consistent with typical movie artwork.')
    anomaly_score = min(100, anomaly_score)

    return {
        'width': width,
        'height': height,
        'aspect_ratio': aspect_ratio,
        'sharpness': sharpness,
        'colorfulness': colorfulness,
        'dominant_color': dominant_color,
        'anomaly_score': anomaly_score,
        'anomaly_flags': flags,
    }


def _movie_image_path(movie):
    if movie.image and hasattr(movie.image, 'path') and os.path.exists(movie.image.path):
        return movie.image.path
    if movie.poster and hasattr(movie.poster, 'path') and os.path.exists(movie.poster.path):
        return movie.poster.path
    return None


def compare_to_known_posters(image, movies, max_results=5):
    source_hash = average_hash(image)
    candidates = []
    for movie in movies:
        path = _movie_image_path(movie)
        if not path:
            continue
        try:
            candidate_image = Image.open(path).convert('RGB')
            candidate_hash = average_hash(candidate_image)
            distance = hamming_distance(source_hash, candidate_hash)
            similarity = round(100.0 * (1 - distance / len(source_hash)), 1)
            candidates.append({
                'movie_title': movie.display_name,
                'movie_id': movie.id,
                'movie_image_url': movie.poster_url,
                'distance': distance,
                'similarity': similarity,
            })
        except Exception:
            continue

    candidates.sort(key=lambda item: item['distance'])
    return candidates[:max_results], source_hash


def perform_remote_reverse_image_search(image, image_url=None):
    api_key = getattr(settings, 'BING_VISUAL_SEARCH_KEY', None) or os.environ.get('BING_VISUAL_SEARCH_KEY')
    endpoint = getattr(settings, 'BING_VISUAL_SEARCH_ENDPOINT', None) or os.environ.get('BING_VISUAL_SEARCH_ENDPOINT', 'https://api.bing.microsoft.com/v7.0/images/visualsearch')
    if not api_key:
        return {'available': False, 'results': [], 'message': 'Remote reverse-image search not configured. Set BING_VISUAL_SEARCH_KEY.'}

    files = {}
    data = {}
    headers = {
        'Ocp-Apim-Subscription-Key': api_key,
    }

    if image_url:
        data['imageInfo'] = json.dumps({'url': image_url})
    else:
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG', quality=85)
        buffer.seek(0)
        files['image'] = ('poster.jpg', buffer, 'image/jpeg')

    try:
        response = requests.post(endpoint, headers=headers, files=files or None, data=data or None, timeout=20)
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        return {
            'available': False,
            'results': [],
            'message': f'Remote search failed: {exc}',
        }

    results = []
    tags = payload.get('tags') or []
    for tag in tags[:5]:
        display_name = tag.get('displayName')
        actions = tag.get('actions') or []
        for action in actions:
            if action.get('actionType') == 'PagesIncluding' or action.get('actionType') == 'VisualSearch':
                web_pages = action.get('data', {}).get('value', [])
                for page in web_pages[:5]:
                    results.append({
                        'name': display_name,
                        'content_url': page.get('hostPageDisplayUrl') or page.get('contentUrl'),
                        'thumbnail': page.get('thumbnailUrl'),
                        'host': page.get('hostPageDomainFriendlyName') or page.get('hostPageDisplayUrl'),
                    })
    if not results:
        return {
            'available': True,
            'results': [],
            'message': 'Remote search completed, but no matching pages were found.',
        }

    return {
        'available': True,
        'results': results,
        'message': 'Remote reverse-image search results from Bing Visual Search.',
    }


def analyze_poster_image(image, movies=None, image_url=None):
    if movies is None:
        movies = Movie.objects.all()

    ocr_text, ocr_available = perform_ocr(image)
    visual = compute_visual_metrics(image)
    reverse_matches, source_hash = compare_to_known_posters(image, movies, max_results=5)
    remote_search = perform_remote_reverse_image_search(image, image_url=image_url)

    if reverse_matches:
        best = reverse_matches[0]
        if best['similarity'] >= 85:
            visual['reverse_image_note'] = f"Likely matches existing poster for '{best['movie_title']}' ({best['similarity']}% similarity)."
        else:
            visual['reverse_image_note'] = 'No close match found among local poster assets.'
    else:
        visual['reverse_image_note'] = 'No local poster candidates available for reverse-image comparison.'

    return {
        'ocr_text': ocr_text,
        'ocr_available': ocr_available,
        'visual_metrics': visual,
        'reverse_matches': reverse_matches,
        'hash': source_hash,
        'remote_search': remote_search,
    }
