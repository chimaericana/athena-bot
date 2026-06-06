#!/usr/bin/env python3
"""
Athena Discord Bot — Agent-Enabled Communication Hub
Cloud-deployable via Railway/Render using OpenRouter API.

Env vars:
    DISCORD_BOT_TOKEN     Discord bot token
    OPENROUTER_API_KEY    OpenRouter API key
    DISCORD_GUILD_ID      (optional) Guild ID for fast command sync
"""

import asyncio
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import discord
from discord import app_commands

from agent_engine import AGENT_REGISTRY, call_agent, get_branding, route_message

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [BOT] %(levelname)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("athena.discord")

CONFIG_PATH = Path(__file__).parent / "config.json"
CONFIG = json.load(open(CONFIG_PATH)) if CONFIG_PATH.exists() else {}


class AthenaBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.guilds = True
        intents.members = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self._setup_commands()
        self.health_status = "healthy"
        self.uptime = datetime.now(timezone.utc)
        self.message_count = 0
        self.agent_invocations = 0
        self.api_key = os.environ.get("OPENROUTER_API_KEY", "")
        self.discord_token = os.environ.get("DISCORD_BOT_TOKEN", "")
        self.guild_id = os.environ.get("DISCORD_GUILD_ID", "")

    def _setup_commands(self):
        @self.tree.command(name="status", description="Check system status")
        async def status_cmd(interaction: discord.Interaction):
            uptime = datetime.now(timezone.utc) - self.uptime
            color = discord.Color.green() if self.health_status == "healthy" else discord.Color.red()
            embed = discord.Embed(title="⚡ Athena System Status", color=color)
            embed.add_field(name="Status", value=self.health_status.capitalize(), inline=True)
            embed.add_field(name="Messages Sent", value=str(self.message_count), inline=True)
            embed.add_field(name="Agent Invocations", value=str(self.agent_invocations), inline=True)
            embed.add_field(name="Uptime", value=str(uptime).split(".")[0], inline=True)
            embed.set_footer(text=f"Checked: {datetime.now(timezone.utc).strftime('%H:%M:%S UTC')}")
            await interaction.response.send_message(embed=embed)

        @self.tree.command(name="agents", description="List available agents")
        async def agents_cmd(interaction: discord.Interaction):
            embed = discord.Embed(title="🤖 Athena Agent Team",
                                  description="Use trigger words or talk directly.",
                                  color=0x2ECC71)
            for aid, info in AGENT_REGISTRY.items():
                embed.add_field(name=f"{info['emoji']} {info['name']}",
                                value=f"`/{aid} <message>`", inline=False)
            await interaction.response.send_message(embed=embed)

        @self.tree.command(name="help", description="Show available commands")
        async def help_cmd(interaction: discord.Interaction):
            embed = discord.Embed(
                title="⚡ Athena Communication Bot",
                description=("**System:** `/status` `/agents` `/help`\n\n"
                             "**Agents:**\n"
                             "`/nexus` — Route & coordinate\n"
                             "`/press` — Draft PR content\n"
                             "`/echo` — Social media tasks\n"
                             "`/shield` — Crisis response\n"
                             "`/signal` — Media relations\n\n"
                             "**Or @mention me!**"),
                color=discord.Color.blue(),
            )
            await interaction.response.send_message(embed=embed)

        for aid, info in AGENT_REGISTRY.items():
            def make_handler(agent_id):
                async def handler(interaction: discord.Interaction, message: str):
                    await self._handle_agent_command(interaction, agent_id, message)
                return handler
            self.tree.command(name=aid, description=f"{info['emoji']} Message {info['name']}")(make_handler(aid))

    async def _handle_agent_command(self, interaction: discord.Interaction, agent_id: str, message: str):
        if not self.api_key:
            await interaction.response.send_message("⚠️ OPENROUTER_API_KEY not set.", ephemeral=True)
            return
        branding = get_branding(agent_id)
        self.agent_invocations += 1
        await interaction.response.send_message(
            f"{branding['emoji']} **{branding['name']}** received your message. Thinking..."
        )
        result = await call_agent(agent_id, message, self.api_key, CONFIG, timeout=90)
        await self._send_result(interaction, result, followup=True)

    async def _send_result(self, interaction, result: dict, followup: bool = False):
        branding = result["branding"]
        output = result.get("output", "")
        model = result.get("model", "unknown")
        tried = result.get("tried", [])
        send = (interaction.followup.send if followup else interaction.channel.send)

        if output:
            chunks = [output[i:i+1900] for i in range(0, len(output), 1900)]
            for i, chunk in enumerate(chunks):
                embed = discord.Embed(description=chunk, color=branding["color"])
                embed.set_footer(text=f"{branding['footer']} · Model: {model}")
                await send(embed=embed)
        else:
            await send(f"⚠️ **{result['agent_name']}** couldn't respond.\n"
                      f"Tried: `{', '.join(tried)}`\nError: `{str(result.get('error', 'unknown'))[:200]}`")

    async def setup_hook(self):
        if self.guild_id:
            guild = discord.Object(id=int(self.guild_id))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            logger.info(f"Commands synced to guild {self.guild_id}")
        else:
            await self.tree.sync()
            logger.info("Commands synced globally")

    async def on_ready(self):
        logger.info(f"Connected as {self.user} (ID: {self.user.id})")
        logger.info(f"Guilds: {len(self.guilds)}")
        ch_cfg = CONFIG.get("discord", {}).get("channels", {})
        general_id = ch_cfg.get("general")
        if general_id and general_id not in ("GENERAL_CHANNEL_ID", ""):
            try:
                channel = self.get_channel(int(general_id)) or await self.fetch_channel(int(general_id))
                agents = ", ".join(f"{i['emoji']} {i['name']}" for i in AGENT_REGISTRY.values())
                await channel.send(f"⚡ **Athena online** — Agents: {agents}")
            except (ValueError, TypeError, Exception):
                pass

    async def on_message(self, message):
        if message.author == self.user or not self.user.mentioned_in(message):
            return
        if not self.api_key:
            await message.channel.send("⚠️ OPENROUTER_API_KEY not set.")
            return

        content = message.content.replace(self.user.mention, "").strip()
        if not content or content.lower() in ("hi", "hello", "hey", "ping"):
            agents = "\n".join(f"• `/{a}` — {i['name']}" for a, i in AGENT_REGISTRY.items())
            await message.channel.send(f"⚡ I'm here!\n{agents}")
            return

        agent_id = route_message(content)
        branding = get_branding(agent_id)
        self.agent_invocations += 1
        thinking = await message.channel.send(f"{branding['emoji']} **{branding['name']}** is thinking...")

        user_message = content
        for trigger in list(AGENT_REGISTRY.keys()) + ["/", "@"]:
            if user_message.lower().startswith(trigger):
                user_message = user_message[len(trigger):].strip()
                break

        result = await call_agent(agent_id, user_message or content, self.api_key, CONFIG, timeout=90)
        try:
            await thinking.delete()
        except Exception:
            pass

        if result.get("output"):
            output = result["output"]
            model = result.get("model", "unknown")
            chunks = [output[i:i+1900] for i in range(0, len(output), 1900)]
            for i, chunk in enumerate(chunks):
                embed = discord.Embed(description=chunk, color=branding["color"])
                embed.set_footer(text=f"{branding['footer']} · Model: {model}")
                await message.channel.send(embed=embed)
        else:
            tried = ", ".join(result.get("tried", []))
            await message.channel.send(
                f"⚠️ **{result['agent_name']}** couldn't respond.\nTried: `{tried}`\n"
                f"Error: `{str(result.get('error', 'unknown'))[:200]}`"
            )

    async def send_notification(self, category: str, title: str, body: str, urgency: str = "info"):
        ch_cfg = CONFIG.get("discord", {}).get("channels", {})
        channel_id = ch_cfg.get(category, ch_cfg.get("general"))
        if not channel_id or channel_id in ("GENERAL_CHANNEL_ID", ""):
            return
        try:
            channel = self.get_channel(int(channel_id)) or await self.fetch_channel(int(channel_id))
            colors = {"urgent": discord.Color.red(), "alert": discord.Color.orange(),
                      "info": discord.Color.blue(), "digest": discord.Color.green()}
            emojis = {"urgent": "🚨", "alert": "⚠️", "info": "ℹ️", "digest": "📊"}
            embed = discord.Embed(title=f"{emojis.get(urgency, '📢')} {title}", description=body,
                                  color=colors.get(urgency, discord.Color.blue()),
                                  timestamp=datetime.now(timezone.utc))
            embed.set_footer(text=f"{category} · {urgency}")
            await channel.send(embed=embed)
            self.message_count += 1
        except Exception as e:
            logger.error(f"Notification failed: {e}")


async def main():
    if not os.environ.get("DISCORD_BOT_TOKEN"):
        logger.error("DISCORD_BOT_TOKEN not set"); sys.exit(1)
    if not os.environ.get("OPENROUTER_API_KEY"):
        logger.error("OPENROUTER_API_KEY not set"); sys.exit(1)

    bot = AthenaBot()
    try:
        await bot.start(bot.discord_token)
    except KeyboardInterrupt:
        logger.info("Stopped")
    except Exception as e:
        logger.error(f"Fatal: {e}"); sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
