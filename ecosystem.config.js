/**
 * =============================================================================
 * PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
 * DATEI:          ecosystem.config.js
 * BESCHREIBUNG:   PM2 Process Manager Konfigurationsdatei für Proxmox VE (LXC 111).
 *                 - Autostart, Crash-Recovery und 5-Sekunden Neustartverzögerung
 *                 - Memory Watchdog (Automatischer Restart bei > 300MB RAM)
 * 
 * SERVER:         Republic of Aurek Community (Star Wars GAR Roleplay)
 * ENTWICKLER:     Imperator Keksi
 * DISCORD-ID:     660922908427812885
 * GITHUB-REPO:    https://github.com/ImperatorKeksi/roa-community-bot
 * LIZENZ:         Open-Source (MIT)
 * =============================================================================
 */

module.exports = {
  apps: [
    {
      name: "roa-community-bot",
      script: "main.py",
      interpreter: "/opt/bots/python-env/bin/python",
      cwd: "/opt/bots/roa-community-bot",
      autorestart: true,
      restart_delay: 5000,
      max_memory_restart: "300M",
      watch: false,
      env: {
        PYTHONUNBUFFERED: "1"
      }
    }
  ]
};
