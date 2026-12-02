import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { api, ApiError, loginUrl, type GuildSummary, type Me } from "../api";
import { Loading } from "../components";

export function useMe() {
  return useQuery({ queryKey: ["me"], queryFn: () => api<Me>("/me") });
}

export function GuildIcon({ guild }: { guild: GuildSummary }) {
  return guild.icon_url
    ? <img className="guild-icon" src={guild.icon_url} alt="" />
    : <span className="guild-icon">{guild.name.slice(0, 1)}</span>;
}

export function Dashboard() {
  const me = useMe();
  const client = useQueryClient();
  const logout = useMutation({
    mutationFn: () => api("/auth/logout", "POST"),
    onSuccess: () => client.resetQueries({ queryKey: ["me"] }),
  });
  const failed = new URLSearchParams(window.location.search).get("login") === "failed";

  if (me.error instanceof ApiError && me.error.status === 401) {
    return (
      <div className="page center">
        <h1>Dashboard</h1>
        <p>Sign in with Discord to manage your servers.</p>
        {failed && <p className="error">That didn't work. Try again.</p>}
        <a className="button primary" href={loginUrl}>Sign in with Discord</a>
      </div>
    );
  }
  if (!me.data) return <div className="page"><Loading error={me.error} /></div>;

  const { user, guilds, invite_url } = me.data;
  return (
    <div className="page">
      <div className="row between">
        <h1>Your servers</h1>
        <span className="row">
          {user.avatar_url && <img className="avatar" src={user.avatar_url} alt="" />}
          {user.name}
          <button onClick={() => logout.mutate()}>Sign out</button>
        </span>
      </div>
      {guilds.length === 0 && (
        <p className="muted">
          No servers yet. You need Manage Server in a server that has DakarBot.
        </p>
      )}
      <div className="grid">
        {guilds.map((g) => (
          <Link key={g.id} className="card guild-card" to="/dashboard/$guildId" params={{ guildId: g.id }}>
            <GuildIcon guild={g} />
            <span>{g.name}</span>
          </Link>
        ))}
        {invite_url && <a className="card guild-card add" href={invite_url}>+ Add to a server</a>}
      </div>
    </div>
  );
}
