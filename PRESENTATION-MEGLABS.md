# MegLabs — Presentation Technique Complete

> Plateforme SaaS d'intelligence analytique augmentee par agents IA

---

## 1. Vision Generale

MegLabs permet a des utilisateurs non-techniques (consultants, dirigeants PME, analystes metier) de transformer des fichiers de donnees bruts en intelligence decisionnelle exploitable, uniquement via le langage naturel francais. Aucune competence en code, SQL ou statistiques n'est requise.

---

## 2. Architecture Globale

```mermaid
graph TB
    subgraph CLIENT["FRONTEND — Netlify"]
        UI[Next.js 16 / React 19 / TypeScript]
        CHARTS[Recharts 3.7 + Plotly.js 3.4]
        AUTH_UI[Supabase Auth Helpers]
        AXIOS[Axios — JWT auto-inject]
    end

    subgraph API["BACKEND — Render.com Docker"]
        FASTAPI[FastAPI 0.115 / Uvicorn ASGI]
        subgraph AGENTS["Systeme Multi-Agents IA"]
            ORCH[Agent Orchestrateur]
            DATA_AG[Agent Data]
            ANALYST[Agent Analyste]
            ML_AG[Agent ML]
            VIZ[Agent Visualisation]
            WRITER[Agent Redacteur]
        end
        subgraph PIPELINES["Pipelines ML"]
            CLASSIF[Classification]
            REGRESS[Regression]
            CLUSTER[Clustering]
            FORECAST[Forecasting]
            DTREE[Arbre de Decision]
            NEURAL[Reseau de Neurones]
        end
        subgraph EDA["Modules EDA"]
            PROFILER[DataProfiler]
            CLEANER[DataCleaner]
            QUALITY[DataQualityAnalyzer]
            STATS[StatisticalTester]
        end
        DUCKDB[DuckDB 1.1.3 — SQL in-process]
        ORM[SQLAlchemy Async + SQLite]
    end

    subgraph EXTERNAL["SERVICES EXTERNES"]
        CLAUDE[Claude Sonnet — Anthropic API]
        SUPA[Supabase Auth + Users DB]
    end

    UI -->|API REST /api/v1| FASTAPI
    FASTAPI --> ORCH
    ORCH --> ANALYST
    ORCH --> ML_AG
    ORCH --> VIZ
    ORCH --> WRITER
    ORCH --> DATA_AG
    ANALYST --> DUCKDB
    ML_AG --> PIPELINES
    DATA_AG --> EDA
    AGENTS -->|LLM Calls| CLAUDE
    AUTH_UI -->|Auth| SUPA
    FASTAPI -->|JWT Validation| SUPA
    FASTAPI --> ORM

    style CLIENT fill:#1e293b,stroke:#3b82f6,color:#fff
    style API fill:#0f172a,stroke:#3b82f6,color:#fff
    style EXTERNAL fill:#1e1b4b,stroke:#818cf8,color:#fff
    style AGENTS fill:#172554,stroke:#60a5fa,color:#fff
```

---

## 3. Les 6 Agents IA — Architecture Detaillee

Tous les agents heritent de `BaseAgent` qui encapsule le client Anthropic avec le modele **claude-sonnet-4-20250514** et un `max_tokens` par defaut de **4 096**.

```mermaid
classDiagram
    class BaseAgent {
        +model: claude-sonnet-4-20250514
        +max_tokens: 4096
        +call_llm(system_prompt, user_message)
        +call_llm_with_history(system_prompt, history)
        +extract_text(response)
        +extract_tool_use(response)
    }

    class OrchestratorAgent {
        +process(message, workspace_id, dataset_ids, history, confirm_action)
        -_classify_intent() → 1 LLM call
        -_load_datasets_info()
        -_build_columns_info()
        -_generate_post_analysis_suggestions()
        -_direct_response() → 1 LLM call [fallback]
        Intents: 8 types
        Routing: vers 1-3 agents
    }

    class AnalystAgent {
        +process(question, columns_info, file_path, dry_run)
        -_generate_sql() → 1 LLM call
        -_execute_sql() → DuckDB
        -_interpret_results() → 1 LLM call
        Total: 2 LLM calls par requete
    }

    class MLAgent {
        +process(message, columns_info, file_path)
        -_determine_task() → 1 LLM call
        -_run_pipeline() → Scikit-learn
        Total: 1 LLM call + calcul ML
    }

    class VizAgent {
        +process(context, question, data) → 1 LLM call
        +auto_suggest_charts(columns, data) → 0 LLM call
        Types: bar, line, scatter, pie, heatmap, histogram, boxplot
        Detection auto des unites
    }

    class WriterAgent {
        +explain_results(data) → 1 LLM call
        +generate_report(data) → 1 LLM call
        +generate_recommendations(data) → 1 LLM call
        +generate_summary(profile) → 1 LLM call
        Input truncation: 4000-6000 chars
    }

    class DataAgent {
        +profile(file_path) → 0 LLM call
        +clean(file_path) → 0 LLM call
        +quality_report(file_path) → 0 LLM call
        +statistical_test(data) → 0 LLM call
        Aucun appel LLM
    }

    BaseAgent <|-- OrchestratorAgent
    BaseAgent <|-- AnalystAgent
    BaseAgent <|-- MLAgent
    BaseAgent <|-- VizAgent
    BaseAgent <|-- WriterAgent
    BaseAgent <|-- DataAgent
```

