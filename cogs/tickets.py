"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/tickets.py
BESCHREIBUNG:   Enterprise-Ticket- & Bewerbungssystem für Support,
                Server-Team, Bau-Team, Event-Team und Custom Skins.
                - Begründungspflicht via Modal beim Ticket-Öffnen
                - Granulare Rollen-Pings pro Kategorie (/tickets role)
                - 100% Reboot-persistente Steuerungs-Buttons (Claim, Transfer, Add User, Close)
                - Pflicht-Schließungsbegründung via Modal
                - 1 bis 10 Sterne Kundenbewertungssystem mit Feedback
                - Vollständige Text-Transkripte und Archivierung im Log-Kanal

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
from typing import Optional, List
from datetime import datetime
import io
import os

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_DANGER, TICKET_CATEGORIES, DEV_FOOTER,
    ROLE_ID_LEITUNG, ROLE_ID_TEAM_LEITUNG, ROLE_ID_STELLV_TEAM_LEITUNG, ROLE_ID_SUPPORT, ROLE_ID_FRAKTIONSVERWALTUNG
)
from database.db import Database

logger = logging.getLogger("roa.tickets")


def get_unit_leader_role(guild: discord.Guild, unit_str: str) -> Optional[discord.Role]:
    """Findet die offizielle Einheitsleiter-Rolle passend zur Einheiteneingabe."""
    unit_lower = unit_str.lower()
    if "medical" in unit_lower or "medic" in unit_lower:
        match_key = "medical"
    elif "605" in unit_lower:
        match_key = "605th"
    elif "27" in unit_lower:
        match_key = "27st"
    elif "schock" in unit_lower or "st" in unit_lower.split():
        match_key = "schocktruppen"
    elif "navy" in unit_lower or "flotte" in unit_lower or "avp" in unit_lower:
        match_key = "navy"
    elif "engin" in unit_lower or "ec" in unit_lower.split():
        match_key = "engin"
    else:
        match_key = None

    for role in guild.roles:
        r_name = role.name.lower()
        if "einheits leiter" in r_name and "stellv" not in r_name:
            if match_key and match_key in r_name:
                return role
            for word in unit_lower.split():
                if len(word) >= 3 and word in r_name:
                    return role
    return None


