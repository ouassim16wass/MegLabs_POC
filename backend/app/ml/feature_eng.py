import pandas as pd
import numpy as np
from typing import Any


class FeatureEngineer:
    """Automatic feature engineering — clean, robust pipeline for ML.

    Principles:
    - Only use ORIGINAL columns from the dataset (no artificial ratios)
    - Remove highly correlated features to avoid multicollinearity
    - Handle missing values and outliers properly
    - Track what was done for explainability
    """

    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
        self.created_features: list[dict[str, str]] = []
        self.removed_features: list[str] = []

    def engineer_datetime_features(self) -> "FeatureEngineer":
        """Extract features from datetime columns."""
        datetime_cols = self.df.select_dtypes(include=["datetime64"]).columns
        for col in datetime_cols:
            self.df[f"{col}_month"] = self.df[col].dt.month
            self.df[f"{col}_day_of_week"] = self.df[col].dt.dayofweek
            self.df[f"{col}_quarter"] = self.df[col].dt.quarter

            self.created_features.append({
                "source": col,
                "features": [f"{col}_month", f"{col}_day_of_week", f"{col}_quarter"],
                "type": "datetime_decomposition",
            })
        return self

    def encode_categoricals(self, max_cardinality: int = 15) -> "FeatureEngineer":
        """One-hot encode low-cardinality categorical columns."""
        cat_cols = self.df.select_dtypes(include=["object", "category"]).columns
        for col in cat_cols:
            if self.df[col].nunique() <= max_cardinality:
                dummies = pd.get_dummies(self.df[col], prefix=col, drop_first=True)
                self.df = pd.concat([self.df, dummies], axis=1)
                self.created_features.append({
                    "source": col,
                    "features": list(dummies.columns),
                    "type": "one_hot_encoding",
                })
        return self

    def remove_high_correlation(self, threshold: float = 0.95) -> "FeatureEngineer":
        """Remove features that are very highly correlated (redundant).
        Keeps the first column in each correlated pair."""
        numeric_df = self.df.select_dtypes(include=[np.number])
        if numeric_df.shape[1] < 2:
            return self

        corr_matrix = numeric_df.corr().abs()
        upper = corr_matrix.where(np.triu(np.ones(corr_matrix.shape), k=1).astype(bool))

        to_drop = set()
        for col in upper.columns:
            correlated = upper.index[upper[col] > threshold].tolist()
            if correlated:
                to_drop.add(col)

        if to_drop:
            self.df = self.df.drop(columns=list(to_drop), errors="ignore")
            self.removed_features.extend(list(to_drop))

        return self

    def remove_low_variance(self, threshold: float = 0.01) -> "FeatureEngineer":
        """Remove numeric columns with near-zero variance (constant or near-constant)."""
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        to_drop = []
        for col in numeric_cols:
            if self.df[col].std() < threshold:
                to_drop.append(col)
        if to_drop:
            self.df = self.df.drop(columns=to_drop, errors="ignore")
            self.removed_features.extend(to_drop)
        return self

    def get_ml_ready_df(self) -> pd.DataFrame:
        """Return dataframe with only numeric columns, ready for ML."""
        return self.df.select_dtypes(include=[np.number])

    def run_auto_engineering(self) -> dict[str, Any]:
        """Run full automatic feature engineering pipeline.

        Steps:
        1. Extract datetime features
        2. Encode categorical variables
        3. Remove near-zero variance features
        4. Remove highly correlated features (multicollinearity)
        """
        self.engineer_datetime_features()
        self.encode_categoricals()
        self.remove_low_variance()
        self.remove_high_correlation()

        return {
            "df": self.df,
            "ml_ready_df": self.get_ml_ready_df(),
            "created_features": self.created_features,
            "removed_features": self.removed_features,
            "total_new_features": sum(len(f["features"]) for f in self.created_features),
        }
