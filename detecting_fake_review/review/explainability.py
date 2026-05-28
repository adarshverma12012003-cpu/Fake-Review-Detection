"""Explainability module: compute word-level suspicion scores and highlight suspicious patterns using LIME."""
import re
import numpy as np
from lime.lime_text import LimeTextExplainer


def compute_word_suspicion_scores(review_text, model, top_k=10):
    """
    Compute a suspicion score for each word in the review using LIME for model explainability.
    
    Returns:
        dict: {
            'review': str,
            'prediction': int (0 or 1),
            'confidence': float,
            'suspicious_words': list of (word, score) tuples
        }
    """
    if not review_text or not isinstance(review_text, str):
        return {'review': review_text, 'prediction': None, 'confidence': 0.0, 'suspicious_words': []}
    
    # Get model prediction and confidence
    try:
        pred = model.predict([review_text])[0]
        probas = model.predict_proba([review_text])[0]
        confidence = float(max(probas))
    except Exception as e:
        return {'review': review_text, 'prediction': None, 'confidence': 0.0, 'suspicious_words': [], 'error': str(e)}
    
    # Use LIME to explain the prediction
    try:
        explainer = LimeTextExplainer(class_names=['genuine', 'fake'])
        exp = explainer.explain_instance(review_text, lambda texts: model.predict_proba(texts), num_features=top_k)
        
        # Get the list of (word, score) tuples
        suspicious_words = exp.as_list()
        # LIME returns positive scores for features that increase the prediction towards the predicted class
        # For fake reviews (pred=1), positive scores indicate suspicious words
        suspicious_words = [(word, abs(score)) for word, score in suspicious_words]
    except Exception as e:
        # Fallback to heuristic
        suspicious_words = _heuristic_suspicion(review_text, top_k)
    
    return {
        'review': review_text,
        'prediction': int(pred),
        'confidence': confidence,
        'suspicious_words': suspicious_words
    }


def _heuristic_suspicion(review_text, top_k=10):
    """Fallback heuristic for word suspicion scores."""
    words = re.findall(r'\b\w+\b', review_text.lower())
    if not words:
        return []
    
    positive_words = {'good', 'great', 'excellent', 'best', 'amazing', 'perfect', 'nice', 'love', 'loved', 'recommend'}
    negative_words = {'bad', 'worst', 'awful', 'terrible', 'hate', 'hated', 'disappoint', 'poor'}
    
    word_scores = {}
    for w in set(words):
        score = 0.0
        if w in positive_words:
            score = 0.3
        elif w in negative_words:
            score = 0.5
        else:
            score = 0.1
        word_scores[w] = score
    
    sorted_words = sorted(word_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    return [(word, score) for word, score in sorted_words]
    
    # Sort by score descending
    sorted_words = sorted(word_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    
    return {
        'review': review_text,
        'prediction': int(pred),
        'confidence': float(confidence),
        'suspicious_words': sorted_words
    }


def highlight_review(review_text, suspicious_words, highlight_class='suspicious'):
    """
    Highlight suspicious words in review text with HTML span tags.
    
    Args:
        review_text: original review
        suspicious_words: list of (word, score) tuples
        highlight_class: CSS class to apply
    
    Returns:
        str: HTML with highlighted words
    """
    if not review_text:
        return review_text
    
    word_set = {w for w, _ in suspicious_words}
    if not word_set:
        return review_text
    
    # Case-insensitive word replacement
    pattern = r'\b(' + '|'.join(re.escape(w) for w in word_set) + r')\b'
    
    def replacer(match):
        word = match.group(0)
        return f'<span class="{highlight_class}">{word}</span>'
    
    highlighted = re.sub(pattern, replacer, review_text, flags=re.IGNORECASE)
    return highlighted
