import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.metrics import (
    accuracy_score, f1_score, precision_score, recall_score,
    confusion_matrix, r2_score, mean_absolute_error, mean_squared_error,
)
from typing import Any

from app.ml.feature_eng import FeatureEngineer


class NeuralNetworkPipeline:
    """Neural Network pipeline using Multi-Layer Perceptron (MLP).
    Supports both classification and regression with automatic detection."""

    def __init__(self, df: pd.DataFrame, target_column: str, task_type: str = "auto"):
        self.df = df.copy()
        self.target_column = target_column
        self.task_type = task_type
        self._validate()

    def _validate(self):
        if self.target_column not in self.df.columns:
            raise ValueError(f"Colonne cible '{self.target_column}' introuvable dans le dataset")

    def _detect_task(self) -> str:
        if self.task_type != "auto":
            return self.task_type
        col = self.df[self.target_column]
        if col.dtype == object or col.nunique() <= 20:
            return "classification"
        return "regression"

    def run(self) -> dict[str, Any]:
        task = self._detect_task()

        y = self.df[self.target_column].copy()
        X = self.df.drop(columns=[self.target_column])

        # Feature engineering
        fe = FeatureEngineer(X)
        result = fe.run_auto_engineering()
        X_processed = result["ml_ready_df"]

        if X_processed.shape[1] == 0:
            raise ValueError("Aucune feature numerique disponible apres traitement.")

        X_processed = X_processed.fillna(X_processed.median())
        mask = np.isfinite(X_processed).all(axis=1)
        X_processed = X_processed[mask]
        y = y[mask]

        feature_names = list(X_processed.columns)

        # Scale features (critical for neural networks)
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X_processed)

        if task == "classification":
            return self._run_classification(X_scaled, y, feature_names, result)
        else:
            y_clean = y[np.isfinite(y)]
            X_clean = X_scaled[:len(y_clean)]
            return self._run_regression(X_clean, y_clean, feature_names, result)

    def _run_classification(self, X: np.ndarray, y: pd.Series, feature_names: list, fe_result: dict) -> dict:
        le = LabelEncoder()
        if y.dtype == object:
            y_encoded = le.fit_transform(y.fillna("Unknown"))
            class_names = list(le.classes_)
        else:
            y_encoded = y.fillna(y.mode()[0]).values
            class_names = [str(c) for c in sorted(y.dropna().unique())]

        X_train, X_test, y_train, y_test = train_test_split(
            X, y_encoded, test_size=0.2, random_state=42, stratify=y_encoded
        )

        # Try multiple MLP architectures
        architectures = {
            "MLP (64)": (64,),
            "MLP (128, 64)": (128, 64),
            "MLP (256, 128, 64)": (256, 128, 64),
            "MLP (128, 64, 32)": (128, 64, 32),
        }

        best_model = None
        best_name = ""
        best_acc = -1
        arch_scores = {}

        for name, layers in architectures.items():
            try:
                model = MLPClassifier(
                    hidden_layer_sizes=layers,
                    activation="relu",
                    solver="adam",
                    max_iter=500,
                    random_state=42,
                    early_stopping=True,
                    validation_fraction=0.15,
                    n_iter_no_change=15,
                    learning_rate="adaptive",
                    learning_rate_init=0.001,
                )
                model.fit(X_train, y_train)
                acc = accuracy_score(y_test, model.predict(X_test))
                arch_scores[name] = round(float(acc), 4)
                if acc > best_acc:
                    best_acc = acc
                    best_model = model
                    best_name = name
            except Exception:
                continue

        if best_model is None:
            raise ValueError("Aucune architecture MLP n'a pu etre entrainee.")

        y_pred = best_model.predict(X_test)

        accuracy = round(float(accuracy_score(y_test, y_pred)), 4)
        f1 = round(float(f1_score(y_test, y_pred, average="weighted")), 4)
        precision = round(float(precision_score(y_test, y_pred, average="weighted", zero_division=0)), 4)
        recall = round(float(recall_score(y_test, y_pred, average="weighted", zero_division=0)), 4)

        cv_scores = cross_val_score(best_model, X, y_encoded, cv=5, scoring="accuracy")
        cv_mean = round(float(cv_scores.mean()), 4)
        cv_std = round(float(cv_scores.std()), 4)

        cm = confusion_matrix(y_test, y_pred)

        # Loss curve
        loss_curve = best_model.loss_curve_ if hasattr(best_model, "loss_curve_") else []

        confidence = self._assess_confidence(accuracy, cv_mean, cv_std, len(self.df))

        n_params = sum(w.size for w in best_model.coefs_) + sum(b.size for b in best_model.intercepts_)
        layers_desc = " -> ".join(str(s) for s in best_model.hidden_layer_sizes)

        narrative = (
            f"Reseau de neurones **{best_name}** (meilleur parmi {len(arch_scores)} architectures) "
            f"entraine sur {len(self.df)} echantillons.\n\n"
            f"**Architecture:** {layers_desc} (couches cachees), activation ReLU, optimiseur Adam.\n"
            f"**Parametres:** {n_params:,} poids entrainables.\n"
            f"**Convergence:** {best_model.n_iter_} epochs, loss finale = {best_model.loss_:.4f}.\n\n"
            f"**Comparaison architectures:** {', '.join(f'{n}: {s*100:.1f}%' for n, s in sorted(arch_scores.items(), key=lambda x: x[1], reverse=True))}\n\n"
            f"**Performance:** Accuracy = {accuracy*100:.1f}%, F1 = {f1*100:.1f}%.\n\n"
            f"**Classes:** {len(class_names)} ({', '.join(class_names[:5])}).\n\n"
            f"**Confiance:** {confidence*100:.0f}%."
        )

        visualizations = [
            {
                "type": "bar",
                "title": "Comparaison des architectures (Accuracy)",
                "data": {
                    "x": list(arch_scores.keys()),
                    "y": list(arch_scores.values()),
                    "x_label": "Architecture",
                    "y_label": "Accuracy",
                    "unit": "%",
                },
            },
            {
                "type": "heatmap",
                "title": "Matrice de confusion",
                "data": {"z": cm.tolist(), "x": class_names[:len(cm)], "y": class_names[:len(cm)]},
            },
        ]

        if loss_curve and len(loss_curve) > 1:
            visualizations.insert(0, {
                "type": "line",
                "title": "Courbe d'apprentissage (Loss)",
                "data": {
                    "x": list(range(1, len(loss_curve) + 1)),
                    "y": [round(l, 4) for l in loss_curve],
                    "x_label": "Epoch",
                    "y_label": "Loss",
                },
            })

        return {
            "model_type": f"Reseau de Neurones {best_name}",
            "metrics": {
                "accuracy": accuracy,
                "f1_score": f1,
                "precision": precision,
                "recall": recall,
                "cv_accuracy_mean": cv_mean,
                "cv_accuracy_std": cv_std,
            },
            "feature_importance": None,
            "confusion_matrix": cm.tolist(),
            "class_names": class_names,
            "results": {
                "n_samples": len(self.df),
                "n_features": len(feature_names),
                "n_classes": len(class_names),
                "best_architecture": best_name,
                "all_arch_scores": arch_scores,
                "n_parameters": n_params,
                "n_epochs": best_model.n_iter_,
                "final_loss": round(float(best_model.loss_), 4),
                "created_features": fe_result["created_features"],
            },
            "visualizations": visualizations,
            "narrative": narrative,
            "confidence_score": confidence,
            "recommendations": self._gen_classification_recs(accuracy, arch_scores, best_name),
        }

    def _run_regression(self, X: np.ndarray, y: pd.Series, feature_names: list, fe_result: dict) -> dict:
        y_vals = y.values
        X_train, X_test, y_train, y_test = train_test_split(
            X, y_vals, test_size=0.2, random_state=42
        )

        architectures = {
            "MLP (64)": (64,),
            "MLP (128, 64)": (128, 64),
            "MLP (256, 128, 64)": (256, 128, 64),
            "MLP (128, 64, 32)": (128, 64, 32),
        }

        best_model = None
        best_name = ""
        best_r2 = -np.inf
        arch_scores = {}

        for name, layers in architectures.items():
            try:
                model = MLPRegressor(
                    hidden_layer_sizes=layers,
                    activation="relu",
                    solver="adam",
                    max_iter=500,
                    random_state=42,
                    early_stopping=True,
                    validation_fraction=0.15,
                    n_iter_no_change=15,
                    learning_rate="adaptive",
                    learning_rate_init=0.001,
                )
                model.fit(X_train, y_train)
                r2 = r2_score(y_test, model.predict(X_test))
                arch_scores[name] = round(float(r2), 4)
                if r2 > best_r2:
                    best_r2 = r2
                    best_model = model
                    best_name = name
            except Exception:
                continue

        if best_model is None:
            raise ValueError("Aucune architecture MLP n'a pu etre entrainee.")

        y_pred = best_model.predict(X_test)

        r2 = round(float(r2_score(y_test, y_pred)), 4)
        mae = round(float(mean_absolute_error(y_test, y_pred)), 4)
        rmse = round(float(np.sqrt(mean_squared_error(y_test, y_pred))), 4)
        mape = round(float(np.mean(np.abs((y_test - y_pred) / np.where(y_test == 0, 1, y_test))) * 100), 2)

        cv_scores = cross_val_score(best_model, X, y_vals, cv=5, scoring="r2")
        cv_mean = round(float(cv_scores.mean()), 4)
        cv_std = round(float(cv_scores.std()), 4)

        loss_curve = best_model.loss_curve_ if hasattr(best_model, "loss_curve_") else []

        n_params = sum(w.size for w in best_model.coefs_) + sum(b.size for b in best_model.intercepts_)
        layers_desc = " -> ".join(str(s) for s in best_model.hidden_layer_sizes)

        confidence = self._assess_confidence_reg(r2, cv_mean, cv_std, len(self.df))

        narrative = (
            f"Reseau de neurones **{best_name}** (regression) entraine sur {len(self.df)} echantillons.\n\n"
            f"**Architecture:** {layers_desc}, activation ReLU, Adam optimizer.\n"
            f"**Parametres:** {n_params:,} poids. Convergence en {best_model.n_iter_} epochs.\n\n"
            f"**Comparaison:** {', '.join(f'{n}: R²={s}' for n, s in sorted(arch_scores.items(), key=lambda x: x[1], reverse=True))}\n\n"
            f"**Performance:** R² = {r2:.4f}, MAE = {mae:.2f}, RMSE = {rmse:.2f}, MAPE = {mape:.1f}%.\n\n"
            f"**Confiance:** {confidence*100:.0f}%."
        )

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
                "title": "Comparaison des architectures (R²)",
                "data": {
                    "x": list(arch_scores.keys()),
                    "y": list(arch_scores.values()),
                    "x_label": "Architecture",
                    "y_label": "R²",
                },
            },
        ]

        if loss_curve and len(loss_curve) > 1:
            visualizations.insert(0, {
                "type": "line",
                "title": "Courbe d'apprentissage (Loss)",
                "data": {
                    "x": list(range(1, len(loss_curve) + 1)),
                    "y": [round(l, 4) for l in loss_curve],
                    "x_label": "Epoch",
                    "y_label": "Loss",
                },
            })

        return {
            "model_type": f"Reseau de Neurones {best_name}",
            "metrics": {
                "r2_score": r2,
                "mae": mae,
                "rmse": rmse,
                "mape_pct": mape,
                "cv_r2_mean": cv_mean,
                "cv_r2_std": cv_std,
            },
            "feature_importance": None,
            "results": {
                "n_samples": len(self.df),
                "n_features": len(feature_names),
                "best_architecture": best_name,
                "all_arch_scores": arch_scores,
                "n_parameters": n_params,
                "n_epochs": best_model.n_iter_,
                "final_loss": round(float(best_model.loss_), 4),
                "created_features": fe_result["created_features"],
            },
            "visualizations": visualizations,
            "narrative": narrative,
            "confidence_score": confidence,
            "recommendations": self._gen_regression_recs(r2, arch_scores),
        }

    def _assess_confidence(self, accuracy, cv_mean, cv_std, n_samples) -> float:
        score = accuracy * 0.3 + cv_mean * 0.3 + max(0, 1 - cv_std * 5) * 0.2
        if n_samples < 100:
            score *= 0.7
        elif n_samples < 500:
            score *= 0.85
        score += 0.2 * min(1.0, n_samples / 1000)
        return round(min(1.0, max(0, score)), 2)

    def _assess_confidence_reg(self, r2, cv_mean, cv_std, n_samples) -> float:
        score = max(0, r2) * 0.3 + max(0, cv_mean) * 0.3 + max(0, 1 - cv_std * 5) * 0.2
        if n_samples < 100:
            score *= 0.7
        elif n_samples < 500:
            score *= 0.85
        score += 0.2 * min(1.0, n_samples / 1000)
        return round(min(1.0, max(0, score)), 2)

    def _gen_classification_recs(self, accuracy, arch_scores, best_name) -> list[dict]:
        recs = []
        if accuracy < 0.6:
            recs.append({
                "action": "Enrichir les donnees d'entrainement",
                "detail": f"Accuracy de {accuracy*100:.0f}% — le reseau a besoin de plus de donnees ou de features pour apprendre des patterns complexes.",
                "priority": "haute",
            })
        recs.append({
            "action": "Comparer avec un modele classique",
            "detail": "Les reseaux de neurones excellent sur de gros volumes. Pour un petit dataset, un Random Forest peut etre plus performant.",
            "priority": "moyenne",
        })
        if accuracy > 0.75:
            recs.append({
                "action": "Deployer le modele",
                "detail": f"Le {best_name} est suffisamment performant pour un usage en production.",
                "priority": "haute",
            })
        return recs

    def _gen_regression_recs(self, r2, arch_scores) -> list[dict]:
        recs = []
        if r2 < 0.5:
            recs.append({
                "action": "Ajouter des variables explicatives",
                "detail": f"R² de {r2:.2f} — le reseau n'arrive pas a capturer les patterns. Plus de features aideraient.",
                "priority": "haute",
            })
        recs.append({
            "action": "Tester un modele plus simple",
            "detail": "Si les donnees sont lineaires, une regression simple peut surpasser un reseau de neurones.",
            "priority": "moyenne",
        })
        return recs
