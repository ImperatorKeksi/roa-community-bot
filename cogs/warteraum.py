"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/warteraum.py
BESCHREIBUNG:   Vollautomatisches Wartemusik-System für den Support-Warteraum.
                - Spielt automatisch "The Clones Theme - Star Wars Lofi" ab,
                  sobald ein Nutzer den Support-Warteraum betritt
                - Endlosschleife (Loop), solange sich mindestens ein Nutzer im
                  Kanal befindet
                - Bürowarteräume werden bewusst ignoriert (nur Support-Warteraum)
                - Trennt die Verbindung automatisch nach einer kurzen Kulanzzeit,
                  sobald der Warteraum wieder leer ist (0% CPU / Bandbreite im Leerlauf)
                - Befehle: /warteraum status, /warteraum volume, /warteraum test,
                  /warteraum start, /warteraum stop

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
import asyncio
from typing import Optional
from datetime import datetime

from config import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_WARNING, COLOR_DANGER, DEV_FOOTER,
    CHANNEL_ID_SUPPORT_WARTERAUM, DEFAULT_WARTERAUM_VOLUME, WARTERAUM_SONG_NAME
)
from database.db import Database

logger = logging.getLogger("roa.warteraum")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_FILE_PATH = os.path.join(BASE_DIR, "assets", "audio", "warteraum.mp3")


