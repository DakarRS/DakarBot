import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { api, type BotInfo } from "../api";

export function SupportLink() {
  const bot = useQuery({ queryKey: ["bot"], queryFn: () => api<BotInfo>("/bot") });
  return bot.data ? <a href={bot.data.support_url}>support server</a> : <>support server</>;
}

export function Terms() {
  return (
    <article className="page prose">
      <h1>Terms of service</h1>
      <p className="muted">Last updated 2 December 2026</p>
      <p>By adding DakarBot to a server, using its commands or signing in to the dashboard, you agree to these terms.</p>

      <h2>Using DakarBot</h2>
      <ul>
        <li>Follow Discord's Terms of Service and Community Guidelines.</li>
        <li>Don't use DakarBot to harass people, spam, or get around Discord's limits.</li>
        <li>Don't try to break, overload or exploit DakarBot or its dashboard.</li>
        <li>Server managers are responsible for how they set up and use DakarBot in their server.</li>
      </ul>

      <h2>Virtual currency</h2>
      <p>
        Coins, XP and items only exist inside DakarBot. They have no real-world value and can't be bought, sold or
        exchanged for money. Balances can be reset or changed, for example to fix a bug or undo abuse.
      </p>

      <h2>Access</h2>
      <p>
        Users or servers that break these terms can be blocked from DakarBot. DakarBot can change, pause or stop at
        any time.
      </p>

      <h2>No warranty</h2>
      <p>
        DakarBot is free and provided as is, without guarantees that it's always available or error free. Its
        developer isn't liable for losses from using it, including moderation actions taken through it.
      </p>

      <h2>Privacy and contact</h2>
      <p>
        See the <Link to="/privacy">privacy policy</Link> for what is stored. Questions go to the <SupportLink />.
      </p>
    </article>
  );
}
