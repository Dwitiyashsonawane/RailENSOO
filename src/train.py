"""
train.py
Trains the XGBoost risk classification model for RailENSO,
evaluates on test split, logs metrics, generates figures, and saves artifacts.
"""

import json
import os
import sys

# Ensure project root is in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score
)
from xgboost import XGBClassifier

from src.data_loader import load_model_dataset
from src.feature_engineering import extract_features, fit_scaler, get_feature_columns, transform_features
from src.preprocessing import clean_dataset, encode_target, INV_LABEL_MAPPING, split_data

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "models")
OUTPUTS_DIR = os.path.join(BASE_DIR, "outputs")
FIGURES_DIR = os.path.join(OUTPUTS_DIR, "figures")
METRICS_DIR = os.path.join(OUTPUTS_DIR, "metrics")

os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(FIGURES_DIR, exist_ok=True)
os.makedirs(METRICS_DIR, exist_ok=True)

def train_model():
    print("=" * 60)
    print("RailENSO - Training XGBoost Infrastructure Risk Model")
    print("=" * 60)

    # 1. Load dataset
    df = load_model_dataset()
    print(f"Loaded dataset: {len(df)} records")
    df_clean = clean_dataset(df)

    # 2. Extract features and target
    X = extract_features(df_clean)
    y_raw = df_clean["risk_level"]
    y = encode_target(y_raw)
    feature_cols = get_feature_columns()

    print(f"Features ({len(feature_cols)}): {feature_cols}")
    print(f"Target distribution:\n{y_raw.value_counts()}")

    # 3. Split data (Train: 65%, Validation: 15%, Test: 20%)
    X_train, X_val, X_test, y_train, y_val, y_test = split_data(X, y, test_size=0.20, val_size=0.15, random_state=42)
    print(f"Splits -> Train: {len(X_train)}, Val: {len(X_val)}, Test: {len(X_test)}")

    # 4. Fit scaler
    scaler = fit_scaler(X_train)
    X_train_scaled = transform_features(X_train, scaler)
    X_val_scaled = transform_features(X_val, scaler)
    X_test_scaled = transform_features(X_test, scaler)

    # 5. Initialize & Train XGBoost Classifier
    # Hyperparameters tuned for robust multi-class probability estimation and tree explainability
    xgb_model = XGBClassifier(
        n_estimators=120,
        max_depth=4,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        eval_metric="mlogloss",
        objective="multi:softprob",
        num_class=3
    )

    print("Fitting XGBClassifier...")
    xgb_model.fit(
        X_train,
        y_train,
        eval_set=[(X_val, y_val)],
        verbose=False
    )

    # 6. Evaluate on Test Set
    y_pred = xgb_model.predict(X_test)
    y_prob = xgb_model.predict_proba(X_test)

    acc = float(accuracy_score(y_test, y_pred))
    prec = float(precision_score(y_test, y_pred, average="weighted", zero_division=0))
    rec = float(recall_score(y_test, y_pred, average="weighted", zero_division=0))
    f1 = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))
    cm = confusion_matrix(y_test, y_pred).tolist()

    report = classification_report(
        y_test, y_pred, 
        target_names=[INV_LABEL_MAPPING[i] for i in range(3)],
        output_dict=True,
        zero_division=0
    )

    print("\n" + "-" * 40)
    print("Test Set Performance Metrics:")
    print(f"Accuracy:  {acc:.4f}")
    print(f"Precision: {prec:.4f}")
    print(f"Recall:    {rec:.4f}")
    print(f"F1 Score:  {f1:.4f}")
    print("-" * 40)

    # 7. Save Evaluation Metrics
    metrics_data = {
        "model_type": "XGBoost Classifier (multi:softprob)",
        "accuracy": round(acc, 4),
        "precision_weighted": round(prec, 4),
        "recall_weighted": round(rec, 4),
        "f1_weighted": round(f1, 4),
        "confusion_matrix": cm,
        "classes": ["LOW", "MEDIUM", "HIGH"],
        "classification_report": report,
        "data_notice": "Prototype / demonstration model metrics — trained on physics-grounded synthetic baseline dataset"
    }

    metrics_path = os.path.join(METRICS_DIR, "evaluation_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(metrics_data, f, indent=2)
    print(f"Saved metrics: {metrics_path}")

    # 8. Plot & Save Confusion Matrix
    fig, ax = plt.subplots(figsize=(6, 5))
    cm_arr = np.array(cm)
    im = ax.imshow(cm_arr, interpolation="nearest", cmap="Blues")
    ax.figure.colorbar(im, ax=ax)
    classes = ["LOW", "MEDIUM", "HIGH"]
    ax.set(
        xticks=np.arange(cm_arr.shape[1]),
        yticks=np.arange(cm_arr.shape[0]),
        xticklabels=classes,
        yticklabels=classes,
        title="RailENSO Risk Model Confusion Matrix\n(Prototype Demonstration)",
        ylabel="True Label",
        xlabel="Predicted Label"
    )
    plt.setp(ax.get_xticklabels(), rotation=0, ha="center")
    thresh = cm_arr.max() / 2.0
    for i in range(cm_arr.shape[0]):
        for j in range(cm_arr.shape[1]):
            ax.text(j, i, format(cm_arr[i, j], "d"),
                    ha="center", va="center",
                    color="white" if cm_arr[i, j] > thresh else "black")
    fig.tight_layout()
    cm_fig_path = os.path.join(FIGURES_DIR, "confusion_matrix.png")
    fig.savefig(cm_fig_path, dpi=200)
    plt.close(fig)
    print(f"Saved confusion matrix figure: {cm_fig_path}")

    # 9. Plot Feature Importances
    importances = xgb_model.feature_importances_
    sorted_idx = np.argsort(importances)
    fig_feat, ax_feat = plt.subplots(figsize=(8, 6))
    ax_feat.barh(range(len(sorted_idx)), importances[sorted_idx], align="center", color="#1f77b4")
    ax_feat.set_yticks(range(len(sorted_idx)))
    ax_feat.set_yticklabels([feature_cols[i] for i in sorted_idx])
    ax_feat.set_xlabel("Relative Importance (Gain)")
    ax_feat.set_title("XGBoost Risk Driver Importance (Central India Pilot)")
    fig_feat.tight_layout()
    feat_fig_path = os.path.join(FIGURES_DIR, "feature_importance.png")
    fig_feat.savefig(feat_fig_path, dpi=200)
    plt.close(fig_feat)
    print(f"Saved feature importance figure: {feat_fig_path}")

    # 10. Persist Model and Pipeline Components
    model_path = os.path.join(MODELS_DIR, "risk_model.pkl")
    scaler_path = os.path.join(MODELS_DIR, "scaler.pkl")
    feat_path = os.path.join(MODELS_DIR, "feature_columns.pkl")

    joblib.dump(xgb_model, model_path)
    joblib.dump(scaler, scaler_path)
    joblib.dump(feature_cols, feat_path)

    print(f"Saved model: {model_path}")
    print(f"Saved scaler: {scaler_path}")
    print(f"Saved feature columns: {feat_path}")
    print("=" * 60)
    print("Model Training & Evaluation completed successfully!")
    print("=" * 60)

if __name__ == "__main__":
    train_model()
