import os
import re
import uuid
import json
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.core.database import get_db
from app.core.auth import get_current_user
from app.core.config import get_settings
from app.models.dataset import Dataset
from app.models.workspace import Workspace
from app.eda.profiler import DataProfiler
from app.eda.cleaner import DataCleaner
from app.eda.quality_score import DataQualityAnalyzer
from app.eda.stats_tests import StatisticalTester
from app.agents.writer_agent import WriterAgent
from pydantic import BaseModel

router = APIRouter()


class AnalysisAxis(BaseModel):
    question: str
    type: str
    description: str


class BIDashboardRequest(BaseModel):
    selected_axes: list[AnalysisAxis]


class MergeRequest(BaseModel):
    dataset_ids: list[str]
    workspace_id: str


settings = get_settings()


def sanitize(obj):
    """Convert numpy types to Python native for JSON serialization."""
    if isinstance(obj, dict):
        return {k: sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.bool_):
        return bool(obj)
    return obj


@router.post("/upload")
async def upload_dataset(
    workspace_id: str = Form(...),
    file: UploadFile = File(...),
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    allowed_types = {".csv", ".xlsx", ".xls", ".json", ".parquet"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed_types:
        raise HTTPException(status_code=400, detail=f"File type {ext} not supported. Allowed: {allowed_types}")

    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > settings.MAX_UPLOAD_SIZE_MB:
        raise HTTPException(status_code=400, detail=f"File too large ({size_mb:.1f}MB). Max: {settings.MAX_UPLOAD_SIZE_MB}MB")

    # Verify workspace exists
    workspace = await db.get(Workspace, workspace_id)
    if not workspace:
        raise HTTPException(status_code=404, detail="Workspace not found")

    file_id = str(uuid.uuid4())
    upload_dir = os.path.join(settings.UPLOAD_DIR, workspace_id)
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, f"{file_id}{ext}")

    with open(file_path, "wb") as f:
        f.write(content)

    # Handle duplicate dataset names by appending a suffix
    base_name = file.filename.rsplit(".", 1)[0]
    dataset_name = base_name
    existing = await db.execute(
        select(Dataset).where(Dataset.workspace_id == workspace_id, Dataset.name == dataset_name)
    )
    if existing.scalars().first():
        suffix = 1
        while True:
            dataset_name = f"{base_name} ({suffix})"
            dup_check = await db.execute(
                select(Dataset).where(Dataset.workspace_id == workspace_id, Dataset.name == dataset_name)
            )
            if not dup_check.scalars().first():
                break
            suffix += 1

    dataset = Dataset(
        workspace_id=workspace_id,
        name=dataset_name,
        original_filename=file.filename,
        file_path=file_path,
        file_type=ext.lstrip("."),
        file_size_bytes=len(content),
        upload_status="processing",
    )
    db.add(dataset)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="A dataset with this name already exists in this workspace")

    try:
        profiler = DataProfiler(file_path, ext.lstrip("."))
        profile = profiler.run_full_profile()

        dataset.row_count = profile["row_count"]
        dataset.column_count = profile["column_count"]
        dataset.column_types = profile["column_types"]
        dataset.profiling_summary = profile["profiling_summary"]
        dataset.quality_score = profile["quality_score"]

        # Auto-generate AI summary
        try:
            writer = WriterAgent()
            summary_result = await writer.generate_summary(profile, f"Dataset: {file.filename}")
            dataset.natural_summary = summary_result.get("summary", "")
        except Exception:
            dataset.natural_summary = None

        dataset.upload_status = "ready"
    except Exception as e:
        dataset.upload_status = "error"
        raise HTTPException(status_code=500, detail=f"Profiling failed: {str(e)}")

    return {
        "id": str(dataset.id),
        "name": dataset.name,
        "row_count": dataset.row_count,
        "column_count": dataset.column_count,
        "column_types": dataset.column_types,
        "profiling_summary": dataset.profiling_summary,
        "quality_score": dataset.quality_score,
        "natural_summary": dataset.natural_summary,
        "status": dataset.upload_status,
    }


@router.get("/workspace/{workspace_id}")
async def list_datasets(workspace_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Dataset).where(Dataset.workspace_id == workspace_id))
    datasets = result.scalars().all()
    return [
        {
            "id": str(d.id),
            "name": d.name,
            "original_filename": d.original_filename,
            "file_type": d.file_type,
            "row_count": d.row_count,
            "column_count": d.column_count,
            "quality_score": d.quality_score,
            "status": d.upload_status,
            "created_at": d.created_at.isoformat(),
        }
        for d in datasets
    ]


