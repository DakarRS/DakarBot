import { useState } from "react";
import { ChannelSelect, ErrorText, Field, Loading, SaveBar, Toggle } from "../../components";
import { useGuild, useSaveSettings, useSettingsForm } from "../../guild";

const KEYS = [
  "caps_enabled", "anti_spam", "similar_messages", "link_cooldown", "attachment_cooldown", "invites_allowed",
] as const;

function NumberOrOff({ value, onChange }: { value: number | null; onChange: (v: number | null) => void }) {
  return (
    <input
      type="number" min={1} max={60} placeholder="Off" value={value ?? ""}
      onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
    />
  );
}

export function Automod() {
  const guild = useGuild();
  const { draft, set, bar, settings } = useSettingsForm(KEYS);
  if (!draft || !guild.data || !settings.data) return <Loading error={settings.error} />;

  return (
    <>
      <div className="block">
        <h2>Automod</h2>
        <p className="muted">Everything here is off until you turn it on. Leave a field empty to turn it off.</p>
        <Toggle label="Delete messages that are mostly capitals" checked={draft.caps_enabled}
          onChange={(v) => set("caps_enabled", v)} />
        <Field label="Spam" hint="How many messages a member can send per minute before they get a timeout.">
          <NumberOrOff value={draft.anti_spam} onChange={(v) => set("anti_spam", v)} />
        </Field>
        <Field label="Similar messages" hint="How often someone can send (almost) the same message before DakarBot steps in.">
          <NumberOrOff value={draft.similar_messages} onChange={(v) => set("similar_messages", v)} />
        </Field>
        <Field label="Link cooldown" hint="How long a member has to wait between links, like 30s or 2m.">
          <input value={draft.link_cooldown ?? ""} placeholder="Off"
            onChange={(e) => set("link_cooldown", e.target.value || null)} />
        </Field>
        <Field label="Attachment cooldown" hint="Same thing, but for attachments.">
          <input value={draft.attachment_cooldown ?? ""} placeholder="Off"
            onChange={(e) => set("attachment_cooldown", e.target.value || null)} />
        </Field>
        <Toggle label="Allow invite links" checked={draft.invites_allowed} onChange={(v) => set("invites_allowed", v)} />
      </div>
      <SaveBar {...bar} />
      <InviteOverrides overrides={settings.data.invite_overrides} defaultAllowed={settings.data.invites_allowed} />
    </>
  );
}

function InviteOverrides({ overrides, defaultAllowed }: { overrides: Record<string, boolean>; defaultAllowed: boolean }) {
  const guild = useGuild();
  const save = useSaveSettings();
  const [channel, setChannel] = useState<string | null>(null);
  const channels = guild.data?.channels ?? [];
  const setOverride = (id: string, value: boolean | null) =>
    save.mutate({ invite_overrides: { [id]: value } as Record<string, boolean> });

  return (
    <div className="block">
      <h2>Invite links per channel</h2>
      <p className="muted">For channels where this should be different from the rest of the server.</p>
      {Object.entries(overrides).map(([id, allowed]) => (
        <div className="row" key={id}>
          <span>#{channels.find((c) => c.id === id)?.name ?? "hidden or deleted channel"}</span>
          <select value={String(allowed)} onChange={(e) => setOverride(id, e.target.value === "true")}>
            <option value="true">Allowed</option>
            <option value="false">Not allowed</option>
          </select>
          <button onClick={() => setOverride(id, null)}>Remove</button>
        </div>
      ))}
      <div className="row">
        <ChannelSelect channels={channels} value={channel} none="Pick a channel" onChange={setChannel} />
        <button disabled={!channel} onClick={() => channel && setOverride(channel, !defaultAllowed)}>Add</button>
      </div>
      <ErrorText error={save.error} />
    </div>
  );
}
