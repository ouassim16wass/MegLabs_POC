import pandas as pd
import numpy as np
from typing import Any


class ForecastingPipeline:
    """Time series forecasting pipeline using Prophet (§4.5)."""

    def __init__(self, df: pd.DataFrame, date_column: str, value_column: str, periods: int = 30):
        self.df = df.copy()
        self.date_column = date_column
        self.value_column = value_column
        self.periods = periods
        self._validate()

    def _validate(self):
        if self.date_column not in self.df.columns:
            raise ValueError(f"Colonne date '{self.date_column}' introuvable")
        if self.value_column not in self.df.columns:
            raise ValueError(f"Colonne valeur '{self.value_column}' introuvable")

    def run(self) -> dict[str, Any]:
        from prophet import Prophet
        from sklearn.metrics import mean_absolute_error, mean_squared_error

        # Prepare data for Prophet (requires 'ds' and 'y' columns)
        df_prophet = self.df[[self.date_column, self.value_column]].copy()
        df_prophet.columns = ["ds", "y"]
        df_prophet["ds"] = pd.to_datetime(df_prophet["ds"])
        df_prophet = df_prophet.dropna().sort_values("ds")

        if len(df_prophet) < 10:
            raise ValueError(f"Pas assez de donnees temporelles ({len(df_prophet)} points). Minimum: 10.")

        # Split for evaluation (80/20)
        split_idx = int(len(df_prophet) * 0.8)
        train = df_prophet.iloc[:split_idx]
        test = df_prophet.iloc[split_idx:]

        # Train Prophet
        model = Prophet(
            yearly_seasonality="auto",
            weekly_seasonality="auto",
            daily_seasonality=False,
            changepoint_prior_scale=0.05,
        )
        model.fit(train)

        # Evaluate on test set
        test_forecast = model.predict(test[["ds"]])
        y_true = test["y"].values
        y_pred = test_forecast["yhat"].values

        mae = round(float(mean_absolute_error(y_true, y_pred)), 4)
        rmse = round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 4)
        mape = round(float(np.mean(np.abs((y_true - y_pred) / np.where(y_true == 0, 1, y_true))) * 100), 2)

        # Forecast future
        future = model.make_future_dataframe(periods=self.periods)
        forecast = model.predict(future)

        # Extract forecast data
        forecast_data = forecast[["ds", "yhat", "yhat_lower", "yhat_upper"]].tail(self.periods)
        historical_data = df_prophet[["ds", "y"]].copy()

        # Trend analysis
        trend = self._analyze_trend(df_prophet, forecast)

        # Seasonality
        seasonality = self._analyze_seasonality(model, forecast)

        # Confidence
        confidence = self._assess_confidence(mape, len(df_prophet))

        # Narrative
        narrative = self._generate_narrative(mae, rmse, mape, trend, seasonality, self.periods, confidence)

        # Visualizations
        visualizations = [
            {
                "type": "line",
                "title": f"Prevision de {self.value_column} sur {self.periods} periodes",
                "data": {
                    "historical_x": historical_data["ds"].dt.strftime("%Y-%m-%d").tolist(),
                    "historical_y": historical_data["y"].tolist(),
                    "forecast_x": forecast_data["ds"].dt.strftime("%Y-%m-%d").tolist(),
                    "forecast_y": forecast_data["yhat"].round(2).tolist(),
                    "lower_bound": forecast_data["yhat_lower"].round(2).tolist(),
                    "upper_bound": forecast_data["yhat_upper"].round(2).tolist(),
                    "x_label": self.date_column,
                    "y_label": self.value_column,
                    "unit": self._guess_unit(self.value_column),
                },
            },
        ]

        if seasonality.get("weekly"):
            visualizations.append({
                "type": "line",
                "title": "Saisonnalite hebdomadaire",
                "data": {**seasonality["weekly"], "x_label": "Jour", "y_label": "Effet saisonnier"},
            })

        return {
            "model_type": "prophet",
            "metrics": {
                "mae": mae,
                "rmse": rmse,
                "mape_pct": mape,
            },
            "results": {
                "n_historical_points": len(df_prophet),
                "forecast_periods": self.periods,
                "trend": trend,
                "seasonality": {k: v for k, v in seasonality.items() if k != "weekly"},
            },
            "feature_importance": None,
            "visualizations": visualizations,
            "narrative": narrative,
            "confidence_score": confidence,
            "recommendations": self._generate_recommendations(trend, mape),
        }

    @staticmethod
    def _guess_unit(col_name: str) -> str:
        name = col_name.lower()
        if any(k in name for k in ("montant", "prix", "cout", "ca", "chiffre", "revenu", "salaire", "budget", "depense", "marge", "benefice", "euro", "eur", "_ht", "_ttc")):
            return "EUR"
        if any(k in name for k in ("pourcent", "taux", "ratio", "pct", "percent")):
            return "%"
        if any(k in name for k in ("duree", "jours", "jour", "days", "delai")):
            return "jours"
        if any(k in name for k in ("quantite", "nombre", "nb_", "count", "qty", "qte")):
            return "unites"
        return ""

    def _analyze_trend(self, historical: pd.DataFrame, forecast: pd.DataFrame) -> dict:
        """Analyze overall trend direction and strength."""
        recent = historical.tail(int(len(historical) * 0.3))
        if len(recent) < 2:
            return {"direction": "stable", "strength": "faible"}

        slope = np.polyfit(range(len(recent)), recent["y"].values, 1)[0]
        mean_val = recent["y"].mean()
        pct_change = (slope * len(recent)) / max(abs(mean_val), 1e-6) * 100

        if pct_change > 5:
            direction = "hausse"
        elif pct_change < -5:
            direction = "baisse"
        else:
            direction = "stable"

        strength = "forte" if abs(pct_change) > 20 else "moderee" if abs(pct_change) > 10 else "faible"

        return {
            "direction": direction,
            "strength": strength,
            "recent_change_pct": round(float(pct_change), 1),
        }

    def _analyze_seasonality(self, model, forecast) -> dict:
        """Extract seasonality patterns from Prophet model."""
        result = {}
        components = ["yearly", "weekly"]
        for comp in components:
            if comp in forecast.columns:
                result[f"{comp}_detected"] = True

        return result

    def _assess_confidence(self, mape: float, n_points: int) -> float:
        score = max(0, 1 - mape / 100)
        if n_points < 30:
            score *= 0.6
        elif n_points < 100:
            score *= 0.8
        return round(min(1.0, score), 2)

    def _generate_narrative(self, mae, rmse, mape, trend, seasonality, periods, confidence) -> str:
        return (
            f"Prevision sur **{periods} periodes** avec Prophet.\n\n"
            f"**Precision du modele:**\n"
            f"- Erreur absolue moyenne (MAE): {mae:.2f}\n"
            f"- RMSE: {rmse:.2f}\n"
            f"- MAPE: {mape:.1f}% {'(bonne precision)' if mape < 10 else '(precision moderee)' if mape < 25 else '(precision faible)'}\n\n"
            f"**Tendance:** {trend['direction']} ({trend['strength']}) — "
            f"variation de {trend['recent_change_pct']:+.1f}% sur la periode recente.\n\n"
            f"**Confiance:** {confidence*100:.0f}%."
        )

    def _generate_recommendations(self, trend, mape) -> list[dict]:
        recs = []
        if trend["direction"] == "baisse":
            recs.append({
                "action": "Investiguer la cause de la baisse",
                "detail": f"Tendance a la baisse detectee ({trend['recent_change_pct']:+.1f}%). Identifier les facteurs.",
                "priority": "haute",
            })
        if mape > 20:
            recs.append({
                "action": "Ameliorer les donnees pour la prevision",
                "detail": "La precision est limitee. Ajouter plus d'historique ou des variables explicatives ameliorerait le modele.",
                "priority": "moyenne",
            })
        recs.append({
            "action": "Mettre a jour regulierement",
            "detail": "Re-entrainer le modele chaque mois avec les nouvelles donnees pour maintenir la precision.",
            "priority": "moyenne",
        })
        return recs
