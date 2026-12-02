import { useState } from "react";
import type { BadWord, Channel, FilterBase } from "../../api";
import { Editable, ErrorText, Field, Loading, Toggle } from "../../components";
import { useCanEdit, useGuild, useResource } from "../../guild";

const TRIGGER_TYPES = [
  ["include", "Contains"],
  ["match", "Exact match"],
  ["regex", "Regex, like /pattern/i"],
  ["phishing", "Phishing domain"],
];
const PUNISHMENTS = ["none", "strike", "mute", "kick", "softban", "ban"];

type Draft = Omit<BadWord, "id"> & { id?: number };

const EMPTY: Draft = {
  trigger_type: "include", trigger: "", is_global: true, channel_ids: [], response: "", dm: null,
  punishment: "none", duration: null, strike_count: null, priority: 0,
};

export function Filters() {
  return (
    <>
      <Editable allowed={useCanEdit("bad-word")}><FilterList kind="bad-words" title="Bad words"
        intro="Messages that match one of these get deleted. You can also choose a punishment for the sender." /></Editable>
      <Editable allowed={useCanEdit("auto-response")}><FilterList kind="auto-responses" title="Auto-responses" intro="DakarBot replies when a message matches one of these." /></Editable>
    </>
  );
}

function FilterList({ kind, title, intro }: { kind: "bad-words" | "auto-responses"; title: string; intro: string }) {
  const guild = useGuild();
  const { query, change } = useResource<(FilterBase & Partial<BadWord>)[]>(`/${kind}`);
  const [editing, setEditing] = useState<Draft | null>(null);
  const isBadWord = kind === "bad-words";
  if (!query.data || !guild.data) return <Loading error={query.error} />;
  const channels = guild.data.channels;
  const scope = (f: FilterBase) =>
    f.is_global ? "Everywhere" : f.channel_ids.map((id) => `#${channels.find((c) => c.id === id)?.name ?? "?"}`).join(", ");

  const save = (draft: Draft) => {
    const { id, ...body } = draft;
    const payload = isBadWord ? body : {
      trigger_type: body.trigger_type, trigger: body.trigger, is_global: body.is_global,
      channel_ids: body.channel_ids, response: body.response,
    };
    change.mutate(
      id ? { method: "PUT", sub: `/${id}`, body: payload } : { method: "POST", body: payload },
      { onSuccess: () => setEditing(null) },
    );
  };

  return (
    <div className="block">
      <h2>{title}</h2>
      <p className="muted">{intro}</p>
      <table>
        <thead><tr><th>Trigger</th><th>Where</th><th>{isBadWord ? "Punishment" : "Reply"}</th><th /></tr></thead>
        <tbody>
          {query.data.map((f) => (
            <tr key={f.id}>
              <td><code>{f.trigger}</code> <span className="muted">{f.trigger_type}</span></td>
              <td>{scope(f)}</td>
              <td>{isBadWord ? `${f.punishment}${f.duration ? ` for ${f.duration}` : ""}` : f.response}</td>
              <td className="row">
                <button onClick={() => setEditing({ ...EMPTY, ...f })}>Edit</button>
                <button onClick={() => confirm("Delete this?") && change.mutate({ method: "DELETE", sub: `/${f.id}` })}>
                  Delete
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {editing ? (
        <FilterEditor draft={editing} channels={channels} isBadWord={isBadWord} pending={change.isPending}
          onSave={save} onCancel={() => setEditing(null)} />
      ) : (
        <button onClick={() => { change.reset(); setEditing({ ...EMPTY, response: isBadWord ? "disabled" : "" }); }}>
          Add
        </button>
      )}
      <ErrorText error={change.error} />
    </div>
  );
}

function FilterEditor({ draft: initial, channels, isBadWord, pending, onSave, onCancel }: {
  draft: Draft; channels: Channel[]; isBadWord: boolean; pending: boolean;
  onSave: (d: Draft) => void; onCancel: () => void;
}) {
  const [d, setD] = useState(initial);
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setD({ ...d, [key]: value });
  const toggleChannel = (id: string, on: boolean) =>
    set("channel_ids", on ? [...d.channel_ids, id] : d.channel_ids.filter((c) => c !== id));

  return (
    <div className="editor">
      <Field label="Match">
        <select value={d.trigger_type} onChange={(e) => set("trigger_type", e.target.value)}>
          {TRIGGER_TYPES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </Field>
      <Field label="Trigger">
        <input value={d.trigger} onChange={(e) => set("trigger", e.target.value)} />
      </Field>
      <Toggle label="Every channel" checked={d.is_global} onChange={(v) => set("is_global", v)} />
      {!d.is_global && (
        <div className="checklist">
          {channels.map((c) => (
            <Toggle key={c.id} label={`#${c.name}`} checked={d.channel_ids.includes(c.id)}
              onChange={(on) => toggleChannel(c.id, on)} />
          ))}
        </div>
      )}
      <Field label={isBadWord ? "Reply in the channel" : "Reply"}
        hint={isBadWord ? "Use \"disabled\" if you don't want a reply, or \"default\" for the normal warning." : undefined}>
        <textarea value={d.response} onChange={(e) => set("response", e.target.value)} />
      </Field>
      {isBadWord && (
        <>
          <Field label="DM the member">
            <textarea value={d.dm ?? ""} onChange={(e) => set("dm", e.target.value || null)} />
          </Field>
          <Field label="Punishment">
            <select value={d.punishment} onChange={(e) => set("punishment", e.target.value)}>
              {PUNISHMENTS.map((p) => <option key={p}>{p}</option>)}
            </select>
          </Field>
          {(d.punishment === "mute" || d.punishment === "ban") && (
            <Field label="For" hint="Like 1h or 7d. Empty is permanent.">
              <input value={d.duration ?? ""} onChange={(e) => set("duration", e.target.value || null)} />
            </Field>
          )}
          {d.punishment === "strike" && (
            <Field label="Strikes">
              <input type="number" min={1} value={d.strike_count ?? 1}
                onChange={(e) => set("strike_count", Number(e.target.value))} />
            </Field>
          )}
          <Field label="Priority" hint="Higher is checked first.">
            <input type="number" value={d.priority} onChange={(e) => set("priority", Number(e.target.value))} />
          </Field>
        </>
      )}
      <div className="row">
        <button className="primary" disabled={pending} onClick={() => onSave(d)}>Save</button>
        <button onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}
