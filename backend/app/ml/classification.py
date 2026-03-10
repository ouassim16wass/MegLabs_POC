import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, confusion_matrix
from typing import Any

from app.ml.feature_eng import FeatureEngineer


class ClassificationPipeline:
    """Classification pipeline — tries multiple models and picks the best one.

    Models: Logistic Regression, Random Forest, Gradient Boosting.
    No SVM/KNN (unreliable on small datasets, slow on large ones).
    """

    def __init__(self, df: pd.DataFrame, target_column: str):
        self.df = df.copy()
        self.target_column = target_column
        self._validate()

    def _validate(self):
        if self.target_column not in self.df.columns:
            raise ValueError(f"Colonne cible '{self.target_column}' introuvable dans le dataset")
        n_classes = self.df[self.target_column].nunique()
        if n_classes < 2:
            raise ValueError(f"La colonne cible doit avoir au moins 2 classes (trouve: {n_classes})")
        if n_classes > 50:
            raise ValueError(f"Trop de classes ({n_classes}). Classification limitee a 50 classes max.")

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

        # Remove infinite values
        mask = np.isfinite(X_processed).all(axis=1)
        X_processed = X_processed[mask]
        y = y[mask]

        # Encode target
        le = LabelEncoder()
        if y.dtype == object:
            y_encoded = le.fit_transform(y.fillna("Unknown"))
            class_names = list(le.classes_)
        else:
            y_encoded = y.fillna(y.mode()[0]).values
            class_names = [str(c) for c in sorted(y.dropna().unique())]

        n_classes = len(class_names)

        # Scale features
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X_processed)

        # Split
        X_train, X_test, y_train, y_test = train_test_split(
            X_scaled, y_encoded, test_size=0.2, random_state=42, stratify=y_encoded
        )

        # Try multiple models
        candidates = {
            "logistic_regression": LogisticRegression(
                max_iter=2000, random_state=42, class_weight="balanced",
                multi_class="multinomial" if n_classes > 2 else "auto"
            ),
            "random_forest": RandomForestClassifier(
                n_estimators=200, max_depth=15, random_state=42, n_jobs=-1, class_weight="balanced"
            ),
            "gradient_boosting": GradientBoostingClassifier(
                n_estimators=150, max_depth=5, random_state=42, learning_rate=0.1
            ),
        }

        best_model = None
        best_name = ""
        best_f1 = -1
        model_scores = {}

        for name, model in candidates.items():
            try:
                model.fit(X_train, y_train)
                y_p = model.predict(X_test)
                f1_val = f1_score(y_test, y_p, average="weighted")
                model_scores[name] = round(float(accuracy_score(y_test, y_p)), 4)
                if f1_val > best_f1:
                    best_f1 = f1_val
                    best_model = model
                    best_name = name
            except Exception:
                continue

        if best_model is None:
            raise ValueError("Aucun modele n'a pu etre entraine.")

        y_pred = best_model.predict(X_test)

        accuracy = round(float(accuracy_score(y_test, y_pred)), 4)
        f1 = round(float(f1_score(y_test, y_pred, average="weighted")), 4)
        precision = round(float(precision_score(y_test, y_pred, average="weighted", zero_division=0)), 4)
        recall_val = round(float(recall_score(y_test, y_pred, average="weighted", zero_division=0)), 4)

        # Cross-validation
        cv_scores = cross_val_score(best_model, X_scaled, y_encoded, cv=min(5, len(y_encoded) // 5), scoring="f1_weighted")
        cv_mean = round(float(cv_scores.mean()), 4)
        cv_std = round(float(cv_scores.std()), 4)

        # Feature importance (already normalized to sum=1 by sklearn for tree models)
        feature_names = list(X_processed.columns)
        feature_importance = self._get_feature_importance(best_model, feature_names)

        # Confusion matrix
        cm = confusion_matrix(y_test, y_pred)

        confidence = self._assess_confidence(accuracy, cv_mean, cv_std, len(self.df))
        narrative = self._generate_narrative(
            best_name, accuracy, f1, feature_importance, class_names, confidence, len(self.df), model_scores
        )

        visualizations = [
            {
                "type": "bar",
                "title": "Importance des variables",
                "data": {
                    "x": list(feature_importance.keys())[:10],
                    "y": [round(v * 100, 1) for v in list(feature_importance.values())[:10]],
                    "x_label": "Variable",
                    "y_label": "Importance (%)",
                },
            },
            {
                "type": "heatmap",
                "title": "Matrice de confusion",
                "data": {"z": cm.tolist(), "x": class_names[:len(cm)], "y": class_names[:len(cm)]},
            },
            {
                "type": "bar",
                "title": "Comparaison des modeles (Accuracy)",
                "data": {
                    "x": [self._model_label(n) for n in model_scores.keys()],
                    "y": [round(v * 100, 1) for v in model_scores.values()],
                    "x_label": "Modele",
                    "y_label": "Accuracy (%)",
                },
            },
        ]

        return {
            "model_type": self._model_label(best_name),
            "metrics": {
                "accuracy": accuracy,
                "f1_score": f1,
                "precision": precision,
                "recall": recall_val,
                "cv_f1_mean": cv_mean,
                "cv_f1_std": cv_std,
            },
            "feature_importance": feature_importance,
            "confusion_matrix": cm.tolist(),
            "class_names": class_names,
            "results": {
                "n_samples": len(self.df),
                "n_features": X_processed.shape[1],
                "n_classes": len(class_names),
                "best_model": best_name,
                "all_model_scores": model_scores,
                "created_features": fe_result["created_features"],
                "removed_features": fe_result.get("removed_features", []),
            },
            "visualizations": visualizations,
            "narrative": narrative,
            "confidence_score": confidence,
            "recommendations": self._generate_recommendations(accuracy, feature_importance, class_names, best_name),
        }

    def _model_label(self, name: str) -> str:
        labels = {
            "random_forest": "Random Forest",
            "gradient_boosting": "Gradient Boosting",
            "logistic_regression": "Regression Logistique",
        }
        return labels.get(name, name)

    def _get_feature_importance(self, model, feature_names: list) -> dict:
        """Get feature importance, properly normalized."""
        if hasattr(model, "feature_importances_"):
            # Tree-based models: already sums to 1
            importances = model.feature_importances_
        elif hasattr(model, "coef_"):
            importances = np.mean(np.abs(model.coef_), axis=0) if model.coef_.ndim > 1 else np.abs(model.coef_)
            # Normalize to sum to 1
            total = importances.sum()
            if total > 0:
                importances = importances / total
        else:
            return {}

        feat_imp = sorted(zip(feature_names, importances), key=lambda x: x[1], reverse=True)
        return {name: round(float(imp), 4) for name, imp in feat_imp[:15]}

    def _assess_confidence(self, accuracy: float, cv_mean: float, cv_std: float, n_samples: int) -> float:
        score = accuracy * 0.3 + cv_mean * 0.3 + max(0, 1 - cv_std * 5) * 0.2
        if n_samples < 100:
            score *= 0.7
        elif n_samples < 500:
            score *= 0.85
        score += 0.2 * min(1.0, n_samples / 1000)
        return round(min(1.0, max(0, score)), 2)

    def _generate_narrative(self, model_name, accuracy, f1, feat_imp, classes, confidence, n_samples, all_scores) -> str:
        top_features = [f.replace("_", " ") for f in list(feat_imp.keys())[:3]]
        score_10 = int(accuracy * 10)
        quality = "tres fiables" if accuracy > 0.85 else "fiables" if accuracy > 0.7 else "corrects" if accuracy > 0.5 else "a ameliorer"

        return (
            f"L'IA a analyse {n_samples} donnees pour apprendre a predire la bonne categorie.\n\n"
            f"**Fiabilite :** Le modele a raison **{score_10} fois sur 10**. Resultats {quality}.\n\n"
            f"**Ce qui influence le plus :** {', '.join(top_features) if top_features else 'Non disponible'}.\n\n"
            f"**Categories detectees :** {len(classes)} ({', '.join(classes[:5])}{'...' if len(classes) > 5 else ''})."
        )

    def _generate_recommendations(self, accuracy, feat_imp, classes, model_name) -> list[dict]:
        recs = []
        if accuracy < 0.7:
            recs.append({
                "action": "Ajouter plus de donnees",
                "detail": f"Le modele se trompe {int((1-accuracy)*10)} fois sur 10. Plus de donnees ou d'informations amelioreraient les resultats.",
                "priority": "haute",
            })
        top = list(feat_imp.keys())[0] if feat_imp else None
        if top:
            top_label = top.replace("_", " ")
            recs.append({
                "action": f"Surveiller \"{top_label}\"",
                "detail": "C'est l'information qui influence le plus les resultats. Un changement sur cette donnee impacte directement les predictions.",
                "priority": "haute",
            })
        if accuracy > 0.7:
            recs.append({
                "action": "Utiliser ce modele pour vos decisions",
                "detail": f"Le modele a raison {int(accuracy*10)} fois sur 10. C'est assez fiable pour guider vos decisions.",
                "priority": "haute",
            })
        return recs
