import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";
import { api, type BotInfo } from "../api";
import { HeroScene } from "../HeroScene";

const FEATURES = [
  ["Moderation", "Ban, kick, mute and strike people, with cases and logs so you can look back at what happened. Strikes can lead to automatic punishments."],
  ["Automod", "Filters bad words and phishing, and can limit spam, caps, invites and links. Most of it is off until you turn it on."],
  ["Leveling", "Members get XP for chatting and coins when they level up. You can also give roles at certain levels."],
  ["Economy and games", "There's a daily reward and a shop, and you can lose your coins again with blackjack, slots or duels."],
  ["Utility", "Reminders, polls, translations and server or user info. A lot of these also work in DMs."],
  ["Dashboard", "You can change the settings, filters, rewards and shop here, so you don't need a command for everything."],
];

function Message({ avatar, children }: { avatar: string | null; children: ReactNode }) {
  return (
    <div className="msg">
      {avatar ? <img className="msg-avatar" src={avatar} alt="" /> : <span className="msg-avatar">D</span>}
      <div className="msg-body"><strong>DakarBot</strong> <span className="pill accent">APP</span>{children}</div>
    </div>
  );
}

export function Home() {
  const bot = useQuery({ queryKey: ["bot"], queryFn: () => api<BotInfo>("/bot") });
  const avatar = bot.data?.avatar_url ?? null;
  const failed = new URLSearchParams(window.location.search).get("login") === "failed";
  return (
    <div className="page">
      {failed && <p className="error" role="alert">Signing in didn't work. Try again.</p>}
      <section className="hero-card">
        <HeroScene />
        <div className="hero-copy">
          <p className="kicker mono">Moderation <em>//</em> Leveling <em>//</em> Games</p>
          <h1>DakarBot<span>A Discord bot for pretty much everything.</span></h1>
          <p className="lead">DakarBot does moderation and automod, but also has leveling, an economy and some games. You can set it up from the dashboard.</p>
          <div className="actions">
            {bot.data?.invite_url && <a className="button primary" href={bot.data.invite_url}>Add to Discord</a>}
            <Link className="button ghost" to="/dashboard">Open dashboard</Link>
          </div>
        </div>
      </section>
      <div className="preview" aria-hidden="true">
        <Message avatar={avatar}>
          <div className="embed green"><strong>Daily reward</strong><br />You got <strong>350</strong> coins.<br />
            <span className="muted">Streak: 4 days</span></div>
        </Message>
        <Message avatar={avatar}>
          <div className="embed red"><strong>Case #27: mute</strong><br />Reason: spamming links<br />
            <span className="muted">Duration: 1 hour</span></div>
        </Message>
        <Message avatar={avatar}>
          <div className="embed"><strong>Level up!</strong><br />You reached <strong>level 10</strong> and got 1,000 coins.</div>
        </Message>
      </div>
      <div className="sec-head"><h2>What you can do with it</h2><span className="mono">0{FEATURES.length} parts</span></div>
      <section className="grid">
        {FEATURES.map(([title, text], i) => (
          <div className="card" key={title}><span className="num mono">0{i + 1}</span><h3>{title}</h3><p>{text}</p></div>
        ))}
      </section>
      <p className="center muted">
        <Link to="/commands">See all commands</Link>
        {bot.data && <> or ask in the <a href={bot.data.support_url}>support server</a></>}
      </p>
    </div>
  );
}
