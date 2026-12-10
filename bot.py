"""
CZEBURASKA Alliance Bot - Stay Out
Base management, capture schedules (Zurich timezone) and battle events with RSVP.

Requirements: Python 3.9+, discord.py >= 2.0
Install: pip install -r requirements.txt
Run: set DISCORD_TOKEN environment variable, then: python bot.py
"""

import json
import os
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands

# ------------------------------------------------------------------
# CONFIG
# ------------------------------------------------------------------
TOKEN = os.environ.get("DISCORD_TOKEN", "PUT_YOUR_TOKEN_HERE")
ZURICH = ZoneInfo("Europe/Zurich")   # required timezone (CET/CEST handled automatically)
BASES_FILE = "bases.json"
EVENTS_FILE = "events.json"
ALLIANCE = "CZEBURASKA"

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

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
events = load_json(EVENTS_FILE, [])  # each event: {id, base, utc_iso, desc, author_id, attending:[], maybe:[], absent:[]}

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

def event_embed(ev, b):
    dt_utc = datetime.fromisoformat(ev["utc_iso"])
    dt_zur = dt_utc.astimezone(ZURICH)
    kind = "\U0001F3F0 Base" if b["tipo"] == "base" else "\U0001F3D5\uFE0F Fort"
    e = discord.Embed(
        title=f"\u2694\uFE0F Battle Event \u2014 {base_display(b)}",
        description=(
            f"**Alliance:** {ALLIANCE}\n"
            f"**Zone:** {b.get('localita_en', b['localita'])} ({b['localita']})\n"
            f"**Type:** {kind}\n"
            f"**When (Zurich):** {dt_zur.strftime('%A %d/%m/%Y %H:%M')} (Europe/Zurich)\n\n"
            f"{ev['desc'] or '*No description*'}"
        ),
        color=0xE74C3C if b["tipo"] == "base" else 0xE67E22,
    )
    e.add_field(name=f"\u2705 Attending ({len(ev['attending'])})", value="\n".join(f"<@{i}>" for i in ev["attending"]) or "\u2014", inline=False)
    e.add_field(name=f"\u2753 Maybe ({len(ev['maybe'])})", value="\n".join(f"<@{i}>" for i in ev["maybe"]) or "\u2014", inline=False)
    e.add_field(name=f"\u274C Can't make it ({len(ev['absent'])})", value="\n".join(f"<@{i}>" for i in ev["absent"]) or "\u2014", inline=False)
    e.set_footer(text=f"Created by <@{ev['author_id']}> | Event ID {ev['id']}")
    return e

# ------------------------------------------------------------------
# RSVP BUTTONS (persistent view)
# ------------------------------------------------------------------
class RSVPView(discord.ui.View):
    def __init__(self, event_id: int):
        super().__init__(timeout=None)
        self.event_id = event_id

    async def _handle(self, interaction: discord.Interaction, status: str):
        ev = next((e for e in events if e["id"] == self.event_id), None)
        if not ev:
            return await interaction.response.send_message("\u274C Event not found.", ephemeral=True)
        uid = interaction.user.id
        for key in ("attending", "maybe", "absent"):
            if uid in ev[key]:
                ev[key].remove(uid)
        ev[status].append(uid)
        save_json(EVENTS_FILE, events)
        b = find_base(ev["base"])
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
# SLASH COMMANDS
# ------------------------------------------------------------------
@bot.tree.command(name="bases", description="List all selectable bases by zone, with capture times (Zurich).")
@app_commands.describe(location="Filter by zone (optional)")
async def bases_cmd(interaction: discord.Interaction, location: str = None):
    locs = sorted({b.get("localita_en", b["localita"]) for b in bases})
    if location:
        locs = [l for l in locs if location.lower() in l.lower()]
        if not locs:
            all_locs = ", ".join(sorted({b.get("localita_en", b["localita"]) for b in bases}))
            return await interaction.response.send_message(f"\u274C No zone found for '{location}'. Available zones: {all_locs}", ephemeral=True)
    lines = []
    for loc in locs:
        lines.append(f"**\U0001F4CD {loc}**")
        for b in bases:
            if b.get("localita_en", b["localita"]) == loc:
                icon = "\U0001F3F0" if b["tipo"] == "base" else "\U0001F3D5\uFE0F"
                coord = f" \U0001F4CD`{b['coordinate']}`" if b.get("coordinate") else ""
                lines.append(f"{icon} `{base_display(b)}`{coord} \u2014 {fmt_times(b)}")
        lines.append("")
    embed = discord.Embed(title=f"\U0001F5FA\uFE0F Selectable Bases \u2014 {ALLIANCE}", description="\n".join(lines), color=0x2ECC71)
    embed.set_footer(text="All times in Europe/Zurich (CET/CEST). \U0001F3F0 = Base, \U0001F3D5\uFE0F = Fort")
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="base", description="Details for a specific base, including its capture times (Zurich).")
@app_commands.describe(name="Base name (English or Russian)")
async def base_cmd(interaction: discord.Interaction, name: str):
    b = find_base(name)
    if not b:
        sample = "\n".join(f"`{base_display(x)}`" for x in bases[:15])
        return await interaction.response.send_message(f"\u274C Base not found. Some available bases:\n{sample}\n... use `/bases` for the full list.", ephemeral=True)
    kind = "\U0001F3F0 Base" if b["tipo"] == "base" else "\U0001F3D5\uFE0F Fort"
    embed = discord.Embed(title=f"{kind} \u2014 {base_display(b)}", color=0x3498DB)
    embed.add_field(name="Zone", value=f"{b.get('localita_en', b['localita'])} ({b['localita']})", inline=False)
    if b.get("coordinate"):
        embed.add_field(name="Coordinates", value=f"`{b['coordinate']}`", inline=True)
    embed.add_field(name="Capture times (Zurich)", value=fmt_times(b), inline=False)
    embed.set_footer(text="Create an event for this base with /event")
    await interaction.response.send_message(embed=embed)

