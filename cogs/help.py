"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/help.py
BESCHREIBUNG:   Interaktive Befehlszentrale & Open-Source Transparenz.
                - /help: Interaktives Dashboard mit Dropdown-Navigation für alle Module
                - /aurek: Schnellstatus zu Latenz und Server-Anbindung
                - /github & /source: Offizieller Open-Source Link zum Repository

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
from datetime import datetime

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, DEV_FOOTER, DEFAULT_GITHUB_URL, 
    DEV_WEBSITE, DEV_MOTTO, DEV_ROLE, DEV_REAL_NAME, DEV_MENTION, DEV_NAME
)
from database.db import Database

class HelpSelect(ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label="Übersicht & Schnellstart", value="overview", emoji="🌌", description="Allgemeine Infos und Einführung"),
            discord.SelectOption(label="Rangliste & Tryouts (TOs)", value="rangliste", emoji="✨", description="3-Minuten-Rotation, Pausieren & Pin"),
            discord.SelectOption(label="Einheiten-System", value="einheiten", emoji="🛡️", description="/einheitsetzen und automatische Live-Roster"),
            discord.SelectOption(label="Tickets & Bewerbungen", value="tickets", emoji="🎫", description="Modals, Claim, Transfer, Add User, Bewertung"),
            discord.SelectOption(label="Dynamic Voice (Talks)", value="voice", emoji="🔊", description="Join-to-Create temporäre Sprachkanäle"),
            discord.SelectOption(label="Zahlenspiel", value="counting", emoji="🔢", description="Regeln, Häkchen-Reaktionen & Highscore"),
            discord.SelectOption(label="Willkommen & Abschied", value="welcome", emoji="👋", description="Begrüßung und Verabschiedung neuer Rekruten"),
            discord.SelectOption(label="Geburtstagssystem", value="birthday", emoji="🎂", description="Geburtstage eintragen, Liste, Rollen & Glückwünsche"),
            discord.SelectOption(label="Administration & Backups", value="admin", emoji="⚙️", description="Server-Dashboard und Datenbank-Backups")
        ]
        super().__init__(placeholder="Wähle ein Modul für detaillierte Befehle...", options=options)

    async def callback(self, interaction: discord.Interaction):
        choice = self.values[0]
        embed = discord.Embed(color=COLOR_PRIMARY, timestamp=datetime.now())
        embed.set_footer(text=f"ROA Handbuch • {DEV_FOOTER}")

        if choice == "overview":
            embed.title = "🌌 Republic of Aurek – Befehlszentrale"
            embed.description = (
                "Willkommen im offiziellen Handbuch des **ROA Community Bots**!\n\n"
                "Der Bot wurde speziell für die Anforderungen der Republic of Aurek Community entwickelt.\n"
                "Alle Einstellungen werden **zu 100% über Discord Slash-Befehle** vorgenommen – kein manuelles Editieren von Dateien nötig.\n\n"
                "👉 Nutze das Dropdown-Menü unten, um die Befehle der einzelnen Module einzusehen."
            )
            embed.add_field(name="🔧 Wichtigste Schnellstart-Befehle", value=(
                "• `/setup dashboard` — Vollständige Konfigurationsübersicht\n"
                "• `/tickets panel` — Support- & Bewerbungszentrum posten\n"
                "• `/rangliste setup` — Rotierende Rangliste einrichten\n"
                "• `/einheiten setup` — Truppen-Roster erstellen\n"
                "• `/backup create` — Sofortiges Datenbank-Backup erstellen"
            ), inline=False)

        elif choice == "rangliste":
            embed.title = "✨ Modul: Ranglisten-Rotation & Tryouts (TOs)"
            embed.description = "Das Ranglisten-Embed wechselt vollautomatisch alle 3 Minuten zwischen den 4 GAR-Fraktionen:\n*(Jedi-Orden ➔ Militär/GAR ➔ Republic Navy ➔ Senat Commando)*."
            embed.add_field(name="/rangliste setup", value="Richtet die automatische Rotation im gewählten Kanal ein.\n`Berechtigung: Administrator`", inline=False)
            embed.add_field(name="/rangliste pause [grund]", value="Pausiert die Rotation sofort (z. B. während eines Rekrutierungs-Tryouts).\n`Berechtigung: Server verwalten`", inline=False)
            embed.add_field(name="/rangliste pin [fraktion]", value="Friert das Embed dauerhaft auf einer bestimmten Fraktion ein.\n`Berechtigung: Server verwalten`", inline=False)
            embed.add_field(name="/rangliste resume", value="Setzt die automatische 3-Minuten-Rotation fort.\n`Berechtigung: Server verwalten`", inline=False)
            embed.add_field(name="/rangliste status", value="Gibt Auskunft über den aktuellen Status der Rotation.\n`Berechtigung: Alle`", inline=False)

        elif choice == "einheiten":
            embed.title = "🛡️ Modul: Einheiten-System & Live-Roster"
            embed.description = "Verwaltet Einheiten, Positionen und IC-Namen mit automatischer Aktualisierung des Server-Rosters."
            embed.add_field(name="/einheitsetzen", value="Trägt ein Mitglied in eine Einheit ein oder ändert seine Position.\n`Syntax: /einheitsetzen [einheit] [position] [dc_name] [ic_name]`\n`Berechtigung: Rollen verwalten`", inline=False)
            embed.add_field(name="/einheitentfernen", value="Löscht ein Mitglied aus einer Einheit.\n`Syntax: /einheitentfernen [einheit] [dc_name]`\n`Berechtigung: Rollen verwalten`", inline=False)
            embed.add_field(name="/einheiten setup", value="Erstellt ein Live-Roster-Embed in einem Kanal (für eine Einheit oder 'ALL'). Dieses aktualisiert sich bei jeder Änderung in Echtzeit!\n`Berechtigung: Administrator`", inline=False)
            embed.add_field(name="/einheiten liste", value="Zeigt eine schnelle Übersicht aller oder einer bestimmten Einheit.\n`Berechtigung: Alle`", inline=False)

        elif choice == "tickets":
            embed.title = "🎫 Modul: Enterprise Ticket- & Bewerbungssystem"
            embed.description = "Vollständiges Support- und Bewerbungssystem mit Begründungspflicht via Modal, individuellen Rollen-Pings und 1-10 Sterne Bewertung."
            embed.add_field(name="/tickets panel", value="Postet das offizielle Hauptpanel mit Buttons für Support, Bewerbungen und Custom Skins.\n`Berechtigung: Administrator`", inline=False)
            embed.add_field(name="/tickets role", value="Legt fest, welche Rolle für eine bestimmte Ticket-Kategorie (z. B. Custom Skin oder Bau-Team) zuständig ist und gepingt wird.\n`Syntax: /tickets role [kategorie] [rolle]`\n`Berechtigung: Administrator`", inline=False)
            embed.add_field(name="/setup tickets", value="Konfiguriert die Ticket-Kategorie, die Supporter-Rolle sowie die Log- und Bewertungskanäle.\n`Berechtigung: Administrator`", inline=False)
            embed.add_field(name="Interaktive Buttons im Ticket", value=(
                "• `[ ✋ Übernehmen ]` — Weist den Supporter zu und signalisiert dem User, wer hilft\n"
                "• `[ 🔄 Weiterleiten ]` — Leitet das Ticket an eine andere Abteilung weiter und benachrichtigt diese\n"
                "• `[ ➕ User hinzufügen ]` — Fügt weitere User (Zeugen/Team) zum Ticket hinzu\n"
                "• `[ 🔒 Schließen ]` — Schließt das Ticket mit Pflicht-Begründungsmodal"
            ), inline=False)

        elif choice == "birthday":
            embed.title = "🎂 Modul: Geburtstagssystem"
            embed.description = "Verwaltet Geburtstage der Spieler, führt eine Live-Liste und gratuliert automatisch am Ehrentag mit einer temporären Rolle."
            embed.add_field(name="/geburtstag eintragen", value="Trage deinen Geburtstag für die Community ein.\n`Syntax: /geburtstag eintragen [tag] [monat] [jahr:optional]`\n`Berechtigung: Alle`", inline=False)
            embed.add_field(name="/geburtstag loeschen", value="Löscht deinen Geburtstag wieder aus der Datenbank.\n`Berechtigung: Alle`", inline=False)
            embed.add_field(name="/geburtstag liste", value="Zeigt eine Vorschau der nächsten anstehenden Geburtstage.\n`Berechtigung: Alle`", inline=False)
            embed.add_field(name="/setup_geburtstag channel", value="Richtet den Geburtstagskanal mit dem Live-Board und die automatische Geburtstagsrolle ein.\n`Syntax: /setup_geburtstag channel [channel] [rolle:optional]`\n`Berechtigung: Administrator`", inline=False)

        elif choice == "voice":
            embed.title = "🔊 Modul: Dynamic Voice (\"Das Talk\")"
            embed.description = "Join-to-Create: Erstellt automatisch temporäre Sprachkanäle und löscht sie wieder, sobald sie leer sind."
            embed.add_field(name="/voice setup", value="Legt den Hub-Kanal (z. B. `➕ Talk erstellen`) und die Ziel-Kategorie fest.\n`Berechtigung: Administrator`", inline=False)

        elif choice == "counting":
            embed.title = "🔢 Modul: Zahlenspiel (#zahlenspiel)"
            embed.description = "Gemeinschaftliches Hochzählen mit Bot-Häkchen (✅) und Highscore-Erfassung."
            embed.add_field(name="/counting setup", value="Richtet den Textkanal für das Zahlenspiel ein und postet die Spielregeln.\n`Berechtigung: Administrator`", inline=False)
            embed.add_field(name="/counting status", value="Zeigt den aktuellen Zählerstand und den bisherigen Server-Rekord an.\n`Berechtigung: Alle`", inline=False)

        elif choice == "welcome":
            embed.title = "👋 Modul: Willkommen & Abschied"
            embed.description = "Automatische Begrüßung und Verabschiedung mit Variablen wie `{mention}`, `{user}`, `{server}`, `{count}`."
            embed.add_field(name="/welcome setup_join", value="Konfiguriert den Willkommenskanal, Nachrichtentext und Status.\n`Berechtigung: Administrator`", inline=False)
            embed.add_field(name="/welcome setup_leave", value="Konfiguriert den Abschiedskanal, Nachrichtentext und Status.\n`Berechtigung: Administrator`", inline=False)

        elif choice == "admin":
            embed.title = "⚙️ Modul: Administration & Datenbank-Backups"
            embed.description = "Zentrale Verwaltung und Datensicherheit wie im IT-Systemhaus."
            embed.add_field(name="/setup dashboard", value="Zeigt das visuelle Server-Dashboard mit allen aktuellen Einstellungen.\n`Berechtigung: Administrator`", inline=False)
            embed.add_field(name="/backup create", value="Erstellt sofort ein Backup der SQLite-Datenbank und sendet die `.db`-Datei als Anhang direkt im Discord!\n`Berechtigung: Administrator`", inline=False)
            embed.add_field(name="/backup list", value="Listet alle bisherigen Backups auf dem Proxmox-Server auf.\n`Berechtigung: Administrator`", inline=False)

        await interaction.response.edit_message(embed=embed)