### Resume des Agents

| Agent | Role | Appels LLM | Donnees envoyees au LLM | max_tokens |
|-------|------|------------|------------------------|------------|
| **Orchestrateur** | Classification d'intention, routage, coordination | 1-2 | Noms de colonnes + types + message | 4 096 |
| **Analyste** | Text-to-SQL, execution DuckDB, interpretation | 2 | Colonnes + question + 50 lignes de resultats | 4 096 |
| **ML** | Selection de tache ML, delegation aux pipelines | 1 | Colonnes + types + question | 4 096 |
| **Visualisation** | Suggestion de graphiques, configuration Plotly | 0-1 | Contexte + donnees JSON (max 3 000 chars) | 4 096 |
| **Redacteur** | Rapports, resumes, recommandations | 1 | Donnees JSON (max 4 000-6 000 chars) | 4 096-8 192 |
| **Data** | Profilage, nettoyage, qualite, tests stats | 0 | Rien — traitement local uniquement | — |

---

## 4. Pipelines d'Execution

### 4.1 Pipeline Upload de Fichier

```mermaid
flowchart TD
    A[Utilisateur depose un fichier] --> B{Validation}
    B -->|Format invalide| ERR1[Erreur 400 : format non supporte]
    B -->|> 100 Mo| ERR2[Erreur 400 : fichier trop volumineux]
    B -->|OK| C[Sauvegarde sur disque<br>uploads/workspace_id/uuid.ext]
    C --> D[DataProfiler.run_full_profile]

    subgraph PROFILING["Profilage Automatique — 0 appel LLM"]
        D --> D1[load_dataframe — Pandas]
        D1 --> D2[detect_column_types<br>numeric / categorical / datetime / text / identifier]
        D2 --> D3[profile_column x N colonnes<br>mean, std, min, max, quartiles, skewness, kurtosis, outliers IQR]
        D3 --> D4[compute_correlations<br>matrice Pearson, seuil > 0.7]
        D4 --> D5[detect_duplicates + suggest_joins]
        D5 --> D6[compute_quality_score<br>0-100 sur 4 dimensions]
    end

    D6 --> E[WriterAgent.generate_summary]

    subgraph AI_SUMMARY["Resume IA — 1 appel LLM"]
        E --> E1[Prompt : profiling JSON tronque a 4 000 chars]
        E1 --> E2[Claude genere un resume en francais<br>3-5 phrases]
    end

    E2 --> F[Dataset enregistre en base<br>status = ready]
    F --> G[Reponse : id, name, row_count,<br>column_types, quality_score, natural_summary]

    style PROFILING fill:#0c4a6e,stroke:#0ea5e9,color:#fff
    style AI_SUMMARY fill:#4c1d95,stroke:#a78bfa,color:#fff
```

**Tokens consommes a l'upload :**

| Etape | Input tokens | Output tokens | Total estime |
|-------|-------------|---------------|--------------|
| WriterAgent.generate_summary | ~300 (prompt) + ~500 (profil) | ~200 (resume) | **~1 000 tokens** |

---

### 4.2 Pipeline Chat Conversationnel

```mermaid
flowchart TD
    A[Message utilisateur] --> B[Creer/Recuperer session]
    B --> C[Sauvegarder message en base]
    C --> D[Charger historique conversation]
    D --> E[OrchestratorAgent.process]

    subgraph ORCH["Agent Orchestrateur — 1 appel LLM"]
        E --> F[_load_datasets_info<br>colonnes, types, profilage]
        F --> G[_classify_intent via Claude]
        G --> H{Intent detecte}
    end

    H -->|analytical / descriptive<br>comparative / diagnostic| I[AnalystAgent]
    H -->|predictive / segmentation| J[MLAgent]
    H -->|report| K[WriterAgent]
    H -->|custom_calculation| L{Confirmation requise ?}

    L -->|Oui, pas encore confirme| M[Mode dry-run<br>Retourner requete proposee]
    L -->|Confirme par utilisateur| I

    subgraph ANALYST_FLOW["Agent Analyste — 2 appels LLM"]
        I --> I1[Claude genere SQL<br>depuis langage naturel]
        I1 --> I2[Correction auto des noms de tables]
        I2 --> I3[Execution sur DuckDB<br>table 'data' from fichier]
        I3 --> I4[Claude interprete les resultats<br>en francais avec chiffres]
    end

    subgraph ML_FLOW["Agent ML — 1 appel LLM + calcul"]
        J --> J1[Claude determine la tache<br>classification / clustering / forecasting]
        J1 --> J2[FeatureEngineer.run_auto_engineering]
        J2 --> J3[Pipeline ML appropriee<br>train + evaluate + metriques]
        J3 --> J4[Narrative programmatique<br>pas de LLM]
    end

    I4 --> N[VizAgent.auto_suggest_charts<br>0 appel LLM]
    J4 --> N
    K --> N

    N --> O[Suggestions post-analyse<br>3-4 questions de suivi]
    O --> P[Sauvegarder reponse assistant<br>+ sql_query + visualizations + agent_trace]
    P --> Q[Retour au client]

    style ORCH fill:#4c1d95,stroke:#a78bfa,color:#fff
    style ANALYST_FLOW fill:#1e3a5f,stroke:#60a5fa,color:#fff
    style ML_FLOW fill:#14532d,stroke:#4ade80,color:#fff
```

