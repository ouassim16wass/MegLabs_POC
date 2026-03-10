"use client";

import { useEffect, useState, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { datasetsApi } from "@/lib/api";

interface DataExplorerProps {
  datasetId: string;
  workspaceId: string;
  onAnalysisDone: (result: Record<string, unknown>) => void;
  onGoToDashboard: () => void;
}

interface DatasetInfo {
  id: string;
  name: string;
  original_filename: string;
  file_type: string;
  row_count: number;
  column_count: number;
  column_types: Record<string, string>;
  profiling_summary: Record<string, Record<string, unknown>>;
  quality_score: { overall: number; completeness: number; uniqueness: number; validity: number; consistency: number } | null;
  natural_summary: string | null;
  status: string;
}

interface PreviewData {
  columns: string[];
  dtypes: Record<string, string>;
  data: Record<string, unknown>[];
  total_rows: number;
}

interface AnalysisResult {
  summary: string;
  data_quality_note?: string;
  suggested_analyses: { question: string; type: string; description: string }[];
  ml_suggestions: { task: string; description: string; target_column?: string }[];
  cleaning_needed?: boolean;
  cleaning_note?: string;
}

interface CleanResult {
  message: string;
  audit_trail: { action: string; details: string; affected_rows: number }[];
  actions_count: number;
  rows_before: number;
  rows_after: number;
  new_quality_score: { overall: number };
}

export default function DataExplorer({ datasetId, workspaceId, onAnalysisDone, onGoToDashboard }: DataExplorerProps) {
  const [dataset, setDataset] = useState<DatasetInfo | null>(null);
  const [preview, setPreview] = useState<PreviewData | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [cleanResult, setCleanResult] = useState<CleanResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [cleaning, setCleaning] = useState(false);
  const [activeTab, setActiveTab] = useState("apercu");
  const [filterColumn, setFilterColumn] = useState<string>("");
  const [filterValue, setFilterValue] = useState("");

  const loadDataset = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [dsRes, prevRes] = await Promise.all([
        datasetsApi.get(datasetId),
        datasetsApi.preview(datasetId, 100),
      ]);
      setDataset(dsRes.data);
      setPreview(prevRes.data);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Erreur lors du chargement";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [datasetId]);

  useEffect(() => {
    loadDataset();
    setAnalysis(null);
    setCleanResult(null);
  }, [loadDataset]);

  const handleAnalyze = async () => {
    setAnalyzing(true);
    try {
      const res = await datasetsApi.analyze(datasetId);
      setAnalysis(res.data);
      onAnalysisDone(res.data);
      setActiveTab("analyse");
    } catch {
      // Error
    } finally {
      setAnalyzing(false);
    }
  };

  const handleClean = async () => {
    setCleaning(true);
    try {
      const res = await datasetsApi.clean(datasetId);
      setCleanResult(res.data);
      await loadDataset();
    } catch {
      // Error
    } finally {
      setCleaning(false);
    }
  };

  const qualityColor = (score: number) => {
    if (score >= 80) return "text-green-400";
    if (score >= 60) return "text-yellow-400";
    return "text-red-400";
  };

  const qualityBg = (score: number) => {
    if (score >= 80) return "bg-green-500/20 border-green-500/30";
    if (score >= 60) return "bg-yellow-500/20 border-yellow-500/30";
    return "bg-red-500/20 border-red-500/30";
  };

  const typeIcon = (type: string) => {
    switch (type) {
      case "numeric": return "123";
      case "categorical": return "ABC";
      case "datetime": return "CAL";
      case "text": return "TXT";
      case "identifier": return "ID";
      default: return "?";
    }
  };

  const typeBadgeColor = (type: string) => {
    switch (type) {
      case "numeric": return "bg-blue-500/20 text-blue-400 border-blue-500/30";
      case "categorical": return "bg-purple-500/20 text-purple-400 border-purple-500/30";
      case "datetime": return "bg-cyan-500/20 text-cyan-400 border-cyan-500/30";
      case "text": return "bg-orange-500/20 text-orange-400 border-orange-500/30";
      case "identifier": return "bg-slate-500/20 text-slate-400 border-slate-500/30";
      default: return "bg-slate-500/20 text-slate-400 border-slate-500/30";
    }
  };

  const filteredData = preview?.data.filter((row) => {
    if (!filterColumn || !filterValue) return true;
    const val = String(row[filterColumn] ?? "").toLowerCase();
    return val.includes(filterValue.toLowerCase());
  }) ?? [];

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="text-center space-y-3">
          <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-blue-500 mx-auto" />
          <p className="text-slate-400">Chargement du dataset...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-center py-10">
        <p className="text-red-400 mb-2">Erreur: {error}</p>
        <Button variant="outline" onClick={loadDataset}>Reessayer</Button>
      </div>
    );
  }

  if (!dataset || !preview) {
    return <p className="text-slate-400 text-center py-10">Dataset introuvable.</p>;
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-white">{dataset.name}</h2>
          <p className="text-slate-400 text-sm mt-1">
            {dataset.row_count?.toLocaleString()} lignes &middot; {dataset.column_count} colonnes &middot; {dataset.file_type.toUpperCase()}
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            className="border-slate-700 text-slate-300 hover:bg-slate-800"
            onClick={handleClean}
            disabled={cleaning}
          >
            {cleaning ? "Nettoyage..." : "Nettoyer les donnees"}
          </Button>
          <Button
            className="bg-purple-600 hover:bg-purple-700"
            onClick={handleAnalyze}
            disabled={analyzing}
          >
            {analyzing ? "Analyse en cours..." : "Analyse IA"}
          </Button>
          {analysis && (
            <Button className="bg-blue-600 hover:bg-blue-700" onClick={onGoToDashboard}>
              Voir le Dashboard
            </Button>
          )}
        </div>
      </div>

      {/* Quality + Summary */}
      <div className="grid gap-4 md:grid-cols-3">
        {dataset.quality_score && (
          <Card className={`border ${qualityBg(dataset.quality_score.overall)}`}>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm text-slate-300">Score Qualite</CardTitle>
            </CardHeader>
            <CardContent>
              <div className={`text-4xl font-bold ${qualityColor(dataset.quality_score.overall)}`}>
                {dataset.quality_score.overall}%
              </div>
              <div className="grid grid-cols-2 gap-2 mt-3 text-xs text-slate-400">
                <div>Completude: <span className="text-white">{dataset.quality_score.completeness}%</span></div>
                <div>Unicite: <span className="text-white">{dataset.quality_score.uniqueness}%</span></div>
                <div>Validite: <span className="text-white">{dataset.quality_score.validity}%</span></div>
                <div>Coherence: <span className="text-white">{dataset.quality_score.consistency}%</span></div>
              </div>
            </CardContent>
          </Card>
        )}

        {dataset.natural_summary ? (
          <Card className="bg-slate-900 border-slate-800 md:col-span-2">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm text-slate-300">Resume IA</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-slate-300 text-sm leading-relaxed">{dataset.natural_summary}</p>
            </CardContent>
          </Card>
        ) : (
          <Card className="bg-slate-900 border-slate-800 md:col-span-2">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm text-slate-300">Statistiques</CardTitle>
            </CardHeader>
            <CardContent className="grid grid-cols-3 gap-4">
              <div className="text-center">
                <div className="text-2xl font-bold text-white">{dataset.row_count?.toLocaleString()}</div>
                <div className="text-xs text-slate-400">Lignes</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-white">{dataset.column_count}</div>
                <div className="text-xs text-slate-400">Colonnes</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-white">{dataset.file_type.toUpperCase()}</div>
                <div className="text-xs text-slate-400">Format</div>
              </div>
            </CardContent>
          </Card>
        )}
      </div>

      {/* Cleaning result */}
      {cleanResult && (
        <Card className="bg-green-500/10 border-green-500/30">
          <CardContent className="py-4">
            <p className="text-green-400 font-medium">{cleanResult.message}</p>
            <p className="text-sm text-slate-400 mt-1">
              {cleanResult.actions_count} actions &middot; {cleanResult.rows_before} &rarr; {cleanResult.rows_after} lignes
              &middot; Nouveau score: <span className={qualityColor(cleanResult.new_quality_score.overall)}>{cleanResult.new_quality_score.overall}%</span>
            </p>
            {cleanResult.audit_trail.length > 0 && (
              <div className="mt-3 space-y-1">
                {cleanResult.audit_trail.map((action, i) => (
                  <div key={i} className="text-xs text-slate-400 flex items-start gap-2">
                    <span className="text-green-500 mt-0.5">&#10003;</span>
                    <span>{action.details}</span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Inner tabs */}
      <Tabs value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="bg-slate-900 border border-slate-800">
          <TabsTrigger value="apercu">Apercu des donnees</TabsTrigger>
          <TabsTrigger value="colonnes">Colonnes ({dataset.column_count})</TabsTrigger>
          <TabsTrigger value="analyse">
            Analyse IA
            {analysis && <span className="ml-1 w-2 h-2 bg-purple-500 rounded-full inline-block" />}
          </TabsTrigger>
        </TabsList>

        {/* Data preview */}
        <TabsContent value="apercu" className="space-y-4">
          <div className="flex gap-3 items-center">
            <select
              className="bg-slate-900 border border-slate-700 rounded-md px-3 py-2 text-sm text-slate-300"
              value={filterColumn}
              onChange={(e) => setFilterColumn(e.target.value)}
            >
              <option value="">Filtrer par colonne...</option>
              {preview.columns.map((col) => (
                <option key={col} value={col}>{col}</option>
              ))}
            </select>
            {filterColumn && (
              <input
                type="text"
                placeholder="Valeur..."
                className="bg-slate-900 border border-slate-700 rounded-md px-3 py-2 text-sm text-slate-300 w-64"
                value={filterValue}
                onChange={(e) => setFilterValue(e.target.value)}
              />
            )}
            <span className="text-xs text-slate-500 ml-auto">
              {filteredData.length} / {preview.total_rows} lignes affichees
            </span>
          </div>

          <ScrollArea className="h-[500px] rounded-md border border-slate-800">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-slate-900 z-10">
                  <tr>
                    <th className="text-left px-3 py-2 text-slate-500 font-medium text-xs">#</th>
                    {preview.columns.map((col) => (
                      <th key={col} className="text-left px-3 py-2 text-slate-400 font-medium text-xs whitespace-nowrap">
                        {col}
                        <span className="ml-1 text-slate-600">({dataset.column_types?.[col] || preview.dtypes[col]})</span>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {filteredData.map((row, i) => (
                    <tr key={i} className="border-t border-slate-800/50 hover:bg-slate-800/30">
                      <td className="px-3 py-1.5 text-slate-600 text-xs">{i + 1}</td>
                      {preview.columns.map((col) => (
                        <td key={col} className="px-3 py-1.5 text-slate-300 text-xs whitespace-nowrap max-w-[200px] truncate">
                          {row[col] === null || row[col] === "" ? (
                            <span className="text-slate-600 italic">null</span>
                          ) : (
                            String(row[col])
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </ScrollArea>
        </TabsContent>

        {/* Column profiling */}
        <TabsContent value="colonnes" className="space-y-3">
          <div className="grid gap-3 md:grid-cols-2">
            {preview.columns.map((col) => {
              const colType = dataset.column_types?.[col] || "unknown";
              const profile = dataset.profiling_summary?.[col] || {};
              return (
                <Card key={col} className="bg-slate-900 border-slate-800">
                  <CardContent className="py-4">
                    <div className="flex items-center justify-between mb-2">
                      <div className="flex items-center gap-2">
                        <span className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${typeBadgeColor(colType)}`}>
                          {typeIcon(colType)}
                        </span>
                        <span className="font-medium text-white text-sm">{col}</span>
                      </div>
                      <Badge variant="outline" className="text-xs">{preview.dtypes[col]}</Badge>
                    </div>
                    <Separator className="bg-slate-800 my-2" />
                    <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
                      {profile.missing_pct !== undefined && (
                        <div className="text-slate-400">
                          Manquant: <span className={Number(profile.missing_pct) > 5 ? "text-red-400" : "text-green-400"}>
                            {Number(profile.missing_pct).toFixed(1)}%
                          </span>
                        </div>
                      )}
                      {profile.unique !== undefined && (
                        <div className="text-slate-400">Uniques: <span className="text-white">{String(profile.unique)}</span></div>
                      )}
                      {colType === "numeric" && (
                        <>
                          {profile.mean !== undefined && (
                            <div className="text-slate-400">Moy: <span className="text-white">{Number(profile.mean).toFixed(2)}</span></div>
                          )}
                          {profile.std !== undefined && (
                            <div className="text-slate-400">Ecart-type: <span className="text-white">{Number(profile.std).toFixed(2)}</span></div>
                          )}
                          {profile.min !== undefined && (
                            <div className="text-slate-400">Min: <span className="text-white">{String(profile.min)}</span></div>
                          )}
                          {profile.max !== undefined && (
                            <div className="text-slate-400">Max: <span className="text-white">{String(profile.max)}</span></div>
                          )}
                        </>
                      )}
                      {colType === "categorical" && profile.top_values ? (
                        <div className="col-span-2 mt-1">
                          <span className="text-slate-500">Top valeurs:</span>
                          <div className="flex flex-wrap gap-1 mt-1">
                            {Object.entries(profile.top_values as Record<string, number>).slice(0, 5).map(([val, count]) => (
                              <span key={val} className="bg-slate-800 text-slate-300 px-1.5 py-0.5 rounded text-[10px]">
                                {val} ({String(count)})
                              </span>
                            ))}
                          </div>
                        </div>
                      ) : null}
                      {colType === "datetime" && (
                        <>
                          {profile.min_date && (
                            <div className="text-slate-400">Debut: <span className="text-white">{String(profile.min_date)}</span></div>
                          )}
                          {profile.max_date && (
                            <div className="text-slate-400">Fin: <span className="text-white">{String(profile.max_date)}</span></div>
                          )}
                        </>
                      )}
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </TabsContent>

        {/* AI Analysis */}
        <TabsContent value="analyse" className="space-y-6">
          {!analysis && !analyzing && (
            <Card className="bg-slate-900 border-slate-800">
              <CardContent className="py-12 text-center">
                <p className="text-slate-400 mb-4">
                  Lancez l&apos;analyse IA pour obtenir des suggestions d&apos;analyse personnalisees
                </p>
                <Button className="bg-purple-600 hover:bg-purple-700" onClick={handleAnalyze}>
                  Lancer l&apos;analyse IA
                </Button>
              </CardContent>
            </Card>
          )}

          {analyzing && (
            <Card className="bg-slate-900 border-slate-800">
              <CardContent className="py-12 text-center">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-purple-500 mx-auto mb-4" />
                <p className="text-slate-400">L&apos;agent analyse votre dataset...</p>
              </CardContent>
            </Card>
          )}

          {analysis && (
            <>
              <Card className="bg-slate-900 border-slate-800">
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm text-purple-400">Comprehension du dataset</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <p className="text-slate-300 text-sm leading-relaxed">{analysis.summary}</p>
                  {analysis.data_quality_note && (
                    <p className="text-xs text-slate-500 italic">{analysis.data_quality_note}</p>
                  )}
                  {analysis.cleaning_needed && analysis.cleaning_note && (
                    <div className="flex items-center gap-2 bg-yellow-500/10 border border-yellow-500/30 rounded-md p-3">
                      <span className="text-yellow-400 text-sm">&#9888;</span>
                      <p className="text-yellow-300 text-xs">{analysis.cleaning_note}</p>
                      <Button
                        size="sm"
                        variant="outline"
                        className="ml-auto border-yellow-500/50 text-yellow-400 hover:bg-yellow-500/20 text-xs"
                        onClick={handleClean}
                        disabled={cleaning}
                      >
                        Nettoyer
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>

              {/* Suggested Analyses */}
              {analysis.suggested_analyses.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-lg font-semibold text-white">Axes d&apos;analyse suggeres</h3>
                  <div className="grid gap-3 md:grid-cols-2">
                    {analysis.suggested_analyses.map((s, i) => (
                      <Card key={i} className="bg-slate-900 border-slate-800">
                        <CardContent className="py-4">
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-white text-sm font-medium">{s.question}</p>
                            <Badge
                              variant="outline"
                              className={`text-[10px] shrink-0 ${
                                s.type === "predictive" ? "text-cyan-400 border-cyan-500/30"
                                : s.type === "comparative" ? "text-orange-400 border-orange-500/30"
                                : s.type === "segmentation" ? "text-purple-400 border-purple-500/30"
                                : "text-blue-400 border-blue-500/30"
                              }`}
                            >
                              {s.type}
                            </Badge>
                          </div>
                          <p className="text-slate-500 text-xs mt-2">{s.description}</p>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                </div>
              )}

              {/* ML Suggestions */}
              {analysis.ml_suggestions && analysis.ml_suggestions.length > 0 && (
                <div className="space-y-3">
                  <h3 className="text-lg font-semibold text-white">Suggestions Machine Learning</h3>
                  <div className="grid gap-3 md:grid-cols-2">
                    {analysis.ml_suggestions.map((ml, i) => (
                      <Card key={i} className="bg-slate-900 border-slate-800">
                        <CardContent className="py-4">
                          <div className="flex items-center gap-2 mb-2">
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
                          <p className="text-slate-300 text-sm">{ml.description}</p>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                </div>
              )}

              {/* Go to Dashboard button */}
              <div className="flex justify-center pt-4">
                <Button className="bg-blue-600 hover:bg-blue-700 px-8 py-3 text-base" onClick={onGoToDashboard}>
                  Generer le Dashboard
                </Button>
              </div>
            </>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
