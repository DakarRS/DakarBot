import { ChannelSelect, Field, Loading, SaveBar, Toggle } from "../../components";
import { useGuild, useSettingsForm } from "../../guild";

const KEYS = [
  "log_channel_id", "message_log_channel_id", "join_log_channel_id", "currency_log_channel_id",
  "currency_name", "rob_enabled", "level_up_target",
] as const;

export function General() {
  const guild = useGuild();
  const { settings, draft, set, bar } = useSettingsForm(KEYS);
  if (!draft || !guild.data || !settings.data) return <Loading error={settings.error} />;
  const channels = guild.data.channels;
  const target = draft.level_up_target;
  const announceIn = target === "here" || target === "off" ? target : "channel";

  return (
    <>
      <div className="block">
        <h2>Log channels</h2>
        <Field label="Moderation log" hint="All cases, also bans and kicks that weren't done through DakarBot.">
          <ChannelSelect channels={channels} value={draft.log_channel_id} onChange={(v) => set("log_channel_id", v)} />
        </Field>
        <Field label="Message log" hint="Edited and deleted messages.">
          <ChannelSelect
            channels={channels} value={draft.message_log_channel_id} onChange={(v) => set("message_log_channel_id", v)}
          />
        </Field>
        <Field label="Join log" hint="Members joining and leaving.">
          <ChannelSelect
            channels={channels} value={draft.join_log_channel_id} onChange={(v) => set("join_log_channel_id", v)}
          />
        </Field>
        <Field label="Currency log" hint="Payments, purchases and balance changes.">
          <ChannelSelect
            channels={channels} value={draft.currency_log_channel_id} onChange={(v) => set("currency_log_channel_id", v)}
          />
        </Field>
      </div>
      <div className="block">
        <h2>Economy</h2>
        <Field label="Currency name">
          <input
            value={draft.currency_name} maxLength={32} placeholder={settings.data.default_currency_name}
            onChange={(e) => set("currency_name", e.target.value)}
          />
        </Field>
        <Toggle label="Members can /rob each other" checked={draft.rob_enabled} onChange={(v) => set("rob_enabled", v)} />
      </div>
      <div className="block">
        <h2>Level-ups</h2>
        <Field label="Announce level-ups">
          <select
            value={announceIn}
            onChange={(e) => set("level_up_target", e.target.value === "channel" ? channels[0]?.id ?? "here" : e.target.value)}
          >
            <option value="here">Where the member chatted</option>
            <option value="channel">In a channel</option>
            <option value="off">Off</option>
          </select>
        </Field>
        {announceIn === "channel" && (
          <Field label="Channel">
            <ChannelSelect
              channels={channels} value={target} none="Pick a channel" onChange={(v) => set("level_up_target", v ?? "here")}
            />
          </Field>
        )}
      </div>
      <SaveBar {...bar} />
    </>
  );
}
