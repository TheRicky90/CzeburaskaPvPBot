"""
CZEBURASKA Alliance Bot - Stay Out
Base management, capture schedules (Zurich timezone) and battle events with RSVP,
with a graphical interface (dropdown menus: map -> base -> event).

Requirements: Python 3.9+, discord.py >= 2.0, tzdata (needed on hosts without system timezones)
Install: pip install -r requirements.txt
Run: set DISCORD_TOKEN environment variable, then: python bot.py
"""

import json
import os
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands

# ------------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------------
TOKEN = os.environ.get("DISCORD_TOKEN", "PUT_YOUR_TOKEN_HERE")
ZURICH = ZoneInfo("Europe/Zurich")   # CET/CEST handled automatically
BASES_FILE = "bases.json"
EVENTS_FILE = "events.json"
ALLIANCE = "CZEBURASKA"

DATE_RE = re.compile(r"^\s*(\d{1,2})[/.](\d{1,2})[/.](\d{4})\s+(\d{1,2}):(\d{2})\s*$")
DATE_ONLY_RE = re.compile(r"^\s*(\d{1,2})[/.](\d{1,2})[/.](\d{4})\s*$")
TIME_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*$")


# ------------------------------------------------------------------
# DATA HELPERS
# ------------------------------------------------------------------
def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


bases = load_json(BASES_FILE, [])
# normalize "tipo": accepts "Base", "base", "Fortification", "fort", ... -> "base" or "fort"
for _b in bases:
    _b["tipo"] = "base" if str(_b.get("tipo", "")).strip().lower() == "base" else "fort"

# each event: {id, base, utc_iso, desc, author_id, author_name, attending:[], maybe:[], absent:[]}
events = load_json(EVENTS_FILE, [])


def next_event_id():
    return max((e["id"] for e in events), default=0) + 1


def zone_of(b):
    return b.get("localita_en", b["localita"])


def zone_list():
    seen = []
    for b in bases:
        z = zone_of(b)
        if z not in seen:
            seen.append(z)
    return seen


def bases_in_zone(zone):
    return [b for b in bases if zone_of(b) == zone]


def base_display(b):
    """English name with Russian original in parentheses."""
    if b.get("nome_en") and b["nome_en"] != b["nome"]:
        return f"{b['nome_en']} ({b['nome']})"
    return b["nome"]


def find_base(query):
    q = query.strip().lower()
    for b in bases:
        if q in (b["nome"].lower(), b.get("nome_en", "").lower()):
            return b
    matches = [b for b in bases if q in b["nome"].lower() or q in b.get("nome_en", "").lower()]
    return matches[0] if len(matches) == 1 else None


def fmt_times(b):
    times = b.get("orari_zurigo") or []
    if not times:
        return "*No schedule set yet - an admin can add one with `/settimes`*"
    return " | ".join(f"`{t}`" for t in times)


def valid_times(b):
    """Sorted, normalized 'HH:MM' capture times of a base, read from bases.json."""
    out = set()
    for t in (b.get("orari_zurigo") or []):
        m = TIME_RE.match(str(t))
        if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
            out.add(f"{int(m.group(1)):02d}:{m.group(2)}")
    return sorted(out)


def make_zurich_dt(y, mo, d, hh, mm):
    """Return (datetime, None) or (None, error message). Time is Zurich wall-clock."""
    try:
        dt = datetime(y, mo, d, hh, mm, tzinfo=ZURICH)
    except ValueError:
        return None, "\u274C That date/time does not exist. Please check your input."
    roundtrip = dt.astimezone(timezone.utc).astimezone(ZURICH)
    if roundtrip.replace(tzinfo=None) != dt.replace(tzinfo=None):
        return None, "\u274C That local time does not exist in Zurich (daylight-saving change). Pick another time."
    return dt, None


