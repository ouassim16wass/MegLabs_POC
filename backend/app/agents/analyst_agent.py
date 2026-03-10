import os
import re
import duckdb
import json
from typing import Any

from app.agents.base import BaseAgent

# Resolve base directory for relative file paths (backend root)
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


SYSTEM_PROMPT = """Tu es l'Agent Analyste de DataVox.

Tu as acces a UNE SEULE TABLE nommee exactement "data" (pas "transactions", pas "ventes", pas autre chose).
Colonnes disponibles dans la table "data":
{columns_info}

REGLES ABSOLUES:
- Utilise TOUJOURS "FROM data" dans tes requetes SQL. JAMAIS un autre nom de table.
- SQL compatible DuckDB uniquement
- Utilise les VRAIS noms de colonnes listes ci-dessus, pas des noms inventes

Reponds UNIQUEMENT en JSON (pas de texte autour):
{{
    "sql_query": "SELECT ... FROM data ...",
    "explanation": "Ce que cette requete calcule",
    "suggestions": ["suggestion 1", "suggestion 2"]
}}

EXEMPLES CORRECTS:
- SELECT SUM(montant) FROM data
- SELECT categorie, COUNT(*) FROM data GROUP BY categorie
- SELECT AVG(prix) FROM data WHERE region = 'Paris'

EXEMPLES INCORRECTS (NE FAIS JAMAIS CA):
- SELECT * FROM transactions  <-- INTERDIT, la table s'appelle "data"
- SELECT * FROM ventes  <-- INTERDIT
"""

INTERPRET_PROMPT = """Tu es un analyste de donnees expert. L'utilisateur a pose la question suivante:
"{question}"

La requete SQL executee etait:
{sql_query}

Voici les resultats obtenus (format JSON, max 50 lignes):
{results}

Reponds en francais de maniere claire et naturelle:
- Donne les chiffres cles directement dans ta reponse (avec les unites: euros, %, etc.)
- Explique ce que ca signifie concretement
- Si c'est un tableau, resume les tendances principales
- Sois precis sur les nombres, ne dis pas juste "le resultat est..."
- Utilise un ton professionnel mais accessible
- Ne mentionne PAS le SQL, parle comme si tu avais fait l'analyse toi-meme
"""


class AnalystAgent(BaseAgent):
    """Agent Analyste — Text-to-SQL, statistical analysis, comparisons (§5.2)."""

    def __init__(self):
        super().__init__(name="Agent Analyste", role="Analyse statistique et requetes SQL")

    async def process(self, **kwargs) -> dict[str, Any]:
        question = kwargs.get("question", "")
        file_path = kwargs.get("file_path", "")
        columns_info = kwargs.get("columns_info", "")
        dry_run = kwargs.get("dry_run", False)

        # Step 1: Generate SQL via Claude
        system = SYSTEM_PROMPT.format(columns_info=columns_info)
        response = self.call_llm(system, question)
        response_text = self.extract_text(response)

        # Parse JSON response
        try:
            # Extract JSON from response (handle markdown code blocks)
            json_str = response_text
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0]
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0]
            parsed = json.loads(json_str.strip())
        except (json.JSONDecodeError, IndexError):
            return {
                "content": response_text,
                "sql_query": None,
                "error": "Could not parse structured response",
            }

        sql_query = self._fix_table_name(parsed.get("sql_query", ""))

        # In dry_run mode, return the proposed query without executing
        if dry_run:
            return {
                "sql_query": sql_query,
                "query_result": None,
                "explanation": parsed.get("explanation", ""),
                "suggestions": parsed.get("suggestions", []),
            }

        # Step 2: Execute SQL on data
        query_result = self._execute_sql(sql_query, file_path)

        # Step 3: Interpret results in natural language
        explanation = parsed.get("explanation", "")
        if query_result and not query_result.get("error"):
            explanation = self._interpret_results(question, sql_query, query_result)

        return {
            "sql_query": sql_query,
            "query_result": query_result,
            "explanation": explanation,
            "suggestions": parsed.get("suggestions", []),
        }

    @staticmethod
    def _fix_table_name(sql: str) -> str:
        """Replace any table name with 'data' — the LLM sometimes invents table names."""
        if not sql:
            return sql
        # Replace FROM <anything> with FROM data (but not FROM data already)
        # Handles: FROM transactions, FROM ventes, FROM "my_table", etc.
        fixed = re.sub(
            r'\bFROM\s+(?!data\b)(["\']?\w+["\']?)',
            'FROM data',
            sql,
            flags=re.IGNORECASE,
        )
        # Also fix JOIN <table>
        fixed = re.sub(
            r'\bJOIN\s+(?!data\b)(["\']?\w+["\']?)',
            'JOIN data',
            fixed,
            flags=re.IGNORECASE,
        )
        return fixed

    def _execute_sql(self, sql_query: str, file_path: str) -> dict | None:
        """Execute SQL on the dataset file. Returns query_result dict or None."""
        if not sql_query or not file_path:
            return None

        # Resolve relative paths against backend directory
        if not os.path.isabs(file_path):
            file_path = os.path.join(_BACKEND_DIR, file_path)
        file_path = os.path.abspath(file_path)

        if not os.path.exists(file_path):
            return {"error": f"Fichier introuvable: {file_path}"}

        # Normalize file path for DuckDB (forward slashes)
        safe_path = file_path.replace("\\", "/")

        try:
            con = duckdb.connect()
            # Detect file type
            if safe_path.endswith(".xlsx") or safe_path.endswith(".xls"):
                con.execute("INSTALL spatial; LOAD spatial;")
                con.execute(f"CREATE TABLE data AS SELECT * FROM st_read('{safe_path}')")
            else:
                con.execute(f"CREATE TABLE data AS SELECT * FROM read_csv_auto('{safe_path}')")

            result_df = con.execute(sql_query).fetchdf()
            con.close()
            return {
                "columns": list(result_df.columns),
                "data": result_df.head(500).to_dict(orient="records"),
                "row_count": len(result_df),
            }
        except Exception as e:
            try:
                con.close()
            except Exception:
                pass
            return {"error": str(e)}

    def _interpret_results(self, question: str, sql_query: str, query_result: dict) -> str:
        """Send results back to LLM for natural language interpretation."""
        try:
            data_preview = query_result["data"][:50]
            results_str = json.dumps(data_preview, default=str, ensure_ascii=False)

            system = INTERPRET_PROMPT.format(
                question=question,
                sql_query=sql_query,
                results=results_str,
            )
            response = self.call_llm(system, f"Interprete ces resultats pour repondre a: {question}")
            return self.extract_text(response)
        except Exception:
            # Fallback: format results as readable text
            if query_result.get("data"):
                rows = query_result["data"][:10]
                cols = query_result["columns"]
                lines = []
                for row in rows:
                    parts = [f"{col}: {row.get(col, '')}" for col in cols]
                    lines.append(" | ".join(parts))
                return "Voici les resultats :\n" + "\n".join(lines)
            return "Aucun resultat trouve."
