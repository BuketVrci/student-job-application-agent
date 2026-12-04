"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ApiError, listApplications, matchAllJobs, type Application } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { stripHtml } from "@/lib/html";

export default function MatchesPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [applications, setApplications] = useState<Application[] | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [matchingAll, setMatchingAll] = useState(false);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  async function loadApplications() {
    try {
      setApplications(await listApplications());
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not load matches");
    }
  }

  useEffect(() => {
    if (!user) return;
    loadApplications();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  async function handleMatchAll() {
    setMatchingAll(true);
    setStatus(null);
    try {
      const result = await matchAllJobs();
      setStatus(`Matched ${result.matched} new job${result.matched === 1 ? "" : "s"}.`);
      await loadApplications();
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not match jobs");
    } finally {
      setMatchingAll(false);
    }
  }

  if (authLoading || !user) {
    return <main className="p-8 text-center">Loading...</main>;
  }

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-6 p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Your matches</h1>
        <div className="flex items-center gap-4 text-sm">
          <Link href="/jobs" className="underline">
            Browse jobs
          </Link>
          <Link href="/tracker" className="underline">
            Tracker
          </Link>
          <Link href="/profile" className="underline">
            Back to profile
          </Link>
        </div>
      </div>

      <button
        onClick={handleMatchAll}
        disabled={matchingAll}
        className="self-start rounded bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-50"
      >
        {matchingAll ? "Matching..." : "Find matches for new jobs"}
      </button>

      {status && <p className="text-sm text-slate-600">{status}</p>}

      <div className="flex flex-col gap-4">
        {applications === null && <p className="text-sm text-slate-600">Loading matches...</p>}
        {applications?.length === 0 && (
          <p className="text-sm text-slate-600">
            No matches yet. Browse jobs and click &quot;Match against my profile&quot;, or use
            &quot;Find matches for new jobs&quot; above.
          </p>
        )}
        {applications?.map((application) => (
          <article key={application.id} className="rounded border border-slate-200 p-4">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 className="font-medium">{application.job.title}</h2>
                <p className="text-sm text-slate-600">
                  {application.job.company}
                  {application.job.location ? ` — ${application.job.location}` : ""}
                  {application.job.remote ? " · Remote" : ""}
                </p>
              </div>
              {application.match_score !== null && (
                <span className="whitespace-nowrap rounded bg-slate-900 px-2 py-1 text-xs font-medium text-white">
                  {application.match_score}% match
                </span>
              )}
            </div>
            {application.match_reasoning && (
              <p className="mt-2 text-sm text-slate-700">{application.match_reasoning}</p>
            )}
            <p className="mt-2 line-clamp-2 text-sm text-slate-500">
              {stripHtml(application.job.description).slice(0, 200)}
            </p>
            <div className="mt-2 flex items-center gap-4">
              <a
                href={application.job.url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-sm underline"
              >
                View original posting
              </a>
              <Link href={`/applications/${application.id}`} className="text-sm underline">
                Tailor documents
              </Link>
            </div>
          </article>
        ))}
      </div>
    </main>
  );
}
