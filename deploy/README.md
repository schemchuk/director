# Deploy

User services on his machine, run from the live clone `~/.local/share/director` (ADR 005).

## Director bot (T12)

```sh
mkdir -p ~/.config/director
install -m 600 /dev/null ~/.config/director/env   # then put BRAIN_BOT_TOKEN=..., BRAIN_CHAT_ID=...
ln -sf ~/.local/share/director/deploy/director-bot.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now director-bot
journalctl --user -u director-bot -f
```

State (proposals, poll offset): `~/.local/state/director/` (`DIRECTOR_STATE`).
Send from anywhere: `director send report <file>`, `director send proposal --title T <file>`,
`director bot proposals [id]` (exit 0 yes, 1 no or expired, 4 open).
Voice answers need whisper (`~/.local/bin/whisper`, `BRAIN_WHISPER` overrides).
