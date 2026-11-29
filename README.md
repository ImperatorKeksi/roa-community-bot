# 🌌 Republic of Aurek Community (ROA) Discord Bot

[![Entwickler](https://img.shields.io/badge/Programmiert%20von-Imperator%20Keksi-blue?style=for-the-badge)](https://guns.lol/imperatorkeksi)
[![Website](https://img.shields.io/badge/Website-guns.lol%2Fimperatorkeksi-black?style=for-the-badge&logo=link)](https://guns.lol/imperatorkeksi)
[![Discord ID](https://img.shields.io/badge/Discord%20ID-660922908427812885-purple?style=for-the-badge)](https://discord.com)
[![Server](https://img.shields.io/badge/Server-Republic%20of%20Aurek%20Community-orange?style=for-the-badge)](https://discord.gg/akJ2qWy65)
[![GitHub](https://img.shields.io/badge/Repository-ImperatorKeksi%2Froa--community--bot-green?style=for-the-badge)](https://github.com/ImperatorKeksi/roa-community-bot)

Der offizielle All-in-One Discord-Bot für die **Republic of Aurek Community (Star Wars GAR Roleplay)**.  
Entwickelt und programmiert von **Imperator Keksi (Nico)** in **Python (discord.py)** mit asynchroner **SQLite-Datenbank (aiosqlite)**, optimiert für den Betrieb auf Proxmox VE (LXC-Container `111 - discord-bots`).

> 👋 **Nico \| IT-Systemelektroniker**  
> 💻 **Entwickler & Gamer**  
> 🌍 **Open Source \| Wissen wächst, wenn man es teilt. 🍪**  
> 🔗 **Portfolio:** [guns.lol/imperatorkeksi](https://guns.lol/imperatorkeksi)

---

## 🌟 Kernfunktionen

0. **📖 Interaktives Hauptmenü & Open-Source Transparenz**
   - `/help` – Öffnet das interaktive Menü mit Dropdown-Auswahl aller Module, Berechtigungen und Syntax.
   - `/aurek` – Schnellstatus zu System-Latenz und Server-Anbindung.
   - `/github` (oder `/source`) – Öffnet das offizielle GitHub-Repository: [ImperatorKeksi/roa-community-bot](https://github.com/ImperatorKeksi/roa-community-bot).

1. **✨ 3-Minuten Ranglisten-Rotation (STAR WARS GAR)**
   - Wechselt alle 3 Minuten automatisch zwischen:
     - ⚪ **Jedi-Orden**
     - ⚔️ **Militär (GAR / Klonkrieger)**
     - ⚓ **Republic Navy**
     - 🛡️ **Senat Commando**
   - **Tryout (TO)-Modus:**
     - `/rangliste pause [grund]` – Friert das Embed sofort ein
     - `/rangliste resume` – Setzt die 3-Minuten-Rotation fort
     - `/rangliste pin [fraktion]` – Fixiert das Embed dauerhaft auf einer Fraktion (z. B. während Rekrutierungen)

2. **🛡️ Einheiten-System (`/einheitsetzen`)**
   - `/einheitsetzen einheit:[Name] position:[Position] dc_name:[@User] ic_name:[IC]`
   - `/einheitentfernen einheit:[Name] dc_name:[@User]`
   - `/einheiten setup channel:[#channel] einheit:[Name/ALL]` – Erstellt ein Live-Roster-Embed, das sich bei jeder Änderung automatisch aktualisiert!

3. **🎫 Enterprise Ticket- & Bewerbungssystem**
   - Eröffnung **nur mit Begründungs-Pflicht via Modal** (keine leeren Spaß-Tickets mehr).
   - Kategorien: Allgemeiner Support, Bewerbung Server-Team, Bau-Team, Event-Team, Custom Skin Ticket.
   - **Granulare Ping-Rollen:** Mit `/tickets role [kategorie] [rolle]` legst du direkt im Discord fest, welches Team (z. B. Custom Skin Designer, Bau-Leitung etc.) beim Eröffnen gepingt wird und Zugriff erhält.
   - **Interaktive Steuerung im Ticket:**
     - `[ ✋ Übernehmen ]` – Weist den Bearbeiter zu und sperrt Mehrfachbearbeitung.
     - `[ 🔄 Weiterleiten ]` – Überträgt das Ticket per Dropdown an eine andere Abteilung und benachrichtigt diese.
     - `[ ➕ User hinzufügen ]` – Fügt weitere Personen (Zeugen, Betroffene) zum Ticket-Kanal hinzu.
     - `[ 🔒 Schließen ]` – Schließt das Ticket mit **Pflicht-Begründungs-Modal**.
   - **1 bis 10 Sterne Kundenbewertung:**
     - User erhält nach Schließung ein 1-10 Sterne Bewertungsmenü mit Feedback-Begründung.
     - Vollständiges Transkript (.txt) und Bewertungsprotokoll in `#ticket-logs` / `#bewertungen`.

4. **🎂 Geburtstagssystem (Live-Board & Rollenvergabe)**
   - Jeder Spieler kann seinen Ehrentag eintragen: `/geburtstag eintragen [tag] [monat] [jahr:optional]`.
   - `/setup_geburtstag channel [channel] [rolle:optional]` erstellt ein Live-Geburtstags-Embed, das sich automatisch aktualisiert.
   - Am Geburtstag wird dem Spieler im Kanal feierlich gratuliert und er erhält für 24 Stunden automatisch die Server-Geburtstagsrolle.

5. **🔊 Dynamic Voice ("Das Talk / Join-to-Create")**
   - User tritt dem Kanal `➕ Talk erstellen` bei.
   - Bot erstellt automatisch einen temporären Kanal `🔊 Talk von [Name]` und verschiebt den User.
   - Sobald der Kanal wieder leer ist, wird er rückstandslos gelöscht.

5. **🔢 Zahlenspiel ("#zahlenspiel")**
   - Zählt der Reihe nach hoch (1, 2, 3...).
   - Bot reagiert mit ✅ auf jede richtige Zahl.
   - Verhindert Mehrfachzählen durch denselben User.
   - Bei Fehlern: ❌ Reaktion, Auswertung des Highscores und automatischer Neustart bei 1.

6. **👋 Willkommen & Abschied**
   - Vollständig über `/setup welcome` und `/setup leave` im Discord konfigurierbar (kein Bearbeiten von Config-Dateien erforderlich).

7. **💾 Automatische & Manuelle Backups**
   - `/backup create` – Erstellt sofort ein SQLite-Backup und sendet die `.db`-Datei direkt als Anhang im Discord.
   - `/backup list` – Zeigt alle bisherigen Sicherungen.

---

## 🚀 Installation & Betrieb auf Proxmox LXC 111

Der Bot ist für den PM2-Prozessmanager im Container `111 (discord-bots)` vorkonfiguriert:

```bash
# In das Bot-Verzeichnis wechseln
cd /opt/bots/roa-community-bot

# Token in .env eintragen
nano .env

# Mit PM2 starten
pm2 start ecosystem.config.js
pm2 save
```

### Nützliche Befehle:
* Live-Logs ansehen: `pm2 logs roa-community-bot`
* Neustart: `pm2 restart roa-community-bot`
* Status: `pm2 status`
