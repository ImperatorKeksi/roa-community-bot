"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/counting.py
BESCHREIBUNG:   Zahlenspiel für den Textkanal #zahlenspiel.
                - User zählen der Reihe nach hoch (1, 2, 3...)
                - Bot reagiert mit ✅ auf jede richtige Zahl
                - Verhindert Doppelzählung durch denselben User
                - Reagiert mit ❌ bei Fehlern, meldet Highscore und resettet auf 1
                - Speichert Allzeit-Highscore in der SQLite-Datenbank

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
from typing import Optional

from config import COLOR_SUCCESS, COLOR_DANGER, COLOR_PRIMARY, DEV_FOOTER
from database.db import Database

logger = logging.getLogger("roa.counting")


class Counting(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db
        self._counting_channels: dict[int, Optional[int]] = {}

    async def _get_counting_channel_id(self, guild_id: int) -> Optional[int]:
        if guild_id in self._counting_channels:
            return self._counting_channels[guild_id]
        cfg = await self.db.get_settings(guild_id)
        cid = cfg.get("counting_channel_id")
        self._counting_channels[guild_id] = cid
        return cid

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        # Eigene Nachrichten und Bots ignorieren
        if message.author.bot or not message.guild:
            return

        target_cid = await self._get_counting_channel_id(message.guild.id)
        if not target_cid or message.channel.id != target_cid:
            return

        cfg = await self.db.get_settings(message.guild.id)

        content = message.content.strip()

        # Versuche Zahl zu parsen
        try:
            num = int(content)
        except ValueError:
            # Keine Zahl -> optional ignorieren oder löschen (wir belassen es bei Ignorieren für Plaudern, oder löschen zur Sauberkeit)
            return

        current = cfg.get("counting_current", 0)
        expected = current + 1
        last_user_id = cfg.get("counting_last_user_id", 0)
        highscore = cfg.get("counting_highscore", 0)

        # 1. Fall: Derselbe User zählt zweimal hintereinander
        if message.author.id == last_user_id and current > 0:
            try:
                await message.add_reaction("❌")
            except Exception:
                pass

            new_highscore = max(highscore, current)
            await self.db.update_settings(
                message.guild.id,
                counting_current=0,
                counting_last_user_id=0,
                counting_highscore=new_highscore
            )

            embed = discord.Embed(
                title="❌ Kette unterbrochen!",
                description=(
                    f"{message.author.mention} hat zweimal hintereinander gezählt!\n"
                    f"Die Reihe endete bei **{current}**.\n"
                    f"🏆 **Highscore:** `{new_highscore}`\n\n"
                    f"👉 Die nächste Zahl ist wieder **1**!"
                ),
                color=COLOR_DANGER
            )
            embed.set_footer(text=f"ROA Zahlenspiel • {DEV_FOOTER}")
            await message.channel.send(embed=embed)
            return

        # 2. Fall: Falsche Zahl
        if num != expected:
            try:
                await message.add_reaction("❌")
            except Exception:
                pass

            new_highscore = max(highscore, current)
            await self.db.update_settings(
                message.guild.id,
                counting_current=0,
                counting_last_user_id=0,
                counting_highscore=new_highscore
            )

            embed = discord.Embed(
                title="❌ Falsche Zahl!",
                description=(
                    f"{message.author.mention} hat `{num}` geschrieben, erwartet war aber **{expected}**!\n"
                    f"Die Reihe endete bei **{current}**.\n"
                    f"🏆 **Highscore:** `{new_highscore}`\n\n"
                    f"👉 Die nächste Zahl ist wieder **1**!"
                ),
                color=COLOR_DANGER
            )
            embed.set_footer(text=f"ROA Zahlenspiel • {DEV_FOOTER}")
            await message.channel.send(embed=embed)
            return

        # 3. Fall: Zahl ist korrekt!
        try:
            await message.add_reaction("✅")
        except Exception as e:
            logger.warning(f"Konnte Häkchen-Reaktion nicht hinzufügen: {e}")

        new_current = expected
        new_highscore = max(highscore, new_current)

        # Meilenstein-Glückwunsch bei 50, 100, 250, 500, 1000 etc.
        if new_current in [50, 100, 250, 500, 1000, 2000, 5000]:
            try:
                await message.add_reaction("🎉")
            except Exception:
                pass

        await self.db.update_settings(
            message.guild.id,
            counting_current=new_current,
            counting_last_user_id=message.author.id,
            counting_highscore=new_highscore
        )

    counting_group = app_commands.Group(name="counting", description="Verwaltung des Zahlenspiels")

    @counting_group.command(name="setup", description="Richtet den Kanal für das Zahlenspiel ein")
    @app_commands.describe(channel="Der Textkanal für das Zahlenspiel (z. B. #zahlenspiel)")
    @app_commands.default_permissions(administrator=True)
    async def setup_counting(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await interaction.response.defer(ephemeral=True)

        await self.db.update_settings(
            interaction.guild_id,
            counting_channel_id=channel.id,
            counting_current=0,
            counting_last_user_id=0
        )
        self._counting_channels[interaction.guild_id] = channel.id

        embed = discord.Embed(
            title="🔢 Willkommen beim ROA-Zahlenspiel!",
            description=(
                "Die Regeln sind ganz einfach:\n"
                "1. Wir zählen der Reihe nach hoch: **1**, **2**, **3**...\n"
                "2. Der Bot reagiert mit einem ✅ Häkchen auf jede richtige Zahl.\n"
                "3. Eine Person darf **nicht zweimal hintereinander** zählen!\n"
                "4. Bei einem Fehler startet das Spiel wieder bei **1**.\n\n"
                "👉 Fange jetzt an und schreibe als Erster die **1**!"
            ),
            color=COLOR_SUCCESS
        )
        embed.set_footer(text=f"ROA Zahlenspiel • {DEV_FOOTER}")
        await channel.send(embed=embed)

        await interaction.followup.send(
            f"✅ Das Zahlenspiel wurde erfolgreich in {channel.mention} gestartet!",
            ephemeral=True
        )

    @counting_group.command(name="status", description="Zeigt den aktuellen Zählerstand und den Highscore an")
    async def counting_status(self, interaction: discord.Interaction):
        cfg = await self.db.get_settings(interaction.guild_id)
        current = cfg.get("counting_current", 0)
        highscore = cfg.get("counting_highscore", 0)
        channel_id = cfg.get("counting_channel_id")

        embed = discord.Embed(title="📊 Status des Zahlenspiels", color=COLOR_PRIMARY)
        if channel_id:
            embed.add_field(name="Kanal", value=f"<#{channel_id}>", inline=True)
        embed.add_field(name="Aktueller Zähler", value=f"**{current}** (Nächste: `{current + 1}`)", inline=True)
        embed.add_field(name="🏆 Bester Rekord", value=f"**{highscore}**", inline=True)
        embed.set_footer(text=f"ROA Zahlenspiel • {DEV_FOOTER}")

        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Counting(bot, db))
