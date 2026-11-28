import os
from datetime import datetime
import joblib


class FeatureEngine:

    def __init__(self):
        # Load our feature layout blueprint we saved yesterday
        self.artifact_dir = "app/artifacts"
        self.feature_names = joblib.load(
            os.path.join(self.artifact_dir, "model_features.joblib")
        )

        # Simple risk database lookup for categorical locations
        self.location_risk_db = {
            "mumbai": 0.12,
            "vasai": 0.05,
            "new york": 0.45,
            "london": 0.22,
        }

    def preprocess_payload(self, payload: dict) -> list:
        """Transforms a raw JSON payload dictionary into an ordered ML vector."""

        # 1. Feature Extraction & Engineering
        amount = float(payload.get("amount", 0.0))

        # Check location risk (default to a moderate risk of 0.15 if unknown)
        loc = payload.get("location", "").lower()
        location_risk_score = self.location_risk_db.get(loc, 0.15)

        # Flag international transactions
        is_international = 1 if loc in ["new york", "london"] else 0

        # Simulate system-state variables (or pull from incoming data)
        failed_attempts_30m = int(payload.get("failed_attempts_30m", 0))

        # Calculate chronological feature from current time
        hour_of_day = datetime.now().hour

        # 2. Map values to the strict feature order expected by the model
        feature_map = {
            "amount": amount,
            "is_international": is_international,
            "failed_attempts_30m": failed_attempts_30m,
            "location_risk_score": location_risk_score,
            "hour_of_day": hour_of_day,
        }

        # Build final flat array based on the joblib layout
        final_vector = [feature_map[feat] for feat in self.feature_names]
        return [final_vector]  # Return nested list because Scikit-learn expects 2D array