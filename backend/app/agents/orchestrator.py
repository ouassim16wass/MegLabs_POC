import os
import json
import duckdb
from typing import Any

from app.agents.base import BaseAgent

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.agents.data_agent import DataAgent
from app.agents.analyst_agent import AnalystAgent
from app.agents.ml_agent import MLAgent
from app.agents.viz_agent import VizAgent
from app.agents.writer_agent import WriterAgent
from app.eda.profiler import DataProfiler
from app.models.dataset import Dataset
from app.core.database import async_session
from sqlalchemy import select


SYSTEM_PROMPT = """Tu es l'Agent Orchestrateur de DataVox, le point d'entree principal de la plateforme.

Ton role est de:
1. Comprendre l'intention de l'utilisateur
2. Determiner quels agents specialises mobiliser
3. Coordonner leur execution
4. Consolider les resultats en une reponse coherente

Agents disponibles:
- data: acces aux donnees, profiling, nettoyage, requetes SQL
- analyst: analyses statistiques, Text-to-SQL, comparaisons
- ml: machine learning (classification, clustering, prevision)
- viz: generation de visualisations
- writer: redaction de rapports et explications

Analyse le message de l'utilisateur et reponds en JSON:
{{
    "intent": "analytical|predictive|descriptive|comparative|diagnostic|segmentation|report|custom_calculation",
    "agents_needed": ["agent1", "agent2"],
    "plan": "Description du plan d'execution en 1-2 phrases",
    "requires_ml": true/false,
    "requires_visualization": true/false,
    "requires_confirmation": true/false
}}

Si l'utilisateur demande un calcul personnalise, une transformation, ou une modification de la facon dont quelque chose est calcule:
- Mets "requires_confirmation": true
- Mets "intent": "custom_calculation"
- Le systeme proposera l'action a valider avant execution

Datasets disponibles:
{datasets_info}
"""


