import { createRootRoute, createRoute, createRouter, Link, Outlet } from "@tanstack/react-router";
import { Editable } from "./components";
import { useCanEdit } from "./guild";
import { useMe } from "./me";
import { Commands } from "./pages/Commands";
import { Dashboard } from "./pages/Dashboard";
import { GuildLayout } from "./pages/GuildLayout";
import { Automod } from "./pages/guild/Automod";
import { Cases } from "./pages/guild/Cases";
import { Filters } from "./pages/guild/Filters";
import { General } from "./pages/guild/General";
import { Leveling } from "./pages/guild/Leveling";
import { Moderation } from "./pages/guild/Moderation";
import { Shop } from "./pages/guild/Shop";
import { Home } from "./pages/Home";
import { Privacy } from "./pages/Privacy";
import { Owner } from "./pages/Owner";
import { Terms } from "./pages/Terms";

function Layout() {
  const me = useMe();
  return (
    <>
      <header className="nav">
        <Link to="/" className="brand"><i aria-hidden="true">峠</i>DakarBot</Link>
        <nav>
          <Link to="/commands">Commands</Link>
          <Link to="/dashboard">Dashboard</Link>
          {me.data?.owner && <Link to="/owner">Owner</Link>}
          {me.data?.user.avatar_url && <img className="avatar" src={me.data.user.avatar_url} alt={me.data.user.name} />}
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
      <footer className="footer">
        <Link to="/privacy">Privacy</Link>
        <Link to="/terms">Terms</Link>
      </footer>
    </>
  );
}

const root = createRootRoute({
  component: Layout,
  notFoundComponent: () => <p className="page">That page doesn't exist.</p>,
});
const page = <P extends string>(path: P, component: () => React.ReactNode) =>
  createRoute({ getParentRoute: () => root, path, component });

const guildRoute = page("/dashboard/$guildId", GuildLayout);
const tab = <P extends string>(path: P, component: () => React.ReactNode) =>
  createRoute({ getParentRoute: () => guildRoute, path, component });

/** A tab whose whole page is managed by one command. */
const editableTab = <P extends string>(path: P, command: string, Page: () => React.ReactNode) =>
  tab(path, () => <Editable allowed={useCanEdit(command)}><Page /></Editable>);

const routeTree = root.addChildren([
  page("/", Home),
  page("/commands", Commands),
  page("/privacy", Privacy),
  page("/terms", Terms),
  page("/dashboard", Dashboard),
  page("/owner", Owner),
  guildRoute.addChildren([
    editableTab("/", "settings", General),
    editableTab("/automod", "settings", Automod),
    editableTab("/moderation", "settings", Moderation),
    tab("/filters", Filters),
    editableTab("/leveling", "levels-admin", Leveling),
    editableTab("/shop", "shop-admin", Shop),
    tab("/cases", Cases),
  ]),
]);

export const router = createRouter({ routeTree });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