**Tokens consommes par type de requete chat :**

| Type de requete | Agents mobilises | Appels LLM | Input tokens total | Output tokens total | Total estime |
|----------------|-----------------|------------|-------------------|-------------------|-------------|
| Question analytique simple | Orchestrateur + Analyste | 3 | ~1 500 | ~1 500 | **~3 000** |
| Question avec visualisation | Orchestrateur + Analyste + Viz | 4 | ~2 000 | ~2 000 | **~4 000** |
| Demande de prediction | Orchestrateur + ML | 2 | ~1 000 | ~800 | **~1 800** |
| Demande de rapport | Orchestrateur + Writer | 2 | ~1 500 | ~2 000 | **~3 500** |
| Calcul personnalise (2 tours) | Orchestrateur + Analyste x2 | 5 | ~2 500 | ~2 500 | **~5 000** |
| Fallback direct | Orchestrateur + Claude direct | 2 | ~1 500 | ~1 000 | **~2 500** |

---

### 4.3 Pipeline Machine Learning

```mermaid
flowchart TD
    A[Requete ML] --> B[Charger Dataset + DataFrame]
    B --> C{Validation}
    C -->|< 10 lignes| ERR1[Erreur : dataset trop petit]
    C -->|> 1M lignes| ERR2[Erreur : dataset trop grand]
    C -->|OK| D[FeatureEngineer.run_auto_engineering]

    subgraph FE["Feature Engineering Automatique"]
        D --> D1[Decomposition dates<br>mois, jour_semaine, trimestre]
        D1 --> D2[One-hot encoding categorielles<br>max 15 modalites]
        D2 --> D3[Suppression variance quasi-nulle<br>seuil < 0.01]
        D3 --> D4[Suppression correlations > 0.95]
    end

    D4 --> E{Type de tache}

    E -->|classification| F[ClassificationPipeline]
    E -->|regression| G[RegressionPipeline]
    E -->|clustering| H[ClusteringPipeline]
    E -->|forecasting| I[ForecastingPipeline]
    E -->|decision_tree| J[DecisionTreePipeline]
    E -->|neural_network| K[NeuralNetworkPipeline]

    subgraph CLASSIF["Classification"]
        F --> F1[3 modeles :<br>LogisticRegression<br>RandomForest 200 arbres<br>GradientBoosting 150 arbres]
        F1 --> F2[Selection par F1 weighted]
        F2 --> F3[CV 5 folds + class_weight=balanced]
        F3 --> F4[Metriques : accuracy, F1,<br>precision, recall, CV F1]
    end

    subgraph REGRESS["Regression"]
        G --> G1[5 modeles :<br>Lineaire, Ridge, Lasso<br>RandomForest 150, GradientBoosting]
        G1 --> G2[Selection par R2]
        G2 --> G3[Metriques : R2, MAE,<br>RMSE, MAPE, CV R2]
    end

    subgraph CLUST["Clustering"]
        H --> H1[K-Means]
        H1 --> H2[Recherche K optimal<br>silhouette score, K=2 a 15]
        H2 --> H3[Profilage des segments<br>features distinctives vs moyenne]
    end

    subgraph FOREC["Forecasting"]
        I --> I1[Facebook Prophet]
        I1 --> I2[Saisonnalite auto<br>yearly + weekly]
        I2 --> I3[Split 80/20 + prevision 30 periodes]
        I3 --> I4[Tendance + intervalles de confiance]
    end

    subgraph TREE["Arbre de Decision"]
        J --> J1[4 profondeurs testees<br>max 3, 4, 5, 7]
        J1 --> J2[Extraction de regles<br>SI...ET...ALORS]
        J2 --> J3[Top 15 regles par echantillons]
    end

    subgraph NN["Reseau de Neurones"]
        K --> K1[MLP — 4 architectures<br>64 / 128,64 / 256,128,64 / 128,64,32]
        K1 --> K2[Adam, ReLU, early stopping 15]
        K2 --> K3[Courbes d'apprentissage]
    end

    F4 --> L[WriterAgent.explain_results<br>1 appel LLM]
    G3 --> L
    H3 --> L
    I4 --> L
    J3 --> L
    K3 --> L

    L --> M[Sauvegarder Analysis en base<br>metriques + visualisations + narrative]
    M --> N[Reponse : model_type, metrics,<br>feature_importance, visualizations,<br>narrative, recommendations]

    style FE fill:#422006,stroke:#f59e0b,color:#fff
    style CLASSIF fill:#14532d,stroke:#4ade80,color:#fff
    style REGRESS fill:#1e3a5f,stroke:#60a5fa,color:#fff
    style CLUST fill:#4c1d95,stroke:#a78bfa,color:#fff
    style FOREC fill:#7f1d1d,stroke:#f87171,color:#fff
    style TREE fill:#3f3f46,stroke:#a1a1aa,color:#fff
    style NN fill:#831843,stroke:#f472b6,color:#fff
```

