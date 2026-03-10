import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression, Ridge, Lasso
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from typing import Any

from app.ml.feature_eng import FeatureEngineer


class RegressionPipeline:
    """Regression pipeline — tries multiple models and picks the best one.

    Models: Linear Regression, Ridge, Lasso, Random Forest, Gradient Boosting.
    """

    def __init__(self, df: pd.DataFrame, target_column: str):
        self.df = df.copy()
        self.target_column = target_column
        self._validate()

    def _validate(self):
        if self.target_column not in self.df.columns:
            raise ValueError(f"Colonne cible '{self.target_column}' introuvable dans le dataset")
        if not pd.api.types.is_numeric_dtype(self.df[self.target_column]):
            raise ValueError(f"La colonne '{self.target_column}' doit etre numerique pour une regression")

    def run(self) -> dict[str, Any]:
        y = self.df[self.target_column].copy()
        X = self.df.drop(columns=[self.target_column])

        # Feature engineering
        fe = FeatureEngineer(X)
        fe_result = fe.run_auto_engineering()
        X_processed = fe_result["ml_ready_df"]

        if X_processed.shape[1] == 0:
            raise ValueError("Aucune feature numerique disponible apres traitement.")

        X_processed = X_processed.fillna(X_processed.median())
        y = y.fillna(y.median())

        # Remove infinite values
        mask = np.isfinite(X_processed).all(axis=1) & np.isfinite(y)
        X_processed = X_processed[mask]
        y = y[mask]

        # Scale features
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X_processed)

        # Split
        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y.values, test_size=0.2, random_state=42
        )

        # Try multiple models
        candidates = {
            "linear_regression": LinearRegression(),
            "ridge": Ridge(alpha=1.0),
            "lasso": Lasso(alpha=0.1, max_iter=5000),
            "random_forest": RandomForestRegressor(
                n_estimators=150, max_depth=12, random_state=42, n_jobs=-1
            ),
            "gradient_boosting": GradientBoostingRegressor(
                n_estimators=150, max_depth=5, random_state=42, learning_rate=0.1
            ),
        }

        best_model = None
        best_name = ""
        best_score = -np.inf

        model_scores = {}
        for name, model in candidates.items():
            try:
                model.fit(X_train, y_train)
                score = model.score(X_test, y_test)  # R2
                model_scores[name] = round(float(score), 4)
                if score > best_score:
                    best_score = score
                    best_model = model
                    best_name = name
            except Exception:
                continue

        if best_model is None:
            raise ValueError("Aucun modele n'a pu etre entraine.")

        y_pred = best_model.predict(X_test)

        # Metrics
        r2 = round(float(r2_score(y_test, y_pred)), 4)
        mae = round(float(mean_absolute_error(y_test, y_pred)), 4)
        rmse = round(float(np.sqrt(mean_squared_error(y_test, y_pred))), 4)
        # Safe MAPE
        non_zero = y_test != 0
        if non_zero.sum() > 0:
            mape = round(float(np.mean(np.abs((y_test[non_zero] - y_pred[non_zero]) / y_test[non_zero])) * 100), 2)
        else:
            mape = 0.0

        # Cross-validation
        cv_folds = min(5, max(2, len(y) // 10))
        cv_scores = cross_val_score(best_model, X_scaled, y.values, cv=cv_folds, scoring="r2")
        cv_mean = round(float(cv_scores.mean()), 4)
        cv_std = round(float(cv_scores.std()), 4)

        # Feature importance (properly normalized)
        feature_names = list(X_processed.columns)
        feature_importance = self._get_feature_importance(best_model, feature_names)

        confidence = self._assess_confidence(r2, cv_mean, cv_std, len(self.df))
        narrative = self._generate_narrative(best_name, r2, mae, rmse, mape, feature_importance,
                                             confidence, len(self.df), model_scores)

        # Visualizations
        visualizations = [
            {
                "type": "scatter",
                "title": "Valeurs reelles vs Predictions",
                "data": {
                    "x": y_test[:200].tolist(),
                    "y": y_pred[:200].tolist(),
                    "x_label": "Valeurs reelles",
                    "y_label": "Predictions",
                },
            },
            {
                "type": "bar",
                "title": "Comparaison des modeles (R2)",
                "data": {
                    "x": [self._model_label(n) for n in model_scores.keys()],
                    "y": [round(v * 100, 1) for v in model_scores.values()],
                    "x_label": "Modele",
                    "y_label": "R2 (%)",
                },
            },
        ]

        if feature_importance:
            visualizations.append({
                "type": "bar",
                "title": "Importance des variables",
                "data": {
                    "x": list(feature_importance.keys())[:10],
                    "y": [round(v * 100, 1) for v in list(feature_importance.values())[:10]],
                    "x_label": "Variable",
                    "y_label": "Importance (%)",
                },
            })

        return {
            "model_type": self._model_label(best_name),
            "metrics": {
                "r2_score": r2,
                "mae": mae,
                "rmse": rmse,
                "mape_pct": mape,
                "cv_r2_mean": cv_mean,
                "cv_r2_std": cv_std,
            },
            "feature_importance": feature_importance,
            "results": {
                "n_samples": len(self.df),
                "n_features": X_processed.shape[1],
                "best_model": best_name,
                "all_model_scores": model_scores,
                "created_features": fe_result["created_features"],
                "removed_features": fe_result.get("removed_features", []),
            },
            "visualizations": visualizations,
            "narrative": narrative,
            "confidence_score": confidence,
            "recommendations": self._generate_recommendations(r2, mae, feature_importance, best_name),
        }

    def _model_label(self, name: str) -> str:
        labels = {
            "linear_regression": "Regression Lineaire",
            "ridge": "Ridge",
            "lasso": "Lasso",
            "random_forest": "Random Forest",
            "gradient_boosting": "Gradient Boosting",
        }
        return labels.get(name, name)

    def _get_feature_importance(self, model, feature_names: list) -> dict:
        """Get feature importance, properly normalized to sum=1."""
        if hasattr(model, "feature_importances_"):
            importances = model.feature_importances_
        elif hasattr(model, "coef_"):
            importances = np.abs(model.coef_)
            total = importances.sum()
            if total > 0:
                importances = importances / total
        else:
            return {}

        feat_imp = sorted(zip(feature_names, importances), key=lambda x: x[1], reverse=True)
        return {name: round(float(imp), 4) for name, imp in feat_imp[:15]}

    def _assess_confidence(self, r2: float, cv_mean: float, cv_std: float, n_samples: int) -> float:
        score = max(0, r2) * 0.3 + max(0, cv_mean) * 0.3 + max(0, 1 - cv_std * 5) * 0.2
        if n_samples < 100:
            score *= 0.7
        elif n_samples < 500:
            score *= 0.85
        score += 0.2 * min(1.0, n_samples / 1000)
        return round(min(1.0, max(0, score)), 2)

    def _generate_narrative(self, model_name, r2, mae, rmse, mape, feat_imp, confidence, n_samples, all_scores) -> str:
        top_features = [f.replace("_", " ") for f in list(feat_imp.keys())[:3]] if feat_imp else []
        score_10 = max(0, int(r2 * 10))
        quality = "tres precises" if r2 > 0.85 else "fiables" if r2 > 0.7 else "correctes" if r2 > 0.5 else "a ameliorer"
        err_text = f"En moyenne, l'estimation s'ecarte de {mae:.0f} par rapport a la valeur reelle." if mae > 1 else ""

        parts = [
            f"L'IA a analyse {n_samples} donnees pour apprendre a estimer des valeurs.",
            f"**Fiabilite :** Le modele capture **{score_10} facteurs sur 10** qui influencent le resultat. Estimations {quality}.",
        ]
        if err_text:
            parts.append(err_text)
        parts.append(f"**Ce qui influence le plus :** {', '.join(top_features) if top_features else 'Non disponible'}.")
        return "\n\n".join(parts)

    def _generate_recommendations(self, r2, mae, feat_imp, model_name) -> list[dict]:
        recs = []
        score = max(0, int(r2 * 10))
        if r2 < 0.5:
            recs.append({
                "action": "Ajouter plus de donnees",
                "detail": f"Le modele ne capte que {score} facteurs sur 10 qui influencent le resultat. Plus d'informations amelioreraient la precision.",
                "priority": "haute",
            })
        top = list(feat_imp.keys())[0] if feat_imp else None
        if top:
            top_label = top.replace("_", " ")
            recs.append({
                "action": f"Surveiller \"{top_label}\"",
                "detail": "C'est l'information qui influence le plus les estimations. Un changement ici impacte directement les predictions.",
                "priority": "haute",
            })
        if r2 > 0.5:
            recs.append({
                "action": "Utiliser ce modele pour vos estimations",
                "detail": f"Le modele capture {score} facteurs sur 10. Vous pouvez l'utiliser pour estimer de nouvelles valeurs.",
                "priority": "moyenne" if r2 < 0.7 else "haute",
            })
        return recs