# ==========================================
# 1. MODALS ZUR TICKET-ERSTELLUNG (BEGRÜNDUNG)
# ==========================================
class BaseTicketModal(ui.Modal):
    def __init__(self, bot: commands.Bot, db: Database, ticket_type: str):
        self.bot = bot
        self.db = db
        self.ticket_type = ticket_type
        cat_info = TICKET_CATEGORIES.get(ticket_type, TICKET_CATEGORIES["support"])
        super().__init__(title=f"Ticket: {cat_info['label'][:40]}")

        if ticket_type == "support":
            self.thema = ui.TextInput(label="Thema / Betreff", placeholder="z. B. Frage zu Regeln, Spieler-Meldung...", max_length=100, required=True)
            self.begruendung = ui.TextInput(label="Genaue Begründung & Anliegen", style=discord.TextStyle.paragraph, placeholder="Beschreibe dein Anliegen möglichst detailliert...", required=True)
            self.add_item(self.thema)
            self.add_item(self.begruendung)

        elif ticket_type in ["team", "bauteam", "eventteam"]:
            self.personalien = ui.TextInput(label="Alter & IC-Name", placeholder="z. B. 19 Jahre | CT-1234 Keks", max_length=100, required=True)
            self.erfahrung = ui.TextInput(label="Erfahrungen in diesem Bereich", style=discord.TextStyle.paragraph, placeholder="Hast du Vorerfahrung auf anderen Servern?", required=True)
            self.motivation = ui.TextInput(label="Warum möchtest du zu Aurek?", style=discord.TextStyle.paragraph, placeholder="Was zeichnet dich aus?", required=True)
            self.add_item(self.personalien)
            self.add_item(self.erfahrung)
            self.add_item(self.motivation)

        elif ticket_type == "einheit":
            self.ic_name = ui.TextInput(label="IC-Name & aktueller Rang", placeholder="z. B. CT-1234 Keks | Sergeant", max_length=100, required=True)
            self.einheit = ui.TextInput(label="Gewünschte Einheit", placeholder="z. B. 605th Bataillon, 27st, Navy, ST...", max_length=100, required=True)
            self.position = ui.TextInput(label="Angestrebte Position (EL oder Stellv.)", placeholder="z. B. Einheitsleitung oder Stellv. Einheitsleitung", max_length=100, required=True)
            self.erfahrung = ui.TextInput(label="Führungserfahrung & Qualifikation", style=discord.TextStyle.paragraph, placeholder="Welche Führungserfahrung bringst du mit?", required=True)
            self.konzept = ui.TextInput(label="Konzept & Pläne für die Einheit", style=discord.TextStyle.paragraph, placeholder="Was möchtest du in der Einheit aufbauen/verbessern?", required=True)
            self.add_item(self.ic_name)
            self.add_item(self.einheit)
            self.add_item(self.position)
            self.add_item(self.erfahrung)
            self.add_item(self.konzept)

        elif ticket_type == "skin":
            self.skin_ic = ui.TextInput(
                label="IC-Name & Rang",
                placeholder="z. B. CT-5555 Fives | Captain",
                max_length=100,
                required=True
            )
            self.skin_model = ui.TextInput(
                label="Gewünschtes Rüstungs-Modell",
                placeholder="z. B. Phase 2 Klon, ARC Rüstung, ARF, Pilot...",
                max_length=100,
                required=True
            )
            self.skin_details = ui.TextInput(
                label="Erste Notizen / Wünsche (Optional)",
                style=discord.TextStyle.paragraph,
                placeholder="Attachments, Einheitenfarben und Vorlagen wählst du gleich im Ticket per Dropdown!",
                required=False
            )
            self.add_item(self.skin_ic)
            self.add_item(self.skin_model)
            self.add_item(self.skin_details)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            await interaction.response.defer(ephemeral=True)
            guild = interaction.guild
            if not guild:
                await interaction.followup.send("❌ Dieser Befehl kann nur auf einem Server ausgeführt werden.", ephemeral=True)
                return

            logger.info(f"Erstelle Ticket ({self.ticket_type}) für {interaction.user} (ID: {interaction.user.id})...")
            cfg = await self.db.get_settings(guild.id)

            # Kategorie ermitteln
            category = None
            if cfg.get("ticket_category_id"):
                category = guild.get_channel(cfg["ticket_category_id"])

            cat_info = TICKET_CATEGORIES.get(self.ticket_type, TICKET_CATEGORIES["support"])
            prefix = cat_info["prefix"]
            clean_name = interaction.user.name.lower().replace(" ", "-")[:15]
            channel_name = f"{prefix}-{clean_name}"

            # Rollen ermitteln, die gepingt und berechtigt werden sollen
            roles_to_ping = []

            if self.ticket_type == "support":
                r_id = cfg.get("ticket_role_support") or ROLE_ID_SUPPORT
                r = guild.get_role(r_id)
                if r: roles_to_ping.append(r)
            elif self.ticket_type == "team":
                # AlDarkVikex: Bei Team Bewerbung Team Leitung sowie Stellv.
                tl_id = cfg.get("ticket_role_team") or ROLE_ID_TEAM_LEITUNG
                r1 = guild.get_role(tl_id)
                r2 = guild.get_role(ROLE_ID_STELLV_TEAM_LEITUNG)
                if r1 and r1 not in roles_to_ping: roles_to_ping.append(r1)
                if r2 and r2 not in roles_to_ping: roles_to_ping.append(r2)
            elif self.ticket_type == "einheit":
                # AlDarkVikex: Für Einheit bewerben Projektleitung & Fraktionsteam
                r_leitung = guild.get_role(ROLE_ID_LEITUNG)
                r_fraktion = guild.get_role(ROLE_ID_FRAKTIONSVERWALTUNG)
                if r_leitung and r_leitung not in roles_to_ping: roles_to_ping.append(r_leitung)
                if r_fraktion and r_fraktion not in roles_to_ping: roles_to_ping.append(r_fraktion)

                # Optionale Admin-Konfigurationsrolle
                if cfg.get("ticket_role_einheit"):
                    r_custom = guild.get_role(cfg["ticket_role_einheit"])
                    if r_custom and r_custom not in roles_to_ping: roles_to_ping.append(r_custom)

                # AlDarkVikex: Für Stellv. zusätzlich der jeweilige Einheitsleiter
                pos_lower = self.position.value.lower()
                is_stellv = any(k in pos_lower for k in ["stellv", "vize", "2.", "zweiter", "co"])
                if is_stellv:
                    el_role = get_unit_leader_role(guild, self.einheit.value)
                    if el_role and el_role not in roles_to_ping:
                        roles_to_ping.append(el_role)
            elif self.ticket_type == "bauteam":
                r_id = cfg.get("ticket_role_bauteam") or ROLE_ID_TEAM_LEITUNG
                r = guild.get_role(r_id)
                if r: roles_to_ping.append(r)
            elif self.ticket_type == "eventteam":
                r_id = cfg.get("ticket_role_eventteam") or ROLE_ID_TEAM_LEITUNG
                r = guild.get_role(r_id)
                if r: roles_to_ping.append(r)
            elif self.ticket_type == "skin":
                r_id = cfg.get("ticket_role_skin") or ROLE_ID_TEAM_LEITUNG
                r = guild.get_role(r_id)
                if r: roles_to_ping.append(r)

            # Bot Member ermitteln
            me = guild.me or guild.get_member(self.bot.user.id)

            # Rollen-Rechte aufbauen
            overwrites = {
                guild.default_role: discord.PermissionOverwrite(read_messages=False, view_channel=False),
                interaction.user: discord.PermissionOverwrite(read_messages=True, view_channel=True, send_messages=True, attach_files=True, embed_links=True),
            }
            if me:
                overwrites[me] = discord.PermissionOverwrite(read_messages=True, view_channel=True, send_messages=True, manage_channels=True, manage_messages=True)

            for r in roles_to_ping:
                overwrites[r] = discord.PermissionOverwrite(read_messages=True, view_channel=True, send_messages=True, attach_files=True)

            ticket_channel = await guild.create_text_channel(
                name=channel_name,
                category=category,
                overwrites=overwrites,
                topic=f"Ticket von {interaction.user} (ID: {interaction.user.id}) | Typ: {cat_info['label']}"
            )

            # Begründung zusammenfassen
            reason_summary = ""
            if self.ticket_type == "support":
                reason_summary = f"**Thema:** {self.thema.value}\n**Begründung:**\n{self.begruendung.value}"
            elif self.ticket_type in ["team", "bauteam", "eventteam"]:
                reason_summary = (
                    f"**Alter & IC:** {self.personalien.value}\n\n"
                    f"**Erfahrungen:**\n{self.erfahrung.value}\n\n"
                    f"**Motivation:**\n{self.motivation.value}"
                )
            elif self.ticket_type == "einheit":
                reason_summary = (
                    f"👤 **IC-Name & Rang:** {self.ic_name.value}\n"
                    f"🛡️ **Gewünschte Einheit:** {self.einheit.value}\n"
                    f"⭐ **Angestrebte Position:** {self.position.value}\n\n"
                    f"📋 **Führungserfahrung:**\n{self.erfahrung.value}\n\n"
                    f"🎯 **Konzept & Pläne:**\n{self.konzept.value}"
                )
            elif self.ticket_type == "skin":
                details_text = self.skin_details.value.strip() if self.skin_details.value else "*Keine zusätzlichen Anmerkungen*"
                reason_summary = (
                    f"👤 **IC-Name & Rang:** {self.skin_ic.value}\n"
                    f"🪖 **Rüstungs-Modell:** {self.skin_model.value}\n"
                    f"📝 **Erste Notizen:** {details_text}\n\n"
                    f"💡 *Attachments, Einheitenfarben und Vorlagen werden unten im Chat konfiguriert.*"
                )

            # In DB speichern
            await self.db.create_ticket(
                channel_id=ticket_channel.id,
                guild_id=guild.id,
                user_id=interaction.user.id,
                ticket_type=self.ticket_type,
                reason=reason_summary
            )

            # Begrüßungs-Embed im Ticket
            embed = discord.Embed(
                title=f"{cat_info['emoji']} {cat_info['label']}",
                description=(
                    f"Willkommen {interaction.user.mention} in deinem Ticket!\n"
                    f"Ein zuständiges Teammitglied wird sich in Kürze um dein Anliegen kümmern.\n\n"
                    f"### 📋 Eingereichte Angaben & Begründung:\n{reason_summary}"
                ),
                color=COLOR_PRIMARY,
                timestamp=datetime.now()
            )
            embed.set_footer(text=f"ROA Support • {DEV_FOOTER}")

            view = TicketControlView(self.bot, self.db)
            ping_content = f"{interaction.user.mention} {' '.join(r.mention for r in roles_to_ping)}".strip()
            control_msg = await ticket_channel.send(content=ping_content, embed=embed, view=view)
            try:
                await control_msg.pin()
            except Exception:
                pass

            # Spezielle Vorlagen & Farbtabellen für Custom Skins
            if self.ticket_type == "skin":
                skins_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "skins")

                guide_embed = discord.Embed(
                    title="🎨 Offizielle ROA Custom-Skin Vorlagen & Farbvorgaben",
                    description=(
                        "Willkommen im Design-Department der **Republic of Aurek**!\n\n"
                        "📌 **Offizielle Vorgabe der Serverleitung:**\n"
                        "> *„Ihr könnt euren Skin frei gestalten – Voraussetzung ist jedoch die Verwendung der offiziellen Einheitenfarben, damit man im RP sofort sieht, zu welcher Einheit ihr gehört!“*\n\n"
                        "📥 **Alle Vorlagen und Farbtabellen wurden für dich unten angehängt.**\n"
                        "Du kannst die Bilder direkt herunterladen, bemalen und deine fertige Textur hier hochladen!\n\n"
                        "👇 **Nutze das Menü unten**, um einzelne Vorlagen oder Details aufzurufen:"
                    ),
                    color=COLOR_PRIMARY
                )
                guide_embed.add_field(
                    name="🛡️ Infanterie & Spezialfarben",
                    value=(
                        "• **27st:** `#2A8B7A`\n"
                        "• **605th:** `#2412AE`\n"
                        "• **ST (Schocktruppen):** `#851E1E`\n"
                        "• **Medic:** `#033A06`\n"
                        "• **EC:** `#C87B38`\n"
                        "• **Flametrooper:** `#9B5F2B`\n"
                        "• **Kamino:** `#474747` | **K9:** `#6C6C6C`"
                    ),
                    inline=True
                )
                guide_embed.add_field(
                    name="✈️ Staffeln & Flotte",
                    value=(
                        "• **Blaustaffel:** `#391FFF`\n"
                        "• **Goldstaffel:** `#D4AF37`\n"
                        "• **Schattenstaffel:** `#3A3A3A`\n"
                        "• **Senat Commando:** `#5A5CFF`\n"
                        "• **Clone Regement:** `#CFCFCF`"
                    ),
                    inline=True
                )
                guide_embed.set_footer(text=f"ROA Skin Department • {DEV_FOOTER}")

                # 1. Interaktiver Skin-Konfigurator mit Dropdown-Menüs
                config_embed = discord.Embed(
                    title="⚙️ Interaktiver Skin-Konfigurator",
                    description=(
                        "Wähle hier direkt deine Konfiguration über die Menüs aus:\n\n"
                        "1️⃣ **Rüstungs-Modell** — Klon Phase 2, ARC mit Gear, ARF, Pilot\n"
                        "2️⃣ **Attachments** — Pauldron, Kama, Visor, Pouches (Mehrfachauswahl)\n"
                        "3️⃣ **Einheit & Farbauswahl** — Offizielle HEX-Farben aller 13 Fraktionen\n\n"
                        "Deine Auswahl wird automatisch für das Team im Ticket festgehalten!"
                    ),
                    color=COLOR_PRIMARY
                )
                config_embed.set_footer(text=f"ROA Skin Department • {DEV_FOOTER}")
                config_view = SkinConfiguratorView()
                await ticket_channel.send(embed=config_embed, view=config_view)

                # 2. Interaktive Galerie-Vorschau
                gallery_view = SkinGalleryView()
                await ticket_channel.send(embed=guide_embed, view=gallery_view)

                # Vorlagen & Farbtabellen als Dateien anhängen
                template_files = []
                for fn in ["template_phase2.jpg", "template_arc.jpg", "template_arf.jpg", "template_pilot.jpg", "template_attachments.jpg"]:
                    fp = os.path.join(skins_dir, fn)
                    if os.path.exists(fp):
                        template_files.append(discord.File(fp, filename=fn))

                color_files = []
                for fn in ["colors_part1.jpg", "colors_part2.jpg"]:
                    fp = os.path.join(skins_dir, fn)
                    if os.path.exists(fp):
                        color_files.append(discord.File(fp, filename=fn))

                if template_files:
                    await ticket_channel.send(
                        content="📁 **Offizielle Rüstungs-Vorlagen & Attachments (Antippen / Rechtsklick zum Speichern):**",
                        files=template_files
                    )
                if color_files:
                    await ticket_channel.send(
                        content="🎨 **Offizielle Einheiten-Farbtabellen (HEX-Werte):**",
                        files=color_files
                    )

            await interaction.followup.send(
                f"✅ Dein Ticket wurde erfolgreich erstellt: {ticket_channel.mention}",
                ephemeral=True
            )
            logger.info(f"Ticket erfolgreich erstellt: {ticket_channel.name} ({ticket_channel.id}) für {interaction.user}")

        except Exception as e:
            logger.error(f"Fehler bei Ticket-Erstellung: {e}", exc_info=True)
            try:
                if not interaction.response.is_done():
                    await interaction.response.send_message(f"❌ Fehler beim Erstellen des Tickets: {e}", ephemeral=True)
                else:
                    await interaction.followup.send(f"❌ Fehler beim Erstellen des Tickets: {e}", ephemeral=True)
            except Exception:
                pass

    async def on_error(self, interaction: discord.Interaction, error: Exception) -> None:
        logger.error(f"Unbehandelte Ausnahme im Ticket-Modal ({self.ticket_type}): {error}", exc_info=True)
        try:
            if not interaction.response.is_done():
                await interaction.response.send_message(f"❌ Fehler: {error}", ephemeral=True)
            else:
                await interaction.followup.send(f"❌ Fehler: {error}", ephemeral=True)
        except Exception:
            pass


