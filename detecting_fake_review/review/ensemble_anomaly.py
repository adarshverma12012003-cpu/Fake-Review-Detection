"""
Proposal C: Ensemble + One-Class Anomaly Detector
===================================================

Combines multiple supervised classifiers (LogisticRegression, RandomForest, SVM)
with a One-Class SVM anomaly detector to catch novel fake patterns.

Architecture:
1. Multiple base classifiers vote on predictions (ensemble voting)
2. One-Class SVM identifies anomalous reviews (novel patterns)
3. If high ensemble confidence AND normal pattern → likely genuine
4. If low ensemble confidence OR anomalous pattern → flag as suspicious
5. Hybrid decision combines supervised + unsupervised signals
"""

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.utils.validation import check_is_fitted
from sklearn.svm import SVC, OneClassSVM
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline, FeatureUnion


class EnsembleAnomalyClassifier(BaseEstimator, ClassifierMixin):
    """
    Hybrid classifier combining ensemble voting with one-class anomaly detection.
    
    Strategy:
    - If One-Class SVM scores review as normal AND ensemble is confident → genuine
    - If One-Class SVM scores review as anomalous OR ensemble lacks confidence → fake
    """
    
    def __init__(self, 
                 base_models=None, 
                 anomaly_threshold=-0.5,
                 ensemble_confidence_threshold=0.6,
                 anomaly_weight=0.3):
        """
        Parameters
        ----------
        base_models : list of tuples, optional
            List of (name, classifier) tuples for ensemble. If None, uses defaults.
        anomaly_threshold : float
            One-Class SVM decision boundary. Scores < this are anomalies.
        ensemble_confidence_threshold : float
            Min confidence from ensemble voting to trust ensemble decision.
        anomaly_weight : float
            Weight of anomaly signal in hybrid decision (0.0-1.0).
        """
        self.base_models = base_models
        self.anomaly_threshold = anomaly_threshold
        self.ensemble_confidence_threshold = ensemble_confidence_threshold
        self.anomaly_weight = anomaly_weight
        
        self.ensemble_ = None
        self.one_class_svm_ = None
        self.scaler_ = None
        
    def _build_default_ensemble(self):
        """Build default ensemble of 3 diverse classifiers."""
        return [
            ('lr', LogisticRegression(max_iter=2000, solver='lbfgs', class_weight='balanced')),
            ('rf', RandomForestClassifier(n_estimators=100, max_depth=15, random_state=42, n_jobs=1)),
            ('svm', SVC(kernel='rbf', probability=True, class_weight='balanced', random_state=42))
        ]
    
    def fit(self, X, y):
        """
        Fit ensemble classifiers and one-class SVM.
        
        Parameters
        ----------
        X : array-like of shape (n_samples, n_features)
        y : array-like of shape (n_samples,)
            Binary labels (0=genuine, 1=fake)
        
        Returns
        -------
        self
        """
        from scipy.sparse import issparse
        
        # Build ensemble if not provided
        if self.base_models is None:
            self.ensemble_models_ = self._build_default_ensemble()
        else:
            self.ensemble_models_ = self.base_models
        
        # Fit each base classifier
        for name, clf in self.ensemble_models_:
            clf.fit(X, y)
        
        # Fit one-class SVM on genuine reviews (class 0)
        # One-class learns "normal" patterns from genuine reviews
        X_genuine = X[y == 0]
        
        # Get number of samples (handle sparse matrices)
        n_genuine = X_genuine.shape[0] if hasattr(X_genuine, 'shape') else len(X_genuine)
        
        if n_genuine > 10:
            # Convert to dense for StandardScaler (it doesn't handle sparse well)
            X_genuine_dense = X_genuine.toarray() if issparse(X_genuine) else X_genuine
            
            # Scale features for SVM
            self.scaler_ = StandardScaler()
            X_scaled = self.scaler_.fit_transform(X_genuine_dense)
            
            # Train one-class SVM
            self.one_class_svm_ = OneClassSVM(kernel='rbf', nu=0.05, gamma='auto')
            self.one_class_svm_.fit(X_scaled)
        
        self.n_features_in_ = X.shape[1]
        self.is_sparse_ = issparse(X)
        return self
    
    def predict(self, X):
        """
        Predict using hybrid ensemble + anomaly strategy.
        
        Returns predictions: 0=genuine, 1=fake
        """
        from scipy.sparse import issparse
        
        check_is_fitted(self)
        
        # Get ensemble votes
        ensemble_predictions = []
        for name, clf in self.ensemble_models_:
            ensemble_predictions.append(clf.predict(X))
        
        ensemble_predictions = np.array(ensemble_predictions)
        
        # Majority voting on fake class (1 = fake)
        fake_votes = np.sum(ensemble_predictions == 1, axis=0)
        ensemble_vote = (fake_votes > len(self.ensemble_models_) / 2).astype(int)
        
        # Get ensemble probabilities if available
        ensemble_proba = []
        for name, clf in self.ensemble_models_:
            if hasattr(clf, 'predict_proba'):
                proba = clf.predict_proba(X)[:, 1]  # Probability of class 1 (fake)
            elif hasattr(clf, 'decision_function'):
                proba = clf.decision_function(X)
                proba = (proba - proba.min()) / (proba.max() - proba.min() + 1e-8)
            else:
                proba = ensemble_vote.astype(float)
            ensemble_proba.append(proba)
        
        ensemble_proba = np.array(ensemble_proba)
        ensemble_confidence = np.abs(ensemble_proba.mean(axis=0) - 0.5) * 2  # 0 to 1
        
        # Get anomaly scores if one-class SVM is trained
        predictions = ensemble_vote.copy()
        
        if self.one_class_svm_ is not None:
            # Convert to dense if needed
            X_scaled_input = X.toarray() if issparse(X) else X
            X_scaled = self.scaler_.transform(X_scaled_input)
            anomaly_scores = self.one_class_svm_.decision_function(X_scaled)
            
            # Anomaly adjustment: if anomalous + low confidence → flag as fake
            is_anomalous = anomaly_scores < self.anomaly_threshold
            low_confidence = ensemble_confidence < self.ensemble_confidence_threshold
            
            # Hybrid decision: mark as fake if anomalous AND model unsure
            anomaly_mask = is_anomalous & low_confidence
            predictions[anomaly_mask] = 1
        
        return predictions
    
    def predict_proba(self, X):
        """
        Predict probabilities using ensemble averaging.
        
        Returns probabilities for both classes.
        """
        from scipy.sparse import issparse
        
        check_is_fitted(self)
        
        proba_list = []
        for name, clf in self.ensemble_models_:
            if hasattr(clf, 'predict_proba'):
                proba = clf.predict_proba(X)[:, 1]
            elif hasattr(clf, 'decision_function'):
                proba = clf.decision_function(X)
                proba = (proba - proba.min()) / (proba.max() - proba.min() + 1e-8)
            else:
                pred = clf.predict(X)
                proba = pred.astype(float)
            proba_list.append(proba)
        
        avg_proba_fake = np.mean(proba_list, axis=0)
        
        # Apply anomaly adjustment if available
        if self.one_class_svm_ is not None:
            # Convert to dense if needed
            X_scaled_input = X.toarray() if issparse(X) else X
            X_scaled = self.scaler_.transform(X_scaled_input)
            anomaly_scores = self.one_class_svm_.decision_function(X_scaled)
            is_anomalous = anomaly_scores < self.anomaly_threshold
            
            # Boost fake probability for anomalous reviews
            anomaly_boost = is_anomalous.astype(float) * self.anomaly_weight
            avg_proba_fake = avg_proba_fake + anomaly_boost
            avg_proba_fake = np.clip(avg_proba_fake, 0, 1)
        
        proba_genuine = 1 - avg_proba_fake
        return np.column_stack([proba_genuine, avg_proba_fake])
    
    def decision_function(self, X):
        """
        Return decision scores: positive = fake, negative = genuine
        """
        proba = self.predict_proba(X)
        return proba[:, 1] - proba[:, 0]


