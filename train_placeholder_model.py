import os
import joblib
import pandas as pd
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

# Define paths
ARTIFACT_DIR = "app/artifacts"
MODEL_PATH = os.path.join(ARTIFACT_DIR, "fraud_model.joblib")
COLUMNS_PATH = os.path.join(ARTIFACT_DIR, "model_features.joblib")


def generate_and_save_placeholder_model():
    # 1. Ensure artifact directory exists
    os.makedirs(ARTIFACT_DIR, exist_ok=True)

    print("🎲 Generating synthetic fraud data...")
    # Create a fake dataset: 1000 samples, 5 features representing transaction habits
    X, y = make_classification(
        n_samples=1000,
        n_features=5,
        n_informative=4,
        n_redundant=1,
        weights=[0.9, 0.1],  # 90% legitimate, 10% fraud to mimic real world
        random_state=42,
    )

    # Label our fake features so we know what they map to later
    feature_names = [
        "amount",
        "is_international",
        "failed_attempts_30m",
        "location_risk_score",
        "hour_of_day",
    ]
    X_df = pd.DataFrame(X, columns=feature_names)

    # Split into train/test sets
    X_train, X_test, y_train, y_test = train_test_split(
        X_df, y, test_size=0.2, random_state=42
    )

    print("🏋️ Training lightweight Random Forest classifier...")
    # Train a quick model
    model = RandomForestClassifier(n_estimators=10, random_state=42)
    model.fit(X_train, y_train)

    # Test accuracy quickly
    accuracy = model.score(X_test, y_test)
    print(f"📊 Model trained with Baseline Accuracy: {accuracy * 100:.2f}%")

    # 2. Serialize and save the model artifact
    print(f"💾 Saving model to {MODEL_PATH}...")
    joblib.dump(model, MODEL_PATH)

    # 3. Save the exact feature order so our API doesn't mix up columns
    print(f"💾 Saving feature blueprints to {COLUMNS_PATH}...")
    joblib.dump(feature_names, COLUMNS_PATH)

    print("🏁 Day 1 Artifacts generated successfully!")


if __name__ == "__main__":
    generate_and_save_placeholder_model()