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
Voice answers need the command `tinyasr` and its models: the two installs in the brain's
`docs/bot.md` (`BRAIN_TINYASR`, `BRAIN_TINYASR_MODELS` override).

## Daily learning (T13, T21)

```sh
ln -sf ~/.local/share/director/deploy/director-learn.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now director-learn.timer
systemctl --user list-timers director-learn.timer
systemctl --user start director-learn.service   # a run now, by hand
journalctl --user -u director-learn -n 50
```

Every day at 09:15. `director learn` runs the round of its own work (T22: the last 7 days of
`direct`, logged in `~/.local/state/director/work.jsonl`, plans kept 30 days in `plans/`), the
numbers round, then the web round (at most 2
lessons, not on a topic of the last 7 days), in the live clone (clean `main` or refused). On
Mondays it sends the week through the director bot (token as above): kept, dropped, rolled
back, the numbers' progress a style, the days a round broke. On other days it sends only when
a lesson was kept or rolled back; a quiet day writes only to the journal. Each run is a line in
`.git/director/days.jsonl`. A round that
fails is named in the message and the other still runs; exit 2 then. Full reports:
`~/.local/share/director/.git/director/reports/`. `--no-send` prints the message only.
