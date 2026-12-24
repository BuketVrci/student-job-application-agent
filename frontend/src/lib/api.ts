const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
// Server Components run fetches inside the frontend container, where "localhost" is
// the container itself, not the backend — use the docker-compose service hostname instead.
const INTERNAL_API_BASE_URL = process.env.API_BASE_URL_INTERNAL ?? API_BASE_URL;
const TOKEN_STORAGE_KEY = "job_agent_token";

export async function getBackendHealth(): Promise<{ status: string } | null> {
  try {
    const response = await fetch(`${INTERNAL_API_BASE_URL}/health`, { cache: "no-store" });
    if (!response.ok) return null;
    return response.json();
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setToken(token: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearToken(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_STORAGE_KEY);
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(options.body instanceof FormData) && options.body) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { ...options, headers });
  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    throw new ApiError(response.status, detail?.detail ?? response.statusText);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

export interface UserRead {
  id: string;
  email: string;
  full_name: string;
  created_at: string;
}

export interface StudentProfile {
  id: string;
  field_of_study: string | null;
  target_role_type: "werkstudent" | "praktikum" | "either";
  preferred_cities: string[];
  remote_ok: boolean;
  language_preference: "de" | "en" | "both";
  skills: string[];
  base_cv_document_id: string | null;
  updated_at: string;
}

export async function registerUser(input: {
  email: string;
  password: string;
  full_name: string;
}): Promise<UserRead> {
  return request<UserRead>("/auth/register", { method: "POST", body: JSON.stringify(input) });
}

export async function login(input: { email: string; password: string }): Promise<string> {
  const data = await request<{ access_token: string }>("/auth/login", {
    method: "POST",
    body: JSON.stringify(input),
  });
  setToken(data.access_token);
  return data.access_token;
}

export async function getMe(): Promise<UserRead> {
  return request<UserRead>("/auth/me");
}

export async function getProfile(): Promise<StudentProfile> {
  return request<StudentProfile>("/profile/me");
}

export async function updateProfile(
  input: Partial<Omit<StudentProfile, "id" | "updated_at" | "base_cv_document_id">>
): Promise<StudentProfile> {
  return request<StudentProfile>("/profile/me", { method: "PUT", body: JSON.stringify(input) });
}

export async function uploadCv(file: File): Promise<StudentProfile> {
  const formData = new FormData();
  formData.append("file", file);
  return request<StudentProfile>("/profile/me/cv", { method: "POST", body: formData });
}

export interface Job {
  id: string;
  source: "arbeitnow" | "adzuna" | "thejobsapi";
  title: string;
  company: string;
  location: string | null;
  remote: boolean;
  description: string;
  url: string;
  posted_at: string | null;
  fetched_at: string;
}

export interface JobFetchResult {
  new: number;
  updated: number;
  total: number;
}

export async function listJobs(filters?: { remote?: boolean; search?: string }): Promise<Job[]> {
  const params = new URLSearchParams();
  if (filters?.remote !== undefined) params.set("remote", String(filters.remote));
  if (filters?.search) params.set("search", filters.search);
  const query = params.toString();
  return request<Job[]>(`/jobs${query ? `?${query}` : ""}`);
}

export async function fetchJobs(): Promise<JobFetchResult> {
  return request<JobFetchResult>("/jobs/fetch", { method: "POST" });
}

export type ApplicationStatus =
  | "found"
  | "draft_ready"
  | "approved"
  | "applied"
  | "interview"
  | "rejected";

export interface Application {
  id: string;
  status: ApplicationStatus;
  match_score: number | null;
  match_reasoning: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
  job: Job;
  cv_document_id: string | null;
  cover_letter_document_id: string | null;
}

export interface MatchAllResult {
  matched: number;
}

export async function matchJob(jobId: string): Promise<Application> {
  return request<Application>("/applications/match", {
    method: "POST",
    body: JSON.stringify({ job_id: jobId }),
  });
}

export async function matchAllJobs(): Promise<MatchAllResult> {
  return request<MatchAllResult>("/applications/match-all", { method: "POST" });
}

export async function listApplications(): Promise<Application[]> {
  return request<Application[]>("/applications");
}

export async function getApplication(applicationId: string): Promise<Application> {
  return request<Application>(`/applications/${applicationId}`);
}

export async function updateApplication(
  applicationId: string,
  input: { status?: ApplicationStatus; notes?: string }
): Promise<Application> {
  return request<Application>(`/applications/${applicationId}`, {
    method: "PATCH",
    body: JSON.stringify(input),
  });
}

export type DocumentLanguage = "en" | "de";
export type GeneratableDocumentType = "tailored_cv" | "cover_letter";

export interface GeneratedContent {
  content: string;
  language: DocumentLanguage;
}

export interface SavedDocument {
  id: string;
  type: "base_cv" | "tailored_cv" | "cover_letter";
  language: DocumentLanguage;
  original_filename: string;
  content_text: string | null;
  created_at: string;
}

export async function generateTailoredCv(applicationId: string): Promise<GeneratedContent> {
  return request<GeneratedContent>("/documents/generate/cv", {
    method: "POST",
    body: JSON.stringify({ application_id: applicationId }),
  });
}

export async function generateCoverLetter(applicationId: string): Promise<GeneratedContent> {
  return request<GeneratedContent>("/documents/generate/cover-letter", {
    method: "POST",
    body: JSON.stringify({ application_id: applicationId }),
  });
}

export async function generateEmailDraft(applicationId: string): Promise<GeneratedContent> {
  return request<GeneratedContent>("/documents/generate/email", {
    method: "POST",
    body: JSON.stringify({ application_id: applicationId }),
  });
}

export async function saveDocument(input: {
  application_id: string;
  type: GeneratableDocumentType;
  content: string;
  language: DocumentLanguage;
}): Promise<SavedDocument> {
  return request<SavedDocument>("/documents/save", { method: "POST", body: JSON.stringify(input) });
}

export async function downloadDocument(
  documentId: string,
  format: "pdf" | "docx"
): Promise<void> {
  const token = getToken();
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(
    `${API_BASE_URL}/documents/${documentId}/download?format=${format}`,
    { headers }
  );
  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    throw new ApiError(response.status, detail?.detail ?? response.statusText);
  }

  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = disposition.match(/filename="?([^"]+)"?/);
  const filename = match?.[1] ?? `document.${format}`;

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = window.document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
