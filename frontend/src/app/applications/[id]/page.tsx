"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  ApiError,
  downloadDocument,
  generateCoverLetter,
  generateEmailDraft,
  generateTailoredCv,
  getApplication,
  saveDocument,
  type Application,
  type DocumentLanguage,
  type GeneratableDocumentType,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { stripHtml } from "@/lib/html";

interface DraftState {
  content: string;
  language: DocumentLanguage;
}

export default function ApplicationDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [application, setApplication] = useState<Application | null>(null);
  const [cvDraft, setCvDraft] = useState<DraftState | null>(null);
  const [coverLetterDraft, setCoverLetterDraft] = useState<DraftState | null>(null);
  const [emailDraft, setEmailDraft] = useState<DraftState | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  async function loadApplication() {
    try {
      setApplication(await getApplication(params.id));
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not load this application");
    }
  }

  useEffect(() => {
    if (!user) return;
    loadApplication();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, params.id]);

  async function handleGenerate(type: GeneratableDocumentType) {
    setBusy(type);
    setStatus(null);
    try {
      const generated =
        type === "tailored_cv"
          ? await generateTailoredCv(params.id)
          : await generateCoverLetter(params.id);
      const draft: DraftState = { content: generated.content, language: generated.language };
      if (type === "tailored_cv") setCvDraft(draft);
      else setCoverLetterDraft(draft);
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : `Could not generate ${type}`);
    } finally {
      setBusy(null);
    }
  }

  async function handleSave(type: GeneratableDocumentType) {
    const draft = type === "tailored_cv" ? cvDraft : coverLetterDraft;
    if (!draft) return;
    setBusy(`save-${type}`);
    setStatus(null);
    try {
      await saveDocument({
        application_id: params.id,
        type,
        content: draft.content,
        language: draft.language,
      });
      setStatus(`${type === "tailored_cv" ? "Tailored CV" : "Cover letter"} saved.`);
      await loadApplication();
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : `Could not save ${type}`);
    } finally {
      setBusy(null);
    }
  }

  async function handleDownload(documentId: string, format: "pdf" | "docx") {
    try {
      await downloadDocument(documentId, format);
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not download this document");
    }
  }

  async function handleGenerateEmail() {
    setBusy("email_draft");
    setStatus(null);
    try {
      const generated = await generateEmailDraft(params.id);
      setEmailDraft({ content: generated.content, language: generated.language });
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not generate email draft");
    } finally {
      setBusy(null);
    }
  }

  async function handleCopyEmail() {
    if (!emailDraft) return;
    try {
      await navigator.clipboard.writeText(emailDraft.content);
      setStatus("Email draft copied to clipboard.");
    } catch {
      setStatus("Could not copy to clipboard — select and copy the text manually.");
    }
  }

  if (authLoading || !user || !application) {
    return <main className="p-8 text-center">Loading...</main>;
  }

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-6 p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">{application.job.title}</h1>
        <div className="flex items-center gap-4 text-sm">
          <Link href="/tracker" className="underline">
            Tracker
          </Link>
          <Link href="/matches" className="underline">
            Back to matches
          </Link>
        </div>
      </div>
      <p className="text-sm text-slate-600">
        {application.job.company}
        {application.job.location ? ` — ${application.job.location}` : ""}
        {application.match_score !== null ? ` · ${application.match_score}% match` : ""}
      </p>
      <p className="text-sm text-slate-500">{stripHtml(application.job.description).slice(0, 300)}</p>

      {status && <p className="text-sm text-slate-600">{status}</p>}

      <DocumentSection
        label="Tailored CV"
        type="tailored_cv"
        draft={cvDraft}
        savedDocumentId={application.cv_document_id}
        busy={busy}
        onGenerate={() => handleGenerate("tailored_cv")}
        onChangeDraft={(content) => setCvDraft((prev) => (prev ? { ...prev, content } : prev))}
        onSave={() => handleSave("tailored_cv")}
        onDownload={(format) => handleDownload(application.cv_document_id as string, format)}
      />

      <DocumentSection
        label="Cover Letter"
        type="cover_letter"
        draft={coverLetterDraft}
        savedDocumentId={application.cover_letter_document_id}
        busy={busy}
        onGenerate={() => handleGenerate("cover_letter")}
        onChangeDraft={(content) =>
          setCoverLetterDraft((prev) => (prev ? { ...prev, content } : prev))
        }
        onSave={() => handleSave("cover_letter")}
        onDownload={(format) =>
          handleDownload(application.cover_letter_document_id as string, format)
        }
      />

      <EmailDraftSection
        draft={emailDraft}
        busy={busy === "email_draft"}
        onGenerate={handleGenerateEmail}
        onChangeDraft={(content) => setEmailDraft((prev) => (prev ? { ...prev, content } : prev))}
        onCopy={handleCopyEmail}
      />
    </main>
  );
}

