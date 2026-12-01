# 🌌 Republic of Aurek Community (ROA) Discord Bot

![Republic of Aurek Banner](assets/bot_banner_safezone.jpg)

[![Entwickler](https://img.shields.io/badge/Programmiert%20von-Imperator%20Keksi-blue?style=for-the-badge)](https://guns.lol/imperatorkeksi)
[![Website](https://img.shields.io/badge/Website-guns.lol%2Fimperatorkeksi-black?style=for-the-badge&logo=link)](https://guns.lol/imperatorkeksi)
[![Discord](https://img.shields.io/badge/Discord-@imperatorkeksi-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discord.com/users/660922908427812885)
[![Server](https://img.shields.io/badge/Server-Republic%20of%20Aurek%20Community-orange?style=for-the-badge)](https://discord.gg/akJ2qWy65)
[![GitHub](https://img.shields.io/badge/Repository-ImperatorKeksi%2Froa--community--bot-green?style=for-the-badge)](https://github.com/ImperatorKeksi/roa-community-bot)
[![Lizenz](https://img.shields.io/badge/Lizenz-MIT-yellow?style=for-the-badge)](LICENSE)

Der offizielle All-in-One Discord-Bot für die **Republic of Aurek Community (Star Wars GAR Roleplay)**.  
Entwickelt von **Imperator Keksi (Nico)** in **Python (discord.py)** mit asynchroner **SQLite-Datenbank (aiosqlite)**, optimiert für den stabilen 24/7-Betrieb auf Proxmox VE (LXC-Container `111 - discord-bots`).

> 👋 **Nico | IT-Systemelektroniker**  
> 💻 **Entwickler & Gamer**  
> 🌍 **Open Source | Wissen wächst, wenn man es teilt. 🍪**  
> 🔗 **Portfolio:** [guns.lol/imperatorkeksi](https://guns.lol/imperatorkeksi)

---

## 🛡️ Datenschutz & Open-Source-Philosophie

### 1. 100% Transparenz & Lokale Datenspeicherung
* **Keine Cloud-Dienste / Kein Tracking:** Alle Daten (Ticket-Einträge, Einstellungen, Roster, Geburtstage) verbleiben ausschließlich in einer lokalen SQLite-Datei (`data/roa_community.db`) auf unserem eigenen Proxmox-Server.
* **Keine Weitergabe:** Es werden keinerlei Benutzerdaten an externe Dritte übermittelt.
* **Vollständige Einsicht:** Durch den offenen Quellcode kann jedes Community-Mitglied genau prüfen, welche Befehle welche Daten verarbeiten.

### 2. Open-Source-Kultur & Respekt
Dieser Bot ist unter der **MIT-Lizenz** freigegeben. Der Code darf gerne studiert werden, um eigene Kenntnisse in Python und discord.py aufzubauen oder Ideen für eigene Community-Projekte zu gewinnen.
> ⚠️ **Wichtiger Grundsatz:**  
> Open Source lebt von Ehrlichkeit und gegenseitigem Respekt. Wenn du Code aus diesem Projekt verwendest, gib bitte die entsprechenden Credits an **Imperator Keksi**. Sich fremde Arbeit anzueignen und als eigene Neuschöpfung auszugeben, widerspricht dem Geist von Open Source.

---

## 🌟 Hauptfunktionen im Detail

### 1. 🎫 Enterprise Ticket- & Bewerbungszentrum
* **Begründungspflicht:** Jede Ticketeröffnung erfolgt strukturiert über Discord Modals (Thema & Begründung).
* **Kategorien:**
  * 🎫 **Allgemeiner Support** (Pingt das Team)
  * 🛡️ **Bewerbung Server-Team** (Pingt Teamleitung & Leitung)
  * 🎖️ **Bewerbung Einheit** (EL / Stellv. mit dynamischen Einheiten-Rollen)
  * 🔨 **Bewerbung Bau-Team**
  * 🎭 **Bewerbung Event-Team**
  * 🎨 **Custom Skin Ticket** (Gezielter Ping nur an Ersteller & `@AlDarkVikex`)
* **Custom Skin Konfigurator:**
  * Schritt-für-Schritt Dropdown für Rüstungsmodelle (Phase 2, ARC, ARF, Pilot).
  * Einfache Ja/Nein-Auswahl für Rüstungs-Attachments.
  * Automatische und persistente Bereitstellung der passenden Bildvorlagen und Einheiten-HEX-Farbtabellen im Chat.
* **Schließungsschutz & Bestätigung:**
  * Möchte der Ticket-Ersteller schließen, postet der Bot eine Bestätigungs-Anfrage. Nur autorisierte Teammitglieder können die Schließung final genehmigen.
  * Teammitglieder können Tickets direkt mit Pflichtbegründung schließen.
* **1 bis 10 Sterne Feedback-System:**
  * Der Ersteller erhält nach Schließung eine interaktive Bewertungskarte per Direktnachricht.
  * Vollständiges, interaktives **HTML-Transkript** (im Discord Dark Theme) wird im Archivkanal gespeichert.
* **Selbstheilender Cleanup:**
  * Gelöschte Kanäle werden sofort aus der Datenbank bereinigt, damit niemand bei *„Bereits 3 offene Tickets“* hängen bleibt.

### 2. 🔊 Dynamisches Temp-Voice System (`join-to-create`)
* Betreten von `🔊・join-to-create` erstellt sofort einen privaten Kanal (`🔊 Talk von [Name]`) und verschiebt den Nutzer.
* **Interaktives Chat-Bedienfeld:**
  * 🔒 **Sperren / Entsperren:** Nur noch geladene Gäste dürfen beitreten.
  * 👁️ **Verstecken / Anzeigen:** Kanal wird für Unbefugte unsichtbar.
  * ✏️ **Umbenennen:** Eigener Talk-Name via Eingabefeld.
  * 👥 **User-Limit:** Begrenzung von 0 bis 99 Spielern.
  * 👑 **Rechteübertragung & Kicken:** Einfaches Verwalten unerwünschter Besucher.
* **Auto-Delete:** Sobald alle Teilnehmer den Kanal verlassen, wird er automatisch gelöscht.

### 3. 📊 Live-Rangordnung & Tryout-Prüfungsmodus (`/rangliste`)
* Rotiert automatisch alle 3 Minuten durch die offiziellen Rangstrukturen aller Einheiten & Fraktionen (Jedi, GAR Klonkrieger, Republic Navy, Senat Commandos).
* **Prüfungsmodus (`/rangliste pause [grund]`):**
  * Blendet die Ränge während Rekrutierungen/Tryouts aus und zeigt eine Star-Wars-konforme Meldung, um Spicken zu verhindern.
  * `/rangliste resume` blendet die Struktur wieder ein und startet die Rotation.
  * `/rangliste pin [fraktion]` fixiert dauerhaft eine bestimmte Fraktion.

### 4. ⚖️ Entbannungsantrag & Google Forms Integration
* Wird ein Spieler vom Server gebannt (per Discord-Rechtsklick oder über `/ban`), sendet der Bot ihm automatisch eine DM mit Bann-Grund, Moderator und zwei Buttons:
  1. `[ 📝 Google Formular öffnen ]` (Link zum Google Formular)
  2. `[ 📨 Ich habe den Antrag eingereicht ]`
* Der Spieler kann Ingame-Name und eine Stellungnahme eingeben.
* Der Bot erstellt automatisch einen strukturierten Thread im internen Forum-Kanal `#entbannungsantrag` und markiert die Teamleitung.

### 5. 🛡️ Detaillierte Server-Audit-Logs (`#server-logs`)
* Protokolliert live alle Ereignisse direkt über den Discord Audit-Log:
  * Gelöschte und bearbeitete Nachrichten (mit Vorher-Nachher-Vergleich).
  * Kanal-Erstellung, -Bearbeitung und -Löschung mit verantwortlichem Moderator.
  * Rollen-Zuweisungen und Änderungen.
  * Kicks, Bans und Unbans mit genauen Zeitstempeln `<t:timestamp:F>`.

### 6. 🎮 Community & Spiele
* **Zahlenspiel (`#zahlenspiel`):** Gemeinsames Hochzählen mit Schummel-Schutz und automatischem Highscore-Tracking.
* **Geburtstagssystem (`/geburtstag`):** Automatisches Gratulieren und temporäre Geburtstagsrolle für 24 Stunden.
* **Einheiten-Roster (`/einheiten`):** Automatische Übersichtstabellen für Einheitsleitungen und Mitglieder.

### 7. 🪤 Sicherheits-Falle (Anti-Bot Honeypot)
* **Kanal `#bot-trapping`:** Schützt den Server vor automatisierten Raid- und Spambots.
* **Auto-Bann:** Jeder unbefugte Bot- oder Spam-Account, der in den Kanal schreibt, wird sofort dauerhaft gebannt und alle Nachrichten der letzten 24h bereinigt.
* **Immunität:** Server-Leitung, Teammitglieder und Entwickler sind durch automatische Berechtigungs-Checks vor versehentlichem Auslösen geschützt.

### 8. 🎵 Automatische Support-Wartemusik
* **Kanal `Warte-raum` (Support):** Spielt vollautomatisch *„The Clones Theme - Star Wars Lofi“* in Endlosschleife ab, sobald ein Nutzer den Support-Warteraum betritt.
* **Ressourcenschonend:** Trennt die Verbindung nach einer kurzen Kulanzzeit automatisch, sobald der Raum leer ist (0% CPU / Bandbreite im Leerlauf).
* **Volle Team-Kontrolle:** `/warteraum status`, `/warteraum volume [1-100]`, `/warteraum test`, `/warteraum start` und `/warteraum stop`. Bürowarteräume bleiben bewusst stumm.

---

## 🛠️ Technologie-Stack

* **Sprache:** Python 3.11+
* **Framework:** `discord.py` (v2.4+)
* **Datenbank:** `aiosqlite` (Asynchrones SQLite mit WAL-Journaling)
* **Hosting:** Proxmox VE 8.x / Ubuntu LXC-Container `111 (discord-bots)`
* **Prozess-Manager:** PM2 (Node.js Process Manager)

---

## 🚀 Installation & Betrieb

```bash
# 1. Repository klonen
git clone https://github.com/ImperatorKeksi/roa-community-bot.git /opt/bots/roa-community-bot
cd /opt/bots/roa-community-bot

# 2. Python Virtual Environment aktivieren & Pakete installieren
source /opt/bots/python-env/bin/activate
pip install -r requirements.txt

# 3. Konfiguration einrichten (.env)
cp .env.example .env
nano .env

# 4. Mit PM2 starten
pm2 start main.py --name "roa-community-bot" --interpreter /opt/bots/python-env/bin/python3
pm2 save
```

---

## 👤 Entwickler & Kontakt

* **Entwickler:** Imperator Keksi (Nico)
* **Discord:** [`@imperatorkeksi`](https://discord.com/users/660922908427812885) (User-ID: `660922908427812885`)
* **Webseite:** [guns.lol/imperatorkeksi](https://guns.lol/imperatorkeksi)
* **Projekt-Lizenz:** MIT License

*Republic of Aurek Community • 2026*
