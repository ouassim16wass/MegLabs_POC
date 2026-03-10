"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { datasetsApi, mlApi } from "@/lib/api";
import { toast } from "sonner";
import ResultCard, { type MLResult } from "@/components/datasets/result-card";

interface MLViewProps {
  datasetId: string;
  workspaceId: string;
  analysisResult: Record<string, unknown> | null;
}

interface MLSuggestion {
  id: string;
  title: string;
  task: string;
  description: string;
  target_column: string | null;
  selected_features?: string[];
  feature_rationale?: string;
  business_value: string;
  complexity: string;
  estimated_quality: string;
  plain_explanation?: string;
}

type Phase = "idle" | "loading" | "selecting" | "running" | "results";

const TASK_INFO: Record<string, { icon: string; label: string; color: string; desc: string }> = {
  classification: {
    icon: "\u{1F3AF}",
    label: "Prediction de categorie",
    color: "bg-blue-600",
    desc: "L'IA devine a quelle categorie appartient chaque element",
  },
  regression: {
    icon: "\u{1F4C8}",
    label: "Prediction de valeur",
    color: "bg-indigo-600",
    desc: "L'IA estime un chiffre (prix, montant, score...)",
  },
  decision_tree: {
    icon: "\u{1F333}",
    label: "Regles de decision",
    color: "bg-emerald-600",
    desc: "L'IA trouve les regles logiques dans vos donnees",
  },
};

