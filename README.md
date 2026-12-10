# CZEBURASKA Bot — Stay Out Alliance Discord Bot

A Discord bot for the **CZEBURASKA** alliance of the MMO [Stay Out](https://store.steampowered.com/app/1180380/Stay_Out/).

It helps the alliance organize base captures and battles:

- 📋 **Base list** — all selectable bases/forts (data from the [so-wiki.ru](https://so-wiki.ru) community wiki)
- 🕐 **Capture schedules in Zurich time** (Europe/Zurich, CET/CEST handled automatically)
- ⚔️ **Battle events** — members create events for a chosen base and RSVP with buttons (✅ Attending / ❓ Maybe / ❌ Can't make it)

## 📁 Files

| File | Description |
|---|---|
| `bot.py` | The bot (discord.py 2.x, slash commands) |
| `bases.json` | Base/fort database with schedules (editable) |
| `events.json` | Saved events (created automatically at runtime) |
| `requirements.txt` | Dependencies |

## ⚙️ Setup

1. Install Python 3.9+, then: `pip install -r requirements.txt`
2. Create an application at https://discord.com/developers/applications → **Bot** tab → copy the **Token**
3. Invite the bot with (replace `CLIENT_ID`):
   `https://discord.com/api/oauth2/authorize?client_id=CLIENT_ID&permissions=2748779648&scope=bot%20applications.commands`
4. Run it: set the `DISCORD_TOKEN` environment variable (or edit `TOKEN` in `bot.py`), then `python bot.py`

## 💬 Commands

| Command | Who | Description |
|---|---|---|
| `/bases [location]` | everyone | List all bases by zone with capture times (Zurich) |
| `/base <name>` | everyone | Details of a base + its capture schedule |
| `/event <base> <date> <description>` | everyone | Create a battle event, e.g. `/event base: DPU-7 date: 25/12/2026 20:30` — time is in **Zurich**; posts an embed with RSVP buttons |
| `/events` | everyone | Upcoming events |
| `/cancel <id>` | admin | Cancel an event (requires *Manage Server*) |
| `/settimes <base> <times>` | admin | Update a base's capture times, e.g. `/settimes base: DPU-7 times: 08:00, 14:00, 20:00` |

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

`coordinate` is optional — omit it (or set `null`) if unknown.

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Ideas welcome: real capture schedules, more zones, ping roles, recurring events, web dashboard...

## 📜 License

MIT — see [LICENSE](LICENSE).
