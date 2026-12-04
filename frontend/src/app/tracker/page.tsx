"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  ApiError,
  listApplications,
  updateApplication,
  type Application,
  type ApplicationStatus,
} from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const STATUS_COLUMNS: { value: ApplicationStatus; label: string }[] = [
  { value: "found", label: "Found" },
  { value: "draft_ready", label: "Draft Ready" },
  { value: "approved", label: "Approved" },
  { value: "applied", label: "Applied" },
  { value: "interview", label: "Interview" },
  { value: "rejected", label: "Rejected" },
];

export default function TrackerPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [applications, setApplications] = useState<Application[] | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [notesDraft, setNotesDraft] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  async function loadApplications() {
    try {
      const data = await listApplications();
      setApplications(data);
      setNotesDraft(Object.fromEntries(data.map((a) => [a.id, a.notes ?? ""])));
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not load your tracker");
    }
  }

  useEffect(() => {
    if (!user) return;
    loadApplications();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  async function handleStatusChange(applicationId: string, newStatus: ApplicationStatus) {
    try {
      await updateApplication(applicationId, { status: newStatus });
      await loadApplications();
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not update status");
    }
  }

  async function handleSaveNotes(applicationId: string) {
    try {
      await updateApplication(applicationId, { notes: notesDraft[applicationId] ?? "" });
      setStatus("Note saved.");
      await loadApplications();
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not save note");
    }
  }

  function handleApplyAndMark(application: Application) {
    window.open(application.job.url, "_blank", "noopener,noreferrer");
    handleStatusChange(application.id, "applied");
  }

  if (authLoading || !user) {
    return <main className="p-8 text-center">Loading...</main>;
  }

  return (
    <main className="flex flex-col gap-6 p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Tracker</h1>
        <div className="flex items-center gap-4 text-sm">
          <Link href="/matches" className="underline">
            Matches
          </Link>
          <Link href="/jobs" className="underline">
            Browse jobs
          </Link>
          <Link href="/profile" className="underline">
            Back to profile
          </Link>
        </div>
      </div>

      {status && <p className="text-sm text-slate-600">{status}</p>}

      {applications === null ? (
        <p className="text-sm text-slate-600">Loading tracker...</p>
      ) : applications.length === 0 ? (
        <p className="text-sm text-slate-600">
          No applications yet. Match some jobs first, then come back here to track them.
        </p>
      ) : (
        <div className="flex gap-4 overflow-x-auto pb-4">
          {STATUS_COLUMNS.map((column) => {
            const columnApplications = applications.filter((a) => a.status === column.value);
            return (
              <div key={column.value} className="flex w-72 shrink-0 flex-col gap-3">
                <h2 className="text-sm font-semibold text-slate-700">
                  {column.label} ({columnApplications.length})
                </h2>
                <div className="flex flex-col gap-3">
                  {columnApplications.map((application) => (
                    <article
                      key={application.id}
                      className="flex flex-col gap-2 rounded border border-slate-200 bg-white p-3"
                    >
                      <h3 className="text-sm font-medium">{application.job.title}</h3>
                      <p className="text-xs text-slate-600">
                        {application.job.company}
                        {application.job.location ? ` — ${application.job.location}` : ""}
                      </p>
                      {application.match_score !== null && (
                        <p className="text-xs text-slate-500">
                          {application.match_score}% match
                        </p>
                      )}

                      <select
                        value={application.status}
                        onChange={(e) =>
                          handleStatusChange(application.id, e.target.value as ApplicationStatus)
                        }
                        className="rounded border border-slate-300 px-2 py-1 text-xs"
                      >
                        {STATUS_COLUMNS.map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
                      </select>

                      <textarea
                        value={notesDraft[application.id] ?? ""}
                        onChange={(e) =>
                          setNotesDraft((prev) => ({ ...prev, [application.id]: e.target.value }))
                        }
                        placeholder="Notes..."
                        rows={2}
                        className="rounded border border-slate-300 px-2 py-1 text-xs"
                      />
                      <button
                        onClick={() => handleSaveNotes(application.id)}
                        className="self-start rounded bg-slate-200 px-2 py-1 text-xs"
                      >
                        Save note
                      </button>

                      <div className="flex flex-wrap items-center gap-3 text-xs">
                        <Link href={`/applications/${application.id}`} className="underline">
                          Tailor documents
                        </Link>
                        <a
                          href={application.job.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="underline"
                        >
                          View posting
                        </a>
                      </div>
                      {!["applied", "interview", "rejected"].includes(application.status) && (
                        <button
                          onClick={() => handleApplyAndMark(application)}
                          className="self-start rounded bg-slate-900 px-2 py-1 text-xs text-white"
                        >
                          Apply &amp; mark as Applied
                        </button>
                      )}
                    </article>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </main>
  );
}
