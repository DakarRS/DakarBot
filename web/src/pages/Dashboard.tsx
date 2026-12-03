import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { api, ApiError, loginUrl, type GuildSummary } from "../api";
import { Loading } from "../components";
import { useMe } from "../me";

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

  if (me.error instanceof ApiError && me.error.status === 401) {
    return (
      <div className="page signin">
        <p className="kicker mono">Sign in</p>
        <h1>Dashboard</h1>
        <p>Sign in with Discord to change the settings of your servers.</p>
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
          <span className="muted user-name">{user.name}</span>
          <button onClick={() => logout.mutate()}>Sign out</button>
        </span>
      </div>
      {guilds.length === 0 && (
        <p className="muted">
          There's nothing here yet. You'll see servers that have DakarBot and where you have the Manage Server or Timeout Members permission.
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
