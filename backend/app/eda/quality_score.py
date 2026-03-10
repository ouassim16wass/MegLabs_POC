import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone
from typing import Any


class DataQualityAnalyzer:
    """Comprehensive data quality scoring and diagnosis (§4.2 + Data Science layer)."""

    def __init__(self, df: pd.DataFrame):
        self.df = df

    def score_completeness(self) -> dict[str, Any]:
        """Percentage of non-null values per column and overall."""
        per_column = {}
        for col in self.df.columns:
            missing = self.df[col].isna().sum()
            total = len(self.df)
            pct = round((1 - missing / total) * 100, 1) if total > 0 else 0
            per_column[col] = {"missing": int(missing), "completeness_pct": pct}

        overall = round((1 - self.df.isna().mean().mean()) * 100, 1)
        return {"overall": overall, "per_column": per_column}

    def score_uniqueness(self) -> dict[str, Any]:
        """Duplicate row detection and uniqueness per column."""
        n_dupes = int(self.df.duplicated().sum())
        overall = round((1 - n_dupes / max(len(self.df), 1)) * 100, 1)

        per_column = {}
        for col in self.df.columns:
            nunique = self.df[col].nunique()
            per_column[col] = {
                "unique_values": int(nunique),
                "uniqueness_ratio": round(nunique / max(len(self.df), 1) * 100, 2),
            }

        return {"overall": overall, "duplicate_rows": n_dupes, "per_column": per_column}

    def score_validity(self) -> dict[str, Any]:
        """Check data validity: reasonable ranges, consistent formats."""
        issues = []
        valid_cols = 0

        for col in self.df.columns:
            col_issues = []
            series = self.df[col].dropna()

            if len(series) == 0:
                issues.append({"column": col, "issue": "Colonne entierement vide"})
                continue

            # Single value columns
            if series.nunique() == 1:
                col_issues.append("Colonne avec une seule valeur (constante)")

            # Numeric: check for suspicious values
            if pd.api.types.is_numeric_dtype(series):
                if (series == 0).mean() > 0.9:
                    col_issues.append("Plus de 90% de zeros")
                if series.min() < -1e15 or series.max() > 1e15:
                    col_issues.append("Valeurs extremes suspectes")

            # Dates: check for future dates or very old dates
            if pd.api.types.is_datetime64_any_dtype(series):
                now = pd.Timestamp.now(tz=timezone.utc).tz_localize(None)
                future = (series > now).sum()
                if future > 0:
                    col_issues.append(f"{future} dates dans le futur")
                old = (series < pd.Timestamp("1900-01-01")).sum()
                if old > 0:
                    col_issues.append(f"{old} dates avant 1900")

            if col_issues:
                issues.extend([{"column": col, "issue": i} for i in col_issues])
            else:
                valid_cols += 1

        overall = round(valid_cols / max(len(self.df.columns), 1) * 100, 1)
        return {"overall": overall, "issues": issues}

    def score_consistency(self) -> dict[str, Any]:
        """Check consistency: mixed types, format inconsistencies."""
        issues = []

        for col in self.df.columns:
            series = self.df[col].dropna()
            if len(series) == 0:
                continue

            # Mixed types in object columns
            if series.dtype == object:
                types = series.apply(type).value_counts()
                if len(types) > 1:
                    issues.append({
                        "column": col,
                        "issue": f"Types melanges: {dict(types.head(3))}",
                    })

                # Inconsistent casing for categorical-like columns
                if series.nunique() < 50:
                    lower_unique = series.str.lower().nunique()
                    if lower_unique < series.nunique():
                        issues.append({
                            "column": col,
                            "issue": f"Casse inconsistante ({series.nunique()} valeurs -> {lower_unique} apres normalisation)",
                        })

        # Outlier rates for numeric
        outlier_rates = []
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            q1, q3 = self.df[col].quantile(0.25), self.df[col].quantile(0.75)
            iqr = q3 - q1
            if iqr > 0:
                outlier_rate = ((self.df[col] < q1 - 1.5 * iqr) | (self.df[col] > q3 + 1.5 * iqr)).mean()
                outlier_rates.append(outlier_rate)

        consistency_from_outliers = round(100 - (np.mean(outlier_rates) * 100 if outlier_rates else 0), 1)
        overall = consistency_from_outliers

        return {"overall": overall, "issues": issues}

    def generate_full_report(self) -> dict[str, Any]:
        """Generate the complete data quality report with overall score."""
        completeness = self.score_completeness()
        uniqueness = self.score_uniqueness()
        validity = self.score_validity()
        consistency = self.score_consistency()

        overall = round(np.mean([
            completeness["overall"],
            uniqueness["overall"],
            validity["overall"],
            consistency["overall"],
        ]), 1)

        # Impact assessment
        impacts = []
        if completeness["overall"] < 80:
            impacts.append("Les valeurs manquantes reduisent significativement la fiabilite des analyses. Corriger les colonnes critiques ameliorerait les resultats.")
        if uniqueness["overall"] < 95:
            impacts.append("Des doublons sont presents et peuvent biaiser les statistiques agregees.")
        if validity["issues"]:
            impacts.append(f"{len(validity['issues'])} problemes de validite detectes qui necessitent une verification manuelle.")
        if consistency["issues"]:
            impacts.append(f"{len(consistency['issues'])} inconsistances detectees qui peuvent affecter les analyses croisees.")

        return {
            "overall_score": overall,
            "completeness": completeness,
            "uniqueness": uniqueness,
            "validity": validity,
            "consistency": consistency,
            "impact_assessment": impacts,
            "recommendation": self._get_recommendation(overall),
        }

    def _get_recommendation(self, score: float) -> str:
        if score >= 90:
            return "Excellente qualite de donnees. Les analyses et modeles ML seront fiables."
        elif score >= 75:
            return "Bonne qualite. Quelques corrections mineures recommandees avant la modelisation ML."
        elif score >= 60:
            return "Qualite moderee. Un nettoyage est recommande avant toute analyse avancee ou ML."
        else:
            return "Qualite insuffisante. Un nettoyage approfondi est necessaire avant utilisation."