@router.delete("/{dataset_id}")
async def delete_dataset(dataset_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    # Delete file from disk
    if dataset.file_path and os.path.exists(dataset.file_path):
        os.remove(dataset.file_path)
    await db.delete(dataset)
    return {"message": "Dataset supprime"}


@router.get("/{dataset_id}")
async def get_dataset(dataset_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return {
        "id": str(dataset.id),
        "name": dataset.name,
        "original_filename": dataset.original_filename,
        "file_path": dataset.file_path,
        "file_type": dataset.file_type,
        "row_count": dataset.row_count,
        "column_count": dataset.column_count,
        "column_types": dataset.column_types,
        "profiling_summary": dataset.profiling_summary,
        "quality_score": dataset.quality_score,
        "natural_summary": dataset.natural_summary,
        "status": dataset.upload_status,
        "ai_analysis": dataset.ai_analysis,
        "bi_dashboard_data": dataset.bi_dashboard_data,
        "last_report": dataset.last_report,
    }


@router.get("/{dataset_id}/preview")
async def preview_dataset(dataset_id: str, rows: int = 100, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()
    preview = df.head(rows)

    return {
        "columns": list(preview.columns),
        "dtypes": {col: str(preview[col].dtype) for col in preview.columns},
        "data": preview.fillna("").to_dict(orient="records"),
        "total_rows": len(df),
    }


@router.post("/{dataset_id}/clean")
async def clean_dataset(dataset_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Run auto-cleaning pipeline on dataset."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()

    cleaner = DataCleaner(df)
    result = cleaner.run_auto_clean()

    # Save cleaned file
    cleaned_path = dataset.file_path.replace(f".{dataset.file_type}", f"_cleaned.{dataset.file_type}")
    cleaned_df = result["cleaned_df"]
    if dataset.file_type == "csv":
        cleaned_df.to_csv(cleaned_path, index=False)
    elif dataset.file_type in ("xlsx", "xls"):
        cleaned_df.to_excel(cleaned_path, index=False)

    # Update dataset to point to cleaned file
    dataset.file_path = cleaned_path
    dataset.row_count = len(cleaned_df)

    # Re-profile cleaned data
    new_profiler = DataProfiler(cleaned_path, dataset.file_type)
    new_profile = new_profiler.run_full_profile()
    dataset.column_types = new_profile["column_types"]
    dataset.profiling_summary = new_profile["profiling_summary"]
    dataset.quality_score = new_profile["quality_score"]

    return sanitize({
        "message": "Nettoyage termine",
        "audit_trail": result["audit_trail"],
        "actions_count": result["actions_count"],
        "rows_before": result["rows_before"],
        "rows_after": result["rows_after"],
        "new_quality_score": new_profile["quality_score"],
    })


@router.get("/{dataset_id}/analyze")
async def auto_analyze_dataset(dataset_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Agent auto-analysis: understand the dataset and propose analysis directions."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    # Build a rich context for the LLM
    profiling = dataset.profiling_summary or {}
    col_types = dataset.column_types or {}
    quality = dataset.quality_score or {}

    # Build column summaries
    col_summaries = []
    for col, stats in profiling.items():
        summary = f"- {col} ({col_types.get(col, 'unknown')}): "
        if stats.get("type") == "numeric":
            summary += f"moy={stats.get('mean')}, min={stats.get('min')}, max={stats.get('max')}, {stats.get('missing_pct', 0)}% manquant"
        elif stats.get("type") == "categorical":
            top = stats.get("top_values", {})
            top_vals = list(top.keys())[:3]
            summary += f"valeurs: {', '.join(str(v) for v in top_vals)}... ({stats.get('unique', '?')} uniques)"
        elif stats.get("type") == "datetime":
            summary += f"de {stats.get('min_date', '?')} a {stats.get('max_date', '?')}"
        else:
            summary += f"{stats.get('unique', '?')} valeurs uniques"
        col_summaries.append(summary)

    context = f"""Dataset: {dataset.name}
{dataset.row_count} lignes, {dataset.column_count} colonnes
Qualite: {quality.get('overall', '?')}%

Colonnes:
{chr(10).join(col_summaries)}"""

    writer = WriterAgent()
    system_prompt = """Tu es l'agent analyste de DataVox. L'utilisateur vient d'uploader un dataset.

Ton role:
1. Resumer ce que contient le dataset en 2-3 phrases
2. Identifier les analyses pertinentes possibles
3. Proposer 5 questions d'analyse concretes que l'utilisateur pourrait poser
4. Indiquer si du Machine Learning serait pertinent et lequel

Reponds en JSON:
{
    "summary": "Resume du dataset",
    "data_quality_note": "Note sur la qualite des donnees",
    "suggested_analyses": [
        {"question": "Question en francais", "type": "descriptive|comparative|predictive|segmentation", "description": "Ce que ca va reveler"}
    ],
    "ml_suggestions": [
        {"task": "classification|regression|decision_tree", "description": "Ce qu'on pourrait predire", "target_column": "colonne cible si applicable"}
    ],
    "cleaning_needed": true/false,
    "cleaning_note": "Ce qu'il faudrait nettoyer"
}"""
    response = writer.call_llm(system_prompt, context)

    text = writer.extract_text(response)
    try:
        json_str = text
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0]
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0]
        analysis = json.loads(json_str.strip())
    except (json.JSONDecodeError, IndexError):
        analysis = {"summary": text, "suggested_analyses": [], "ml_suggestions": []}

    return analysis


@router.get("/{dataset_id}/dashboard")
async def dataset_dashboard(dataset_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Generate dashboard charts from dataset profiling and data."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()
    col_types = dataset.column_types or {}
    charts = []

    # 1. Distribution charts for numeric columns
    numeric_cols = [c for c, t in col_types.items() if t == "numeric" and c in df.columns]
    for col in numeric_cols[:4]:
        hist_data = df[col].dropna()
        counts, bin_edges = np.histogram(hist_data, bins=10)
        labels = [f"{bin_edges[i]:.0f}-{bin_edges[i+1]:.0f}" for i in range(len(counts))]
        charts.append({
            "id": f"dist_{col}",
            "type": "bar",
            "title": f"Distribution: {col}",
            "data": {"x": labels, "y": counts.tolist()},
            "category": "distribution",
        })

    # 2. Top values for categorical columns
    cat_cols = [c for c, t in col_types.items() if t == "categorical" and c in df.columns]
    for col in cat_cols[:4]:
        top = df[col].value_counts().head(8)
        charts.append({
            "id": f"cat_{col}",
            "type": "bar",
            "title": f"Repartition: {col}",
            "data": {"x": top.index.tolist(), "y": top.values.tolist()},
            "category": "repartition",
        })

    # 3. Time series if datetime columns exist
    date_cols = [c for c, t in col_types.items() if t == "datetime" and c in df.columns]
    if date_cols and numeric_cols:
        date_col = date_cols[0]
        val_col = numeric_cols[0]
        try:
            ts_df = df[[date_col, val_col]].dropna().copy()
            ts_df[date_col] = pd.to_datetime(ts_df[date_col])
            ts_df = ts_df.sort_values(date_col)
            # Group by month
            ts_df["period"] = ts_df[date_col].dt.to_period("M").astype(str)
            grouped = ts_df.groupby("period")[val_col].sum()
            charts.append({
                "id": f"ts_{val_col}",
                "type": "line",
                "title": f"Evolution: {val_col} par mois",
                "data": {"x": grouped.index.tolist(), "y": grouped.values.tolist()},
                "category": "evolution",
            })
        except Exception:
            pass

    # 4. Correlation between top numeric columns
    if len(numeric_cols) >= 2:
        corr_pairs = []
        for i in range(min(len(numeric_cols), 5)):
            for j in range(i + 1, min(len(numeric_cols), 5)):
                c1, c2 = numeric_cols[i], numeric_cols[j]
                corr_val = df[[c1, c2]].dropna().corr().iloc[0, 1]
                corr_pairs.append({"pair": f"{c1} / {c2}", "correlation": round(float(corr_val), 3)})
        corr_pairs.sort(key=lambda x: abs(x["correlation"]), reverse=True)
        charts.append({
            "id": "correlations",
            "type": "bar",
            "title": "Correlations entre variables",
            "data": {"x": [p["pair"] for p in corr_pairs[:8]], "y": [p["correlation"] for p in corr_pairs[:8]]},
            "category": "correlation",
        })

    # 5. KPI summary
    kpis = []
    for col in numeric_cols[:6]:
        kpis.append({
            "label": col,
            "total": float(df[col].sum()),
            "mean": float(df[col].mean()),
            "median": float(df[col].median()),
            "min": float(df[col].min()),
            "max": float(df[col].max()),
        })

    return sanitize({
        "charts": charts,
        "kpis": kpis,
        "row_count": len(df),
        "column_count": len(df.columns),
    })


@router.post("/{dataset_id}/bi-dashboard")
async def bi_dashboard(dataset_id: str, body: BIDashboardRequest, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Generate a real BI dashboard based on user-selected analysis axes."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    selected_axes = [a.model_dump() for a in body.selected_axes]
    if not selected_axes:
        raise HTTPException(status_code=400, detail="No analysis axes selected")

    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()
    col_types = dataset.column_types or {}

    numeric_cols = [c for c, t in col_types.items() if t == "numeric" and c in df.columns]
    cat_cols = [c for c, t in col_types.items() if t == "categorical" and c in df.columns]
    date_cols = [c for c, t in col_types.items() if t == "datetime" and c in df.columns]

    # Build data context for the AI to decide what charts to generate
    col_info = []
    for col in df.columns:
        ctype = col_types.get(col, "unknown")
        info = f"{col} ({ctype})"
        if ctype == "numeric":
            info += f" [min={df[col].min()}, max={df[col].max()}, mean={df[col].mean():.1f}]"
        elif ctype == "categorical":
            uniq = df[col].nunique()
            top3 = list(df[col].value_counts().head(3).index)
            info += f" [{uniq} uniques, top: {', '.join(str(v) for v in top3)}]"
        col_info.append(info)

    axes_text = "\n".join(f"- Axe {i+1}: {a['question']} (type: {a['type']})" for i, a in enumerate(selected_axes))

    prompt_context = f"""Dataset: {dataset.name} ({len(df)} lignes, {len(df.columns)} colonnes)

Colonnes disponibles:
{chr(10).join(col_info)}

Axes d'analyse selectionnes par l'utilisateur:
{axes_text}
"""

    writer = WriterAgent()
    system = """Tu es l'agent BI de DataVox. L'utilisateur a selectionne des axes d'analyse.
Tu dois generer des instructions precises pour creer des graphiques BI pertinents.

Pour CHAQUE axe d'analyse, genere 1 a 3 graphiques. Chaque graphique doit specifier:
- Le type de calcul a effectuer sur les donnees reelles
- Les colonnes a utiliser
- Le type de graphique

Reponds STRICTEMENT en JSON (RIEN d'autre, pas de texte avant ou apres):
{
    "analyses": [
        {
            "axis_index": 0,
            "axis_title": "Titre de l'axe",
            "charts": [
                {
                    "title": "Titre EXPLICITE et descriptif (pas 'Segment 1' mais 'Repartition du CA par region')",
                    "chart_type": "bar|line|pie|scatter",
                    "operation": "group_by|correlation|distribution|trend|top_n|cross_tab",
                    "group_column": "colonne de regroupement (si applicable)",
                    "value_column": "colonne de valeur",
                    "agg_function": "sum|mean|count|median",
                    "top_n": 10,
                    "x_label": "Label explicite axe X",
                    "y_label": "Label explicite axe Y",
                    "unit": "EUR|jours|%|unites etc.",
                    "description": "Courte description sous le graphique (1 ligne)"
                }
            ],
            "kpis": [
                {
                    "label": "Nom explicite du KPI",
                    "column": "colonne",
                    "operation": "sum|mean|count|unique|max|min|ratio",
                    "unit": "EUR|jours|%|unites etc.",
                    "description": "Ce que mesure ce KPI concretement"
                }
            ]
        }
    ]
}

IMPORTANT:
- N'utilise QUE les colonnes qui existent dans le dataset
- Les operations doivent etre realisables avec les types de colonnes
- Genere des analyses orientees DECISION, pas juste descriptives
- Pour les segmentations, utilise group_by avec des colonnes categoriques
- Pour les comparatifs, utilise cross_tab ou group_by avec 2 dimensions
- TOUJOURS inclure x_label, y_label et unit dans chaque graphique
- Les titres doivent etre EXPLICITES et descriptifs
- Toujours indiquer l'unite appropriee
"""

    try:
        print(f"[BI-DASHBOARD] Calling LLM for dataset {dataset.name} with {len(selected_axes)} axes...")
        response = writer.call_llm(system, prompt_context, max_tokens=8192)
        text = writer.extract_text(response)
        print(f"[BI-DASHBOARD] LLM response received. stop_reason={getattr(response, 'stop_reason', 'unknown')}, text length={len(text)}")
        # If the response was truncated due to max_tokens, log it
        if hasattr(response, 'stop_reason') and response.stop_reason == 'max_tokens':
            print("[BI-DASHBOARD] WARNING: Response truncated by max_tokens, attempting repair...")
            # Response was truncated — try to fix by closing open braces
            open_braces = text.count('{') - text.count('}')
            open_brackets = text.count('[') - text.count(']')
            # Close any unclosed strings
            if text.rstrip().endswith('"') or text.count('"') % 2 == 1:
                text += '"'
            text += ']' * max(0, open_brackets) + '}' * max(0, open_braces)
    except Exception as e:
        print(f"[BI-DASHBOARD] ERROR calling LLM: {type(e).__name__}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Erreur API IA: {str(e)}")

    # Parse AI response — robust JSON extraction
    ai_plan = None
    json_str = text
    # Try code block extraction
    if "```json" in json_str:
        json_str = json_str.split("```json")[1].split("```")[0]
    elif "```" in json_str:
        json_str = json_str.split("```")[1].split("```")[0]
    try:
        ai_plan = json.loads(json_str.strip())
    except (json.JSONDecodeError, IndexError):
        pass

    # Fallback: find the first { ... } block in the text
    if ai_plan is None:
        match = re.search(r'\{[\s\S]*\}', text)
        if match:
            try:
                ai_plan = json.loads(match.group())
            except json.JSONDecodeError:
                pass

    if ai_plan is None:
        print(f"[BI-DASHBOARD] FAILED to parse JSON. Raw text (first 500 chars): {text[:500]}")
        raise HTTPException(status_code=500, detail="L'IA n'a pas pu generer le plan d'analyse. Reessayez.")

    # Execute the analysis plan and generate real charts
    result_analyses = []

    for analysis in ai_plan.get("analyses", []):
        charts = []
        kpis = []

        for chart_spec in analysis.get("charts", []):
            try:
                chart_data = _execute_chart(df, chart_spec, col_types)
                if chart_data:
                    charts.append(chart_data)
            except Exception:
                continue

        for kpi_spec in analysis.get("kpis", []):
            try:
                kpi_data = _execute_kpi(df, kpi_spec)
                if kpi_data:
                    kpis.append(kpi_data)
            except Exception:
                continue

        result_analyses.append({
            "axis_title": analysis.get("axis_title", ""),
            "insight": "",
            "charts": charts,
            "kpis": kpis,
        })

    # --- SECOND AI CALL: Generate interpretations based on REAL computed data ---
    try:
        charts_summary = []
        for i, analysis in enumerate(result_analyses):
            axis_info = f"\n=== Axe: {analysis['axis_title']} ===\n"
            for j, chart in enumerate(analysis.get("charts", [])):
                cd = chart.get("data", {})
                x_vals = cd.get("x", [])
                y_vals = cd.get("y", [])
                series = cd.get("series", {})
                unit = cd.get("unit", "")
                axis_info += f"\nGraphique {j+1}: {chart.get('title', '')}\n"
                axis_info += f"  Type: {chart.get('type', '')}\n"
                axis_info += f"  Unite: {unit}\n"
                if series:
                    for sname, svals in series.items():
                        pairs = [f"{x_vals[k]}={svals[k]}" for k in range(min(len(x_vals), len(svals), 15))]
                        axis_info += f"  Serie '{sname}': {', '.join(str(p) for p in pairs)}\n"
                elif x_vals and y_vals:
                    pairs = [f"{x_vals[k]}={y_vals[k]}" for k in range(min(len(x_vals), len(y_vals), 15))]
                    axis_info += f"  Donnees: {', '.join(str(p) for p in pairs)}\n"
            for kpi in analysis.get("kpis", []):
                axis_info += f"  KPI - {kpi.get('label', '')}: {kpi.get('value', '')} {kpi.get('unit', '')}\n"
            charts_summary.append(axis_info)

        interp_context = f"""Dataset: {dataset.name} ({len(df)} lignes)

Voici les RESULTATS REELS des graphiques calcules a partir des donnees:
{''.join(charts_summary)}
"""

        interp_system = """Tu es un analyste de donnees senior. On te donne les RESULTATS REELS de graphiques calcules sur un dataset.

Pour CHAQUE graphique, tu dois:
1. Analyser les CHIFFRES REELS et les TENDANCES visibles
2. Identifier les valeurs remarquables (max, min, ecarts, concentrations)
3. Expliquer ce que les donnees MONTRENT CONCRETEMENT
4. Donner une recommandation actionnable basee sur ces chiffres

Pour chaque axe d'analyse, tu dois aussi:
- Ecrire un "insight" de synthese (3-5 phrases) basee sur les donnees reelles

Enfin, identifie les PROBLEMES DE VALEURS dans les donnees et propose des solutions.

IMPORTANT pour les problemes:
- Cherche les INCOHERENCES entre les valeurs (ex: satisfaction elevee mais classifie "a risque")
- Cherche les VALEURS IMPOSSIBLES ou aberrantes (ex: taux de churn 0.13% sur 200 clients = 0.26 client)
- Cherche les CALCULS INCOHERENTS (ex: NPS qui contredit le score de satisfaction)
- Cherche les CLASSIFICATIONS ERRONEES (ex: 100% des clients dans la meme categorie)
- Cherche les CONCENTRATIONS EXCESSIVES et risques business (ex: 37% du CA sur 3 secteurs)
- NE parle PAS de problemes de types de donnees, de valeurs manquantes, de format, ou de qualite technique
- Concentre-toi UNIQUEMENT sur les anomalies METIER et les incoherences LOGIQUES dans les valeurs

Reponds STRICTEMENT en JSON:
{
    "chart_interpretations": [
        {
            "axis_index": 0,
            "insight": "Synthese de cet axe basee sur les chiffres reels (3-5 phrases avec des chiffres concrets)",
            "charts": [
                "Interpretation detaillee du graphique 1 avec les chiffres reels: cite les valeurs max/min, les ecarts, les tendances, les concentrations. Ecris comme un analyste qui presente a un decideur (3-5 phrases)."
            ]
        }
    ],
    "problems_and_solutions": [
        {
            "problem": "Anomalie ou incoherence identifiee dans les VALEURS du dataset (pas les types/formats)",
            "severity": "critique|important|modere",
            "evidence": "Les CHIFFRES concrets qui prouvent cette incoherence (cite les valeurs exactes, les contradictions, les impossibilites mathematiques)",
            "solutions": ["Solution concrete et actionnable 1", "Solution concrete et actionnable 2", "Solution concrete et actionnable 3"],
            "expected_impact": "Impact chiffre attendu si le probleme est corrige"
        }
    ],
    "executive_summary": "Synthese globale avec les chiffres cles REELS (3-5 phrases). Cite les valeurs les plus importantes."
}

REGLES:
- CHAQUE interpretation DOIT citer des chiffres reels du graphique
- Ne sois JAMAIS vague ou generique - toujours des chiffres concrets
- Compare les valeurs entre elles (le premier est X fois plus grand que le dernier, etc.)
- Identifie les concentrations (les 3 premiers representent X% du total, etc.)
- Les problemes doivent citer des chiffres precis comme preuve
- Les problemes doivent etre des INCOHERENCES METIER, pas des problemes techniques de donnees
- Exemples de bons problemes: classification erronee, calcul NPS incoherent, taux impossible, concentration de risque
- Exemples de MAUVAIS problemes (a eviter): valeurs manquantes, types incorrects, colonnes mal formatees"""

        print("[BI-DASHBOARD] Calling LLM for real-data interpretations...")
        interp_response = writer.call_llm(interp_system, interp_context, max_tokens=8192)
        interp_text = writer.extract_text(interp_response)
        print(f"[BI-DASHBOARD] Interpretations received. Length={len(interp_text)}")

        # Handle truncation
        if hasattr(interp_response, 'stop_reason') and interp_response.stop_reason == 'max_tokens':
            open_braces = interp_text.count('{') - interp_text.count('}')
            open_brackets = interp_text.count('[') - interp_text.count(']')
            if interp_text.count('"') % 2 == 1:
                interp_text += '"'
            interp_text += ']' * max(0, open_brackets) + '}' * max(0, open_braces)

        # Parse interpretations
        interp_data = None
        ij = interp_text
        if "```json" in ij:
            ij = ij.split("```json")[1].split("```")[0]
        elif "```" in ij:
            ij = ij.split("```")[1].split("```")[0]
        try:
            interp_data = json.loads(ij.strip())
        except (json.JSONDecodeError, IndexError):
            match = re.search(r'\{[\s\S]*\}', interp_text)
            if match:
                try:
                    interp_data = json.loads(match.group())
                except json.JSONDecodeError:
                    pass

        # Apply interpretations to results
        if interp_data:
            for ci in interp_data.get("chart_interpretations", []):
                idx = ci.get("axis_index", 0)
                if idx < len(result_analyses):
                    result_analyses[idx]["insight"] = ci.get("insight", "")
                    chart_interps = ci.get("charts", [])
                    for j, interp in enumerate(chart_interps):
                        if j < len(result_analyses[idx]["charts"]):
                            result_analyses[idx]["charts"][j]["interpretation"] = interp

            problems = interp_data.get("problems_and_solutions", [])
            executive = interp_data.get("executive_summary", "")
        else:
            problems = []
            executive = ""
    except Exception as e:
        print(f"[BI-DASHBOARD] Interpretation call failed: {type(e).__name__}: {str(e)}")
        problems = []
        executive = ""

    return sanitize({
        "analyses": result_analyses,
        "problems_and_solutions": problems,
        "executive_summary": executive,
        "row_count": len(df),
        "column_count": len(df.columns),
    })


def _execute_chart(df: pd.DataFrame, spec: dict, col_types: dict) -> dict | None:
    """Execute a chart specification against real data."""
    op = spec.get("operation", "group_by")
    chart_type = spec.get("chart_type", "bar")
    title = spec.get("title", "")
    group_col = spec.get("group_column")
    value_col = spec.get("value_column")
    agg = spec.get("agg_function", "sum")
    top_n = spec.get("top_n", 10)

    # Labels and units from AI
    x_label = spec.get("x_label", "")
    y_label = spec.get("y_label", "")
    unit = spec.get("unit", "")

    def _make_data(x_vals, y_vals, **extra):
        d = {"x": x_vals, "y": y_vals}
        if x_label: d["x_label"] = x_label
        if y_label: d["y_label"] = y_label
        if unit: d["unit"] = unit
        d.update(extra)
        return d

    if op == "group_by" and group_col and value_col:
        if group_col not in df.columns or value_col not in df.columns:
            return None
        grouped = df.groupby(group_col)[value_col].agg(agg).sort_values(ascending=False).head(top_n)
        return {
            "type": chart_type,
            "title": title,
            "data": _make_data([str(v) for v in grouped.index.tolist()], grouped.values.tolist()),
            "description": spec.get("description", ""),
            "interpretation": spec.get("interpretation", ""),
        }

    elif op == "distribution" and value_col:
        if value_col not in df.columns:
            return None
        data = df[value_col].dropna()
        if col_types.get(value_col) == "numeric":
            counts, edges = np.histogram(data, bins=10)
            labels = [f"{edges[i]:.0f}-{edges[i+1]:.0f}" for i in range(len(counts))]
            return {
                "type": "bar",
                "title": title,
                "data": _make_data(labels, counts.tolist()),
                "description": spec.get("description", ""),
            "interpretation": spec.get("interpretation", ""),
            }
        else:
            vc = data.value_counts().head(top_n)
            return {
                "type": chart_type,
                "title": title,
                "data": _make_data([str(v) for v in vc.index.tolist()], vc.values.tolist()),
                "description": spec.get("description", ""),
            "interpretation": spec.get("interpretation", ""),
            }

    elif op == "trend" and value_col:
        if value_col not in df.columns:
            return None
        date_col = spec.get("group_column")
        if date_col and date_col in df.columns:
            try:
                ts = df[[date_col, value_col]].dropna().copy()
                ts[date_col] = pd.to_datetime(ts[date_col])
                ts = ts.sort_values(date_col)
                ts["period"] = ts[date_col].dt.to_period("M").astype(str)
                grouped = ts.groupby("period")[value_col].agg(agg)
                return {
                    "type": "line",
                    "title": title,
                    "data": _make_data(grouped.index.tolist(), grouped.values.tolist()),
                    "description": spec.get("description", ""),
            "interpretation": spec.get("interpretation", ""),
                }
            except Exception:
                return None

    elif op == "correlation" and group_col and value_col:
        if group_col not in df.columns or value_col not in df.columns:
            return None
        clean = df[[group_col, value_col]].dropna()
        sample = clean.sample(min(200, len(clean)))
        return {
            "type": "scatter",
            "title": title,
            "data": _make_data(sample[group_col].tolist(), sample[value_col].tolist()),
            "description": spec.get("description", ""),
            "interpretation": spec.get("interpretation", ""),
        }

    elif op == "top_n" and group_col and value_col:
        if group_col not in df.columns or value_col not in df.columns:
            return None
        top = df.groupby(group_col)[value_col].agg(agg).sort_values(ascending=False).head(top_n)
        return {
            "type": chart_type,
            "title": title,
            "data": _make_data([str(v) for v in top.index.tolist()], top.values.tolist()),
            "description": spec.get("description", ""),
            "interpretation": spec.get("interpretation", ""),
        }

    elif op == "cross_tab" and group_col and value_col:
        if group_col not in df.columns or value_col not in df.columns:
            return None
        # Cross-tab: group_col as categories, value_col also categorical -> count
        ct = pd.crosstab(df[group_col], df[value_col])
        # Take top categories
        top_rows = ct.sum(axis=1).sort_values(ascending=False).head(8).index
        top_cols_ct = ct.sum(axis=0).sort_values(ascending=False).head(5).index
        ct = ct.loc[ct.index.isin(top_rows), ct.columns.isin(top_cols_ct)]
        # Flatten for stacked bar
        series = {}
        for c in ct.columns:
            series[str(c)] = ct[c].tolist()
        chart_data = {"x": [str(v) for v in ct.index.tolist()], "series": series}
        if x_label: chart_data["x_label"] = x_label
        if y_label: chart_data["y_label"] = y_label
        if unit: chart_data["unit"] = unit
        return {
            "type": "bar",
            "title": title,
            "data": chart_data,
            "description": spec.get("description", ""),
            "interpretation": spec.get("interpretation", ""),
        }

    return None


def _execute_kpi(df: pd.DataFrame, spec: dict) -> dict | None:
    """Execute a KPI specification against real data."""
    col = spec.get("column")
    op = spec.get("operation", "sum")
    label = spec.get("label", "KPI")

    if col and col not in df.columns:
        return None

    if op == "sum":
        value = float(df[col].sum())
    elif op == "mean":
        value = float(df[col].mean())
    elif op == "count":
        value = int(len(df)) if not col else int(df[col].count())
    elif op == "unique":
        value = int(df[col].nunique()) if col else 0
    elif op == "max":
        value = float(df[col].max())
    elif op == "min":
        value = float(df[col].min())
    elif op == "median":
        value = float(df[col].median())
    elif op == "ratio":
        value = float(df[col].mean()) * 100  # percentage
    else:
        return None

    return {
        "label": label,
        "value": value,
        "unit": spec.get("unit", ""),
        "description": spec.get("description", ""),
            "interpretation": spec.get("interpretation", ""),
    }


class FullReportRequest(BaseModel):
    analysis_result: dict | None = None
    bi_dashboard: dict | None = None


@router.post("/{dataset_id}/full-report")
async def generate_full_report(dataset_id: str, body: FullReportRequest, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Generate a comprehensive AI report using all available dataset context."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()
    col_types = dataset.column_types or {}
    profiling = dataset.profiling_summary or {}
    quality = dataset.quality_score or {}

    # Build rich column summaries
    col_details = []
    numeric_cols = [c for c, t in col_types.items() if t == "numeric" and c in df.columns]
    cat_cols = [c for c, t in col_types.items() if t == "categorical" and c in df.columns]

    for col in df.columns:
        ctype = col_types.get(col, "unknown")
        stats = profiling.get(col, {})
        detail = f"- {col} ({ctype})"
        if ctype == "numeric":
            detail += f": moy={df[col].mean():.2f}, med={df[col].median():.2f}, min={df[col].min()}, max={df[col].max()}, ecart-type={df[col].std():.2f}, manquant={stats.get('missing_pct', 0)}%"
        elif ctype == "categorical":
            vc = df[col].value_counts()
            detail += f": {df[col].nunique()} uniques, top={list(vc.head(5).index)}, manquant={stats.get('missing_pct', 0)}%"
        elif ctype == "datetime":
            detail += f": de {stats.get('min_date', '?')} a {stats.get('max_date', '?')}"
        col_details.append(detail)

    # Key statistics
    key_stats = []
    for col in numeric_cols[:8]:
        key_stats.append(f"{col}: total={df[col].sum():.0f}, moy={df[col].mean():.2f}, med={df[col].median():.2f}")

    # Correlations between numeric columns
    corr_info = []
    if len(numeric_cols) >= 2:
        for i in range(min(len(numeric_cols), 6)):
            for j in range(i + 1, min(len(numeric_cols), 6)):
                c1, c2 = numeric_cols[i], numeric_cols[j]
                corr = df[[c1, c2]].dropna().corr().iloc[0, 1]
                if abs(corr) > 0.3:
                    corr_info.append(f"{c1} / {c2}: r={corr:.3f}")

    # Categorical distributions
    cat_info = []
    for col in cat_cols[:5]:
        vc = df[col].value_counts().head(5)
        total = len(df)
        top_items = [f"{v}: {c} ({c/total*100:.1f}%)" for v, c in zip(vc.index, vc.values)]
        cat_info.append(f"{col}: {', '.join(top_items)}")

    # Build analysis context
    analysis_ctx = ""
    if body.analysis_result:
        ar = body.analysis_result
        analysis_ctx = f"""
Analyse IA precedente:
- Resume: {ar.get('summary', 'N/A')}
- Qualite des donnees: {ar.get('data_quality_note', 'N/A')}
- Nettoyage necessaire: {ar.get('cleaning_needed', False)}
- Note nettoyage: {ar.get('cleaning_note', 'N/A')}
- Axes d'analyse suggeres:
"""
        for s in ar.get('suggested_analyses', []):
            analysis_ctx += f"  * {s.get('question', '')} ({s.get('type', '')}) - {s.get('description', '')}\n"
        for ml in ar.get('ml_suggestions', []):
            analysis_ctx += f"  * ML: {ml.get('task', '')} - {ml.get('description', '')}\n"

    # Build BI dashboard context
    bi_ctx = ""
    if body.bi_dashboard:
        bi = body.bi_dashboard
        bi_ctx = "\nResultats du Dashboard BI:\n"

        # Executive summary from dashboard
        if bi.get('executive_summary'):
            bi_ctx += f"\nSynthese executive du dashboard: {bi['executive_summary']}\n"

        for analysis in bi.get('analyses', []):
            bi_ctx += f"\nAxe: {analysis.get('axis_title', '')}\n"
            bi_ctx += f"Insight: {analysis.get('insight', '')}\n"
            for kpi in analysis.get('kpis', []):
                bi_ctx += f"  KPI - {kpi.get('label', '')}: {kpi.get('value', '')} ({kpi.get('description', '')})\n"
            for chart in analysis.get('charts', []):
                bi_ctx += f"  Graphique - {chart.get('title', '')}: {chart.get('description', '')}\n"
                if chart.get('interpretation'):
                    bi_ctx += f"    Interpretation: {chart['interpretation']}\n"
                chart_data = chart.get('data', {})
                x = chart_data.get('x', [])[:5]
                y = chart_data.get('y', [])[:5]
                if x and y:
                    pairs = [f"{x[i]}={y[i]}" for i in range(min(len(x), len(y)))]
                    bi_ctx += f"    Donnees: {', '.join(str(p) for p in pairs)}...\n"

        # Problems and solutions from dashboard
        problems = bi.get('problems_and_solutions', [])
        if problems:
            bi_ctx += "\nProblemes identifies par le dashboard:\n"
            for p in problems:
                bi_ctx += f"  - PROBLEME ({p.get('severity', 'modere')}): {p.get('problem', '')}\n"
                bi_ctx += f"    Evidence: {p.get('evidence', '')}\n"
                for sol in p.get('solutions', []):
                    bi_ctx += f"    Solution: {sol}\n"
                bi_ctx += f"    Impact attendu: {p.get('expected_impact', '')}\n"

    prompt_context = f"""=== DATASET: {dataset.name} ===
Fichier: {dataset.original_filename}
Dimensions: {dataset.row_count} lignes x {dataset.column_count} colonnes
Score qualite global: {quality.get('overall', 'N/A')}%
- Completude: {quality.get('completeness', 'N/A')}%
- Unicite: {quality.get('uniqueness', 'N/A')}%
- Validite: {quality.get('validity', 'N/A')}%
- Coherence: {quality.get('consistency', 'N/A')}%

=== COLONNES ===
{chr(10).join(col_details)}

=== STATISTIQUES CLES ===
{chr(10).join(key_stats)}

=== CORRELATIONS NOTABLES ===
{chr(10).join(corr_info) if corr_info else 'Aucune correlation forte detectee'}

=== DISTRIBUTIONS CATEGORIQUES ===
{chr(10).join(cat_info)}
{analysis_ctx}
{bi_ctx}
"""

    writer = WriterAgent()
    system = """Tu es l'Agent Redacteur Senior de DataVox. Tu rediges des rapports d'analyse de donnees complets et professionnels.

Genere un rapport TRES DETAILLE et COMPLET en JSON avec ces sections:

{
    "title": "Titre du rapport",
    "date": "Date",
    "executive_summary": "Resume executif de 3-5 paragraphes: conclusions majeures, chiffres cles, decisions suggerees",
    "context_scope": "Contexte detaille: source des donnees, periode couverte, perimetre, objectifs de l'analyse",
    "data_quality": {
        "score": 85,
        "summary": "Evaluation detaillee de la qualite",
        "issues": ["liste des problemes identifies"],
        "actions_taken": ["nettoyages effectues"]
    },
    "descriptive_analysis": {
        "overview": "Vue d'ensemble narrative des donnees",
        "key_figures": [
            {"label": "Nom", "value": "Valeur", "interpretation": "Ce que ca signifie"}
        ],
        "distributions": "Analyse des distributions des variables principales",
        "temporal_analysis": "Analyse temporelle si applicable"
    },
    "deep_analysis": {
        "segmentation": "Analyse de segmentation detaillee si applicable",
        "correlations": "Analyse des correlations et relations entre variables",
        "patterns": "Patterns et tendances identifies",
        "comparisons": "Analyses comparatives entre segments/categories"
    },
    "insights_anomalies": [
        {"title": "Titre de l'insight", "description": "Description detaillee", "impact": "fort|moyen|faible", "type": "insight|anomalie|opportunite"}
    ],
    "recommendations": [
        {"action": "Action concrete", "impact": "Description de l'impact attendu", "priority": "immediat|court_terme|long_terme", "effort": "faible|moyen|eleve", "kpi_impact": "KPI affecte"}
    ],
    "next_steps": [
        {"step": "Prochaine etape", "description": "Pourquoi et comment"}
    ],
    "limitations": "Limitations detaillees, biais potentiels, ce qu'on ne peut PAS conclure",
    "methodology": "Methodologie utilisee: types d'analyses, outils, approche",
    "confidence_level": "haute|moyenne|faible",
    "confidence_explanation": "Justification du niveau de confiance"
}

REGLES:
- Ecris en francais professionnel mais accessible
- Sois TRES detaille et specifique avec les chiffres du dataset
- Chaque insight doit citer des chiffres concrets
- Les recommandations doivent etre ACTIONNABLES avec des KPIs mesurables
- Le resume executif doit pouvoir etre lu seul par un decideur
- Inclus au minimum 5 insights et 5 recommandations
- Cite les correlations, les distributions, les tendances
- Si des donnees de dashboard BI sont fournies, integre leurs graphiques, interpretations, et problemes/solutions dans le rapport
- Si des problemes ont ete identifies dans le dashboard, les reprendre dans les insights et recommandations"""

    try:
        response = writer.call_llm(system, prompt_context, max_tokens=8192)
        text = writer.extract_text(response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur API IA: {str(e)}")

    # Parse AI response
    try:
        json_str = text
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0]
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0]
        report = json.loads(json_str.strip())
    except (json.JSONDecodeError, IndexError):
        report = {
            "title": f"Rapport d'analyse - {dataset.name}",
            "executive_summary": text,
            "confidence_level": "moyenne",
        }

    # Persist report in dataset
    dataset.last_report = report

    return report


class SaveStateRequest(BaseModel):
    ai_analysis: dict | None = None
    bi_dashboard_data: dict | None = None


@router.post("/{dataset_id}/save-state")
async def save_dataset_state(dataset_id: str, body: SaveStateRequest, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Persist analysis and dashboard state so it's not lost on refresh."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    if body.ai_analysis is not None:
        dataset.ai_analysis = body.ai_analysis
    if body.bi_dashboard_data is not None:
        dataset.bi_dashboard_data = body.bi_dashboard_data

    return {"message": "State saved"}


@router.post("/{dataset_id}/report-pdf")
async def generate_report_pdf(dataset_id: str, body: dict, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Generate a PDF from report data."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.colors import HexColor
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.units import mm
    from fastapi.responses import FileResponse

    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    report = body.get("report", {})
    if not report:
        raise HTTPException(status_code=400, detail="No report data provided")

    # Create PDF
    upload_dir = os.path.join(settings.UPLOAD_DIR, "reports")
    os.makedirs(upload_dir, exist_ok=True)
    pdf_path = os.path.join(upload_dir, f"rapport_{dataset_id}_{uuid.uuid4().hex[:8]}.pdf")

    doc = SimpleDocTemplate(pdf_path, pagesize=A4, topMargin=20*mm, bottomMargin=20*mm, leftMargin=20*mm, rightMargin=20*mm)

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportTitle", fontSize=20, leading=24, spaceAfter=12, textColor=HexColor("#1e293b"), fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="SectionTitle", fontSize=14, leading=18, spaceBefore=16, spaceAfter=8, textColor=HexColor("#3b82f6"), fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="SubSection", fontSize=11, leading=14, spaceBefore=10, spaceAfter=4, textColor=HexColor("#475569"), fontName="Helvetica-Bold"))
    styles.add(ParagraphStyle(name="BodyText2", fontSize=10, leading=14, spaceAfter=6, textColor=HexColor("#334155")))
    styles.add(ParagraphStyle(name="SmallText", fontSize=9, leading=12, textColor=HexColor("#64748b")))

    elements = []

    # Title
    elements.append(Paragraph(report.get("title", "Rapport d'Analyse DataVox"), styles["ReportTitle"]))
    elements.append(Paragraph(f"Date: {report.get('date', 'N/A')} | Confiance: {report.get('confidence_level', 'N/A')}", styles["SmallText"]))
    elements.append(Spacer(1, 12))

    # Executive Summary
    if report.get("executive_summary"):
        elements.append(Paragraph("1. Resume Executif", styles["SectionTitle"]))
        for para in str(report["executive_summary"]).split("\n"):
            if para.strip():
                elements.append(Paragraph(para.strip(), styles["BodyText2"]))
        elements.append(Spacer(1, 8))

    # Context
    if report.get("context_scope"):
        elements.append(Paragraph("2. Contexte & Perimetre", styles["SectionTitle"]))
        for para in str(report["context_scope"]).split("\n"):
            if para.strip():
                elements.append(Paragraph(para.strip(), styles["BodyText2"]))
        elements.append(Spacer(1, 8))

    # Data Quality
    dq = report.get("data_quality")
    if dq and isinstance(dq, dict):
        elements.append(Paragraph("3. Qualite des Donnees", styles["SectionTitle"]))
        elements.append(Paragraph(f"Score: {dq.get('score', 'N/A')}%", styles["BodyText2"]))
        if dq.get("summary"):
            elements.append(Paragraph(str(dq["summary"]), styles["BodyText2"]))
        if dq.get("issues"):
            elements.append(Paragraph("Problemes identifies:", styles["SubSection"]))
            for issue in dq["issues"]:
                elements.append(Paragraph(f"  - {issue}", styles["SmallText"]))
        elements.append(Spacer(1, 8))

    # Descriptive Analysis
    da = report.get("descriptive_analysis")
    if da:
        elements.append(Paragraph("4. Analyse Descriptive", styles["SectionTitle"]))
        if isinstance(da, str):
            elements.append(Paragraph(da, styles["BodyText2"]))
        elif isinstance(da, dict):
            if da.get("overview"):
                for para in str(da["overview"]).split("\n"):
                    if para.strip():
                        elements.append(Paragraph(para.strip(), styles["BodyText2"]))
            if da.get("key_figures") and isinstance(da["key_figures"], list):
                elements.append(Paragraph("Chiffres cles:", styles["SubSection"]))
                for kf in da["key_figures"]:
                    elements.append(Paragraph(f"  {kf.get('label', '')}: {kf.get('value', '')} - {kf.get('interpretation', '')}", styles["SmallText"]))
            if da.get("distributions"):
                elements.append(Paragraph("Distributions:", styles["SubSection"]))
                elements.append(Paragraph(str(da["distributions"]), styles["BodyText2"]))
            if da.get("temporal_analysis"):
                elements.append(Paragraph("Analyse temporelle:", styles["SubSection"]))
                elements.append(Paragraph(str(da["temporal_analysis"]), styles["BodyText2"]))
        elements.append(Spacer(1, 8))

    # Deep Analysis
    deep = report.get("deep_analysis")
    if deep:
        elements.append(Paragraph("5. Analyse Approfondie", styles["SectionTitle"]))
        if isinstance(deep, str):
            elements.append(Paragraph(deep, styles["BodyText2"]))
        elif isinstance(deep, dict):
            for key, label in [("segmentation", "Segmentation"), ("correlations", "Correlations"), ("patterns", "Patterns & Tendances"), ("comparisons", "Comparaisons")]:
                if deep.get(key):
                    elements.append(Paragraph(f"{label}:", styles["SubSection"]))
                    for para in str(deep[key]).split("\n"):
                        if para.strip():
                            elements.append(Paragraph(para.strip(), styles["BodyText2"]))
        elements.append(Spacer(1, 8))

    # Insights
    insights = report.get("insights_anomalies")
    if insights:
        elements.append(Paragraph("6. Insights & Anomalies", styles["SectionTitle"]))
        if isinstance(insights, list):
            for ins in insights:
                title_text = f"{ins.get('title', '')} [{ins.get('type', '')}, impact: {ins.get('impact', '')}]"
                elements.append(Paragraph(title_text, styles["SubSection"]))
                elements.append(Paragraph(str(ins.get("description", "")), styles["BodyText2"]))
        elif isinstance(insights, str):
            elements.append(Paragraph(insights, styles["BodyText2"]))
        elements.append(Spacer(1, 8))

    # Recommendations
    recs = report.get("recommendations")
    if recs and isinstance(recs, list):
        elements.append(Paragraph("7. Recommandations Actionnables", styles["SectionTitle"]))
        for i, rec in enumerate(recs, 1):
            elements.append(Paragraph(f"{i}. {rec.get('action', '')} [Priorite: {rec.get('priority', 'N/A')}]", styles["SubSection"]))
            if rec.get("impact"):
                elements.append(Paragraph(f"Impact: {rec['impact']}", styles["SmallText"]))
            if rec.get("kpi_impact"):
                elements.append(Paragraph(f"KPI: {rec['kpi_impact']}", styles["SmallText"]))
        elements.append(Spacer(1, 8))

    # Next Steps
    steps = report.get("next_steps")
    if steps and isinstance(steps, list):
        elements.append(Paragraph("8. Prochaines Etapes", styles["SectionTitle"]))
        for i, s in enumerate(steps, 1):
            elements.append(Paragraph(f"{i}. {s.get('step', '')} - {s.get('description', '')}", styles["BodyText2"]))
        elements.append(Spacer(1, 8))

    # Limitations
    if report.get("limitations"):
        elements.append(Paragraph("9. Limitations & Biais", styles["SectionTitle"]))
        for para in str(report["limitations"]).split("\n"):
            if para.strip():
                elements.append(Paragraph(para.strip(), styles["BodyText2"]))

    # Methodology
    if report.get("methodology"):
        elements.append(Paragraph("10. Methodologie", styles["SectionTitle"]))
        for para in str(report["methodology"]).split("\n"):
            if para.strip():
                elements.append(Paragraph(para.strip(), styles["BodyText2"]))

    # Footer
    elements.append(Spacer(1, 20))
    elements.append(Paragraph("Rapport genere par DataVox AI Agent", styles["SmallText"]))

    doc.build(elements)

    return FileResponse(pdf_path, filename=f"rapport-{dataset.name}.pdf", media_type="application/pdf")


@router.get("/{dataset_id}/feature-analysis")
async def feature_analysis(dataset_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Analyze dataset features before ML: types, distributions, correlations, missing values, recommendations."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()
    col_types = dataset.column_types or {}

    features = []
    for col in df.columns:
        ctype = col_types.get(col, "unknown")
        info: dict = {
            "name": col,
            "type": ctype,
            "missing": int(df[col].isna().sum()),
            "missing_pct": round(float(df[col].isna().mean() * 100), 1),
            "unique": int(df[col].nunique()),
        }
        if ctype == "numeric":
            info["min"] = round(float(df[col].min()), 2) if not df[col].isna().all() else None
            info["max"] = round(float(df[col].max()), 2) if not df[col].isna().all() else None
            info["mean"] = round(float(df[col].mean()), 2) if not df[col].isna().all() else None
            info["std"] = round(float(df[col].std()), 2) if not df[col].isna().all() else None
            info["median"] = round(float(df[col].median()), 2) if not df[col].isna().all() else None
        elif ctype == "categorical":
            top_vals = df[col].value_counts().head(5)
            info["top_values"] = {str(k): int(v) for k, v in top_vals.items()}
        elif ctype == "datetime":
            non_null = df[col].dropna()
            if len(non_null) > 0:
                info["min_date"] = str(non_null.min())
                info["max_date"] = str(non_null.max())

        features.append(info)

    # Correlations between numeric columns
    numeric_cols = [c for c, t in col_types.items() if t == "numeric" and c in df.columns]
    correlations = []
    if len(numeric_cols) >= 2:
        corr_matrix = df[numeric_cols].corr()
        for i in range(len(numeric_cols)):
            for j in range(i + 1, len(numeric_cols)):
                c1, c2 = numeric_cols[i], numeric_cols[j]
                val = corr_matrix.loc[c1, c2]
                if not pd.isna(val) and abs(val) >= 0.3:
                    correlations.append({
                        "col1": c1,
                        "col2": c2,
                        "correlation": round(float(val), 3),
                        "strength": "forte" if abs(val) >= 0.7 else "moderee" if abs(val) >= 0.5 else "faible",
                    })
        correlations.sort(key=lambda x: abs(x["correlation"]), reverse=True)

    # Potential targets
    potential_targets = []
    for col in df.columns:
        ctype = col_types.get(col, "unknown")
        if ctype == "categorical" and 2 <= df[col].nunique() <= 50:
            potential_targets.append({"column": col, "task": "classification", "n_classes": int(df[col].nunique())})
        elif ctype == "numeric" and df[col].nunique() > 20:
            potential_targets.append({"column": col, "task": "regression", "range": f"{df[col].min():.0f} - {df[col].max():.0f}"})

    date_cols = [c for c, t in col_types.items() if t == "datetime" and c in df.columns]

    # Summary
    summary = {
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "numeric_columns": len(numeric_cols),
        "categorical_columns": len([c for c, t in col_types.items() if t == "categorical"]),
        "datetime_columns": len(date_cols),
        "total_missing": int(df.isna().sum().sum()),
        "missing_pct": round(float(df.isna().mean().mean() * 100), 1),
    }

    return {
        "summary": summary,
        "features": features,
        "correlations": correlations[:20],
        "potential_targets": potential_targets,
    }


class MLSuggestRequest(BaseModel):
    analysis_result: dict | None = None


@router.post("/{dataset_id}/ml-suggestions")
async def ml_suggestions(dataset_id: str, body: MLSuggestRequest, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """AI suggests which ML models to run based on dataset characteristics."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()
    col_types = dataset.column_types or {}

    numeric_cols = [c for c, t in col_types.items() if t == "numeric" and c in df.columns]
    cat_cols = [c for c, t in col_types.items() if t == "categorical" and c in df.columns]
    date_cols = [c for c, t in col_types.items() if t == "datetime" and c in df.columns]

    col_info = []
    for col in df.columns:
        ctype = col_types.get(col, "unknown")
        info = f"{col} ({ctype})"
        if ctype == "numeric":
            info += f" [min={df[col].min()}, max={df[col].max()}, moy={df[col].mean():.1f}, uniques={df[col].nunique()}]"
        elif ctype == "categorical":
            info += f" [{df[col].nunique()} uniques]"
        col_info.append(info)

    analysis_ctx = ""
    if body.analysis_result:
        ar = body.analysis_result
        analysis_ctx = f"\nAnalyse IA precedente: {ar.get('summary', '')}"
        for ml in ar.get('ml_suggestions', []):
            analysis_ctx += f"\n- Suggestion IA: {ml.get('task', '')} - {ml.get('description', '')}"

    context = f"""Dataset: {dataset.name}
{len(df)} lignes, {len(df.columns)} colonnes
Numeriques: {', '.join(numeric_cols)}
Categoriques: {', '.join(cat_cols)}
Dates: {', '.join(date_cols)}

Colonnes:
{chr(10).join(col_info)}
{analysis_ctx}
"""

    writer = WriterAgent()
    system = """Tu es l'agent Data Science de DataVox. Tu parles a un UTILISATEUR NON-TECHNIQUE.
Analyse le dataset et propose des modeles ML pertinents.

3 types de modeles disponibles:
1. **Classification** — Predire une categorie (ex: client fidele ou pas, type de produit, segment)
2. **Regression** — Predire un chiffre (ex: montant de vente, prix, duree)
3. **Arbre de decision** — Trouver les regles logiques qui expliquent un resultat (le plus interpretable)

Pour CHAQUE suggestion:
- Choisis les FEATURES (colonnes) les plus pertinentes pour cette analyse
- Explique POURQUOI chaque feature est utile (en langage simple)
- Explique ce que l'utilisateur va CONCRETEMENT pouvoir faire avec les resultats

Reponds STRICTEMENT en JSON:
{
    "suggestions": [
        {
            "id": "unique_id",
            "title": "Question business que le modele va resoudre (en francais simple)",
            "task": "classification|regression|decision_tree",
            "description": "Explication simple de ce que le modele va faire, comme si tu parlais a un manager",
            "target_column": "colonne_cible",
            "selected_features": ["col1", "col2", "col3"],
            "feature_rationale": "Explication simple: pourquoi ces colonnes sont les bonnes pour repondre a cette question",
            "business_value": "Ce que ca va permettre de faire concretement (decision, optimisation, economie)",
            "complexity": "simple|intermediaire",
            "estimated_quality": "haute|moyenne|faible",
            "plain_explanation": "Explication en 1 phrase de ce que le modele fait, sans aucun terme technique"
        }
    ]
}

REGLES:
- Propose entre 2 et 5 suggestions
- N'utilise QUE les colonnes existantes dans le dataset
- Pour classification: la cible doit etre categorique avec 2-50 classes
- Pour regression: la cible doit etre numerique
- Pour decision_tree: cible categorique ou numerique (prefere ce type quand l'interpretabilite est importante)
- Selectionne entre 3 et 10 features par suggestion (les plus pertinentes, pas toutes)
- NE propose JAMAIS clustering, forecasting, ou neural_network
- Les titres doivent etre des QUESTIONS BUSINESS, pas des termes techniques
- Les descriptions doivent etre comprehensibles par quelqu'un sans formation data
- Priorise les suggestions par valeur business concrete"""

    response = writer.call_llm(system, context)
    text = writer.extract_text(response)

    try:
        json_str = text
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0]
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0]
        result = json.loads(json_str.strip())
    except (json.JSONDecodeError, IndexError):
        result = {"suggestions": []}

    return result


@router.get("/{dataset_id}/stats")
async def dataset_stats(dataset_id: str, col1: str, col2: str = None, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Run statistical test on dataset columns."""
    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()
    tester = StatisticalTester(df)

    return tester.auto_test(col1, col2)


@router.get("/{dataset_id}/export-csv")
async def export_csv(dataset_id: str, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Export dataset as CSV download."""
    from fastapi.responses import StreamingResponse
    import io

    dataset = await db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    profiler = DataProfiler(dataset.file_path, dataset.file_type)
    df = profiler.load_dataframe()

    stream = io.StringIO()
    df.to_csv(stream, index=False)
    stream.seek(0)

    filename = dataset.name.replace(" ", "_") + ".csv"
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/merge")
async def merge_datasets(body: MergeRequest, user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Use AI to detect common columns and merge multiple datasets."""
    if len(body.dataset_ids) < 2:
        raise HTTPException(status_code=400, detail="Au moins 2 datasets requis pour la fusion")

    # Load all datasets
    datasets_info = []
    dataframes = {}
    for ds_id in body.dataset_ids:
        dataset = await db.get(Dataset, ds_id)
        if not dataset:
            raise HTTPException(status_code=404, detail=f"Dataset {ds_id} not found")
        profiler = DataProfiler(dataset.file_path, dataset.file_type)
        df = profiler.load_dataframe()
        dataframes[ds_id] = df
        col_details = []
        for col in df.columns:
            dtype = str(df[col].dtype)
            sample = [str(v) for v in df[col].dropna().head(3).tolist()]
            col_details.append(f"  - {col} ({dtype}): exemples={sample}, uniques={df[col].nunique()}")
        datasets_info.append({
            "id": ds_id,
            "name": dataset.name,
            "rows": len(df),
            "columns": list(df.columns),
            "col_details": col_details,
        })

    # Ask AI to find join strategy
    context = "=== DATASETS A FUSIONNER ===\n"
    for info in datasets_info:
        context += f"\nDataset: {info['name']} ({info['rows']} lignes)\nColonnes:\n"
        context += "\n".join(info["col_details"]) + "\n"

    writer = WriterAgent()
    system = """Tu es l'agent donnees de DataVox. On te donne plusieurs datasets et tu dois determiner la meilleure strategie pour les fusionner.

Analyse les colonnes communes ou similaires entre les datasets pour detecter les cles de jointure.

Reponds STRICTEMENT en JSON:
{
    "strategy": "join" ou "concat",
    "join_type": "inner" ou "left" ou "outer" (si strategy=join),
    "join_columns": [{"left": "col_name_ds1", "right": "col_name_ds2"}],
    "explanation": "Explication de la strategie choisie",
    "warnings": ["Avertissements eventuels"]
}

REGLES:
- Si les datasets ont des colonnes avec des noms identiques ou tres similaires contenant les memes types de valeurs, propose un JOIN
- Si les datasets ont exactement les memes colonnes (meme schema), propose un CONCAT (empilement)
- Choisis le join_type le plus adapte: inner pour ne garder que les correspondances, left pour garder tout le premier dataset, outer pour tout garder
- N'utilise QUE des colonnes qui existent reellement dans les datasets"""

    response = writer.call_llm(system, context)
    text = writer.extract_text(response)

    try:
        json_str = text
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0]
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0]
        ai_plan = json.loads(json_str.strip())
    except (json.JSONDecodeError, IndexError):
        raise HTTPException(status_code=500, detail="L'IA n'a pas pu determiner une strategie de fusion")

    # Execute the merge
    ds_ids = body.dataset_ids
    strategy = ai_plan.get("strategy", "concat")

    if strategy == "concat":
        merged_df = pd.concat(list(dataframes.values()), ignore_index=True)
    else:
        join_type = ai_plan.get("join_type", "inner")
        join_cols = ai_plan.get("join_columns", [])
        if not join_cols:
            merged_df = pd.concat(list(dataframes.values()), ignore_index=True)
        else:
            dfs = list(dataframes.values())
            merged_df = dfs[0]
            for i in range(1, len(dfs)):
                left_on = [jc["left"] for jc in join_cols if jc["left"] in merged_df.columns and jc["right"] in dfs[i].columns]
                right_on = [jc["right"] for jc in join_cols if jc["left"] in merged_df.columns and jc["right"] in dfs[i].columns]
                if left_on and right_on:
                    merged_df = merged_df.merge(dfs[i], left_on=left_on, right_on=right_on, how=join_type, suffixes=("", f"_ds{i+1}"))
                else:
                    merged_df = pd.concat([merged_df, dfs[i]], ignore_index=True)

    # Save merged dataset as CSV
    file_id = str(uuid.uuid4())
    upload_dir = os.path.join(settings.UPLOAD_DIR, body.workspace_id)
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, f"{file_id}.csv")
    merged_df.to_csv(file_path, index=False)

    ds_names = [info["name"] for info in datasets_info]
    merged_name = f"Fusion - {' + '.join(ds_names)}"

    new_dataset = Dataset(
        workspace_id=body.workspace_id,
        name=merged_name,
        original_filename=f"{merged_name}.csv",
        file_path=file_path,
        file_type="csv",
        file_size_bytes=os.path.getsize(file_path),
        upload_status="processing",
    )
    db.add(new_dataset)
    await db.flush()

    try:
        profiler = DataProfiler(file_path, "csv")
        profile = profiler.run_full_profile()
        new_dataset.row_count = profile["row_count"]
        new_dataset.column_count = profile["column_count"]
        new_dataset.column_types = profile["column_types"]
        new_dataset.profiling_summary = profile["profiling_summary"]
        new_dataset.quality_score = profile["quality_score"]
        new_dataset.upload_status = "ready"
    except Exception:
        new_dataset.row_count = len(merged_df)
        new_dataset.column_count = len(merged_df.columns)
        new_dataset.upload_status = "ready"

    return sanitize({
        "id": str(new_dataset.id),
        "name": new_dataset.name,
        "row_count": new_dataset.row_count,
        "column_count": new_dataset.column_count,
        "quality_score": new_dataset.quality_score,
        "strategy": ai_plan,
    })