---

### 4.4 Pipeline Dashboard BI

```mermaid
flowchart TD
    A[Utilisateur selectionne<br>des axes d'analyse] --> B[Charger DataFrame]
    B --> C[Construire info colonnes<br>types, stats, valeurs top]

    C --> D["PHASE 1 : Plan IA<br>1 appel LLM — max_tokens 8192"]

    subgraph PHASE1["Claude genere le plan"]
        D --> D1[Specifications de graphiques<br>type, operation, colonnes, agregation]
        D1 --> D2[Specifications de KPIs<br>colonne, operation, unite]
    end

    D2 --> E[EXECUTION SUR DONNEES REELLES]

    subgraph EXEC["Execution Python — 0 appel LLM"]
        E --> E1{Operation}
        E1 -->|group_by| E2[df.groupby.agg<br>sum/mean/count/median]
        E1 -->|distribution| E3[np.histogram ou value_counts]
        E1 -->|trend| E4[Grouper par mois<br>dt.to_period M]
        E1 -->|correlation| E5[Scatter 200 points]
        E1 -->|top_n| E6[Top N par valeur]
        E1 -->|cross_tab| E7[pd.crosstab<br>top 8 x top 5]

        E2 --> F1[Calculer chaque KPI]
        E3 --> F1
        E4 --> F1
        E5 --> F1
        E6 --> F1
        E7 --> F1
    end

    F1 --> G["PHASE 2 : Interpretation IA<br>1 appel LLM — max_tokens 8192"]

    subgraph PHASE2["Claude interprete les VRAIS chiffres"]
        G --> G1[Interpretation par graphique<br>avec chiffres exacts]
        G1 --> G2[Insight par axe d'analyse<br>3-5 phrases avec donnees]
        G2 --> G3[Detection de problemes<br>severite + preuves + solutions]
        G3 --> G4[Resume executif]
    end

    G4 --> H[Retour : analyses, KPIs,<br>graphiques, interpretations,<br>problemes, resume executif]

    style PHASE1 fill:#4c1d95,stroke:#a78bfa,color:#fff
    style EXEC fill:#0c4a6e,stroke:#0ea5e9,color:#fff
    style PHASE2 fill:#4c1d95,stroke:#a78bfa,color:#fff
```

**Tokens consommes pour un dashboard BI :**

| Phase | Input tokens | Output tokens | max_tokens |
|-------|-------------|---------------|------------|
| Phase 1 — Plan | ~800 (colonnes + axes) | ~2 000-4 000 (specs JSON) | 8 192 |
| Phase 2 — Interpretation | ~1 500 (donnees reelles) | ~3 000-6 000 (interpretations) | 8 192 |
| **Total** | **~2 300** | **~5 000-10 000** | — |
| **Estimation totale** | | | **~7 000-12 000 tokens** |

---

### 4.5 Pipeline Nettoyage de Donnees

```mermaid
flowchart TD
    A[Requete de nettoyage] --> B[Charger DataFrame]
    B --> C[DataCleaner.run_auto_clean]

    subgraph CLEAN["Pipeline de Nettoyage — 0 appel LLM"]
        C --> C1[Normaliser les dates<br>pd.to_datetime sur colonnes object]
        C1 --> C2[Supprimer les doublons exacts<br>df.drop_duplicates]
        C2 --> C3{Imputation par type}
        C3 -->|Numerique asymetrique<br>skew > 1| C4[Mediane]
        C3 -->|Numerique symetrique| C5[Moyenne]
        C3 -->|Temporel| C6[Forward-fill]
        C3 -->|Categoriel| C7[Mode]
        C4 --> C8[Normaliser texte<br>strip + title case]
        C5 --> C8
        C6 --> C8
        C7 --> C8
        C8 --> C9[Detecter outliers IQR<br>Q1-1.5xIQR / Q3+1.5xIQR<br>Mode flag : ajout colonne _is_outlier]
    end

    C9 --> D[Sauvegarder fichier nettoye]
    D --> E[Re-profilage complet]
    E --> F[Retour : audit trail,<br>rows before/after, new quality score]

    style CLEAN fill:#14532d,stroke:#4ade80,color:#fff
```

