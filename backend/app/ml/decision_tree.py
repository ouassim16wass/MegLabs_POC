import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor, export_text
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import (
    accuracy_score, f1_score, precision_score, recall_score,
    confusion_matrix, r2_score, mean_absolute_error, mean_squared_error,
)
from typing import Any

from app.ml.feature_eng import FeatureEngineer


class DecisionTreePipeline:
    """Decision Tree pipeline — the most interpretable model.

    Auto-detects classification vs regression based on target column.
    Tries multiple tree depths and picks the best one.
    Extracts human-readable rules.
    """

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
        fe_result = fe.run_auto_engineering()
        X_processed = fe_result["ml_ready_df"]

        if X_processed.shape[1] == 0:
            raise ValueError("Aucune feature numerique disponible apres traitement.")

        X_processed = X_processed.fillna(X_processed.median())

        # Remove infinite values
        mask = np.isfinite(X_processed).all(axis=1)

        feature_names = list(X_processed.columns)

        if task == "classification":
            return self._run_classification(X_processed[mask], y[mask], feature_names, fe_result)
        else:
            y_clean = y[mask]
            y_mask = np.isfinite(y_clean)
            return self._run_regression(X_processed[mask][y_mask], y_clean[y_mask], feature_names, fe_result)

    def _run_classification(self, X: pd.DataFrame, y: pd.Series, feature_names: list, fe_result: dict) -> dict:
        le = LabelEncoder()
        if y.dtype == object:
            y_encoded = le.fit_transform(y.fillna("Unknown"))
            class_names = list(le.classes_)
        else:
            y_encoded = y.fillna(y.mode()[0]).values
            class_names = [str(c) for c in sorted(y.dropna().unique())]

        X_train, X_test, y_train, y_test = train_test_split(
            X.values, y_encoded, test_size=0.2, random_state=42, stratify=y_encoded
        )

        # Try multiple depths — prefer interpretable (shallow) trees
        best_model = None
        best_f1 = -1
        configs = [
            {"max_depth": 3, "min_samples_leaf": 5},
            {"max_depth": 4, "min_samples_leaf": 5},
            {"max_depth": 5, "min_samples_leaf": 3},
            {"max_depth": 7, "min_samples_leaf": 3},
        ]

        for cfg in configs:
            model = DecisionTreeClassifier(
                random_state=42, class_weight="balanced",
                max_depth=cfg["max_depth"], min_samples_leaf=cfg["min_samples_leaf"]
            )
            model.fit(X_train, y_train)
            f1_val = f1_score(y_test, model.predict(X_test), average="weighted")
            if f1_val > best_f1:
                best_f1 = f1_val
                best_model = model

        y_pred = best_model.predict(X_test)

        accuracy = round(float(accuracy_score(y_test, y_pred)), 4)
        f1 = round(float(f1_score(y_test, y_pred, average="weighted")), 4)
        precision = round(float(precision_score(y_test, y_pred, average="weighted", zero_division=0)), 4)
        recall_val = round(float(recall_score(y_test, y_pred, average="weighted", zero_division=0)), 4)

        cv_folds = min(5, max(2, len(y_encoded) // 5))
        cv_scores = cross_val_score(best_model, X.values, y_encoded, cv=cv_folds, scoring="f1_weighted")
        cv_mean = round(float(cv_scores.mean()), 4)
        cv_std = round(float(cv_scores.std()), 4)

        # Feature importance (sklearn tree feature_importances_ already sums to 1)
        feat_imp = sorted(zip(feature_names, best_model.feature_importances_), key=lambda x: x[1], reverse=True)
        feature_importance = {name: round(float(imp), 4) for name, imp in feat_imp[:15] if imp > 0.001}

        tree_text = export_text(best_model, feature_names=feature_names, max_depth=4)
        rules = self._extract_rules(best_model, feature_names, class_names)
        cm = confusion_matrix(y_test, y_pred)
        confidence = self._assess_confidence(accuracy, cv_mean, cv_std, len(self.df))

        score_10 = int(accuracy * 10)
        narrative = (
            f"L'IA a analyse {len(self.df)} donnees et decouvert **{best_model.get_n_leaves()} regles logiques**.\n\n"
            f"**Fiabilite :** Les regles donnent le bon resultat **{score_10} fois sur 10**.\n\n"
            f"**Avantage :** Chaque prediction s'explique par une suite de conditions claires. "
            f"Vous pouvez comprendre exactement pourquoi l'IA fait chaque prediction."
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
        ]

        return {
            "model_type": "Arbre de Decision (Classification)",
            "metrics": {
                "accuracy": accuracy,
                "f1_score": f1,
                "precision": precision,
                "recall": recall_val,
                "cv_f1_mean": cv_mean,
                "cv_f1_std": cv_std,
                "tree_depth": best_model.get_depth(),
                "n_leaves": best_model.get_n_leaves(),
            },
            "feature_importance": feature_importance,
            "confusion_matrix": cm.tolist(),
            "class_names": class_names,
            "tree_rules": rules,
            "tree_text": tree_text[:2000],
            "results": {
                "n_samples": len(self.df),
                "n_features": len(feature_names),
                "n_classes": len(class_names),
                "created_features": fe_result["created_features"],
                "removed_features": fe_result.get("removed_features", []),
            },
            "visualizations": visualizations,
            "narrative": narrative,
            "confidence_score": confidence,
            "recommendations": self._gen_classification_recs(accuracy, feature_importance, class_names, best_model),
        }

    def _run_regression(self, X: pd.DataFrame, y: pd.Series, feature_names: list, fe_result: dict) -> dict:
        X_train, X_test, y_train, y_test = train_test_split(
            X.values, y.values, test_size=0.2, random_state=42
        )

        best_model = None
        best_r2 = -np.inf
        configs = [
            {"max_depth": 3, "min_samples_leaf": 5},
            {"max_depth": 4, "min_samples_leaf": 5},
            {"max_depth": 5, "min_samples_leaf": 3},
            {"max_depth": 7, "min_samples_leaf": 3},
        ]

        for cfg in configs:
            model = DecisionTreeRegressor(
                random_state=42,
                max_depth=cfg["max_depth"], min_samples_leaf=cfg["min_samples_leaf"]
            )
            model.fit(X_train, y_train)
            r2 = r2_score(y_test, model.predict(X_test))
            if r2 > best_r2:
                best_r2 = r2
                best_model = model

        y_pred = best_model.predict(X_test)

        r2 = round(float(r2_score(y_test, y_pred)), 4)
        mae = round(float(mean_absolute_error(y_test, y_pred)), 4)
        rmse = round(float(np.sqrt(mean_squared_error(y_test, y_pred))), 4)

        cv_folds = min(5, max(2, len(y) // 10))
        cv_scores = cross_val_score(best_model, X.values, y.values, cv=cv_folds, scoring="r2")
        cv_mean = round(float(cv_scores.mean()), 4)
        cv_std = round(float(cv_scores.std()), 4)

        feat_imp = sorted(zip(feature_names, best_model.feature_importances_), key=lambda x: x[1], reverse=True)
        feature_importance = {name: round(float(imp), 4) for name, imp in feat_imp[:15] if imp > 0.001}

        tree_text = export_text(best_model, feature_names=feature_names, max_depth=4)
        rules = self._extract_rules(best_model, feature_names, None)
        confidence = self._assess_confidence_reg(r2, cv_mean, cv_std, len(self.df))

        score_10 = max(0, int(r2 * 10))
        narrative = (
            f"L'IA a analyse {len(self.df)} donnees et decouvert **{best_model.get_n_leaves()} regles** pour estimer les valeurs.\n\n"
            f"**Fiabilite :** Le modele capture **{score_10} facteurs sur 10** qui influencent le resultat.\n\n"
            f"**Avantage :** Chaque estimation s'explique par une suite de conditions claires."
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
                "title": "Importance des variables",
                "data": {
                    "x": list(feature_importance.keys())[:10],
                    "y": [round(v * 100, 1) for v in list(feature_importance.values())[:10]],
                    "x_label": "Variable",
                    "y_label": "Importance (%)",
                },
            },
        ]

        return {
            "model_type": "Arbre de Decision (Regression)",
            "metrics": {
                "r2_score": r2,
                "mae": mae,
                "rmse": rmse,
                "cv_r2_mean": cv_mean,
                "cv_r2_std": cv_std,
                "tree_depth": best_model.get_depth(),
                "n_leaves": best_model.get_n_leaves(),
            },
            "feature_importance": feature_importance,
            "tree_rules": rules,
            "tree_text": tree_text[:2000],
            "results": {
                "n_samples": len(self.df),
                "n_features": len(feature_names),
                "created_features": fe_result["created_features"],
                "removed_features": fe_result.get("removed_features", []),
            },
            "visualizations": visualizations,
            "narrative": narrative,
            "confidence_score": confidence,
            "recommendations": self._gen_regression_recs(r2, feature_importance),
        }

    def _extract_rules(self, model, feature_names: list, class_names: list | None) -> list[dict]:
        """Extract human-readable rules from the tree."""
        tree = model.tree_
        rules = []

        def recurse(node, path):
            if tree.feature[node] == -2:  # leaf
                if class_names:
                    class_idx = int(np.argmax(tree.value[node]))
                    label = class_names[class_idx] if class_idx < len(class_names) else str(class_idx)
                else:
                    label = f"{tree.value[node][0][0]:.2f}"
                samples = int(tree.n_node_samples[node])
                rules.append({"conditions": " ET ".join(path) if path else "Defaut", "prediction": label, "samples": samples})
                return

            feat = feature_names[tree.feature[node]]
            threshold = round(float(tree.threshold[node]), 2)

            recurse(tree.children_left[node], path + [f"{feat} <= {threshold}"])
            recurse(tree.children_right[node], path + [f"{feat} > {threshold}"])

        recurse(0, [])
        rules.sort(key=lambda r: r["samples"], reverse=True)
        return rules[:15]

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

    def _gen_classification_recs(self, accuracy, feat_imp, classes, model) -> list[dict]:
        recs = []
        if accuracy < 0.6:
            recs.append({
                "action": "Ajouter plus de donnees",
                "detail": f"Le modele se trompe {int((1-accuracy)*10)} fois sur 10. Plus d'informations amelioreraient les resultats.",
                "priority": "haute",
            })
        recs.append({
            "action": "Appliquer ces regles a vos decisions",
            "detail": f"L'IA a decouvert {model.get_n_leaves()} regles logiques que vous pouvez utiliser directement.",
            "priority": "haute",
        })
        top = list(feat_imp.keys())[0] if feat_imp else None
        if top:
            top_label = top.replace("_", " ")
            recs.append({
                "action": f"Surveiller \"{top_label}\"",
                "detail": "C'est l'information la plus determinante. Si elle change, les resultats changent aussi.",
                "priority": "moyenne",
            })
        return recs

    def _gen_regression_recs(self, r2, feat_imp) -> list[dict]:
        recs = []
        score = max(0, int(r2 * 10))
        if r2 < 0.5:
            recs.append({
                "action": "Ajouter plus de donnees",
                "detail": f"Le modele ne capte que {score} facteurs sur 10. Plus d'informations amelioreraient la precision.",
                "priority": "haute",
            })
        top = list(feat_imp.keys())[0] if feat_imp else None
        if top:
            top_label = top.replace("_", " ")
            recs.append({
                "action": f"Surveiller \"{top_label}\"",
                "detail": "C'est l'information qui influence le plus les estimations. Concentrez votre attention dessus.",
                "priority": "haute",
            })
        return recs