class HelpView(ui.View):
    def __init__(self):
        super().__init__(timeout=180)
        self.add_item(HelpSelect())


class Help(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db

    @app_commands.command(name="github", description="Zeigt den Open-Source Quellcode und das GitHub-Repository des Bots")
    async def github_command(self, interaction: discord.Interaction):
        await interaction.response.defer()

        cfg = await self.db.get_settings(interaction.guild_id) if interaction.guild_id else {}
        repo_url = cfg.get("github_url") or DEFAULT_GITHUB_URL
        clean_repo_name = repo_url.replace("https://github.com/", "")
        clean_web_name = DEV_WEBSITE.replace("https://", "")

        embed = discord.Embed(
            title="📦 Open-Source Quellcode & GitHub Repository",
            description=(
                "Der offizielle Discord-Bot der **Republic of Aurek Community** ist 100% transparent und quelloffen!\n"
                "Der vollständige Quellcode aller Module, Datenbank-Architekturen und Cogs steht für die Community auf GitHub bereit.\n\n"
                f"🛠️ **Entwicklung:** Programmiert von {DEV_MENTION}\n"
                f"📦 **Repository:** [{clean_repo_name}]({repo_url})\n"
                f"🌐 **Website:** [{clean_web_name}]({DEV_WEBSITE})\n\n"
                f"> *„{DEV_MOTTO}“*"
            ),
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )
        embed.add_field(
            name="⚙️ Tech-Stack",
            value="• Python 3.11\n• discord.py 2.x\n• SQLite (WAL-Modus)",
            inline=True
        )
        embed.add_field(
            name="📜 Lizenz & Server",
            value="• Open-Source (MIT)\n• Proxmox VE (LXC 111)\n• PM2 Cluster",
            inline=True
        )
        embed.set_footer(text=f"ROA Open Source • {DEV_FOOTER}")
        if self.bot.user and self.bot.user.display_avatar:
            embed.set_thumbnail(url=self.bot.user.display_avatar.url)

        view = ui.View()
        view.add_item(ui.Button(label="GitHub Repository", url=repo_url, style=discord.ButtonStyle.link, emoji="📦"))
        view.add_item(ui.Button(label="Entwickler-Website", url=DEV_WEBSITE, style=discord.ButtonStyle.link, emoji="🌐"))

        await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(name="source", description="Alias für /github – Quellcode-Link")
    async def source_command(self, interaction: discord.Interaction):
        await self.github_command(interaction)

    @app_commands.command(name="help", description="Zeigt das Hauptmenü und alle Befehle des ROA Community Bots")
    async def help_command(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="🌌 Republic of Aurek – Befehlszentrale",
            description=(
                "Willkommen im offiziellen Handbuch des **ROA Community Bots**!\n\n"
                "Der Bot wurde speziell für die Anforderungen der Republic of Aurek Community entwickelt.\n"
                "Alle Einstellungen werden **zu 100% über Discord Slash-Befehle** vorgenommen – kein manuelles Editieren von Dateien nötig.\n\n"
                "👉 **Wähle unten im Menü ein Modul aus**, um die passenden Befehle und Berechtigungen einzusehen."
            ),
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )
        embed.add_field(name="🔧 Wichtigste Schnellstart-Befehle", value=(
            "• `/setup dashboard` — Vollständige Konfigurationsübersicht\n"
            "• `/tickets panel` — Support- & Bewerbungszentrum posten\n"
            "• `/rangliste setup` — Rotierende Rangliste einrichten\n"
            "• `/einheiten setup` — Truppen-Roster erstellen\n"
            "• `/backup create` — Sofortiges Datenbank-Backup erstellen"
        ), inline=False)
        embed.set_footer(text=f"ROA Handbuch • {DEV_FOOTER}")

        view = HelpView()
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    @app_commands.command(name="aurek", description="Kurzübersicht und Status des Aurek-Systems")
    async def aurek_command(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="🌌 Republic of Aurek – Systemstatus",
            description="Alle Kernsysteme laufen stabil auf dem Proxmox-Server (LXC 111).",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="Ping", value=f"`{round(self.bot.latency * 1000)} ms`", inline=True)
        embed.add_field(name="Server", value=f"`{len(self.bot.guilds)}`", inline=True)
        embed.add_field(name="🛠️ Entwicklung", value=f"Programmiert von {DEV_MENTION}", inline=False)
        embed.add_field(name="Hilfe & Befehle", value="Nutze `/help` für das interaktive Handbuch.", inline=False)
        embed.set_footer(text=f"ROA System • {DEV_FOOTER}")
        if self.bot.user and self.bot.user.display_avatar:
            embed.set_thumbnail(url=self.bot.user.display_avatar.url)
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Help(bot, db))
