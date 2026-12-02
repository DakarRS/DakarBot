import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type LadderStep, type Settings } from "../../api";
import { ErrorText, Field, Loading, RoleName, RoleSelect, SaveBar, Toggle } from "../../components";
import { useGuild, useGuildId, useResource, useSettings, useSettingsForm } from "../../guild";

const ACTIONS = ["mute", "kick", "softban", "ban"];

export function Moderation() {
  return (
    <>
      <Ladder />
      <ProtectedRoles />
      <MutedRole />
    </>
  );
}

function Ladder() {
  const { query, change } = useResource<LadderStep[]>("/punishments");
  const [step, setStep] = useState({ strikes: 1, action: "mute", duration: "" });
  if (!query.data) return <Loading error={query.error} />;

  return (
    <div className="block">
      <h2>Punishment ladder</h2>
      <p className="muted">
        What happens when a member reaches this many strikes. If a number isn't in the list, the closest one below it is used.
      </p>
      <table>
        <thead><tr><th>Strikes</th><th>Punishment</th><th>For</th><th /></tr></thead>
        <tbody>
          {query.data.map((s) => (
            <tr key={s.strikes}>
              <td>{s.strikes}</td>
              <td>{s.action}</td>
              <td>{s.duration ?? (s.action === "mute" || s.action === "ban" ? "Permanent" : "")}</td>
              <td><button onClick={() => change.mutate({ method: "DELETE", sub: `/${s.strikes}` })}>Remove</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="row">
        <input type="number" min={1} value={step.strikes} aria-label="Strikes"
          onChange={(e) => setStep({ ...step, strikes: Number(e.target.value) })} />
        <select value={step.action} onChange={(e) => setStep({ ...step, action: e.target.value })}>
          {ACTIONS.map((a) => <option key={a}>{a}</option>)}
        </select>
        <input placeholder="Duration, like 1d (empty is permanent)" value={step.duration}
          onChange={(e) => setStep({ ...step, duration: e.target.value })} />
        <button onClick={() => change.mutate({
          method: "PUT", sub: `/${step.strikes}`, body: { action: step.action, duration: step.duration || null },
        })}>Set</button>
      </div>
      <ErrorText error={change.error} />
    </div>
  );
}

function ProtectedRoles() {
  const guild = useGuild();
  const { draft, set, bar } = useSettingsForm(["protected_role_ids"] as const);
  if (!draft || !guild.data) return null;
  const selected = new Set(draft.protected_role_ids);
  const flip = (id: string, on: boolean) =>
    set("protected_role_ids", on ? [...selected, id] : [...selected].filter((r) => r !== id));

  return (
    <div className="block">
      <h2>Protected roles</h2>
      <p className="muted">Members with one of these roles can't be moderated through DakarBot.</p>
      <div className="checklist">
        {guild.data.roles.map((r) => (
          <Toggle key={r.id} label={`@${r.name}`} checked={selected.has(r.id)} onChange={(on) => flip(r.id, on)} />
        ))}
      </div>
      <SaveBar {...bar} />
    </div>
  );
}

function MutedRole() {
  const guildId = useGuildId();
  const guild = useGuild();
  const settings = useSettings();
  const client = useQueryClient();
  const [role, setRole] = useState<string | null>(null);
  const apply = useMutation({
    mutationFn: (body: { role_id?: string | null; create?: boolean }) =>
      api<Settings>(`/guilds/${guildId}/muted-role`, "PUT", body),
    onSuccess: (data) => {
      client.setQueryData(["settings", guildId], data);
      client.invalidateQueries({ queryKey: ["guild", guildId] });
    },
  });
  if (!guild.data || !settings.data) return null;

  return (
    <div className="block">
      <h2>Muted role</h2>
      <p className="muted">
        Discord only allows timeouts up to 28 days, so longer mutes use this role instead. When you set it, the role
        is blocked from sending messages in every channel, which can take a bit.
      </p>
      <Field label="Current">
        <RoleName roles={guild.data.roles} id={settings.data.muted_role_id} />
      </Field>
      <div className="row">
        <RoleSelect roles={guild.data.roles} value={role} onChange={setRole} />
        <button disabled={!role || apply.isPending} onClick={() => apply.mutate({ role_id: role })}>Use this role</button>
        <button disabled={apply.isPending} onClick={() => apply.mutate({ create: true })}>Create a new one</button>
        {settings.data.muted_role_id && (
          <button disabled={apply.isPending} onClick={() => apply.mutate({ role_id: null })}>Turn off</button>
        )}
      </div>
      {apply.isPending && <p className="muted">Setting up the role...</p>}
      <ErrorText error={apply.error} />
    </div>
  );
}