export default function MLView({ datasetId, workspaceId, analysisResult }: MLViewProps) {
  const [phase, setPhase] = useState<Phase>("idle");
  const [suggestions, setSuggestions] = useState<MLSuggestion[]>([]);
  const [results, setResults] = useState<MLResult[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [runningTask, setRunningTask] = useState<string | null>(null);

  const loadSuggestions = async () => {
    setPhase("loading");
    setError(null);
    try {
      const res = await datasetsApi.mlSuggestions(datasetId, analysisResult);
      setSuggestions(res.data.suggestions || []);
      setPhase("selecting");
    } catch (err: unknown) {
      const axErr = err as { response?: { data?: { detail?: string } } };
      setError(axErr?.response?.data?.detail || "Erreur lors de l'analyse par l'IA");
      setPhase("idle");
    }
  };

  const runModel = async (suggestion: MLSuggestion) => {
    setRunningTask(suggestion.id);
    setError(null);
    try {
      const params: Record<string, unknown> = {
        dataset_id: datasetId,
        workspace_id: workspaceId,
        task: suggestion.task,
      };
      if (suggestion.target_column) params.target_column = suggestion.target_column;
      if (suggestion.selected_features) params.selected_features = suggestion.selected_features;

      const res = await mlApi.run(params as Parameters<typeof mlApi.run>[0]);
      setResults((prev) => [...prev, { ...res.data } as MLResult]);
      setPhase("results");
      toast.success("Analyse terminee !", { description: suggestion.title });
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } } };
      const detail = axiosErr?.response?.data?.detail || "Erreur lors de l'analyse";
      setError(detail);
      toast.error("Echec de l'analyse", { description: detail });
    } finally {
      setRunningTask(null);
    }
  };

  const taskInfo = (task: string) => TASK_INFO[task] || { icon: "\u{1F916}", label: task, color: "bg-slate-600", desc: "" };

  // ===== IDLE =====
  if (phase === "idle") {
    return (
      <div className="space-y-6">
        <div>
          <h2 className="text-2xl font-bold text-white">IA & Predictions</h2>
          <p className="text-slate-400 text-sm mt-1">
            L&apos;IA analyse vos donnees et repond a vos questions business
          </p>
        </div>

        {error && (
          <Card className="bg-red-500/10 border-red-500/30">
            <CardContent className="py-3">
              <p className="text-red-400 text-sm">{error}</p>
            </CardContent>
          </Card>
        )}

        <Card className="bg-slate-900 border-slate-800">
          <CardContent className="py-10 text-center">
            <p className="text-white text-xl font-semibold mb-2">Que peut faire l&apos;IA avec vos donnees ?</p>
            <p className="text-slate-400 text-sm mb-8 max-w-lg mx-auto">
              L&apos;IA va analyser vos donnees et vous proposer des analyses utiles.
              Pas besoin de competences techniques, tout est explique simplement.
            </p>
            <div className="flex flex-wrap justify-center gap-4 mb-8">
              {Object.entries(TASK_INFO).map(([key, info]) => (
                <div key={key} className="px-5 py-4 rounded-xl bg-slate-800/80 border border-slate-700 text-center w-[200px]">
                  <span className="text-3xl">{info.icon}</span>
                  <p className="font-semibold text-sm text-white mt-2">{info.label}</p>
                  <p className="text-xs text-slate-400 mt-1 leading-relaxed">{info.desc}</p>
                </div>
              ))}
            </div>
            <Button className="bg-purple-600 hover:bg-purple-700 px-10 py-3 text-base" onClick={loadSuggestions}>
              Lancer l&apos;analyse IA
            </Button>
          </CardContent>
        </Card>

        {results.length > 0 && (
          <div className="space-y-4">
            <h3 className="text-lg font-semibold text-slate-300">Resultats precedents</h3>
            {results.map((r, i) => (
              <ResultCard key={i} result={r} />
            ))}
          </div>
        )}
      </div>
    );
  }

  // ===== LOADING =====
  if (phase === "loading") {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="text-center space-y-4">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-purple-500 mx-auto" />
          <div>
            <p className="text-white font-medium text-lg">L&apos;IA analyse vos donnees...</p>
            <p className="text-slate-400 text-sm mt-1">
              Elle cherche les meilleures analyses possibles pour votre dataset
            </p>
          </div>
        </div>
      </div>
    );
  }

  // ===== SELECTING + RESULTS =====
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white">Analyses proposees</h2>
          <p className="text-slate-400 text-sm mt-1">
            L&apos;IA a identifie {suggestions.length} analyse{suggestions.length > 1 ? "s" : ""} utile{suggestions.length > 1 ? "s" : ""} pour vos donnees.
            Cliquez sur celle qui vous interesse.
          </p>
        </div>
        <Button variant="outline" className="border-slate-700 text-slate-300" onClick={loadSuggestions}>
          Relancer
        </Button>
      </div>

      {error && (
        <Card className="bg-red-500/10 border-red-500/30">
          <CardContent className="py-3">
            <p className="text-red-400 text-sm">{error}</p>
          </CardContent>
        </Card>
      )}

      {/* Suggestions */}
      <div className="space-y-4">
        {suggestions.map((s) => {
          const info = taskInfo(s.task);
          return (
            <Card key={s.id} className="bg-slate-900 border-slate-800 hover:border-purple-500/40 transition cursor-pointer group">
              <CardContent className="py-5">
                <div className="flex items-start gap-4">
                  {/* Icon */}
                  <div className={`w-12 h-12 rounded-xl ${info.color} flex items-center justify-center text-2xl shrink-0`}>
                    {info.icon}
                  </div>

                  {/* Content */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="text-white font-semibold text-base">{s.title}</p>
                        <div className="flex items-center gap-2 mt-1.5 flex-wrap">
                          <Badge className={`text-xs ${info.color}`}>{info.label}</Badge>
                          {s.estimated_quality && (
                            <Badge variant="outline" className={`text-[10px] ${
                              s.estimated_quality === "haute" ? "text-green-400 border-green-500/30" :
                              s.estimated_quality === "moyenne" ? "text-yellow-400 border-yellow-500/30" :
                              "text-slate-400 border-slate-500/30"
                            }`}>
                              Fiabilite estimee : {s.estimated_quality}
                            </Badge>
                          )}
                        </div>
                      </div>
                      <Button
                        size="sm"
                        className="bg-purple-600 hover:bg-purple-700 shrink-0"
                        onClick={() => runModel(s)}
                        disabled={runningTask !== null}
                      >
                        {runningTask === s.id ? (
                          <span className="flex items-center gap-2">
                            <span className="animate-spin rounded-full h-3 w-3 border-b-2 border-white" />
                            En cours...
                          </span>
                        ) : "Lancer cette analyse"}
                      </Button>
                    </div>

                    {/* Plain explanation — the most important part */}
                    {s.plain_explanation && (
                      <p className="text-slate-200 text-sm mt-3 leading-relaxed">{s.plain_explanation}</p>
                    )}

                    {/* Description */}
                    {s.description && s.description !== s.plain_explanation && (
                      <p className="text-slate-400 text-sm mt-2">{s.description}</p>
                    )}

                    {/* Business value — what you get */}
                    <div className="mt-3 p-3 rounded-lg bg-blue-500/5 border border-blue-500/20">
                      <p className="text-blue-400 text-xs font-semibold mb-1">Ce que ca vous apporte</p>
                      <p className="text-slate-300 text-sm">{s.business_value}</p>
                    </div>

                    {/* Feature rationale — why these data points */}
                    {s.feature_rationale && (
                      <div className="mt-2 p-3 rounded-lg bg-slate-800/50 border border-slate-700/50">
                        <p className="text-slate-400 text-xs font-semibold mb-1">Donnees utilisees par l&apos;IA</p>
                        <p className="text-slate-300 text-sm">{s.feature_rationale}</p>
                      </div>
                    )}
                  </div>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Results */}
      {results.length > 0 && (
        <div className="space-y-4">
          <h3 className="text-xl font-bold text-white mt-4">Resultats</h3>
          {results.map((r, i) => (
            <ResultCard key={i} result={r} />
          ))}
        </div>
      )}
    </div>
  );
}
