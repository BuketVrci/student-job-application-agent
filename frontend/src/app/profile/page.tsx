"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ApiError, getProfile, updateProfile, uploadCv, type StudentProfile } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function ProfilePage() {
  const router = useRouter();
  const { user, loading: authLoading, logout } = useAuth();
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [fieldOfStudy, setFieldOfStudy] = useState("");
  const [targetRoleType, setTargetRoleType] =
    useState<StudentProfile["target_role_type"]>("either");
  const [preferredCities, setPreferredCities] = useState("");
  const [skills, setSkills] = useState("");
  const [remoteOk, setRemoteOk] = useState(true);
  const [status, setStatus] = useState<string | null>(null);
  const [cvFile, setCvFile] = useState<File | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [authLoading, user, router]);

  useEffect(() => {
    if (!user) return;
    getProfile().then((data) => {
      setProfile(data);
      setFieldOfStudy(data.field_of_study ?? "");
      setTargetRoleType(data.target_role_type);
      setPreferredCities(data.preferred_cities.join(", "));
      setSkills(data.skills.join(", "));
      setRemoteOk(data.remote_ok);
    });
  }, [user]);

  async function handleSave() {
    setStatus(null);
    try {
      const updated = await updateProfile({
        field_of_study: fieldOfStudy || null,
        target_role_type: targetRoleType,
        preferred_cities: preferredCities
          .split(",")
          .map((c) => c.trim())
          .filter(Boolean),
        skills: skills
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        remote_ok: remoteOk,
      });
      setProfile(updated);
      setStatus("Saved.");
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not save profile");
    }
  }

  async function handleCvUpload() {
    if (!cvFile) return;
    setStatus(null);
    try {
      const updated = await uploadCv(cvFile);
      setProfile(updated);
      setStatus("CV uploaded.");
    } catch (err) {
      setStatus(err instanceof ApiError ? err.message : "Could not upload CV");
    }
  }

  if (authLoading || !user) {
    return <main className="p-8 text-center">Loading...</main>;
  }

  return (
    <main className="mx-auto flex max-w-xl flex-col gap-6 p-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Hi, {user.full_name}</h1>
        <div className="flex items-center gap-4 text-sm">
          <Link href="/jobs" className="underline">
            Browse jobs
          </Link>
          <Link href="/matches" className="underline">
            Matches
          </Link>
          <Link href="/tracker" className="underline">
            Tracker
          </Link>
          <Link href="/export" className="underline">
            Info sheet
          </Link>
          <button onClick={logout} className="underline">
            Log out
          </button>
        </div>
      </div>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">Profile</h2>
        <input
          placeholder="Field of study"
          value={fieldOfStudy}
          onChange={(e) => setFieldOfStudy(e.target.value)}
          className="rounded border border-slate-300 px-3 py-2"
        />
        <select
          value={targetRoleType}
          onChange={(e) =>
            setTargetRoleType(e.target.value as StudentProfile["target_role_type"])
          }
          className="rounded border border-slate-300 px-3 py-2"
        >
          <option value="werkstudent">Werkstudent</option>
          <option value="praktikum">Praktikum</option>
          <option value="either">Either</option>
        </select>
        <input
          placeholder="Preferred cities (comma-separated)"
          value={preferredCities}
          onChange={(e) => setPreferredCities(e.target.value)}
          className="rounded border border-slate-300 px-3 py-2"
        />
        <input
          placeholder="Skills (comma-separated)"
          value={skills}
          onChange={(e) => setSkills(e.target.value)}
          className="rounded border border-slate-300 px-3 py-2"
        />
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={remoteOk}
            onChange={(e) => setRemoteOk(e.target.checked)}
          />
          Open to remote roles
        </label>
        <button onClick={handleSave} className="rounded bg-slate-900 px-4 py-2 text-white">
          Save profile
        </button>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-lg font-medium">CV</h2>
        <p className="text-sm text-slate-600">
          {profile?.base_cv_document_id ? "A CV is on file." : "No CV uploaded yet."}
        </p>
        <input
          type="file"
          accept=".pdf,.docx"
          onChange={(e) => setCvFile(e.target.files?.[0] ?? null)}
        />
        <button
          onClick={handleCvUpload}
          disabled={!cvFile}
          className="rounded bg-slate-900 px-4 py-2 text-white disabled:opacity-50"
        >
          Upload CV
        </button>
      </section>

      {status && <p className="text-sm">{status}</p>}
    </main>
  );
}
