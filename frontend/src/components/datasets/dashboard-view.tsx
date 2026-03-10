"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { datasetsApi } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import ChartRenderer from "@/components/charts/chart-renderer";

interface DashboardViewProps {
  datasetId: string;
  workspaceId: string;
  analysisResult: Record<string, unknown> | null;
  onGoToReport: () => void;
  onBiDashboardReady?: (data: Record<string, unknown>) => void;
}

interface SuggestedAnalysis {
  question: string;
  type: string;
  description: string;
}

interface BIChart {
  type: string;
  title: string;
  data: Record<string, unknown>;
  description: string;
  interpretation?: string;
}

interface BIKPI {
  label: string;
  value: number;
  unit?: string;
  description: string;
}

interface BIAnalysis {
  axis_title: string;
  insight: string;
  charts: BIChart[];
  kpis: BIKPI[];
}

interface BIProblem {
  problem: string;
  severity: string;
  evidence: string;
  solutions: string[];
  expected_impact: string;
}

interface BIDashboardData {
  analyses: BIAnalysis[];
  problems_and_solutions: BIProblem[];
  executive_summary: string;
  row_count: number;
  column_count: number;
}

type Phase = "selection" | "loading" | "dashboard";

export default function DashboardView({ datasetId, workspaceId, analysisResult, onGoToReport, onBiDashboardReady }: DashboardViewProps) {
  const [phase, setPhase] = useState<Phase>("selection");
  const [selectedAxes, setSelectedAxes] = useState<Set<number>>(new Set());
  const [biDashboard, setBiDashboard] = useState<BIDashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [customAxis, setCustomAxis] = useState("");
  const [customAxes, setCustomAxes] = useState<SuggestedAnalysis[]>([]);

  const analysis = analysisResult as {
    summary?: string;
    suggested_analyses?: SuggestedAnalysis[];
    ml_suggestions?: { task: string; description: string; target_column?: string }[];
  } | null;

  const aiAxes = analysis?.suggested_analyses || [];
  const axes = [...aiAxes, ...customAxes];

  const toggleAxis = (index: number) => {
    setSelectedAxes((prev) => {
      const next = new Set(prev);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  };

  const selectAll = () => {
    setSelectedAxes(new Set(axes.map((_, i) => i)));
  };

  const addCustomAxis = () => {
    if (!customAxis.trim()) return;
    const newAxis: SuggestedAnalysis = {
      question: customAxis.trim(),
      type: "custom",
      description: "Axe d'analyse personnalise par l'utilisateur",
    };
    setCustomAxes((prev) => [...prev, newAxis]);
    const newIndex = axes.length; // will be the index of this new axis
    setSelectedAxes((prev) => new Set([...prev, newIndex]));
    setCustomAxis("");
  };

  const generateBIDashboard = async () => {
    if (selectedAxes.size === 0) return;
    setPhase("loading");
    setError(null);
    try {
      const selected = Array.from(selectedAxes).map((i) => axes[i]);
      const res = await datasetsApi.biDashboard(datasetId, selected);
      setBiDashboard(res.data);
      onBiDashboardReady?.(res.data);
      setPhase("dashboard");
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } }; message?: string };
      const detail = axiosErr?.response?.data?.detail || axiosErr?.message || "Erreur lors de la generation du dashboard BI";
      setError(detail);
      setPhase("selection");
    }
  };

  const typeBadgeStyle = (type: string) => {
    switch (type) {
      case "predictive": return "bg-cyan-500/20 text-cyan-400 border-cyan-500/30";
      case "comparative": return "bg-orange-500/20 text-orange-400 border-orange-500/30";
      case "segmentation": return "bg-purple-500/20 text-purple-400 border-purple-500/30";
      case "custom": return "bg-green-500/20 text-green-400 border-green-500/30";
      default: return "bg-blue-500/20 text-blue-400 border-blue-500/30";
    }
  };

  // PHASE 1: Axis selection
  if (phase === "selection") {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-2xl font-bold text-white">Dashboard BI</h2>
            <p className="text-slate-400 text-sm mt-1">
              Selectionnez les axes d&apos;analyse pour generer votre dashboard
            </p>
          </div>
        </div>

        {/* AI Summary */}
        {analysis?.summary && (
          <Card className="bg-purple-500/10 border-purple-500/30">
            <CardContent className="py-4">
              <p className="text-purple-300 text-sm font-medium mb-1">Analyse IA du dataset</p>
              <p className="text-slate-300 text-sm">{analysis.summary}</p>
            </CardContent>
          </Card>
        )}

        {error && (
          <Card className="bg-red-500/10 border-red-500/30">
            <CardContent className="py-3">
              <p className="text-red-400 text-sm">{error}</p>
            </CardContent>
          </Card>
        )}

        {/* Analysis Axes Selection */}
        {axes.length > 0 ? (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold text-slate-300">Axes d&apos;analyse proposes par l&apos;IA</h3>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  className="border-slate-700 text-slate-400 hover:bg-slate-800"
                  onClick={selectAll}
                >
                  Tout selectionner
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="border-slate-700 text-slate-400 hover:bg-slate-800"
                  onClick={() => setSelectedAxes(new Set())}
                >
                  Deselectionner
                </Button>
              </div>
            </div>

            <div className="grid gap-3 md:grid-cols-2">
              {axes.map((axis, i) => {
                const isSelected = selectedAxes.has(i);
                return (
                  <Card
                    key={i}
                    className={`cursor-pointer transition-all ${
                      isSelected
                        ? "bg-blue-500/10 border-blue-500/50 ring-1 ring-blue-500/30"
                        : "bg-slate-900 border-slate-800 hover:border-slate-700"
                    }`}
                    onClick={() => toggleAxis(i)}
                  >
                    <CardContent className="py-4">
                      <div className="flex items-start gap-3">
                        <div className={`mt-0.5 w-5 h-5 rounded border-2 flex items-center justify-center shrink-0 transition ${
                          isSelected ? "bg-blue-600 border-blue-600" : "border-slate-600"
                        }`}>
                          {isSelected && (
                            <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                            </svg>
                          )}
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-white text-sm font-medium">{axis.question}</p>
                            <Badge variant="outline" className={`text-[10px] shrink-0 ${typeBadgeStyle(axis.type)}`}>
                              {axis.type}
                            </Badge>
                          </div>
                          <p className="text-slate-500 text-xs mt-1.5">{axis.description}</p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>

            {/* Custom axis input */}
            <Card className="bg-slate-900 border-slate-800 border-dashed">
              <CardContent className="py-4">
                <p className="text-sm text-slate-400 mb-2">Votre propre axe d&apos;analyse</p>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={customAxis}
                    onChange={(e) => setCustomAxis(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && addCustomAxis()}
                    placeholder="Ex: Quel est le taux de retention par segment client ?"
                    className="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                  />
                  <Button
                    size="sm"
                    className="bg-blue-600 hover:bg-blue-700 shrink-0"
                    disabled={!customAxis.trim()}
                    onClick={addCustomAxis}
                  >
                    Ajouter
                  </Button>
                </div>
              </CardContent>
            </Card>

            {/* Generate button */}
            <div className="flex justify-center pt-4">
              <Button
                className="bg-blue-600 hover:bg-blue-700 px-10 py-3 text-base disabled:opacity-50"
                disabled={selectedAxes.size === 0}
                onClick={generateBIDashboard}
              >
                Generer le Dashboard BI ({selectedAxes.size} axe{selectedAxes.size > 1 ? "s" : ""})
              </Button>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <Card className="bg-slate-900 border-slate-800">
              <CardContent className="py-12 text-center">
                <p className="text-slate-400 mb-2">Aucun axe d&apos;analyse suggere par l&apos;IA.</p>
                <p className="text-slate-500 text-sm">Lancez l&apos;analyse IA dans l&apos;etape Exploration, ou ajoutez votre propre axe ci-dessous.</p>
              </CardContent>
            </Card>

            {/* Custom axis input for empty state */}
            <Card className="bg-slate-900 border-slate-800 border-dashed">
              <CardContent className="py-4">
                <p className="text-sm text-slate-400 mb-2">Votre propre axe d&apos;analyse</p>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={customAxis}
                    onChange={(e) => setCustomAxis(e.target.value)}
                    onKeyDown={(e) => e.key === "Enter" && addCustomAxis()}
                    placeholder="Ex: Quel est le taux de retention par segment client ?"
                    className="flex-1 bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                  />
                  <Button
                    size="sm"
                    className="bg-blue-600 hover:bg-blue-700 shrink-0"
                    disabled={!customAxis.trim()}
                    onClick={addCustomAxis}
                  >
                    Ajouter
                  </Button>
                </div>
              </CardContent>
            </Card>

            {/* Show custom axes if any + generate button */}
            {customAxes.length > 0 && (
              <>
                <div className="grid gap-3 md:grid-cols-2">
                  {customAxes.map((axis, i) => {
                    const isSelected = selectedAxes.has(i);
                    return (
                      <Card
                        key={i}
                        className={`cursor-pointer transition-all ${
                          isSelected
                            ? "bg-green-500/10 border-green-500/50 ring-1 ring-green-500/30"
                            : "bg-slate-900 border-slate-800 hover:border-slate-700"
                        }`}
                        onClick={() => toggleAxis(i)}
                      >
                        <CardContent className="py-4">
                          <div className="flex items-start gap-3">
                            <div className={`mt-0.5 w-5 h-5 rounded border-2 flex items-center justify-center shrink-0 transition ${
                              isSelected ? "bg-green-600 border-green-600" : "border-slate-600"
                            }`}>
                              {isSelected && (
                                <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                                </svg>
                              )}
                            </div>
                            <div className="flex-1 min-w-0">
                              <div className="flex items-start justify-between gap-2">
                                <p className="text-white text-sm font-medium">{axis.question}</p>
                                <Badge variant="outline" className="text-[10px] shrink-0 bg-green-500/20 text-green-400 border-green-500/30">
                                  custom
                                </Badge>
                              </div>
                              <p className="text-slate-500 text-xs mt-1.5">{axis.description}</p>
                            </div>
                          </div>
                        </CardContent>
                      </Card>
                    );
                  })}
                </div>
                <div className="flex justify-center pt-4">
                  <Button
                    className="bg-blue-600 hover:bg-blue-700 px-10 py-3 text-base disabled:opacity-50"
                    disabled={selectedAxes.size === 0}
                    onClick={generateBIDashboard}
                  >
                    Generer le Dashboard BI ({selectedAxes.size} axe{selectedAxes.size > 1 ? "s" : ""})
                  </Button>
                </div>
              </>
            )}
          </div>
        )}

        {/* ML Suggestions */}
        {analysis?.ml_suggestions && analysis.ml_suggestions.length > 0 && (
          <div className="space-y-3">
            <h3 className="text-lg font-semibold text-slate-300">Suggestions Machine Learning</h3>
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {analysis.ml_suggestions.map((ml, i) => (
                <Card key={i} className="bg-slate-900 border-slate-800">
                  <CardContent className="py-3">
                    <div className="flex items-center gap-2 mb-1">
                      <Badge className={`text-xs ${
                        ml.task === "classification" ? "bg-blue-600"
                        : ml.task === "regression" ? "bg-indigo-600"
                        : ml.task === "decision_tree" ? "bg-emerald-600"
                        : "bg-slate-600"
                      }`}>
                        {ml.task}
                      </Badge>
                      {ml.target_column && (
                        <span className="text-xs text-slate-500">cible: {ml.target_column}</span>
                      )}
                    </div>
                    <p className="text-slate-400 text-xs">{ml.description}</p>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  }

  // PHASE: Loading
  if (phase === "loading") {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="text-center space-y-4">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500 mx-auto" />
          <div>
            <p className="text-white font-medium">Generation du Dashboard BI...</p>
            <p className="text-slate-400 text-sm mt-1">L&apos;agent IA analyse vos donnees selon les axes selectionnes</p>
          </div>
        </div>
      </div>
    );
  }

  // PHASE 2: BI Dashboard
  if (!biDashboard) return null;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white">Dashboard BI</h2>
          <p className="text-slate-400 text-sm mt-1">
            {biDashboard.row_count.toLocaleString()} lignes &middot; {biDashboard.analyses.length} axe{biDashboard.analyses.length > 1 ? "s" : ""} d&apos;analyse
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            className="border-slate-700 text-slate-300 hover:bg-slate-800"
            onClick={() => { setPhase("selection"); setBiDashboard(null); }}
          >
            Modifier les axes
          </Button>
          <Button className="bg-green-600 hover:bg-green-700" onClick={onGoToReport}>
            Generer le Rapport
          </Button>
        </div>
      </div>

      {/* Each analysis axis section */}
      {biDashboard.analyses.map((analysis, axisIdx) => (
        <div key={axisIdx} className="space-y-4">
          {/* Axis header */}
          <div className="flex items-start gap-3">
            <div className="w-8 h-8 rounded-full bg-blue-600 flex items-center justify-center text-white text-sm font-bold shrink-0 mt-0.5">
              {axisIdx + 1}
            </div>
            <div className="flex-1">
              <h3 className="text-lg font-semibold text-white">{analysis.axis_title}</h3>
              {analysis.insight && (
                <p className="text-slate-300 text-sm mt-1 leading-relaxed">{analysis.insight}</p>
              )}
            </div>
          </div>

          {/* KPIs for this axis */}
          {analysis.kpis.length > 0 && (
            <div className="grid gap-3 md:grid-cols-3 lg:grid-cols-4">
              {analysis.kpis.map((kpi, ki) => (
                <Card key={ki} className="bg-slate-900 border-slate-800">
                  <CardContent className="py-4">
                    <p className="text-xs text-slate-500 uppercase tracking-wide">{kpi.label}</p>
                    <p className="text-2xl font-bold text-white mt-1">
                      {formatNumber(kpi.value)}
                      {kpi.unit && <span className="text-sm text-slate-400 ml-1">{kpi.unit === "EUR" ? "\u20ac" : kpi.unit}</span>}
                    </p>
                    {kpi.description && (
                      <p className="text-xs text-slate-500 mt-1">{kpi.description}</p>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {/* Charts for this axis */}
          {analysis.charts.length > 0 && (
            <div className="grid gap-4 md:grid-cols-2">
              {analysis.charts.map((chart, ci) => (
                <Card key={ci} className="bg-slate-900 border-slate-800">
                  <CardContent className="py-4">
                    <ChartRenderer chart={{ type: chart.type, title: chart.title, data: chart.data }} />
                    {chart.description && (
                      <p className="text-xs text-slate-500 mt-2 italic">{chart.description}</p>
                    )}
                    {chart.interpretation && (
                      <div className="mt-3 p-3 rounded-lg bg-slate-800/50 border border-slate-700/50">
                        <p className="text-xs font-medium text-blue-400 mb-1">Analyse</p>
                        <p className="text-sm text-slate-300 leading-relaxed">{chart.interpretation}</p>
                      </div>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {/* Separator between axes */}
          {axisIdx < biDashboard.analyses.length - 1 && (
            <div className="border-b border-slate-800 my-2" />
          )}
        </div>
      ))}

      {/* Executive Summary */}
      {biDashboard.executive_summary && (
        <Card className="bg-blue-500/10 border-blue-500/30">
          <CardHeader className="pb-2">
            <CardTitle className="text-blue-400 text-lg">Synthese Executive</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-slate-300 text-sm leading-relaxed">{biDashboard.executive_summary}</p>
          </CardContent>
        </Card>
      )}

      {/* Problems & Solutions */}
      {biDashboard.problems_and_solutions && biDashboard.problems_and_solutions.length > 0 && (
        <div className="space-y-4">
          <h2 className="text-xl font-bold text-white">Problemes identifies & Solutions</h2>
          <div className="grid gap-4">
            {biDashboard.problems_and_solutions.map((item, i) => {
              const severityStyle = item.severity === "critique"
                ? "border-red-500/50 bg-red-500/5"
                : item.severity === "important"
                ? "border-orange-500/50 bg-orange-500/5"
                : "border-yellow-500/50 bg-yellow-500/5";
              const severityBadge = item.severity === "critique"
                ? "bg-red-500/20 text-red-400 border-red-500/30"
                : item.severity === "important"
                ? "bg-orange-500/20 text-orange-400 border-orange-500/30"
                : "bg-yellow-500/20 text-yellow-400 border-yellow-500/30";
              return (
                <Card key={i} className={`${severityStyle}`}>
                  <CardContent className="py-4 space-y-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex-1">
                        <div className="flex items-center gap-2 mb-1">
                          <Badge variant="outline" className={`text-[10px] ${severityBadge}`}>
                            {item.severity}
                          </Badge>
                        </div>
                        <p className="text-white font-medium text-sm">{item.problem}</p>
                      </div>
                    </div>
                    {item.evidence && (
                      <div className="text-xs text-slate-400 bg-slate-800/50 rounded-lg px-3 py-2">
                        <span className="font-medium text-slate-300">Evidence: </span>{item.evidence}
                      </div>
                    )}
                    <div>
                      <p className="text-xs font-medium text-green-400 mb-1">Solutions proposees:</p>
                      <ul className="space-y-1">
                        {item.solutions.map((sol, si) => (
                          <li key={si} className="text-sm text-slate-300 flex items-start gap-2">
                            <span className="text-green-400 mt-0.5 shrink-0">&#x2713;</span>
                            {sol}
                          </li>
                        ))}
                      </ul>
                    </div>
                    {item.expected_impact && (
                      <p className="text-xs text-slate-500 italic">Impact attendu: {item.expected_impact}</p>
                    )}
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      )}

      {/* CTA to report */}
      <div className="flex justify-center pt-4">
        <Button className="bg-green-600 hover:bg-green-700 px-8 py-3 text-base" onClick={onGoToReport}>
          Generer le Rapport Complet
        </Button>
      </div>
    </div>
  );
}
