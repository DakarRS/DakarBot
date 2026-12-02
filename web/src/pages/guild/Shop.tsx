import { useState } from "react";
import type { ShopItem } from "../../api";
import { ErrorText, Field, Loading, RoleName, RoleSelect } from "../../components";
import { useGuild, useResource } from "../../guild";

const EMPTY = { name: "", price: 100, role_id: null as string | null, description: "" };

export function Shop() {
  const guild = useGuild();
  const { query, change } = useResource<ShopItem[]>("/shop");
  const [item, setItem] = useState(EMPTY);
  if (!query.data || !guild.data) return <Loading error={query.error} />;

  return (
    <div className="block">
      <h2>Shop</h2>
      <p className="muted">An item can give a role, otherwise it's just a collectible. If you remove an item, members who bought it will keep it.</p>
      <table>
        <thead><tr><th>Item</th><th>Price</th><th>Role</th><th /></tr></thead>
        <tbody>
          {query.data.map((i) => (
            <tr key={i.id}>
              <td>{i.name}{i.description && <div className="muted">{i.description}</div>}</td>
              <td>{i.price.toLocaleString()}</td>
              <td>{i.role_id && <RoleName roles={guild.data.roles} id={i.role_id} />}</td>
              <td><button onClick={() => change.mutate({ method: "DELETE", sub: `/${i.id}` })}>Remove</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <h3>Add an item</h3>
      <Field label="Name">
        <input value={item.name} maxLength={50} onChange={(e) => setItem({ ...item, name: e.target.value })} />
      </Field>
      <Field label="Price">
        <input type="number" min={1} value={item.price}
          onChange={(e) => setItem({ ...item, price: Number(e.target.value) })} />
      </Field>
      <Field label="Role">
        <RoleSelect roles={guild.data.roles} value={item.role_id} none="None (collectible)"
          onChange={(role_id) => setItem({ ...item, role_id })} />
      </Field>
      <Field label="Description">
        <input value={item.description} maxLength={200}
          onChange={(e) => setItem({ ...item, description: e.target.value })} />
      </Field>
      <button className="primary" disabled={!item.name.trim()}
        onClick={() => change.mutate({ method: "POST", body: item }, { onSuccess: () => setItem(EMPTY) })}>
        Add
      </button>
      <ErrorText error={change.error} />
    </div>
  );
}
