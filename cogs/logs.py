"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/logs.py
BESCHREIBUNG:   Zentrales Audit-Logging für alle Discord-Server-Ereignisse.
                - Nachrichten gelöscht / bearbeitet (inkl. Vorher-Nachher)
                - Mitglieder beigetreten / verlassen / aktualisiert (Rollen, Nicks)
                - Sprachkanal-Aktivitäten (Beitritt, Verlassen, Wechsel)
                - Kanal-Erstellung, -Löschung und -Bearbeitung
                - Rollen-Erstellung, -Löschung und -Bearbeitung
                - Moderations-Aktionen (Bans & Unbans)

SERVER:         Republic of Aurek Community (Star Wars GAR Roleplay)
ENTWICKLER:     Imperator Keksi
DISCORD-ID:     660922908427812885
GITHUB-REPO:    https://github.com/ImperatorKeksi/roa-community-bot
LIZENZ:         Open-Source (MIT)
=============================================================================
"""

import discord
from discord.ext import commands
import logging
from datetime import datetime
from typing import Optional

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_DANGER, DEV_FOOTER, DEV_MENTION
)
from database.db import Database

logger = logging.getLogger("roa.logs")


class Logs(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db

    async def _get_log_channel(self, guild: discord.Guild) -> Optional[discord.TextChannel]:
        """Ermittelt den konfigurierten Server-Logs-Kanal"""
        if not guild:
            return None
        cfg = await self.db.get_settings(guild.id)
        chan_id = cfg.get("server_logs_channel_id")
        if not chan_id:
            return None
        return guild.get_channel(chan_id)

    # ==========================
    # 1. NACHRICHTEN LOGS
    # ==========================
    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        log_chan = await self._get_log_channel(message.guild)
        if not log_chan or log_chan.id == message.channel.id:
            return

        embed = discord.Embed(
            title=f"🗑️ Nachricht gelöscht in #{message.channel.name}",
            color=COLOR_DANGER,
            timestamp=datetime.now()
        )
        embed.add_field(name="Autor", value=f"{message.author.mention} (`{message.author.id}`)", inline=True)
        embed.add_field(name="Kanal", value=message.channel.mention, inline=True)

        content = message.content or "*Kein Textinhalt (Embed oder Anhang)*"
        embed.add_field(name="Inhalt", value=content[:1024], inline=False)

        if message.attachments:
            att_names = ", ".join(a.filename for a in message.attachments)
            embed.add_field(name="Anhänge", value=att_names[:1024], inline=False)

        embed.set_footer(text=f"User-ID: {message.author.id} • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception as e:
            logger.error(f"Fehler beim Senden des Message-Delete Logs: {e}")

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.author.bot or not before.guild:
            return
        if before.content == after.content:
            return  # Nur Content-Änderungen loggen (keine Link-Embeds)

        log_chan = await self._get_log_channel(before.guild)
        if not log_chan or log_chan.id == before.channel.id:
            return

        embed = discord.Embed(
            title=f"✏️ Nachricht bearbeitet in #{before.channel.name}",
            color=COLOR_WARNING,
            timestamp=datetime.now()
        )
        embed.add_field(name="Autor", value=f"{before.author.mention} (`{before.author.id}`)", inline=True)
        embed.add_field(name="Kanal", value=before.channel.mention, inline=True)
        embed.add_field(name="Nachricht", value=f"[Springe zur Nachricht]({after.jump_url})", inline=True)

        embed.add_field(name="Vorher", value=(before.content or "*Kein Text*")[:1024], inline=False)
        embed.add_field(name="Nachher", value=(after.content or "*Kein Text*")[:1024], inline=False)

        embed.set_footer(text=f"User-ID: {before.author.id} • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception as e:
            logger.error(f"Fehler beim Senden des Message-Edit Logs: {e}")

    # ==========================
    # 2. MITGLIEDER LOGS
    # ==========================
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        log_chan = await self._get_log_channel(member.guild)
        if not log_chan:
            return

        acc_created = discord.utils.format_dt(member.created_at, style="R")
        embed = discord.Embed(
            title="📥 Mitglied beigetreten",
            description=f"{member.mention} ist dem Server beigetreten.",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="Account", value=f"{member.name} (`{member.id}`)", inline=True)
        embed.add_field(name="Account erstellt", value=acc_created, inline=True)
        embed.add_field(name="Mitglieder gesamt", value=str(member.guild.member_count), inline=True)
        if member.display_avatar:
            embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"User-ID: {member.id} • {DEV_FOOTER}")

        try:
            await log_chan.send(embed=embed)
        except Exception as e:
            logger.error(f"Fehler beim Senden des Member-Join Logs: {e}")

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        log_chan = await self._get_log_channel(member.guild)
        if not log_chan:
            return

        roles = [r.mention for r in member.roles if r != member.guild.default_role]
        roles_str = ", ".join(roles) if roles else "*Keine Rollen*"

        embed = discord.Embed(
            title="📤 Mitglied verlassen",
            description=f"{member.mention} hat den Server verlassen.",
            color=COLOR_DANGER,
            timestamp=datetime.now()
        )
        embed.add_field(name="Account", value=f"{member.name} (`{member.id}`)", inline=True)
        embed.add_field(name="Zugehörige Rollen", value=roles_str[:1024], inline=False)
        embed.add_field(name="Mitglieder gesamt", value=str(member.guild.member_count), inline=True)
        if member.display_avatar:
            embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"User-ID: {member.id} • {DEV_FOOTER}")

        try:
            await log_chan.send(embed=embed)
        except Exception as e:
            logger.error(f"Fehler beim Senden des Member-Remove Logs: {e}")

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        log_chan = await self._get_log_channel(before.guild)
        if not log_chan:
            return

        # 1. Rollen-Änderung
        if before.roles != after.roles:
            added = [r for r in after.roles if r not in before.roles]
            removed = [r for r in before.roles if r not in after.roles]

            changes = []
            if added:
                changes.append(f"➕ **Hinzugefügt:** {', '.join(r.mention for r in added)}")
            if removed:
                changes.append(f"➖ **Entfernt:** {', '.join(r.mention for r in removed)}")

            if changes:
                embed = discord.Embed(
                    title=f"🎭 Rollen aktualisiert: {after.display_name}",
                    description="\n".join(changes),
                    color=COLOR_PRIMARY,
                    timestamp=datetime.now()
                )
                embed.add_field(name="Mitglied", value=f"{after.mention} (`{after.id}`)", inline=False)
                embed.set_footer(text=f"User-ID: {after.id} • {DEV_FOOTER}")
                try:
                    await log_chan.send(embed=embed)
                except Exception:
                    pass

        # 2. Nickname-Änderung
        if before.nick != after.nick:
            b_nick = before.nick or before.name
            a_nick = after.nick or after.name
            embed = discord.Embed(
                title=f"📝 Nickname geändert: {after.name}",
                description=f"Vorher: `{b_nick}` ➔ Nachher: `{a_nick}`",
                color=COLOR_PRIMARY,
                timestamp=datetime.now()
            )
            embed.add_field(name="Mitglied", value=f"{after.mention} (`{after.id}`)", inline=False)
            embed.set_footer(text=f"User-ID: {after.id} • {DEV_FOOTER}")
            try:
                await log_chan.send(embed=embed)
            except Exception:
                pass

    # ==========================
    # 3. SPRACHKANAL LOGS
    # ==========================
    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if member.bot:
            return
        log_chan = await self._get_log_channel(member.guild)
        if not log_chan:
            return

        # Voice beigetreten
        if not before.channel and after.channel:
            embed = discord.Embed(
                title=f"🔊 Sprachkanal beigetreten: #{after.channel.name}",
                description=f"{member.mention} ist dem Sprachkanal beigetreten.",
                color=COLOR_SUCCESS,
                timestamp=datetime.now()
            )
            embed.add_field(name="User", value=f"{member.mention} (`{member.id}`)", inline=True)
            embed.add_field(name="Kanal", value=after.channel.mention, inline=True)
            embed.set_footer(text=f"Voice-Log • {DEV_FOOTER}")
            try:
                await log_chan.send(embed=embed)
            except Exception:
                pass

        # Voice verlassen
        elif before.channel and not after.channel:
            embed = discord.Embed(
                title=f"🔇 Sprachkanal verlassen: #{before.channel.name}",
                description=f"{member.mention} hat den Sprachkanal verlassen.",
                color=COLOR_DANGER,
                timestamp=datetime.now()
            )
            embed.add_field(name="User", value=f"{member.mention} (`{member.id}`)", inline=True)
            embed.add_field(name="Kanal", value=before.channel.name, inline=True)
            embed.set_footer(text=f"Voice-Log • {DEV_FOOTER}")
            try:
                await log_chan.send(embed=embed)
            except Exception:
                pass

        # Voice gewechselt
        elif before.channel and after.channel and before.channel.id != after.channel.id:
            embed = discord.Embed(
                title="🔄 Sprachkanal gewechselt",
                description=f"{member.mention} ist von #{before.channel.name} zu #{after.channel.name} gewechselt.",
                color=COLOR_PRIMARY,
                timestamp=datetime.now()
            )
            embed.add_field(name="Vorher", value=before.channel.name, inline=True)
            embed.add_field(name="Nachher", value=after.channel.mention, inline=True)
            embed.set_footer(text=f"Voice-Log • {DEV_FOOTER}")
            try:
                await log_chan.send(embed=embed)
            except Exception:
                pass

    # ==========================
    # 4. KANAL & ROLLEN LOGS
    # ==========================
    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel):
        log_chan = await self._get_log_channel(channel.guild)
        if not log_chan:
            return
        cat_name = channel.category.name if channel.category else "*Keine Kategorie*"
        embed = discord.Embed(
            title=f"📁 Kanal erstellt: #{channel.name}",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="Name", value=channel.name, inline=True)
        embed.add_field(name="Kategorie", value=cat_name, inline=True)
        embed.add_field(name="Typ", value=str(channel.type), inline=True)
        embed.set_footer(text=f"Kanal-ID: {channel.id} • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        log_chan = await self._get_log_channel(channel.guild)
        if not log_chan or log_chan.id == channel.id:
            return
        embed = discord.Embed(
            title=f"🗑️ Kanal gelöscht: #{channel.name}",
            color=COLOR_DANGER,
            timestamp=datetime.now()
        )
        embed.add_field(name="Name", value=channel.name, inline=True)
        embed.add_field(name="Typ", value=str(channel.type), inline=True)
        embed.set_footer(text=f"Kanal-ID: {channel.id} • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass

    @commands.Cog.listener()
    async def on_guild_role_create(self, role: discord.Role):
        log_chan = await self._get_log_channel(role.guild)
        if not log_chan:
            return
        embed = discord.Embed(
            title=f"🛡️ Rolle erstellt: @{role.name}",
            color=role.color if role.color.value != 0 else COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="Rolle", value=role.mention, inline=True)
        embed.add_field(name="Farbe", value=f"`{role.color}`", inline=True)
        embed.set_footer(text=f"Rollen-ID: {role.id} • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        log_chan = await self._get_log_channel(role.guild)
        if not log_chan:
            return
        embed = discord.Embed(
            title=f"🗑️ Rolle gelöscht: {role.name}",
            color=COLOR_DANGER,
            timestamp=datetime.now()
        )
        embed.add_field(name="Rollenname", value=role.name, inline=True)
        embed.set_footer(text=f"Rollen-ID: {role.id} • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass

    # ==========================
    # 5. MODERATIONS LOGS (BANS)
    # ==========================
    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User):
        log_chan = await self._get_log_channel(guild)
        if not log_chan:
            return
        embed = discord.Embed(
            title=f"🔨 Nutzer gebannt: {user.name}",
            color=COLOR_DANGER,
            timestamp=datetime.now()
        )
        embed.add_field(name="Nutzer", value=f"{user.mention} (`{user.id}`)", inline=True)
        embed.set_footer(text=f"User-ID: {user.id} • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass

    @commands.Cog.listener()
    async def on_member_unban(self, guild: discord.Guild, user: discord.User):
        log_chan = await self._get_log_channel(guild)
        if not log_chan:
            return
        embed = discord.Embed(
            title=f"🔓 Nutzer entbannt: {user.name}",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="Nutzer", value=f"{user.mention} (`{user.id}`)", inline=True)
        embed.set_footer(text=f"User-ID: {user.id} • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Logs(bot, db))
