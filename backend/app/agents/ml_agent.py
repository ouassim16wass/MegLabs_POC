import json
from typing import Any

from app.agents.base import BaseAgent
from app.ml.classification import ClassificationPipeline
from app.ml.clustering import ClusteringPipeline
from app.ml.forecasting import ForecastingPipeline
from app.eda.profiler import DataProfiler


SYSTEM_PROMPT = """Tu es l'Agent Machine Learning de DataVox.

Ton role est de:
1. Determiner quel type de modele ML est adapte a la demande de l'utilisateur
2. Identifier les colonnes pertinentes dans le dataset
3. Retourner les parametres pour executer le bon pipeline

Le dataset a les colonnes suivantes:
{columns_info}

Types de modeles disponibles:
- classification: prediction d'une categorie (churn, scoring, detection)
- clustering: segmentation en groupes (segments clients, groupes produits)
- forecasting: prevision temporelle (ventes futures, demande, budget)

Reponds en JSON:
{{
    "task": "classification|clustering|forecasting",
    "target_column": "nom_colonne (pour classification)",
    "date_column": "nom_colonne (pour forecasting)",
    "value_column": "nom_colonne (pour forecasting)",
    "n_clusters": null ou nombre (pour clustering),
    "reasoning": "Explication de ton choix en francais"
}}
"""


class MLAgent(BaseAgent):
    """Agent ML — selects, trains, evaluates and interprets ML models (§5.2)."""

    def __init__(self):
        super().__init__(name="Agent ML", role="Selection, entrainement et interpretation des modeles ML")

    async def process(self, **kwargs) -> dict[str, Any]:
        question = kwargs.get("question", "")
        file_path = kwargs.get("file_path", "")
        file_type = kwargs.get("file_type", "csv")
        columns_info = kwargs.get("columns_info", "")

        # Step 1: Determine ML task via Claude
        system = SYSTEM_PROMPT.format(columns_info=columns_info)
        response = self.call_llm(system, question)
        response_text = self.extract_text(response)

        try:
            json_str = response_text
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0]
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0]
            params = json.loads(json_str.strip())
        except (json.JSONDecodeError, IndexError):
            return {"error": "Could not determine ML task", "raw_response": response_text}

        # Step 2: Load data and run pipeline
        profiler = DataProfiler(file_path, file_type)
        df = profiler.load_dataframe()

        task = params.get("task")
        try:
            if task == "classification":
                pipeline = ClassificationPipeline(df, params["target_column"])
                results = pipeline.run()
            elif task == "clustering":
                pipeline = ClusteringPipeline(df, n_clusters=params.get("n_clusters"))
                results = pipeline.run()
            elif task == "forecasting":
                pipeline = ForecastingPipeline(
                    df, params["date_column"], params["value_column"],
                    periods=params.get("forecast_periods", 30),
                )
                results = pipeline.run()
            else:
                return {"error": f"Unknown ML task: {task}"}
        except Exception as e:
            return {"error": f"ML pipeline failed: {str(e)}", "task": task, "params": params}

        results["reasoning"] = params.get("reasoning", "")
        results["agent_trace"] = {"agent": self.name, "task": task, "params": params}
        return results