# ==========================================
# 2. MODAL: USER ZUM TICKET HINZUFÜGEN
# ==========================================
class AddUserModal(ui.Modal, title="User zum Ticket hinzufügen"):
    user_input = ui.TextInput(
        label="Discord User-ID oder @Mention",
        placeholder="z. B. 123456789012345678 oder @Username",
        required=True
    )

    def __init__(self, bot: commands.Bot, channel: discord.TextChannel):
        super().__init__()
        self.bot = bot
        self.channel = channel

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        raw_val = self.user_input.value.strip()
        user_id = None

        if raw_val.startswith("<@") and raw_val.endswith(">"):
            raw_val = raw_val.replace("<@", "").replace("!", "").replace(">", "")
        
        try:
            user_id = int(raw_val)
        except ValueError:
            pass

        member = interaction.guild.get_member(user_id) if user_id else None
        if not member:
            # Versuche Namens-Suche
            member = discord.utils.find(lambda m: m.name.lower() == raw_val.lower() or (m.nick and m.nick.lower() == raw_val.lower()), interaction.guild.members)

        if not member:
            await interaction.followup.send("❌ Nutzer konnte nicht auf dem Server gefunden werden.", ephemeral=True)
            return

        await self.channel.set_permissions(member, read_messages=True, send_messages=True, attach_files=True, embed_links=True)
        await self.channel.send(f"➕ {interaction.user.mention} hat {member.mention} zum Ticket hinzugefügt.")
        await interaction.followup.send(f"✅ {member.mention} wurde erfolgreich zum Ticket hinzugefügt.", ephemeral=True)


