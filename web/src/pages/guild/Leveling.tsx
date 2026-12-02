import { useState } from "react";
import type { LevelReward } from "../../api";
import { ErrorText, Loading, RoleName, RoleSelect } from "../../components";
import { useGuild, useResource } from "../../guild";

export function Leveling() {
  const guild = useGuild();
  const { query, change } = useResource<LevelReward[]>("/level-rewards");
  const [level, setLevel] = useState(5);
  const [role, setRole] = useState<string | null>(null);
  if (!query.data || !guild.data) return <Loading error={query.error} />;

  return (
    <div className="block">
      <h2>Level rewards</h2>
      <p className="muted">
        Members get these roles when they reach the level. You can choose where level-ups are announced on the General tab.
      </p>
      <table>
        <thead><tr><th>Level</th><th>Role</th><th /></tr></thead>
        <tbody>
          {query.data.map((r) => (
            <tr key={r.level}>
              <td>{r.level}</td>
              <td><RoleName roles={guild.data.roles} id={r.role_id} /></td>
              <td><button onClick={() => change.mutate({ method: "DELETE", sub: `/${r.level}` })}>Remove</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="row">
        <input type="number" min={1} max={500} value={level} aria-label="Level"
          onChange={(e) => setLevel(Number(e.target.value))} />
        <RoleSelect roles={guild.data.roles} value={role} onChange={setRole} />
        <button disabled={!role}
          onClick={() => change.mutate({ method: "PUT", sub: `/${level}`, body: { role_id: role } })}>
          Set reward
        </button>
      </div>
      <ErrorText error={change.error} />
    </div>
  );
}
