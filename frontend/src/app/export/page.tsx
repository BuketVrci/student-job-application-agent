"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ApiError, getMe, getProfile, type StudentProfile, type UserRead } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

function buildInfoSheetText(me: UserRead, profile: StudentProfile): string {
  return [
    `Name: ${me.full_name}`,
    `Email: ${me.email}`,
    `Field of study: ${profile.field_of_study ?? "-"}`,
    `Target role: ${profile.target_role_type}`,
    `Preferred cities: ${profile.preferred_cities.join(", ") || "-"}`,
    `Open to remote: ${profile.remote_ok ? "Yes" : "No"}`,
    `Skills: ${profile.skills.join(", ") || "-"}`,
  ].join("\n");
}

export default function ExportPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [me, setMe] = useState<UserRead | null>(null);
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  useEffect(() => {
    if (!user) return;
    Promise.all([getMe(), getProfile()])
      .then(([meData, profileData]) => {
        setMe(meData);
        setProfile(profileData);
      })
      .catch((err) => {
        setStatus(err instanceof ApiError ? err.message : "Could not load your info sheet");
      });
  }, [user]);

  async function handleCopy() {
    if (!me || !profile) return;
    try {
      await navigator.clipboard.writeText(buildInfoSheetText(me, profile));
      setStatus("Copied to clipboard.");
    } catch {
      setStatus("Could not copy to clipboard — select and copy the text manually.");
    }
  }

  if (authLoading || !user) {
    return <main className="p-8 text-center">Loading...</main>;
  }

  return (
    <main className="mx-auto flex max-w-xl flex-col gap-6 p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Application Info Sheet</h1>
        <Link href="/profile" className="text-sm underline">
          Back to profile
        </Link>
      </div>
      <p className="text-sm text-slate-600">
        A quick-reference summary of your details for copy-pasting into job application forms.
      </p>

      {status && <p className="text-sm text-slate-600">{status}</p>}

      {me && profile ? (
        <>
          <dl className="flex flex-col gap-2 rounded border border-slate-200 p-4 text-sm">
            <Row label="Name" value={me.full_name} />
            <Row label="Email" value={me.email} />
            <Row label="Field of study" value={profile.field_of_study ?? "-"} />
            <Row label="Target role" value={profile.target_role_type} />
            <Row label="Preferred cities" value={profile.preferred_cities.join(", ") || "-"} />
            <Row label="Open to remote" value={profile.remote_ok ? "Yes" : "No"} />
            <Row label="Skills" value={profile.skills.join(", ") || "-"} />
          </dl>
          <button
            onClick={handleCopy}
            className="self-start rounded bg-slate-900 px-4 py-2 text-sm text-white"
          >
            Copy as text
          </button>
        </>
      ) : (
        <p className="text-sm text-slate-600">Loading...</p>
      )}
    </main>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-slate-500">{label}</dt>
      <dd className="text-right">{value}</dd>
    </div>
  );
}
