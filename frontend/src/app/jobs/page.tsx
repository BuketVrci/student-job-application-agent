"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ApiError, fetchJobs, listJobs, type Job } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

function stripHtml(html: string): string {
  // DOMParser decodes entities (e.g. &nbsp;) correctly, unlike a tag-stripping regex.
  // The parsed document is never attached to the page and we only read .textContent,
  // never .innerHTML, so nothing in it is ever rendered or executed.
  const text = new DOMParser().parseFromString(html, "text/html").body.textContent ?? "";
  return text.replace(/\s+/g, " ").trim();
}

export default function JobsPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [search, setSearch] = useState("");
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [fetching, setFetching] = useState(false);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  async function loadJobs() {
    try {
      setJobs(await listJobs({ remote: remoteOnly || undefined, search: search || undefined }));
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not load jobs");
    }
  }

  useEffect(() => {
    if (!user) return;
    loadJobs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  async function handleFetchNewJobs() {
    setFetching(true);
    setStatus(null);
    try {
      const result = await fetchJobs();
      setStatus(`Fetched ${result.total} jobs (${result.new} new, ${result.updated} updated).`);
      await loadJobs();
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not fetch jobs");
    } finally {
      setFetching(false);
    }
  }

  if (authLoading || !user) {
    return <main className="p-8 text-center">Loading...</main>;
  }

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-6 p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Jobs</h1>
        <Link href="/profile" className="text-sm underline">
          Back to profile
        </Link>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <input
          placeholder="Search title or company"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && loadJobs()}
          className="rounded border border-slate-300 px-3 py-2"
        />
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={remoteOnly}
            onChange={(e) => setRemoteOnly(e.target.checked)}
          />
          Remote only
        </label>
        <button onClick={loadJobs} className="rounded bg-slate-200 px-3 py-2 text-sm">
          Filter
        </button>
        <button
          onClick={handleFetchNewJobs}
          disabled={fetching}
          className="ml-auto rounded bg-slate-900 px-4 py-2 text-sm text-white disabled:opacity-50"
        >
          {fetching ? "Fetching..." : "Fetch new jobs"}
        </button>
      </div>

      {status && <p className="text-sm text-slate-600">{status}</p>}

      <div className="flex flex-col gap-4">
        {jobs === null && <p className="text-sm text-slate-600">Loading jobs...</p>}
        {jobs?.length === 0 && (
          <p className="text-sm text-slate-600">
            No jobs yet. Click &quot;Fetch new jobs&quot; to pull the latest listings.
          </p>
        )}
        {jobs?.map((job) => (
          <article key={job.id} className="rounded border border-slate-200 p-4">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 className="font-medium">{job.title}</h2>
                <p className="text-sm text-slate-600">
                  {job.company}
                  {job.location ? ` — ${job.location}` : ""}
                  {job.remote ? " · Remote" : ""}
                </p>
              </div>
              <span className="whitespace-nowrap rounded bg-slate-100 px-2 py-1 text-xs text-slate-600">
                {job.source}
              </span>
            </div>
            <p className="mt-2 line-clamp-3 text-sm text-slate-700">
              {stripHtml(job.description).slice(0, 280)}
            </p>
            <a
              href={job.url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-2 inline-block text-sm underline"
            >
              View original posting
            </a>
          </article>
        ))}
      </div>
    </main>
  );
}
