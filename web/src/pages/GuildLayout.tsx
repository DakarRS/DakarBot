import { Link, Outlet } from "@tanstack/react-router";
import { Loading } from "../components";
import { useGuild, useGuildId } from "../guild";
import { GuildIcon } from "./Dashboard";

const TABS = [
  ["/dashboard/$guildId", "General"],
  ["/dashboard/$guildId/automod", "Automod"],
  ["/dashboard/$guildId/moderation", "Moderation"],
  ["/dashboard/$guildId/filters", "Filters"],
  ["/dashboard/$guildId/leveling", "Leveling"],
  ["/dashboard/$guildId/shop", "Shop"],
  ["/dashboard/$guildId/cases", "Cases"],
] as const;

export function GuildLayout() {
  const guildId = useGuildId();
  const guild = useGuild();
  if (!guild.data) return <div className="page"><Loading error={guild.error} /></div>;
  return (
    <div className="page dashboard">
      <aside>
        <Link to="/dashboard" className="muted">All servers</Link>
        <div className="row">
          <GuildIcon guild={guild.data} />
          <strong>{guild.data.name}</strong>
        </div>
        {TABS.map(([to, label]) => (
          <Link key={to} to={to} params={{ guildId }} activeOptions={{ exact: true }} className="tab">
            {label}
          </Link>
        ))}
      </aside>
      <section className="panel">
        {guild.data.support && (
          <p className="notice">You don't manage this server, but can open it as bot owner. Anything you change here is logged.</p>
        )}
        <Outlet />
      </section>
    </div>
  );
}
