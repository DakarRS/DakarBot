import { Link, Navigate, Outlet, useLocation } from "@tanstack/react-router";
import { Loading } from "../components";
import { useGuild, useGuildId } from "../guild";
import { GuildIcon } from "./Dashboard";

const TABS = [
  ["/dashboard/$guildId", "General", ["settings"]],
  ["/dashboard/$guildId/automod", "Automod", ["settings"]],
  ["/dashboard/$guildId/moderation", "Moderation", ["settings"]],
  ["/dashboard/$guildId/filters", "Filters", ["bad-word", "auto-response"]],
  ["/dashboard/$guildId/leveling", "Leveling", ["levels-admin"]],
  ["/dashboard/$guildId/shop", "Shop", ["shop-admin"]],
  ["/dashboard/$guildId/cases", "Cases", ["moderation"]],
] as const;

export function GuildLayout() {
  const guildId = useGuildId();
  const guild = useGuild();
  const path = useLocation().pathname.replace(/\/$/, "");
  if (!guild.data) return <div className="page"><Loading error={guild.error} /></div>;
  const { areas } = guild.data;
  const tabs = TABS.filter(([, , needs]) => needs.some((area) => areas.includes(area)));
  if (tabs[0] && !tabs.some(([to]) => to.replace("$guildId", guildId) === path)) {
    return <Navigate to={tabs[0][0]} params={{ guildId }} replace />;
  }
  return (
    <div className="page dashboard">
      <aside>
        <Link to="/dashboard" className="muted">All servers</Link>
        <div className="row">
          <GuildIcon guild={guild.data} />
          <strong>{guild.data.name}</strong>
        </div>
        {tabs.map(([to, label]) => (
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
