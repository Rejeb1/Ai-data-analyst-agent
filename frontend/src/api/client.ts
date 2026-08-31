import axios from "axios";
import type { ChatResponse, ConnectRequest, DataSourceResponse } from "./types";

const BASE_URL = "http://127.0.0.1:8000";

const client = axios.create({ baseURL: BASE_URL });

export async function createSession(): Promise<string> {
  const { data } = await client.post<{ session_id: string }>("/sessions");
  return data.session_id;
}

export async function uploadCsv(sessionId: string, file: File): Promise<DataSourceResponse> {
  const form = new FormData();
  form.append("file", file);
  const { data } = await client.post<DataSourceResponse>(`/sessions/${sessionId}/upload`, form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function connectDatabase(sessionId: string, req: ConnectRequest): Promise<DataSourceResponse> {
  const { data } = await client.post<DataSourceResponse>(`/sessions/${sessionId}/connect`, req);
  return data;
}

export async function sendChatMessage(sessionId: string, message: string): Promise<ChatResponse> {
  const { data } = await client.post<ChatResponse>(`/sessions/${sessionId}/chat`, { message });
  return data;
}

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === "string") return detail;
    return err.message;
  }
  return err instanceof Error ? err.message : String(err);
}