class Warteraum(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db
        self.volume: float = DEFAULT_WARTERAUM_VOLUME
        self.current_source: Optional[discord.PCMVolumeTransformer] = None
        self.disconnect_task: Optional[asyncio.Task] = None
        self._is_manual_test: bool = False
        self._lock = asyncio.Lock()

    async def cog_load(self):
        """Wird beim Laden des Cogs ausgeführt: Prüft, ob bereits Nutzer im Warteraum sind."""
        self.bot.loop.create_task(self._initial_check())

    async def _initial_check(self):
        """Wartet auf den Bot-Ready-Status und startet bei Bedarf die Musik."""
        await self.bot.wait_until_ready()
        await asyncio.sleep(3)  # Kurz warten, bis alle Server synchronisiert sind
        for guild in self.bot.guilds:
            channel_id = await self._get_target_channel_id(guild.id)
            channel = guild.get_channel(channel_id)
            if isinstance(channel, discord.VoiceChannel):
                humans = [m for m in channel.members if not m.bot]
                if humans:
                    logger.info(f"Initialer Start: {len(humans)} Nutzer in #{channel.name} gefunden. Starte Wartemusik...")
                    await self._ensure_playing(channel)

    async def _get_target_channel_id(self, guild_id: int) -> int:
        """Ermittelt die konfigurierte Kanal-ID des Support-Warteraums."""
        cfg = await self.db.get_settings(guild_id)
        return cfg.get("warteraum_channel_id") or CHANNEL_ID_SUPPORT_WARTERAUM

    async def _get_saved_volume(self, guild_id: int) -> float:
        """Ermittelt die gespeicherte Lautstärke aus der Datenbank."""
        cfg = await self.db.get_settings(guild_id)
        val = cfg.get("warteraum_volume")
        if val is not None:
            return float(val)
        return DEFAULT_WARTERAUM_VOLUME

    # =========================================================================
    # EVENT LISTENER: Sprachkanal-Events (Beitritt / Verlassen)
    # =========================================================================

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        """Überwacht Sprachstatus-Änderungen und steuert die Wartemusik."""
        # Eigene Aktionen des Bots oder anderer Bots ignorieren
        if member.bot:
            return

        target_id = await self._get_target_channel_id(member.guild.id)

        # 1. Nutzer BETRITT den Support-Warteraum (oder wechselt hinein)
        if after.channel and after.channel.id == target_id:
            # Falls ein geplanter Disconnect aktiv war, sofort abbrechen
            if self.disconnect_task and not self.disconnect_task.done():
                self.disconnect_task.cancel()
                self.disconnect_task = None

            logger.info(f"User {member.display_name} hat den Support-Warteraum betreten. Prüfe Musik...")
            await self._ensure_playing(after.channel)

        # 2. Nutzer VERLÄSST den Support-Warteraum (oder wechselt hinaus)
        elif before.channel and before.channel.id == target_id:
            humans = [m for m in before.channel.members if not m.bot]
            logger.info(f"User {member.display_name} hat den Support-Warteraum verlassen. Verbleibend: {len(humans)}")

            if len(humans) == 0 and not self._is_manual_test:
                # Keine Nutzer mehr im Support-Warteraum: 15 Sekunden Kulanzzeit
                if self.disconnect_task and not self.disconnect_task.done():
                    self.disconnect_task.cancel()
                self.disconnect_task = asyncio.create_task(self._delayed_disconnect(before.channel, delay=15))

    # =========================================================================
    # AUDIO-WIEDERGABE & VERBINDUNGSMANAGEMENT
    # =========================================================================

    async def _ensure_playing(self, channel: discord.VoiceChannel):
        """Stellt sicher, dass der Bot im Kanal ist und die Musik läuft."""
        async with self._lock:
            guild = channel.guild
            vc: Optional[discord.VoiceClient] = guild.voice_client

            # 1. Verbinden oder Verschieben falls nötig
            if not vc or not vc.is_connected():
                try:
                    vc = await channel.connect(self_deaf=True)
                    logger.info(f"Bot erfolgreich mit {channel.name} verbunden.")
                except Exception as e:
                    logger.error(f"Fehler beim Verbinden mit Sprachkanal {channel.name}: {e}")
                    return
            elif vc.channel.id != channel.id:
                try:
                    await vc.move_to(channel)
                    logger.info(f"Bot in Kanal {channel.name} verschoben.")
                except Exception as e:
                    logger.error(f"Fehler beim Verschieben des Bots nach {channel.name}: {e}")
                    return

            # 2. Lautstärke laden
            self.volume = await self._get_saved_volume(guild.id)

            # 3. Falls pausiert: Fortsetzen
            if vc.is_paused():
                vc.resume()
                logger.info(f"Wartemusik in {channel.name} fortgesetzt.")
                return

            # 4. Falls noch nicht abgespielt wird: Schleife starten
            if not vc.is_playing():
                await self._start_audio_stream(channel, vc)

    async def _start_audio_stream(self, channel: discord.VoiceChannel, vc: discord.VoiceClient):
        """Startet den FFmpeg-Audiostream in einer Endlosschleife."""
        if not os.path.exists(AUDIO_FILE_PATH):
            logger.error(f"Audiodatei für Warteraum nicht gefunden: {AUDIO_FILE_PATH}")
            return

        def after_callback(error):
            if error:
                logger.error(f"Audiowiedergabe-Fehler: {error}")

            # Schleife fortsetzen, wenn noch Nutzer im Kanal sind und Bot verbunden ist
            if not self.bot.is_closed() and vc and vc.is_connected():
                humans = [m for m in channel.members if not m.bot]
                if humans or self._is_manual_test:
                    asyncio.run_coroutine_threadsafe(self._start_audio_stream(channel, vc), self.bot.loop)
                else:
                    asyncio.run_coroutine_threadsafe(self._delayed_disconnect(channel, delay=10), self.bot.loop)

        try:
            # FFmpeg Audio-Quelle erstellen (optimiert für Hintergrundmusik)
            source = discord.FFmpegPCMAudio(
                AUDIO_FILE_PATH,
                options="-vn"
            )
            # Lautstärken-Regler anwenden
            volume_source = discord.PCMVolumeTransformer(source, volume=self.volume)
            self.current_source = volume_source

            vc.play(volume_source, after=after_callback)
            logger.info(f"Wartemusik ('{WARTERAUM_SONG_NAME}') läuft in {channel.name} mit {int(self.volume * 100)}% Lautstärke.")
        except Exception as e:
            logger.error(f"Fehler beim Starten von FFmpeg in {channel.name}: {e}")

    async def _delayed_disconnect(self, channel: discord.VoiceChannel, delay: int = 15):
        """Trennt den Bot nach der Kulanzzeit, wenn der Kanal leer geblieben ist."""
        try:
            await asyncio.sleep(delay)
            humans = [m for m in channel.members if not m.bot]
            if len(humans) == 0 and not self._is_manual_test:
                vc = channel.guild.voice_client
                if vc and vc.is_connected():
                    if vc.is_playing() or vc.is_paused():
                        vc.stop()
                    await vc.disconnect()
                    self.current_source = None
                    logger.info(f"Support-Warteraum {channel.name} war {delay}s leer. Bot hat Kanal verlassen (Standby).")
        except asyncio.CancelledError:
            pass

    # =========================================================================
    # SLASH COMMANDS: /warteraum Gruppe
    # =========================================================================

    warteraum_group = app_commands.Group(name="warteraum", description="Steuerung der automatischen Support-Wartemusik")

    @warteraum_group.command(name="status", description="Zeigt den aktuellen Status der Wartemusik im Support-Warteraum")
    async def cmd_status(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        if not guild:
            await interaction.followup.send("❌ Nur auf dem Server verfügbar.", ephemeral=True)
            return

        target_id = await self._get_target_channel_id(guild.id)
        channel = guild.get_channel(target_id)
        vc: Optional[discord.VoiceClient] = guild.voice_client

        embed = discord.Embed(
            title="🎵 ROA Support-Wartemusik – Status",
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )

        chan_text = channel.mention if channel else f"ID: `{target_id}` (Nicht gefunden)"
        embed.add_field(name="📍 Ziel-Warteraum", value=chan_text, inline=True)

        # Verbindungs- und Play-Status
        if vc and vc.is_connected() and vc.channel.id == target_id:
            if vc.is_playing():
                status_text = "🟢 **Aktiv (Musik läuft)**"
            elif vc.is_paused():
                status_text = "🟡 **Pausiert**"
            else:
                status_text = "⚪ **Verbunden (Leerlauf)**"
        else:
            status_text = "💤 **Standby (Wartet auf Nutzer)**"

        embed.add_field(name="📻 Status", value=status_text, inline=True)
        embed.add_field(name="🔊 Lautstärke", value=f"**{int(self.volume * 100)}%**", inline=True)
        embed.add_field(name="🎶 Aktueller Track", value=f"`{WARTERAUM_SONG_NAME}`", inline=False)

        # Wartende Nutzer im Kanal
        if isinstance(channel, discord.VoiceChannel):
            humans = [m for m in channel.members if not m.bot]
            if humans:
                user_list = ", ".join(m.mention for m in humans[:10])
                embed.add_field(name=f"👥 Wartende Nutzer ({len(humans)})", value=user_list, inline=False)
            else:
                embed.add_field(name="👥 Wartende Nutzer", value="*Derzeit wartet niemand*", inline=False)

        embed.set_footer(text=f"Support-System • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @warteraum_group.command(name="volume", description="Passt die Lautstärke der Wartemusik an (1 - 100%)")
    @app_commands.describe(prozent="Lautstärke in Prozent (z. B. 20 für dezente Hintergrundmusik)")
    @app_commands.default_permissions(manage_channels=True)
    async def cmd_volume(self, interaction: discord.Interaction, prozent: app_commands.Range[int, 1, 100]):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        if not guild:
            await interaction.followup.send("❌ Nur auf dem Server verfügbar.", ephemeral=True)
            return

        new_vol = prozent / 100.0
        self.volume = new_vol

        # In DB speichern für Neustarts
        await self.db.update_settings(guild.id, warteraum_volume=new_vol)

        # Falls gerade ein Stream läuft, Lautstärke sofort live anpassen
        if self.current_source:
            self.current_source.volume = new_vol

        await interaction.followup.send(
            f"✅ Die Lautstärke der Support-Wartemusik wurde auf **{prozent}%** gesetzt und gespeichert.",
            ephemeral=True
        )

    @warteraum_group.command(name="test", description="Startet die Wartemusik testweise für 60 Sekunden (auch ohne wartende Nutzer)")
    @app_commands.default_permissions(manage_channels=True)
    async def cmd_test(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        if not guild:
            await interaction.followup.send("❌ Nur auf dem Server verfügbar.", ephemeral=True)
            return

        target_id = await self._get_target_channel_id(guild.id)
        channel = guild.get_channel(target_id)
        if not isinstance(channel, discord.VoiceChannel):
            await interaction.followup.send(f"❌ Kanal mit ID `{target_id}` ist kein Sprachkanal.", ephemeral=True)
            return

        self._is_manual_test = True
        await self._ensure_playing(channel)

        await interaction.followup.send(
            f"🎧 **Testlauf gestartet!** Der Bot spielt nun `{WARTERAUM_SONG_NAME}` in {channel.mention} ab.\n"
            f"Lautstärke: **{int(self.volume * 100)}%** (Stoppen mit `/warteraum stop`).",
            ephemeral=True
        )

    @warteraum_group.command(name="start", description="Startet die Wartemusik manuell im Support-Warteraum")
    @app_commands.default_permissions(manage_channels=True)
    async def cmd_start(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        if not guild:
            await interaction.followup.send("❌ Nur auf dem Server verfügbar.", ephemeral=True)
            return

        target_id = await self._get_target_channel_id(guild.id)
        channel = guild.get_channel(target_id)
        if not isinstance(channel, discord.VoiceChannel):
            await interaction.followup.send("❌ Kein gültiger Support-Warteraum gefunden.", ephemeral=True)
            return

        self._is_manual_test = True
        await self._ensure_playing(channel)
        await interaction.followup.send(f"✅ Wartemusik in {channel.mention} manuell gestartet!", ephemeral=True)

    @warteraum_group.command(name="stop", description="Stoppt die Wartemusik und trennt den Bot vom Sprachkanal")
    @app_commands.default_permissions(manage_channels=True)
    async def cmd_stop(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        if not guild:
            await interaction.followup.send("❌ Nur auf dem Server verfügbar.", ephemeral=True)
            return

        self._is_manual_test = False
        vc: Optional[discord.VoiceClient] = guild.voice_client

        if vc and vc.is_connected():
            if vc.is_playing() or vc.is_paused():
                vc.stop()
            await vc.disconnect()
            self.current_source = None
            await interaction.followup.send("⏹️ Wartemusik gestoppt und Bot vom Sprachkanal getrennt.", ephemeral=True)
        else:
            await interaction.followup.send("ℹ️ Der Bot ist derzeit mit keinem Sprachkanal verbunden.", ephemeral=True)


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Warteraum(bot, db))
