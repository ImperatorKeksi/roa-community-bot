"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/einheiten.py
BESCHREIBUNG:   Einheiten- & Roster-Verwaltung für Star Wars GAR MilSim.
                - Zuweisen von Einheiten, Positionen und IC-Namen: /einheitsetzen
                - Entfernen von Mitgliedern: /einheitentfernen
                - Automatisches Live-Roster-Embed im Zielkanal: /einheiten setup
                - Jede Änderung aktualisiert das Server-Embed in Echtzeit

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
from typing import Optional, Literal
from datetime import datetime

from config import COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_DANGER, DEV_FOOTER
from database.db import Database

logger = logging.getLogger("roa.einheiten")


class Einheiten(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db

    async def update_all_rosters(self, guild_id: int, unit_name: Optional[str] = None):
        """Aktualisiert alle registrierten Live-Roster-Embeds auf dem Server"""
        rosters = await self.db.get_unit_rosters(guild_id, unit_name)
        for roster in rosters:
            channel_id = roster["channel_id"]
            message_id = roster["message_id"]
            target_unit = roster["unit_name"]

            channel = self.bot.get_channel(channel_id)
            if not channel:
                try:
                    channel = await self.bot.fetch_channel(channel_id)
                except Exception:
                    continue

            try:
                message = await channel.fetch_message(message_id)
                embed = await self.build_roster_embed(guild_id, target_unit)
                await message.edit(embed=embed)
            except Exception as e:
                logger.error(f"Fehler beim Aktualisieren des Roster-Embeds {message_id}: {e}")

    async def build_roster_embed(self, guild_id: int, unit_name: str) -> discord.Embed:
        """Baut ein professionelles Einheiten-Roster-Embed"""
        if unit_name == "ALL":
            embed = discord.Embed(
                title="📋 Republic of Aurek – Gesamte Truppen- & Einheitenübersicht",
                description="Hier sind alle registrierten Einheiten und ihre Besetzung aufgeführt.\n",
                color=COLOR_PRIMARY,
                timestamp=datetime.now()
            )
            all_units = await self.db.get_all_units(guild_id)
            if not all_units:
                embed.description += "\n*Aktuell sind noch keine Einheitenmitglieder eingetragen.*"
            else:
                for u in all_units:
                    members = await self.db.get_unit_members(guild_id, u)
                    lines = []
                    for m in members:
                        pos = m["position"]
                        badge = "👑" if "Leitung" in pos and "Stellv" not in pos else ("⭐" if "Stellv" in pos else "🔹")
                        lines.append(f"{badge} **{pos}:** <@{m['discord_user_id']}> | `{m['ic_name']}`")
                    embed.add_field(
                        name=f"🛡️ {u} ({len(members)} Soldaten)",
                        value="\n".join(lines) if lines else "*Keine Mitglieder*",
                        inline=False
                    )
        else:
            members = await self.db.get_unit_members(guild_id, unit_name)
            embed = discord.Embed(
                title=f"🛡️ Einheiten-Roster: {unit_name}",
                description=f"Offizielle Personalakte und Besetzung der **{unit_name}**.",
                color=COLOR_PRIMARY,
                timestamp=datetime.now()
            )

            leitung = [m for m in members if "Leitung" in m["position"] and "Stellv" not in m["position"]]
            stellv = [m for m in members if "Stellv" in m["position"]]
            mannschaft = [m for m in members if m not in leitung and m not in stellv]

            if leitung:
                val = "\n".join(f"👑 <@{m['discord_user_id']}> — `{m['ic_name']}`" for m in leitung)
                embed.add_field(name="Einheitsleitung (EL)", value=val, inline=False)
            if stellv:
                val = "\n".join(f"⭐ <@{m['discord_user_id']}> — `{m['ic_name']}`" for m in stellv)
                embed.add_field(name="Stellvertretung (Stellv. EL)", value=val, inline=False)
            if mannschaft:
                val = "\n".join(f"🔹 **{m['position']}:** <@{m['discord_user_id']}> — `{m['ic_name']}`" for m in mannschaft)
                embed.add_field(name=f"Mitglieder ({len(mannschaft)})", value=val, inline=False)

            if not members:
                embed.description += "\n\n*Aktuell sind noch keine Mitglieder für diese Einheit eingetragen.*"

        embed.set_footer(text=f"ROA • Live-Roster • {DEV_FOOTER}")
        return embed

    # ==========================
    # COMMANDS
    # ==========================
    @app_commands.command(
        name="einheitsetzen",
        description="Weist einem Discord-Nutzer eine Einheit, Position und IC-Namen zu"
    )
    @app_commands.describe(
        einheit="Name der Einheit (z. B. 501st Legion, 212th Attack Battalion, etc.)",
        position="Position innerhalb der Einheit",
        dc_name="Der Discord-Account des Spielers",
        ic_name="Der In-Character Name (z. B. CC-7567 Rex)"
    )
    @app_commands.default_permissions(manage_roles=True)
    async def einheitsetzen(
        self,
        interaction: discord.Interaction,
        einheit: str,
        position: Literal["Leitung", "Stellv. Leitung", "Offizier", "Mitglied", "Praktikant / Cadet"],
        dc_name: discord.Member,
        ic_name: str
    ):
        await interaction.response.defer(ephemeral=True)

        await self.db.set_unit_member(
            guild_id=interaction.guild_id,
            unit_name=einheit.strip(),
            position=position,
            user_id=dc_name.id,
            user_name=str(dc_name),
            ic_name=ic_name.strip()
        )

        # Live-Roster aktualisieren
        await self.update_all_rosters(interaction.guild_id, einheit.strip())

        embed = discord.Embed(
            title="✅ Einheiten-Eintrag aktualisiert",
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.add_field(name="Einheit", value=f"`{einheit}`", inline=True)
        embed.add_field(name="Position", value=f"`{position}`", inline=True)
        embed.add_field(name="Discord Name", value=dc_name.mention, inline=True)
        embed.add_field(name="IC Name", value=f"`{ic_name}`", inline=True)

        await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(
        name="einheitentfernen",
        description="Entfernt ein Mitglied aus einer Einheit"
    )
    @app_commands.describe(
        einheit="Name der Einheit",
        dc_name="Der Discord-Account des Spielers"
    )
    @app_commands.default_permissions(manage_roles=True)
    async def einheitentfernen(
        self,
        interaction: discord.Interaction,
        einheit: str,
        dc_name: discord.Member
    ):
        await interaction.response.defer(ephemeral=True)

        success = await self.db.remove_unit_member(
            guild_id=interaction.guild_id,
            unit_name=einheit.strip(),
            user_id=dc_name.id
        )

        if success:
            await self.update_all_rosters(interaction.guild_id, einheit.strip())
            await interaction.followup.send(
                f"✅ {dc_name.mention} wurde erfolgreich aus der Einheit **{einheit}** ausgetragen.",
                ephemeral=True
            )
        else:
            await interaction.followup.send(
                f"⚠️ {dc_name.mention} war nicht in der Einheit **{einheit}** eingetragen.",
                ephemeral=True
            )

    einheiten_group = app_commands.Group(name="einheiten", description="Verwaltung und Anzeige von Einheiten")

    @einheiten_group.command(name="setup", description="Erstellt ein automatisches Live-Roster-Embed im gewählten Kanal")
    @app_commands.describe(
        channel="Kanal für die Einheitenübersicht",
        einheit="Konkrete Einheit oder 'ALL' für eine Gesamtübersicht aller Einheiten"
    )
    @app_commands.default_permissions(administrator=True)
    async def setup_roster(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        einheit: Optional[str] = "ALL"
    ):
        await interaction.response.defer(ephemeral=True)
        target = einheit.strip() if einheit else "ALL"

        embed = await self.build_roster_embed(interaction.guild_id, target)
        msg = await channel.send(embed=embed)

        await self.db.register_unit_roster_message(
            guild_id=interaction.guild_id,
            channel_id=channel.id,
            message_id=msg.id,
            unit_name=target
        )

        await interaction.followup.send(
            f"✅ Das Live-Roster-Embed für **{target}** wurde in {channel.mention} aufgesetzt!\n"
            f"Jede Änderung via `/einheitsetzen` oder `/einheitentfernen` aktualisiert dieses Embed ab sofort in Echtzeit.",
            ephemeral=True
        )

    @einheiten_group.command(name="liste", description="Gibt die Besetzung einer Einheit oder aller Einheiten aus")
    @app_commands.describe(einheit="Optionale Einheit zur Schnellansicht")
    async def list_units(self, interaction: discord.Interaction, einheit: Optional[str] = None):
        await interaction.response.defer(ephemeral=True)
        target = einheit.strip() if einheit else "ALL"
        embed = await self.build_roster_embed(interaction.guild_id, target)
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Einheiten(bot, db))
