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
import asyncio
from typing import Optional, List
from datetime import datetime
import io
import os
import html

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_DANGER, TICKET_CATEGORIES, DEV_FOOTER,
    ROLE_ID_LEITUNG, ROLE_ID_TEAM_LEITUNG, ROLE_ID_STELLV_TEAM_LEITUNG, ROLE_ID_TEAM, ROLE_ID_SUPPORT,
    ROLE_ID_FRAKTIONSVERWALTUNG, ROLE_ID_DISCORD_DEVELOPER, USER_ID_ALDARKVIKEX, UNIT_ROLES
)
from database.db import Database

logger = logging.getLogger("roa.tickets")


def build_html_transcript(channel: discord.TextChannel, messages: list, ticket_data: dict, closer: discord.Member, close_reason: str, claimed_by_id: Optional[int] = None) -> str:
    """Erstellt ein professionelles, responsives HTML-Transkript im Discord Dark Theme"""
    creator_id = ticket_data.get("user_id", 0)
    ticket_type = ticket_data.get("ticket_type", "Standard")
    created_at = ticket_data.get("created_at", "Unbekannt")
    export_time = datetime.now().strftime("%d.%m.%Y um %H:%M:%S Uhr")
    msg_count = len(messages)
    claimed_str = f"&lt;@{claimed_by_id}&gt;" if claimed_by_id else (f"&lt;@{USER_ID_ALDARKVIKEX}&gt;" if ticket_type == "skin" else "Nicht zugewiesen")

    msg_cards = []
    for m in messages:
        author_name = html.escape(m.author.display_name)
        author_user = html.escape(str(m.author))
        avatar_url = m.author.display_avatar.url if m.author.display_avatar else ""
        time_str = m.created_at.strftime("%d.%m.%Y %H:%M")
        bot_badge = '<span class="bot-tag">BOT</span>' if m.author.bot else ""
        content_escaped = html.escape(m.content or "").replace("\n", "<br>")

        attachments_html = []
        for att in m.attachments:
            is_img = any(att.filename.lower().endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif", ".webp"])
            size_kb = att.size / 1024
            if is_img:
                attachments_html.append(f'<div class="attachment-item"><a href="{att.url}" target="_blank"><img src="{att.url}" class="attachment-img" alt="{html.escape(att.filename)}" /></a></div>')
            else:
                attachments_html.append(f'<div class="attachment-item">📁 <a href="{att.url}" target="_blank" class="attachment-link">{html.escape(att.filename)} ({size_kb:.1f} KB)</a></div>')
        attach_str = "".join(attachments_html)

        embeds_html = []
        for em in m.embeds:
            e_title = f'<div class="embed-title">{html.escape(em.title)}</div>' if em.title else ""
            e_desc = f'<div class="embed-desc">{html.escape(em.description or "").replace(chr(10), "<br>")}</div>' if em.description else ""
            fields_html = []
            for f in em.fields:
                fields_html.append(f'<div class="embed-field"><strong>{html.escape(f.name)}:</strong> {html.escape(f.value).replace(chr(10), "<br>")}</div>')
            fields_str = "".join(fields_html)
            embed_color_hex = f"#{em.color.value:06x}" if em.color else "#5865f2"
            embeds_html.append(f'<div class="embed" style="border-left-color: {embed_color_hex};">{e_title}{e_desc}{fields_str}</div>')
        embeds_str = "".join(embeds_html)

        msg_cards.append(f"""
        <div class="message-card">
            <div class="avatar"><img src="{avatar_url}" alt="Avatar" onerror="this.style.display='none'" /></div>
            <div class="msg-body">
                <div class="msg-header">
                    <span class="author-name">{author_name}</span>
                    {bot_badge}
                    <span class="timestamp">{time_str}</span>
                </div>
                <div class="msg-text">{content_escaped}</div>
                {attach_str}
                {embeds_str}
            </div>
        </div>
        """)

    messages_joined = "".join(msg_cards)

    html_page = f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Transkript #{html.escape(channel.name)} | Republic of Aurek</title>
    <style>
        :root {{
            --bg-primary: #313338;
            --bg-secondary: #2b2d31;
            --bg-tertiary: #1e1f22;
            --text-normal: #dbdee1;
            --text-muted: #949ba4;
            --header-primary: #f2f3f5;
            --accent-blue: #5865f2;
            --accent-green: #23a55a;
            --accent-red: #f23f43;
            --card-border: rgba(255,255,255,0.06);
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background-color: var(--bg-primary);
            color: var(--text-normal);
            line-height: 1.5;
            padding: 24px;
        }}
        .container {{ max-width: 1000px; margin: 0 auto; }}
        .header {{
            background: linear-gradient(135deg, var(--bg-tertiary), var(--bg-secondary));
            border: 1px solid var(--card-border);
            border-radius: 12px;
            padding: 24px;
            margin-bottom: 24px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.3);
        }}
        .header-top {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            border-bottom: 1px solid var(--card-border);
            padding-bottom: 16px;
            margin-bottom: 16px;
        }}
        .title-group h1 {{
            color: var(--header-primary);
            font-size: 24px;
            font-weight: 700;
        }}
        .badge {{
            background-color: var(--accent-blue);
            color: white;
            font-size: 12px;
            padding: 4px 12px;
            border-radius: 20px;
            font-weight: 600;
            text-transform: uppercase;
        }}
        .meta-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 12px;
        }}
        .meta-item {{
            background: rgba(0,0,0,0.25);
            padding: 10px 14px;
            border-radius: 8px;
            border-left: 3px solid var(--accent-blue);
        }}
        .meta-label {{
            font-size: 11px;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .meta-value {{
            font-size: 14px;
            color: var(--header-primary);
            font-weight: 600;
            margin-top: 2px;
        }}
        .messages {{ display: flex; flex-direction: column; gap: 12px; }}
        .message-card {{
            display: flex;
            gap: 16px;
            background-color: var(--bg-secondary);
            border: 1px solid var(--card-border);
            border-radius: 10px;
            padding: 14px 18px;
        }}
        .avatar {{
            width: 40px;
            height: 40px;
            border-radius: 50%;
            background-color: var(--accent-blue);
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: 700;
            flex-shrink: 0;
            overflow: hidden;
        }}
        .avatar img {{ width: 100%; height: 100%; object-fit: cover; }}
        .msg-body {{ flex-grow: 1; overflow: hidden; }}
        .msg-header {{ display: flex; align-items: baseline; gap: 8px; margin-bottom: 4px; }}
        .author-name {{ color: var(--header-primary); font-weight: 600; font-size: 15px; }}
        .bot-tag {{
            background: var(--accent-blue);
            color: white;
            font-size: 10px;
            font-weight: 700;
            padding: 1px 5px;
            border-radius: 3px;
        }}
        .timestamp {{ font-size: 12px; color: var(--text-muted); }}
        .msg-text {{ color: var(--text-normal); font-size: 14px; word-break: break-word; }}
        .embed {{
            background-color: var(--bg-tertiary);
            border-left: 4px solid var(--accent-blue);
            border-radius: 4px;
            padding: 12px;
            margin-top: 8px;
            max-width: 650px;
        }}
        .embed-title {{ color: var(--header-primary); font-weight: 700; margin-bottom: 6px; font-size: 14px; }}
        .embed-desc {{ color: var(--text-normal); font-size: 13px; margin-bottom: 8px; }}
        .embed-field {{ font-size: 13px; margin-top: 4px; }}
        .attachment-item {{ margin-top: 8px; }}
        .attachment-img {{
            max-width: 400px;
            max-height: 280px;
            border-radius: 6px;
            margin-top: 6px;
            display: block;
        }}
        .attachment-link {{ color: #00a8fc; text-decoration: none; font-size: 13px; }}
        .attachment-link:hover {{ text-decoration: underline; }}
        .footer {{
            text-align: center;
            color: var(--text-muted);
            font-size: 12px;
            margin-top: 36px;
            padding: 16px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div class="header-top">
                <div class="title-group">
                    <h1>#{html.escape(channel.name)}</h1>
                </div>
                <span class="badge">{html.escape(str(ticket_type))}</span>
            </div>
            <div class="meta-grid">
                <div class="meta-item">
                    <div class="meta-label">Ticket Ersteller</div>
                    <div class="meta-value">&lt;@{creator_id}&gt;</div>
                </div>
                <div class="meta-item">
                    <div class="meta-label">Bearbeiter (Claim)</div>
                    <div class="meta-value">{claimed_str}</div>
                </div>
                <div class="meta-item">
                    <div class="meta-label">Geschlossen von</div>
                    <div class="meta-value">{html.escape(str(closer))}</div>
                </div>
                <div class="meta-item">
                    <div class="meta-label">Schließungsgrund</div>
                    <div class="meta-value">{html.escape(close_reason)}</div>
                </div>
                <div class="meta-item">
                    <div class="meta-label">Nachrichten</div>
                    <div class="meta-value">{msg_count} Protokolle</div>
                </div>
                <div class="meta-item">
                    <div class="meta-label">Erstellt am</div>
                    <div class="meta-value">{html.escape(str(created_at))}</div>
                </div>
                <div class="meta-item">
                    <div class="meta-label">Archiviert am</div>
                    <div class="meta-value">{export_time}</div>
                </div>
            </div>
        </div>

        <div class="messages">
            {messages_joined}
        </div>

        <div class="footer">
            Republic of Aurek Community &bull; Offizielles Ticket-Transkript &bull; Programmiert von @Imperator Keksi
        </div>
    </div>
</body>
</html>
"""
    return html_page


def resolve_unit_roles(guild: discord.Guild, unit_input: str, is_stellv: bool) -> List[discord.Role]:
    """Findet die exakten Rollen für die angegebene Einheit (Leiter & Stellv.)"""
    u_lower = unit_input.lower()
    matched_key = None
    if "medic" in u_lower or "arzt" in u_lower:
        matched_key = "medic"
    elif "605" in u_lower:
        matched_key = "605th"
    elif "27" in u_lower or "shadow" in u_lower:
        matched_key = "27st"
    elif "schock" in u_lower or "st" in u_lower.split():
        matched_key = "schock"
    elif "navy" in u_lower or "flotte" in u_lower:
        matched_key = "navy"
    elif "avp" in u_lower:
        matched_key = "avp"
    elif "engin" in u_lower or "ec" in u_lower.split():
        matched_key = "ec"
    elif "arc" in u_lower:
        matched_key = "arc"
    elif "senat" in u_lower:
        matched_key = "senat"
    elif "jedi" in u_lower:
        matched_key = "jedi"
    elif "clone" in u_lower or "regiment" in u_lower:
        matched_key = "clone"

    roles = []
    if matched_key and matched_key in UNIT_ROLES:
        info = UNIT_ROLES[matched_key]
        target_id = info["stellv"] if is_stellv else info["leiter"]
        r = guild.get_role(target_id)
        if r:
            roles.append(r)
        # Wenn man sich als Stellv. bewirbt, soll auch der Einheitsleiter benachrichtigt werden:
        if is_stellv:
            r_leiter = guild.get_role(info["leiter"])
            if r_leiter and r_leiter not in roles:
                roles.append(r_leiter)
    else:
        # Fallback über Namenssuche
        for r in guild.roles:
            r_name = r.name.lower()
            if ("leiter" in r_name or "leitung" in r_name) and any(w in r_name for w in u_lower.split() if len(w) >= 3):
                roles.append(r)
                break
    return roles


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
            self.einheit = ui.TextInput(label="Gewünschte Einheit", placeholder="z. B. 605th, 27st, Clone Regiment, Navy, AVP...", max_length=100, required=True)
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
                label="Ingame-Name & Rang",
                placeholder="z. B. CT-5555 Fives | Captain",
                max_length=100,
                required=True
            )
            self.skin_unit = ui.TextInput(
                label="Einheit",
                placeholder="z. B. 605th Bataillon, 27st, Republic Navy...",
                max_length=100,
                required=True
            )
            self.skin_notes = ui.TextInput(
                label="Erste Notiz / Wünsche (Optional)",
                style=discord.TextStyle.paragraph,
                placeholder="Erste Ideen oder Notizen zum Skin...",
                required=False
            )
            self.add_item(self.skin_ic)
            self.add_item(self.skin_unit)
            self.add_item(self.skin_notes)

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

            # Rollen und Member ermitteln, die gepingt und berechtigt werden sollen
            roles_to_ping = []
            members_to_ping = []

            if self.ticket_type == "support":
                # User: "Und hier bitte einfach nur den User-Ping und das Team, nicht Support oder so."
                r_team = guild.get_role(ROLE_ID_TEAM)
                if r_team: roles_to_ping.append(r_team)

            elif self.ticket_type in ["team", "bauteam", "eventteam"]:
                # User: "Bei Bewerbungen soll bitte also Team Bewerbung Eventteam und Bauteam die Teamleitung und Leitung und stellvertretende Leitung markiert werden"
                r_leitung = guild.get_role(ROLE_ID_LEITUNG)
                r_tl = guild.get_role(ROLE_ID_TEAM_LEITUNG)
                r_stellv_tl = guild.get_role(ROLE_ID_STELLV_TEAM_LEITUNG)
                for r in [r_leitung, r_tl, r_stellv_tl]:
                    if r and r not in roles_to_ping:
                        roles_to_ping.append(r)

            elif self.ticket_type == "einheit":
                # User: "bei einheits Bewerbung haben wir jetzt neue Rollen erstellt da soll man halt ja die Einheit auswählen und dann wird auch passend die Einheit mit markiert"
                r_leitung = guild.get_role(ROLE_ID_LEITUNG)
                r_fraktion = guild.get_role(ROLE_ID_FRAKTIONSVERWALTUNG)
                if r_leitung and r_leitung not in roles_to_ping: roles_to_ping.append(r_leitung)
                if r_fraktion and r_fraktion not in roles_to_ping: roles_to_ping.append(r_fraktion)

                pos_lower = self.position.value.lower()
                is_stellv = any(k in pos_lower for k in ["stellv", "vize", "2.", "zweiter", "co"])
                unit_roles = resolve_unit_roles(guild, self.einheit.value, is_stellv)
                for ur in unit_roles:
                    if ur not in roles_to_ping:
                        roles_to_ping.append(ur)

            elif self.ticket_type == "skin":
                # User Vorgabe: Teamleitung wird NICHT gepingt! Nur Ticket-Ersteller und @AlDarkVikex
                aldarkvikex = guild.get_member(USER_ID_ALDARKVIKEX)
                if aldarkvikex:
                    members_to_ping.append(aldarkvikex)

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
            for m in members_to_ping:
                overwrites[m] = discord.PermissionOverwrite(read_messages=True, view_channel=True, send_messages=True, attach_files=True)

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
                notes_text = self.skin_notes.value.strip() if self.skin_notes.value else "*Keine besonderen Notizen*"
                reason_summary = (
                    f"👤 **Ingame-Name & Rang:** {self.skin_ic.value}\n"
                    f"🛡️ **Einheit:** {self.skin_unit.value}\n"
                    f"📝 **Erste Notiz:** {notes_text}"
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
            pings = [interaction.user.mention]
            for r in roles_to_ping:
                pings.append(r.mention)
            for m in members_to_ping:
                pings.append(m.mention)
            ping_content = " ".join(pings).strip()

            control_msg = await ticket_channel.send(content=ping_content, embed=embed, view=view)
            try:
                await control_msg.pin()
            except Exception:
                pass

            # Log: Neues Ticket eröffnet
            log_chan_id = cfg.get("ticket_logs_channel_id")
            if log_chan_id:
                l_chan = guild.get_channel(log_chan_id)
                if l_chan:
                    log_embed = discord.Embed(
                        title=f"🎫 Neues Ticket eröffnet: #{ticket_channel.name}",
                        color=COLOR_SUCCESS,
                        timestamp=datetime.now()
                    )
                    log_embed.add_field(name="Ersteller", value=f"{interaction.user.mention} (`{interaction.user.id}`)", inline=True)
                    log_embed.add_field(name="Kategorie", value=f"{cat_info['emoji']} {cat_info['label']}", inline=True)
                    log_embed.add_field(name="Kanal", value=ticket_channel.mention, inline=True)
                    log_embed.add_field(name="Eingereichte Angaben", value=reason_summary[:1000], inline=False)
                    log_embed.set_footer(text=f"Ticket-ID: {ticket_channel.id} • {DEV_FOOTER}")
                    try:
                        await l_chan.send(embed=log_embed)
                    except Exception as e:
                        logger.error(f"Konnte Ticket-Erstellungslog nicht senden: {e}")

            # Spezieller Schritt-für-Schritt Konfigurator für Custom Skins (Kein Bilder-Spam am Anfang!)
            if self.ticket_type == "skin":
                config_embed = discord.Embed(
                    title="⚙️ Custom Skin Konfiguration — Schritt 1 & 2",
                    description=(
                        f"Willkommen im Design-Department, {interaction.user.mention}!\n\n"
                        f"Wähle bitte unten dein **Rüstungs-Modell** und deine **Attachments** aus.\n"
                        f"Sobald du beides ausgewählt hast, sendet dir der Bot automatisch die passende Bildvorlage "
                        f"und die offiziellen **Einheiten-Farbtabellen**!\n\n"
                        f"🛠️ **Zuständiger Ansprechpartner:** <@{USER_ID_ALDARKVIKEX}>"
                    ),
                    color=COLOR_PRIMARY
                )
                config_embed.set_footer(text=f"ROA Skin Department • {DEV_FOOTER}")
                step_view = SkinStepConfiguratorView(db=self.db, unit_name=self.skin_unit.value)
                await ticket_channel.send(embed=config_embed, view=step_view)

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

        # Log: User hinzugefügt
        cfg = await self.db.get_settings(interaction.guild_id)
        log_channel_id = cfg.get("ticket_logs_channel_id")
        if log_channel_id:
            log_chan = interaction.guild.get_channel(log_channel_id)
            if log_chan:
                add_log = discord.Embed(
                    title=f"➕ User zu Ticket hinzugefügt: #{self.channel.name}",
                    color=COLOR_PRIMARY,
                    timestamp=datetime.now()
                )
                add_log.add_field(name="Hinzugefügt von", value=interaction.user.mention, inline=True)
                add_log.add_field(name="Nutzer", value=member.mention, inline=True)
                add_log.add_field(name="Kanal", value=self.channel.mention, inline=True)
                add_log.set_footer(text=f"Ticket-ID: {self.channel.id} • {DEV_FOOTER}")
                try:
                    await log_chan.send(embed=add_log)
                except Exception:
                    pass


# ==========================================
# 3. TICKET SCHLIESSEN & BESTÄTIGUNGS-LOGIK
# ==========================================
async def execute_ticket_close(
    bot: commands.Bot,
    db: Database,
    channel: discord.TextChannel,
    closer: discord.Member,
    close_reason: str,
    ticket_creator_id: int
):
    ticket_data = await db.get_ticket(channel.id) or {}
    guild = channel.guild

    # 1. HTML-Transkript erstellen
    raw_messages = []
    async for m in channel.history(limit=1000, oldest_first=True):
        raw_messages.append(m)

    claimed_by_id = ticket_data.get("claimed_by_id")
    ticket_type = ticket_data.get("ticket_type", "support")

    # Echter Bearbeiter für Bewertung & Archiv
    if claimed_by_id:
        effective_staff_id = claimed_by_id
    elif ticket_type == "skin":
        effective_staff_id = USER_ID_ALDARKVIKEX
    elif closer.id != ticket_creator_id:
        effective_staff_id = closer.id
    else:
        effective_staff_id = None

    html_str = build_html_transcript(channel, raw_messages, ticket_data, closer, close_reason, claimed_by_id=claimed_by_id)
    transcript_file = discord.File(io.BytesIO(html_str.encode("utf-8")), filename=f"transcript-{channel.name}.html")

    # 2. Bewertung an den Ersteller senden
    creator = guild.get_member(ticket_creator_id)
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
            rating_view = TicketRatingView(bot, db, channel.name, effective_staff_id, close_reason, guild.id)
            await creator.send(embed=rating_embed, view=rating_view)
        except Exception as e:
            logger.warning(f"Konnte Bewertungs-DM nicht an {creator} senden: {e}")

    cfg = await db.get_settings(guild.id)
    now_ts = int(datetime.now().timestamp())

    # 3. HTML-Transkript in den Transkripte & Bewertungs-Kanal senden
    ratings_channel_id = cfg.get("ticket_ratings_channel_id")
    if ratings_channel_id:
        r_chan = guild.get_channel(ratings_channel_id)
        if r_chan:
            t_embed = discord.Embed(
                title=f"📑 HTML-Transkript archiviert: #{channel.name}",
                description=(
                    f"Das vollständige Chat-Protokoll wurde als interaktive HTML-Datei gesichert.\n"
                    f"Lade die Datei herunter und öffne sie im Browser, um den Chatverlauf 1:1 einzusehen."
                ),
                color=COLOR_PRIMARY,
                timestamp=datetime.now()
            )
            t_embed.add_field(name="Ersteller", value=f"<@{ticket_creator_id}>", inline=True)
            t_embed.add_field(name="Geschlossen von", value=closer.mention, inline=True)
            t_embed.add_field(name="Bearbeiter", value=f"<@{effective_staff_id}>" if effective_staff_id else "*Kein Bearbeiter*", inline=True)
            t_embed.add_field(name="Nachrichten", value=f"{len(raw_messages)} Protokolle", inline=True)
            t_embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
            t_embed.add_field(name="Schließungsbegründung", value=f"`{close_reason}`", inline=False)
            t_embed.set_footer(text=f"Ticket-ID: {channel.id} • {DEV_FOOTER}")
            try:
                await r_chan.send(embed=t_embed, file=transcript_file)
            except Exception as e:
                logger.error(f"Fehler beim Senden des HTML-Transkripts: {e}")

    # 4. Schließungs-Log in den Ticket-Logs Kanal senden
    log_channel_id = cfg.get("ticket_logs_channel_id")
    if log_channel_id:
        log_chan = guild.get_channel(log_channel_id)
        if log_chan:
            log_embed = discord.Embed(
                title=f"🔒 Ticket geschlossen: #{channel.name}",
                color=COLOR_WARNING,
                timestamp=datetime.now()
            )
            log_embed.add_field(name="Ersteller", value=f"<@{ticket_creator_id}>", inline=True)
            log_embed.add_field(name="Geschlossen von", value=closer.mention, inline=True)
            log_embed.add_field(name="Bearbeiter", value=f"<@{effective_staff_id}>" if effective_staff_id else "*Kein Bearbeiter*", inline=True)
            log_embed.add_field(name="Ticket-Typ", value=f"`{ticket_type}`", inline=True)
            log_embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
            log_embed.add_field(name="Schließungsbegründung", value=f"`{close_reason}`", inline=False)
            log_embed.set_footer(text=f"Ticket-ID: {channel.id} • {DEV_FOOTER}")
            try:
                await log_chan.send(embed=log_embed)
            except Exception as e:
                logger.error(f"Fehler beim Senden des Ticket-Logs: {e}")

    # 5. In DB löschen und Channel löschen
    await db.delete_ticket(channel.id)
    await asyncio.sleep(1.5)
    try:
        await channel.delete(reason=f"Ticket geschlossen von {closer}: {close_reason}")
        logger.info(f"Ticket-Kanal #{channel.name} ({channel.id}) erfolgreich gelöscht.")
    except Exception as e:
        logger.error(f"Fehler beim Löschen des Ticket-Kanals #{channel.name}: {e}")


class TicketCloseConfirmView(ui.View):
    def __init__(self, bot: commands.Bot, db: Database, creator_id: int, close_reason: str, requested_by: discord.Member):
        super().__init__(timeout=86400)
        self.bot = bot
        self.db = db
        self.creator_id = creator_id
        self.close_reason = close_reason
        self.requested_by = requested_by

    async def _is_staff(self, interaction: discord.Interaction) -> bool:
        if interaction.user.guild_permissions.administrator or interaction.user.guild_permissions.manage_channels:
            return True
        if interaction.user.id == USER_ID_ALDARKVIKEX:
            return True
        cfg = await self.db.get_settings(interaction.guild_id)
        role_keys = ["ticket_support_role_id", "ticket_role_support", "ticket_role_team",
                     "ticket_role_bauteam", "ticket_role_eventteam", "ticket_role_skin"]
        user_role_ids = {r.id for r in interaction.user.roles}
        for k in role_keys:
            r_id = cfg.get(k)
            if r_id and r_id in user_role_ids:
                return True
        ticket = await self.db.get_ticket(interaction.channel_id)
        if ticket and ticket.get("claimed_by_id") == interaction.user.id:
            return True
        return False

    @ui.button(label="Schließung bestätigen", style=discord.ButtonStyle.success, emoji="✅", custom_id="btn_confirm_close")
    async def btn_confirm(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._is_staff(interaction):
            await interaction.response.send_message(
                "❌ Nur ein autorisiertes Teammitglied oder der zuständige Bearbeiter kann diese Schließung bestätigen!",
                ephemeral=True
            )
            return

        if interaction.user.id == self.creator_id:
            await interaction.response.send_message(
                "❌ Du bist der Ticket-Ersteller. Ein anderes Teammitglied / der zuständige Bearbeiter muss deine Schließungs-Anfrage bestätigen!",
                ephemeral=True
            )
            return

        for child in self.children:
            child.disabled = True
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass

        await interaction.response.send_message(f"✅ Schließung durch {interaction.user.mention} bestätigt. Ticket wird archiviert und gelöscht...")
        await execute_ticket_close(
            self.bot,
            self.db,
            interaction.channel,
            closer=interaction.user,
            close_reason=self.close_reason,
            ticket_creator_id=self.creator_id
        )

    @ui.button(label="Ablehnen & Offen halten", style=discord.ButtonStyle.danger, emoji="❌", custom_id="btn_cancel_close")
    async def btn_cancel(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._is_staff(interaction) and interaction.user.id != self.creator_id:
            await interaction.response.send_message("❌ Nur das Team oder der Ticket-Ersteller können die Anfrage ablehnen.", ephemeral=True)
            return

        for child in self.children:
            child.disabled = True
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass

        await interaction.response.send_message(f"❌ Die Schließung wurde von {interaction.user.mention} abgelehnt. Das Ticket bleibt geöffnet!")


class CloseReasonModal(ui.Modal, title="Ticket schließen – Begründung"):
    reason = ui.TextInput(
        label="Schließungsgrund / Lösung",
        style=discord.TextStyle.paragraph,
        placeholder="Warum wird dieses Ticket geschlossen? Wie wurde das Anliegen gelöst?",
        min_length=5,
        required=True
    )

    def __init__(self, bot: commands.Bot, db: Database, ticket_creator_id: int, is_user_request: bool = False):
        super().__init__()
        self.bot = bot
        self.db = db
        self.ticket_creator_id = ticket_creator_id
        self.is_user_request = is_user_request

    async def on_submit(self, interaction: discord.Interaction):
        close_reason = self.reason.value
        channel = interaction.channel

        if self.is_user_request:
            await interaction.response.defer(ephemeral=True)
            embed = discord.Embed(
                title="⚠️ Schließungs-Anfrage eingereicht",
                description=(
                    f"{interaction.user.mention} (Ticket-Ersteller) möchte dieses Ticket schließen.\n\n"
                    f"**Angegebener Grund:**\n`{close_reason}`\n\n"
                    f"👉 **Ein Teammitglied / Bearbeiter muss die Schließung bestätigen**, um das Ticket zu archivieren."
                ),
                color=COLOR_WARNING,
                timestamp=datetime.now()
            )
            embed.set_footer(text=f"Ticket-Verwaltung • {DEV_FOOTER}")
            view = TicketCloseConfirmView(self.bot, self.db, self.ticket_creator_id, close_reason, interaction.user)
            await channel.send(embed=embed, view=view)
            await interaction.followup.send("✅ Deine Schließungs-Anfrage wurde eingereicht. Ein Teammitglied muss sie kurz bestätigen.", ephemeral=True)
        else:
            await interaction.response.defer()
            await interaction.followup.send("🔒 Ticket wird geschlossen und archiviert...")
            await execute_ticket_close(
                self.bot,
                self.db,
                channel,
                closer=interaction.user,
                close_reason=close_reason,
                ticket_creator_id=self.ticket_creator_id
            )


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

        # Log: Ticket übernommen in ticket_logs_channel_id
        cfg = await self.db.get_settings(interaction.guild_id)
        log_channel_id = cfg.get("ticket_logs_channel_id")
        if log_channel_id:
            log_chan = interaction.guild.get_channel(log_channel_id)
            if log_chan:
                claim_log = discord.Embed(
                    title=f"✋ Ticket übernommen: #{interaction.channel.name}",
                    description=f"{interaction.user.mention} hat die Bearbeitung dieses Tickets übernommen.",
                    color=COLOR_PRIMARY,
                    timestamp=datetime.now()
                )
                claim_log.add_field(name="Bearbeiter", value=interaction.user.mention, inline=True)
                claim_log.add_field(name="Ersteller", value=f"<@{ticket.get('user_id')}>", inline=True)
                claim_log.add_field(name="Ticket-Kanal", value=interaction.channel.mention, inline=True)
                claim_log.set_footer(text=f"Ticket-ID: {interaction.channel.id} • {DEV_FOOTER}")
                try:
                    await log_chan.send(embed=claim_log)
                except Exception as e:
                    logger.error(f"Konnte Claim-Log nicht senden: {e}")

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

            # Log: Weitergeleitet
            log_channel_id = cfg.get("ticket_logs_channel_id")
            if log_channel_id:
                log_chan = interaction.guild.get_channel(log_channel_id)
                if log_chan:
                    trans_log = discord.Embed(
                        title=f"🔄 Ticket weitergeleitet: #{interaction.channel.name}",
                        description=f"Ticket wurde von {interaction.user.mention} an **{label}** weitergeleitet.",
                        color=COLOR_PRIMARY,
                        timestamp=datetime.now()
                    )
                    trans_log.add_field(name="Weitergeleitet von", value=interaction.user.mention, inline=True)
                    trans_log.add_field(name="Neue Abteilung", value=label, inline=True)
                    trans_log.add_field(name="Ticket-Kanal", value=interaction.channel.mention, inline=True)
                    trans_log.set_footer(text=f"Ticket-ID: {interaction.channel.id} • {DEV_FOOTER}")
                    try:
                        await log_chan.send(embed=trans_log)
                    except Exception:
                        pass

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
        # Wenn der Klickende der Ersteller dieses Tickets ist, muss das Team/die Teamleitung die Schließung bestätigen!
        is_user_request = (interaction.user.id == creator_id)
        modal = CloseReasonModal(self.bot, self.db, creator_id, is_user_request=is_user_request)
        await interaction.response.send_modal(modal)


# ==========================================
# 5. VIEW: 1-10 STERNE BEWERTUNG
# ==========================================
class TicketRatingView(ui.View):
    def __init__(self, bot: commands.Bot, db: Database, ticket_name: str, staff_id: Optional[int], close_reason: str, guild_id: int):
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

    def __init__(self, bot: commands.Bot, db: Database, ticket_name: str, staff_id: Optional[int], close_reason: str, guild_id: int, stars: int):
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
        now_ts = int(datetime.now().timestamp())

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
                staff_str = f"<@{self.staff_id}>" if self.staff_id else "*Kein Bearbeiter zugewiesen*"
                embed.add_field(name="Bearbeiter", value=staff_str, inline=True)
                embed.add_field(name="Wertung", value=f"**{self.stars}/10**\n`{star_str}`", inline=True)
                embed.add_field(name="⏰ Zeitpunkt", value=f"<t:{now_ts}:F> (<t:{now_ts}:R>)", inline=True)
                embed.add_field(name="Kunden-Feedback", value=f"💬 {user_fb}", inline=False)
                embed.set_footer(text=f"ROA Feedback-System • {DEV_FOOTER}")
                try:
                    await chan.send(embed=embed)
                except Exception as e:
                    logger.error(f"Konnte Bewertungs-Post nicht senden: {e}")

        await interaction.followup.send("✅ Herzlichen Dank! Dein Feedback wurde erfolgreich an die Leitung übermittelt.", ephemeral=True)


# ==========================================
# 6. VIEW: SCHRITT-FÜR-SCHRITT SKIN KONFIGURATOR
# ==========================================
class SkinModelSelect(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Phase 2 Rüstung (Standard Klon)", value="Phase 2 Rüstung", emoji="🪖", description="Standard Phase 2 Klon-Rüstung"),
            discord.SelectOption(label="ARC Rüstung mit Gear", value="ARC Rüstung mit Gear", emoji="⚡", description="ARC Trooper mit voller Ausrüstung"),
            discord.SelectOption(label="ARF Rüstung", value="ARF Rüstung", emoji="🔍", description="Advanced Recon Force"),
            discord.SelectOption(label="Piloten Rüstung", value="Piloten Rüstung", emoji="✈️", description="Flotte & Starfighter Pilotenhelm"),
        ]
        super().__init__(placeholder="1️⃣ Welches Rüstungsmodell möchtest du?", options=options, custom_id="step_skin_model", row=0)

    async def callback(self, interaction: discord.Interaction):
        view: SkinStepConfiguratorView = self.view
        await view.db.set_skin_config(interaction.channel_id, model=self.values[0])
        await view.check_and_deliver(interaction)


class SkinAttachmentsSelect(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Ja – Mit Attachments", value="Ja", emoji="✅", description="Zusätzliche Rüstungs-Attachments wie Pauldron, Kama, Visor etc."),
            discord.SelectOption(label="Nein – Ohne Attachments", value="Nein", emoji="❌", description="Reine Rüstung ohne zusätzliche Attachments (Clean)"),
        ]
        super().__init__(placeholder="2️⃣ Attachments gewünscht? (Ja / Nein)", options=options, min_values=1, max_values=1, custom_id="step_skin_attach", row=1)

    async def callback(self, interaction: discord.Interaction):
        view: SkinStepConfiguratorView = self.view
        await view.db.set_skin_config(interaction.channel_id, attachments=self.values[0])
        await view.check_and_deliver(interaction)


class SkinStepConfiguratorView(ui.View):
    def __init__(self, db: Database, unit_name: str = ""):
        super().__init__(timeout=None)
        self.db = db
        self.unit_name = unit_name

        self.add_item(SkinModelSelect())
        self.add_item(SkinAttachmentsSelect())

    async def check_and_deliver(self, interaction: discord.Interaction):
        cfg = await self.db.get_skin_config(interaction.channel_id)
        selected_model = cfg.get("model")
        selected_attachments = cfg.get("attachments")

        if not selected_model or not selected_attachments:
            if selected_model and not selected_attachments:
                await interaction.response.send_message(
                    f"🪖 **Rüstungsmodell ausgewählt:** `{selected_model}`\n👉 Wähle bitte jetzt noch bei **Attachments**: **Ja** oder **Nein**!",
                    ephemeral=True
                )
            elif selected_attachments and not selected_model:
                att_label = "Mit Attachments (Ja)" if selected_attachments == "Ja" else "Ohne Attachments (Nein)"
                await interaction.response.send_message(
                    f"🦺 **Attachments:** `{att_label}`\n👉 Wähle bitte jetzt noch dein **Rüstungsmodell** oben aus!",
                    ephemeral=True
                )
            return

        att_label = "Mit Attachments (Ja)" if selected_attachments == "Ja" else "Ohne Attachments (Nein / Clean)"
        await interaction.response.send_message(
            f"✅ **Konfiguration gespeichert:**\n"
            f"• **Modell:** `{selected_model}`\n"
            f"• **Attachments:** `{att_label}`\n\n"
            f"📥 Vorlagen und Farbtabellen werden sofort in den Chat geladen...",
            ephemeral=False
        )

        skins_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "skins")
        files_to_send = []

        model_file_map = {
            "Phase 2 Rüstung": "template_phase2.jpg",
            "ARC Rüstung mit Gear": "template_arc.jpg",
            "ARF Rüstung": "template_arf.jpg",
            "Piloten Rüstung": "template_pilot.jpg"
        }
        mf = model_file_map.get(selected_model, "template_phase2.jpg")
        mf_path = os.path.join(skins_dir, mf)
        if os.path.exists(mf_path):
            files_to_send.append(discord.File(mf_path, filename=mf))

        if selected_attachments == "Ja":
            att_path = os.path.join(skins_dir, "template_attachments.jpg")
            if os.path.exists(att_path):
                files_to_send.append(discord.File(att_path, filename="template_attachments.jpg"))

        for cf in ["colors_part1.jpg", "colors_part2.jpg"]:
            cf_path = os.path.join(skins_dir, cf)
            if os.path.exists(cf_path):
                files_to_send.append(discord.File(cf_path, filename=cf))

        unit_hint = f"deiner Einheit ({self.unit_name})" if self.unit_name else "deiner Einheit"
        deliver_embed = discord.Embed(
            title="🎨 Deine Vorlagen & Einheiten-Farbtabellen",
            description=(
                f"Hier sind deine offiziellen Vorlagen für **{selected_model}** ({att_label})!\n\n"
                f"📌 **Wichtige Vorgabe:**\n"
                f"> *Verwende bitte die offiziellen Farben {unit_hint}, "
                f"damit man im RP sofort deine Zugehörigkeit erkennt!*\n\n"
                f"📥 **Anleitung:**\n"
                f"1. Lade die unten angehängten Bilder herunter.\n"
                f"2. Gestalte deine Textur passend zu deiner Einheit.\n"
                f"3. Lade die fertige Datei oder den Textur-Link hier im Ticket hoch.\n\n"
                f"🛠️ **Zuständig für Prüfung und Umsetzung:** <@{USER_ID_ALDARKVIKEX}>"
            ),
            color=COLOR_SUCCESS
        )
        deliver_embed.set_footer(text=f"ROA Skin Department • {DEV_FOOTER}")

        await interaction.channel.send(content=interaction.user.mention, embed=deliver_embed, files=files_to_send)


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
        # 1. Bereinige verwaiste Ticket-Einträge, deren Kanäle im Discord gelöscht wurden
        user_tickets = await self.db.get_user_tickets(interaction.guild_id, interaction.user.id)
        valid_tickets = []
        for t in user_tickets:
            chan = interaction.guild.get_channel(t["channel_id"])
            if not chan:
                await self.db.delete_ticket(t["channel_id"])
            else:
                valid_tickets.append(t)

        if len(valid_tickets) >= 3:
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
        self.bot.add_view(SkinStepConfiguratorView(self.db))

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel):
        """Bereinigt Ticket-Einträge aus der Datenbank, wenn ein Kanal im Discord gelöscht wird"""
        try:
            await self.db.delete_ticket(channel.id)
            logger.info(f"Ticket-Kanal #{channel.name} ({channel.id}) gelöscht — Datenbank-Eintrag bereinigt.")
        except Exception:
            pass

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