function EmailDraftSection({
  draft,
  busy,
  onGenerate,
  onChangeDraft,
  onCopy,
}: {
  draft: DraftState | null;
  busy: boolean;
  onGenerate: () => void;
  onChangeDraft: (content: string) => void;
  onCopy: () => void;
}) {
  return (
    <section className="flex flex-col gap-3 rounded border border-slate-200 p-4">
      <h2 className="text-lg font-medium">Application Email Draft</h2>
      <p className="text-xs text-slate-500">
        A short email to accompany your CV and cover letter — generated for copy-paste into your
        own email client, not saved or downloaded as a file.
      </p>

      <button
        onClick={onGenerate}
        disabled={busy}
        className="self-start rounded bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-50"
      >
        {busy ? "Generating..." : "Generate email draft"}
      </button>

      {draft && (
        <>
          <textarea
            value={draft.content}
            onChange={(e) => onChangeDraft(e.target.value)}
            rows={10}
            className="rounded border border-slate-300 p-3 font-mono text-sm"
          />
          <button
            onClick={onCopy}
            className="self-start rounded bg-slate-200 px-3 py-2 text-sm"
          >
            Copy to clipboard
          </button>
        </>
      )}
    </section>
  );
}

function DocumentSection({
  label,
  type,
  draft,
  savedDocumentId,
  busy,
  onGenerate,
  onChangeDraft,
  onSave,
  onDownload,
}: {
  label: string;
  type: GeneratableDocumentType;
  draft: DraftState | null;
  savedDocumentId: string | null;
  busy: string | null;
  onGenerate: () => void;
  onChangeDraft: (content: string) => void;
  onSave: () => void;
  onDownload: (format: "pdf" | "docx") => void;
}) {
  return (
    <section className="flex flex-col gap-3 rounded border border-slate-200 p-4">
      <h2 className="text-lg font-medium">{label}</h2>

      <div className="flex flex-wrap items-center gap-3">
        <button
          onClick={onGenerate}
          disabled={busy === type}
          className="rounded bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-50"
        >
          {busy === type ? "Generating..." : `Generate ${label.toLowerCase()}`}
        </button>
        {savedDocumentId && (
          <>
            <button
              onClick={() => onDownload("pdf")}
              className="rounded bg-slate-200 px-3 py-2 text-sm"
            >
              Download PDF
            </button>
            <button
              onClick={() => onDownload("docx")}
              className="rounded bg-slate-200 px-3 py-2 text-sm"
            >
              Download DOCX
            </button>
          </>
        )}
      </div>

      {draft && (
        <>
          <textarea
            value={draft.content}
            onChange={(e) => onChangeDraft(e.target.value)}
            rows={12}
            className="rounded border border-slate-300 p-3 font-mono text-sm"
          />
          <button
            onClick={onSave}
            disabled={busy === `save-${type}`}
            className="self-start rounded bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-50"
          >
            {busy === `save-${type}` ? "Saving..." : "Save"}
          </button>
        </>
      )}
    </section>
  );
}
