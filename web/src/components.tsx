import { useEffect, useState, type ReactNode } from "react";
import type { Channel, Role } from "./api";

export function Loading({ error }: { error?: Error | null }) {
  return <p className="muted">{error ? error.message : "Loading..."}</p>;
}

export function ErrorText({ error }: { error: Error | null }) {
  return error ? <p className="error">{error.message}</p> : null;
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="field">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="hint">{hint}</span>}
    </label>
  );
}

export function Toggle({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label className="toggle">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      {label}
    </label>
  );
}

export function ChannelSelect({
  channels, value, onChange, none = "Off",
}: { channels: Channel[]; value: string | null; onChange: (id: string | null) => void; none?: string }) {
  return (
    <select value={value ?? ""} onChange={(e) => onChange(e.target.value || null)}>
      <option value="">{none}</option>
      {value && !channels.some((c) => c.id === value) && <option value={value}>Hidden or deleted channel</option>}
      {channels.map((c) => (
        <option key={c.id} value={c.id}>#{c.name}{c.postable ? "" : " (I can't post here)"}</option>
      ))}
    </select>
  );
}

export function RoleSelect({
  roles, value, onChange, none = "Pick a role",
}: { roles: Role[]; value: string | null; onChange: (id: string | null) => void; none?: string }) {
  return (
    <select value={value ?? ""} onChange={(e) => onChange(e.target.value || null)}>
      <option value="">{none}</option>
      {roles.map((r) => <option key={r.id} value={r.id}>@{r.name}</option>)}
    </select>
  );
}

export function RoleName({ roles, id }: { roles: Role[]; id: string | null }) {
  const role = roles.find((r) => r.id === id);
  if (!id) return <span className="muted">None</span>;
  return <span className="pill" style={{ color: role?.color ?? undefined }}>@{role?.name ?? "deleted role"}</span>;
}

/** Disables everything inside for people who can only view it. */
export function Editable({ allowed, children }: { allowed: boolean; children: ReactNode }) {
  return (
    <fieldset disabled={!allowed}>
      {!allowed && <p className="muted">You can see this, but you don't have the permission to change it.</p>}
      {children}
    </fieldset>
  );
}

/** Local copy of `source` to edit, reset whenever `source` changes. */
export function useDraft<T>(source: T | undefined) {
  const [draft, setDraft] = useState<T | undefined>(source);
  useEffect(() => setDraft(source), [source]);
  const set = <K extends keyof T>(key: K, value: T[K]) => setDraft((d) => (d ? { ...d, [key]: value } : d));
  return [draft, set, setDraft] as const;
}

/** Shown only while there are unsaved changes. */
export function SaveBar({ dirty, pending, error, onSave, onReset }: {
  dirty: boolean; pending: boolean; error: Error | null; onSave: () => void; onReset: () => void;
}) {
  if (!dirty) return null;
  return (
    <div className="savebar" role="status">
      <span>{error ? <span className="error">{error.message}</span> : "You have unsaved changes."}</span>
      <button onClick={onReset}>Reset</button>
      <button className="primary" onClick={onSave} disabled={pending}>{pending ? "Saving..." : "Save"}</button>
    </div>
  );
}