---

### 4.6 Pipeline Generation de Rapport

```mermaid
flowchart TD
    A[Demande de rapport complet] --> B[Charger Dataset + stats]
    B --> C[Construire contexte riche]

    subgraph CONTEXT["Donnees assemblees pour le LLM"]
        C --> C1[Metadata : lignes, colonnes, qualite]
        C1 --> C2[Stats par colonne : mean, median, std, min, max]
        C2 --> C3[Correlations significatives > 0.3]
        C3 --> C4[Distributions categorielles top 5]
        C4 --> C5["[Optionnel] Resultats analyse IA"]
        C5 --> C6["[Optionnel] Dashboard BI complet<br>KPIs + graphiques + problemes"]
    end

    C6 --> D["Claude genere le rapport<br>1 appel LLM — max_tokens 8192"]

    subgraph REPORT["Rapport en 10 sections"]
        D --> R1[1. Resume Executif<br>conclusions cles, chiffres, decisions]
        R1 --> R2[2. Contexte et Perimetre]
        R2 --> R3[3. Qualite des Donnees<br>score, problemes, actions]
        R3 --> R4[4. Analyse Descriptive<br>apercu, chiffres cles, distributions]
        R4 --> R5[5. Analyse Approfondie<br>segmentation, correlations, patterns]
        R5 --> R6[6. Insights et Anomalies<br>type: insight/anomalie/opportunite]
        R6 --> R7[7. Recommandations<br>priorite: immediat/court/long terme<br>effort: faible/moyen/eleve]
        R7 --> R8[8. Prochaines Etapes]
        R8 --> R9[9. Limitations et Biais]
        R9 --> R10[10. Methodologie]
    end

    R10 --> E[Export PDF via ReportLab]
    R10 --> F[Sauvegarde JSON en base]

    style CONTEXT fill:#422006,stroke:#f59e0b,color:#fff
    style REPORT fill:#4c1d95,stroke:#a78bfa,color:#fff
```

---

## 5. Consommation de Tokens — Analyse Detaillee

### 5.1 Par Scenario Utilisateur

```mermaid
graph LR
    subgraph UPLOAD["Upload CSV"]
        U1["1 appel LLM<br>~1 000 tokens"]
    end

    subgraph EXPLORE["Exploration"]
        E1["Analyse IA<br>~1 500 tokens"]
    end

    subgraph CHAT["1 Question Chat"]
        C1["3-4 appels LLM<br>~3 000-4 000 tokens"]
    end

    subgraph BI["Dashboard BI"]
        B1["2 appels LLM<br>~7 000-12 000 tokens"]
    end

    subgraph ML_S["Analyse ML"]
        M1["2 appels LLM<br>~2 500 tokens"]
    end

    subgraph RPT["Rapport Complet"]
        R1["1 appel LLM<br>~8 000-13 000 tokens"]
    end

    style UPLOAD fill:#14532d,stroke:#4ade80,color:#fff
    style EXPLORE fill:#0c4a6e,stroke:#0ea5e9,color:#fff
    style CHAT fill:#1e3a5f,stroke:#60a5fa,color:#fff
    style BI fill:#4c1d95,stroke:#a78bfa,color:#fff
    style ML_S fill:#831843,stroke:#f472b6,color:#fff
    style RPT fill:#7f1d1d,stroke:#f87171,color:#fff
```

### 5.2 Tableau de Consommation par Scenario

| Scenario | Appels LLM | Input tokens | Output tokens | Total tokens | Cout estime* |
|----------|------------|-------------|---------------|-------------|-------------|
| **Upload 1 CSV** | 1 | ~800 | ~200 | **~1 000** | ~$0.005 |
| **Analyse IA auto** | 1 | ~1 000 | ~500 | **~1 500** | ~$0.007 |
| **1 question chat simple** | 3 | ~1 500 | ~1 500 | **~3 000** | ~$0.015 |
| **1 question chat + viz** | 4 | ~2 000 | ~2 000 | **~4 000** | ~$0.020 |
| **Dashboard BI (3-5 axes)** | 2 | ~2 300 | ~7 000 | **~9 300** | ~$0.045 |
| **Analyse ML** | 2 | ~1 200 | ~1 300 | **~2 500** | ~$0.012 |
| **Rapport complet** | 1 | ~4 000 | ~6 000 | **~10 000** | ~$0.048 |
| **Rapport complet + BI** | 1 | ~5 000 | ~8 000 | **~13 000** | ~$0.063 |

