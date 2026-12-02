import { SupportLink } from "./Terms";

export function Privacy() {
  return (
    <article className="page prose">
      <h1>Privacy policy</h1>
      <p className="muted">Last updated 2 December 2026</p>
      <p>
        This explains what DakarBot and its dashboard store, why, and how to get it removed. DakarBot only gets
        what Discord sends it: it has no access to your account beyond that.
      </p>

      <h2>What is stored</h2>
      <ul>
        <li><strong>Discord ids</strong> of users, servers, channels and roles, to link the data below to them.</li>
        <li><strong>Moderation cases</strong>: who was moderated, by whom, the action, reason, comment and times.</li>
        <li><strong>Server settings</strong> chosen by server managers, including filters and automatic responses.</li>
        <li>
          <strong>Economy and leveling</strong>: balances, daily streaks, purchases, XP, levels, bets in progress
          and how often you used each <code>/action</code> on someone.
        </li>
        <li><strong>The blacklist</strong>: ids of users and servers blocked from DakarBot, and why.</li>
        <li><strong>Reminders</strong>: the text and time. They're deleted once sent or cancelled.</li>
        <li><strong>Suggestions</strong> you send with <code>/suggest</code>, and the decision on them.</li>
        <li>
          <strong>Dashboard logins</strong>: your user id, name and avatar, kept for 30 days per login. The login
          only asks Discord who you are, not for your servers or messages.
        </li>
      </ul>

      <h2>Messages</h2>
      <p>
        Ordinary chat messages aren't saved to the database. Recent messages are held in memory, for automod and to
        show what an edited or deleted message said, and are lost on restart. If a server turns on message logs,
        edits and deletions are posted to that server's own log channel. Text you give a command, like a reminder,
        a suggestion or a case reason, is stored as described above.
      </p>

      <h2>What the developer sees</h2>
      <p>
        Which command was used, by whom and where, posted to a private channel to spot abuse and problems. Error
        reports, which can include the command and its options. A notice when DakarBot joins or leaves a server,
        and basic details of the servers it's in and of users they look up, such as names, ids and member counts. For support and debugging, they can
        also view and change a server's dashboard, including its settings, filters and moderation cases.
      </p>

      <h2>Other services</h2>
      <p>
        Text you translate is sent to MyMemory. <code>/trivia</code>, <code>/pokemon</code> and <code>/fox</code>{" "}
        call public APIs without any of your data. Everything else stays between Discord and DakarBot's server.
      </p>

      <h2>How long it's kept, and backups</h2>
      <p>
        Data is kept until it's deleted: moderators can delete cases, and server managers can remove settings and
        filters. Nightly encrypted backups are kept for up to six months.
      </p>

      <h2>Removing your data</h2>
      <p>
        Ask in the <SupportLink /> and your data will be deleted, apart from moderation cases a server needs to
        keep. Data is never sold or shared for advertising.
      </p>

      <h2>Changes</h2>
      <p>Changes to this policy are posted here, with a new date at the top.</p>
    </article>
  );
}