# ==========================================
# 3. MODAL: TICKET SCHLIESSEN (PFLICHTBEGRÜNDUNG)
# ==========================================
class CloseReasonModal(ui.Modal, title="Ticket schließen – Begründung"):
    reason = ui.TextInput(
        label="Schließungsgrund / Lösung",
        style=discord.TextStyle.paragraph,
        placeholder="Warum wird dieses Ticket geschlossen? Wie wurde das Anliegen gelöst?",
        min_length=5,
        required=True
    )

    def __init__(self, bot: commands.Bot, db: Database, ticket_creator_id: int):
        super().__init__()
        self.bot = bot
        self.db = db
        self.ticket_creator_id = ticket_creator_id

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer()
        channel = interaction.channel
        guild = interaction.guild
        closer = interaction.user
        close_reason = self.reason.value

        ticket_data = await self.db.get_ticket(channel.id)
        if not ticket_data:
            await interaction.followup.send("❌ Ticket-Daten nicht in der Datenbank gefunden.", ephemeral=True)
            return

        # 1. Transkript erstellen
        messages = []
        async for m in channel.history(limit=500, oldest_first=True):
            time_str = m.created_at.strftime("%Y-%m-%d %H:%M:%S")
            content = m.content or ""
            if m.embeds:
                content += " [Embed]"
            if m.attachments:
                content += f" [Dateien: {', '.join(a.url for a in m.attachments)}]"
            messages.append(f"[{time_str}] {m.author} ({m.author.id}): {content}")

        transcript_text = "\n".join(messages)
        transcript_file = discord.File(io.BytesIO(transcript_text.encode("utf-8")), filename=f"transcript-{channel.name}.txt")

        # 2. Bewertung an den Ersteller senden
        creator = guild.get_member(self.ticket_creator_id)
        if creator and not creator.bot:
            try:
                rating_embed = discord.Embed(
                    title="⭐ Bewerte deinen Support bei Republic of Aurek",
                    description=(
                        f"Dein Ticket `{channel.name}` wurde soeben von {closer.mention} geschlossen.\n\n"
                        f"**Schließungsgrund:**\n`{close_reason}`\n\n"
                        f"Bitte nimm dir kurz Zeit und bewerte unseren Support auf einer Skala von **1 bis 10 Sternen**."
                    ),
                    color=COLOR_PRIMARY
                )
                rating_view = TicketRatingView(self.bot, self.db, channel.name, closer.id, close_reason, guild.id)
                await creator.send(embed=rating_embed, view=rating_view)
            except Exception as e:
                logger.warning(f"Konnte Bewertungs-DM nicht an {creator} senden: {e}")

        # 3. Log-Eintrag posten
        cfg = await self.db.get_settings(guild.id)
        log_channel_id = cfg.get("ticket_logs_channel_id")
        if log_channel_id:
            log_chan = guild.get_channel(log_channel_id)
            if log_chan:
                log_embed = discord.Embed(
                    title=f"📁 Ticket geschlossen: #{channel.name}",
                    color=COLOR_WARNING,
                    timestamp=datetime.now()
                )
                log_embed.add_field(name="Ersteller", value=f"<@{self.ticket_creator_id}>", inline=True)
                log_embed.add_field(name="Geschlossen von", value=closer.mention, inline=True)
                log_embed.add_field(name="Ticket-Typ", value=f"`{ticket_data.get('ticket_type', 'Unbekannt')}`", inline=True)
                log_embed.add_field(name="Ursprüngliche Begründung", value=ticket_data.get("reason", "Keine")[:500], inline=False)
                log_embed.add_field(name="Schließungsbegründung", value=f"`{close_reason}`", inline=False)
                log_embed.set_footer(text=f"Ticket-ID: {channel.id} • {DEV_FOOTER}")

                try:
                    await log_chan.send(embed=log_embed, file=transcript_file)
                except Exception as e:
                    logger.error(f"Fehler beim Senden des Ticket-Logs: {e}")

        # 4. In DB löschen und Channel löschen
        await self.db.delete_ticket(channel.id)
        await interaction.followup.send("🔒 Ticket wird geschlossen und archiviert...")
        await channel.delete(reason=f"Ticket geschlossen von {closer}: {close_reason}")