def next_capture(b, only_time=None):
    """Next future capture time of the base (Zurich), from its schedule in bases.json."""
    times = [only_time] if only_time else valid_times(b)
    if not times:
        return None
    now = datetime.now(ZURICH)
    for offset in range(0, 15):
        day = (now + timedelta(days=offset)).date()
        for t in times:
            hh, mm = map(int, t.split(":"))
            dt, _err = make_zurich_dt(day.year, day.month, day.day, hh, mm)
            if dt and dt > now:
                return dt
    return None


def resolve_datetime(b, date, time):
    """Work out the event datetime (Zurich) for base b. Returns (datetime, None) or (None, error)."""
    now = datetime.now(ZURICH)
    times = valid_times(b)
    date = (date or "").strip()
    time = (time or "").strip()

    if time:
        mt = TIME_RE.match(time)
        if not mt or int(mt.group(1)) >= 24 or int(mt.group(2)) >= 60:
            return None, "\u274C Invalid time. Use `hh:mm`, e.g. `18:00`."
        time = f"{int(mt.group(1)):02d}:{mt.group(2)}"

    if date:
        m_full = DATE_RE.match(date)
        m_day = DATE_ONLY_RE.match(date)
        if m_full:
            # full date + time typed by hand: overrides the schedule
            d, mo, y, hh, mm = map(int, m_full.groups())
            dt_zur, err = make_zurich_dt(y, mo, d, hh, mm)
            if err:
                return None, err
        elif m_day:
            # date only: time comes from the base schedule (or from the `time` option)
            d, mo, y = map(int, m_day.groups())
            day_times = [time] if time else times
            if not day_times:
                return None, "\u274C This base has no capture time yet. Add one with `/settimes` or type the full date and time."
            cands, err = [], None
            for t in day_times:
                hh, mm = map(int, t.split(":"))
                dtc, err = make_zurich_dt(y, mo, d, hh, mm)
                if dtc:
                    cands.append(dtc)
            if not cands:
                return None, err
            future = [c for c in sorted(cands) if c > now]
            dt_zur = future[0] if future else sorted(cands)[0]
        else:
            return None, "\u274C Invalid date. Use `dd/mm/yyyy` (time taken from the base schedule) or `dd/mm/yyyy hh:mm`. Time is in **Zurich** timezone."
    else:
        # no date at all: next capture of this base
        dt_zur = next_capture(b, time or None)
        if not dt_zur:
            return None, "\u274C This base has no capture time yet. Add one with `/settimes` or type the full date and time."

    if dt_zur < now:
        return None, "\u274C The event is in the past!"
    return dt_zur, None


def new_event(b, dt_zur, desc, user):
    ev = {
        "id": next_event_id(),
        "base": b["nome"],
        "utc_iso": dt_zur.astimezone(timezone.utc).isoformat(),
        "desc": desc or "",
        "author_id": user.id,
        "author_name": user.display_name,
        "attending": [], "maybe": [], "absent": [],
    }
    events.append(ev)
    save_json(EVENTS_FILE, events)
    return ev


def event_embed(ev, b):
    dt_utc = datetime.fromisoformat(ev["utc_iso"])
    dt_zur = dt_utc.astimezone(ZURICH)
    ts = int(dt_utc.timestamp())
    kind = "\U0001F3F0 Base" if b["tipo"] == "base" else "\U0001F3D5\uFE0F Fort"
    coord_line = f"### \U0001F4CD Map square: `{b['coordinate']}`\n" if b.get("coordinate") else ""
    e = discord.Embed(
        title=f"\u2694\uFE0F Battle Event \u2014 {base_display(b)}",
        description=(
            f"**Alliance:** {ALLIANCE}\n"
            f"**Zone:** {b.get('localita_en', b['localita'])} ({b['localita']})\n"
            f"**Type:** {kind}\n"
            f"**When (Zurich):** {dt_zur.strftime('%A %d/%m/%Y %H:%M')} (Europe/Zurich)\n"
            f"**Your local time:** <t:{ts}:F> (<t:{ts}:R>)\n\n"
            f"{coord_line}"
            f"{ev['desc'] or '*No description*'}"
        ),
        color=0xE74C3C if b["tipo"] == "base" else 0xE67E22,
    )
    e.add_field(name=f"\u2705 Attending ({len(ev['attending'])})", value="\n".join(f"<@{i}>" for i in ev["attending"]) or "\u2014", inline=False)
    e.add_field(name=f"\u2753 Maybe ({len(ev['maybe'])})", value="\n".join(f"<@{i}>" for i in ev["maybe"]) or "\u2014", inline=False)
    e.add_field(name=f"\u274C Can't make it ({len(ev['absent'])})", value="\n".join(f"<@{i}>" for i in ev["absent"]) or "\u2014", inline=False)
    # mentions are not rendered in footers, so use the stored display name
    e.set_footer(text=f"Created by {ev.get('author_name', 'unknown')} | Event ID {ev['id']}")
    return e