def build_ensemble_pipeline(use_embeddings=True):
    """
    Build complete pipeline with feature extraction + ensemble anomaly classifier.
    
    Parameters
    ----------
    use_embeddings : bool
        If True, includes transformer embeddings in feature union.
    
    Returns
    -------
    Pipeline
    """
    from .embeddings import TransformerEmbeddingExtractor
    from .feature_utils import TextStatsExtractor
    from sklearn.feature_extraction.text import TfidfVectorizer
    
    # Feature extraction: embeddings (optional) + TF-IDF + statistical features
    transformers = []
    
    if use_embeddings:
        transformers.append(('embeddings', TransformerEmbeddingExtractor(batch_size=32)))
    
    transformers.append(('tfidf', Pipeline([
        ('tfidf', TfidfVectorizer(max_features=100, ngram_range=(1, 2)))
    ])))
    
    transformers.append(('stats', TextStatsExtractor()))
    
    feature_union = FeatureUnion(transformer_list=transformers, n_jobs=1)
    
    # Ensemble + anomaly detection classifier
    classifier = EnsembleAnomalyClassifier(
        anomaly_threshold=-0.5,
        ensemble_confidence_threshold=0.6,
        anomaly_weight=0.3
    )
    
    return Pipeline([
        ('features', feature_union),
        ('classifier', classifier)
    ])


if __name__ == '__main__':
    # Quick test
    from sklearn.datasets import make_classification
    
    # Generate synthetic data
    X, y = make_classification(n_samples=100, n_features=20, n_informative=15,
                               n_redundant=5, random_state=42)
    
    # Build and test ensemble
    clf = EnsembleAnomalyClassifier()
    clf.fit(X, y)
    
    predictions = clf.predict(X)
    proba = clf.predict_proba(X)
    
    print(f"Predictions shape: {predictions.shape}")
    print(f"Probabilities shape: {proba.shape}")
    print(f"Sample predictions: {predictions[:5]}")
    print(f"Sample probabilities:\n{proba[:5]}")
