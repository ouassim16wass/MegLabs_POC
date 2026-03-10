export function formatNumber(n: number): string {
  if (Math.abs(n) >= 1_000_000) return (n / 1_000_000).toFixed(1) + "M";
  if (Math.abs(n) >= 1_000) return (n / 1_000).toFixed(1) + "K";
  return n % 1 === 0 ? n.toString() : n.toFixed(2);
}

export function qualityColor(score: number): string {
  if (score >= 80) return "text-green-400";
  if (score >= 60) return "text-yellow-400";
  return "text-red-400";
}

export function taskColor(task: string): string {
  switch (task) {
    case "classification": return "bg-blue-600";
    case "regression": return "bg-indigo-600";
    case "decision_tree": return "bg-emerald-600";
    default: return "bg-slate-600";
  }
}

export function taskLabel(task: string): string {
  switch (task) {
    case "classification": return "Classification";
    case "regression": return "Regression";
    case "decision_tree": return "Arbre de decision";
    default: return task;
  }
}

export function taskIcon(task: string): string {
  switch (task) {
    case "classification": return "\u{1F3AF}";
    case "regression": return "\u{1F4C8}";
    case "decision_tree": return "\u{1F333}";
    default: return "\u{1F916}";
  }
}

export function priorityColor(priority: string): string {
  switch (priority) {
    case "immediat": return "bg-red-500/20 text-red-400 border-red-500/30";
    case "court_terme": return "bg-orange-500/20 text-orange-400 border-orange-500/30";
    case "long_terme": return "bg-blue-500/20 text-blue-400 border-blue-500/30";
    default: return "bg-slate-500/20 text-slate-400 border-slate-500/30";
  }
}

export function complexityColor(c: string): string {
  switch (c) {
    case "simple": return "text-green-400 border-green-500/30";
    case "intermediaire": return "text-yellow-400 border-yellow-500/30";
    case "avance": return "text-red-400 border-red-500/30";
    default: return "text-slate-400 border-slate-500/30";
  }
}
