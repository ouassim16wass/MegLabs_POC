import json
from typing import Any

from app.agents.base import BaseAgent


SYSTEM_PROMPT = """Tu es l'Agent Visualisation de DataVox.

Ton role est de choisir et configurer les graphiques les plus adaptes aux resultats d'analyse.

Types de graphiques disponibles:
- bar: barres (comparaisons, rankings)
- line: courbes (evolution temporelle, tendances)
- scatter: nuage de points (correlations, distributions)
- heatmap: carte de chaleur (correlations, matrices)
- pie: camembert (repartition, proportions)
- histogram: histogramme (distributions)
- boxplot: boite a moustaches (distributions par groupe)

Pour chaque visualisation, genere un objet JSON Plotly-compatible:
{{
    "charts": [
        {{
            "type": "bar|line|scatter|heatmap|pie|histogram|boxplot",
            "title": "Titre du graphique",
            "x_label": "Label axe X",
            "y_label": "Label axe Y",
            "data": {{...}},
            "layout": {{...}}
        }}
    ]
}}

Regles:
- Maximum 4 graphiques par reponse
- Choisis le type le plus adapte aux donnees
- Titres et labels en francais
- Couleurs harmonieuses et professionnelles
"""


class VizAgent(BaseAgent):
    """Agent Visualisation — selects and configures optimal charts (§5.2)."""

    def __init__(self):
        super().__init__(name="Agent Visualisation", role="Selection et configuration des visualisations")

    async def process(self, **kwargs) -> dict[str, Any]:
        data = kwargs.get("data", {})
        context = kwargs.get("context", "")
        question = kwargs.get("question", "")

        prompt = f"""Contexte de l'analyse: {context}
Question de l'utilisateur: {question}

Donnees a visualiser:
{json.dumps(data, indent=2, default=str)[:3000]}

Genere les configurations de graphiques optimales pour ces donnees."""

        response = self.call_llm(SYSTEM_PROMPT, prompt)
        response_text = self.extract_text(response)

        try:
            json_str = response_text
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0]
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0]
            charts = json.loads(json_str.strip())
        except (json.JSONDecodeError, IndexError):
            charts = {"charts": []}

        return {"visualizations": charts.get("charts", [])}

    def auto_suggest_charts(self, query_result: dict, column_types: dict) -> list[dict]:
        """Suggest charts based on data structure without calling LLM."""
        charts = []
        columns = query_result.get("columns", [])
        data = query_result.get("data", [])

        if not data or not columns:
            return charts

        numeric_cols = [c for c in columns if column_types.get(c) == "numeric"]
        categorical_cols = [c for c in columns if column_types.get(c) == "categorical"]
        date_cols = [c for c in columns if column_types.get(c) == "datetime"]

        # Time series → line chart
        if date_cols and numeric_cols:
            charts.append({
                "type": "line",
                "title": f"Evolution de {numeric_cols[0]}",
                "data": {
                    "x": [r[date_cols[0]] for r in data],
                    "y": [r[numeric_cols[0]] for r in data],
                    "x_label": date_cols[0],
                    "y_label": numeric_cols[0],
                    "unit": self._guess_unit(numeric_cols[0]),
                },
            })

        # Categorical + numeric → bar chart
        elif categorical_cols and numeric_cols:
            charts.append({
                "type": "bar",
                "title": f"{numeric_cols[0]} par {categorical_cols[0]}",
                "data": {
                    "x": [r[categorical_cols[0]] for r in data],
                    "y": [r[numeric_cols[0]] for r in data],
                    "x_label": categorical_cols[0],
                    "y_label": numeric_cols[0],
                    "unit": self._guess_unit(numeric_cols[0]),
                },
            })

        # Two numeric → scatter
        elif len(numeric_cols) >= 2:
            charts.append({
                "type": "scatter",
                "title": f"{numeric_cols[0]} vs {numeric_cols[1]}",
                "data": {
                    "x": [r[numeric_cols[0]] for r in data],
                    "y": [r[numeric_cols[1]] for r in data],
                    "x_label": numeric_cols[0],
                    "y_label": numeric_cols[1],
                    "unit": self._guess_unit(numeric_cols[1]),
                },
            })

        # Single categorical → pie
        elif len(categorical_cols) == 1 and len(columns) == 2:
            charts.append({
                "type": "pie",
                "title": f"Repartition par {categorical_cols[0]}",
                "data": {
                    "labels": [r[categorical_cols[0]] for r in data],
                    "values": [r[columns[1]] for r in data],
                    "x_label": categorical_cols[0],
                    "y_label": columns[1],
                    "unit": self._guess_unit(columns[1]),
                },
            })

        return charts

    @staticmethod
    def _guess_unit(col_name: str) -> str:
        """Infer unit from column name."""
        name = col_name.lower()
        if any(k in name for k in ("montant", "prix", "cout", "ca", "chiffre", "revenu", "salaire", "budget", "depense", "marge", "benefice", "euro", "eur", "_ht", "_ttc")):
            return "EUR"
        if any(k in name for k in ("pourcent", "taux", "ratio", "pct", "percent", "proportion")):
            return "%"
        if any(k in name for k in ("duree", "jours", "jour", "days", "delai", "age")):
            return "jours"
        if any(k in name for k in ("quantite", "nombre", "nb_", "count", "qty", "qte")):
            return "unites"
        return ""
