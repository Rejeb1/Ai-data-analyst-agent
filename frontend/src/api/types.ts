export interface TableSchema {
  name: string;
  columns: string[];
}

export interface DataSourceResponse {
  engine_kind: "duckdb" | "sqlalchemy";
  tables: TableSchema[];
}

export interface ConnectRequest {
  dialect: "sqlite" | "postgres";
  path_or_url?: string;
  host?: string;
  port?: number;
  database?: string;
  username?: string;
  password?: string;
}

export interface ToolStep {
  tool: string;
  input: Record<string, unknown>;
  output_preview: string;
  error: boolean;
}

export interface TablePreview {
  columns: string[];
  rows: Record<string, unknown>[];
  truncated: boolean;
}

// Plotly figure JSON (data + layout); left loose since it's passed straight through to react-plotly.js.
export type ChartSpec = Record<string, unknown>;

export interface ChatResponse {
  answer: string;
  steps: ToolStep[];
  sql_used: string[];
  table: TablePreview | null;
  chart: ChartSpec | null;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  response?: ChatResponse;
}