# ------------------------------------------------------------------
# RSVP BUTTONS (persistent view, unique custom_id per event)
# ------------------------------------------------------------------
class RSVPView(discord.ui.View):
    def __init__(self, event_id: int):
        super().__init__(timeout=None)
        self.event_id = event_id
        # make every custom_id unique per event, so old events keep working after a restart
        for child in self.children:
            status = child.custom_id.split("_", 1)[1]   # attending / maybe / absent
            child.custom_id = f"rsvp:{event_id}:{status}"

    async def _handle(self, interaction: discord.Interaction, status: str):
        ev = next((e for e in events if e["id"] == self.event_id), None)
        if not ev:
            return await interaction.response.send_message("\u274C Event not found (maybe cancelled).", ephemeral=True)
        b = find_base(ev["base"])
        if not b:
            return await interaction.response.send_message("\u274C The base of this event no longer exists.", ephemeral=True)
        uid = interaction.user.id
        for key in ("attending", "maybe", "absent"):
            if uid in ev[key]:
                ev[key].remove(uid)
        ev[status].append(uid)
        save_json(EVENTS_FILE, events)
        await interaction.response.edit_message(embed=event_embed(ev, b), view=self)

    @discord.ui.button(label="Attending", style=discord.ButtonStyle.success, emoji="\u2705", custom_id="rsvp_attending")
    async def attending(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle(interaction, "attending")

    @discord.ui.button(label="Maybe", style=discord.ButtonStyle.secondary, emoji="\u2753", custom_id="rsvp_maybe")
    async def maybe(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle(interaction, "maybe")

    @discord.ui.button(label="Can't make it", style=discord.ButtonStyle.danger, emoji="\u274C", custom_id="rsvp_absent")
    async def absent(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._handle(interaction, "absent")


# ------------------------------------------------------------------
# GRAPHICAL INTERFACE: map -> base -> event
# ------------------------------------------------------------------
def builder_embed(zone, b):
    e = discord.Embed(title="\u2694\uFE0F New battle event", color=0x3498DB)
    if not zone:
        e.description = "**Step 1** \u2014 choose a map from the menu below."
    elif not b:
        e.description = f"\U0001F5FA\uFE0F Map: **{zone}**\n\n**Step 2** \u2014 choose a base or fort."
    else:
        kind = "\U0001F3F0 Base" if b["tipo"] == "base" else "\U0001F3D5\uFE0F Fort"
        coord = f"`{b['coordinate']}`" if b.get("coordinate") else "*unknown*"
        e.description = (
            f"\U0001F5FA\uFE0F Map: **{zone}**\n"
            f"{kind}: **{base_display(b)}**\n"
            f"### \U0001F4CD Map square: {coord}\n"
            f"\U0001F550 Capture times (Zurich): {fmt_times(b)}\n\n"
            "**Step 3** \u2014 press **Create event** (next capture time), "
            "or **Custom date / notes** to choose the day and add a description."
        )
    return e


class ZoneSelect(discord.ui.Select):
    """Map (zone) dropdown. Used both in the public panel (persistent) and in the builder."""
    def __init__(self, selected=None, custom_id=None):
        options = [
            discord.SelectOption(
                label=z[:100], value=z[:100],
                description=f"{len(bases_in_zone(z))} bases/forts",
                emoji="\U0001F5FA\uFE0F", default=(z == selected),
            )
            for z in zone_list()[:25]
        ]
        kwargs = {"custom_id": custom_id} if custom_id else {}
        super().__init__(placeholder="\U0001F5FA\uFE0F Choose a map\u2026", min_values=1, max_values=1, options=options, **kwargs)


class BuilderZoneSelect(ZoneSelect):
    async def callback(self, interaction: discord.Interaction):
        v = self.view
        v.zone, v.base = self.values[0], None
        v.rebuild()
        await interaction.response.edit_message(embed=builder_embed(v.zone, v.base), view=v)


class BaseSelect(discord.ui.Select):
    def __init__(self, zone, selected=None):
        options = []
        for b in bases_in_zone(zone)[:25]:
            icon = "\U0001F3F0" if b["tipo"] == "base" else "\U0001F3D5\uFE0F"
            info = " \u2022 ".join(x for x in [b.get("coordinate", ""), ", ".join(valid_times(b))] if x)
            options.append(discord.SelectOption(
                label=(b.get("nome_en") or b["nome"])[:100], value=b["nome"][:100],
                description=info[:100] or None, emoji=icon,
                default=(selected is not None and selected["nome"] == b["nome"]),
            ))
        super().__init__(placeholder="\U0001F3F0 Choose a base / fort\u2026", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        v = self.view
        v.base = find_base(self.values[0])
        v.rebuild()
        await interaction.response.edit_message(embed=builder_embed(v.zone, v.base), view=v)


class CreateButton(discord.ui.Button):
    def __init__(self, enabled):
        super().__init__(label="Create event", style=discord.ButtonStyle.success, emoji="\u2705", disabled=not enabled)

    async def callback(self, interaction: discord.Interaction):
        v = self.view
        dt, err = resolve_datetime(v.base, None, None)
        if err:
            return await interaction.response.send_message(err, ephemeral=True)
        await v.publish(interaction, dt, "")


class CustomButton(discord.ui.Button):
    def __init__(self, enabled):
        super().__init__(label="Custom date / notes", style=discord.ButtonStyle.primary, emoji="\U0001F5D3\uFE0F", disabled=not enabled)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(CustomEventModal(self.view))


class CustomEventModal(discord.ui.Modal, title="Custom date / notes"):
    date = discord.ui.TextInput(
        label="Date (dd/mm/yyyy or dd/mm/yyyy hh:mm)", required=False, max_length=16,
        placeholder="Empty = next capture. Zurich time.",
    )
    time = discord.ui.TextInput(
        label="Time (hh:mm)", required=False, max_length=5,
        placeholder="Empty = time from the base schedule",
    )
    description = discord.ui.TextInput(
        label="Description", style=discord.TextStyle.paragraph, required=False, max_length=500,
        placeholder="Battle details, meeting point, loadout...",
    )

    def __init__(self, builder):
        super().__init__()
        self.builder = builder
        times = valid_times(builder.base) if builder.base else []
        if times:
            self.time.placeholder = f"Base schedule: {', '.join(times)}"[:100]

    async def on_submit(self, interaction: discord.Interaction):
        dt, err = resolve_datetime(self.builder.base, self.date.value, self.time.value)
        if err:
            return await interaction.response.send_message(err, ephemeral=True)
        await self.builder.publish(interaction, dt, self.description.value)


class BuilderView(discord.ui.View):
    """Private (ephemeral) wizard: map -> base -> create."""
    def __init__(self, zone=None, base=None):
        super().__init__(timeout=900)
        self.zone = zone
        self.base = base
        self.rebuild()

    def rebuild(self):
        self.clear_items()
        self.add_item(BuilderZoneSelect(selected=self.zone))
        if self.zone:
            self.add_item(BaseSelect(self.zone, self.base))
        self.add_item(CreateButton(self.base is not None))
        self.add_item(CustomButton(self.base is not None))

    async def publish(self, interaction: discord.Interaction, dt_zur, desc):
        b = self.base
        ev = new_event(b, dt_zur, desc, interaction.user)
        await interaction.response.edit_message(content=f"\u2705 Event created for **{base_display(b)}**.", embed=None, view=None)
        await interaction.followup.send(embed=event_embed(ev, b), view=RSVPView(ev["id"]))
        self.stop()


class PanelZoneSelect(ZoneSelect):
    async def callback(self, interaction: discord.Interaction):
        zone = self.values[0]
        v = BuilderView(zone=zone)
        await interaction.response.send_message(embed=builder_embed(zone, None), view=v, ephemeral=True)


class PanelView(discord.ui.View):
    """Public panel posted with /panel: anyone picks a map and gets the private wizard."""
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(PanelZoneSelect(custom_id="panel:zone"))


# ------------------------------------------------------------------
# BOT
# ------------------------------------------------------------------
class AllianceBot(commands.Bot):
    async def setup_hook(self):
        # runs once (unlike on_ready, which can fire on every reconnect)
        self.add_view(PanelView())
        now = datetime.now(timezone.utc)
        for e in events:
            if datetime.fromisoformat(e["utc_iso"]) > now:
                self.add_view(RSVPView(e["id"]))
        try:
            synced = await self.tree.sync()
            print(f"\u2705 {len(synced)} commands synced")
        except Exception as ex:
            print(f"Command sync error: {ex}")

    async def on_ready(self):
        print(f"\u2705 Bot online as {self.user}")


intents = discord.Intents.default()
bot = AllianceBot(command_prefix="!", intents=intents)


@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        msg = "\u274C You need the **Manage Server** permission to use this command."
    else:
        print(f"Command error: {error!r}")
        msg = "\u274C Something went wrong. Please try again."
    if interaction.response.is_done():
        await interaction.followup.send(msg, ephemeral=True)
    else:
        await interaction.response.send_message(msg, ephemeral=True)


async def base_autocomplete(interaction: discord.Interaction, current: str):
    """Discord shows at most 25 suggestions: search by base name AND zone name."""
    q = current.lower().strip() if current else ""
    out = []
    for b in bases:
        hay = " ".join([
            b.get("nome_en", ""), b["nome"],
            b.get("localita_en", ""), b.get("localita", ""),
        ]).lower()
        if q in hay:
            label = b.get("nome_en") or b["nome"]
            out.append(app_commands.Choice(name=f"{label} \u2014 {zone_of(b)}"[:100], value=b["nome"][:100]))
    return out[:25]


async def time_autocomplete(interaction: discord.Interaction, current: str):
    """Suggest the capture times of the base already chosen in the same command."""
    base_name = getattr(interaction.namespace, "base", None)
    b = find_base(base_name) if base_name else None
    if not b:
        return []
    return [app_commands.Choice(name=t, value=t) for t in valid_times(b) if current in t][:25]


# ------------------------------------------------------------------
# SLASH COMMANDS
# ------------------------------------------------------------------
@bot.tree.command(name="panel", description="(Admin) Post the battle event panel (map menu) in this channel.")
@app_commands.checks.has_permissions(manage_guild=True)
async def panel_cmd(interaction: discord.Interaction):
    lines = [f"\U0001F5FA\uFE0F **{z}** \u2014 {len(bases_in_zone(z))} bases/forts" for z in zone_list()]
    embed = discord.Embed(
        title=f"\u2694\uFE0F Battle events \u2014 {ALLIANCE}",
        description="Pick a map below to create a battle event. Then choose the base and press **Create event**.\n\n" + "\n".join(lines),
        color=0xE74C3C,
    )
    embed.set_footer(text="Capture times in Europe/Zurich (CET/CEST)")
    await interaction.response.send_message(embed=embed, view=PanelView())


@bot.tree.command(name="battle", description="Create a battle event with menus: choose the map, then the base.")
async def battle_cmd(interaction: discord.Interaction):
    v = BuilderView()
    await interaction.response.send_message(embed=builder_embed(None, None), view=v, ephemeral=True)


@bot.tree.command(name="bases", description="List all selectable bases by zone, with capture times (Zurich).")
@app_commands.describe(location="Filter by zone (optional)")
async def bases_cmd(interaction: discord.Interaction, location: str = None):
    locs = sorted({zone_of(b) for b in bases})
    if location:
        locs = [l for l in locs if location.lower() in l.lower()]
        if not locs:
            all_locs = ", ".join(sorted({zone_of(b) for b in bases}))
            return await interaction.response.send_message(f"\u274C No zone found for '{location}'. Available zones: {all_locs}", ephemeral=True)
    lines = []
    for loc in locs:
        lines.append(f"**\U0001F4CD {loc}**")
        for b in bases:
            if zone_of(b) == loc:
                icon = "\U0001F3F0" if b["tipo"] == "base" else "\U0001F3D5\uFE0F"
                coord = f" \U0001F4CD`{b['coordinate']}`" if b.get("coordinate") else ""
                lines.append(f"{icon} `{base_display(b)}`{coord} \u2014 {fmt_times(b)}")
        lines.append("")
    text = "\n".join(lines)
    if len(text) > 4000:  # embed description limit is 4096
        text = text[:4000].rsplit("\n", 1)[0] + "\n*... list truncated, filter by zone with the `location` option.*"
    embed = discord.Embed(title=f"\U0001F5FA\uFE0F Selectable Bases \u2014 {ALLIANCE}", description=text, color=0x2ECC71)
    embed.set_footer(text="All times in Europe/Zurich (CET/CEST). \U0001F3F0 = Base, \U0001F3D5\uFE0F = Fort")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="base", description="Details for a specific base, including its capture times (Zurich).")
@app_commands.describe(name="Base name (English or Russian)")
@app_commands.autocomplete(name=base_autocomplete)
async def base_cmd(interaction: discord.Interaction, name: str):
    b = find_base(name)
    if not b:
        sample = "\n".join(f"`{base_display(x)}`" for x in bases[:15])
        return await interaction.response.send_message(f"\u274C Base not found. Some available bases:\n{sample}\n... use `/bases` for the full list.", ephemeral=True)
    kind = "\U0001F3F0 Base" if b["tipo"] == "base" else "\U0001F3D5\uFE0F Fort"
    embed = discord.Embed(title=f"{kind} \u2014 {base_display(b)}", color=0x3498DB)
    embed.add_field(name="Zone", value=f"{b.get('localita_en', b['localita'])} ({b['localita']})", inline=False)
    if b.get("coordinate"):
        embed.add_field(name="\U0001F4CD Map square", value=f"`{b['coordinate']}`", inline=True)
    embed.add_field(name="Capture times (Zurich)", value=fmt_times(b), inline=False)
    embed.set_footer(text="Create an event for this base with /battle or /event")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="event", description="Quick event creation. The time comes from the base's capture schedule.")
@app_commands.describe(
    base="Base for the event (autocomplete: type the base or zone name)",
    date="Optional: dd/mm/yyyy (time from the base schedule) or dd/mm/yyyy hh:mm. Empty = next capture",
    time="Optional: one of the base's capture times (useful when the base has several)",
    description="Battle details (optional)",
)
@app_commands.autocomplete(base=base_autocomplete, time=time_autocomplete)
async def event_cmd(interaction: discord.Interaction, base: str, date: str = None, time: str = None, description: str = None):
    b = find_base(base)
    if not b:
        return await interaction.response.send_message("\u274C Invalid base. Use `/event` and pick one from the autocomplete.", ephemeral=True)
    dt_zur, err = resolve_datetime(b, date, time)
    if err:
        return await interaction.response.send_message(err, ephemeral=True)
    ev = new_event(b, dt_zur, description, interaction.user)
    await interaction.response.send_message(embed=event_embed(ev, b), view=RSVPView(ev["id"]))


@bot.tree.command(name="events", description="Show upcoming alliance battle events.")
async def events_cmd(interaction: discord.Interaction):
    now = datetime.now(timezone.utc)
    upcoming = sorted([e for e in events if datetime.fromisoformat(e["utc_iso"]) > now], key=lambda e: e["utc_iso"])
    if not upcoming:
        return await interaction.response.send_message("\U0001F4ED No upcoming events. Create one with `/battle`!", ephemeral=True)
    lines = []
    for e in upcoming[:15]:
        b = find_base(e["base"])
        dt_zur = datetime.fromisoformat(e["utc_iso"]).astimezone(ZURICH)
        coord = f" \U0001F4CD`{b['coordinate']}`" if b and b.get("coordinate") else ""
        lines.append(f"\u2694\uFE0F **{base_display(b) if b else e['base']}**{coord} \u2014 {dt_zur.strftime('%d/%m %H:%M')} (Zurich) \u2022 \u2705 {len(e['attending'])} attending \u2022 ID `{e['id']}`")
    embed = discord.Embed(title=f"\U0001F4C5 Events \u2014 {ALLIANCE}", description="\n".join(lines), color=0x9B59B6)
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="cancel", description="(Admin) Cancel an existing event.")
@app_commands.describe(event_id="Event ID (shown in the embed footer or in /events)")
@app_commands.checks.has_permissions(manage_guild=True)
async def cancel_cmd(interaction: discord.Interaction, event_id: int):
    global events
    before = len(events)
    events = [e for e in events if e["id"] != event_id]
    if len(events) == before:
        return await interaction.response.send_message("\u274C Event not found.", ephemeral=True)
    save_json(EVENTS_FILE, events)
    await interaction.response.send_message(f"\U0001F5D1\uFE0F Event {event_id} cancelled.")


@bot.tree.command(name="settimes", description="(Admin) Set the capture times of a base (Zurich timezone).")
@app_commands.describe(base="Base (autocomplete)", times="Times separated by commas, e.g. 08:00, 12:00, 18:00")
@app_commands.autocomplete(base=base_autocomplete)
@app_commands.checks.has_permissions(manage_guild=True)
async def settimes_cmd(interaction: discord.Interaction, base: str, times: str):
    b = find_base(base)
    if not b:
        return await interaction.response.send_message("\u274C Base not found.", ephemeral=True)
    parsed = []
    for t in re.split(r"[,;]\s*", times):
        t = t.strip()
        mt = re.match(r"^(\d{1,2}):(\d{2})$", t)
        if mt and int(mt.group(1)) < 24 and int(mt.group(2)) < 60:
            parsed.append(f"{int(mt.group(1)):02d}:{mt.group(2)}")
    if not parsed:
        return await interaction.response.send_message("\u274C Invalid times format. Example: `08:00, 12:00, 18:00, 22:00`", ephemeral=True)
    b["orari_zurigo"] = sorted(set(parsed))
    save_json(BASES_FILE, bases)
    await interaction.response.send_message(f"\u2705 Capture times for **{base_display(b)}** updated (Zurich): " + ", ".join(f"`{t}`" for t in b["orari_zurigo"]))


# ------------------------------------------------------------------
# STARTUP
# ------------------------------------------------------------------
if __name__ == "__main__":
    if TOKEN == "PUT_YOUR_TOKEN_HERE":
        print("\u26A0\uFE0F Set the token: DISCORD_TOKEN environment variable or edit TOKEN in bot.py")
    bot.run(TOKEN)
