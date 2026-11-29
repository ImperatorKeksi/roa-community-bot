"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/einheiten.py
BESCHREIBUNG:   Einheiten- & Roster-Verwaltung für Star Wars GAR MilSim.
                - Offizielles Panel: "Aktueller Stand der Einheiten"
                - Kategorien: Infanterie, Flotte, Unterstützung, Event Einheit
                - Status: 🔴 Besetzt, 🟢 Frei, 🔒 Gesperrt, 🕒 Testzeit
                - Echtzeit-Aktualisierung im Zielkanal (#unsere-einheit-posten)
                - Inklusive Befehlsübersicht und Entwickler-Tag (@Imperator Keksi)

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
from typing import Optional, Literal, List, Dict, Any
from datetime import datetime

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_DANGER,
    DEV_FOOTER, DEV_NAME, DEV_DISCORD_ID, DEV_MENTION
)
from database.db import Database

logger = logging.getLogger("roa.einheiten")

# Offizielle ROA Einheitenkategorien (Exakt nach Server-Vorlage)
ROA_UNIT_CATEGORIES = [
    {
        "category": "—— 🪖 Infanterie ——",
        "units": [
            {"name": "605th Bataillon", "prefix": "⚔️ ", "default_l": "Frei", "default_s": "Frei"},
            {"name": "27st Blackpanther Bataillon", "prefix": "⚔️ ", "default_l": "Frei", "default_s": "Frei"},
            {"name": "Clone Regiment", "prefix": "⚔️ ", "default_l": "Frei", "default_s": "Frei"}
        ]
    },
    {
        "category": "—— ⚓ Republikanische Flotte ——",
        "units": [
            {"name": "Navy", "prefix": "", "default_l": "Frei", "default_s": "Frei"},
            {"name": "AVP", "prefix": "", "default_l": "Frei", "default_s": "Frei"},
            {"name": "Jedi Orden", "prefix": "", "default_l": "Gesperrt", "default_s": "Gesperrt"}
        ]
    },
    {
        "category": "—— 🔧 Unterstützungseinheiten ——",
        "units": [
            {"name": "Engineering Company", "prefix": "", "default_l": "Frei", "default_s": "Frei"},
            {"name": "27st Medical Corps", "prefix": "", "default_l": "Frei", "default_s": "Frei"},
            {"name": "Schocktruppen", "prefix": "", "default_l": "Frei", "default_s": "Frei"},
            {"name": "Advanced Recon Commandos", "prefix": "", "default_l": "Gesperrt", "default_s": "Gesperrt"}
        ]
    },
    {
        "category": "—— 🛡️ Event Einheit ——",
        "units": [
            {"name": "Senat Commandos", "prefix": "", "default_l": "Frei", "default_s": "Frei"}
        ]
    }
]

STANDARD_UNITS = [
    "605th Bataillon",
    "27st Blackpanther Bataillon",
    "Clone Regiment",
    "Navy",
    "AVP",
    "Jedi Orden",
    "Engineering Company",
    "27st Medical Corps",
    "Schocktruppen",
    "Advanced Recon Commandos",
    "Senat Commandos"
]


async def unit_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
    """Autocomplete für Einheiten-Namen"""
    return [
        app_commands.Choice(name=u, value=u)
        for u in STANDARD_UNITS
        if current.lower() in u.lower()
    ][:25]


