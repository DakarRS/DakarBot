import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Case, type CasePage } from "../../api";
import { ErrorText, Field, Loading } from "../../components";
import { useCanEdit, useGuildId } from "../../guild";

const TIMED = new Set(["mute", "ban"]);
const COUNTED = new Set(["strike", "pardon"]);

const when = (seconds: number) => new Date(seconds * 1000).toLocaleString();

export function Cases() {
  const guildId = useGuildId();
  const client = useQueryClient();
  const canEdit = useCanEdit("moderation");
  const [userId, setUserId] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<number | null>(null);
  const filter = /^\d+$/.test(userId.trim()) ? userId.trim() : "";
  const key = ["cases", guildId, filter, page];
  const query = useQuery({
    queryKey: key,
    queryFn: () => api<CasePage>(`/guilds/${guildId}/cases?page=${page}${filter ? `&user_id=${filter}` : ""}`),
  });
  const remove = useMutation({
    mutationFn: (id: number) => api(`/guilds/${guildId}/cases/${id}`, "DELETE"),
    onSuccess: () => client.invalidateQueries({ queryKey: ["cases", guildId] }),
  });
  const pages = query.data ? Math.max(1, Math.ceil(query.data.total / query.data.per_page)) : 1;

  return (
    <div className="block">
      <h2>Cases</h2>
      {!canEdit && <p className="muted">You can see this, but you don't have the permission to change it.</p>}
      <input className="search" placeholder="Filter by user id" value={userId}
        onChange={(e) => { setUserId(e.target.value); setPage(1); }} />
      {!query.data ? <Loading error={query.error} /> : (
        <>
          {query.data.cases.length === 0 && <p className="muted">No cases.</p>}
          {query.data.cases.map((c) => (
            <div className="item" key={c.id}>
              <div className="row between">
                <strong>#{c.id} {c.action}{c.count ? ` x${c.count}` : ""}</strong>
                <span className="muted">{when(c.created)}</span>
              </div>
              <div>User: {c.user_name ?? c.user_id} <span className="muted">({c.user_id})</span></div>
              <div>Moderator: {c.moderator_name ?? c.moderator_id ?? "Unknown"}</div>
              {TIMED.has(c.action) && (
                <div>
                  Duration: {c.duration ?? "Permanent"}
                  {c.expire_time && ` (until ${when(c.expire_time)})`}
                  {!c.active && <span className="pill muted">Ended</span>}
                </div>
              )}
              <div>Reason: {c.reason}</div>
              {c.comment && <div className="muted">Comment: {c.comment}</div>}
              {editing === c.id ? (
                <CaseEditor guildId={guildId} item={c} onDone={() => setEditing(null)} />
              ) : canEdit && (
                <div className="row">
                  <button onClick={() => setEditing(c.id)}>Edit</button>
                  <button onClick={() => confirm(`Delete case #${c.id}?`) && remove.mutate(c.id)}>Delete</button>
                </div>
              )}
            </div>
          ))}
          <div className="row">
            <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
            <span className="muted">Page {page} of {pages}</span>
            <button disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
          </div>
        </>
      )}
      <ErrorText error={remove.error} />
    </div>
  );
}

function CaseEditor({ guildId, item, onDone }: { guildId: string; item: Case; onDone: () => void }) {
  const client = useQueryClient();
  const [reason, setReason] = useState(item.reason);
  const [comment, setComment] = useState(item.comment ?? "");
  const [duration, setDuration] = useState(item.duration ?? "");
  const [count, setCount] = useState(item.count ?? 1);
  const save = useMutation({
    mutationFn: (body: Record<string, unknown>) => api(`/guilds/${guildId}/cases/${item.id}`, "PATCH", body),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["cases", guildId] });
      onDone();
    },
  });

  const submit = () => {
    const body: Record<string, unknown> = {};
    if (reason !== item.reason) body.reason = reason;
    if (comment !== (item.comment ?? "")) body.comment = comment;
    if (TIMED.has(item.action) && item.active && duration !== (item.duration ?? "")) body.duration = duration || null;
    if (COUNTED.has(item.action) && count !== item.count) body.count = count;
    if (Object.keys(body).length) save.mutate(body);
    else onDone();
  };

  return (
    <div className="editor">
      <Field label="Reason"><input value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      <Field label="Comment"><input value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
      {TIMED.has(item.action) && item.active && (
        <Field label="Duration" hint="Counted from when the case was made. Empty is permanent.">
          <input value={duration} onChange={(e) => setDuration(e.target.value)} />
        </Field>
      )}
      {COUNTED.has(item.action) && (
        <Field label="Strikes">
          <input type="number" min={1} value={count} onChange={(e) => setCount(Number(e.target.value))} />
        </Field>
      )}
      <div className="row">
        <button className="primary" disabled={save.isPending} onClick={submit}>Save</button>
        <button onClick={onDone}>Cancel</button>
      </div>
      <ErrorText error={save.error} />
    </div>
  );
}
