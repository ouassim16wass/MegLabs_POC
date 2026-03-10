import json
from typing import Any

from app.agents.base import BaseAgent


SYSTEM_PROMPT = """Tu es l'Agent Redacteur de DataVox, specialise dans la redaction de rapports d'analyse.

Ton role est de:
1. Transformer les resultats techniques en langage naturel comprehensible
2. Structurer les rapports selon le template standard DataVox
3. Generer des recommandations actionnables et priorisees
4. Expliquer les metriques ML en francais courant

Structure de rapport standard:
1. Resume Executif (conclusions cles + chiffres strategiques)
2. Contexte & Perimetre
3. Analyse Descriptive (stats commentees + graphiques annotes)
4. Analyse Approfondie / Modele ML (si applicable)
5. Insights & Anomalies
6. Recommandations Actionnables (priorisees: immediat / court terme / long terme)
7. Limitations & Biais
8. Annexes

Regles:
- Ecris en francais professionnel mais accessible
- Explique chaque metrique technique en langage courant
- Chaque recommandation doit etre concrete et actionnable
- Indique toujours le niveau de confiance de l'analyse
- Mentionne les limitations et ce qu'on ne peut PAS conclure
"""


class WriterAgent(BaseAgent):
    """Agent Redacteur — generates narrative reports and explanations (§5.2)."""

    def __init__(self):
        super().__init__(name="Agent Redacteur", role="Redaction de rapports et explications en langage naturel")

    async def process(self, **kwargs) -> dict[str, Any]:
        action = kwargs.get("action", "explain")
        data = kwargs.get("data", {})
        context = kwargs.get("context", "")

        if action == "explain":
            return await self.explain_results(data, context)
        elif action == "report":
            return await self.generate_report(data, context)
        elif action == "recommend":
            return await self.generate_recommendations(data, context)
        elif action == "summarize":
            return await self.generate_summary(data, context)
        return {"error": f"Unknown action: {action}"}

    async def explain_results(self, data: dict, context: str) -> dict:
        """Generate a natural language explanation of analysis results."""
        prompt = f"""Contexte: {context}

Resultats a expliquer:
{json.dumps(data, indent=2, default=str)[:4000]}

Explique ces resultats de maniere claire et accessible. Inclus:
- Ce que les chiffres signifient concretement
- Les points importants a retenir
- Les limites de l'analyse"""

        response = self.call_llm(SYSTEM_PROMPT, prompt)
        return {"explanation": self.extract_text(response)}

    async def generate_report(self, data: dict, context: str) -> dict:
        """Generate a full structured report."""
        prompt = f"""Contexte: {context}

Donnees de l'analyse:
{json.dumps(data, indent=2, default=str)[:6000]}

Genere un rapport complet structuré suivant le template standard DataVox (8 sections).
Reponds en JSON avec les sections du rapport:
{{
    "executive_summary": "...",
    "context_scope": "...",
    "descriptive_analysis": "...",
    "deep_analysis": "...",
    "insights_anomalies": "...",
    "recommendations": [{{"action": "...", "impact": "...", "priority": "immediat|court_terme|long_terme"}}],
    "limitations": "...",
    "confidence_level": "haute|moyenne|faible"
}}"""

        response = self.call_llm(SYSTEM_PROMPT, prompt)
        text = self.extract_text(response)

        try:
            json_str = text
            if "```json" in json_str:
                json_str = json_str.split("```json")[1].split("```")[0]
            elif "```" in json_str:
                json_str = json_str.split("```")[1].split("```")[0]
            report = json.loads(json_str.strip())
        except (json.JSONDecodeError, IndexError):
            report = {"raw_text": text}

        return {"report": report}

    async def generate_recommendations(self, data: dict, context: str) -> dict:
        """Generate actionable recommendations post-analysis (§4.8)."""
        prompt = f"""Contexte: {context}

Resultats:
{json.dumps(data, indent=2, default=str)[:4000]}

Genere des recommandations actionnables. Pour chaque recommandation:
1. Action concrete a effectuer
2. Impact estime
3. Niveau de priorite (immediat / court terme / long terme)
4. Analyse complementaire suggeree

Inclus aussi des suggestions analytiques ("Tu pourrais aussi analyser...")."""

        response = self.call_llm(SYSTEM_PROMPT, prompt)
        return {"recommendations": self.extract_text(response)}

    async def generate_summary(self, data: dict, context: str) -> dict:
        """Generate a dataset summary in natural language (§4.1)."""
        prompt = f"""Voici le profil d'un dataset:
{json.dumps(data, indent=2, default=str)[:4000]}

Genere un resume comprehensible de ce dataset en 3-5 phrases:
- De quoi parlent les donnees
- Combien de lignes/colonnes
- Points notables (qualite, valeurs manquantes, correlations)
- Ce qu'on pourrait analyser avec ces donnees"""

        response = self.call_llm(SYSTEM_PROMPT, prompt)
        return {"summary": self.extract_text(response)}