class Einheiten(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db

    async def cog_load(self):
        asyncio.create_task(self._startup_sync())

    async def _startup_sync(self):
        try:
            await self.bot.wait_until_ready()
            for guild in self.bot.guilds:
                await self.update_all_rosters(guild.id)
        except Exception as e:
            logger.error(f"Fehler beim automatischen Roster-Startup-Sync: {e}")

    async def update_all_rosters(self, guild_id: int):
        """Aktualisiert alle registrierten Live-Roster-Embeds auf dem Server in Echtzeit"""
        rosters = await self.db.get_unit_rosters(guild_id)
        for roster in rosters:
            channel_id = roster["channel_id"]
            message_id = roster["message_id"]

            channel = self.bot.get_channel(channel_id)
            if not channel:
                try:
                    channel = await self.bot.fetch_channel(channel_id)
                except Exception:
                    continue

            try:
                message = channel.get_partial_message(message_id)
                embed = await self.build_roster_embed(guild_id)
                await message.edit(embed=embed)
            except discord.NotFound:
                logger.warning(f"Roster-Nachricht {message_id} in {channel_id} nicht gefunden.")
            except Exception as e:
                logger.error(f"Fehler beim Aktualisieren des Roster-Embeds {message_id}: {e}")

    def format_slot_line(self, position_label: str, slot: Optional[Dict[str, Any]], default_status: str = "Frei") -> str:
        """Formatiert eine Leitungszeile gemäß ROA-Farbschema und Legende"""
        status = slot.get("status") if slot else default_status
        user_id = slot.get("discord_user_id") if slot else None
        user_name = slot.get("discord_user_name") if slot else None
        ic_name = slot.get("ic_name") if slot else None

        user_tag = f"<@{user_id}>" if user_id else (f"@{user_name}" if user_name else "")
        ic_suffix = f" ({ic_name})" if ic_name else ""

        if status == "Besetzt":
            info = f"{user_tag}{ic_suffix}".strip() or "Besetzt"
            return f"🔴 {position_label}: {info}"
        elif status == "Testzeit":
            info = f"{user_tag}{ic_suffix}".strip() or "Testzeit"
            return f"🕒 🔴 {position_label}: {info}"
        elif status == "Gesperrt":
            return f"🔒 {position_label}: Gesperrt"
        else:
            return f"🟢 {position_label}: Frei"

    async def build_roster_embed(self, guild_id: int) -> discord.Embed:
        """Baut das offizielle 'Aktueller Stand der Einheiten'-Embed"""
        slots = await self.db.get_unit_slots(guild_id)
        # Schneller Lookup: (LOWER(unit_name), LOWER(position)) -> slot
        slot_map: Dict[tuple, Dict[str, Any]] = {
            (s["unit_name"].strip().lower(), s["position"].strip().lower()): s
            for s in slots
        }

        embed = discord.Embed(
            title="📋 Aktueller Stand der Einheiten",
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )

        desc_parts = [
            "**Legende:** 🔴 Besetzt  🟢 Frei  🔒 Gesperrt  🕒 Testzeit\n"
        ]

        for cat in ROA_UNIT_CATEGORIES:
            desc_parts.append(f"\n{cat['category']}")
            for unit in cat["units"]:
                u_name = unit["name"]
                prefix = unit["prefix"]

                l_slot = slot_map.get((u_name.lower(), "leitung"))
                s_slot = slot_map.get((u_name.lower(), "stellv. leitung"))

                l_text = self.format_slot_line("Leitung", l_slot, unit.get("default_l", "Frei"))
                s_text = self.format_slot_line("Stellv. Leitung", s_slot, unit.get("default_s", "Frei"))

                desc_parts.append(f"{prefix}{u_name}\n{l_text}\n{s_text}\n")

        embed.description = "\n".join(desc_parts)

        # 1. Befehle zur Einheitenverwaltung
        embed.add_field(
            name="⚙️ Befehle zur Einheitenverwaltung",
            value=(
                "• `/einheitsetzen [einheit] [position] [status] [dc_name] [ic_name]`\n"
                "• `/einheitentfernen [einheit] [position]` — Setzt Position auf Frei"
            ),
            inline=False
        )

        # 2. Entwickler-Attribution mit interaktivem Mention-Tag
        embed.add_field(
            name="🛠️ Entwicklung",
            value=f"Programmiert von {DEV_MENTION}",
            inline=False
        )

        embed.set_footer(text=f"ROA | Community Verwaltung • Bewerbungen über das Ticket-System • {DEV_FOOTER}")
        return embed

    # ==========================
    # COMMANDS
    # ==========================
    @app_commands.command(
        name="einheitsetzen",
        description="Aktualisiert die Einheiten-Besetzung (Leitung / Stellv. Leitung)"
    )
    @app_commands.describe(
        einheit="Name der Einheit (wähle aus der Liste oder tippe den Namen)",
        position="Position innerhalb der Einheit",
        status="Status der Position",
        dc_name="Der Discord-Account des Spielers (falls besetzt oder Testzeit)",
        ic_name="Der In-Character Name des Spielers (z. B. 2306 Rexstar)"
    )
    @app_commands.autocomplete(einheit=unit_autocomplete)
    @app_commands.default_permissions(manage_roles=True)
    async def einheitsetzen(
        self,
        interaction: discord.Interaction,
        einheit: str,
        position: Literal["Leitung", "Stellv. Leitung"],
        status: Literal["Besetzt", "Frei", "Gesperrt", "Testzeit"],
        dc_name: Optional[discord.Member] = None,
        ic_name: Optional[str] = None
    ):
        await interaction.response.defer(ephemeral=True)

        user_id = dc_name.id if dc_name else None
        user_name = dc_name.display_name if dc_name else None
        clean_ic = ic_name.strip() if ic_name else None

        await self.db.set_unit_slot(
            guild_id=interaction.guild_id,
            unit_name=einheit.strip(),
            position=position,
            status=status,
            user_id=user_id,
            user_name=user_name,
            ic_name=clean_ic
        )

        # Auch in unit_members pflegen für Roster-Lookups
        if dc_name and status in ["Besetzt", "Testzeit"]:
            await self.db.set_unit_member(
                guild_id=interaction.guild_id,
                unit_name=einheit.strip(),
                position=position,
                user_id=dc_name.id,
                user_name=str(dc_name),
                ic_name=clean_ic or dc_name.display_name
            )
        elif status == "Frei" and dc_name:
            await self.db.remove_unit_member(interaction.guild_id, einheit.strip(), dc_name.id)

        # Alle Live-Roster sofort in Echtzeit aktualisieren
        await self.update_all_rosters(interaction.guild_id)

        badge = "🔴" if status == "Besetzt" else ("🕒 🔴" if status == "Testzeit" else ("🔒" if status == "Gesperrt" else "🟢"))
        user_info = f"({dc_name.mention} | `{clean_ic}`)" if dc_name else ""

        embed = discord.Embed(
            title="✅ Einheiten-Status aktualisiert",
            description=(
                f"Die Position wurde erfolgreich angepasst und die Live-Liste aktualisiert!\n\n"
                f"🛡️ **Einheit:** `{einheit.strip()}`\n"
                f"🎖️ **Position:** `{position}`\n"
                f"📊 **Status:** {badge} **{status}** {user_info}"
            ),
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"ROA Einheiten • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(
        name="einheitentfernen",
        description="Setzt eine Position in einer Einheit wieder auf 'Frei'"
    )
    @app_commands.describe(
        einheit="Name der Einheit",
        position="Position, die freigegeben werden soll (Leitung oder Stellv. Leitung)"
    )
    @app_commands.autocomplete(einheit=unit_autocomplete)
    @app_commands.default_permissions(manage_roles=True)
    async def einheitentfernen(
        self,
        interaction: discord.Interaction,
        einheit: str,
        position: Literal["Leitung", "Stellv. Leitung"]
    ):
        await interaction.response.defer(ephemeral=True)

        await self.db.reset_unit_slot(interaction.guild_id, einheit.strip(), position)

        # Alle Live-Roster sofort in Echtzeit aktualisieren
        await self.update_all_rosters(interaction.guild_id)

        embed = discord.Embed(
            title="✅ Position freigegeben",
            description=(
                f"Die Position **{position}** der Einheit **{einheit.strip()}** "
                f"wurde auf 🟢 **Frei** zurückgesetzt und das Live-Panel aktualisiert."
            ),
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"ROA Einheiten • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    einheiten_group = app_commands.Group(name="einheiten", description="Verwaltung und Anzeige von Einheiten")

    @einheiten_group.command(name="setup", description="Erstellt das offizielle Live-Roster-Embed im gewählten Kanal")
    @app_commands.describe(channel="Kanal für die Einheitenübersicht (z. B. #unsere-einheit-posten)")
    @app_commands.default_permissions(administrator=True)
    async def setup_roster(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel
    ):
        await interaction.response.defer(ephemeral=True)

        embed = await self.build_roster_embed(interaction.guild_id)
        msg = await channel.send(embed=embed)

        await self.db.register_unit_roster_message(
            guild_id=interaction.guild_id,
            channel_id=channel.id,
            message_id=msg.id,
            unit_name="ALL"
        )

        await interaction.followup.send(
            f"✅ Das offizielle **Einheiten-Live-Panel** wurde in {channel.mention} aufgesetzt!\n\n"
            f"Jede Änderung über `/einheitsetzen` oder `/einheitentfernen` aktualisiert "
            f"die Nachricht ab sofort **automatisch in Echtzeit**.",
            ephemeral=True
        )

    @einheiten_group.command(name="status", description="Zeigt die aktuelle Einheitenübersicht an")
    async def list_units(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        embed = await self.build_roster_embed(interaction.guild_id)
        await interaction.followup.send(embed=embed, ephemeral=True)

    @einheiten_group.command(name="refresh", description="Aktualisiert alle bestehenden Live-Roster-Embeds manuell")
    @app_commands.default_permissions(manage_roles=True)
    async def refresh_rosters(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await self.update_all_rosters(interaction.guild_id)
        await interaction.followup.send("🔄 Alle Einheiten-Live-Embeds wurden erfolgreich synchronisiert!", ephemeral=True)


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Einheiten(bot, db))