async def base_autocomplete(ctx: app_commands.AutocompleteContext):
    q = ctx.input_text.lower() if ctx.input_text else ""
    out = []
    for b in bases:
        hay = f"{b.get('nome_en','')} {b['nome']}".lower()
        if q in hay:
            label = b.get("nome_en") or b["nome"]
            out.append(app_commands.Choice(name=label[:100], value=b["nome"]))
    return out[:25]

@bot.tree.command(name="event", description="Create a battle event for a base; members can RSVP with buttons.")
@app_commands.describe(
    base="Base for the event (autocomplete)",
    date="Date and time in ZURICH timezone, e.g: 25/12/2026 20:30",
    description="Battle details (optional)",
)
@app_commands.autocomplete(base=base_autocomplete)
async def event_cmd(interaction: discord.Interaction, base: str, date: str, description: str = None):
    b = find_base(base)
    if not b:
        return await interaction.response.send_message("\u274C Invalid base. Use `/event` and pick one from the autocomplete.", ephemeral=True)
    m = re.match(r"^\s*(\d{1,2})[/.](\d{1,2})[/.](\d{4})\s+(\d{1,2}):(\d{2})\s*$", date)
    if not m:
        return await interaction.response.send_message("\u274C Invalid date format. Use: `dd/mm/yyyy hh:mm` (e.g: `25/12/2026 20:30`) \u2014 time is in **Zurich** timezone.", ephemeral=True)
    d, mo, y, hh, mm = map(int, m.groups())
    try:
        dt_zur = datetime(y, mo, d, hh, mm, tzinfo=ZURICH)
    except ValueError:
        return await interaction.response.send_message("\u274C That date/time does not exist. Please check your input.", ephemeral=True)
    if dt_zur < datetime.now(ZURICH):
        return await interaction.response.send_message("\u274C The event is in the past!", ephemeral=True)
    ev = {
        "id": int(dt_zur.timestamp()),
        "base": b["nome"],
        "utc_iso": dt_zur.astimezone(timezone.utc).isoformat(),
        "desc": description or "",
        "author_id": interaction.user.id,
        "attending": [], "maybe": [], "absent": [],
    }
    events.append(ev)
    save_json(EVENTS_FILE, events)
    await interaction.response.send_message(embed=event_embed(ev, b), view=RSVPView(ev["id"]))

@bot.tree.command(name="events", description="Show upcoming alliance battle events.")
async def events_cmd(interaction: discord.Interaction):
    now = datetime.now(timezone.utc)
    upcoming = sorted([e for e in events if datetime.fromisoformat(e["utc_iso"]) > now], key=lambda e: e["utc_iso"])
    if not upcoming:
        return await interaction.response.send_message("\U0001F4ED No upcoming events. Create one with `/event`!", ephemeral=True)
    lines = []
    for e in upcoming[:15]:
        b = find_base(e["base"])
        dt_zur = datetime.fromisoformat(e["utc_iso"]).astimezone(ZURICH)
        lines.append(f"\u2694\uFE0F **{base_display(b) if b else e['base']}** \u2014 {dt_zur.strftime('%d/%m %H:%M')} (Zurich) \u2022 \u2705 {len(e['attending'])} attending")
    embed = discord.Embed(title=f"\U0001F4C5 Events \u2014 {ALLIANCE}", description="\n".join(lines), color=0x9B59B6)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="cancel", description="(Admin) Cancel an existing event.")
@app_commands.describe(event_id="Event ID (shown in the embed footer)")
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
@app_commands.checks.has_permissions(manage_guild=True)
async def settimes_cmd(interaction: discord.Interaction, base: str, times: str):
    b = find_base(base)
    if not b:
        return await interaction.response.send_message("\u274C Base not found.", ephemeral=True)
    parsed = [t.strip() for t in re.split(r"[,;]\s*", times) if re.match(r"^\d{1,2}:\d{2}$", t.strip())]
    if not parsed:
        return await interaction.response.send_message("\u274C Invalid times format. Example: `08:00, 12:00, 18:00, 22:00`", ephemeral=True)
    b["orari_zurigo"] = sorted(parsed)
    save_json(BASES_FILE, bases)
    await interaction.response.send_message(f"\u2705 Capture times for **{base_display(b)}** updated (Zurich): " + ", ".join(f"`{t}`" for t in b["orari_zurigo"]))

# ------------------------------------------------------------------
# STARTUP
# ------------------------------------------------------------------
@bot.event
async def on_ready():
    # re-register persistent views for existing events (buttons keep working after restart)
    for e in events:
        bot.add_view(RSVPView(e["id"]))
    try:
        synced = await bot.tree.sync()
        print(f"\u2705 Bot online as {bot.user} \u2014 {len(synced)} commands synced")
    except Exception as ex:
        print(f"Command sync error: {ex}")

if __name__ == "__main__":
    if TOKEN == "PUT_YOUR_TOKEN_HERE":
        print("\u26A0\uFE0F Set the token: DISCORD_TOKEN environment variable or edit TOKEN in bot.py")
    bot.run(TOKEN)
