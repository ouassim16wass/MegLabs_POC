"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { datasetsApi } from "@/lib/api";

interface DatasetInfo {
  id: string;
  name: string;
  row_count: number;
  column_count: number;
  column_types: Record<string, string>;
  profiling_summary: Record<string, Record<string, unknown>>;
  quality_score: {
    overall: number;
    completeness: number;
    uniqueness: number;
    validity: number;
    consistency: number;
  };
  natural_summary: string | null;
}

export default function DatasetDetail({ datasetId }: { datasetId: string }) {
  const [dataset, setDataset] = useState<DatasetInfo | null>(null);
  const [preview, setPreview] = useState<{ columns: string[]; data: Record<string, unknown>[] } | null>(null);

  useEffect(() => {
    const load = async () => {
      try {
        const [dsRes, pvRes] = await Promise.all([
          datasetsApi.get(datasetId),
          datasetsApi.preview(datasetId, 10),
        ]);
        setDataset(dsRes.data);
        setPreview(pvRes.data);
      } catch {
        // Error
      }
    };
    load();
  }, [datasetId]);

  if (!dataset) return <div className="text-slate-400">Chargement...</div>;

  const qs = dataset.quality_score;
  const scoreColor = (v: number) =>
    v >= 80 ? "text-green-400" : v >= 60 ? "text-yellow-400" : "text-red-400";

  return (
    <div className="space-y-4">
      {/* Quality Score */}
      <Card className="bg-slate-900 border-slate-800">
        <CardHeader>
          <CardTitle className="text-white text-lg">Score de Qualite des Donnees</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center gap-8">
            <div className="text-center">
              <div className={`text-4xl font-bold ${scoreColor(qs.overall)}`}>{qs.overall}%</div>
              <div className="text-xs text-slate-400 mt-1">Global</div>
            </div>
            <div className="flex-1 grid grid-cols-4 gap-4">
              {[
                { label: "Completude", value: qs.completeness },
                { label: "Unicite", value: qs.uniqueness },
                { label: "Validite", value: qs.validity },
                { label: "Coherence", value: qs.consistency },
              ].map((m) => (
                <div key={m.label} className="text-center">
                  <div className={`text-xl font-semibold ${scoreColor(m.value)}`}>{m.value}%</div>
                  <div className="text-xs text-slate-500">{m.label}</div>
                </div>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Column Types */}
      <Card className="bg-slate-900 border-slate-800">
        <CardHeader>
          <CardTitle className="text-white text-lg">
            Colonnes ({dataset.column_count})
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
            {Object.entries(dataset.column_types).map(([col, type]) => (
              <div key={col} className="flex items-center justify-between p-2 rounded bg-slate-800">
                <span className="text-sm text-slate-300 truncate">{col}</span>
                <Badge variant="outline" className="ml-2 text-xs shrink-0">
                  {type}
                </Badge>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Data Preview */}
      {preview && (
        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-white text-lg">Apercu des donnees</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-700">
                  {preview.columns.map((col) => (
                    <th key={col} className="px-3 py-2 text-left text-slate-400 font-medium">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.data.map((row, i) => (
                  <tr key={i} className="border-b border-slate-800">
                    {preview.columns.map((col) => (
                      <td key={col} className="px-3 py-2 text-slate-300 truncate max-w-[200px]">
                        {String(row[col] ?? "")}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* Natural Summary */}
      {dataset.natural_summary && (
        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-white text-lg">Resume IA</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-slate-300 text-sm leading-relaxed">{dataset.natural_summary}</p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
