export interface MetricValue {
  label: string;
  value: number;
}

export interface MetricSummary {
  dataset_name: string;
  column_name: string;
  total: number;
  average: number;
  minimum: number;
  maximum: number;
  top_values: MetricValue[];
}

export interface DatasetSummary {
  dataset: {
    name: string;
    display_name: string;
    source: string;
    sheet_name?: string | null;
  };
  row_count: number;
  column_count: number;
  numeric_column_count: number;
  top_metrics: MetricSummary[];
}

export interface InsightSummary {
  title: string;
  description: string;
  priority: number;
  tags: string[];
  metrics: MetricSummary[];
}

export interface AnalysisReportPayload {
  title: string;
  data_summaries: DatasetSummary[];
  insights: InsightSummary[];
  recommendations: string[];
  risks: string[];
  opportunities: string[];
  appendix_notes: string[];
}

export interface AnalysisResponsePayload {
  generatedAt: string;
  deckPath: string;
  report: AnalysisReportPayload;
  title: string;
}

export interface UploadResponsePayload {
  uploaded: { originalName: string; storedName: string }[];
  rejected?: { originalName: string; reason: string }[];
  error?: string;
}
export interface ChatResponsePayload {
  answer: string;
  highlights: string[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  highlights?: string[];
}