class OrchestratorAgent(BaseAgent):
    """Agent Orchestrateur — central entry point, decomposes tasks, delegates to agents (§5.1)."""

    def __init__(self):
        super().__init__(name="Agent Orchestrateur", role="Orchestration des agents specialises")
        self.data_agent = DataAgent()
        self.analyst_agent = AnalystAgent()
        self.ml_agent = MLAgent()
        self.viz_agent = VizAgent()
        self.writer_agent = WriterAgent()

    async def process(self, **kwargs) -> dict[str, Any]:
        message = kwargs.get("message", "")
        workspace_id = kwargs.get("workspace_id", "")
        dataset_ids = kwargs.get("dataset_ids", [])
        history = kwargs.get("history", [])
        confirm_action = kwargs.get("confirm_action", False)

        # Detect natural confirmation in message
        confirm_words = {"oui", "yes", "ok", "valide", "valider", "confirme", "confirmer", "execute", "executer", "go", "lance", "vas-y"}
        if message.strip().lower().rstrip(".!") in confirm_words:
            confirm_action = True

        # Load dataset info
        datasets_info = await self._load_datasets_info(dataset_ids)
        columns_info = self._build_columns_info(datasets_info)

        # Step 1: Classify intent
        intent = await self._classify_intent(message, datasets_info)

        # Step 2: Execute plan based on intent
        agent_trace = {"orchestrator_intent": intent}
        result = {"content": "", "visualizations": None, "sql_query": None, "python_code": None, "suggestions": [], "pending_action": None, "agent_trace": agent_trace}

        agents_needed = intent.get("agents_needed", ["analyst"])
        requires_confirmation = intent.get("requires_confirmation", False)

        # Get primary dataset file path
        primary_dataset = datasets_info[0] if datasets_info else None

        if "analyst" in agents_needed and primary_dataset:
            analyst_result = await self.analyst_agent.process(
                question=message,
                file_path=primary_dataset["file_path"],
                columns_info=columns_info,
                dry_run=requires_confirmation and not confirm_action,
            )
            result["sql_query"] = analyst_result.get("sql_query")
            result["suggestions"] = analyst_result.get("suggestions", [])

            # Check if query had an error
            qr = analyst_result.get("query_result")
            if qr and qr.get("error"):
                # SQL failed — give a useful response anyway with real data
                result["content"] = await self._direct_response(message, columns_info, history, datasets_info)
                result["sql_query"] = None
            else:
                result["content"] = analyst_result.get("explanation", "")

            # If confirmation is needed and not yet confirmed, propose the action
            if requires_confirmation and not confirm_action:
                result["pending_action"] = {
                    "description": analyst_result.get("explanation", "Calcul personnalise"),
                    "code": analyst_result.get("sql_query", ""),
                    "action_type": "sql_query",
                }
                result["content"] = (
                    f"Je propose le calcul suivant :\n\n"
                    f"**Methode :** {analyst_result.get('explanation', '')}\n\n"
                    f"**Requete SQL :**\n```sql\n{analyst_result.get('sql_query', '')}\n```\n\n"
                    f"Voulez-vous que j'execute ce calcul ? Repondez **oui** pour valider ou modifiez votre demande."
                )
            else:
                # Auto-suggest visualizations
                if analyst_result.get("query_result") and not analyst_result["query_result"].get("error"):
                    charts = self.viz_agent.auto_suggest_charts(
                        analyst_result["query_result"],
                        primary_dataset.get("column_types", {}),
                    )
                    if charts:
                        result["visualizations"] = charts

            agent_trace["analyst"] = {"sql": result["sql_query"]}

        if "ml" in agents_needed and primary_dataset:
            ml_result = await self.ml_agent.process(
                question=message,
                file_path=primary_dataset["file_path"],
                file_type=primary_dataset.get("file_type", "csv"),
                columns_info=columns_info,
            )
            if not ml_result.get("error"):
                result["content"] = ml_result.get("narrative", result["content"])
                result["visualizations"] = ml_result.get("visualizations", result["visualizations"])
                result["suggestions"] = ml_result.get("recommendations", result["suggestions"])
                agent_trace["ml"] = {
                    "model": ml_result.get("model_type"),
                    "metrics": ml_result.get("metrics"),
                }
            else:
                result["content"] += f"\n\nErreur ML: {ml_result['error']}"

        # If no useful content yet, use Claude directly
        if not result["content"]:
            result["content"] = await self._direct_response(message, columns_info, history, datasets_info)

        # Add post-analysis suggestions (§4.8)
        if not result["suggestions"]:
            result["suggestions"] = self._generate_post_analysis_suggestions(message, intent)

        return result

    async def _classify_intent(self, message: str, datasets_info: list) -> dict:
        """Classify user intent to determine which agents to mobilize."""
        ds_summary = json.dumps([{"name": d.get("name"), "columns": list(d.get("column_types", {}).keys())} for d in datasets_info], default=str)

        system = SYSTEM_PROMPT.format(datasets_info=ds_summary)
        response = self.call_llm(system, message)
        text = self.extract_text(response)

        try:
            json_str = text
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0]
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0]
            return json.loads(json_str.strip())
        except (json.JSONDecodeError, IndexError):
            # Default: analyst agent
            return {"intent": "analytical", "agents_needed": ["analyst"], "requires_ml": False, "requires_visualization": True}

    async def _load_datasets_info(self, dataset_ids: list) -> list[dict]:
        """Load dataset metadata from DB."""
        if not dataset_ids:
            return []

        datasets = []
        async with async_session() as session:
            for did in dataset_ids:
                ds = await session.get(Dataset, did)
                if ds:
                    datasets.append({
                        "id": str(ds.id),
                        "name": ds.name,
                        "file_path": ds.file_path,
                        "file_type": ds.file_type,
                        "column_types": ds.column_types or {},
                        "row_count": ds.row_count,
                        "profiling_summary": ds.profiling_summary,
                    })
        return datasets

    def _build_columns_info(self, datasets: list) -> str:
        """Build a text description of available columns for LLM prompts."""
        if not datasets:
            return "Aucun dataset selectionne."

        lines = []
        for ds in datasets:
            lines.append(f"Dataset: {ds['name']} ({ds.get('row_count', '?')} lignes)")
            for col, col_type in ds.get("column_types", {}).items():
                lines.append(f"  - {col} ({col_type})")
        return "\n".join(lines)

    def _get_data_sample(self, datasets_info: list) -> str:
        """Load a small data sample from the primary dataset for context."""
        if not datasets_info:
            return ""
        ds = datasets_info[0]
        file_path = ds.get("file_path", "")
        if not file_path:
            return ""
        # Resolve relative paths
        if not os.path.isabs(file_path):
            file_path = os.path.join(_BACKEND_DIR, file_path)
        file_path = os.path.abspath(file_path)
        if not os.path.exists(file_path):
            return ""
        file_path = file_path.replace("\\", "/")
        try:
            con = duckdb.connect()
            if file_path.endswith((".xlsx", ".xls")):
                con.execute("INSTALL spatial; LOAD spatial;")
                con.execute(f"CREATE TABLE data AS SELECT * FROM st_read('{file_path}')")
            else:
                con.execute(f"CREATE TABLE data AS SELECT * FROM read_csv_auto('{file_path}')")

            # Get summary stats
            cols = list(ds.get("column_types", {}).keys())
            stats_parts = []
            for col in cols[:15]:
                try:
                    r = con.execute(f'SELECT COUNT(*) as n, COUNT(DISTINCT "{col}") as uniq FROM data').fetchone()
                    stats_parts.append(f"  {col}: {r[0]} lignes, {r[1]} valeurs uniques")
                except Exception:
                    pass

            # Get first 5 rows as sample
            sample = con.execute("SELECT * FROM data LIMIT 5").fetchdf()
            con.close()
            sample_str = sample.to_string(index=False, max_colwidth=30)
            return f"Statistiques:\n" + "\n".join(stats_parts) + f"\n\nEchantillon (5 premieres lignes):\n{sample_str}"
        except Exception:
            return ""

    async def _direct_response(self, message: str, columns_info: str, history: list, datasets_info: list | None = None) -> str:
        """Fallback: respond directly with Claude using real data context."""
        data_sample = self._get_data_sample(datasets_info or [])

        system = f"""Tu es DataVox, un assistant d'analyse de donnees intelligent.
Reponds en francais de maniere claire et professionnelle.
Reponds TOUJOURS avec des vrais chiffres et valeurs issues des donnees.
Ne propose PAS de requete SQL a l'utilisateur. Donne directement la reponse.

Donnees disponibles:
{columns_info}

{data_sample}

Utilise ces informations pour repondre avec des valeurs reelles.
Si tu ne peux pas repondre precisement, dis ce que tu observes dans les donnees."""

        messages = history + [{"role": "user", "content": message}]
        response = self.call_llm_with_history(system, messages)
        return self.extract_text(response)

    def _generate_post_analysis_suggestions(self, message: str, intent: dict) -> list[str]:
        """Generate follow-up suggestions (§4.8)."""
        suggestions = []
        intent_type = intent.get("intent", "")

        if intent_type == "analytical":
            suggestions.extend([
                "Voulez-vous voir l'evolution dans le temps ?",
                "Je peux comparer ces resultats par segment.",
            ])
        elif intent_type == "predictive":
            suggestions.extend([
                "Voulez-vous identifier les facteurs les plus influents ?",
                "Je peux segmenter vos donnees pour affiner la prediction.",
            ])
        elif intent_type == "segmentation":
            suggestions.extend([
                "Voulez-vous predire le comportement de chaque segment ?",
                "Je peux analyser l'evolution de chaque segment dans le temps.",
            ])

        suggestions.append("Voulez-vous generer un rapport complet de cette analyse ?")
        return suggestions
