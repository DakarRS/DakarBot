import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState, type FormEvent } from "react";
import { api, type BlacklistEntry, type OwnerServer, type OwnerUser } from "../api";
import { ErrorText, Field, Loading } from "../components";
import { useMe } from "../me";
import { GuildIcon } from "./Dashboard";

const day = (seconds: number) => new Date(seconds * 1000).toLocaleDateString();

type Action = { path: string; method: string; body?: unknown };

function useOwnerAction() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ path, method, body }: Action) => api<unknown>(`/owner${path}`, method, body),
    onSuccess: () => client.invalidateQueries({ queryKey: ["owner"] }),
  });
}

export function Owner() {
  const me = useMe();
  const [tab, setTab] = useState<"Servers" | "Blacklist" | "Users">("Servers");
  if (!me.data) return <div className="page"><Loading error={me.error} /></div>;
  if (!me.data.owner) return <p className="page">That page doesn't exist.</p>;
  return (
    <div className="page">
      <h1>Bot owner</h1>
      <div className="chips" style={{ marginBottom: "1.2rem" }}>
        {(["Servers", "Blacklist", "Users"] as const).map((t) => (
          <button key={t} className={`chip ${tab === t ? "on" : ""}`} aria-pressed={tab === t} onClick={() => setTab(t)}>{t}</button>
        ))}
      </div>
      {tab === "Servers" ? <Servers /> : tab === "Blacklist" ? <BlacklistTab /> : <Users />}
    </div>
  );
}

function Servers() {
  const query = useQuery({ queryKey: ["owner", "servers"], queryFn: () => api<OwnerServer[]>("/owner/servers") });
  const action = useOwnerAction();
  const [search, setSearch] = useState("");
  if (!query.data) return <Loading error={query.error} />;
  const term = search.trim().toLowerCase();
  const shown = query.data.filter((s) => s.name.toLowerCase().includes(term) || s.id.includes(term) || s.owner_id.includes(term));

  const leave = (s: OwnerServer) =>
    confirm(`Leave ${s.name}?`) && action.mutate({ path: `/servers/${s.id}/leave`, method: "POST" });
  const blacklist = (s: OwnerServer) => {
    const reason = prompt(`Blacklist ${s.name} and leave it? You can give a reason.`);
    if (reason !== null) action.mutate({ path: "/blacklist", method: "POST", body: { kind: "server", id: s.id, reason } });
  };

  return (
    <div className="block">
      <h2>Servers ({query.data.length})</h2>
      <input className="search" type="search" placeholder="Search by name, server id or owner id" value={search}
        onChange={(e) => setSearch(e.target.value)} />
      <ErrorText error={action.error} />
      {shown.map((s) => (
        <div className="item" key={s.id}>
          <div className="row">
            <GuildIcon guild={s} />
            <div className="grow">
              <strong>{s.name}</strong> <span className="pill">{s.members.toLocaleString()} members</span>
              <div className="muted">
                <code>{s.id}</code> Owner: {s.owner_name ?? "unknown"} <code>{s.owner_id}</code>
              </div>
              <div className="muted">
                {s.text_channels} text and {s.voice_channels} voice channels, created {day(s.created)}
                {s.joined && <>, bot joined {day(s.joined)}</>}
              </div>
            </div>
            <Link className="button" to="/dashboard/$guildId" params={{ guildId: s.id }}>Manage</Link>
            <button disabled={action.isPending} onClick={() => leave(s)}>Leave</button>
            <button className="danger" disabled={action.isPending} onClick={() => blacklist(s)}>Blacklist</button>
          </div>
        </div>
      ))}
    </div>
  );
}