*_Cout base sur les tarifs Claude Sonnet : ~$3/M input, ~$15/M output (estimation)_

### 5.3 Scenario Complet : 1 Jeu de Donnees CSV — Usage Typique

```mermaid
graph TD
    A["1. Upload CSV<br>~1 000 tokens"] --> B["2. Exploration + Analyse IA<br>~1 500 tokens"]
    B --> C["3. Nettoyage<br>0 tokens"]
    C --> D["4. Dashboard BI<br>~9 300 tokens"]
    D --> E["5. Chat : 5 questions<br>~17 500 tokens"]
    E --> F["6. Analyse ML<br>~2 500 tokens"]
    F --> G["7. Rapport complet<br>~13 000 tokens"]

    G --> H["TOTAL pour 1 dataset<br>~44 800 tokens<br>Cout : ~$0.22"]

    style A fill:#14532d,stroke:#4ade80,color:#fff
    style B fill:#0c4a6e,stroke:#0ea5e9,color:#fff
    style C fill:#3f3f46,stroke:#a1a1aa,color:#fff
    style D fill:#4c1d95,stroke:#a78bfa,color:#fff
    style E fill:#1e3a5f,stroke:#60a5fa,color:#fff
    style F fill:#831843,stroke:#f472b6,color:#fff
    style G fill:#7f1d1d,stroke:#f87171,color:#fff
    style H fill:#fbbf24,stroke:#f59e0b,color:#000
```

### 5.4 Estimation Mensuelle par Profil Utilisateur

| Profil | Datasets/mois | Questions chat | Dashboards BI | Rapports | Tokens/mois | Cout/mois |
|--------|--------------|----------------|---------------|----------|-------------|-----------|
| **Freelance leger** | 2 | 10 | 1 | 1 | ~60 000 | ~$0.30 |
| **PME active** | 5 | 30 | 3 | 3 | ~200 000 | ~$1.00 |
| **Cabinet de conseil** | 15 | 100 | 10 | 10 | ~700 000 | ~$3.50 |
| **Usage intensif** | 30 | 200 | 20 | 20 | ~1 500 000 | ~$7.50 |

---

## 6. Flux de Donnees et Securite

### 6.1 Flux d'Authentification

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant F as Frontend (Netlify)
    participant B as Backend (Render)
    participant S as Supabase Auth

    U->>F: Email + mot de passe
    F->>B: POST /api/v1/auth/signin
    B->>S: supabase.auth.sign_in_with_password()
    S-->>B: access_token + refresh_token + user
    B-->>F: {access_token, refresh_token, user}
    F->>F: localStorage.setItem(access_token)

    Note over U,F: Requetes suivantes

    U->>F: Action (ex: creer workspace)
    F->>B: POST /api/v1/workspaces/<br>Header: Bearer {token}
    B->>S: supabase.auth.get_user(token)
    S-->>B: {id, email, metadata}
    B-->>F: Reponse autorisee

    Note over F: Si 401 : clear token + redirect /signin
```

### 6.2 Flux de Donnees — Ce qui est envoye au LLM

```mermaid
graph TD
    subgraph ENVOYE["CE QUI EST ENVOYE A CLAUDE"]
        A[Noms de colonnes + types]
        B[Statistiques resumees<br>mean, std, min, max par colonne]
        C[Top valeurs categorielles<br>top 3-10 valeurs]
        D[50 premieres lignes de resultats SQL]
        E[15 premieres lignes par graphique BI]
        F[Message utilisateur + historique]
    end

    subgraph PAS_ENVOYE["CE QUI N'EST PAS ENVOYE"]
        G[Dataset complet — JAMAIS]
        H[Fichiers bruts — JAMAIS]
        I[Donnees brutes > 50 lignes — JAMAIS]
        J[Mots de passe / tokens — JAMAIS]
    end

    style ENVOYE fill:#14532d,stroke:#4ade80,color:#fff
    style PAS_ENVOYE fill:#7f1d1d,stroke:#f87171,color:#fff
