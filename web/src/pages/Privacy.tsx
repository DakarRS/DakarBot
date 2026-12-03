import { SupportLink } from "./Terms";

export function Privacy() {
  return (
    <article className="page prose">
      <h1>Privacy policy</h1>
      <p className="muted">Last updated 3 December 2026</p>
      <p>
        This is what DakarBot and the dashboard store, what it's used for and how you can get it removed. DakarBot
        only gets what Discord sends to it, so it can't do anything with your account itself.
      </p>

      <h2>What is stored</h2>
      <ul>
        <li>Discord ids of users, servers, channels and roles, so the data below can be linked to them.</li>
        <li>Moderation cases: who was moderated and by whom, what the action was, the reason and comment, and when.</li>
        <li>The settings of a server, including its filters and auto-responses.</li>
        <li>
          For the economy and leveling: balances, daily streaks, purchases, XP, levels, bets in progress
          and how often you used each <code>/action</code> on someone.
        </li>
        <li>The ids and names of users and servers that are blacklisted from DakarBot, and the reason.</li>
        <li>The text and time of your reminders. These are deleted once they're sent or you cancel them.</li>
        <li>Suggestions you send with <code>/suggest</code>, and what was decided on them.</li>
        <li>
          If you sign in to the dashboard: your user id, name and avatar, for 30 days per login. Discord is only
          asked who you are, not which servers you're in or what your messages are.
        </li>
      </ul>

      <h2>Messages</h2>
      <p>
        Normal chat messages aren't saved in the database. DakarBot does keep recent messages in memory, which is
        needed for automod and to show what a message said before it was edited or deleted. These are gone after a
        restart. If a server has message logs on, edited and deleted messages are posted in that server's own log
        channel. Text you give to a command, like a reminder, suggestion or case reason, is stored like mentioned above.
      </p>

      <h2>What I can see</h2>
      <p>
        When someone uses a command, I can see which one, who used it and where. This is posted in a private channel
        so I can spot abuse and problems. I also get error reports, which can include the command and its options, and
        a message when DakarBot joins or leaves a server. Bot owners can see some basic info on the servers DakarBot is
        in and look up users, like names, ids and member counts. For support and debugging, bot owners can also open
        and change the dashboard of a server, including its settings, filters and moderation cases.
      </p>

      <h2>Other services</h2>
      <p>
        If you translate something, the text is sent to MyMemory. <code>/trivia</code>, <code>/pokemon</code> and <code>/fox</code>{" "}
        also use public APIs, but none of your data is sent to those. Everything else stays between Discord and DakarBot's server.
      </p>

      <h2>How long it's kept, and backups</h2>
      <p>
        Besides the things above that have their own time, data is kept until someone deletes it. Moderators can delete
        cases and server managers can remove settings and filters. There's an encrypted backup every night, and those
        are kept for up to six months.
      </p>

      <h2>Removing your data</h2>
      <p>
        You can ask for this in the <SupportLink />. I'll then delete your data, except for moderation cases that a
        server needs to keep. Data is never sold or shared for ads.
      </p>

      <h2>Changes</h2>
      <p>If something changes I'll update this page and the date at the top.</p>
    </article>
  );
}
