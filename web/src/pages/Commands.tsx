import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api, type CommandSection } from "../api";
import { Loading } from "../components";

export function Commands() {
  const [search, setSearch] = useState("");
  const query = useQuery({ queryKey: ["commands"], queryFn: () => api<CommandSection[]>("/commands") });
  const term = search.trim().toLowerCase();
  const matches = (text: string) => text.toLowerCase().includes(term);

  return (
    <div className="page">
      <h1>Commands</h1>
      <input
        className="search" placeholder="Search commands" value={search} onChange={(e) => setSearch(e.target.value)}
      />
      {!query.data && <Loading error={query.error} />}
      {query.data?.map(({ section, commands }) => {
        const shown = commands.filter(
          (c) => !term || matches(c.name) || matches(c.description) || c.subcommands.some((s) => matches(s.name)),
        );
        if (!shown.length) return null;
        return (
          <section key={section}>
            <h2>{section}</h2>
            {shown.map((c) => (
              <div className="command" key={c.name}>
                <div className="command-head">
                  <code>{c.name}</code>
                  {c.user_app && <span className="pill">Works in DMs</span>}
                  {c.permissions.map((p) => <span className="pill muted" key={p}>{p}</span>)}
                </div>
                {c.subcommands.length ? (
                  <ul>
                    {c.subcommands.map((s) => <li key={s.name}><code>{s.name}</code> {s.description}</li>)}
                  </ul>
                ) : (
                  <p>{c.description}</p>
                )}
              </div>
            ))}
          </section>
        );
      })}
    </div>
  );
}
