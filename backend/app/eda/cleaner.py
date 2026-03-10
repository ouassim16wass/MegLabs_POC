import pandas as pd
import numpy as np
from typing import Any


class DataCleaner:
    """Automatic data cleaning with audit trail (§4.2 Agent Nettoyeur)."""

    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
        self.audit_trail: list[dict[str, Any]] = []

    def _log(self, action: str, details: str, affected_rows: int = 0, affected_cols: list[str] | None = None):
        self.audit_trail.append({
            "action": action,
            "details": details,
            "affected_rows": affected_rows,
            "affected_columns": affected_cols or [],
        })

    def fix_missing_values(self, strategy: str = "auto") -> "DataCleaner":
        """Impute missing values intelligently based on column type."""
        for col in self.df.columns:
            missing = self.df[col].isna().sum()
            if missing == 0:
                continue

            if pd.api.types.is_numeric_dtype(self.df[col]):
                if self.df[col].skew() > 1:
                    fill_val = self.df[col].median()
                    method = "median (distribution asymetrique)"
                else:
                    fill_val = self.df[col].mean()
                    method = "moyenne"
                self.df[col] = self.df[col].fillna(fill_val)
            elif pd.api.types.is_datetime64_any_dtype(self.df[col]):
                self.df[col] = self.df[col].ffill()
                method = "forward fill (temporel)"
            else:
                mode = self.df[col].mode()
                if len(mode) > 0:
                    self.df[col] = self.df[col].fillna(mode[0])
                    method = f"mode ('{mode[0]}')"
                else:
                    self.df[col] = self.df[col].fillna("Unknown")
                    method = "valeur par defaut 'Unknown'"

            self._log("imputation", f"Colonne '{col}': {missing} valeurs manquantes remplies par {method}", missing, [col])

        return self

    def remove_duplicates(self) -> "DataCleaner":
        """Remove duplicate rows."""
        n_before = len(self.df)
        self.df = self.df.drop_duplicates()
        n_removed = n_before - len(self.df)
        if n_removed > 0:
            self._log("deduplication", f"{n_removed} lignes dupliquees supprimees", n_removed)
        return self

    def normalize_text(self, columns: list[str] | None = None) -> "DataCleaner":
        """Standardize text columns: strip whitespace, normalize case for categorical."""
        text_cols = columns or [col for col in self.df.columns if self.df[col].dtype == object]
        for col in text_cols:
            original = self.df[col].copy()
            self.df[col] = self.df[col].astype(str).str.strip()

            # For low-cardinality columns, normalize case (title case)
            if self.df[col].nunique() < 50:
                self.df[col] = self.df[col].str.title()

            changed = (original.astype(str) != self.df[col]).sum()
            if changed > 0:
                self._log("normalisation_texte", f"Colonne '{col}': {changed} valeurs normalisees", changed, [col])

        return self

    def handle_outliers(self, method: str = "flag", threshold: float = 1.5) -> "DataCleaner":
        """Detect and handle outliers in numeric columns using IQR method."""
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns
        for col in numeric_cols:
            q1 = self.df[col].quantile(0.25)
            q3 = self.df[col].quantile(0.75)
            iqr = q3 - q1
            lower = q1 - threshold * iqr
            upper = q3 + threshold * iqr
            outliers_mask = (self.df[col] < lower) | (self.df[col] > upper)
            n_outliers = outliers_mask.sum()

            if n_outliers == 0:
                continue

            if method == "flag":
                self.df[f"{col}_is_outlier"] = outliers_mask
                self._log("flag_outliers", f"Colonne '{col}': {n_outliers} outliers identifies (IQR x{threshold})", n_outliers, [col])
            elif method == "clip":
                self.df[col] = self.df[col].clip(lower, upper)
                self._log("clip_outliers", f"Colonne '{col}': {n_outliers} outliers ajustes aux bornes [{lower:.2f}, {upper:.2f}]", n_outliers, [col])
            elif method == "remove":
                self.df = self.df[~outliers_mask]
                self._log("remove_outliers", f"Colonne '{col}': {n_outliers} lignes avec outliers supprimees", n_outliers, [col])

        return self

    def normalize_dates(self) -> "DataCleaner":
        """Try to parse and normalize date columns."""
        for col in self.df.columns:
            if self.df[col].dtype == object:
                try:
                    parsed = pd.to_datetime(self.df[col].head(20), infer_datetime_format=True)
                    if parsed.notna().all():
                        self.df[col] = pd.to_datetime(self.df[col], infer_datetime_format=True)
                        self._log("normalisation_dates", f"Colonne '{col}' convertie en datetime", len(self.df), [col])
                except (ValueError, TypeError):
                    pass
        return self

    def run_auto_clean(self) -> dict[str, Any]:
        """Run the full auto-cleaning pipeline."""
        self.normalize_dates()
        self.remove_duplicates()
        self.fix_missing_values()
        self.normalize_text()
        self.handle_outliers(method="flag")

        return {
            "cleaned_df": self.df,
            "audit_trail": self.audit_trail,
            "rows_before": len(self.df) + sum(a["affected_rows"] for a in self.audit_trail if "supprim" in a["details"]),
            "rows_after": len(self.df),
            "actions_count": len(self.audit_trail),
        }
