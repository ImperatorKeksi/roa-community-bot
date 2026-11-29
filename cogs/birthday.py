"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/birthday.py
BESCHREIBUNG:   Geburtstagssystem der Republic of Aurek Community.
                - Eintragen, Ändern und Löschen von Geburtstagen (/geburtstag)
                - Live-aktualisiertes Geburtstagslisten-Embed im Zielkanal
                - Automatischer Background-Loop (alle 30 Min.) für Gratulationen
                - Automatische Vergabe und Rücknahme der Geburtstagsrolle

SERVER:         Republic of Aurek Community (Star Wars GAR Roleplay)
ENTWICKLER:     Imperator Keksi
DISCORD-ID:     660922908427812885
GITHUB-REPO:    https://github.com/ImperatorKeksi/roa-community-bot
LIZENZ:         Open-Source (MIT)
=============================================================================
"""

import discord
from discord.ext import commands, tasks
from discord import app_commands
import logging
from datetime import datetime, date
from typing import Optional

from config import COLOR_PRIMARY, COLOR_SUCCESS, DEV_FOOTER
from database.db import Database

logger = logging.getLogger("roa.birthday")

MONTHS = [
    "", "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember"
]


class Birthday(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db
        self.birthday_check_loop.start()

    def cog_unload(self):
        self.birthday_check_loop.cancel()

    async def build_birthday_board(self, guild: discord.Guild) -> discord.Embed:
        """Erstellt das Live-Übersichts-Embed aller Geburtstage auf dem Server"""
        birthdays = await self.db.get_all_birthdays(guild.id)

        embed = discord.Embed(
            title="🎂 Republic of Aurek – Offizielle Geburtstagsliste",
            description="Hier sind die Ehrentage unserer Community-Mitglieder verzeichnet!\nTrage deinen eigenen Geburtstag mit `/geburtstag eintragen` ein.\n",
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )

        if not birthdays:
            embed.description += "\n*Aktuell sind noch keine Geburtstage eingetragen.*"
        else:
            today = date.today()
            # Sortiere nach Tagen bis zum nächsten Geburtstag (inkl. Schaltjahr-Sicherheit)
            def days_until(b):
                try:
                    b_date = date(today.year, b["month"], b["day"])
                except ValueError:
                    # Schaltjahr-Fallback: 29. Feb -> 28. Feb im Nicht-Schaltjahr
                    b_date = date(today.year, b["month"], 28)
                if b_date < today:
                    try:
                        b_date = date(today.year + 1, b["month"], b["day"])
                    except ValueError:
                        b_date = date(today.year + 1, b["month"], 28)
                return (b_date - today).days

            sorted_b = sorted(birthdays, key=days_until)
            lines = []
            for b in sorted_b[:25]:  # Zeige nächste 25 an
                user = guild.get_member(b["user_id"])
                user_name = user.mention if user else f"<@{b['user_id']}>"
                month_name = MONTHS[b["month"]]
                year_str = f" ({b['year']})" if b.get("year") else ""
                
                # Prüfen ob heute
                if b["day"] == today.day and b["month"] == today.month:
                    lines.append(f"🎉 **HEUTE:** {user_name} feiert Geburtstag! 🎂")
                else:
                    days_left = days_until(b)
                    lines.append(f"🔹 **{b['day']}. {month_name}{year_str}** — {user_name} *(in {days_left} Tagen)*")

            embed.add_field(name="📅 Nächste anstehende Geburtstage", value="\n".join(lines), inline=False)

        embed.set_footer(text=f"ROA Geburtstage • {DEV_FOOTER}")
        return embed

    async def update_board(self, guild: discord.Guild):
        """Aktualisiert die Live-Nachricht im Geburtstagskanal"""
        cfg = await self.db.get_settings(guild.id)
        chan_id = cfg.get("birthday_channel_id")
        msg_id = cfg.get("birthday_message_id")

        if not chan_id or not msg_id:
            return

        channel = guild.get_channel(chan_id)
        if not channel:
            return

        try:
            msg = await channel.fetch_message(msg_id)
            embed = await self.build_birthday_board(guild)
            await msg.edit(embed=embed)
        except Exception as e:
            logger.error(f"Konnte Geburtstags-Board in {guild.name} nicht aktualisieren: {e}")

    @tasks.loop(minutes=30)
    async def birthday_check_loop(self):
        """Prüft alle 30 Minuten auf Geburtstage, gratuliert und vergibt/entzieht Rollen"""
        try:
            await self.bot.wait_until_ready()
        except RuntimeError:
            return
        today = date.today()

        for guild in self.bot.guilds:
            cfg = await self.db.get_settings(guild.id)
            role_id = cfg.get("birthday_role_id")
            chan_id = cfg.get("birthday_channel_id")

            role = guild.get_role(role_id) if role_id else None
            channel = guild.get_channel(chan_id) if chan_id else None

            # 1. Heutige Geburtstage prüfen
            today_birthdays = await self.db.get_today_birthdays(today.day, today.month)
            for b in today_birthdays:
                if b["guild_id"] != guild.id:
                    continue

                member = guild.get_member(b["user_id"])
                if not member:
                    continue

                # Rolle vergeben
                if role and role not in member.roles:
                    try:
                        await member.add_roles(role, reason="Geburtstagskind des Tages")
                    except Exception as e:
                        logger.warning(f"Konnte Geburtstagsrolle nicht an {member} vergeben: {e}")

                # Gratulation senden, falls noch nicht in diesem Jahr
                if b.get("last_congratulated_year", 0) < today.year:
                    await self.db.set_birthday_congratulated(member.id, guild.id, today.year)
                    if channel:
                        embed = discord.Embed(
                            title="🎉 Alles Gute zum Geburtstag! 🎂",
                            description=(
                                f"Die gesamte **Republic of Aurek Community** gratuliert heute {member.mention} ganz herzlich zum Geburtstag!\n\n"
                                f"Möge die Macht mit dir sein! Lass dich heute gebührend feiern! 🎁✨"
                            ),
                            color=COLOR_SUCCESS,
                            timestamp=datetime.now()
                        )
                        if member.avatar:
                            embed.set_thumbnail(url=member.avatar.url)
                        embed.set_footer(text=f"ROA Geburtstage • {DEV_FOOTER}")
                        try:
                            await channel.send(content=f"🎉 {member.mention}", embed=embed)
                        except Exception as e:
                            logger.error(f"Fehler beim Senden der Geburtstags-Gratulation: {e}")

            # 2. Rolle bei Mitgliedern entfernen, die heute NICHT Geburtstag haben
            if role:
                for member in role.members:
                    # Prüfen ob Mitglied heute Geburtstag hat
                    b_record = await self.db.get_birthday(member.id, guild.id)
                    is_today = b_record and b_record["day"] == today.day and b_record["month"] == today.month
                    if not is_today:
                        try:
                            await member.remove_roles(role, reason="Geburtstag ist vorbei")
                        except Exception as e:
                            logger.warning(f"Konnte Geburtstagsrolle nicht von {member} entfernen: {e}")

    @birthday_check_loop.before_loop
    async def before_check(self):
        try:
            await self.bot.wait_until_ready()
        except RuntimeError:
            pass

    # ==========================
    # SLASH COMMANDS (/geburtstag)
    # ==========================
    bday_group = app_commands.Group(name="geburtstag", description="Eintragen und Verwalten von Geburtstagen")

    @bday_group.command(name="eintragen", description="Trage deinen Geburtstag für die Community-Liste ein")
    @app_commands.describe(
        tag="Tag deines Geburtstags (1-31)",
        monat="Monat deines Geburtstags (1-12)",
        jahr="Optionales Geburtsjahr (z. B. 2004)"
    )
    async def set_bday(self, interaction: discord.Interaction, tag: int, monat: int, jahr: Optional[int] = None):
        await interaction.response.defer(ephemeral=True)

        if tag < 1 or tag > 31 or monat < 1 or monat > 12:
            await interaction.followup.send("❌ Bitte gib ein gültiges Datum ein (Tag: 1-31, Monat: 1-12).", ephemeral=True)
            return

        if jahr and (jahr < 1920 or jahr > datetime.now().year):
            await interaction.followup.send("❌ Bitte gib ein realistisches Geburtsjahr an.", ephemeral=True)
            return

        # Plausibilitätsprüfung für tatsächliche Kalendertage (z. B. kein 31. Februar)
        test_year = jahr if jahr else 2000  # 2000 ist Schaltjahr für den 29. Februar
        try:
            date(test_year, monat, tag)
        except ValueError:
            month_label = MONTHS[monat]
            await interaction.followup.send(
                f"❌ Ungültiges Datum: Der Monat **{month_label}** hat keinen **{tag}. Tag**!",
                ephemeral=True
            )
            return

        await self.db.set_birthday(
            user_id=interaction.user.id,
            guild_id=interaction.guild_id,
            day=tag,
            month=monat,
            year=jahr
        )

        # Live-Board aktualisieren
        await self.update_board(interaction.guild)

        year_text = f" {jahr}" if jahr else ""
        month_name = MONTHS[monat]
        await interaction.followup.send(
            f"✅ **Dein Geburtstag wurde gespeichert!**\n"
            f"📅 Datum: **{tag}. {month_name}{year_text}**\n\n"
            f"An deinem Ehrentag wird dir im Server gratuliert und du erhältst automatisch die Geburtstagsrolle!",
            ephemeral=True
        )

    @bday_group.command(name="loeschen", description="Löscht deinen Geburtstag aus der Datenbank")
    async def delete_bday(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        deleted = await self.db.delete_birthday(interaction.user.id, interaction.guild_id)

        if deleted:
            await self.update_board(interaction.guild)
            await interaction.followup.send("✅ Dein Geburtstag wurde erfolgreich aus der Datenbank gelöscht.", ephemeral=True)
        else:
            await interaction.followup.send("ℹ️ Du hattest bisher keinen Geburtstag eingetragen.", ephemeral=True)

    @bday_group.command(name="liste", description="Zeigt die Geburtstagsübersicht des Servers")
    async def list_bdays(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        embed = await self.build_birthday_board(interaction.guild)
        await interaction.followup.send(embed=embed, ephemeral=True)

    # ==========================
    # SETUP COMMAND (/setup geburtstag)
    # ==========================
    setup_group = app_commands.Group(name="setup_geburtstag", description="Konfiguration des Geburtstagssystems")

    @setup_group.command(name="channel", description="Richtet den Geburtstagskanal und die Geburtstagsrolle ein")
    @app_commands.describe(
        channel="Der Textkanal für die Live-Geburtstagsliste und Gratulationen",
        rolle="Die temporäre Rolle für das Geburtstagskind (z. B. @Geburtstagskind)"
    )
    @app_commands.default_permissions(administrator=True)
    async def setup_bday(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        rolle: Optional[discord.Role] = None
    ):
        await interaction.response.defer(ephemeral=True)

        embed = await self.build_birthday_board(interaction.guild)
        board_msg = await channel.send(embed=embed)

        updates = {
            "birthday_channel_id": channel.id,
            "birthday_message_id": board_msg.id
        }
        if rolle:
            updates["birthday_role_id"] = rolle.id

        await self.db.update_settings(interaction.guild_id, **updates)

        role_text = f" und Rolle {rolle.mention}" if rolle else ""
        await interaction.followup.send(
            f"✅ **Geburtstagssystem erfolgreich eingerichtet!**\n"
            f"Kanal: {channel.mention}{role_text}\n"
            f"Das Live-Board wurde erstellt und aktualisiert sich ab sofort bei jeder Eintragung.",
            ephemeral=True
        )


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Birthday(bot, db))
