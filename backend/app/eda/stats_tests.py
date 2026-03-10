import pandas as pd
import numpy as np
from scipy import stats
from typing import Any


class StatisticalTester:
    """Automated statistical tests — the data science backbone (§4.4 + Data Science layer)."""

    def __init__(self, df: pd.DataFrame):
        self.df = df

    def normality_test(self, column: str) -> dict[str, Any]:
        """Shapiro-Wilk test for normality."""
        series = self.df[column].dropna()
        if len(series) < 8:
            return {"test": "shapiro_wilk", "error": "Pas assez de donnees (min 8)"}

        # Shapiro-Wilk is limited to 5000 samples
        sample = series.sample(min(5000, len(series)), random_state=42)
        stat, p_value = stats.shapiro(sample)

        return {
            "test": "shapiro_wilk",
            "column": column,
            "statistic": round(float(stat), 6),
            "p_value": round(float(p_value), 6),
            "is_normal": p_value > 0.05,
            "interpretation": (
                f"La distribution de '{column}' est normale (p={p_value:.4f} > 0.05)."
                if p_value > 0.05
                else f"La distribution de '{column}' n'est PAS normale (p={p_value:.4f} < 0.05)."
            ),
        }

    def t_test_two_groups(self, column: str, group_column: str) -> dict[str, Any]:
        """Independent t-test or Mann-Whitney U between two groups."""
        groups = self.df[group_column].dropna().unique()
        if len(groups) != 2:
            return {"error": f"La colonne '{group_column}' doit avoir exactement 2 groupes (trouve: {len(groups)})"}

        g1 = self.df[self.df[group_column] == groups[0]][column].dropna()
        g2 = self.df[self.df[group_column] == groups[1]][column].dropna()

        # Check normality to choose test
        normal_g1 = stats.shapiro(g1.sample(min(5000, len(g1)), random_state=42))[1] > 0.05 if len(g1) >= 8 else False
        normal_g2 = stats.shapiro(g2.sample(min(5000, len(g2)), random_state=42))[1] > 0.05 if len(g2) >= 8 else False

        if normal_g1 and normal_g2:
            stat, p_value = stats.ttest_ind(g1, g2)
            test_name = "t_test_independant"
        else:
            stat, p_value = stats.mannwhitneyu(g1, g2, alternative="two-sided")
            test_name = "mann_whitney_u"

        diff = float(g1.mean() - g2.mean())
        significant = p_value < 0.05

        return {
            "test": test_name,
            "column": column,
            "group_column": group_column,
            "groups": {str(groups[0]): {"mean": round(float(g1.mean()), 4), "n": len(g1)}, str(groups[1]): {"mean": round(float(g2.mean()), 4), "n": len(g2)}},
            "difference": round(diff, 4),
            "statistic": round(float(stat), 6),
            "p_value": round(float(p_value), 6),
            "significant": significant,
            "interpretation": (
                f"La difference entre '{groups[0]}' et '{groups[1]}' est statistiquement significative (p={p_value:.4f}). "
                f"Difference moyenne: {diff:.2f}."
                if significant
                else f"Pas de difference significative entre '{groups[0]}' et '{groups[1]}' (p={p_value:.4f}). "
                f"La difference observee ({diff:.2f}) pourrait etre due au hasard."
            ),
        }

    def anova_test(self, column: str, group_column: str) -> dict[str, Any]:
        """ANOVA or Kruskal-Wallis test for multiple groups."""
        groups = self.df.groupby(group_column)[column].apply(lambda x: x.dropna().values)
        group_list = [g for g in groups if len(g) >= 2]

        if len(group_list) < 2:
            return {"error": "Pas assez de groupes avec des donnees suffisantes"}

        # Check if all groups are normal
        all_normal = all(
            stats.shapiro(g[:5000])[1] > 0.05 if len(g) >= 8 else False
            for g in group_list
        )

        if all_normal:
            stat, p_value = stats.f_oneway(*group_list)
            test_name = "anova"
        else:
            stat, p_value = stats.kruskal(*group_list)
            test_name = "kruskal_wallis"

        significant = p_value < 0.05
        group_stats = {
            str(name): {"mean": round(float(g.mean()), 4), "n": len(g)}
            for name, g in groups.items() if len(g) >= 2
        }

        return {
            "test": test_name,
            "column": column,
            "group_column": group_column,
            "n_groups": len(group_list),
            "group_stats": group_stats,
            "statistic": round(float(stat), 6),
            "p_value": round(float(p_value), 6),
            "significant": significant,
            "interpretation": (
                f"Il existe une difference significative entre les groupes de '{group_column}' sur '{column}' (p={p_value:.4f})."
                if significant
                else f"Pas de difference significative entre les groupes de '{group_column}' sur '{column}' (p={p_value:.4f})."
            ),
        }

    def chi2_test(self, col1: str, col2: str) -> dict[str, Any]:
        """Chi-squared test of independence between two categorical variables."""
        contingency = pd.crosstab(self.df[col1], self.df[col2])
        stat, p_value, dof, expected = stats.chi2_contingency(contingency)

        significant = p_value < 0.05
        cramers_v = np.sqrt(stat / (self.df.shape[0] * (min(contingency.shape) - 1)))

        return {
            "test": "chi2_independence",
            "columns": [col1, col2],
            "statistic": round(float(stat), 6),
            "p_value": round(float(p_value), 6),
            "degrees_of_freedom": int(dof),
            "cramers_v": round(float(cramers_v), 4),
            "significant": significant,
            "interpretation": (
                f"Il existe une association significative entre '{col1}' et '{col2}' "
                f"(Chi2={stat:.2f}, p={p_value:.4f}, V de Cramer={cramers_v:.3f})."
                if significant
                else f"Pas d'association significative entre '{col1}' et '{col2}' (p={p_value:.4f})."
            ),
        }

    def correlation_test(self, col1: str, col2: str) -> dict[str, Any]:
        """Pearson or Spearman correlation with significance test."""
        s1 = self.df[col1].dropna()
        s2 = self.df[col2].dropna()
        common = self.df[[col1, col2]].dropna()

        if len(common) < 10:
            return {"error": "Pas assez de donnees communes (min 10)"}

        # Check normality to choose method
        n1 = stats.shapiro(common[col1].sample(min(5000, len(common)), random_state=42))[1] > 0.05
        n2 = stats.shapiro(common[col2].sample(min(5000, len(common)), random_state=42))[1] > 0.05

        if n1 and n2:
            r, p_value = stats.pearsonr(common[col1], common[col2])
            method = "pearson"
        else:
            r, p_value = stats.spearmanr(common[col1], common[col2])
            method = "spearman"

        # Interpret strength
        abs_r = abs(r)
        if abs_r < 0.2:
            strength = "tres faible"
        elif abs_r < 0.4:
            strength = "faible"
        elif abs_r < 0.6:
            strength = "moderee"
        elif abs_r < 0.8:
            strength = "forte"
        else:
            strength = "tres forte"

        direction = "positive" if r > 0 else "negative"

        return {
            "test": f"correlation_{method}",
            "columns": [col1, col2],
            "coefficient": round(float(r), 4),
            "p_value": round(float(p_value), 6),
            "method": method,
            "significant": p_value < 0.05,
            "strength": strength,
            "interpretation": (
                f"Correlation {strength} {direction} entre '{col1}' et '{col2}' "
                f"(r={r:.3f}, p={p_value:.4f}). "
                + ("Cette correlation est statistiquement significative." if p_value < 0.05 else "Cette correlation n'est PAS significative.")
            ),
        }

    def auto_test(self, col1: str, col2: str | None = None) -> dict[str, Any]:
        """Automatically choose and run the appropriate test based on column types."""
        if col2 is None:
            if pd.api.types.is_numeric_dtype(self.df[col1]):
                return self.normality_test(col1)
            return {"error": "Un seul colonne non-numerique ne peut pas etre testee seule"}

        type1 = "numeric" if pd.api.types.is_numeric_dtype(self.df[col1]) else "categorical"
        type2 = "numeric" if pd.api.types.is_numeric_dtype(self.df[col2]) else "categorical"

        if type1 == "numeric" and type2 == "numeric":
            return self.correlation_test(col1, col2)
        elif type1 == "categorical" and type2 == "categorical":
            return self.chi2_test(col1, col2)
        elif type1 == "numeric" and type2 == "categorical":
            n_groups = self.df[col2].nunique()
            if n_groups == 2:
                return self.t_test_two_groups(col1, col2)
            return self.anova_test(col1, col2)
        else:
            n_groups = self.df[col1].nunique()
            if n_groups == 2:
                return self.t_test_two_groups(col2, col1)
            return self.anova_test(col2, col1)
