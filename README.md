# ⚡ Athena Discord Bot

Agent-enabled Discord communication hub. Routes messages to specialized AI agents via OpenRouter.

## Deploy to Railway

1. Create a new GitHub repo (or use existing)
2. Railway → **New Project** → Deploy from GitHub repo
3. Add environment variables:
   - `DISCORD_BOT_TOKEN`
   - `OPENROUTER_API_KEY`
   - `DISCORD_GUILD_ID` (optional, for fast slash command sync)
4. Update `config.json` with your Discord channel IDs
5. Deploy!

## Agents

| ID | Name | Role | Emoji |
|----|------|------|-------|
| `nexus` | Metis | Communications Coordinator | 🎯 |
| `press` | Calliope | PR Specialist | 📰 |
| `echo` | Clio | Social Media Manager | 📣 |
| `shield` | Pallas | Crisis Communications | 🛡️ |
| `signal` | Iris | Media Relations | 📡 |

## Commands

- `/status` — System health
- `/agents` — List agents
- `/help` — All commands
- `/nexus <msg>` — Route & coordinate
- `/press <msg>` — Draft PR content
- `/echo <msg>` — Social media tasks
- `/shield <msg>` — Crisis response
- `/signal <msg>` — Media relations

Or just **@mention** the bot!
