const BASE = import.meta.env.VITE_API_URL ?? "";

export const loginUrl = `${BASE}/api/auth/login`;

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function messageFrom(data: unknown): string {
  const detail = (data as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  return "Something went wrong.";
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(`${BASE}/api${path}`, {
    method,
    credentials: "include",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, messageFrom(data));
  return data as T;
}

export type BotInfo = {
  name: string;
  avatar_url: string | null;
  servers: number;
  invite_url: string | null;
  support_url: string;
};

export type CommandOption = { name: string; description: string; required: boolean; choices: string[] };

export type CommandInfo = {
  name: string;
  description: string;
  permissions: string[];
  user_app: boolean;
  options: CommandOption[];
  subcommands: { name: string; description: string; options: CommandOption[] }[];
};

export type CommandSection = { section: string; commands: CommandInfo[] };

export type GuildSummary = { id: string; name: string; icon_url: string | null };

export type Me = {
  user: { id: string; name: string; avatar_url: string | null };
  guilds: GuildSummary[];
  owner: boolean;
  invite_url: string | null;
};

export type Channel = { id: string; name: string; postable: boolean };
export type Role = { id: string; name: string; color: string | null };
export type Guild = GuildSummary & { support: boolean; areas: string[]; channels: Channel[]; roles: Role[] };

export type Settings = {
  log_channel_id: string | null;
  message_log_channel_id: string | null;
  join_log_channel_id: string | null;
  currency_log_channel_id: string | null;
  currency_name: string;
  default_currency_name: string;
  rob_enabled: boolean;
  level_up_target: string;
  caps_enabled: boolean;
  anti_spam: number | null;
  similar_messages: number | null;
  link_cooldown: string | null;
  attachment_cooldown: string | null;
  invites_allowed: boolean;
  invite_overrides: Record<string, boolean>;
  protected_role_ids: string[];
  muted_role_id: string | null;
};

export type LadderStep = { strikes: number; action: string; duration: string | null };

export type FilterBase = {
  id: number;
  trigger_type: string;
  trigger: string;
  is_global: boolean;
  channel_ids: string[];
  response: string;
};

export type BadWord = FilterBase & {
  dm: string | null;
  punishment: string;
  duration: string | null;
  strike_count: number | null;
  priority: number;
};

export type LevelReward = { level: number; role_id: string };

export type ShopItem = {
  id: number;
  name: string;
  price: number;
  role_id: string | null;
  description: string | null;
};

export type Case = {
  id: number;
  action: string;
  user_id: string;
  user_name: string | null;
  moderator_id: string | null;
  moderator_name: string | null;
  created: number;
  expire_time: number | null;
  duration: string | null;
  count: number | null;
  reason: string;
  comment: string | null;
  active: boolean;
};

export type OwnerServer = GuildSummary & {
  owner_id: string;
  owner_name: string | null;
  members: number;
  text_channels: number;
  voice_channels: number;
  created: number;
  joined: number | null;
};

export type BlacklistEntry = { kind: string; id: string; name: string | null; reason: string | null; created: number };

export type OwnerUser = {
  id: string;
  name: string;
  avatar_url: string;
  bot: boolean;
  created: number;
  mutual_servers: GuildSummary[];
  blacklisted: boolean;
  owner: boolean;
};

export type CasePage = { cases: Case[]; total: number; per_page: number };
