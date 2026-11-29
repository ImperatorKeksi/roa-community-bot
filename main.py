"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          main.py
BESCHREIBUNG:   Zentraler Einstiegspunkt des Discord-Bots.
                - Initialisiert den Bot-Client und CommandTree
                - Verbindet asynchron mit der SQLite-Datenbank (WAL-Modus)
                - Lädt automatisch alle Cogs (Module)
                - Synchronisiert globale Slash-Commands bei Discord
                - Automatischer 30-Sekunden Token-Watchdog

SERVER:         Republic of Aurek Community (Star Wars GAR Roleplay)
ENTWICKLER:     Imperator Keksi
DISCORD-ID:     660922908427812885
GITHUB-REPO:    https://github.com/ImperatorKeksi/roa-community-bot
LIZENZ:         Open-Source (MIT)
=============================================================================
"""

import os
import sys
import asyncio
import logging
from datetime import datetime
import discord
from discord.ext import commands
from dotenv import load_dotenv

# Lokale Module importieren
from database.db import Database
from config import COLOR_PRIMARY

# Logging konfigurieren
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("roa.main")

# Lade Umgebungsvariablen (.env)
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("BOT_PREFIX", "/")


class ROACommunityBot(commands.Bot):
    def __init__(self):
        # Alle benötigten Intents aktivieren
        intents = discord.Intents.default()
        intents.members = True          # Für Willkommen, Verlassen, Einheiten, Roster
        intents.message_content = True  # Für das Zahlenspiel (#zahlenspiel)
        intents.voice_states = True     # Für Join-to-Create Dynamic Voice

        super().__init__(
            command_prefix=PREFIX,
            intents=intents,
            help_command=None
        )

        self.db = Database()

    async def setup_hook(self):
        """Wird vor dem Verbindungsaufbau ausgeführt: DB-Init und Cogs laden"""
        logger.info("Initialisiere Datenbank...")
        await self.db.init()

        cogs_dir = os.path.join(os.path.dirname(__file__), "cogs")
        for filename in os.listdir(cogs_dir):
            if filename.endswith(".py") and not filename.startswith("__"):
                cog_name = f"cogs.{filename[:-3]}"
                try:
                    await self.load_extension(cog_name)
                    logger.info(f"Cog erfolgreich geladen: {cog_name}")
                except Exception as e:
                    logger.error(f"Fehler beim Laden von {cog_name}: {e}", exc_info=True)

        # Persistente BanAppealDMView registrieren
        try:
            from cogs.logs import BanAppealDMView
            self.add_view(BanAppealDMView(self, self.db))
            logger.info("Persistente BanAppealDMView erfolgreich in setup_hook registriert.")
        except Exception as e:
            logger.error(f"Fehler beim Registrieren von BanAppealDMView: {e}")

    async def on_interaction(self, interaction: discord.Interaction):
        cid = interaction.data.get("custom_id") if interaction.data else None
        logger.info(f"INTERACTION EVENT: Type={interaction.type}, User={interaction.user} ({interaction.user.id}), CustomID={cid}, Guild={interaction.guild}")

    async def on_ready(self):
        """Wird aufgerufen, sobald der Bot online ist und synchronisiert Slash Commands"""
        logger.info(f"Eingeloggt als {self.user} (ID: {self.user.id})")
        logger.info(f"Verbunden mit {len(self.guilds)} Server(n).")

        # Slash Commands synchronisieren
        try:
            # Bereinige guild-spezifische Duplikate, damit Befehle nicht doppelt im Menü stehen
            for guild in self.guilds:
                try:
                    self.tree.clear_commands(guild=guild)
                    await self.tree.sync(guild=guild)
                except Exception:
                    pass

            synced = await self.tree.sync()
            logger.info(f"Erfolgreich {len(synced)} Slash-Commands global synchronisiert!")
        except Exception as e:
            logger.error(f"Fehler bei Slash-Command-Synchronisation: {e}")

        # Status / Activity setzen
        activity = discord.Activity(
            type=discord.ActivityType.watching,
            name="Republic of Aurek | /setup"
        )
        await self.change_presence(status=discord.Status.online, activity=activity)
        logger.info("Bot ist vollständig betriebsbereit!")


async def main():
    global TOKEN
    while not TOKEN or TOKEN in ["DEIN_DISCORD_BOT_TOKEN_HIER", "REPLACE_WITH_YOUR_TOKEN"]:
        logger.warning("Kein gültiger DISCORD_TOKEN in der .env Datei hinterlegt!")
        logger.info("Bitte trage deinen Bot-Token in '/opt/bots/roa-community-bot/.env' ein.")
        logger.info("Bot wartet auf Token-Eintrag (erneute Prüfung in 30 Sekunden)...")
        await asyncio.sleep(30)
        load_dotenv(override=True)
        TOKEN = os.getenv("DISCORD_TOKEN")

    logger.info("Gültiger Token erkannt. Starte ROA Community Bot...")
    bot = ROACommunityBot()
    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot wurde manuell beendet.")