```

**Important :** Les donnees completes ne quittent jamais le serveur. Seuls des resumes statistiques, des noms de colonnes et des echantillons limites sont envoyes a l'API Claude.

---

## 7. Tests Statistiques Disponibles

```mermaid
graph TD
    A[Donnees d'entree] --> B{Type de test}

    B -->|1 colonne numerique| C[Shapiro-Wilk<br>Test de normalite<br>n <= 5000]

    B -->|2 groupes numeriques| D{Normal ?}
    D -->|Oui, n >= 8| E[t-test independant]
    D -->|Non| F[Mann-Whitney U]

    B -->|3+ groupes numeriques| G{Tous normaux ?}
    G -->|Oui| H[ANOVA]
    G -->|Non| I[Kruskal-Wallis]

    B -->|2 colonnes categorielles| J[Chi-carre<br>+ V de Cramer]

    B -->|2 colonnes numeriques| K{Normal ?}
    K -->|Oui| L[Pearson]
    K -->|Non| M[Spearman]

    style C fill:#4c1d95,stroke:#a78bfa,color:#fff
    style E fill:#14532d,stroke:#4ade80,color:#fff
    style F fill:#14532d,stroke:#4ade80,color:#fff
    style H fill:#1e3a5f,stroke:#60a5fa,color:#fff
    style I fill:#1e3a5f,stroke:#60a5fa,color:#fff
    style J fill:#831843,stroke:#f472b6,color:#fff
    style L fill:#422006,stroke:#f59e0b,color:#fff
    style M fill:#422006,stroke:#f59e0b,color:#fff
```

Tous les tests retournent : nom du test, statistique, p-value, interpretation en francais.

---

## 8. Parcours Utilisateur — 5 Etapes dans le Workspace

```mermaid
graph LR
    A["1<br>DONNEES<br>Upload + Profilage"] --> B["2<br>EXPLORATION<br>Apercu + Nettoyage"]
    B --> C["3<br>DASHBOARD BI<br>KPIs + Graphiques IA"]
    C --> D["4<br>IA & PREDICTIONS<br>ML + Recommandations"]
    D --> E["5<br>RAPPORT<br>10 sections + PDF"]

    A1[CSV, XLSX, JSON, Parquet<br>Max 100 Mo<br>Drag-and-drop] -.-> A
    B1[Tableau filtrable<br>Stats par colonne<br>Score qualite 0-100<br>Audit trail nettoyage] -.-> B
    C1[Axes d'analyse IA<br>KPIs calcules<br>Graphiques interpretes<br>Problemes detectes] -.-> C
    D1[Suggestions ML contextuelles<br>Classification, Regression<br>Clustering, Forecasting<br>Arbres, Reseaux neurones<br>Score fiabilite 0-10] -.-> D
    E1[Resume executif<br>Analyse descriptive<br>Insights + anomalies<br>Recommandations priorisees<br>Export PDF] -.-> E

    style A fill:#14532d,stroke:#4ade80,color:#fff
    style B fill:#0c4a6e,stroke:#0ea5e9,color:#fff
    style C fill:#4c1d95,stroke:#a78bfa,color:#fff
    style D fill:#831843,stroke:#f472b6,color:#fff
    style E fill:#7f1d1d,stroke:#f87171,color:#fff
```

---

## 9. Stack Technique Complete

### Backend (Python)

| Categorie | Technologie | Version | Role |
|-----------|------------|---------|------|
| Framework | FastAPI | 0.115.6 | API REST async (ASGI) |
| Serveur | Uvicorn | 0.34 | Serveur ASGI haute performance |
| ORM | SQLAlchemy | 2.0.36 | ORM async + modeles |
| Migrations | Alembic | 1.14 | Migrations de schema |
| BDD dev | aiosqlite | 0.20 | SQLite asynchrone |
| LLM | Anthropic SDK | 0.42 | Client Claude Sonnet |
| SQL analytique | DuckDB | 1.1.3 | Interrogation SQL sur fichiers |
| Data | Pandas | 2.2.3 | Manipulation de donnees |
| Data | Polars | 1.17.1 | Traitement performant |
| Data | NumPy | 2.2.1 | Calcul numerique |
| Excel | OpenPyXL | 3.1.5 | Lecture XLSX |
| ML | Scikit-learn | 1.6.0 | 10+ algorithmes ML |
| ML | XGBoost | 2.1.3 | Gradient boosting |
| ML | Prophet | 1.1.6 | Previsions temporelles |
| ML | SHAP | 0.46.0 | Interpretabilite (installe) |
| Stats | SciPy | 1.14.1 | 8 tests statistiques |
| Stats | Statsmodels | 0.14.4 | Modeles statistiques |
| Viz | Plotly | 5.24.1 | Graphiques serveur |
| Rapports | WeasyPrint | 63.1 | PDF (installe) |
| Rapports | python-pptx | 1.0.2 | PowerPoint (installe) |
| Rapports | python-docx | 1.1.2 | Word (installe) |
| Auth | Supabase SDK | 2.11 | Authentification |
| Auth | python-jose | 3.3 | JWT HS256 |
| Queue | Celery | 5.4 | Taches async |
| Cache | Redis | 5.2.1 | Broker + cache |
| Validation | Pydantic | 2.10.3 | Validation donnees |

### Frontend (TypeScript)

| Categorie | Technologie | Version | Role |
|-----------|------------|---------|------|
| Framework | Next.js | 16.1.6 | App Router SSR + statique |
| UI | React | 19.2.3 | Composants UI |
| CSS | TailwindCSS | 4 | Styling utilitaire |
| Composants | shadcn/ui + Radix | 1.4.3 | 9 composants accessibles |
| Graphiques | Recharts | 3.7 | Charts React natifs |
| Graphiques | Plotly.js | 3.4 | Charts interactifs |
| HTTP | Axios | 1.13.6 | Client API + intercepteurs |
| State | React Query | 5.90 | Cache serveur |
| Auth | Supabase Auth | 2.98 | Sessions utilisateur |
| Upload | react-dropzone | 15.0 | Drag-and-drop fichiers |
| Icones | Lucide React | 0.577 | Icones SVG |
| Toasts | Sonner | 2.0.7 | Notifications |
| Theme | next-themes | 0.4.6 | Theme sombre |

### Infrastructure

| Composant | Technologie | Role |
|-----------|------------|------|
| Frontend hosting | Netlify | SSR via @netlify/plugin-nextjs |
| Backend hosting | Render.com | Docker container (free tier) |
| Auth | Supabase | Base utilisateurs + JWT |
| Dev local | Docker Compose 3.8 | Backend + Redis + Celery |
| Code source | GitHub (prive) | CI/CD via webhooks |

---

## 10. Base de Donnees — Schema

```mermaid
erDiagram
    WORKSPACE {
        uuid id PK
        string name
        text description
        string owner_id
        string plan
        datetime created_at
        datetime updated_at
    }

    DATASET {
        uuid id PK
        uuid workspace_id FK
        string name
        string original_filename
        string file_path
        string file_type
        int file_size_bytes
        int row_count
        int column_count
        json column_types
        json profiling_summary
        json quality_score
        text natural_summary
        string upload_status
        json ai_analysis
        json bi_dashboard_data
        json last_report
        datetime created_at
    }

    ANALYSIS {
        uuid id PK
        uuid workspace_id FK
        uuid dataset_id FK
        string analysis_type
        string status
        json parameters
        json results
        json visualizations
        text narrative
        json recommendations
        float confidence_score
        string model_type
        json model_metrics
        json feature_importance
        datetime created_at
    }

    CHAT_SESSION {
        uuid id PK
        uuid workspace_id FK
        string user_id
        string title
        json context
        datetime created_at
        datetime updated_at
    }

    CHAT_MESSAGE {
        uuid id PK
        uuid session_id FK
        string role
        text content
        text sql_query
        text python_code
        json visualizations
        uuid analysis_id
        json agent_trace
        datetime created_at
    }

    WORKSPACE ||--o{ DATASET : contient
    WORKSPACE ||--o{ ANALYSIS : contient
    WORKSPACE ||--o{ CHAT_SESSION : contient
    CHAT_SESSION ||--o{ CHAT_MESSAGE : contient
    DATASET ||--o{ ANALYSIS : analyse
```

---

## 11. Mecanismes de Fallback et Robustesse

```mermaid
graph TD
    A[Requete utilisateur] --> B{SQL genere ?}
    B -->|Oui| C{SQL execute ?}
    B -->|Non| F[Fallback : reponse directe Claude<br>avec echantillon de donnees]

    C -->|Oui| D[Interpreter resultats]
    C -->|Non : erreur SQL| E[Corriger nom de table<br>Regex : replace par 'data']
    E --> C2{Re-executer ?}
    C2 -->|Oui| D
    C2 -->|Non| F

    D --> G[Reponse avec SQL + interpretation]
    F --> G2[Reponse sans SQL, langage naturel]

    H[LLM output tronque<br>stop_reason = max_tokens] --> I[Auto-repair JSON<br>fermer accolades/crochets/guillemets]
    I --> J{JSON valide ?}
    J -->|Oui| K[Continuer le traitement]
    J -->|Non| L[Erreur 500]

    style F fill:#422006,stroke:#f59e0b,color:#fff
    style I fill:#422006,stroke:#f59e0b,color:#fff
```

---

## 12. Limites et Contraintes Techniques

| Contrainte | Valeur | Impact |
|------------|--------|--------|
| Taille max fichier | 100 Mo | Suffisant pour la majorite des CSV/Excel PME |
| Lignes max dataset | 1 000 000 | Au-dela, les pipelines ML deviennent lents |
| Lignes min pour ML | 50 | En dessous, les modeles ne sont pas fiables |
| Max modalites one-hot | 15 | Les colonnes haute cardinalite sont ignorees |
| Resultats SQL max | 500 lignes | Tronque pour eviter surcharge LLM |
| Lignes envoyees au LLM | 50 max | Jamais de dataset complet envoye |
| Cold start Render free | ~30 secondes | Apres 15 min d'inactivite |
| Expiration JWT | 24 heures | Re-authentification quotidienne |
| Modeles ML non persistes | Re-entraine a chaque fois | Pas de cache de modele |
| SHAP | Installe, non utilise | Interpretabilite ML future |

---

_Document genere pour la preparation de la presentation PowerPoint MegLabs._
_Tous les schemas Mermaid sont compatibles avec les outils de rendu Markdown (GitHub, VS Code, Obsidian, etc.)._
