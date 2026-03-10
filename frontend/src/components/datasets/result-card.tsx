"use client";

import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import ChartRenderer from "@/components/charts/chart-renderer";

interface TreeRule {
  conditions: string;
  prediction: string;
  samples: number;
}

export interface MLResult {
  analysis_id: string;
  task: string;
  model_type: string;
  metrics: Record<string, number>;
  feature_importance: Record<string, number> | null;
  visualizations: { type: string; title: string; data: Record<string, unknown> }[];
  narrative: string;
  recommendations: { action: string; detail: string; priority: string }[];
  tree_rules?: TreeRule[];
  tree_text?: string;
  results?: {
    all_model_scores?: Record<string, number>;
    best_model?: string;
    n_samples?: number;
    n_features?: number;
    n_classes?: number;
    [key: string]: unknown;
  };
}

/* ---- Helpers for non-technical display ---- */

function modelTitle(task: string, modelType: string): string {
  if (task === "decision_tree") return "Analyse par regles de decision";
  if (task === "classification") return "Prediction de categorie";
  if (task === "regression") return "Prediction de valeur";
  return modelType;
}

function modelIcon(task: string): string {
  if (task === "classification") return "\u{1F3AF}";
  if (task === "regression") return "\u{1F4C8}";
  if (task === "decision_tree") return "\u{1F333}";
  return "\u{1F916}";
}

function modelColor(task: string): string {
  if (task === "classification") return "bg-blue-600";
  if (task === "regression") return "bg-indigo-600";
  if (task === "decision_tree") return "bg-emerald-600";
  return "bg-slate-600";
}

/** Convert raw metrics to a single 0-10 reliability score */
function reliabilityScore(metrics: Record<string, number>, task: string): number {
  if (task === "classification" || task === "decision_tree") {
    const acc = metrics.accuracy ?? metrics.f1_score ?? 0;
    return Math.round(acc * 10);
  }
  if (task === "regression") {
    const r2 = Math.max(0, metrics.r2_score ?? 0);
    return Math.round(r2 * 10);
  }
  return 5;
}

function reliabilityLabel(score: number): { text: string; color: string } {
  if (score >= 8) return { text: "Tres fiable", color: "text-green-400" };
  if (score >= 6) return { text: "Fiable", color: "text-green-400" };
  if (score >= 4) return { text: "Correct", color: "text-yellow-400" };
  return { text: "A ameliorer", color: "text-red-400" };
}

