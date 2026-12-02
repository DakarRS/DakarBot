import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { api, type BotInfo } from "../api";

const FEATURES = [
  ["Moderation", "Ban, kick, mute and strike with a case history, an automatic punishment ladder and full logs."],
  ["Automod", "Bad-word and phishing filters, spam, caps, invite and link controls. Off until you turn it on."],
  ["Leveling", "XP for chatting, coins and role rewards on level-up, and leaderboards."],
  ["Economy and games", "Daily rewards, a shop with role items, blackjack, slots, duels and trivia."],
  ["Utility", "Reminders, polls, translation, server and user info. Many work as a user app in DMs too."],
  ["Dashboard", "Change every setting, filter, reward and case from the browser."],
];

export function Home() {
  const bot = useQuery({ queryKey: ["bot"], queryFn: () => api<BotInfo>("/bot") });
  return (
    <div className="page">
      <section className="hero">
        {bot.data?.avatar_url && <img src={bot.data.avatar_url} alt="" className="hero-avatar" />}
        <h1>DakarBot</h1>
        <p className="lead">Moderation, automod, leveling and games for your Discord server, in one bot.</p>
        <div className="actions">
          {bot.data?.invite_url && <a className="button primary" href={bot.data.invite_url}>Add to Discord</a>}
          <Link className="button" to="/dashboard">Open the dashboard</Link>
          <Link className="button" to="/commands">See the commands</Link>
        </div>
        {bot.data && bot.data.servers > 0 && <p className="muted">In {bot.data.servers.toLocaleString()} servers</p>}
      </section>
      <section className="grid">
        {FEATURES.map(([title, text]) => (
          <div className="card" key={title}>
            <h3>{title}</h3>
            <p>{text}</p>
          </div>
        ))}
      </section>
      {bot.data && (
        <p className="center muted">
          Questions or problems? Ask in the <a href={bot.data.support_url}>support server</a>.
        </p>
      )}
    </div>
  );
}
