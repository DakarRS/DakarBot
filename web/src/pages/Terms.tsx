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
      <p>If you add DakarBot to a server, use its commands or sign in to the dashboard, you agree to these terms.</p>

      <h2>Using DakarBot</h2>
      <ul>
        <li>Follow Discord's Terms of Service and Community Guidelines.</li>
        <li>Don't use DakarBot to harass people, spam, or get around Discord's limits.</li>
        <li>Don't try to break, overload or exploit DakarBot or its dashboard.</li>
        <li>If you manage a server, you're responsible for how DakarBot is set up and used there.</li>
      </ul>

      <h2>Virtual currency</h2>
      <p>
        Coins, XP and items only exist within DakarBot. They aren't worth any real money, and you can't buy, sell or
        exchange them for it either. Balances can be reset or changed, for example because of a bug or abuse.
      </p>

      <h2>Access</h2>
      <p>
        Users or servers that break these terms can be blacklisted. DakarBot can also change, go offline or stop
        existing at any time.
      </p>

      <h2>No warranty</h2>
      <p>
        DakarBot is free and provided as is, so there's no guarantee that it's always online or free of bugs. I'm not
        liable for any losses from using it, and that includes moderation actions done through it.
      </p>

      <h2>Privacy and contact</h2>
      <p>
        What is stored can be found in the <Link to="/privacy">privacy policy</Link>. If you have any questions, you can ask them in the <SupportLink />.
      </p>
    </article>
  );
}
