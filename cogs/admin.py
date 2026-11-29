"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/admin.py
BESCHREIBUNG:   Zentrale Administration, Dashboard & Datensicherung.
                - /setup dashboard: Visuelle Übersicht aller Kanäle und Einstellungen
                - /setup github: Setzt den Repository-Link direkt im Discord
                - /setup tickets: Weist Ticket-Kategorien und Log-Kanäle zu
                - /backup create: Erstellt SQLite-Dump und sendet die .db Datei im Discord
                - /backup list: Listet gespeicherte Backups auf dem Proxmox-Server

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
import os
import shutil
from datetime import datetime
from typing import Optional

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_DANGER, DEV_FOOTER,
    ROLE_ID_LEITUNG, ROLE_ID_TEAM_LEITUNG, ROLE_ID_STELLV_TEAM_LEITUNG, ROLE_ID_DISCORD_DEVELOPER,
    ROLE_ID_TEAM, DEV_DISCORD_ID, CHANNEL_ID_BOT_TRAPPING, CHANNEL_ID_SUPPORT_WARTERAUM
)
from database.db import Database, DB_PATH

logger = logging.getLogger("roa.admin")


class Admin(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db
        self.backup_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "backups")
        os.makedirs(self.backup_dir, exist_ok=True)
        self.ctx_ban = app_commands.ContextMenu(
            name="🔨 Bannen (mit DM)",
            callback=self.context_ban_user
        )
        self.bot.tree.add_command(self.ctx_ban)

    async def cog_unload(self):
        try:
            self.bot.tree.remove_command(self.ctx_ban.name, type=self.ctx_ban.type)
        except Exception:
            pass

    setup_group = app_commands.Group(name="setup", description="Zentrales Setup aller Bot-Module")

    @setup_group.command(name="tickets", description="Konfiguriert die Ticket-Kategorie, Support-Rolle und Log-Kanäle")
    @app_commands.describe(
        category="Kategorie, in der Ticket-Kanäle erstellt werden",
        logs_channel="Kanal für Transkripte und Schließungs-Protokolle",
        ratings_channel="Kanal für 1-10 Sterne Kundenbewertungen",
        support_role="Rolle für Supporter, die Zugriff auf Tickets erhalten"
    )
    @app_commands.default_permissions(administrator=True)
    async def setup_tickets(
        self,
        interaction: discord.Interaction,
        category: Optional[discord.CategoryChannel] = None,
        logs_channel: Optional[discord.TextChannel] = None,
        ratings_channel: Optional[discord.TextChannel] = None,
        support_role: Optional[discord.Role] = None
    ):
        await interaction.response.defer(ephemeral=True)

        updates = {}
        if category:
            updates["ticket_category_id"] = category.id
        if logs_channel:
            updates["ticket_logs_channel_id"] = logs_channel.id
        if ratings_channel:
            updates["ticket_ratings_channel_id"] = ratings_channel.id
        if support_role:
            updates["ticket_support_role_id"] = support_role.id

        if not updates:
            await interaction.followup.send("⚠️ Keine Parameter übergeben.", ephemeral=True)
            return

        await self.db.update_settings(interaction.guild_id, **updates)

        embed = discord.Embed(
            title="✅ Ticket-Einstellungen aktualisiert",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        if category:
            embed.add_field(name="Kategorie", value=category.name, inline=True)
        if logs_channel:
            embed.add_field(name="Log-Kanal", value=logs_channel.mention, inline=True)
        if ratings_channel:
            embed.add_field(name="Bewertungs-Kanal", value=ratings_channel.mention, inline=True)
        if support_role:
            embed.add_field(name="Support-Rolle", value=support_role.mention, inline=True)

        embed.set_footer(text=f"ROA Dashboard • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="github", description="Legt den GitHub Repository-Link für den /github Befehl fest")
    @app_commands.describe(url="Der vollständige Link zum GitHub Repository (z. B. https://github.com/ImperatorKeksi/roa-community-bot)")
    @app_commands.default_permissions(administrator=True)
    async def setup_github(self, interaction: discord.Interaction, url: str):
        await interaction.response.defer(ephemeral=True)

        if not url.startswith("http://") and not url.startswith("https://"):
            url = f"https://{url}"

        await self.db.update_settings(interaction.guild_id, **{"github_url": url.strip()})

        embed = discord.Embed(
            title="✅ GitHub Link aktualisiert",
            description=f"Der Open-Source Link wurde auf **{url}** gesetzt.\nNutzer können ihn ab sofort mit `/github` aufrufen.",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"ROA Setup • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="skin_template", description="Legt die Bild-Vorlage für Custom Skin Tickets fest")
    @app_commands.describe(url="Bild-URL der Skin-Vorlage (z. B. Imgur- oder Discord-CDN Link)")
    @app_commands.default_permissions(administrator=True)
    async def setup_skin_template(self, interaction: discord.Interaction, url: str):
        await interaction.response.defer(ephemeral=True)
        if not url.startswith("http://") and not url.startswith("https://"):
            url = f"https://{url}"

        await self.db.update_settings(interaction.guild_id, **{"skin_template_url": url.strip()})

        embed = discord.Embed(
            title="✅ Custom Skin Vorlage aktualisiert",
            description=f"Die Vorlage wurde erfolgreich hinterlegt und wird ab sofort in jedem neuen Custom-Skin-Ticket angezeigt.",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_image(url=url.strip())
        embed.set_footer(text=f"ROA Setup • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="logsystem", description="Erstellt automatisch eine private Log-Kategorie und alle 3 Logging-Kanäle")
    @app_commands.default_permissions(administrator=True)
    async def setup_logsystem(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        if not guild:
            await interaction.followup.send("❌ Dieser Befehl kann nur auf einem Server ausgeführt werden.", ephemeral=True)
            return

        # 1. Rollen für geschützte Zugriffsrechte ermitteln
        role_leitung = guild.get_role(ROLE_ID_LEITUNG)
        role_tl = guild.get_role(ROLE_ID_TEAM_LEITUNG)
        role_stellv_tl = guild.get_role(ROLE_ID_STELLV_TEAM_LEITUNG)
        role_dev = guild.get_role(ROLE_ID_DISCORD_DEVELOPER)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                embed_links=True,
                attach_files=True,
                read_message_history=True,
                manage_channels=True
            )
        }
        for role in [role_leitung, role_tl, role_stellv_tl, role_dev]:
            if role:
                overwrites[role] = discord.PermissionOverwrite(
                    view_channel=True,
                    read_message_history=True,
                    send_messages=False
                )

        category_name = "🔒 ROA | LOGS & SYSTEM"
        existing_cat = discord.utils.get(guild.categories, name=category_name)
        if existing_cat:
            category = existing_cat
        else:
            category = await guild.create_category(name=category_name, overwrites=overwrites)

        # 2. Kanäle erstellen bzw. abrufen
        c_server = discord.utils.get(category.text_channels, name="🛡️・server-logs") or discord.utils.get(category.text_channels, name="server-logs")
        if not c_server:
            c_server = await category.create_text_channel(
                name="🛡️・server-logs",
                topic="Audit-Protokoll: Mitglieder, Rollen, Nachrichten, Voice, Moderation"
            )

        c_trans = discord.utils.get(category.text_channels, name="📑・ticket-transkripte") or discord.utils.get(category.text_channels, name="ticket-transkripte")
        if not c_trans:
            c_trans = await category.create_text_channel(
                name="📑・ticket-transkripte",
                topic="HTML-Chatverläufe & 1-10 Sterne Ticketbewertungen"
            )

        c_ticket = discord.utils.get(category.text_channels, name="🎫・ticket-logs") or discord.utils.get(category.text_channels, name="ticket-logs")
        if not c_ticket:
            c_ticket = await category.create_text_channel(
                name="🎫・ticket-logs",
                topic="Ticket-Ereignisse: Erstellt, Übernommen, Verschoben, Geschlossen"
            )

        # 3. Datenbank-Einstellungen aktualisieren
        await self.db.update_settings(
            guild.id,
            server_logs_channel_id=c_server.id,
            ticket_ratings_channel_id=c_trans.id,
            ticket_transcripts_channel_id=c_trans.id,
            ticket_logs_channel_id=c_ticket.id
        )

        embed = discord.Embed(
            title="🔒 Log-System erfolgreich eingerichtet",
            description=(
                f"Die private Log-Kategorie und alle 3 Logging-Kanäle sind einsatzbereit!\n\n"
                f"📁 **Kategorie:** {category.name}\n"
                f"🛡️ **Server-Logs:** {c_server.mention} (Audit-Logs, Bearbeitungen, Voice, Rollen)\n"
                f"📑 **Ticket-Transkripte:** {c_trans.mention} (HTML-Dateien & Bewertungen)\n"
                f"🎫 **Ticket-Logs:** {c_ticket.mention} (Erstellt, Claim, Zuweisung, Status)\n\n"
                f"🔐 **Berechtigungen:** Geschützt für Leitung, Teamleitung, Stellv. Teamleitung und Bot."
            ),
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"ROA Setup • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="serverlogs", description="Weist den Server-Audit-Log-Kanal manuell zu")
    @app_commands.describe(channel="Textkanal für Server-Audit-Logs (z. B. 🛡️・server-logs)")
    @app_commands.default_permissions(administrator=True)
    async def setup_serverlogs(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await interaction.response.defer(ephemeral=True)
        await self.db.update_settings(interaction.guild_id, server_logs_channel_id=channel.id)
        embed = discord.Embed(
            title="✅ Server-Logs Kanal festgelegt",
            description=f"Server-Audit-Events werden ab sofort in {channel.mention} protokolliert.",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"ROA Setup • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="ticketlogs", description="Weist den Ticket-Event-Log-Kanal manuell zu")
    @app_commands.describe(channel="Textkanal für Ticket-Logs (z. B. 🎫・ticket-logs)")
    @app_commands.default_permissions(administrator=True)
    async def setup_ticketlogs(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await interaction.response.defer(ephemeral=True)
        await self.db.update_settings(interaction.guild_id, ticket_logs_channel_id=channel.id)
        embed = discord.Embed(
            title="✅ Ticket-Logs Kanal festgelegt",
            description=f"Ticket-Aktivitäten (Erstellt, Claim, Schließen) werden ab sofort in {channel.mention} protokolliert.",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"ROA Setup • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="transcripts", description="Weist den Kanal für HTML-Transkripte und Bewertungen manuell zu")
    @app_commands.describe(channel="Textkanal für Transkripte (z. B. 📑・ticket-transkripte)")
    @app_commands.default_permissions(administrator=True)
    async def setup_transcripts(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await interaction.response.defer(ephemeral=True)
        await self.db.update_settings(
            interaction.guild_id,
            ticket_ratings_channel_id=channel.id,
            ticket_transcripts_channel_id=channel.id
        )
        embed = discord.Embed(
            title="✅ Transkript-Kanal festgelegt",
            description=f"HTML-Transkripte und Sterne-Bewertungen werden ab sofort in {channel.mention} archiviert.",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"ROA Setup • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="dashboard", description="Übersicht aller aktuellen Server-Einstellungen")
    @app_commands.default_permissions(administrator=True)
    async def setup_dashboard(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        cfg = await self.db.get_settings(interaction.guild_id)
        rl_cfg = await self.db.get_rangliste_settings(interaction.guild_id)

        embed = discord.Embed(
            title="⚙️ ROA Community Bot – Dashboard & Konfiguration",
            description="Hier siehst du alle aktuell gespeicherten Einstellungen. Alles wird direkt über Discord konfiguriert.",
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )

        # Willkommen
        w_chan = f"<#{cfg.get('welcome_channel_id')}>" if cfg.get("welcome_channel_id") else "*Nicht konfiguriert*"
        w_status = "✅ Aktiv" if cfg.get("welcome_enabled") else "❌ Deaktiviert"
        embed.add_field(name="👋 Willkommen", value=f"Kanal: {w_chan}\nStatus: {w_status}", inline=True)

        # Abschied
        l_chan = f"<#{cfg.get('leave_channel_id')}>" if cfg.get("leave_channel_id") else "*Nicht konfiguriert*"
        l_status = "✅ Aktiv" if cfg.get("leave_enabled") else "❌ Deaktiviert"
        embed.add_field(name="👋 Abschied", value=f"Kanal: {l_chan}\nStatus: {l_status}", inline=True)

        # Rangliste
        rl_chan = f"<#{rl_cfg.get('channel_id')}>" if rl_cfg and rl_cfg.get("channel_id") else "*Nicht konfiguriert*"
        rl_status = "⏸️ Pausiert" if (rl_cfg and rl_cfg.get("is_paused")) else "▶️ Läuft (alle 3 Min.)"
        embed.add_field(name="✨ Ranglisten-Rotation", value=f"Kanal: {rl_chan}\nStatus: {rl_status}", inline=True)

        # Dynamic Voice
        v_chan = f"<#{cfg.get('voice_hub_channel_id')}>" if cfg.get("voice_hub_channel_id") else "*Nicht konfiguriert*"
        embed.add_field(name="🔊 Dynamic Voice", value=f"Hub-Kanal: {v_chan}", inline=True)

        # Server-Audit-Logs
        s_logs = f"<#{cfg.get('server_logs_channel_id')}>" if cfg.get("server_logs_channel_id") else "*Nicht konfiguriert*"
        embed.add_field(name="🛡️ Server-Logs", value=f"Kanal: {s_logs}", inline=True)

        # Tickets
        t_logs = f"<#{cfg.get('ticket_logs_channel_id')}>" if cfg.get("ticket_logs_channel_id") else "*Nicht konfiguriert*"
        t_rates = f"<#{cfg.get('ticket_ratings_channel_id')}>" if cfg.get("ticket_ratings_channel_id") else "*Nicht konfiguriert*"
        
        # Spezifische Rollen
        r_sup = f"<@&{cfg['ticket_role_support']}>" if cfg.get("ticket_role_support") else "Standard"
        r_team = f"<@&{cfg['ticket_role_team']}>" if cfg.get("ticket_role_team") else "Standard"
        r_bau = f"<@&{cfg['ticket_role_bauteam']}>" if cfg.get("ticket_role_bauteam") else "Standard"
        r_event = f"<@&{cfg['ticket_role_eventteam']}>" if cfg.get("ticket_role_eventteam") else "Standard"
        r_skin = f"<@&{cfg['ticket_role_skin']}>" if cfg.get("ticket_role_skin") else "Standard"
        r_einheit = f"<@&{cfg['ticket_role_einheit']}>" if cfg.get("ticket_role_einheit") else "Standard"

        embed.add_field(
            name="🎫 Tickets & Logging-Kanäle",
            value=(
                f"• Transkripte (HTML): {t_rates}\n"
                f"• Ticket-Logs: {t_logs}\n"
                f"• Rollen-Pings: Support ({r_sup}), Team ({r_team}), Einheit ({r_einheit}), Skin ({r_skin})"
            ),
            inline=False
        )

        # Geburtstage
        b_chan = f"<#{cfg.get('birthday_channel_id')}>" if cfg.get("birthday_channel_id") else "*Nicht konfiguriert*"
        b_role = f"<@&{cfg.get('birthday_role_id')}>" if cfg.get("birthday_role_id") else "*Nicht zugewiesen*"
        embed.add_field(name="🎂 Geburtstagssystem", value=f"Kanal: {b_chan}\nRolle: {b_role}", inline=True)

        # Zahlenspiel
        c_chan = f"<#{cfg.get('counting_channel_id')}>" if cfg.get("counting_channel_id") else "*Nicht konfiguriert*"
        c_cur = cfg.get("counting_current", 0)
        c_high = cfg.get("counting_highscore", 0)
        embed.add_field(name="🔢 Zahlenspiel", value=f"Kanal: {c_chan}\nAktuell: **{c_cur}** | Highscore: **{c_high}**", inline=True)

        # Sicherheits-Falle (Anti-Bot Honeypot)
        trap_id = cfg.get("bot_trapping_channel_id") or CHANNEL_ID_BOT_TRAPPING
        trap_chan = f"<#{trap_id}>" if trap_id else "*Nicht konfiguriert*"
        embed.add_field(name="🪤 Sicherheits-Falle", value=f"Kanal: {trap_chan}\nStatus: ✅ Aktiv (Auto-Bann)", inline=True)

        # Support-Warteraum (Wartemusik)
        warteraum_id = cfg.get("warteraum_channel_id") or CHANNEL_ID_SUPPORT_WARTERAUM
        w_chan = f"<#{warteraum_id}>" if warteraum_id else "*Nicht konfiguriert*"
        embed.add_field(name="🎵 Support-Wartemusik", value=f"Kanal: {w_chan}\nStatus: ✅ Auto-Play (Lofi)", inline=True)

        embed.set_footer(text=f"ROA Dashboard • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @setup_group.command(name="warteraum", description="Weist den Support-Warteraum für die automatische Wartemusik zu")
    @app_commands.describe(channel="Der Sprachkanal für den Support-Warteraum (Standard: Warte-raum)")
    @app_commands.default_permissions(administrator=True)
    async def setup_warteraum(self, interaction: discord.Interaction, channel: Optional[discord.VoiceChannel] = None):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        if not guild:
            await interaction.followup.send("❌ Nur auf einem Server verfügbar.", ephemeral=True)
            return

        target_channel = channel or guild.get_channel(CHANNEL_ID_SUPPORT_WARTERAUM)
        if not target_channel:
            target_channel = discord.utils.get(guild.voice_channels, name="Warte-raum")

        if not target_channel:
            await interaction.followup.send("❌ Kein Sprachkanal gefunden. Bitte gib einen Kanal an.", ephemeral=True)
            return

        await self.db.update_settings(guild.id, warteraum_channel_id=target_channel.id)
        await interaction.followup.send(f"✅ Support-Warteraum für Wartemusik erfolgreich auf {target_channel.mention} gesetzt!", ephemeral=True)

    @setup_group.command(name="bottrap", description="Richtet den Honeypot-Kanal (Anti-Bot Falle) ein und sendet das Info-Embed")
    @app_commands.describe(channel="Der Kanal für die Bot-Falle (Standard: #bot-trapping)")
    @app_commands.default_permissions(administrator=True)
    async def setup_bottrap(self, interaction: discord.Interaction, channel: Optional[discord.TextChannel] = None):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        if not guild:
            await interaction.followup.send("❌ Dieser Befehl kann nur auf einem Server ausgeführt werden.", ephemeral=True)
            return

        target_channel = channel or guild.get_channel(CHANNEL_ID_BOT_TRAPPING)
        if not target_channel:
            target_channel = discord.utils.get(guild.text_channels, name="bot-trapping")

        if not target_channel:
            await interaction.followup.send("❌ Kein Kanal gefunden. Bitte gib einen Kanal an oder erstelle #bot-trapping.", ephemeral=True)
            return

        # In DB speichern
        await self.db.update_settings(guild.id, bot_trapping_channel_id=target_channel.id)

        # Alte Bot-Nachrichten im Kanal bereinigen
        deleted = 0
        try:
            async for m in target_channel.history(limit=25):
                if m.author.id == self.bot.user.id or "bot-falle" in (m.content or "").lower() or (m.embeds and any("bot-falle" in (e.title or "").lower() or "sicherheits-falle" in (e.title or "").lower() for e in m.embeds)):
                    try:
                        await m.delete()
                        deleted += 1
                    except Exception:
                        pass
        except Exception as e:
            logger.warning(f"Konnte alte Nachrichten in {target_channel.name} nicht löschen: {e}")

        # Offizielles Embed im ROA-Design erstellen
        embed = discord.Embed(
            title="🪤 Sicherheits-Falle (Anti-Bot)",
            description=(
                "Dieser Kanal dient als **Bot-Falle**.\n"
                "Jeder Bot-Account oder Spam-Account, der hier schreibt, wird **automatisch und dauerhaft gebannt**.\n\n"
                "Bitte schreibe hier **nichts**."
            ),
            color=COLOR_DANGER
        )
        embed.set_footer(text=f"ROA Community • {DEV_FOOTER}")

        try:
            msg = await target_channel.send(embed=embed)
            try:
                await msg.pin()
                await asyncio.sleep(1)
                async for pm in target_channel.history(limit=5):
                    if pm.type == discord.MessageType.pins_add:
                        try:
                            await pm.delete()
                        except Exception:
                            pass
            except Exception:
                pass
            await interaction.followup.send(f"✅ Sicherheits-Falle erfolgreich in {target_channel.mention} eingerichtet ({deleted} alte Nachrichten entfernt)!", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Fehler beim Senden des Embeds in {target_channel.mention}: {e}", ephemeral=True)

    backup_group = app_commands.Group(name="backup", description="Verwaltung von Datenbank-Backups")

    @backup_group.command(name="create", description="Erstellt sofort ein vollständiges Backup der Datenbank und sendet es")
    @app_commands.default_permissions(administrator=True)
    async def create_backup(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"roa_backup_{timestamp}.db"
        backup_path = os.path.join(self.backup_dir, backup_filename)

        if not os.path.exists(DB_PATH):
            await interaction.followup.send("❌ Keine Quelldatenbank gefunden.", ephemeral=True)
            return

        try:
            if os.path.exists(backup_path):
                os.remove(backup_path)
            await self.db.create_backup(backup_path)
            file = discord.File(backup_path, filename=backup_filename)

            embed = discord.Embed(
                title="💾 Datenbank-Backup erfolgreich erstellt",
                description=(
                    f"Dateiname: `{backup_filename}`\n"
                    f"Speicherort auf Server: `{backup_path}`\n\n"
                    "Die vollständige SQLite-Datenbank ist als Anhang beigefügt."
                ),
                color=COLOR_SUCCESS,
                timestamp=datetime.now()
            )
            embed.set_footer(text=f"ROA Backup-System • {DEV_FOOTER}")
            await interaction.followup.send(embed=embed, file=file, ephemeral=True)
        except Exception as e:
            logger.error(f"Fehler bei Backup-Erstellung: {e}")
            await interaction.followup.send(f"❌ Fehler bei der Backup-Erstellung: {e}", ephemeral=True)

    @backup_group.command(name="list", description="Listet alle gespeicherten Backups auf dem Server auf")
    @app_commands.default_permissions(administrator=True)
    async def list_backups(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        files = sorted(os.listdir(self.backup_dir), reverse=True)
        db_files = [f for f in files if f.endswith(".db")]

        if not db_files:
            await interaction.followup.send("ℹ️ Es sind noch keine Backups im Backup-Verzeichnis vorhanden.", ephemeral=True)
            return

        lines = []
        for f in db_files[:15]:
            path = os.path.join(self.backup_dir, f)
            size_kb = os.path.getsize(path) / 1024
            lines.append(f"📦 `{f}` ({size_kb:.1f} KB)")

        embed = discord.Embed(
            title="💾 Gespeicherte Backups",
            description="\n".join(lines),
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"Insgesamt {len(db_files)} Backups gespeichert • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="ban", description="Bannt einen Nutzer und sendet ihm den Entbannungsantrag per DM")
    @app_commands.describe(member="Der zu bannende Nutzer", grund="Grund für den Bann")
    @app_commands.default_permissions(ban_members=True)
    async def ban_user(self, interaction: discord.Interaction, member: discord.Member, grund: str):
        if member.top_role >= interaction.user.top_role and interaction.guild.owner_id != interaction.user.id:
            await interaction.response.send_message("❌ Du kannst diesen Nutzer nicht bannen (Rollenhierarchie).", ephemeral=True)
            return

        if member.id == self.bot.user.id:
            await interaction.response.send_message("❌ Der Bot kann sich nicht selbst bannen.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        now_ts = int(datetime.now().timestamp())
        # In DB speichern
        await self.db.save_ban_record(
            user_id=member.id,
            guild_id=interaction.guild_id,
            ban_reason=grund,
            banned_by_id=interaction.user.id,
            banned_by_name=str(interaction.user)
        )

        # DM vor dem Bann senden
        from cogs.logs import BanAppealDMView
        dm_sent = False
        try:
            dm_embed = discord.Embed(
                title="⚖️ Republic of Aurek — Bann-Mitteilung",
                description=(
                    f"Hallo **{member.name}**,\n\n"
                    f"du wurdest vom **Republic of Aurek** Community-Server gebannt.\n\n"
                    f"**Grund:**\n`{grund}`\n\n"
                    f"**Gebannt von:** {interaction.user.mention}\n"
                    f"**Zeitpunkt:** <t:{now_ts}:F>\n\n"
                    f"═══════════════════════════════════\n"
                    f"📌 **Möglichkeit zur Entbannung:**\n"
                    f"Falls du der Meinung bist, dass dieser Bann ungerechtfertigt war, oder du dich entschuldigen und eine zweite Chance erhalten möchtest, kannst du einen offiziellen **Entbannungsantrag** stellen.\n\n"
                    f"Klicke unten auf **„📝 Google Formular öffnen“** und fülle den Antrag wahrheitsgemäß aus. Die Republic of Aurek Teamleitung prüft alle eingegangenen Anträge sorgfältig!"
                ),
                color=COLOR_DANGER,
                timestamp=datetime.now()
            )
            dm_embed.set_footer(text=f"ROA Community • {DEV_FOOTER}")
            view = BanAppealDMView(self.bot, self.db)
            await member.send(embed=dm_embed, view=view)
            dm_sent = True
        except Exception as e:
            logger.warning(f"Konnte DM nicht vor Bann an {member} senden: {e}")

        # Mitglied bannen
        try:
            await member.ban(reason=f"{grund} (Gebannt von {interaction.user})")
            dm_hint = " und die Entbannungs-DM wurde erfolgreich zugestellt." if dm_sent else ", aber DMs konnten nicht zugestellt werden (DMs blockiert)."
            await interaction.followup.send(f"✅ **{member}** (`{member.id}`) wurde erfolgreich gebannt{dm_hint}", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Fehler beim Bannen von {member}: {e}", ephemeral=True)

    async def context_ban_user(self, interaction: discord.Interaction, member: discord.Member):
        if member.top_role >= interaction.user.top_role and interaction.guild.owner_id != interaction.user.id:
            await interaction.response.send_message("❌ Du kannst diesen Nutzer nicht bannen (Rollenhierarchie).", ephemeral=True)
            return
        if member.id == self.bot.user.id:
            await interaction.response.send_message("❌ Der Bot kann sich nicht selbst bannen.", ephemeral=True)
            return

        modal = ContextBanModal(self.bot, self.db, member)
        await interaction.response.send_modal(modal)


class ContextBanModal(ui.Modal, title="Nutzer bannen & DM senden"):
    grund = ui.TextInput(
        label="Grund für den Bann",
        placeholder="z. B. Trolling, Beleidigung, Verstoß gegen Regeln...",
        style=discord.TextStyle.paragraph,
        min_length=3,
        max_length=500,
        required=True
    )

    def __init__(self, bot: commands.Bot, db: Database, target_member: discord.Member):
        super().__init__()
        self.bot = bot
        self.db = db
        self.target_member = target_member

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        member = self.target_member
        grund = self.grund.value

        now_ts = int(datetime.now().timestamp())
        # 1. In DB speichern
        await self.db.save_ban_record(
            user_id=member.id,
            guild_id=interaction.guild_id,
            ban_reason=grund,
            banned_by_id=interaction.user.id,
            banned_by_name=str(interaction.user)
        )

        # 2. DM vor dem Bann senden (garantiert Zustellung solange der Nutzer auf dem Server ist)
        from cogs.logs import BanAppealDMView
        dm_sent = False
        try:
            dm_embed = discord.Embed(
                title="⚖️ Republic of Aurek — Bann-Mitteilung",
                description=(
                    f"Hallo **{member.name}**,\n\n"
                    f"du wurdest vom **Republic of Aurek** Community-Server gebannt.\n\n"
                    f"**Grund:**\n`{grund}`\n\n"
                    f"**Gebannt von:** {interaction.user.mention}\n"
                    f"**Zeitpunkt:** <t:{now_ts}:F>\n\n"
                    f"═══════════════════════════════════\n"
                    f"📌 **Möglichkeit zur Entbannung:**\n"
                    f"Falls du der Meinung bist, dass dieser Bann ungerechtfertigt war, oder du dich entschuldigen und eine zweite Chance erhalten möchtest, kannst du einen offiziellen **Entbannungsantrag** stellen.\n\n"
                    f"Klicke unten auf **„📝 Google Formular öffnen“** und fülle den Antrag wahrheitsgemäß aus. Die Republic of Aurek Teamleitung prüft alle eingegangenen Anträge sorgfältig!"
                ),
                color=COLOR_DANGER,
                timestamp=datetime.now()
            )
            dm_embed.set_footer(text=f"ROA Community • {DEV_FOOTER}")
            view = BanAppealDMView(self.bot, self.db)
            await member.send(embed=dm_embed, view=view)
            dm_sent = True
        except Exception as e:
            logger.warning(f"Konnte DM nicht vor Bann an {member} senden: {e}")

        # 3. Mitglied bannen
        try:
            await member.ban(reason=f"{grund} (Gebannt von {interaction.user})")
            dm_hint = " und die Entbannungs-DM wurde erfolgreich zugestellt." if dm_sent else ", aber DMs konnten nicht zugestellt werden (DMs blockiert)."
            await interaction.followup.send(f"✅ **{member}** (`{member.id}`) wurde erfolgreich gebannt{dm_hint}", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Fehler beim Bannen von {member}: {e}", ephemeral=True)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        """Honeypot-Listener: Erkennt Nachrichten im #bot-trapping Kanal und bannt Spambots sofort."""
        # 1. Nur Server-Nachrichten prüfen
        if not message.guild or not message.channel:
            return

        # 2. Prüfen, ob dieser Kanal als Bot-Falle konfiguriert ist
        cfg = await self.db.get_settings(message.guild.id)
        trap_channel_id = cfg.get("bot_trapping_channel_id") or CHANNEL_ID_BOT_TRAPPING
        if message.channel.id != trap_channel_id:
            return

        # 3. Eigenen Bot ignorieren
        if message.author.id == self.bot.user.id:
            return

        # 4. Schutz vor Selbstbann: Server-Besitzer, Entwickler & Teammitglieder sind immun
        is_immune = (
            message.author.id == message.guild.owner_id
            or str(message.author.id) == str(DEV_DISCORD_ID)
            or (isinstance(message.author, discord.Member) and (
                message.author.guild_permissions.administrator
                or message.author.guild_permissions.manage_guild
                or any(r.id in (ROLE_ID_LEITUNG, ROLE_ID_TEAM_LEITUNG, ROLE_ID_STELLV_TEAM_LEITUNG, ROLE_ID_TEAM, ROLE_ID_DISCORD_DEVELOPER) for r in message.author.roles)
            ))
        )
        if is_immune:
            logger.info(f"Honeypot-Schutz: Team/Admin {message.author} hat in #{message.channel.name} geschrieben (wird nicht gebannt).")
            return

        # 5. Ausgelöste Nachricht sofort löschen (verhindert Verbreitung von Phishing-/Scam-Links)
        author = message.author
        content_preview = message.content[:400] if message.content else "[Kein Text/Anhang]"
        try:
            await message.delete()
        except Exception as e:
            logger.warning(f"Konnte Honeypot-Nachricht von {author} in #{message.channel.name} nicht löschen: {e}")

        # 6. Bann-Begründung und Zeitstempel definieren
        ban_reason = f"[Sicherheits-Falle] Unerlaubte Nachricht in #{message.channel.name} gesendet (Anti-Bot Honeypot)"
        now_ts = int(datetime.now().timestamp())

        # 7. DM vor dem Bann an menschliche Nutzer senden (Bots erhalten keine DM)
        from cogs.logs import BanAppealDMView
        if isinstance(author, discord.Member) and not author.bot:
            try:
                dm_embed = discord.Embed(
                    title="⚖️ Republic of Aurek — Sicherheits-Bann",
                    description=(
                        f"Hallo **{author.name}**,\n\n"
                        f"du wurdest vom **Republic of Aurek** Community-Server gebannt.\n\n"
                        f"**Grund:**\n`{ban_reason}`\n\n"
                        f"**Ausgelöst durch:** Sicherheits-Kanal {message.channel.mention}\n"
                        f"**Zeitpunkt:** <t:{now_ts}:F>\n\n"
                        f"═══════════════════════════════════\n"
                        f"📌 **Möglichkeit zur Entbannung:**\n"
                        f"Falls du ein echter Spieler bist und die Warnung im Kanal übersehen hast, kannst du einen offiziellen **Entbannungsantrag** stellen.\n\n"
                        f"Klicke unten auf **„📝 Google Formular öffnen“** und erkläre den Vorfall. Die Republic of Aurek Teamleitung prüft alle eingegangenen Anträge!"
                    ),
                    color=COLOR_DANGER,
                    timestamp=datetime.now()
                )
                dm_embed.set_footer(text=f"ROA Community • {DEV_FOOTER}")
                view = BanAppealDMView(self.bot, self.db)
                await author.send(embed=dm_embed, view=view)
            except Exception as e:
                logger.info(f"Konnte Honeypot-DM nicht an {author} zustellen: {e}")

        # 8. In DB speichern
        try:
            await self.db.save_ban_record(
                user_id=author.id,
                guild_id=message.guild.id,
                ban_reason=ban_reason,
                banned_by_id=self.bot.user.id,
                banned_by_name=str(self.bot.user)
            )
        except Exception as e:
            logger.error(f"Fehler beim Speichern des Honeypot-Banns in DB: {e}")

        # 9. Account dauerhaft bannen und Nachrichten der letzten 24h bereinigen
        try:
            await message.guild.ban(author, reason=ban_reason, delete_message_seconds=86400)
            logger.warning(f"🚨 HONEYPOT AUSGELÖST: {author} ({author.id}) wurde automatisch dauerhaft gebannt!")
        except Exception as e:
            logger.error(f"Fehler beim Ausführen des Honeypot-Banns gegen {author}: {e}")
            return

        # 10. Audit-Log an den Server-Log-Kanal senden
        try:
            server_logs_channel_id = cfg.get("server_logs_channel_id")
            if server_logs_channel_id:
                log_chan = message.guild.get_channel(server_logs_channel_id)
                if log_chan:
                    log_embed = discord.Embed(
                        title="🪤 Sicherheits-Falle ausgelöst (Anti-Bot Honeypot)",
                        description=(
                            f"Ein verdächtiger Account hat in {message.channel.mention} geschrieben und wurde **sofort automatisch dauerhaft gebannt**.\n\n"
                            f"👤 **Account:** {author.mention} (`{author.name}` | ID: `{author.id}`)\n"
                            f"🤖 **Bot-Account:** {'Ja' if author.bot else 'Nein'}\n"
                            f"⏰ **Zeitpunkt:** <t:{now_ts}:F> (<t:{now_ts}:R>)\n\n"
                            f"💬 **Gelöschte Nachricht:**\n```{content_preview}```\n"
                            f"🧹 **Aktion:** Sofortiger Server-Ausschluss & Bereinigung aller Nachrichten der letzten 24 Stunden."
                        ),
                        color=COLOR_DANGER,
                        timestamp=datetime.now()
                    )
                    log_embed.set_footer(text=f"Anti-Bot System • User-ID: {author.id} • {DEV_FOOTER}")
                    await log_chan.send(embed=log_embed)
        except Exception as e:
            logger.error(f"Fehler beim Senden des Honeypot-Audit-Logs: {e}")


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Admin(bot, db))
