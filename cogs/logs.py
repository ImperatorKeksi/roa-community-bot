"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/logs.py
BESCHREIBUNG:   Zentrales, hochdetailliertes Audit-Logging für alle Server-Ereignisse.
                - Ermittelt via Discord-Audit-Log präzise WER eine Aktion ausgeführt hat
                - Vollständige Discord-Zeitstempel (Datum, Uhrzeit & relative Zeit)
                - Nachrichten gelöscht / bearbeitet (inkl. Vorher-Nachher)
                - Mitglieder beigetreten / verlassen / gekickt / aktualisiert
                - Sprachkanal-Aktivitäten (Beitritt, Verlassen, Wechsel)
                - Kanal-Erstellung, -Löschung und -Bearbeitung
                - Rollen-Erstellung, -Löschung und -Bearbeitung
                - Moderations-Aktionen (Kicks, Bans & Unbans)

SERVER:         Republic of Aurek Community (Star Wars GAR Roleplay)
ENTWICKLER:     Imperator Keksi
DISCORD-ID:     660922908427812885
GITHUB-REPO:    https://github.com/ImperatorKeksi/roa-community-bot
LIZENZ:         Open-Source (MIT)
=============================================================================
"""

import discord
from discord.ext import commands
from discord import app_commands, ui
import logging
import asyncio
from datetime import datetime
from typing import Optional, Tuple

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_DANGER, DEV_FOOTER, DEV_MENTION,
    CHANNEL_ID_ENTBANNUNGSANTRAG, ENTBANNUNGSANTRAG_URL, ROLE_ID_TEAM_LEITUNG
)
from database.db import Database

logger = logging.getLogger("roa.logs")


class BanAppealModal(ui.Modal, title="Entbannungsantrag melden"):
    ingame_name = ui.TextInput(
        label="Ingame-Name & Rang",
        placeholder="z. B. CT-1234 Keks | Sergeant",
        max_length=100,
        required=True
    )
    appeal_notes = ui.TextInput(
        label="Anmerkung / Kurze Stellungnahme",
        style=discord.TextStyle.paragraph,
        placeholder="Kurze Erklärung oder Nachricht an die Teamleitung...",
        max_length=1000,
        required=False
    )

    def __init__(self, bot: commands.Bot, db: Database):
        super().__init__()
        self.bot = bot
        self.db = db

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        user = interaction.user
        ban_rec = await self.db.get_ban_record(user.id) or {}

        # In DB vermerken
        notes_val = self.appeal_notes.value or "Keine zusätzlichen Anmerkungen"
        await self.db.set_appeal_submitted(
            user_id=user.id,
            ingame_name=self.ingame_name.value,
            notes=notes_val
        )

        now_ts = int(datetime.now().timestamp())
        ban_reason = ban_rec.get("ban_reason") or "Nicht im Audit-Log hinterlegt"
        banned_by = ban_rec.get("banned_by_name") or "Server-Team"

        # Embed gemäß Vorlage von AlDarkVikex
        embed = discord.Embed(
            title=f"⚖️ Neuer Entbannungsantrag: {user.name}",
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Discord Name", value=f"{user.mention} (`{user.name}` | ID: `{user.id}`)", inline=True)
        embed.add_field(name="🎮 Ingame-Name & Rang", value=self.ingame_name.value, inline=True)
        embed.add_field(name="⏰ Uhrzeit Wann er den Entbannungantrag gestellt hat", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=False)
        embed.add_field(name="🔨 Grund für den Bann", value=f"`{ban_reason}`", inline=True)
        embed.add_field(name="🛡️ Gebannt von", value=f"`{banned_by}`", inline=True)

        if self.appeal_notes.value:
            embed.add_field(name="📝 Anmerkung des Spielers", value=self.appeal_notes.value[:1024], inline=False)

        embed.add_field(
            name="📋 Google Formular Antworten",
            value=f"[Hier im Google Formular prüfen]({ENTBANNUNGSANTRAG_URL})",
            inline=False
        )
        if user.display_avatar:
            embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=f"ROA Moderation • User-ID: {user.id} • {DEV_FOOTER}")

        # Post im Forum-Kanal (#entbannungsantrag)
        channel = self.bot.get_channel(CHANNEL_ID_ENTBANNUNGSANTRAG)
        if not channel:
            for g in self.bot.guilds:
                channel = g.get_channel(CHANNEL_ID_ENTBANNUNGSANTRAG)
                if channel:
                    break

        if channel:
            try:
                ping_str = f"🔔 <@&{ROLE_ID_TEAM_LEITUNG}> Ein neuer Entbannungsantrag wurde eingereicht!"
                if isinstance(channel, discord.ForumChannel):
                    await channel.create_thread(
                        name=f"Entbannung: {user.name[:45]}",
                        content=ping_str,
                        embed=embed
                    )
                else:
                    await channel.send(content=ping_str, embed=embed)
                logger.info(f"Entbannungsantrag-Forum-Post für {user} ({user.id}) erfolgreich erstellt.")
            except Exception as e:
                logger.error(f"Fehler beim Erstellen des Entbannungs-Posts: {e}", exc_info=True)
        else:
            logger.error(f"Kanal #entbannungsantrag ({CHANNEL_ID_ENTBANNUNGSANTRAG}) nicht gefunden!")

        await interaction.followup.send(
            "✅ **Vielen Dank!** Deine Meldung wurde erfolgreich an die Republic of Aurek Teamleitung übermittelt.\n"
            "Dein Antrag wird im Google-Formular geprüft.",
            ephemeral=True
        )


class BanAppealDMView(ui.View):
    def __init__(self, bot: commands.Bot, db: Database):
        super().__init__(timeout=None)
        self.bot = bot
        self.db = db

        self.add_item(ui.Button(
            label="Google Formular öffnen",
            style=discord.ButtonStyle.link,
            url=ENTBANNUNGSANTRAG_URL,
            emoji="📝"
        ))

    @ui.button(
        label="Ich habe den Antrag eingereicht",
        style=discord.ButtonStyle.success,
        emoji="📨",
        custom_id="btn_ban_appeal_notify"
    )
    async def btn_notify(self, interaction: discord.Interaction, button: ui.Button):
        logger.info(f"Entbannungsantrag-Button geklickt von {interaction.user} ({interaction.user.id})")
        # Sofort defern, um Timeout und Modal-Probleme in DMs komplett zu vermeiden
        try:
            await interaction.response.defer()
        except Exception as e:
            logger.error(f"Fehler bei interaction.response.defer: {e}", exc_info=True)
            return

        user = interaction.user
        ban_rec = await self.db.get_ban_record(user.id) or {}
        await self.db.set_appeal_submitted(user_id=user.id)

        now_ts = int(datetime.now().timestamp())
        ban_reason = ban_rec.get("ban_reason") or "Nicht im Audit-Log hinterlegt"
        banned_by = ban_rec.get("banned_by_name") or "Server-Team"

        # Embed gemäß Vorlage von AlDarkVikex
        embed = discord.Embed(
            title=f"⚖️ Neuer Entbannungsantrag: {user.name}",
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Discord Name", value=f"{user.mention} (`{user.name}` | ID: `{user.id}`)", inline=True)
        embed.add_field(name="⏰ Zeitpunkt der Meldung", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="🔨 Grund für den Bann", value=f"`{ban_reason}`", inline=False)
        embed.add_field(name="🛡️ Gebannt von", value=f"`{banned_by}`", inline=True)
        embed.add_field(
            name="📋 Google Formular Antworten",
            value=f"[Hier im Google Formular prüfen]({ENTBANNUNGSANTRAG_URL})",
            inline=False
        )
        if user.display_avatar:
            embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=f"ROA Moderation • User-ID: {user.id} • {DEV_FOOTER}")

        # Post im Forum-Kanal (#entbannungsantrag)
        channel = self.bot.get_channel(CHANNEL_ID_ENTBANNUNGSANTRAG)
        if not channel:
            for g in self.bot.guilds:
                channel = g.get_channel(CHANNEL_ID_ENTBANNUNGSANTRAG)
                if channel:
                    break

        if channel:
            try:
                ping_str = f"🔔 <@&{ROLE_ID_TEAM_LEITUNG}> Ein neuer Entbannungsantrag wurde eingereicht!"
                if isinstance(channel, discord.ForumChannel):
                    await channel.create_thread(
                        name=f"Entbannung: {user.name[:45]}",
                        content=ping_str,
                        embed=embed
                    )
                else:
                    await channel.send(content=ping_str, embed=embed)
                logger.info(f"Entbannungsantrag-Forum-Post für {user} ({user.id}) erfolgreich erstellt.")
            except Exception as e:
                logger.error(f"Fehler beim Erstellen des Entbannungs-Posts: {e}", exc_info=True)
        else:
            logger.error(f"Kanal #entbannungsantrag ({CHANNEL_ID_ENTBANNUNGSANTRAG}) nicht gefunden!")

        # Bestätigung in der DM
        try:
            await interaction.followup.send(
                "✅ **Vielen Dank!** Deine Meldung wurde erfolgreich an die Republic of Aurek Teamleitung übermittelt.\n"
                "Dein Antrag wird anhand deiner Angaben im Google-Formular geprüft."
            )
        except Exception as e:
            logger.warning(f"Konnte Followup-Bestätigung nicht an {user} senden: {e}")


class Logs(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db

    async def cog_load(self):
        self.bot.add_view(BanAppealDMView(self.bot, self.db))

    async def _get_log_channel(self, guild: discord.Guild) -> Optional[discord.TextChannel]:
        """Ermittelt den konfigurierten Server-Logs-Kanal"""
        if not guild:
            return None
        cfg = await self.db.get_settings(guild.id)
        chan_id = cfg.get("server_logs_channel_id")
        if not chan_id:
            return None
        return guild.get_channel(chan_id)

    async def _get_audit_actor(
        self,
        guild: discord.Guild,
        action: discord.AuditLogAction,
        target_id: Optional[int] = None
    ) -> Tuple[Optional[discord.User], Optional[str]]:
        """Ermittelt aus dem Discord Audit-Log den ausführenden Nutzer und Grund"""
        try:
            if not guild.me.guild_permissions.view_audit_log:
                return None, None
            # Kurze Pause, damit der Audit-Log-Eintrag von Discord bereitgestellt wird
            await asyncio.sleep(0.6)
            async for entry in guild.audit_logs(limit=5, action=action):
                if target_id is not None:
                    entry_target_id = getattr(entry.target, "id", None)
                    if entry_target_id == target_id:
                        return entry.user, entry.reason
                else:
                    diff = (datetime.now(entry.created_at.tzinfo) - entry.created_at).total_seconds()
                    if diff <= 15:
                        return entry.user, entry.reason
        except Exception as e:
            logger.debug(f"Audit-Log Abfrage fehlgeschlagen: {e}")
        return None, None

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

        actor, reason = await self._get_audit_actor(message.guild, discord.AuditLogAction.message_delete, message.author.id)
        actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else f"{message.author.mention} *(Vom Autor selbst)*"

        now_ts = int(datetime.now().timestamp())
        embed = discord.Embed(
            title=f"🗑️ Nachricht gelöscht in #{message.channel.name}",
            color=COLOR_DANGER,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Autor", value=f"{message.author.mention} (`{message.author.id}`)", inline=True)
        embed.add_field(name="🗑️ Gelöscht von", value=actor_str, inline=True)
        embed.add_field(name="📁 Kanal", value=message.channel.mention, inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)

        content = message.content or "*Kein Textinhalt (Embed oder Anhang)*"
        embed.add_field(name="💬 Inhalt der Nachricht", value=content[:1024], inline=False)

        if message.attachments:
            att_names = ", ".join(f"[{a.filename}]({a.url})" for a in message.attachments)
            embed.add_field(name="📎 Anhänge", value=att_names[:1024], inline=False)

        if reason:
            embed.add_field(name="📝 Begründung", value=reason, inline=False)

        if message.author.display_avatar:
            embed.set_thumbnail(url=message.author.display_avatar.url)
        embed.set_footer(text=f"Nachrichten-ID: {message.id} • User-ID: {message.author.id} • {DEV_FOOTER}")

        try:
            await log_chan.send(embed=embed)
        except Exception as e:
            logger.error(f"Fehler beim Senden des Message-Delete Logs: {e}")

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.author.bot or not before.guild:
            return
        if before.content == after.content:
            return

        log_chan = await self._get_log_channel(before.guild)
        if not log_chan or log_chan.id == before.channel.id:
            return

        now_ts = int(datetime.now().timestamp())
        embed = discord.Embed(
            title=f"✏️ Nachricht bearbeitet in #{before.channel.name}",
            color=COLOR_WARNING,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Autor", value=f"{before.author.mention} (`{before.author.id}`)", inline=True)
        embed.add_field(name="📁 Kanal", value=before.channel.mention, inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="🔗 Nachricht", value=f"[Springe zur Nachricht]({after.jump_url})", inline=True)

        embed.add_field(name="📝 Vorher", value=(before.content or "*Kein Text*")[:1024], inline=False)
        embed.add_field(name="📝 Nachher", value=(after.content or "*Kein Text*")[:1024], inline=False)

        if before.author.display_avatar:
            embed.set_thumbnail(url=before.author.display_avatar.url)
        embed.set_footer(text=f"Nachrichten-ID: {before.id} • User-ID: {before.author.id} • {DEV_FOOTER}")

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

        now_ts = int(datetime.now().timestamp())
        acc_ts = int(member.created_at.timestamp())
        embed = discord.Embed(
            title="📥 Mitglied beigetreten",
            description=f"{member.mention} ist dem Server beigetreten.",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Account", value=f"{member.name} (`{member.id}`)", inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="📅 Account erstellt", value=f"<t:{acc_ts}:F> (<t:{acc_ts}:R>)", inline=True)
        embed.add_field(name="👥 Mitglieder gesamt", value=f"**{member.guild.member_count}** Mitglieder", inline=True)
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

        # Prüfen, ob User gekickt oder gebannt wurde
        kick_actor, kick_reason = await self._get_audit_actor(member.guild, discord.AuditLogAction.kick, member.id)
        ban_actor, ban_reason = await self._get_audit_actor(member.guild, discord.AuditLogAction.ban, member.id)

        now_ts = int(datetime.now().timestamp())
        roles = [r.mention for r in member.roles if r != member.guild.default_role]
        roles_str = ", ".join(roles) if roles else "*Keine Rollen*"

        if ban_actor:
            # Wird auch über on_member_ban geloggt
            return

        if kick_actor:
            embed = discord.Embed(
                title=f"👢 Mitglied gekickt: {member.name}",
                description=f"{member.mention} wurde vom Server gekickt.",
                color=COLOR_DANGER,
                timestamp=datetime.now()
            )
            embed.add_field(name="👤 Gekickt von", value=f"{kick_actor.mention} (`{kick_actor.name}` | ID: `{kick_actor.id}`)", inline=True)
            if kick_reason:
                embed.add_field(name="📝 Begründung", value=kick_reason, inline=True)
        else:
            embed = discord.Embed(
                title=f"📤 Mitglied verlassen: {member.name}",
                description=f"{member.mention} hat den Server verlassen.",
                color=COLOR_DANGER,
                timestamp=datetime.now()
            )

        embed.add_field(name="👤 Account", value=f"{member.name} (`{member.id}`)", inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="🛡️ Vorherige Rollen", value=roles_str[:1024], inline=False)
        embed.add_field(name="👥 Mitglieder verbleibend", value=f"**{member.guild.member_count}** Mitglieder", inline=True)
        if member.display_avatar:
            embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"User-ID: {member.id} • {DEV_FOOTER}")

        try:
            await log_chan.send(embed=embed)
        except Exception as e:
            logger.error(f"Fehler beim Senden des Member-Remove Logs: {e}")

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member):
        log_chan = await self._get_log_channel(after.guild)
        if not log_chan:
            return

        now_ts = int(datetime.now().timestamp())

        # 1. Rollen-Änderungen prüfen
        if before.roles != after.roles:
            added_roles = [r for r in after.roles if r not in before.roles]
            removed_roles = [r for r in before.roles if r not in after.roles]

            actor, reason = await self._get_audit_actor(after.guild, discord.AuditLogAction.member_role_update, after.id)
            actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else "*Unbekannt*"

            embed = discord.Embed(
                title=f"🛡️ Rollen aktualisiert für {after.name}",
                color=COLOR_PRIMARY,
                timestamp=datetime.now()
            )
            embed.add_field(name="👤 Mitglied", value=f"{after.mention} (`{after.id}`)", inline=True)
            embed.add_field(name="👤 Bearbeitet von", value=actor_str, inline=True)
            embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)

            if added_roles:
                embed.add_field(name="➕ Hinzugefügte Rollen", value=", ".join(r.mention for r in added_roles), inline=False)
            if removed_roles:
                embed.add_field(name="➖ Entfernte Rollen", value=", ".join(r.mention for r in removed_roles), inline=False)
            if reason:
                embed.add_field(name="📝 Begründung", value=reason, inline=False)

            if after.display_avatar:
                embed.set_thumbnail(url=after.display_avatar.url)
            embed.set_footer(text=f"User-ID: {after.id} • {DEV_FOOTER}")
            try:
                await log_chan.send(embed=embed)
            except Exception:
                pass

        # 2. Nickname-Änderungen prüfen
        if before.nick != after.nick:
            actor, reason = await self._get_audit_actor(after.guild, discord.AuditLogAction.member_update, after.id)
            actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else f"{after.mention} *(Selbst geändert)*"

            embed = discord.Embed(
                title=f"🏷️ Nickname geändert für {after.name}",
                color=COLOR_WARNING,
                timestamp=datetime.now()
            )
            embed.add_field(name="👤 Mitglied", value=f"{after.mention} (`{after.id}`)", inline=True)
            embed.add_field(name="👤 Geändert von", value=actor_str, inline=True)
            embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
            embed.add_field(name="Vorheriger Nickname", value=before.nick or "*Standardname*", inline=True)
            embed.add_field(name="Neuer Nickname", value=after.nick or "*Standardname*", inline=True)

            if after.display_avatar:
                embed.set_thumbnail(url=after.display_avatar.url)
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
        if before.channel == after.channel:
            return

        log_chan = await self._get_log_channel(member.guild)
        if not log_chan:
            return

        now_ts = int(datetime.now().timestamp())

        # Voice beigetreten
        if not before.channel and after.channel:
            embed = discord.Embed(
                title=f"🔊 Sprachkanal beigetreten: #{after.channel.name}",
                description=f"{member.mention} ist einem Sprachkanal beigetreten.",
                color=COLOR_SUCCESS,
                timestamp=datetime.now()
            )
            embed.add_field(name="👤 Mitglied", value=f"{member.mention} (`{member.id}`)", inline=True)
            embed.add_field(name="📁 Sprachkanal", value=after.channel.mention, inline=True)
            embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
            if member.display_avatar:
                embed.set_thumbnail(url=member.display_avatar.url)
            embed.set_footer(text=f"Voice-Log • User-ID: {member.id} • {DEV_FOOTER}")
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
            embed.add_field(name="👤 Mitglied", value=f"{member.mention} (`{member.id}`)", inline=True)
            embed.add_field(name="📁 Sprachkanal", value=f"`#{before.channel.name}`", inline=True)
            embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
            if member.display_avatar:
                embed.set_thumbnail(url=member.display_avatar.url)
            embed.set_footer(text=f"Voice-Log • User-ID: {member.id} • {DEV_FOOTER}")
            try:
                await log_chan.send(embed=embed)
            except Exception:
                pass

        # Voice gewechselt
        elif before.channel and after.channel and before.channel.id != after.channel.id:
            embed = discord.Embed(
                title="🔄 Sprachkanal gewechselt",
                description=f"{member.mention} ist den Sprachkanal gewechselt.",
                color=COLOR_PRIMARY,
                timestamp=datetime.now()
            )
            embed.add_field(name="👤 Mitglied", value=f"{member.mention} (`{member.id}`)", inline=True)
            embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
            embed.add_field(name="📁 Vorheriger Kanal", value=f"`#{before.channel.name}`", inline=True)
            embed.add_field(name="📁 Neuer Kanal", value=after.channel.mention, inline=True)
            if member.display_avatar:
                embed.set_thumbnail(url=member.display_avatar.url)
            embed.set_footer(text=f"Voice-Log • User-ID: {member.id} • {DEV_FOOTER}")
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

        actor, reason = await self._get_audit_actor(channel.guild, discord.AuditLogAction.channel_create, channel.id)
        actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else "*Automatisch / Unbekannt*"

        cat_name = channel.category.name if channel.category else "*Keine Kategorie*"
        now_ts = int(datetime.now().timestamp())

        embed = discord.Embed(
            title=f"📁 Kanal erstellt: #{channel.name}",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Ausgeführt von", value=actor_str, inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="📁 Kanal", value=f"{channel.mention} (`#{channel.name}`)", inline=True)
        embed.add_field(name="📂 Kategorie", value=cat_name, inline=True)
        embed.add_field(name="🏷️ Typ", value=str(channel.type).capitalize(), inline=True)
        embed.add_field(name="🆔 Kanal-ID", value=f"`{channel.id}`", inline=True)

        if reason:
            embed.add_field(name="📝 Begründung", value=reason, inline=False)

        if actor and actor.display_avatar:
            embed.set_thumbnail(url=actor.display_avatar.url)
        embed.set_footer(text=f"Kanal-Audit • {DEV_FOOTER}")

        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        log_chan = await self._get_log_channel(channel.guild)
        if not log_chan or log_chan.id == channel.id:
            return

        actor, reason = await self._get_audit_actor(channel.guild, discord.AuditLogAction.channel_delete, channel.id)
        actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else "*Automatisch / Unbekannt*"

        cat_name = channel.category.name if channel.category else "*Keine Kategorie*"
        now_ts = int(datetime.now().timestamp())

        embed = discord.Embed(
            title=f"🗑️ Kanal gelöscht: #{channel.name}",
            color=COLOR_DANGER,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Gelöscht von", value=actor_str, inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="📁 Kanalname", value=f"`#{channel.name}`", inline=True)
        embed.add_field(name="📂 Kategorie", value=cat_name, inline=True)
        embed.add_field(name="🏷️ Typ", value=str(channel.type).capitalize(), inline=True)
        embed.add_field(name="🆔 Kanal-ID", value=f"`{channel.id}`", inline=True)

        if reason:
            embed.add_field(name="📝 Begründung", value=reason, inline=False)

        if actor and actor.display_avatar:
            embed.set_thumbnail(url=actor.display_avatar.url)
        embed.set_footer(text=f"Kanal-Audit • {DEV_FOOTER}")

        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass

    @commands.Cog.listener()
    async def on_guild_channel_update(self, before: discord.abc.GuildChannel, after: discord.abc.GuildChannel):
        if before.name == after.name and getattr(before, "topic", None) == getattr(after, "topic", None):
            return

        log_chan = await self._get_log_channel(after.guild)
        if not log_chan or log_chan.id == after.id:
            return

        actor, reason = await self._get_audit_actor(after.guild, discord.AuditLogAction.channel_update, after.id)
        actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else "*Unbekannt*"

        now_ts = int(datetime.now().timestamp())
        embed = discord.Embed(
            title=f"⚙️ Kanal bearbeitet: #{after.name}",
            color=COLOR_WARNING,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Bearbeitet von", value=actor_str, inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="📁 Kanal", value=after.mention, inline=True)

        if before.name != after.name:
            embed.add_field(name="Name vorher", value=f"`#{before.name}`", inline=True)
            embed.add_field(name="Name nachher", value=f"`#{after.name}`", inline=True)
        if getattr(before, "topic", None) != getattr(after, "topic", None):
            embed.add_field(name="Thema vorher", value=getattr(before, "topic", None) or "*Kein Thema*", inline=False)
            embed.add_field(name="Thema nachher", value=getattr(after, "topic", None) or "*Kein Thema*", inline=False)

        embed.set_footer(text=f"Kanal-ID: {after.id} • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass

    @commands.Cog.listener()
    async def on_guild_role_create(self, role: discord.Role):
        log_chan = await self._get_log_channel(role.guild)
        if not log_chan:
            return

        actor, reason = await self._get_audit_actor(role.guild, discord.AuditLogAction.role_create, role.id)
        actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else "*Unbekannt*"

        now_ts = int(datetime.now().timestamp())
        embed = discord.Embed(
            title=f"🛡️ Rolle erstellt: @{role.name}",
            color=role.color if role.color.value != 0 else COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Erstellt von", value=actor_str, inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="🛡️ Rolle", value=role.mention, inline=True)
        embed.add_field(name="🎨 Farbe", value=f"`{role.color}`", inline=True)
        embed.add_field(name="🆔 Rollen-ID", value=f"`{role.id}`", inline=True)

        if reason:
            embed.add_field(name="📝 Begründung", value=reason, inline=False)

        embed.set_footer(text=f"Rollen-Audit • {DEV_FOOTER}")
        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role):
        log_chan = await self._get_log_channel(role.guild)
        if not log_chan:
            return

        actor, reason = await self._get_audit_actor(role.guild, discord.AuditLogAction.role_delete, role.id)
        actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else "*Unbekannt*"

        now_ts = int(datetime.now().timestamp())
        embed = discord.Embed(
            title=f"🗑️ Rolle gelöscht: @{role.name}",
            color=COLOR_DANGER,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Gelöscht von", value=actor_str, inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="🛡️ Rollenname", value=f"`@{role.name}`", inline=True)
        embed.add_field(name="🆔 Rollen-ID", value=f"`{role.id}`", inline=True)

        if reason:
            embed.add_field(name="📝 Begründung", value=reason, inline=False)

        embed.set_footer(text=f"Rollen-Audit • {DEV_FOOTER}")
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

        actor, reason = await self._get_audit_actor(guild, discord.AuditLogAction.ban, user.id)
        actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else "*Unbekannt*"
        reason_str = reason or "*Kein Grund im Audit-Log hinterlegt*"

        existing_record = await self.db.get_ban_record(user.id)
        # Wenn der Bann über /ban oder Context-Menü erfolgte, wurde der Record und die DM bereits vorab versandt
        already_handled = existing_record is not None

        if not already_handled:
            # 1. In DB für Entbannungsantrag vermerken
            await self.db.save_ban_record(
                user_id=user.id,
                guild_id=guild.id,
                ban_reason=reason_str,
                banned_by_id=actor.id if actor else None,
                banned_by_name=str(actor) if actor else "Server-Team"
            )

        now_ts = int(datetime.now().timestamp())

        # 2. DM an den gebannten Nutzer mit Google Formular & Button senden (nur falls noch nicht geschehen)
        dm_sent = already_handled
        if not already_handled:
            try:
                dm_embed = discord.Embed(
                    title="⚖️ Republic of Aurek — Bann-Mitteilung",
                    description=(
                        f"Hallo **{user.name}**,\n\n"
                        f"du wurdest vom **Republic of Aurek** Community-Server gebannt.\n\n"
                        f"**Grund:**\n`{reason_str}`\n\n"
                        f"**Gebannt von:** {actor.name if actor else 'Server-Team'}\n"
                        f"**Zeitpunkt:** <t:{now_ts}:F>\n\n"
                        f"═══════════════════════════════════\n"
                        f"📌 **Möglichkeit zur Entbannung:**\n"
                        f"Falls du der Meinung bist, dass dieser Bann ungerechtfertigt war, oder du dich entschuldigen und eine zweite Chance erhalten möchtest, kannst du einen offiziellen **Entbannungsantrag** stellen.\n\n"
                        f"1️⃣ Klicke unten auf **„📝 Google Formular öffnen“** und fülle das Formular wahrheitsgemäß aus.\n"
                        f"2️⃣ Klicke danach auf **„📨 Ich habe den Antrag eingereicht“**, damit die Teamleitung sofort benachrichtigt wird!"
                    ),
                    color=COLOR_DANGER,
                    timestamp=datetime.now()
                )
                dm_embed.set_footer(text=f"ROA Community • {DEV_FOOTER}")
                view = BanAppealDMView(self.bot, self.db)
                await user.send(embed=dm_embed, view=view)
                dm_sent = True
                logger.info(f"Entbannungsantrag-DM erfolgreich an {user} ({user.id}) gesendet.")
            except Exception as e:
                logger.warning(f"Konnte Bann-DM nicht an {user} ({user.id}) senden (z. B. keine gemeinsamen Server mehr oder DMs blockiert): {e}")

        # 3. Server-Log senden
        if log_chan:
            embed = discord.Embed(
                title=f"🔨 Nutzer gebannt: {user.name}",
                color=COLOR_DANGER,
                timestamp=datetime.now()
            )
            embed.add_field(name="👤 Gebannt von", value=actor_str, inline=True)
            embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
            embed.add_field(name="🔨 Nutzer", value=f"{user.mention} (`{user.id}`)", inline=True)

            if reason:
                embed.add_field(name="📝 Begründung", value=reason, inline=False)

            dm_status_str = "✅ Zugestellt mit Link zum Entbannungsantrag" if dm_sent else "❌ Nicht zugestellt (DMs geschlossen)"
            embed.add_field(name="📬 DM-Benachrichtigung", value=dm_status_str, inline=True)

            if user.display_avatar:
                embed.set_thumbnail(url=user.display_avatar.url)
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

        actor, reason = await self._get_audit_actor(guild, discord.AuditLogAction.unban, user.id)
        actor_str = f"{actor.mention} (`{actor.name}` | ID: `{actor.id}`)" if actor else "*Unbekannt*"

        now_ts = int(datetime.now().timestamp())
        embed = discord.Embed(
            title=f"🔓 Nutzer entbannt: {user.name}",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="👤 Entbannt von", value=actor_str, inline=True)
        embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
        embed.add_field(name="🔓 Nutzer", value=f"{user.mention} (`{user.id}`)", inline=True)

        if reason:
            embed.add_field(name="📝 Begründung", value=reason, inline=False)

        if user.display_avatar:
            embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=f"User-ID: {user.id} • {DEV_FOOTER}")

        try:
            await log_chan.send(embed=embed)
        except Exception:
            pass


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Logs(bot, db))
