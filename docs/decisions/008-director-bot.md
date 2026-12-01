# 008 — Its own Telegram bot for reports and proposals

Status: accepted (2026-12-01)
## Context
Spec F8: reports and proposals with "так / ні", voice answers.
## Decision
A new bot "режисер" on his machine (systemd user service, long polling), built on the
brain package's Telegram client and voice transcription. Owner only. A proposal stays open
7 days; no answer means no.
## Why
The brain bot is for his words, Hivewood's for its episodes (brain ADR 006: project bots
stay about their projects). Reusing the client keeps the code small.
## Alternatives
Send through the brain bot: mixes words with business. Hivewood's bot: the director serves
more than Hivewood.
## Consequences
One BotFather step for him, token into `.env`.