# ==========================================
# 4. VIEW: TICKET STEUERUNG (BUTTONS IM TICKET - 100% REBOOT-PERSISTENT)
# ==========================================
class TicketControlView(ui.View):
    def __init__(self, bot: commands.Bot, db: Database):
        super().__init__(timeout=None)
        self.bot = bot
        self.db = db

    async def _is_staff_or_admin(self, interaction: discord.Interaction) -> bool:
        """Prüft, ob der interagierende User Teammitglied oder Administrator ist"""
        if interaction.user.guild_permissions.administrator or interaction.user.guild_permissions.manage_channels:
            return True
        cfg = await self.db.get_settings(interaction.guild_id)
        # Alle konfigurierten Support- und Abteilungsrollen abfragen
        role_keys = ["ticket_support_role_id", "ticket_role_support", "ticket_role_team",
                     "ticket_role_bauteam", "ticket_role_eventteam", "ticket_role_skin"]
        user_role_ids = {r.id for r in interaction.user.roles}
        for k in role_keys:
            r_id = cfg.get(k)
            if r_id and r_id in user_role_ids:
                return True
        return False

    @ui.button(label="Übernehmen", style=discord.ButtonStyle.success, emoji="✋", custom_id="ticket_claim")
    async def claim_ticket(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._is_staff_or_admin(interaction):
            await interaction.response.send_message("❌ Nur autorisierte Teammitglieder können Tickets übernehmen.", ephemeral=True)
            return

        ticket = await self.db.get_ticket(interaction.channel_id)
        if not ticket:
            await interaction.response.send_message("❌ Ticket-Daten nicht in der Datenbank gefunden.", ephemeral=True)
            return

        if ticket.get("claimed_by_id"):
            claimer = interaction.guild.get_member(ticket["claimed_by_id"])
            await interaction.response.send_message(f"⚠️ Dieses Ticket wird bereits von {claimer.mention if claimer else 'einem Teammitglied'} bearbeitet.", ephemeral=True)
            return

        await self.db.update_ticket(interaction.channel_id, claimed_by_id=interaction.user.id, status="claimed")
        
        # Erstelle eine aktualisierte View für diese Nachricht, ohne die persistente Singleton-View zu mutieren
        updated_view = TicketControlView(self.bot, self.db)
        for child in updated_view.children:
            if isinstance(child, ui.Button) and child.custom_id == "ticket_claim":
                child.disabled = True
                child.label = f"Bearbeitet von {interaction.user.name[:20]}"
        try:
            await interaction.message.edit(view=updated_view)
        except Exception:
            pass

        embed = discord.Embed(
            description=f"✋ {interaction.user.mention} hat dieses Ticket übernommen und ist ab sofort dein persönlicher Ansprechpartner.",
            color=COLOR_SUCCESS
        )
        await interaction.response.send_message(embed=embed)

    @ui.button(label="Weiterleiten", style=discord.ButtonStyle.primary, emoji="🔄", custom_id="ticket_transfer")
    async def transfer_ticket(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._is_staff_or_admin(interaction):
            await interaction.response.send_message("❌ Nur autorisierte Teammitglieder können Tickets weiterleiten.", ephemeral=True)
            return

        # Dropdown zur Weiterleitung anzeigen
        view = ui.View(timeout=60)
        select = ui.Select(
            placeholder="Wähle die Ziel-Abteilung...",
            options=[
                discord.SelectOption(label="Support-Team", value="support", emoji="🎫"),
                discord.SelectOption(label="Serverleitung / Management", value="leitung", emoji="👑"),
                discord.SelectOption(label="Bau-Team Leitung", value="bauteam", emoji="🔨"),
                discord.SelectOption(label="Event-Team Leitung", value="eventteam", emoji="🎉"),
                discord.SelectOption(label="Custom Skin Team", value="skin", emoji="🎨"),
            ]
        )

        async def select_callback(select_interaction: discord.Interaction):
            dept = select.values[0]
            label = next(opt.label for opt in select.options if opt.value == dept)
            await self.db.update_ticket(interaction.channel_id, ticket_type=dept)

            # Neue Rolle berechtigen und pingen
            cfg = await self.db.get_settings(interaction.guild_id)
            dept_role_id = cfg.get(f"ticket_role_{dept}") or cfg.get("ticket_support_role_id")
            dept_role = interaction.guild.get_role(dept_role_id) if dept_role_id else None

            if dept_role:
                try:
                    await interaction.channel.set_permissions(dept_role, read_messages=True, send_messages=True, attach_files=True)
                except Exception:
                    pass

            embed = discord.Embed(
                description=f"🔄 Das Ticket wurde erfolgreich an **{label}** weitergeleitet.",
                color=COLOR_PRIMARY
            )
            ping = dept_role.mention if dept_role else ""
            await select_interaction.response.send_message(content=ping, embed=embed)

        select.callback = select_callback
        view.add_item(select)
        await interaction.response.send_message("Bitte wähle die Abteilung aus, an die das Ticket übertragen werden soll:", view=view, ephemeral=True)

    @ui.button(label="User hinzufügen", style=discord.ButtonStyle.secondary, emoji="➕", custom_id="ticket_add_user")
    async def add_user_btn(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._is_staff_or_admin(interaction):
            await interaction.response.send_message("❌ Nur autorisierte Teammitglieder können Benutzer zum Ticket hinzufügen.", ephemeral=True)
            return
        modal = AddUserModal(self.bot, interaction.channel)
        await interaction.response.send_modal(modal)

    @ui.button(label="Schließen", style=discord.ButtonStyle.danger, emoji="🔒", custom_id="ticket_close")
    async def close_ticket(self, interaction: discord.Interaction, button: ui.Button):
        ticket = await self.db.get_ticket(interaction.channel_id)
        creator_id = ticket["user_id"] if ticket else interaction.user.id
        modal = CloseReasonModal(self.bot, self.db, creator_id)
        await interaction.response.send_modal(modal)


# ==========================================
# 5. VIEW: 1-10 STERNE BEWERTUNG
# ==========================================
class TicketRatingView(ui.View):
    def __init__(self, bot: commands.Bot, db: Database, ticket_name: str, staff_id: int, close_reason: str, guild_id: int):
        super().__init__(timeout=86400)
        self.bot = bot
        self.db = db
        self.ticket_name = ticket_name
        self.staff_id = staff_id
        self.close_reason = close_reason
        self.guild_id = guild_id

        # Select Menü für 1 bis 10 Sterne
        options = [
            discord.SelectOption(label=f"{i} von 10 Sternen", value=str(i), emoji="⭐", description=f"{i}/10 Bewertung")
            for i in range(10, 0, -1)
        ]
        self.rating_select = ui.Select(placeholder="Wähle deine Bewertung (1 bis 10 Sterne)...", options=options)
        self.rating_select.callback = self.select_rating
        self.add_item(self.rating_select)

    async def select_rating(self, interaction: discord.Interaction):
        stars = int(self.rating_select.values[0])
        # Modal für schriftliches Feedback
        modal = RatingFeedbackModal(self.bot, self.db, self.ticket_name, self.staff_id, self.close_reason, self.guild_id, stars)
        await interaction.response.send_modal(modal)


class RatingFeedbackModal(ui.Modal, title="Bewertungs-Feedback"):
    feedback = ui.TextInput(
        label="Dein persönliches Feedback (Optional)",
        style=discord.TextStyle.paragraph,
        placeholder="Was lief gut? Was kann das Team verbessern?",
        required=False,
        max_length=500
    )

    def __init__(self, bot: commands.Bot, db: Database, ticket_name: str, staff_id: int, close_reason: str, guild_id: int, stars: int):
        super().__init__()
        self.bot = bot
        self.db = db
        self.ticket_name = ticket_name
        self.staff_id = staff_id
        self.close_reason = close_reason
        self.guild_id = guild_id
        self.stars = stars

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = self.bot.get_guild(self.guild_id)
        if not guild:
            await interaction.followup.send("Vielen Dank für deine Bewertung!", ephemeral=True)
            return

        cfg = await self.db.get_settings(self.guild_id)
        ratings_channel_id = cfg.get("ticket_ratings_channel_id") or cfg.get("ticket_logs_channel_id")
        
        star_str = "⭐" * self.stars + "☆" * (10 - self.stars)
        user_fb = self.feedback.value or "*Kein Kommentar abgegeben*"

        if ratings_channel_id:
            chan = guild.get_channel(ratings_channel_id)
            if chan:
                embed = discord.Embed(
                    title=f"🌟 Neue Ticket-Bewertung ({self.stars}/10)",
                    color=COLOR_SUCCESS if self.stars >= 7 else (COLOR_WARNING if self.stars >= 4 else COLOR_DANGER),
                    timestamp=datetime.now()
                )
                embed.add_field(name="Ticket", value=f"`#{self.ticket_name}`", inline=True)
                embed.add_field(name="User", value=interaction.user.mention, inline=True)
                embed.add_field(name="Bearbeiter", value=f"<@{self.staff_id}>", inline=True)
                embed.add_field(name="Wertung", value=f"**{self.stars}/10**\n`{star_str}`", inline=False)
                embed.add_field(name="Kunden-Feedback", value=f"💬 {user_fb}", inline=False)
                embed.set_footer(text=f"ROA Feedback-System • {DEV_FOOTER}")
                try:
                    await chan.send(embed=embed)
                except Exception as e:
                    logger.error(f"Konnte Bewertungs-Post nicht senden: {e}")

        await interaction.followup.send("✅ Herzlichen Dank! Dein Feedback wurde erfolgreich an die Leitung übermittelt.", ephemeral=True)


# ==========================================
# 6. VIEW: SKIN KONFIGURATOR MIT DROPDOWNS
# ==========================================
class ArmorModelSelect(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Phase 2 Rüstung (Standard Klon)", value="Phase 2 Rüstung", emoji="🪖", description="Standard Phase 2 Klon-Rüstung"),
            discord.SelectOption(label="ARC Rüstung mit Gear", value="ARC Rüstung mit Gear", emoji="⚡", description="ARC Trooper mit voller Ausrüstung"),
            discord.SelectOption(label="ARF Rüstung", value="ARF Rüstung", emoji="🔍", description="Advanced Recon Force"),
            discord.SelectOption(label="Piloten Rüstung", value="Piloten Rüstung", emoji="✈️", description="Flotte & Starfighter Pilotenhelm"),
        ]
        super().__init__(placeholder="1️⃣ Rüstungs-Modell auswählen...", options=options, custom_id="skin_model_select", row=0)

    async def callback(self, interaction: discord.Interaction):
        choice = self.values[0]
        await interaction.response.send_message(f"🪖 **Rüstungs-Modell ausgewählt:** `{choice}`", ephemeral=False)


class AttachmentsSelect(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Pauldron (Schulterpanzer)", value="Pauldron", emoji="🛡️"),
            discord.SelectOption(label="Kama (Klon-Rock)", value="Kama", emoji="🥋"),
            discord.SelectOption(label="Visor (Helmschirm)", value="Visor", emoji="🕶️"),
            discord.SelectOption(label="Macrobinoculars (Makrofernglas)", value="Macrobinoculars", emoji="🔭"),
            discord.SelectOption(label="Rangefinder / Antenne", value="Rangefinder", emoji="📡"),
            discord.SelectOption(label="Chest-Plate (Zusatz-Brustpanzer)", value="Chest-Plate", emoji="🦺"),
            discord.SelectOption(label="Pouches (Munitionstaschen)", value="Pouches", emoji="🎒"),
            discord.SelectOption(label="Holster & Pistolentaschen", value="Holster", emoji="🔫"),
            discord.SelectOption(label="Keine Attachments (Clean)", value="Keine", emoji="⚪"),
        ]
        super().__init__(placeholder="2️⃣ Gewünschte Attachments auswählen (Mehrfachauswahl)...", options=options, min_values=1, max_values=6, custom_id="skin_attach_select", row=1)

    async def callback(self, interaction: discord.Interaction):
        choices = ", ".join(self.values)
        await interaction.response.send_message(f"🎒 **Attachments ausgewählt:** `{choices}`", ephemeral=False)


class UnitColorSelect(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="27st Blackpanther (#2A8B7A)", value="27st (#2A8B7A)", emoji="🟢", description="HEX: #2A8B7A"),
            discord.SelectOption(label="605th Bataillon (#2412AE)", value="605th (#2412AE)", emoji="🔵", description="HEX: #2412AE"),
            discord.SelectOption(label="Schocktruppen / ST (#851E1E)", value="ST (#851E1E)", emoji="🔴", description="HEX: #851E1E"),
            discord.SelectOption(label="27st Medical Corps (#033A06)", value="Medic (#033A06)", emoji="🟢", description="HEX: #033A06"),
            discord.SelectOption(label="Engineering Company / EC (#C87B38)", value="EC (#C87B38)", emoji="🟠", description="HEX: #C87B38"),
            discord.SelectOption(label="Flametrooper (#9B5F2B)", value="Flametrooper (#9B5F2B)", emoji="🟤", description="HEX: #9B5F2B"),
            discord.SelectOption(label="Kamino (#474747)", value="Kamino (#474747)", emoji="⚫", description="HEX: #474747"),
            discord.SelectOption(label="K9 (#6C6C6C)", value="K9 (#6C6C6C)", emoji="⚪", description="HEX: #6C6C6C"),
            discord.SelectOption(label="Blaustaffel (#391FFF)", value="Blaustaffel (#391FFF)", emoji="🔷", description="HEX: #391FFF"),
            discord.SelectOption(label="Goldstaffel (#D4AF37)", value="Goldstaffel (#D4AF37)", emoji="🟡", description="HEX: #D4AF37"),
            discord.SelectOption(label="Schattenstaffel (#3A3A3A)", value="Schattenstaffel (#3A3A3A)", emoji="⬛", description="HEX: #3A3A3A"),
            discord.SelectOption(label="Senat Commando (#5A5CFF)", value="Senat Commando (#5A5CFF)", emoji="🔹", description="HEX: #5A5CFF"),
            discord.SelectOption(label="Clone Regement (#CFCFCF)", value="Clone Regement (#CFCFCF)", emoji="🔘", description="HEX: #CFCFCF"),
        ]
        super().__init__(placeholder="3️⃣ Einheit & Einheitenfarbe (HEX) auswählen...", options=options, custom_id="skin_color_select", row=2)

    async def callback(self, interaction: discord.Interaction):
        choice = self.values[0]
        await interaction.response.send_message(f"🎨 **Einheit & Farbauswahl festgelegt:** `{choice}`", ephemeral=False)


class SkinConfiguratorView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(ArmorModelSelect())
        self.add_item(AttachmentsSelect())
        self.add_item(UnitColorSelect())


# ==========================================
# 7. VIEW: SKIN VORLAGEN GALERIE (BILDER)
# ==========================================
class SkinGallerySelect(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Phase 2 Rüstung (Klonkrieger)", value="template_phase2.jpg", emoji="🪖", description="Standard Phase 2 Klon-Rüstung"),
            discord.SelectOption(label="ARC Rüstung mit Gear", value="template_arc.jpg", emoji="⚡", description="ARC Trooper mit kompletter Ausrüstung"),
            discord.SelectOption(label="ARF Rüstung", value="template_arf.jpg", emoji="🔍", description="Advanced Recon Force Rüstung"),
            discord.SelectOption(label="Piloten Rüstung", value="template_pilot.jpg", emoji="✈️", description="Flotte & Starfighter Pilotenhelm"),
            discord.SelectOption(label="Attachments & Gear", value="template_attachments.jpg", emoji="🎒", description="Pauldron, Kama, Visor, Pouches"),
            discord.SelectOption(label="Farbtabelle 1 (EC, Medic, ST...)", value="colors_part1.jpg", emoji="🎨", description="EC, Medic, ST, Kamino, K9, Senat"),
            discord.SelectOption(label="Farbtabelle 2 (27st, 605th...)", value="colors_part2.jpg", emoji="🎨", description="27st, 605th, Staffeln, Regement..."),
        ]
        super().__init__(placeholder="Wähle eine Vorlage oder Farbtabelle...", options=options, custom_id="skin_gallery_select")

    async def callback(self, interaction: discord.Interaction):
        choice = self.values[0]
        skins_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "skins")
        fpath = os.path.join(skins_dir, choice)
        if not os.path.exists(fpath):
            await interaction.response.send_message("❌ Vorlagen-Datei konnte nicht gefunden werden.", ephemeral=True)
            return

        file = discord.File(fpath, filename=choice)
        pretty_title = choice.replace("template_", "").replace(".jpg", "").replace("_", " ").title()
        embed = discord.Embed(
            title=f"🎨 Vorlage: {pretty_title}",
            description=(
                "Tippe auf das Bild oder nutze Rechtsklick ➔ *Grafik speichern unter*, um die Vorlage herunterzuladen.\n\n"
                "📌 **Wichtig:** Bitte verwende die offiziellen Einheitenfarben deiner Fraktion!"
            ),
            color=COLOR_PRIMARY
        )
        embed.set_image(url=f"attachment://{choice}")
        embed.set_footer(text=f"ROA Skin Gallery • {DEV_FOOTER}")
        await interaction.response.send_message(embed=embed, file=file, ephemeral=True)


class SkinGalleryView(ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(SkinGallerySelect())


# ==========================================
# 7. VIEW: HAUPTPANEL IM DISCORD
# ==========================================
class TicketLauncherView(ui.View):
    def __init__(self, bot: commands.Bot, db: Database):
        super().__init__(timeout=None)
        self.bot = bot
        self.db = db

    async def _check_and_open(self, interaction: discord.Interaction, ticket_type: str):
        open_count = await self.db.count_open_tickets(interaction.guild_id, interaction.user.id)
        if open_count >= 3:
            await interaction.response.send_message(
                "⚠️ Du hast bereits 3 offene Tickets! Bitte schließe zuerst eines deiner bestehenden Tickets, bevor du ein neues erstellst.",
                ephemeral=True
            )
            return
        await interaction.response.send_modal(BaseTicketModal(self.bot, self.db, ticket_type))

    @ui.button(label="Support", style=discord.ButtonStyle.primary, emoji="🎫", custom_id="panel_support", row=0)
    async def btn_support(self, interaction: discord.Interaction, button: ui.Button):
        await self._check_and_open(interaction, "support")

    @ui.button(label="Bewerbung Team", style=discord.ButtonStyle.secondary, emoji="🛡️", custom_id="panel_team", row=0)
    async def btn_team(self, interaction: discord.Interaction, button: ui.Button):
        await self._check_and_open(interaction, "team")

    @ui.button(label="Bewerbung Einheit", style=discord.ButtonStyle.secondary, emoji="🎖️", custom_id="panel_einheit", row=0)
    async def btn_einheit(self, interaction: discord.Interaction, button: ui.Button):
        await self._check_and_open(interaction, "einheit")

    @ui.button(label="Bewerbung Bau-Team", style=discord.ButtonStyle.secondary, emoji="🔨", custom_id="panel_bau", row=1)
    async def btn_bau(self, interaction: discord.Interaction, button: ui.Button):
        await self._check_and_open(interaction, "bauteam")

    @ui.button(label="Bewerbung Event-Team", style=discord.ButtonStyle.secondary, emoji="🎉", custom_id="panel_event", row=1)
    async def btn_event(self, interaction: discord.Interaction, button: ui.Button):
        await self._check_and_open(interaction, "eventteam")

    @ui.button(label="Custom Skin", style=discord.ButtonStyle.success, emoji="🎨", custom_id="panel_skin", row=1)
    async def btn_skin(self, interaction: discord.Interaction, button: ui.Button):
        await self._check_and_open(interaction, "skin")


# ==========================================
# 8. COG DEFINITION
# ==========================================
class Tickets(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db
        # Registriere persistente Views für 100% Reboot- und Crash-Sicherheit
        self.bot.add_view(TicketLauncherView(self.bot, self.db))
        self.bot.add_view(TicketControlView(self.bot, self.db))
        self.bot.add_view(SkinGalleryView())
        self.bot.add_view(SkinConfiguratorView())

    skin_group = app_commands.Group(name="skin", description="Custom Skin Vorlagen und Einheitenfarben")

    @skin_group.command(name="vorlagen", description="Zeigt alle offiziellen Custom-Skin Vorlagen, Attachments und Einheiten-Farbcodes")
    async def show_skin_templates(self, interaction: discord.Interaction):
        await interaction.response.defer()
        skins_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "skins")

        guide_embed = discord.Embed(
            title="🎨 Offizielle ROA Custom-Skin Vorlagen & Farbvorgaben",
            description=(
                "Willkommen in der Vorlagen-Zentrale der **Republic of Aurek**!\n\n"
                "📌 **Offizielle Vorgabe der Serverleitung:**\n"
                "> *„Ihr könnt euren Skin frei gestalten – Voraussetzung ist jedoch die Verwendung der offiziellen Einheitenfarben, damit man im RP sofort sieht, zu welcher Einheit ihr gehört!“*\n\n"
                "👇 **Wähle unten im Dropdown-Menü**, um eine hochauflösende Vorlage herunterzuladen:"
            ),
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )
        guide_embed.add_field(
            name="🛡️ Infanterie & Spezialfarben",
            value=(
                "• **27st:** `#2A8B7A`\n"
                "• **605th:** `#2412AE`\n"
                "• **ST (Schocktruppen):** `#851E1E`\n"
                "• **Medic:** `#033A06`\n"
                "• **EC:** `#C87B38`\n"
                "• **Flametrooper:** `#9B5F2B`\n"
                "• **Kamino:** `#474747` | **K9:** `#6C6C6C`"
            ),
            inline=True
        )
        guide_embed.add_field(
            name="✈️ Staffeln & Flotte",
            value=(
                "• **Blaustaffel:** `#391FFF`\n"
                "• **Goldstaffel:** `#D4AF37`\n"
                "• **Schattenstaffel:** `#3A3A3A`\n"
                "• **Senat Commando:** `#5A5CFF`\n"
                "• **Clone Regement:** `#CFCFCF`"
            ),
            inline=True
        )
        guide_embed.set_footer(text=f"ROA Skin Department • {DEV_FOOTER}")
        if self.bot.user and self.bot.user.display_avatar:
            guide_embed.set_thumbnail(url=self.bot.user.display_avatar.url)

        view = SkinGalleryView()
        await interaction.followup.send(embed=guide_embed, view=view)

    tickets_group = app_commands.Group(name="tickets", description="Verwaltung des Ticket-Systems")

    @tickets_group.command(name="panel", description="Sendet das offizielle Ticket- und Bewerbungs-Panel in einen Kanal")
    @app_commands.describe(channel="Der Kanal, in dem das Ticket-Panel gepostet werden soll")
    @app_commands.default_permissions(administrator=True)
    async def post_panel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await interaction.response.defer(ephemeral=True)

        embed = discord.Embed(
            title="🌌 Republic of Aurek – Ticket- & Bewerbungszentrum",
            description=(
                "Willkommen in der Anlaufstelle der Community!\n"
                "Wähle unten die passende Kategorie für dein Anliegen:\n\n"
                "🎫 **Allgemeiner Support** — Fragen, Anliegen, Regelbeschwerden\n"
                "🛡️ **Bewerbung Server-Team** — Werde Teil unseres Teams\n"
                "🎖️ **Bewerbung Einheit** — Bewerbung für Einheitsleitung (EL) oder Stellvertretung\n"
                "🔨 **Bewerbung Bau-Team** — Mappe und gestalte neue Welten\n"
                "🎉 **Bewerbung Event-Team** — Plane epische Schlachten und Events\n"
                "🎨 **Custom Skin Ticket** — Beantrage oder reiche deinen eigenen Skin ein\n\n"
                "⚠️ *Hinweis: Ein Ticket erfordert beim Öffnen stets eine kurze Begründung bzw. das Ausfüllen des Formulars.*"
            ),
            color=COLOR_PRIMARY
        )
        embed.set_footer(text=f"ROA Support-Zentrum • {DEV_FOOTER}")

        view = TicketLauncherView(self.bot, self.db)
        await channel.send(embed=embed, view=view)

        await interaction.followup.send(f"✅ Das Ticket-Panel wurde erfolgreich in {channel.mention} gepostet!", ephemeral=True)


    @tickets_group.command(name="role", description="Legt fest, welche Rolle für eine bestimmte Ticket-Kategorie zuständig ist und gepingt wird")
    @app_commands.describe(
        kategorie="Die Ticket-Kategorie",
        rolle="Die zuständige Team-Rolle, die bei Ticket-Eröffnung gepingt wird"
    )
    @app_commands.choices(kategorie=[
        app_commands.Choice(name="Allgemeiner Support", value="support"),
        app_commands.Choice(name="Bewerbung: Server-Team", value="team"),
        app_commands.Choice(name="Bewerbung: Einheit (EL / Stellv.)", value="einheit"),
        app_commands.Choice(name="Bewerbung: Bau-Team", value="bauteam"),
        app_commands.Choice(name="Bewerbung: Event-Team", value="eventteam"),
        app_commands.Choice(name="Custom Skin Ticket", value="skin")
    ])
    @app_commands.default_permissions(administrator=True)
    async def set_category_role(self, interaction: discord.Interaction, kategorie: app_commands.Choice[str], rolle: discord.Role):
        await interaction.response.defer(ephemeral=True)

        col_name = f"ticket_role_{kategorie.value}"
        await self.db.update_settings(interaction.guild_id, **{col_name: rolle.id})

        embed = discord.Embed(
            title="✅ Ticket-Rolle zugewiesen",
            description=(
                f"Kategorie: **{kategorie.name}**\n"
                f"Zuständige Rolle: {rolle.mention}\n\n"
                f"Sobald ein User ein Ticket dieser Kategorie öffnet oder dorthin weitergeleitet wird, "
                f"erhält diese Rolle automatisch Zugriff und wird gepingt!"
            ),
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"ROA Support-Setup • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Tickets(bot, db))