/** Make feature names human-readable */
function humanizeFeature(name: string): string {
  return name
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

/** Convert tree rule conditions to plain French */
function humanizeCondition(conditions: string): string {
  return conditions
    .replace(/ ET /g, " et ")
    .replace(/ <= /g, " est inferieur a ")
    .replace(/ > /g, " est superieur a ")
    .replace(/ >= /g, " est superieur ou egal a ")
    .replace(/ < /g, " est inferieur a ");
}

export default function ResultCard({ result }: { result: MLResult }) {
  const score = reliabilityScore(result.metrics, result.task);
  const reliability = reliabilityLabel(score);
  const maxImp = result.feature_importance
    ? Math.max(...Object.values(result.feature_importance))
    : 1;

  return (
    <Card className="bg-slate-900 border-slate-800 overflow-hidden">
      {/* Header */}
      <div className={`${modelColor(result.task)} px-5 py-4`}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-3xl">{modelIcon(result.task)}</span>
            <div>
              <h3 className="text-white font-bold text-lg">
                {modelTitle(result.task, result.model_type)}
              </h3>
              {result.results?.n_samples && (
                <p className="text-white/70 text-sm">
                  Analyse de {result.results.n_samples.toLocaleString("fr-FR")} donnees
                </p>
              )}
            </div>
          </div>
          <Badge className="bg-white/20 text-white border-0 text-sm px-3 py-1">
            Termine
          </Badge>
        </div>
      </div>

      <CardContent className="space-y-5 pt-5">
        {/* Reliability score — big and clear */}
        <div className="flex items-center gap-6 p-4 bg-slate-800/50 rounded-xl">
          <div className="text-center">
            <p className="text-4xl font-black text-white">{score}<span className="text-lg text-slate-400">/10</span></p>
            <p className={`text-sm font-semibold mt-1 ${reliability.color}`}>{reliability.text}</p>
          </div>
          <div className="flex-1">
            <p className="text-slate-300 text-sm">
              {score >= 8
                ? "Le modele donne des resultats tres fiables. Vous pouvez vous appuyer dessus pour prendre des decisions."
                : score >= 6
                ? "Le modele donne de bons resultats. Il peut guider vos decisions avec une marge d'erreur raisonnable."
                : score >= 4
                ? "Le modele fonctionne mais n'est pas assez precis pour des decisions critiques. Il donne une tendance generale."
                : "Le modele a du mal avec ces donnees. Les resultats sont a prendre avec precaution."
              }
            </p>
            {/* Visual bar */}
            <div className="mt-3 bg-slate-700 rounded-full h-3 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all ${
                  score >= 6 ? "bg-green-500" : score >= 4 ? "bg-yellow-500" : "bg-red-500"
                }`}
                style={{ width: `${score * 10}%` }}
              />
            </div>
          </div>
        </div>

        {/* Narrative — the main explanation */}
        {result.narrative && (
          <div className="bg-purple-500/10 border border-purple-500/20 rounded-xl p-4">
            <p className="text-purple-400 font-semibold text-sm mb-2">Ce que l&apos;IA a decouvert</p>
            <p className="text-slate-200 text-sm leading-relaxed whitespace-pre-line">{result.narrative}</p>
          </div>
        )}

        {/* What influences the results — simplified feature importance */}
        {result.feature_importance && Object.keys(result.feature_importance).length > 0 && (
          <div>
            <p className="text-white font-semibold text-sm mb-3">Ce qui influence le plus les resultats</p>
            <div className="space-y-2">
              {Object.entries(result.feature_importance).slice(0, 6).map(([feat, imp], i) => (
                <div key={feat} className="flex items-center gap-3">
                  <span className="text-lg w-7 text-center">
                    {i === 0 ? "\u{1F947}" : i === 1 ? "\u{1F948}" : i === 2 ? "\u{1F949}" : "\u{25CF}"}
                  </span>
                  <div className="flex-1">
                    <div className="flex items-center justify-between mb-1">
                      <span className="text-sm text-slate-200">{humanizeFeature(feat)}</span>
                      <span className="text-xs text-slate-400">{(imp * 100).toFixed(0)}%</span>
                    </div>
                    <div className="bg-slate-800 rounded-full h-2">
                      <div
                        className="bg-purple-500 h-2 rounded-full"
                        style={{ width: `${Math.min((imp / maxImp) * 100, 100)}%` }}
                      />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Decision Tree Rules — translated to plain language */}
        {result.tree_rules && result.tree_rules.length > 0 && (
          <div>
            <p className="text-white font-semibold text-sm mb-3">Regles decouvertes par l&apos;IA</p>
            <div className="space-y-2 max-h-72 overflow-y-auto">
              {result.tree_rules.slice(0, 8).map((rule, ri) => (
                <div key={ri} className="bg-slate-800/50 rounded-lg p-3 border border-slate-700/50">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-emerald-400 font-semibold text-sm">
                      Resultat : {rule.prediction}
                    </span>
                    <span className="text-slate-500 text-xs">({rule.samples} cas concernes)</span>
                  </div>
                  <p className="text-slate-300 text-xs">
                    Quand {humanizeCondition(rule.conditions)}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Charts */}
        {result.visualizations && result.visualizations.length > 0 && (
          <div>
            <p className="text-white font-semibold text-sm mb-3">Graphiques</p>
            <div className="grid gap-4 md:grid-cols-2">
              {result.visualizations.map((viz, vi) => (
                <Card key={vi} className="bg-slate-800/50 border-slate-700">
                  <CardContent className="py-3">
                    <ChartRenderer chart={{ type: viz.type, title: viz.title, data: viz.data }} />
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {/* Recommendations — actionable */}
        {result.recommendations && result.recommendations.length > 0 && (
          <div>
            <p className="text-white font-semibold text-sm mb-3">Actions recommandees</p>
            <div className="space-y-2">
              {result.recommendations.map((rec, ri) => (
                <div key={ri} className="flex items-start gap-3 bg-slate-800/50 rounded-lg p-3 border border-slate-700/50">
                  <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 text-sm ${
                    rec.priority === "haute"
                      ? "bg-red-500/20 text-red-400"
                      : "bg-yellow-500/20 text-yellow-400"
                  }`}>
                    {rec.priority === "haute" ? "!" : "\u{2139}"}
                  </div>
                  <div>
                    <p className="text-white text-sm font-medium">{rec.action}</p>
                    <p className="text-slate-400 text-xs mt-0.5">{rec.detail}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