function BlacklistTab() {
  const query = useQuery({ queryKey: ["owner", "blacklist"], queryFn: () => api<BlacklistEntry[]>("/owner/blacklist") });
  const action = useOwnerAction();
  const [draft, setDraft] = useState({ kind: "user", id: "", reason: "" });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (draft.kind === "server" && !confirm("If the bot is in that server it will leave. Continue?")) return;
    action.mutate({ path: "/blacklist", method: "POST", body: { ...draft, id: draft.id.trim() } },
      { onSuccess: () => setDraft({ ...draft, id: "", reason: "" }) });
  };

  return (
    <>
      <form className="block" onSubmit={submit}>
        <h2>Add to the blacklist</h2>
        <p className="muted">Blacklisted users can't use commands or the dashboard. If you blacklist a server, DakarBot leaves it.</p>
        <div className="row">
          <select aria-label="Kind" value={draft.kind} onChange={(e) => setDraft({ ...draft, kind: e.target.value })}>
            <option value="user">User</option>
            <option value="server">Server</option>
          </select>
          <input required pattern="\s*\d+\s*" placeholder="Discord id" value={draft.id} onChange={(e) => setDraft({ ...draft, id: e.target.value })} />
          <input className="grow" maxLength={500} placeholder="Reason (optional)" value={draft.reason}
            onChange={(e) => setDraft({ ...draft, reason: e.target.value })} />
          <button className="primary" disabled={action.isPending}>Blacklist</button>
        </div>
        <ErrorText error={action.error} />
      </form>
      <div className="block">
        <h2>Blacklist</h2>
        {!query.data && <Loading error={query.error} />}
        {query.data?.length === 0 && <p className="muted">Nothing is blacklisted.</p>}
        {query.data?.map((e) => (
          <div className="item" key={e.kind + e.id}>
            <div className="row">
              <span className="pill accent">{e.kind}</span>
              <div className="grow">
                <strong>{e.name ?? "Unknown"}</strong> <code>{e.id}</code> <span className="muted">{day(e.created)}</span>
                {e.reason && <div className="muted">{e.reason}</div>}
              </div>
              <button disabled={action.isPending} onClick={() => action.mutate({ path: `/blacklist/${e.kind}/${e.id}`, method: "DELETE" })}>Remove</button>
            </div>
          </div>
        ))}
      </div>
    </>
  );
}

function Users() {
  const [input, setInput] = useState("");
  const [id, setId] = useState("");
  const query = useQuery({ queryKey: ["owner", "user", id], queryFn: () => api<OwnerUser>(`/owner/users/${id}`), enabled: id !== "" });
  const action = useOwnerAction();
  const user = query.data;
  const toggle = (u: OwnerUser) => {
    if (u.blacklisted) return action.mutate({ path: `/blacklist/user/${u.id}`, method: "DELETE" });
    const reason = prompt(`Blacklist ${u.name}? You can give a reason.`);
    if (reason !== null) action.mutate({ path: "/blacklist", method: "POST", body: { kind: "user", id: u.id, reason } });
  };

  return (
    <div className="block">
      <h2>Look up a user</h2>
      <form className="row" onSubmit={(e) => { e.preventDefault(); action.reset(); setId(input.trim()); }}>
        <input required pattern="\s*\d+\s*" placeholder="User id" value={input} onChange={(e) => setInput(e.target.value)} />
        <button className="primary">Look up</button>
      </form>
      {id && !user && <Loading error={query.error} />}
      {user && (
        <>
          <Field label="User">
            <span className="row">
              <img className="guild-icon" src={user.avatar_url} alt="" /> {user.name} <code>{user.id}</code>
              {user.bot && <span className="pill">Bot</span>}
              {user.blacklisted && <span className="pill danger">Blacklisted</span>}
            </span>
          </Field>
          <p className="muted">
            Created {day(user.created)}. {user.mutual_servers.length
              ? `In ${user.mutual_servers.map((g) => g.name).join(", ")}.` : "Not in any server with the bot."}
          </p>
          {!user.owner && (
            <button className={user.blacklisted ? "" : "danger"} disabled={action.isPending} onClick={() => toggle(user)}>
              {user.blacklisted ? "Remove from blacklist" : "Blacklist"}
            </button>
          )}
        </>
      )}
      <ErrorText error={action.error} />
    </div>
  );
}
