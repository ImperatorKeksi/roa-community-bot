"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          config.py
BESCHREIBUNG:   Zentrale Konfiguration, Star Wars GAR Rangstrukturen,
                Farben, Emojis, Ticket-Kategorien und Entwickler-Metadaten.

SERVER:         Republic of Aurek Community (Star Wars GAR Roleplay)
ENTWICKLER:     Imperator Keksi
DISCORD-ID:     660922908427812885
GITHUB-REPO:    https://github.com/ImperatorKeksi/roa-community-bot
LIZENZ:         Open-Source (MIT)
=============================================================================
"""

# Standard Farben für Discord Embeds
COLOR_PRIMARY = 0x5865F2     # Discord Blurple
COLOR_SUCCESS = 0x57F287     # Grün
COLOR_WARNING = 0xFEE75C     # Gelb
COLOR_DANGER = 0xED4245      # Rot
COLOR_JEDI = 0x9B59B6        # Violett (Jedi-Orden)
COLOR_MILITAER = 0xE67E22    # Orange / Rot-Orange (Militär)
COLOR_NAVY = 0x3498DB        # Blau (Republic Navy)
COLOR_SENAT = 0x1ABC9C       # Türkis (Senat Commando)

# Entwickler & Branding (Imperator Keksi)
DEV_NAME = "Imperator Keksi"
DEV_REAL_NAME = "Nico"
DEV_ROLE = "IT-Systemelektroniker | Entwickler & Gamer"
DEV_MOTTO = "Wissen wächst, wenn man es teilt. 🍪"
DEV_WEBSITE = "https://guns.lol/imperatorkeksi"
DEV_DISCORD_ID = "660922908427812885"
DEV_MENTION = f"<@{DEV_DISCORD_ID}>"
DEV_GITHUB_USER = "ImperatorKeksi"
DEFAULT_GITHUB_URL = f"https://github.com/{DEV_GITHUB_USER}/roa-community-bot"
DEV_FOOTER = f"Programmiert von @{DEV_NAME}"
FOOTER_TEMPLATE = f"ROA Community • {DEV_FOOTER}"

# Star Wars GAR Rangstrukturen (Exakt nach ROA Server-Tabelle)
RANGLISTEN_DATEN = {
    "jedi": {
        "title": "✨ Jedi Orden – Rangstruktur",
        "color": COLOR_JEDI,
        "description": (
            "⚪ **Großmeister** — `Leitung der GAR`\n"
            "🔴 **Meister** — `EL (Einheitsleitung)`\n"
            "🔴 **Ritter** — `Einheitsleiter`\n"
            "🔵 **Padawan** — `FE (Führungsebene)`\n"
            "🟢 **Jüngling** — `UM (Untermannschaften)`\n\n"
            "🔰 **CT | Cadet** — `Einstiegsrang`"
        )
    },
    "militaer": {
        "title": "⚔️ Militär (GAR) – Rangstruktur",
        "color": COLOR_MILITAER,
        "description": (
            "⚪ **MCMD | Marshal Commander** — `Leitung der GAR`\n"
            "🔴 **CMD | Commander** — `EL (Einheitsleitung)`\n"
            "🔴 **MJR | Major** — `EL`\n"
            "🔴 **CPT | Captain** — `Einheitsleiter`\n"
            "🔴 **1st LT | First Lieutenant** — `EL`\n"
            "🔴 **LT | Lieutenant** — `Untereinheit Leiter / Platoon Leitung`\n\n"
            "🔵 **SMJ | Sergeant Major** — `FE (Führungsebene)`\n"
            "🔵 **FSGT | First Sergeant** — `FE`\n"
            "🔵 **MSGT | Master Sergeant** — `FE`\n"
            "🔵 **SSGT | Staff Sergeant** — `FE`\n"
            "🔵 **SGT | Sergeant** — `FE`\n\n"
            "🟡 **CCPL | Chief Corporal** — `OM (Offiziere/Mittlere Ebene)`\n"
            "🟡 **FCPL | First Corporal** — `OM`\n"
            "🟡 **CPL | Corporal** — `OM`\n"
            "🟡 **LCPL | Lance Corporal** — `OM`\n\n"
            "🟢 **SFC | Specialist First Class** — `UM (Untermannschaften)`\n"
            "🟢 **SPC | Specialist** — `UM`\n"
            "🟢 **PFC | Private First Class** — `UM`\n\n"
            "🔰 **CT | Cadet** — `Einstiegsrang`"
        )
    },
    "navy": {
        "title": "⚓ Republic Navy – Rangstruktur",
        "color": COLOR_NAVY,
        "description": (
            "⚪ **ADM | Admiral** — `Leitung der GAR`\n"
            "🔴 **Vice Admiral** — `EL (Einheitsleitung)`\n"
            "🔴 **Rear Admiral** — `EL`\n"
            "🔴 **Captain** — `Einheitsleiter`\n"
            "🔴 **Lieutenant Commander** — `EL`\n"
            "🔴 **Lieutenant** — `Untereinheit Leiter / Platoon Leitung`\n\n"
            "🔵 **Ensign** — `FE (Führungsebene)`\n"
            "🔵 **First Chief Petty Officer** — `FE`\n"
            "🔵 **Master Chief Petty** — `FE`\n"
            "🔵 **Chief Petty Officer** — `FE`\n"
            "🔵 **Senior Petty Officer** — `FE`\n\n"
            "🟡 **Petty Officer** — `OM (Offiziere/Mittlere Ebene)`\n"
            "🟡 **Chief Deck** — `OM`\n"
            "🟡 **Senior Deck** — `OM`\n"
            "🟡 **Deck Officer** — `OM`\n\n"
            "🟢 **Senior Crewman** — `UM (Untermannschaften)`\n"
            "🟢 **Crewman** — `UM`\n"
            "🟢 **Junior Crewman** — `UM`\n\n"
            "🔰 **CT | Cadet / Crewman Recruit** — `Einstiegsrang`"
        )
    },
    "senat": {
        "title": "🛡️ Senat Commando – Rangstruktur",
        "color": COLOR_SENAT,
        "description": (
            "🔴 **Commander** — `Einheitsleiter`\n"
            "🔴 **First Lieutenant** — `EL / Stellv.`\n"
            "🔴 **Lieutenant** — `Untereinheit Leiter / Platoon Leitung`\n\n"
            "🔵 **Sergeant** — `FE (Führungsebene)`\n\n"
            "🟡 **Corporal** — `OM (Offiziere/Mittlere Ebene)`\n\n"
            "🔰 **Cadet / Rekrut** — `Einstiegsrang`"
        )
    }
}

# Offizielle ROA Rollen-IDs für automatische Ticket-Pings (gemäß Server-Rollenstruktur)
ROLE_ID_LEITUNG = 1571241490980667392             # Republic of Aurek: Leitung
ROLE_ID_TEAM_LEITUNG = 1571243649172373554        # Republic of Aurek: Team Leitung
ROLE_ID_STELLV_TEAM_LEITUNG = 1576555959621386251 # Republic of Aurek: Stellv. Team Leitung
ROLE_ID_TEAM = 1571240740032614692                # Republic of Aurek: Team (Gesamtes Team)
ROLE_ID_SUPPORT = 1571240489959555182             # Republic of Aurek: Support
ROLE_ID_FRAKTIONSVERWALTUNG = 1576583462062653630 # Republic of Aurek: Fraktionverwaltung
ROLE_ID_DISCORD_DEVELOPER = 1576577383157338173   # Republic of Aurek: Discord Developer
USER_ID_ALDARKVIKEX = 544854096692379658         # Zuständig für Custom Skins (@AlDarkVikex)

# Entbannungssystem
CHANNEL_ID_ENTBANNUNGSANTRAG = 1576530835971244163  # Forum-Kanal #entbannungsantrag (Team Bereich)
ENTBANNUNGSANTRAG_URL = "https://forms.gle/FRhnnPz5FkKGMPx89"  # Google Formular für Entbannungsanträge

# Sicherheits-Falle (Anti-Bot Honeypot)
CHANNEL_ID_BOT_TRAPPING = 1575549955513254039  # Kanal #bot-trapping (Automatischer Bann für Spambots)

# Support-Warteraum (Wartemusik)
CHANNEL_ID_SUPPORT_WARTERAUM = 1571240008562511962  # Sprachkanal: Warte-raum (Support)
DEFAULT_WARTERAUM_VOLUME = 0.20                      # 20% Lautstärke (angenehmer Lofi-Hintergrund)
WARTERAUM_SONG_NAME = "The Clones Theme - Star Wars Lofi"

# Spezifische Einheiten-Rollen (Leiter & Stellv.)
UNIT_ROLES = {
    "605th": {"leiter": 1576583801692225627, "stellv": 1576583934077042900, "name": "605th Bataillon"},
    "27st": {"leiter": 1576584127224881162, "stellv": 1576584278232535140, "name": "27st Blackpanther"},
    "medic": {"leiter": 1576584371786359036, "stellv": 1576584501386154098, "name": "27st Medical Corps"},
    "schock": {"leiter": 1576584638242234509, "stellv": 1576584714653925486, "name": "Schocktruppen"},
    "navy": {"leiter": 1576585428805353522, "stellv": 1576585503312977920, "name": "Republic Navy"},
    "avp": {"leiter": 1576587892178813121, "stellv": 1576587968653557911, "name": "AVP"},
    "ec": {"leiter": 1576585613975748778, "stellv": 1576585741239189565, "name": "Engineering Company"},
    "arc": {"leiter": 1576585890036191252, "stellv": 1576585975813898360, "name": "Advanced Recon Commandos (ARC)"},
    "senat": {"leiter": 1576586079648092332, "stellv": 1576586180886134854, "name": "Senat Commandos"},
    "jedi": {"leiter": 1576586273953554512, "stellv": 1576586364915417250, "name": "Jedi Orden"},
    "clone": {"leiter": 1576586696286404659, "stellv": 1576586795364122695, "name": "Clone Regiment"},
}

# Standard Ticket-Kategorien
TICKET_CATEGORIES = {
    "support": {
        "label": "Allgemeiner Support",
        "emoji": "🎫",
        "description": "Hilfe, Fragen und Anliegen rund um den Server",
        "prefix": "support"
    },
    "team": {
        "label": "Bewerbung: Server-Team",
        "emoji": "🛡️",
        "description": "Bewerbe dich als Teammitglied (Teamleitung & Stellv.)",
        "prefix": "team"
    },
    "einheit": {
        "label": "Bewerbung: Einheit (EL / Stellv.)",
        "emoji": "🎖️",
        "description": "Bewerbung für Einheitsleitung oder Stellvertretung",
        "prefix": "einheit"
    },
    "bauteam": {
        "label": "Bewerbung: Bau-Team",
        "emoji": "🔨",
        "description": "Bewerbe dich für das Bau- und Map-Team",
        "prefix": "bau"
    },
    "eventteam": {
        "label": "Bewerbung: Event-Team",
        "emoji": "🎉",
        "description": "Bewerbe dich zur Gestaltung spannender Events",
        "prefix": "event"
    },
    "skin": {
        "label": "Custom Skin Ticket",
        "emoji": "🎨",
        "description": "Einsendung oder Anfrage für Custom Skins",
        "prefix": "skin"
    }
}
