"use client";

import { useState, useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { Card, CardContent } from "@/components/ui/card";
import { datasetsApi } from "@/lib/api";
import { toast } from "sonner";

interface FileUploadProps {
  workspaceId: string;
  onUploadComplete: () => void;
}

export default function FileUpload({ workspaceId, onUploadComplete }: FileUploadProps) {
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState("");

  const onDrop = useCallback(
    async (acceptedFiles: File[]) => {
      if (acceptedFiles.length === 0) return;
      const file = acceptedFiles[0];
      setUploading(true);
      setProgress(`Upload de ${file.name}...`);

      try {
        const res = await datasetsApi.upload(workspaceId, file);
        setProgress(
          `${file.name} uploade ! ${res.data.row_count} lignes, qualite: ${res.data.quality_score?.overall}%`
        );
        toast.success(`${file.name} uploade avec succes`, {
          description: `${res.data.row_count} lignes, ${res.data.column_count} colonnes`,
        });
        onUploadComplete();
      } catch {
        setProgress("Erreur lors de l'upload.");
        toast.error("Echec de l'upload", { description: "Verifiez le format du fichier et reessayez." });
      } finally {
        setUploading(false);
        setTimeout(() => setProgress(""), 5000);
      }
    },
    [workspaceId, onUploadComplete]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "text/csv": [".csv"],
      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"],
      "application/vnd.ms-excel": [".xls"],
      "application/json": [".json"],
      "application/octet-stream": [".parquet"],
    },
    maxFiles: 1,
    disabled: uploading,
  });

  return (
    <Card className="bg-slate-900 border-slate-800">
      <CardContent className="pt-6">
        <div
          {...getRootProps()}
          className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition ${
            isDragActive
              ? "border-blue-500 bg-blue-500/5"
              : "border-slate-700 hover:border-slate-600"
          } ${uploading ? "opacity-50 pointer-events-none" : ""}`}
        >
          <input {...getInputProps()} />
          {uploading ? (
            <div className="text-blue-400">{progress}</div>
          ) : isDragActive ? (
            <p className="text-blue-400">Deposez le fichier ici...</p>
          ) : (
            <div>
              <p className="text-slate-300 mb-1">
                Glissez-deposez un fichier ou cliquez pour selectionner
              </p>
              <p className="text-sm text-slate-500">
                CSV, Excel (.xlsx), JSON, Parquet — Max 100MB
              </p>
            </div>
          )}
        </div>
        {progress && !uploading && (
          <div className="mt-3 text-sm text-green-400">{progress}</div>
        )}
      </CardContent>
    </Card>
  );
}
