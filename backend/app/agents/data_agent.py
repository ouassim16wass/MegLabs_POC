import duckdb
import pandas as pd
from typing import Any

from app.agents.base import BaseAgent
from app.eda.profiler import DataProfiler
from app.eda.cleaner import DataCleaner
from app.eda.quality_score import DataQualityAnalyzer
from app.eda.stats_tests import StatisticalTester


class DataAgent(BaseAgent):
    """Agent Donnees — handles data access, quality, cleaning, and joins (§5.2)."""

    def __init__(self):
        super().__init__(name="Agent Donnees", role="Gestion des donnees, qualite, nettoyage et jointures")

    async def process(self, **kwargs) -> dict[str, Any]:
        action = kwargs.get("action", "profile")
        file_path = kwargs.get("file_path")
        file_type = kwargs.get("file_type", "csv")

        if action == "profile":
            return self.profile_data(file_path, file_type)
        elif action == "clean":
            return self.clean_data(file_path, file_type)
        elif action == "quality":
            return self.quality_report(file_path, file_type)
        elif action == "query":
            return self.query_data(file_path, kwargs.get("sql_query", ""))
        else:
            return {"error": f"Unknown action: {action}"}

    def profile_data(self, file_path: str, file_type: str) -> dict:
        profiler = DataProfiler(file_path, file_type)
        return profiler.run_full_profile()

    def clean_data(self, file_path: str, file_type: str) -> dict:
        profiler = DataProfiler(file_path, file_type)
        df = profiler.load_dataframe()
        cleaner = DataCleaner(df)
        return cleaner.run_auto_clean()

    def quality_report(self, file_path: str, file_type: str) -> dict:
        profiler = DataProfiler(file_path, file_type)
        df = profiler.load_dataframe()
        analyzer = DataQualityAnalyzer(df)
        return analyzer.generate_full_report()

    def query_data(self, file_path: str, sql_query: str) -> dict:
        """Execute SQL query on the dataset using DuckDB."""
        try:
            con = duckdb.connect()
            con.execute(f"CREATE TABLE data AS SELECT * FROM read_csv_auto('{file_path}')")
            result = con.execute(sql_query).fetchdf()
            con.close()
            return {
                "columns": list(result.columns),
                "data": result.head(1000).to_dict(orient="records"),
                "row_count": len(result),
            }
        except Exception as e:
            return {"error": str(e)}

    def run_stat_test(self, file_path: str, file_type: str, col1: str, col2: str | None = None) -> dict:
        profiler = DataProfiler(file_path, file_type)
        df = profiler.load_dataframe()
        tester = StatisticalTester(df)
        return tester.auto_test(col1, col2)
