import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo } from "react";
import { getRouteApi } from "@tanstack/react-router";
import { api, type Guild, type Settings } from "./api";
import { useDraft } from "./components";

const guildRoute = getRouteApi("/dashboard/$guildId");

export function useGuildId(): string {
  return guildRoute.useParams().guildId;
}

export function useGuild() {
  const id = useGuildId();
  return useQuery({ queryKey: ["guild", id], queryFn: () => api<Guild>(`/guilds/${id}`) });
}

/** Whether the signed-in user can change what `command` manages. */
export function useCanEdit(command: string): boolean {
  return useGuild().data?.areas.includes(command) ?? false;
}

export function useSettings() {
  const id = useGuildId();
  return useQuery({ queryKey: ["settings", id], queryFn: () => api<Settings>(`/guilds/${id}/settings`) });
}

export function useSaveSettings() {
  const id = useGuildId();
  const client = useQueryClient();
  return useMutation({
    mutationFn: (patch: Partial<Settings>) => api<Settings>(`/guilds/${id}/settings`, "PATCH", patch),
    onSuccess: (settings) => client.setQueryData(["settings", id], settings),
  });
}

/** A guild-scoped list resource: loads `path`, and refetches after a change. */
export function useResource<T>(path: string) {
  const id = useGuildId();
  const client = useQueryClient();
  const key = [path, id];
  const query = useQuery({ queryKey: key, queryFn: () => api<T>(`/guilds/${id}${path}`) });
  const change = useMutation({
    mutationFn: ({ method, sub = "", body }: { method: string; sub?: string; body?: unknown }) =>
      api<unknown>(`/guilds/${id}${path}${sub}`, method, body),
    onSuccess: () => client.invalidateQueries({ queryKey: key }),
  });
  return { query, change };
}

/** A draft of some settings fields, saved together. */
export function useSettingsForm<K extends keyof Settings>(keys: readonly K[]) {
  const settings = useSettings();
  const save = useSaveSettings();
  // Keyed by value, so saving something else on the page doesn't reset this draft.
  const pick = (data: Settings) => Object.fromEntries(keys.map((k) => [k, data[k]])) as Pick<Settings, K>;
  const saved = settings.data && JSON.stringify(pick(settings.data));
  const source = useMemo(() => saved && (JSON.parse(saved) as Pick<Settings, K>), [saved]) || undefined;
  const [draft, set, setDraft] = useDraft(source);
  const dirty = draft !== undefined && JSON.stringify(draft) !== saved;
  const bar = {
    dirty, pending: save.isPending, error: save.error,
    onSave: () => draft && save.mutate(draft, { onSuccess: (data) => setDraft(pick(data)) }),
    onReset: () => { save.reset(); setDraft(source); },
  };
  return { settings, draft, set, bar };
}
