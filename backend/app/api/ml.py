from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Optional
from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.config import get_settings
from app.models.dataset import Dataset
from app.models.analysis import Analysis
from app.eda.profiler import DataProfiler
from app.ml.classification import ClassificationPipeline
from app.ml.regression import RegressionPipeline
from app.ml.decision_tree import DecisionTreePipeline
from app.agents.writer_agent import WriterAgent
import json

router = APIRouter()
settings = get_settings()


class MLRequest(BaseModel):
    dataset_id: str
    workspace_id: str
    task: str  # classification, regression, decision_tree
    target_column: Optional[str] = None
    selected_features: Optional[list[str]] = None  # AI-selected features


@router.post("/run")
async def run_ml(body: MLRequest, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    dataset = await db.get(Dataset, body.dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Load data
    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()

    if len(df) < settings.ML_MIN_ROWS:
        raise HTTPException(status_code=400, detail=f"Dataset trop petit ({len(df)} lignes). Minimum: {settings.ML_MIN_ROWS} lignes.")

    if len(df) > settings.ML_MAX_ROWS:
        raise HTTPException(status_code=400, detail=f"Dataset trop grand ({len(df)} lignes). Maximum: {settings.ML_MAX_ROWS} lignes.")

    # If AI selected specific features, filter the dataframe
    if body.selected_features and body.target_column:
        keep_cols = [c for c in body.selected_features if c in df.columns and c != body.target_column]
        if keep_cols:
            keep_cols.append(body.target_column)
            df = df[keep_cols]

    # Run ML pipeline
    try:
        if body.task == "classification":
            if not body.target_column:
                raise HTTPException(status_code=400, detail="Colonne cible requise pour la classification")
            pipeline = ClassificationPipeline(df, body.target_column)
            results = pipeline.run()

        elif body.task == "regression":
            if not body.target_column:
                raise HTTPException(status_code=400, detail="Colonne cible requise pour la regression")
            pipeline = RegressionPipeline(df, body.target_column)
            results = pipeline.run()

        elif body.task == "decision_tree":
            if not body.target_column:
                raise HTTPException(status_code=400, detail="Colonne cible requise pour l'arbre de decision")
            pipeline = DecisionTreePipeline(df, body.target_column)
            results = pipeline.run()

        else:
            raise HTTPException(status_code=400, detail=f"Tache inconnue: {body.task}. Disponibles: classification, regression, decision_tree")

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur pipeline ML: {str(e)}")

    # Generate plain-language explanation using AI
    explanation = await _generate_plain_explanation(results, body.task, dataset.name, len(df))

    # Save analysis
    analysis = Analysis(
        workspace_id=body.workspace_id,
        dataset_id=body.dataset_id,
        analysis_type=body.task,
        status="completed",
        parameters=body.model_dump(),
        results=results.get("results"),
        visualizations=results.get("visualizations"),
        narrative=explanation or results.get("narrative"),
        recommendations=results.get("recommendations"),
        confidence_score=results.get("confidence_score"),
        model_type=results.get("model_type"),
        model_metrics=results.get("metrics"),
        feature_importance=results.get("feature_importance"),
    )
    db.add(analysis)
    await db.flush()

    response = {
        "analysis_id": str(analysis.id),
        "task": body.task,
        "model_type": results.get("model_type"),
        "metrics": results.get("metrics"),
        "feature_importance": results.get("feature_importance"),
        "visualizations": results.get("visualizations"),
        "narrative": explanation or results.get("narrative"),
        "recommendations": results.get("recommendations"),
        "results": results.get("results"),
    }
    if "tree_rules" in results:
        response["tree_rules"] = results["tree_rules"]
    if "tree_text" in results:
        response["tree_text"] = results["tree_text"]

    return response


async def _generate_plain_explanation(results: dict, task: str, dataset_name: str, n_rows: int) -> str | None:
    """Generate a plain-language explanation of ML results for non-technical users."""
    try:
        writer = WriterAgent()

        metrics = results.get("metrics", {})
        feat_imp = results.get("feature_importance", {})
        model_type = results.get("model_type", "")
        top_features = list(feat_imp.keys())[:5] if feat_imp else []
        top_values = [f"{k}: {v*100:.1f}%" for k, v in list(feat_imp.items())[:5]] if feat_imp else []

        tree_rules = results.get("tree_rules", [])
        rules_text = ""
        if tree_rules:
            for r in tree_rules[:5]:
                rules_text += f"- SI {r['conditions']} ALORS {r['prediction']} ({r['samples']} cas)\n"

        context = f"""Dataset: {dataset_name} ({n_rows} lignes)
Tache: {task}
Modele choisi: {model_type}
Metriques: {json.dumps(metrics, ensure_ascii=False)}
Top features: {', '.join(top_values)}
{f'Regles de decision:{chr(10)}{rules_text}' if rules_text else ''}"""

        system = """Tu es un analyste qui explique les resultats de Machine Learning a un DECIDEUR NON-TECHNIQUE.

Ecris une explication en francais, claire et actionnable. Structure:

1. **Ce que le modele fait** (1 phrase simple, pas de jargon)
2. **Fiabilite** (traduis les metriques en langage simple: "Le modele a raison X fois sur 10")
3. **Ce qui influence le plus les resultats** (top 3-5 variables, expliquees simplement)
4. **Ce que ca veut dire concretement** (implications business)
5. **Regles de decision** (si arbre de decision: traduis les regles en langage naturel)

REGLES:
- PAS de termes techniques (pas de R², accuracy, F1, MAE, RMSE, precision, recall)
- Traduis tout en pourcentages simples ou en "X fois sur 10"
- Utilise des analogies si utile
- Chaque point doit etre actionnable
- Maximum 300 mots"""

        response = writer.call_llm(system, context, max_tokens=2048)
        return writer.extract_text(response)
    except Exception as e:
        print(f"[ML] Plain explanation generation failed: {e}")
        return None
