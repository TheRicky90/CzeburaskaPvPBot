# Contributing to the CZEBURASKA Bot 🤝

Thanks for helping improve the alliance bot!

## How to contribute

1. Fork the repository
2. Create a branch: `git checkout -b feature/my-improvement`
3. Make your changes and test locally (`python bot.py` with a test server token)
4. Open a Pull Request describing what you changed and why

## Ideas / TODO

- [ ] **Real capture schedules** — the official table on so-wiki.ru ("Расписание захватов") is rendered dynamically; anyone who can extract the real times for each base is very welcome to submit them (via `/settimes` data or a PR updating `bases.json`)
- [ ] Add more zones (City N, Prison, North Island, Airport...)
- [ ] Add map `coordinate` for bases/forts that don't have one yet (e.g. Radiance Mountain East/West, Station)
- [ ] Ping role when an event is created or X minutes before it starts
- [ ] Recurring events (weekly capture rotations)
- [ ] `/who` command to see who is attending which events
- [ ] Web dashboard for schedules
- [ ] Multi-language support (IT/EN/RU)

## Code style

- Keep it simple: discord.py 2.x, slash commands only
- All user-facing strings in **English**
- Test with a real Discord server before submitting

## Reporting bugs

Open an issue with: what you did, what happened, what you expected, and your Python/discord.py versions.
