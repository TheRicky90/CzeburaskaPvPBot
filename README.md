# CZEBURASKA Bot — Stay Out Alliance Discord Bot

A Discord bot for the **CZEBURASKA** alliance of the MMO [Stay Out](https://store.steampowered.com/app/1180380/Stay_Out/).

It helps the alliance organize base captures and battles:

- 📋 **Base list** — all selectable bases/forts (data from the [so-wiki.ru](https://so-wiki.ru) community wiki)
- 🕐 **Capture schedules in Zurich time** (Europe/Zurich, CET/CEST handled automatically)
- ⚔️ **Battle events** — members create events for a chosen base and RSVP with buttons (✅ Attending / ❓ Maybe / ❌ Can't make it)

## 📁 Files

| File               | Description                                                     |
| ------------------ | --------------------------------------------------------------- |
| `bot.py`           | The bot (discord.py 2.x, slash commands)                        |
| `bases.json`       | Base/fort database with schedules (editable)                    |
| `events.json`      | Saved events (created automatically at runtime, do not commit)  |
| `requirements.txt` | Dependencies (`discord.py`, `tzdata`)                           |

## ⚙️ Setup

1. Install Python 3.9+, then: `pip install -r requirements.txt`
   (`tzdata` is required on hosts that have no system timezone database, otherwise `Europe/Zurich` cannot be loaded.)
2. Create an application at [https://discord.com/developers/applications](https://discord.com/developers/applications) → **Bot** tab → copy the **Token**
3. Invite the bot with (replace `CLIENT_ID`):
   `https://discord.com/api/oauth2/authorize?client_id=CLIENT_ID&permissions=2748779648&scope=bot%20applications.commands`
4. Set the `DISCORD_TOKEN` environment variable, then run: `python bot.py`

> 🔒 **Never commit your token.** Keep `TOKEN` in `bot.py` as the placeholder and always use the `DISCORD_TOKEN` environment variable (on a hosting panel such as FadeHost, set it in the service's environment variables).

Slash commands are synced at startup and can take a few minutes to show up in Discord. If they don't appear, restart the Discord client (Ctrl+R).

## 💬 Commands

| Command                              | Who      | Description                                                                                                                            |
| ------------------------------------ | -------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| `/panel` | admin | Post a public panel with a **map menu** in the current channel (requires *Manage Server*) |
| `/battle` | everyone | Create a battle event with menus: choose the map, then the base (private wizard) |
| `/bases [location]`                  | everyone | List all bases by zone with capture times (Zurich). Use `location` to filter one zone                                                  |
| `/base <name>`                       | everyone | Details of a base + its capture schedule (name autocompletes, English or Russian)                                                      |
| `/event <base> [date] [time] [description]` | everyone | Quick event creation (typed). The time is **taken automatically from the base's capture schedule** in `bases.json` (see below). Posts an embed with RSVP buttons |
| `/events` | everyone | Upcoming events (up to 15) with their ID |
| `/cancel <id>`                       | admin    | Cancel an event by ID (requires *Manage Server*)                                                                                       |
| `/settimes <base> <times>`           | admin    | Update a base's capture times, e.g. `/settimes base: DPU-7 times: 08:00, 14:00, 20:00` (requires *Manage Server*, base autocompletes) |

### 🖱️ Graphical interface (menus)

1. An admin posts the panel once with `/panel` (for example in a dedicated `#battles` channel). The panel stays there and keeps working after bot restarts.
2. Anyone picks a **map** from the dropdown. A private message opens with a second dropdown listing the **bases and forts** of that map, each with its map square and capture times.
3. After choosing the base, the wizard shows the **map square** (e.g. `M8-1`) and the capture times. Then:
   - **✅ Create event** posts the event at the base's next capture time, or
   - **🗓️ Custom date / notes** opens a form with date, time and description.
4. The public event post shows the map square in large text, the Zurich time, **your local time** (Discord converts it automatically for every member) and the RSVP buttons.

`/battle` opens the same wizard without posting a panel.

### Notes on `/event`

- **Time comes from `bases.json`**, you don't type it:
  - `/event base: DPU-7` → next upcoming capture of that base
  - `/event base: DPU-7 date: 25/12/2026` → that day, at the base's capture time
  - `/event base: Fish Farm date: 25/12/2026 time: 16:00` → pick one time when a base has several (the `time` field autocompletes from the schedule)
  - `/event base: DPU-7 date: 25/12/2026 20:30` → full date and time typed by hand overrides the schedule
  - All times are **Zurich time**. Format: `dd/mm/yyyy` or `dd.mm.yyyy`.
- Pick the base from the **autocomplete** list; typing a name that does not exist returns "Invalid base".
- Events in the past, or at a local time that does not exist (the hour skipped by the daylight-saving change), are rejected.
- Each event gets a sequential **ID** (1, 2, 3...), shown in the embed footer and in `/events`. Use it with `/cancel`.
- Every member can change their answer at any time: clicking another button moves them to the new list.
- RSVP buttons keep working after a bot restart, because each event's buttons have their own unique ID. Events created with an older version of the bot (before this fix) should be cancelled and recreated.

### Notes on `/settimes`

Times are comma-separated, 24-hour format, Zurich time. Invalid values (e.g. `25:00`) are ignored; the rest are sorted and saved to `bases.json`.

## ⚠️ Note on capture times

The schedules in `bases.json` are **placeholders** (00:00, 06:00, 12:00, 18:00). The official "Расписание захватов" table on so-wiki.ru is rendered dynamically and could not be scraped automatically. **Contributions with the real schedule are very welcome** — update via `/settimes` (admin) or edit `bases.json` directly.

## 🗺️ Bases included (from so-wiki.ru)

- **Lubech Outskirts (Окрестности Любеча)**: 3 bases + 8 forts
- **Vesuvius (Везувий)**: 2 bases + 6 forts
- **Black Forest (Черный лес)**: 5 bases + 5 forts
- **Tunguska (Тунгуска)**: 2 bases
- **New Land South Island (Новая Земля о. Южный)**: 4 forts

Some bases also have a `coordinate` field (map square, e.g. `F4-1 (north)`); when present it is shown in `/base` and `/bases`.

To add more bases (e.g. City N, Prison, North Island), add an entry to `bases.json`:

```json
{"nome": "Название", "nome_en": "Base Name", "localita": "Локация", "localita_en": "Location", "tipo": "base", "coordinate": "F4-1 (north)", "orari_zurigo": ["08:00", "20:00"]}
```

`tipo` is `"base"` or `"fort"`. `coordinate` is optional — omit it (or set `null`) if unknown.

## 💾 Data persistence

The bot stores data in two local files: `bases.json` (including schedules changed with `/settimes`) and `events.json` (events and RSVPs). Make sure your hosting keeps these files between restarts; if the filesystem is reset on every deploy, schedules and events will be lost.

`events.json` contains Discord user IDs, so it should be listed in `.gitignore` and never pushed to the public repository:

```
events.json
.env
__pycache__/
```

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Ideas welcome: real capture schedules, more zones, ping roles, reminders before a battle, recurring events, web dashboard...

## 📜 License

MIT — see [LICENSE.json](LICENSE.json).
