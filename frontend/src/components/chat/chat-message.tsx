"use client";

import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import ChartRenderer from "@/components/charts/chart-renderer";

interface Message {
  role: "user" | "assistant";
  content: string;
  sql_query?: string;
  python_code?: string;
  visualizations?: unknown[];
  suggestions?: string[];
}

interface ChatMessageProps {
  message: Message;
  onSuggestionClick: (suggestion: string) => void;
}

export default function ChatMessage({ message, onSuggestionClick }: ChatMessageProps) {
  const isUser = message.role === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div className={`max-w-[80%] ${isUser ? "order-2" : ""}`}>
        <div
          className={`rounded-xl px-4 py-3 ${
            isUser
              ? "bg-blue-600 text-white"
              : "bg-slate-900 border border-slate-800 text-slate-200"
          }`}
        >
          {/* Main content */}
          <div className="text-sm whitespace-pre-wrap">{message.content}</div>

          {/* SQL Query */}
          {message.sql_query && (
            <div className="mt-3">
              <Badge variant="outline" className="text-xs mb-1">SQL</Badge>
              <pre className="mt-1 p-2 rounded bg-slate-950 text-xs text-green-400 overflow-x-auto">
                {message.sql_query}
              </pre>
            </div>
          )}

          {/* Python Code */}
          {message.python_code && (
            <div className="mt-3">
              <Badge variant="outline" className="text-xs mb-1">Python</Badge>
              <pre className="mt-1 p-2 rounded bg-slate-950 text-xs text-yellow-400 overflow-x-auto">
                {message.python_code}
              </pre>
            </div>
          )}
        </div>

        {/* Visualizations */}
        {message.visualizations && message.visualizations.length > 0 && (
          <div className="mt-3 space-y-3">
            {(message.visualizations as Array<{ type: string; title: string; data: Record<string, unknown> }>).map((chart, i) => (
              <Card key={i} className="bg-slate-900 border-slate-800">
                <CardContent className="p-4">
                  <ChartRenderer chart={chart} />
                </CardContent>
              </Card>
            ))}
          </div>
        )}

        {/* Suggestions */}
        {message.suggestions && message.suggestions.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {message.suggestions.map((s, i) => (
              <button
                key={i}
                onClick={() => onSuggestionClick(typeof s === "string" ? s : (s as { action?: string }).action || "")}
                className="text-xs px-3 py-1.5 rounded-full bg-slate-800 text-blue-400 hover:bg-slate-700 transition border border-slate-700"
              >
                {typeof s === "string" ? s : (s as { action?: string }).action || JSON.stringify(s)}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
