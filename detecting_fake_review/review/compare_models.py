"""Quick comparison of baseline vs embedding-enhanced models on a sample."""
import os
import joblib
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, roc_auc_score
from sklearn.pipeline import Pipeline, FeatureUnion

from review.feature_utils import TextStatsExtractor


def save_model(model, filename):
    path = os.path.join(os.path.dirname(__file__), filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump(model, path)
    print(f'Saved model to {path}')


def load_and_prep(path, max_rows=500):
    df = pd.read_csv(path)
    if 'review' not in df.columns or 'label' not in df.columns:
        raise ValueError('CSV must contain `review` and `label` columns')
    df['review'] = df['review'].astype(str).str.replace('\n', ' ').str.strip()
    df = df.drop_duplicates(subset=['review'])
    df = df[df['review'].str.len() > 0]
    df = df.sample(frac=1.0, random_state=42).reset_index(drop=True)
    if max_rows is not None and max_rows > 0:
        df = df.head(max_rows)
    return df


def build_baseline():
    """Baseline: TF-IDF + stats."""
    combined = FeatureUnion([
        ('tfidf', TfidfVectorizer(lowercase=True, stop_words='english', max_features=20000, ngram_range=(1, 2))),
        ('stats', Pipeline([('stats', TextStatsExtractor()), ('scale', StandardScaler())]))
    ], n_jobs=1)
    return Pipeline([('combined', combined), ('clf', LogisticRegression(max_iter=2000, solver='lbfgs', class_weight='balanced'))])


def build_embedding_enhanced():
    """Embedding-enhanced: embeddings + TF-IDF + stats."""
    try:
        from review.embeddings import TransformerEmbeddingExtractor
        combined = FeatureUnion([
            ('emb', TransformerEmbeddingExtractor(batch_size=16)),
            ('tfidf', TfidfVectorizer(lowercase=True, stop_words='english', max_features=20000, ngram_range=(1, 2))),
            ('stats', Pipeline([('stats', TextStatsExtractor()), ('scale', StandardScaler())]))
        ], n_jobs=1)
        return Pipeline([('combined', combined), ('clf', LogisticRegression(max_iter=2000, solver='lbfgs', class_weight='balanced'))])
    except Exception as e:
        print(f'Could not build embedding pipeline: {e}')
        return None


def evaluate(model, X_train, X_test, y_train, y_test, name='Model'):
    print(f'\n=== {name} ===')
    model.fit(X_train, y_train)
    preds = model.predict(X_test)
    probas = model.predict_proba(X_test)[:, 1] if hasattr(model, 'predict_proba') else None
    acc = accuracy_score(y_test, preds)
    print(f'Test accuracy: {acc:.4f}')
    if probas is not None:
        try:
            auc = roc_auc_score(y_test, probas)
            print(f'ROC AUC: {auc:.4f}')
        except:
            pass
    print('Classification report:')
    print(classification_report(y_test, preds, zero_division=0))


def main():
    df = load_and_prep('review/merged_public.csv', max_rows=500)
    X = df['review'].values
    y = df['label'].astype(int).values
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)

    # Baseline
    baseline = build_baseline()
    evaluate(baseline, X_train, X_test, y_train, y_test, 'Baseline (TF-IDF + Stats)')

    # Embedding-enhanced
    emb_model = build_embedding_enhanced()
    if emb_model:
        evaluate(emb_model, X_train, X_test, y_train, y_test, 'Embedding-Enhanced (Embeddings + TF-IDF + Stats)')
        save_model(emb_model, 'fake_review_model_emb.pkl')
        save_model(emb_model, 'model_enhanced_embeddings_+_tf-idf_+_stats.pkl')

    save_model(baseline, 'fake_review_model.pkl')
    save_model(baseline, 'model_baseline_tf-idf_+_stats.pkl')


if __name__ == '__main__':
    main()
