import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from typing import Any

from app.ml.feature_eng import FeatureEngineer


class ClusteringPipeline:
    """Clustering/Segmentation pipeline using K-Means (§4.5)."""

    def __init__(self, df: pd.DataFrame, n_clusters: int | None = None):
        self.df = df.copy()
        self.n_clusters = n_clusters

    def _find_optimal_k(self, X: np.ndarray, max_k: int = 10) -> int:
        """Find optimal number of clusters using silhouette score."""
        max_k = min(max_k, len(X) - 1, 15)
        if max_k < 2:
            return 2

        scores = {}
        for k in range(2, max_k + 1):
            kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
            labels = kmeans.fit_predict(X)
            scores[k] = silhouette_score(X, labels)

        return max(scores, key=scores.get)

    def run(self) -> dict[str, Any]:
        # Feature engineering
        fe = FeatureEngineer(self.df)
        result = fe.run_auto_engineering()
        X_processed = result["ml_ready_df"]

        if X_processed.shape[1] == 0:
            raise ValueError("Aucune feature numerique disponible pour le clustering.")

        # Handle missing values
        X_processed = X_processed.fillna(X_processed.median())

        # Scale
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X_processed)

        # Find optimal k if not provided
        k = self.n_clusters or self._find_optimal_k(X_scaled)

        # Train K-Means
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = kmeans.fit_predict(X_scaled)

        # Metrics
        sil_score = round(float(silhouette_score(X_scaled, labels)), 4)
        inertia = round(float(kmeans.inertia_), 2)

        # Cluster profiles
        self.df["cluster"] = labels
        profiles = self._build_cluster_profiles(X_processed, labels, k)

        # Cluster sizes
        cluster_sizes = pd.Series(labels).value_counts().sort_index().to_dict()
        cluster_sizes = {f"Segment {k}": int(v) for k, v in cluster_sizes.items()}

        # Feature importance for clustering (variance ratio)
        feature_names = list(X_processed.columns)
        feature_importance = self._compute_feature_importance(X_processed, labels, feature_names)

        # Confidence
        confidence = self._assess_confidence(sil_score, k, len(self.df))

        # Narrative
        narrative = self._generate_narrative(k, sil_score, cluster_sizes, profiles, confidence)

        # Visualizations
        visualizations = [
            {
                "type": "pie",
                "title": "Repartition des segments",
                "data": {
                    "labels": list(cluster_sizes.keys()),
                    "values": list(cluster_sizes.values()),
                    "x_label": "Segment",
                    "y_label": "Nombre d'elements",
                    "unit": "unites",
                },
            },
            {
                "type": "bar",
                "title": "Importance des variables dans la segmentation",
                "data": {
                    "x": list(feature_importance.keys())[:10],
                    "y": list(feature_importance.values())[:10],
                    "x_label": "Variable",
                    "y_label": "Importance",
                    "unit": "%",
                },
            },
        ]

        return {
            "model_type": "kmeans",
            "metrics": {
                "silhouette_score": sil_score,
                "inertia": inertia,
                "n_clusters": k,
            },
            "feature_importance": feature_importance,
            "results": {
                "n_samples": len(self.df),
                "n_features": X_processed.shape[1],
                "cluster_sizes": cluster_sizes,
                "cluster_profiles": profiles,
            },
            "visualizations": visualizations,
            "narrative": narrative,
            "confidence_score": confidence,
            "recommendations": self._generate_recommendations(profiles, cluster_sizes),
        }

    def _build_cluster_profiles(self, X: pd.DataFrame, labels: np.ndarray, k: int) -> list[dict]:
        """Build a human-readable profile for each cluster."""
        profiles = []
        X_with_labels = X.copy()
        X_with_labels["cluster"] = labels
        global_means = X.mean()

        for i in range(k):
            cluster_data = X_with_labels[X_with_labels["cluster"] == i].drop(columns=["cluster"])
            cluster_means = cluster_data.mean()

            # Find distinguishing features (most different from global mean)
            diff = ((cluster_means - global_means) / global_means.replace(0, 1)).abs().sort_values(ascending=False)
            key_features = []
            for feat in diff.head(5).index:
                direction = "plus eleve" if cluster_means[feat] > global_means[feat] else "plus faible"
                pct = abs(cluster_means[feat] - global_means[feat]) / max(abs(global_means[feat]), 1e-6) * 100
                key_features.append({
                    "feature": feat,
                    "cluster_mean": round(float(cluster_means[feat]), 2),
                    "global_mean": round(float(global_means[feat]), 2),
                    "direction": direction,
                    "diff_pct": round(float(pct), 1),
                })

            profiles.append({
                "cluster_id": i,
                "label": f"Segment {i}",
                "size": int((labels == i).sum()),
                "key_features": key_features,
            })

        return profiles

    def _compute_feature_importance(self, X: pd.DataFrame, labels: np.ndarray, feature_names: list) -> dict:
        """Compute feature importance based on between-cluster variance."""
        importances = {}
        for i, col in enumerate(feature_names):
            groups = [X[col][labels == k].values for k in range(max(labels) + 1)]
            groups = [g for g in groups if len(g) > 0]
            if len(groups) >= 2:
                between_var = np.var([g.mean() for g in groups])
                total_var = X[col].var()
                importances[col] = round(float(between_var / max(total_var, 1e-10)), 4)

        return dict(sorted(importances.items(), key=lambda x: x[1], reverse=True)[:20])

    def _assess_confidence(self, sil_score: float, k: int, n_samples: int) -> float:
        score = (sil_score + 1) / 2  # normalize from [-1,1] to [0,1]
        if n_samples < 100:
            score *= 0.7
        if k > 8:
            score *= 0.8
        return round(min(1.0, score), 2)

    def _generate_narrative(self, k, sil_score, sizes, profiles, confidence) -> str:
        lines = [
            f"Segmentation automatique en **{k} groupes** via K-Means.\n",
            f"**Score de silhouette:** {sil_score:.3f} "
            f"({'bonne separation' if sil_score > 0.5 else 'separation moderee' if sil_score > 0.25 else 'separation faible'}).\n",
        ]
        for p in profiles:
            top = p["key_features"][0] if p["key_features"] else None
            if top:
                lines.append(
                    f"- **{p['label']}** ({p['size']} elements): "
                    f"se distingue par '{top['feature']}' {top['direction']} que la moyenne ({top['diff_pct']:.0f}% d'ecart)."
                )
        lines.append(f"\n**Confiance:** {confidence*100:.0f}%.")
        return "\n".join(lines)

    def _generate_recommendations(self, profiles, sizes) -> list[dict]:
        recs = []
        # Find smallest and largest clusters
        largest = max(sizes, key=sizes.get)
        smallest = min(sizes, key=sizes.get)

        recs.append({
            "action": f"Analyser le {smallest} en detail",
            "detail": f"Ce segment est le plus petit ({sizes[smallest]} elements). Il peut representer un niche ou une anomalie.",
            "priority": "moyenne",
        })
        recs.append({
            "action": "Adapter la strategie par segment",
            "detail": f"Chaque segment a un profil distinct. Personnalisez vos actions pour chacun des {len(sizes)} segments.",
            "priority": "haute",
        })
        return recs
