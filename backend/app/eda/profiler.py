import pandas as pd
import numpy as np
from typing import Any


class DataProfiler:
    """Automatic data profiling — generates a complete statistical profile of a dataset (§4.1 & §4.2)."""

    def __init__(self, file_path: str, file_type: str):
        self.file_path = file_path
        self.file_type = file_type
        self._df: pd.DataFrame | None = None

    def load_dataframe(self) -> pd.DataFrame:
        if self._df is not None:
            return self._df

        loaders = {
            "csv": lambda: pd.read_csv(self.file_path),
            "xlsx": lambda: pd.read_excel(self.file_path),
            "xls": lambda: pd.read_excel(self.file_path),
            "json": lambda: pd.read_json(self.file_path),
            "parquet": lambda: pd.read_parquet(self.file_path),
        }
        loader = loaders.get(self.file_type)
        if not loader:
            raise ValueError(f"Unsupported file type: {self.file_type}")

        self._df = loader()
        return self._df

    def detect_column_types(self, df: pd.DataFrame) -> dict[str, str]:
        """Detect semantic type for each column: numeric, categorical, datetime, text, identifier."""
        types = {}
        for col in df.columns:
            series = df[col].dropna()
            if len(series) == 0:
                types[col] = "empty"
                continue

            # Check datetime
            if pd.api.types.is_datetime64_any_dtype(series):
                types[col] = "datetime"
                continue

            # Try parsing as date
            if series.dtype == object:
                try:
                    pd.to_datetime(series.head(50), infer_datetime_format=True)
                    types[col] = "datetime"
                    continue
                except (ValueError, TypeError):
                    pass

            # Numeric
            if pd.api.types.is_numeric_dtype(series):
                unique_ratio = series.nunique() / len(series)
                if unique_ratio > 0.9 and series.nunique() > 20:
                    types[col] = "identifier" if series.nunique() == len(series) else "numeric"
                elif series.nunique() <= 20:
                    types[col] = "categorical"
                else:
                    types[col] = "numeric"
                continue

            # Text vs categorical
            nunique = series.nunique()
            avg_len = series.astype(str).str.len().mean()
            if nunique / len(series) > 0.8 and avg_len > 50:
                types[col] = "text"
            elif nunique <= 50 or nunique / len(series) < 0.05:
                types[col] = "categorical"
            elif nunique == len(series):
                types[col] = "identifier"
            else:
                types[col] = "text"

        return types

    def profile_column(self, series: pd.Series, col_type: str) -> dict[str, Any]:
        """Generate detailed stats for a single column."""
        profile: dict[str, Any] = {
            "type": col_type,
            "count": int(len(series)),
            "missing": int(series.isna().sum()),
            "missing_pct": round(series.isna().mean() * 100, 2),
            "unique": int(series.nunique()),
        }

        non_null = series.dropna()
        if len(non_null) == 0:
            return profile

        if col_type == "numeric":
            profile.update({
                "mean": round(float(non_null.mean()), 4),
                "std": round(float(non_null.std()), 4),
                "min": float(non_null.min()),
                "q25": float(non_null.quantile(0.25)),
                "median": float(non_null.median()),
                "q75": float(non_null.quantile(0.75)),
                "max": float(non_null.max()),
                "skewness": round(float(non_null.skew()), 4),
                "kurtosis": round(float(non_null.kurtosis()), 4),
                "zeros": int((non_null == 0).sum()),
                "negative": int((non_null < 0).sum()),
            })
            # Outliers via IQR
            q1, q3 = non_null.quantile(0.25), non_null.quantile(0.75)
            iqr = q3 - q1
            outliers = ((non_null < q1 - 1.5 * iqr) | (non_null > q3 + 1.5 * iqr)).sum()
            profile["outliers"] = int(outliers)
            profile["outliers_pct"] = round(outliers / len(non_null) * 100, 2)

        elif col_type == "categorical":
            value_counts = non_null.value_counts()
            profile["top_values"] = value_counts.head(10).to_dict()
            profile["bottom_values"] = value_counts.tail(5).to_dict()

        elif col_type == "datetime":
            try:
                dates = pd.to_datetime(non_null)
                profile["min_date"] = str(dates.min())
                profile["max_date"] = str(dates.max())
                profile["range_days"] = int((dates.max() - dates.min()).days)
            except Exception:
                pass

        elif col_type == "text":
            lengths = non_null.astype(str).str.len()
            profile["avg_length"] = round(float(lengths.mean()), 1)
            profile["max_length"] = int(lengths.max())
            profile["min_length"] = int(lengths.min())

        return profile

    def compute_correlations(self, df: pd.DataFrame) -> dict | None:
        """Compute correlation matrix for numeric columns."""
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) < 2:
            return None

        corr = df[numeric_cols].corr().round(4)

        # Find strong correlations (|r| > 0.7, excluding self)
        strong = []
        for i in range(len(corr.columns)):
            for j in range(i + 1, len(corr.columns)):
                r = corr.iloc[i, j]
                if abs(r) > 0.7:
                    strong.append({
                        "col1": corr.columns[i],
                        "col2": corr.columns[j],
                        "correlation": float(r),
                    })

        return {
            "matrix": corr.to_dict(),
            "strong_correlations": sorted(strong, key=lambda x: abs(x["correlation"]), reverse=True),
        }

    def detect_duplicates(self, df: pd.DataFrame) -> dict:
        """Detect duplicate rows."""
        n_dupes = int(df.duplicated().sum())
        return {
            "duplicate_rows": n_dupes,
            "duplicate_pct": round(n_dupes / len(df) * 100, 2) if len(df) > 0 else 0,
        }

    def suggest_joins(self, df: pd.DataFrame, column_types: dict) -> list[dict]:
        """Suggest potential join keys based on column types and names."""
        suggestions = []
        id_cols = [col for col, t in column_types.items() if t == "identifier"]
        for col in id_cols:
            suggestions.append({
                "column": col,
                "reason": f"Colonne identifiant unique ({df[col].nunique()} valeurs uniques)",
                "type": "primary_key_candidate",
            })

        # Common join patterns
        common_keys = ["id", "email", "client_id", "customer_id", "user_id", "product_id", "order_id"]
        for col in df.columns:
            if col.lower().replace(" ", "_") in common_keys:
                suggestions.append({
                    "column": col,
                    "reason": f"Nom de colonne suggestif d'une cle de jointure",
                    "type": "foreign_key_candidate",
                })

        return suggestions

    def run_full_profile(self) -> dict[str, Any]:
        """Run the complete profiling pipeline."""
        df = self.load_dataframe()
        column_types = self.detect_column_types(df)

        profiling_summary = {}
        for col in df.columns:
            profiling_summary[col] = self.profile_column(df[col], column_types.get(col, "unknown"))

        correlations = self.compute_correlations(df)
        duplicates = self.detect_duplicates(df)
        join_suggestions = self.suggest_joins(df, column_types)

        return {
            "row_count": len(df),
            "column_count": len(df.columns),
            "column_types": column_types,
            "profiling_summary": profiling_summary,
            "correlations": correlations,
            "duplicates": duplicates,
            "join_suggestions": join_suggestions,
            "quality_score": self._compute_quality_score(df, profiling_summary, duplicates),
        }

    def _compute_quality_score(self, df: pd.DataFrame, profiling: dict, duplicates: dict) -> dict:
        """Compute data quality score (0-100) based on completeness, consistency, uniqueness, validity."""
        # Completeness: % of non-null values
        completeness = round((1 - df.isna().mean().mean()) * 100, 1)

        # Uniqueness: inverse of duplicate rate
        uniqueness = round(100 - duplicates["duplicate_pct"], 1)

        # Validity: % of columns with reasonable distributions (no 100% single value, etc.)
        valid_cols = 0
        for col, stats in profiling.items():
            if stats.get("unique", 0) > 1:
                valid_cols += 1
        validity = round(valid_cols / max(len(profiling), 1) * 100, 1)

        # Consistency: based on outlier rates for numeric cols
        outlier_rates = []
        for col, stats in profiling.items():
            if "outliers_pct" in stats:
                outlier_rates.append(stats["outliers_pct"])
        consistency = round(100 - (np.mean(outlier_rates) if outlier_rates else 0), 1)

        overall = round(np.mean([completeness, uniqueness, validity, consistency]), 1)

        return {
            "overall": overall,
            "completeness": completeness,
            "uniqueness": uniqueness,
            "validity": validity,
            "consistency": consistency,
        }
