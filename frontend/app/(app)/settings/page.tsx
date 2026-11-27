"use client";

import * as React from "react";
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  Loader2,
  Pencil,
  Trash2,
  User as UserIcon,
} from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import { ApiError } from "@/lib/api";

const PRONOUN_OPTIONS = [
  "He/Him",
  "She/Her",
  "They/Them",
  "Prefer not to say",
  "Other",
] as const;

const POSITION_OPTIONS = [
  "Student",
  "Undergraduate Student",
  "Postgraduate Student",
  "PhD Scholar",
  "Research Scholar",
  "Faculty",
  "Professor",
  "Industry Professional",
  "Independent Researcher",
  "Other",
] as const;

const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
const ALLOWED_PHOTO_TYPES = new Set(["image/jpeg", "image/png", "image/webp"]);

function formatAccountDate(isoDate: string): string {
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) {
    return isoDate;
  }
  return parsed.toLocaleDateString(undefined, {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

function splitDropdownValue(
  value: string | null | undefined,
  options: readonly string[]
): { selected: string; custom: string } {
  const trimmed = (value ?? "").trim();
  if (!trimmed) {
    return { selected: "", custom: "" };
  }
  if (options.includes(trimmed) && trimmed !== "Other") {
    return { selected: trimmed, custom: "" };
  }
  return { selected: "Other", custom: trimmed === "Other" ? "" : trimmed };
}

export default function SettingsPage() {
  const { user, updateProfile, uploadProfilePhoto, deleteProfilePhoto } = useAuth();
  const [editing, setEditing] = React.useState(false);

  const [nameInput, setNameInput] = React.useState(user?.name ?? "");
  const [ageInput, setAgeInput] = React.useState(user?.age != null ? String(user.age) : "");
  const [pronounsSelect, setPronounsSelect] = React.useState("");
  const [pronounsCustom, setPronounsCustom] = React.useState("");
  const [instituteInput, setInstituteInput] = React.useState(user?.institute ?? "");
  const [positionSelect, setPositionSelect] = React.useState("");
  const [positionCustom, setPositionCustom] = React.useState("");

  const [saving, setSaving] = React.useState(false);
  const [photoBusy, setPhotoBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [success, setSuccess] = React.useState<string | null>(null);
  const fileInputRef = React.useRef<HTMLInputElement | null>(null);

  const syncFromUser = React.useCallback(() => {
    setNameInput(user?.name ?? "");
    setAgeInput(user?.age != null ? String(user.age) : "");
    const p = splitDropdownValue(user?.pronouns, PRONOUN_OPTIONS);
    setPronounsSelect(p.selected);
    setPronounsCustom(p.custom);
    setInstituteInput(user?.institute ?? "");
    const pos = splitDropdownValue(user?.position, POSITION_OPTIONS);
    setPositionSelect(pos.selected);
    setPositionCustom(pos.custom);
  }, [user]);

  React.useEffect(() => {
    if (user && !editing) {
      syncFromUser();
    }
  }, [user, editing, syncFromUser]);

  const handleStartEdit = () => {
    syncFromUser();
    setError(null);
    setSuccess(null);
    setEditing(true);
  };

  const handleCancel = () => {
    syncFromUser();
    setError(null);
    setEditing(false);
  };

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    if (saving) return;
    setError(null);
    setSuccess(null);

    const trimmedName = nameInput.trim();
    if (trimmedName.length < 2 || trimmedName.length > 100) {
      setError("Full name must be between 2 and 100 characters.");
      return;
    }

    let parsedAge: number | null = null;
    const trimmedAge = ageInput.trim();
    if (trimmedAge.length > 0) {
      const num = Number(trimmedAge);
      if (!Number.isInteger(num) || num < 13 || num > 120) {
        setError("Age must be a whole number between 13 and 120.");
        return;
      }
      parsedAge = num;
    }

    const resolvedPronouns =
      pronounsSelect === "Other"
        ? pronounsCustom.trim() || null
        : pronounsSelect || null;

    const resolvedPosition =
      positionSelect === "Other"
        ? positionCustom.trim() || null
        : positionSelect || null;

    const resolvedInstitute = instituteInput.trim() || null;

    setSaving(true);
    try {
      await updateProfile({
        name: trimmedName,
        age: parsedAge,
        pronouns: resolvedPronouns,
        institute: resolvedInstitute,
        position: resolvedPosition,
      });
      setEditing(false);
      setSuccess("Profile updated.");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to update profile. Please try again."
      );
    } finally {
      setSaving(false);
    }
  };

  const handlePhotoChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || photoBusy) return;

    setError(null);
    setSuccess(null);

    if (!ALLOWED_PHOTO_TYPES.has(file.type)) {
      setError("Please select a JPEG, PNG, or WebP image.");
      return;
    }
    if (file.size > MAX_PHOTO_BYTES) {
      setError("Profile photo must be 5 MB or smaller.");
      return;
    }

    setPhotoBusy(true);
    try {
      await uploadProfilePhoto(file);
      setSuccess("Profile photo updated.");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to upload profile photo."
      );
    } finally {
      setPhotoBusy(false);
    }
  };

  const handleRemovePhoto = async () => {
    if (photoBusy || !user?.profile_photo_url) return;
    setError(null);
    setSuccess(null);
    setPhotoBusy(true);
    try {
      await deleteProfilePhoto();
      setSuccess("Profile photo removed.");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to remove profile photo."
      );
    } finally {
      setPhotoBusy(false);
    }
  };

  const userInitial = (user?.name?.trim()?.[0] ?? "R").toUpperCase();

  return (
    <div className="mx-auto max-w-3xl p-6 sm:p-8">
      <div className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground">Settings</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage your ResearchAI academic and professional profile.
        </p>
      </div>

      <section
        id="profile"
        aria-labelledby="profile-heading"
        className="rounded-xl border border-border bg-card p-6 shadow-sm"
      >
        <div className="mb-5 flex items-center justify-between gap-4 border-b border-border pb-4">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-500/15 text-teal-600 dark:text-teal-400">
              <UserIcon className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <h2 id="profile-heading" className="text-base font-semibold text-foreground">
                User Profile
              </h2>
              <p className="text-xs text-muted-foreground">
                Your account details for this workspace.
              </p>
            </div>
          </div>
          {!editing && user && (
            <button
              type="button"
              onClick={handleStartEdit}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-background px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-500"
            >
              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Edit</span>
            </button>
          )}
        </div>

        {success && (
          <div
            role="status"
            className="mb-4 flex items-start gap-2.5 rounded-lg border border-teal-500/30 bg-teal-500/10 px-3.5 py-2.5 text-sm text-teal-700 dark:text-teal-300"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{success}</span>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mb-4 flex items-start gap-2.5 rounded-lg border border-destructive/30 bg-destructive/10 px-3.5 py-2.5 text-sm text-destructive"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {user ? (
          <div className="space-y-6">
            {/* Profile Photo / Avatar Area */}
            <div className="flex flex-wrap items-center gap-4 rounded-lg border border-border/80 bg-muted/20 p-4">
              <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-full border border-border bg-card text-lg font-semibold text-foreground">
                {user.profile_photo_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={user.profile_photo_url}
                    alt={`${user.name} profile`}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  userInitial
                )}
              </div>
              <div className="min-w-0 flex-1 space-y-1">
                <p className="text-sm font-medium text-foreground">Profile photo</p>
                <p className="text-xs text-muted-foreground">
                  JPEG, PNG, or WebP up to 5 MB.
                </p>
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={handlePhotoChange}
                    className="hidden"
                    aria-label="Upload profile photo"
                  />
                  <button
                    type="button"
                    disabled={photoBusy}
                    onClick={() => fileInputRef.current?.click()}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-background px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-accent disabled:opacity-60"
                  >
                    {photoBusy ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Camera className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>{user.profile_photo_url ? "Change photo" : "Upload photo"}</span>
                  </button>
                  {user.profile_photo_url && (
                    <button
                      type="button"
                      disabled={photoBusy}
                      onClick={handleRemovePhoto}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-background px-3 py-1.5 text-xs font-medium text-destructive transition-colors hover:bg-destructive/10 disabled:opacity-60"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Remove</span>
                    </button>
                  )}
                </div>
              </div>
            </div>

            {editing ? (
              <form onSubmit={handleSave} className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="profile-name"
                      className="mb-1.5 block text-xs font-medium text-muted-foreground"
                    >
                      Full name
                    </label>
                    <input
                      id="profile-name"
                      type="text"
                      required
                      minLength={2}
                      maxLength={100}
                      value={nameInput}
                      onChange={(e) => setNameInput(e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="profile-email-readonly"
                      className="mb-1.5 block text-xs font-medium text-muted-foreground"
                    >
                      Email address
                    </label>
                    <input
                      id="profile-email-readonly"
                      type="email"
                      readOnly
                      disabled
                      value={user.email}
                      className="w-full cursor-not-allowed rounded-lg border border-border bg-muted/50 px-3 py-2 text-sm text-muted-foreground"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="profile-age"
                      className="mb-1.5 block text-xs font-medium text-muted-foreground"
                    >
                      Age (optional)
                    </label>
                    <input
                      id="profile-age"
                      type="number"
                      min={13}
                      max={120}
                      value={ageInput}
                      onChange={(e) => setAgeInput(e.target.value)}
                      placeholder="e.g. 26"
                      className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="profile-pronouns"
                      className="mb-1.5 block text-xs font-medium text-muted-foreground"
                    >
                      Pronouns (optional)
                    </label>
                    <select
                      id="profile-pronouns"
                      value={pronounsSelect}
                      onChange={(e) => setPronounsSelect(e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20"
                    >
                      <option value="">Select pronouns</option>
                      {PRONOUN_OPTIONS.map((option) => (
                        <option key={option} value={option}>
                          {option}
                        </option>
                      ))}
                    </select>
                    {pronounsSelect === "Other" && (
                      <input
                        type="text"
                        maxLength={64}
                        value={pronounsCustom}
                        onChange={(e) => setPronounsCustom(e.target.value)}
                        placeholder="Enter your pronouns"
                        aria-label="Custom pronouns"
                        className="mt-2 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20"
                      />
                    )}
                  </div>

                  <div>
                    <label
                      htmlFor="profile-institute"
                      className="mb-1.5 block text-xs font-medium text-muted-foreground"
                    >
                      Institute / College / University (optional)
                    </label>
                    <input
                      id="profile-institute"
                      type="text"
                      maxLength={200}
                      value={instituteInput}
                      onChange={(e) => setInstituteInput(e.target.value)}
                      placeholder="University, college, or organization"
                      className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="profile-position"
                      className="mb-1.5 block text-xs font-medium text-muted-foreground"
                    >
                      Professional position (optional)
                    </label>
                    <select
                      id="profile-position"
                      value={positionSelect}
                      onChange={(e) => setPositionSelect(e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20"
                    >
                      <option value="">Select position</option>
                      {POSITION_OPTIONS.map((option) => (
                        <option key={option} value={option}>
                          {option}
                        </option>
                      ))}
                    </select>
                    {positionSelect === "Other" && (
                      <input
                        type="text"
                        maxLength={120}
                        value={positionCustom}
                        onChange={(e) => setPositionCustom(e.target.value)}
                        placeholder="Enter your position"
                        aria-label="Custom position"
                        className="mt-2 w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none transition-colors focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20"
                      />
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2.5 pt-2">
                  <button
                    type="submit"
                    disabled={saving}
                    className="inline-flex items-center gap-2 rounded-lg bg-teal-600 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-teal-700 disabled:opacity-60"
                  >
                    {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
                    <span>{saving ? "Saving…" : "Save changes"}</span>
                  </button>
                  <button
                    type="button"
                    disabled={saving}
                    onClick={handleCancel}
                    className="rounded-lg border border-border bg-background px-4 py-2 text-xs font-medium text-foreground transition-colors hover:bg-accent disabled:opacity-60"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            ) : (
              <dl className="grid gap-4 sm:grid-cols-2">
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">Full name</dt>
                  <dd className="mt-1 text-sm font-medium text-foreground">{user.name}</dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">Email address</dt>
                  <dd className="mt-1 text-sm text-foreground">{user.email}</dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">Age</dt>
                  <dd className="mt-1 text-sm text-foreground">
                    {user.age != null ? user.age : "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">Pronouns</dt>
                  <dd className="mt-1 text-sm text-foreground">{user.pronouns || "—"}</dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Institute / College / University
                  </dt>
                  <dd className="mt-1 text-sm text-foreground">{user.institute || "—"}</dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">
                    Professional position
                  </dt>
                  <dd className="mt-1 text-sm text-foreground">{user.position || "—"}</dd>
                </div>
                <div>
                  <dt className="text-xs font-medium text-muted-foreground">Member since</dt>
                  <dd className="mt-1 text-sm text-foreground">
                    {formatAccountDate(user.created_at)}
                  </dd>
                </div>
              </dl>
            )}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">Loading account details…</p>
        )}
      </section>
    </div>
  );
}
