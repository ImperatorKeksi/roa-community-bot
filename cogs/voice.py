"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/voice.py
BESCHREIBUNG:   Dynamic Voice / Join-to-Create Sprachkanäle ("Das Talk").
                - Erstellt automatisch einen temporären Talk beim Beitritt
                - Verschiebt den User direkt in seinen eigenen Kanal
                - Löscht den Kanal rückstandslos, sobald er leer ist
                - Bereinigt verwaiste Geisterkanäle beim Bot-Start

SERVER:         Republic of Aurek Community (Star Wars GAR Roleplay)
ENTWICKLER:     Imperator Keksi
DISCORD-ID:     660922908427812885
GITHUB-REPO:    https://github.com/ImperatorKeksi/roa-community-bot
LIZENZ:         Open-Source (MIT)
=============================================================================
"""

import discord
from discord.ext import commands
from discord import app_commands
import logging
import asyncio
from typing import Optional

from config import COLOR_SUCCESS, COLOR_PRIMARY
from database.db import Database

logger = logging.getLogger("roa.voice")


class Voice(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db

    async def cog_load(self):
        asyncio.create_task(self.cleanup_orphan_channels())

    async def cleanup_orphan_channels(self):
        """Bereinigt verwaiste temporäre Sprachkanäle nach einem Bot-Neustart"""
        try:
            await self.bot.wait_until_ready()
            records = await self.db.get_all_temp_voices()
            for rec in records:
                chan_id = rec["channel_id"]
                channel = self.bot.get_channel(chan_id)
                if not channel:
                    await self.db.remove_temp_voice(chan_id)
                elif len(channel.members) == 0:
                    try:
                        await channel.delete(reason="Bereinigung verwaister temporärer Sprachkanal nach Neustart.")
                    except Exception:
                        pass
                    await self.db.remove_temp_voice(chan_id)
        except Exception as e:
            logger.error(f"Fehler bei Bereinigung verwaister Voice-Kanäle: {e}")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        guild = member.guild
        cfg = await self.db.get_settings(guild.id)
        hub_channel_id = cfg.get("voice_hub_channel_id")
        category_id = cfg.get("voice_category_id")

        # 1. User betritt den Hub-Kanal ("➕ Kanal erstellen")
        if after.channel and hub_channel_id and after.channel.id == hub_channel_id:
            category = guild.get_channel(category_id) if category_id else after.channel.category

            channel_name = f"🔊 Talk von {member.display_name}"
            try:
                # Erstelle temporären Sprachkanal
                temp_channel = await guild.create_voice_channel(
                    name=channel_name,
                    category=category,
                    user_limit=0,
                    reason=f"Temporärer Talk für {member}"
                )

                # Verschiebe User in den neuen Kanal
                await member.move_to(temp_channel)

                # In DB vermerken
                await self.db.add_temp_voice(temp_channel.id, guild.id, member.id)
                logger.info(f"Temp-Voice {temp_channel.name} ({temp_channel.id}) für {member} erstellt.")
            except Exception as e:
                logger.error(f"Fehler beim Erstellen des temporären Voice-Kanals: {e}")

        # 2. User verlässt einen Kanal -> Prüfen ob temporärer Kanal leer ist
        if before.channel and before.channel != after.channel:
            temp_record = await self.db.get_temp_voice(before.channel.id)
            if temp_record:
                # Wenn keine Mitglieder mehr im Kanal sind
                if len(before.channel.members) == 0:
                    try:
                        await before.channel.delete(reason="Temporärer Talk ist leer.")
                        await self.db.remove_temp_voice(before.channel.id)
                        logger.info(f"Leerer Temp-Voice {before.channel.name} ({before.channel.id}) gelöscht.")
                    except Exception as e:
                        logger.error(f"Fehler beim Löschen des temporären Voice-Kanals: {e}")

    voice_group = app_commands.Group(name="voice", description="Verwaltung der temporären Voice-Kanäle")

    @voice_group.command(name="setup", description="Richtet den Join-to-Create Hub-Sprachkanal ein")
    @app_commands.describe(
        hub_channel="Der Sprachkanal, dem User beitreten, um einen eigenen Talk zu erstellen",
        category="Optionale Kategorie, in der die neuen Talks erstellt werden sollen"
    )
    @app_commands.default_permissions(administrator=True)
    async def setup_voice(
        self,
        interaction: discord.Interaction,
        hub_channel: discord.VoiceChannel,
        category: Optional[discord.CategoryChannel] = None
    ):
        await interaction.response.defer(ephemeral=True)

        cat_id = category.id if category else (hub_channel.category.id if hub_channel.category else None)

        await self.db.update_settings(
            interaction.guild_id,
            voice_hub_channel_id=hub_channel.id,
            voice_category_id=cat_id
        )

        cat_text = f" in der Kategorie `{category.name}`" if category else ""
        await interaction.followup.send(
            f"✅ **Dynamic Voice eingerichtet!**\n"
            f"Hub-Kanal: {hub_channel.mention}\n"
            f"Sobald ein User diesem Kanal beitritt, wird automatisch ein neuer Talk{cat_text} erstellt und beim Verlassen wieder gelöscht.",
            ephemeral=True
        )


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Voice(bot, db))
