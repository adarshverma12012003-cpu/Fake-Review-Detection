import re
import string
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin


class TextStatsExtractor(BaseEstimator, TransformerMixin):
    """Extract lightweight linguistic features from raw review text."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        rows = []
        for raw in X:
            text = str(raw or "")
            words = re.findall(r"\w+", text)
            char_count = len(text)
            word_count = len(words)
            avg_word_length = float(np.mean([len(w) for w in words])) if words else 0.0
            uppercase_ratio = sum(1 for c in text if c.isupper()) / max(1, char_count)
            exclamation_count = text.count('!')
            question_count = text.count('?')
            url_count = len(re.findall(r'https?://\S+', text))
            digit_ratio = sum(c.isdigit() for c in text) / max(1, char_count)
            punctuation_ratio = sum(1 for c in text if c in string.punctuation) / max(1, char_count)
            unique_word_ratio = len(set(w.lower() for w in words)) / max(1, word_count)
            positive_words = sum(1 for w in words if w.lower() in {
                'good', 'great', 'excellent', 'best', 'amazing', 'perfect', 'nice', 'love', 'loved', 'recommend'
            })
            negative_words = sum(1 for w in words if w.lower() in {
                'bad', 'worst', 'awful', 'terrible', 'hate', 'hated', 'disappoint', 'poor'
            })
            rows.append([
                char_count,
                word_count,
                avg_word_length,
                uppercase_ratio,
                punctuation_ratio,
                exclamation_count,
                question_count,
                url_count,
                digit_ratio,
                unique_word_ratio,
                positive_words,
                negative_words,
            ])

        return np.array(rows, dtype=float)
