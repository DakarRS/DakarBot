import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type CommandInfo, type CommandOption, type CommandSection } from "../api";
import { Loading } from "../components";

function Options({ options }: { options: CommandOption[] }) {
  if (!options.length) return null;
  return (
    <ul className="options">
      {options.map((o) => (
        <li key={o.name}>
          <code>{o.name}</code> {!o.required && <span className="pill">optional</span>} {o.description}
          {o.choices.length > 0 && <>: {o.choices.join(", ")}</>}
        </li>
      ))}
    </ul>
  );
}

function Command({ command: c, open }: { command: CommandInfo; open: boolean }) {
  return (
    <details key={String(open)} open={open}>
      <summary>
        <span className="cmd-name">{c.name}</span>
        <span className="cmd-desc">{c.description}</span>
        {c.subcommands.length > 0 && <span className="pill">{c.subcommands.length} commands</span>}
      </summary>
      <div className="cmd-body">
        {(c.user_app || c.permissions.length > 0) && (
          <div className="row">
            {c.user_app && <span className="pill accent">Works in DMs</span>}
            {c.permissions.map((p) => <span className="pill" key={p}>Needs {p}</span>)}
          </div>
        )}
        <Options options={c.options} />
        {c.subcommands.map((s) => (
          <div className="subcommand" key={s.name}>
            <div>{s.name}</div>
            <div className="muted">{s.description}</div>
            <Options options={s.options} />
          </div>
        ))}
        {!c.options.length && !c.subcommands.length && <span className="muted">This one has no options.</span>}
      </div>
    </details>
  );
}

export function Commands() {
  const [search, setSearch] = useState("");
  const [only, setOnly] = useState<string | null>(null);
  const query = useQuery({ queryKey: ["commands"], queryFn: () => api<CommandSection[]>("/commands") });
  const term = search.trim().toLowerCase();
  const has = (...texts: string[]) => texts.some((t) => t.toLowerCase().includes(term));
  const sections = (query.data ?? [])
    .filter((s) => !only || s.section === only)
    .map((s) => ({
      ...s,
      commands: s.commands.filter((c) => has(c.name, c.description, ...c.subcommands.flatMap((x) => [x.name, x.description]))),
    }))
    .filter((s) => s.commands.length);

  return (
    <div className="page">
      <h1>Commands</h1>
      <p className="muted">Click on a command to see how to use it.</p>
      <div className="filters">
        <input className="search" type="search" placeholder="Search commands" aria-label="Search commands"
          value={search} onChange={(e) => setSearch(e.target.value)} />
        <div className="chips">
          {[null, ...(query.data ?? []).map((s) => s.section)].map((s) => (
            <button key={s ?? "all"} className={`chip ${only === s ? "on" : ""}`} aria-pressed={only === s} onClick={() => setOnly(s)}>
              {s ?? "All"}
            </button>
          ))}
        </div>
      </div>
      {!query.data && <Loading error={query.error} />}
      {query.data && !sections.length && <p className="muted">Couldn't find a command for that.</p>}
      {sections.map(({ section, commands }) => (
        <section key={section}>
          <h2 className="section-title">{section} <small>{commands.length}</small></h2>
          <div className="accordion">
            {commands.map((c) => {
              const inSub = term !== "" && !has(c.name, c.description);
              return <Command key={`${c.name}:${inSub}`} command={c} open={inSub} />;
            })}
          </div>
        </section>
      ))}
    </div>
  );
}
