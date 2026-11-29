"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/welcome.py
BESCHREIBUNG:   Willkommens- und Abschiedsnachrichten für neue Rekruten.
                - Pingt den beigetretenen/gegangenen User
                - Berechnet die Truppenstärke: Vorher ➔ Nachher
                - Bindet Server-Icon und individuelles User-Avatar-Bild ein
                - Vollständig über /welcome setup_join und setup_leave konfigurierbar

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
from datetime import datetime

from config import COLOR_SUCCESS, COLOR_DANGER, DEV_FOOTER
from database.db import Database

logger = logging.getLogger("roa.welcome")


class Welcome(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db

    def format_text(self, template: str, member: discord.Member, before_count: int, after_count: int) -> str:
        guild = member.guild
        return (
            template.replace("{user}", str(member))
            .replace("{mention}", member.mention)
            .replace("{name}", member.name)
            .replace("{server}", guild.name)
            .replace("{count}", str(after_count))
            .replace("{count_before}", str(before_count))
            .replace("{count_after}", str(after_count))
        )

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        guild = member.guild
        cfg = await self.db.get_settings(guild.id)
        if not cfg.get("welcome_enabled") or not cfg.get("welcome_channel_id"):
            return

        channel = guild.get_channel(cfg["welcome_channel_id"])
        if not channel:
            return

        # Mitgliederzahl vor und nach dem Beitritt berechnen
        count_after = guild.member_count or 1
        count_before = max(1, count_after - 1)

        custom_text = cfg.get("welcome_message")
        if custom_text:
            description_text = self.format_text(custom_text, member, count_before, count_after)
        else:
            description_text = (
                f"Willkommen {member.mention} auf **{guild.name}**!\n"
                f"Ein neuer Rekrut hat sich der Großen Armee der Republik angeschlossen.\n"
                f"Möge die Macht mit dir sein auf deinem Weg durch die Ränge!"
            )

        embed = discord.Embed(
            title="👋 Ein neuer Rekrut hat die Basis betreten!",
            description=description_text,
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )

        # Server-Bild als Author
        guild_icon_url = guild.icon.url if guild.icon else None
        embed.set_author(name=f"Republic of Aurek • {guild.name}", icon_url=guild_icon_url)

        # Detaillierte Felder
        embed.add_field(name="👤 Rekrut / Soldat", value=f"{member.mention} (`{member.name}`)", inline=True)
        embed.add_field(name="🆔 Discord-ID", value=f"`{member.id}`", inline=True)
        embed.add_field(name="📅 Account erstellt", value=f"<t:{int(member.created_at.timestamp())}:R>", inline=True)

        embed.add_field(name="👥 Mitglieder vorher", value=f"**{count_before}** Soldaten", inline=True)
        embed.add_field(name="📈 Neue Truppenstärke", value=f"**{count_after}** Soldaten", inline=True)
        embed.add_field(name="🎖️ Status", value="`Einstiegsrang / Rekrut`", inline=True)

        # User-Profilbild als Thumbnail
        user_avatar_url = member.display_avatar.url
        embed.set_thumbnail(url=user_avatar_url)

        # Banner als Großbild, falls vorhanden
        if guild.banner:
            embed.set_image(url=guild.banner.url)

        embed.set_footer(text=f"ROA Willkommen • {DEV_FOOTER}", icon_url=guild_icon_url)

        try:
            # User pingen mit Embed
            await channel.send(content=member.mention, embed=embed)
        except Exception as e:
            logger.error(f"Fehler beim Senden der Willkommensnachricht: {e}")

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        guild = member.guild
        cfg = await self.db.get_settings(guild.id)
        if not cfg.get("leave_enabled") or not cfg.get("leave_channel_id"):
            return

        channel = guild.get_channel(cfg["leave_channel_id"])
        if not channel:
            return

        # Mitgliederzahl vor und nach dem Verlassen berechnen
        count_after = guild.member_count or 0
        count_before = count_after + 1

        custom_text = cfg.get("leave_message")
        if custom_text:
            description_text = self.format_text(custom_text, member, count_before, count_after)
        else:
            description_text = (
                f"{member.mention} (`{member.name}`) hat die Basis der **{guild.name}** verlassen.\n"
                f"Wir danken für den geleisteten Dienst für die Republik."
            )

        embed = discord.Embed(
            title="👋 Ein Soldat hat die Basis verlassen",
            description=description_text,
            color=COLOR_DANGER,
            timestamp=datetime.now()
        )

        guild_icon_url = guild.icon.url if guild.icon else None
        embed.set_author(name=f"Republic of Aurek • {guild.name}", icon_url=guild_icon_url)

        # Detaillierte Felder
        embed.add_field(name="👤 Ehemaliger Soldat", value=f"{member.mention} (`{member.name}`)", inline=True)
        embed.add_field(name="🆔 Discord-ID", value=f"`{member.id}`", inline=True)
        if member.joined_at:
            embed.add_field(name="📅 Gedient seit", value=f"<t:{int(member.joined_at.timestamp())}:R>", inline=True)
        else:
            embed.add_field(name="📅 Gedient", value="*Unbekannt*", inline=True)

        embed.add_field(name="👥 Mitglieder vorher", value=f"**{count_before}** Soldaten", inline=True)
        embed.add_field(name="📉 Verbleibende Truppenstärke", value=f"**{count_after}** Soldaten", inline=True)
        embed.add_field(name="🚪 Abgang", value="`Austritt / Entlassung`", inline=True)

        # User-Profilbild als Thumbnail
        user_avatar_url = member.display_avatar.url
        embed.set_thumbnail(url=user_avatar_url)

        embed.set_footer(text=f"ROA Abschied • {DEV_FOOTER}", icon_url=guild_icon_url)

        try:
            # User pingen / erwähnen mit Embed
            await channel.send(content=member.mention, embed=embed)
        except Exception as e:
            logger.error(f"Fehler beim Senden der Abschiedsnachricht: {e}")

    welcome_group = app_commands.Group(name="welcome", description="Konfiguration für Willkommen & Verlassen")

    @welcome_group.command(name="setup_join", description="Konfiguriert den Willkommenskanal und Status")
    @app_commands.describe(
        channel="Kanal für Willkommensnachrichten",
        message="Optionale individuelle Nachricht (Variablen: {mention}, {user}, {server}, {count_before}, {count_after})",
        aktiv="Aktivieren oder Deaktivieren"
    )
    @app_commands.default_permissions(administrator=True)
    async def setup_join(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        message: Optional[str] = None,
        aktiv: bool = True
    ):
        await interaction.response.defer(ephemeral=True)

        update_data = {
            "welcome_channel_id": channel.id,
            "welcome_enabled": 1 if aktiv else 0
        }
        if message:
            update_data["welcome_message"] = message

        await self.db.update_settings(interaction.guild_id, **update_data)

        await interaction.followup.send(
            f"✅ **Willkommenssystem eingerichtet!**\n"
            f"Kanal: {channel.mention}\n"
            f"Status: `{'Aktiv' if aktiv else 'Deaktiviert'}`\n"
            f"User wird gepingt, inklusive Server-Bild, User-Avatar und Truppenstärke Vorher/Nachher.",
            ephemeral=True
        )

    @welcome_group.command(name="setup_leave", description="Konfiguriert den Abschiedskanal und Status")
    @app_commands.describe(
        channel="Kanal für Abschiedsnachrichten",
        message="Optionale individuelle Nachricht (Variablen: {mention}, {user}, {server}, {count_before}, {count_after})",
        aktiv="Aktivieren oder Deaktivieren"
    )
    @app_commands.default_permissions(administrator=True)
    async def setup_leave(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        message: Optional[str] = None,
        aktiv: bool = True
    ):
        await interaction.response.defer(ephemeral=True)

        update_data = {
            "leave_channel_id": channel.id,
            "leave_enabled": 1 if aktiv else 0
        }
        if message:
            update_data["leave_message"] = message

        await self.db.update_settings(interaction.guild_id, **update_data)

        await interaction.followup.send(
            f"✅ **Abschiedssystem eingerichtet!**\n"
            f"Kanal: {channel.mention}\n"
            f"Status: `{'Aktiv' if aktiv else 'Deaktiviert'}`\n"
            f"User wird erwähnt, inklusive Server-Bild, User-Avatar und Truppenstärke Vorher/Nachher.",
            ephemeral=True
        )


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Welcome(bot, db))
