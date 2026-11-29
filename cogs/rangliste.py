"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/rangliste.py
BESCHREIBUNG:   Rotierendes Ranglisten-System der Republic of Aurek Community.
                - Wechselt alle 3 Minuten automatisch durch 4 GAR-Fraktionen:
                  Jedi-Orden ➔ Militär (GAR) ➔ Republic Navy ➔ Senat Commando
                - Enthält TO-Pause- und Pin-Funktion für Rekrutierungs-Events:
                  /rangliste setup, /rangliste pause, /rangliste resume, /rangliste pin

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
from datetime import datetime
from typing import Optional, Literal

from config import (
    RANGLISTEN_DATEN, COLOR_PRIMARY, COLOR_WARNING, COLOR_SUCCESS, 
    DEV_FOOTER, DEV_NAME, DEV_DISCORD_ID, DEV_MENTION
)
from database.db import Database

logger = logging.getLogger("roa.rangliste")

FACTIONS = ["jedi", "militaer", "navy", "senat"]


class Rangliste(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db
        self.rotate_loop.start()

    def cog_unload(self):
        self.rotate_loop.cancel()

    def build_embed(self, faction_key: str, is_paused: bool = False, pause_reason: Optional[str] = None) -> discord.Embed:
        """Erstellt das offizielle Ranglisten-Embed für die angegebene Fraktion oder den Blind-Prüfungsmodus"""
        data = RANGLISTEN_DATEN.get(faction_key, RANGLISTEN_DATEN["jedi"])

        if is_paused:
            reason_str = pause_reason or "Laufendes Tryout / Rekrutierung"
            embed = discord.Embed(
                title="🔒 MILITÄR & GAR – PRÜFUNGS- & TRYOUT-MODUS",
                description=(
                    "### 🧠 RANGSTRUKTUR VORÜBERGEHEND AUSGEBLENDET\n\n"
                    "> *„Spicken ist zwecklos, Soldat! Strengt euren Kopf an und beweist euer Wissen aus dem Gedächtnis!“*\n\n"
                    "📌 **Status:** Laufende Prüfung / Rekrutierung (TO)\n"
                    f"📋 **Grund:** `{reason_str}`\n"
                    "⏱️ **Dauer:** Bis zum Abschluss durch die Ausbildungsleitung\n\n"
                    "*(Sobald das Tryout beendet ist, wird die offizielle Rangstruktur mit `/rangliste resume` wieder eingeblendet.)*"
                ),
                color=COLOR_WARNING,
                timestamp=datetime.now()
            )
            embed.set_footer(text=f"ROA Ausbildungszentrum • TO-Modus aktiv • {DEV_FOOTER}")
        else:
            embed = discord.Embed(
                title=data["title"],
                description=data["description"],
                color=data["color"],
                timestamp=datetime.now()
            )
            embed.set_footer(text=f"ROA Rangordnung • Wechselt alle 3 Min. • {DEV_FOOTER}")

        # Befehle zur Rangliste
        embed.add_field(
            name="⚙️ Befehle & Steuerung",
            value=(
                "• `/rangliste pause [grund]` — Blendet die Liste für Tryouts/Events aus (Prüfungsmodus)\n"
                "• `/rangliste resume` — Blendet die Rangstruktur wieder ein & rotiert\n"
                "• `/rangliste pin [fraktion]` — Fixiert ein bestimmtes Einheiten-Embed dauerhaft"
            ),
            inline=False
        )

        # Entwickler-Attribution mit interaktivem Mention-Tag
        embed.add_field(
            name="🛠️ Entwicklung",
            value=f"Programmiert von {DEV_MENTION}",
            inline=False
        )

        return embed

    @tasks.loop(minutes=3)
    async def rotate_loop(self):
        """Hintergrund-Task: Wechselt alle 3 Minuten das Embed durch"""
        try:
            await self.bot.wait_until_ready()
        except RuntimeError:
            return
        
        active_entries = await self.db.get_all_active_ranglisten()
        for entry in active_entries:
            guild_id = entry["guild_id"]
            channel_id = entry["channel_id"]
            message_id = entry["message_id"]
            is_paused = bool(entry.get("is_paused", 0))
            current_index = entry.get("current_index", 0)
            pinned_faction = entry.get("pinned_faction")
            pause_reason = entry.get("pause_reason")

            # Falls pausiert oder fixiert, nicht weiter rotieren
            if is_paused or pinned_faction:
                continue

            # Nächste Fraktion berechnen
            next_index = (current_index + 1) % len(FACTIONS)
            faction_key = FACTIONS[next_index]

            channel = self.bot.get_channel(channel_id)
            if not channel:
                try:
                    channel = await self.bot.fetch_channel(channel_id)
                except Exception:
                    continue

            try:
                message = channel.get_partial_message(message_id)
                embed = self.build_embed(faction_key, is_paused=False)
                await message.edit(embed=embed)
                await self.db.update_rangliste(guild_id, current_index=next_index)
            except discord.NotFound:
                logger.warning(f"Ranglisten-Nachricht {message_id} in Guild {guild_id} nicht gefunden.")
            except Exception as e:
                logger.error(f"Fehler beim Aktualisieren der Rangliste in Guild {guild_id}: {e}")

    @rotate_loop.before_loop
    async def before_rotate(self):
        try:
            await self.bot.wait_until_ready()
        except RuntimeError:
            pass

    # ==========================
    # SLASH COMMANDS (/rangliste)
    # ==========================
    rangliste_group = app_commands.Group(name="rangliste", description="Verwaltung der rotierenden Rangliste")

    @rangliste_group.command(name="setup", description="Richtet die rotierende Rangliste in einem Kanal ein")
    @app_commands.describe(channel="Der Textkanal, in dem die Rangliste angezeigt werden soll")
    @app_commands.default_permissions(administrator=True)
    async def setup(self, interaction: discord.Interaction, channel: discord.TextChannel):
        await interaction.response.defer(ephemeral=True)

        embed = self.build_embed("jedi", is_paused=False)
        message = await channel.send(embed=embed)

        await self.db.set_rangliste_settings(
            guild_id=interaction.guild_id,
            channel_id=channel.id,
            message_id=message.id
        )

        await interaction.followup.send(
            f"✅ Die rotierende Rangliste wurde erfolgreich in {channel.mention} aufgesetzt!\n"
            f"Sie wechselt ab jetzt automatisch alle 3 Minuten durch alle 4 Fraktionen.",
            ephemeral=True
        )

    @rangliste_group.command(name="pause", description="Pausiert die 3-Minuten-Rotation (z. B. für Tryouts / Rekrutierungen)")
    @app_commands.describe(grund="Optionaler Grund für die Pause (z. B. 'Laufendes Klonkrieger TO')")
    @app_commands.default_permissions(manage_guild=True)
    async def pause(self, interaction: discord.Interaction, grund: Optional[str] = "Tryout / Event"):
        await interaction.response.defer(ephemeral=True)
        
        cfg = await self.db.get_rangliste_settings(interaction.guild_id)
        if not cfg or not cfg.get("channel_id") or not cfg.get("message_id"):
            await interaction.followup.send("❌ Es ist noch keine Rangliste eingerichtet. Nutze erst `/rangliste setup`.", ephemeral=True)
            return

        current_index = cfg.get("current_index", 0)
        current_faction = FACTIONS[current_index]

        await self.db.update_rangliste(
            interaction.guild_id,
            is_paused=1,
            pause_reason=grund
        )

        # Nachricht sofort aktualisieren
        try:
            channel = self.bot.get_channel(cfg["channel_id"]) or await self.bot.fetch_channel(cfg["channel_id"])
            msg = await channel.fetch_message(cfg["message_id"])
            embed = self.build_embed(current_faction, is_paused=True, pause_reason=grund)
            await msg.edit(embed=embed)
        except Exception as e:
            logger.error(f"Konnte Ranglisten-Nachricht bei Pause nicht editieren: {e}")

        await interaction.followup.send(
            f"⏸️ **Rotation pausiert!**\n"
            f"Grund: `{grund}`\n"
            f"Die Rangliste bleibt eingefroren, bis `/rangliste resume` ausgeführt wird.",
            ephemeral=True
        )

    @rangliste_group.command(name="resume", description="Setzt die automatische 3-Minuten-Rotation fort")
    @app_commands.default_permissions(manage_guild=True)
    async def resume(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        cfg = await self.db.get_rangliste_settings(interaction.guild_id)
        if not cfg or not cfg.get("channel_id"):
            await interaction.followup.send("❌ Es ist noch keine Rangliste eingerichtet.", ephemeral=True)
            return

        await self.db.update_rangliste(
            interaction.guild_id,
            is_paused=0,
            pause_reason=None,
            pinned_faction=None
        )

        current_index = cfg.get("current_index", 0)
        current_faction = FACTIONS[current_index]

        try:
            channel = self.bot.get_channel(cfg["channel_id"]) or await self.bot.fetch_channel(cfg["channel_id"])
            msg = await channel.fetch_message(cfg["message_id"])
            embed = self.build_embed(current_faction, is_paused=False)
            await msg.edit(embed=embed)
        except Exception as e:
            logger.error(f"Konnte Ranglisten-Nachricht bei Resume nicht editieren: {e}")

        await interaction.followup.send(
            "▶️ **Rotation fortgesetzt!** Die Rangliste wechselt wieder alle 3 Minuten automatisch.",
            ephemeral=True
        )

    @rangliste_group.command(name="pin", description="Friert die Rangliste auf einer bestimmten Fraktion ein")
    @app_commands.describe(
        fraktion="Die Fraktion, die dauerhaft angezeigt werden soll",
        grund="Optionaler Grund (z. B. 'Rekrutierung läuft')"
    )
    @app_commands.default_permissions(manage_guild=True)
    async def pin(self, interaction: discord.Interaction, 
                  fraktion: Literal["jedi", "militaer", "navy", "senat"], 
                  grund: Optional[str] = "Feste Fraktionsanzeige"):
        await interaction.response.defer(ephemeral=True)

        cfg = await self.db.get_rangliste_settings(interaction.guild_id)
        if not cfg or not cfg.get("channel_id"):
            await interaction.followup.send("❌ Es ist noch keine Rangliste eingerichtet.", ephemeral=True)
            return

        idx = FACTIONS.index(fraktion)
        await self.db.update_rangliste(
            interaction.guild_id,
            is_paused=1,
            pause_reason=grund,
            pinned_faction=fraktion,
            current_index=idx
        )

        try:
            channel = self.bot.get_channel(cfg["channel_id"]) or await self.bot.fetch_channel(cfg["channel_id"])
            msg = await channel.fetch_message(cfg["message_id"])
            embed = self.build_embed(fraktion, is_paused=True, pause_reason=grund)
            await msg.edit(embed=embed)
        except Exception as e:
            logger.error(f"Konnte Ranglisten-Nachricht bei Pin nicht editieren: {e}")

        faction_title = RANGLISTEN_DATEN[fraktion]["title"]
        await interaction.followup.send(
            f"📌 **Rangliste fixiert auf:** {faction_title}\n"
            f"Grund: `{grund}`\n"
            f"Zum Weiterschalten wieder `/rangliste resume` nutzen.",
            ephemeral=True
        )

    @rangliste_group.command(name="status", description="Zeigt den aktuellen Status der Ranglisten-Rotation")
    async def status(self, interaction: discord.Interaction):
        cfg = await self.db.get_rangliste_settings(interaction.guild_id)
        if not cfg or not cfg.get("channel_id"):
            await interaction.response.send_message("ℹ️ Es ist noch keine Rangliste eingerichtet.", ephemeral=True)
            return

        is_paused = bool(cfg.get("is_paused", 0))
        current_index = cfg.get("current_index", 0)
        current_faction = FACTIONS[current_index]
        pinned = cfg.get("pinned_faction")
        reason = cfg.get("pause_reason")

        embed = discord.Embed(
            title="📊 Status der Ranglisten-Rotation",
            color=COLOR_PRIMARY
        )
        embed.add_field(name="Kanal", value=f"<#{cfg['channel_id']}>", inline=True)
        embed.add_field(name="Aktuelle Fraktion", value=RANGLISTEN_DATEN[current_faction]["title"], inline=True)
        embed.add_field(name="Status", value="⏸️ Pausiert / Fixiert" if is_paused else "▶️ Aktiv (alle 3 Min.)", inline=True)
        if is_paused:
            embed.add_field(name="Pause-Grund", value=f"`{reason or 'Keiner angegeben'}`", inline=False)
            if pinned:
                embed.add_field(name="Gepinnt auf", value=f"`{pinned}`", inline=True)

        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Rangliste(bot, db))
