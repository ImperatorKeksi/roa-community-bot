"""
=============================================================================
PROJEKT:        Republic of Aurek Community (ROA) Discord Bot
DATEI:          cogs/voice.py
BESCHREIBUNG:   Dynamic Voice / Join-to-Create Sprachkanäle ("Das Talk").
                - Erstellt automatisch einen temporären Talk beim Beitritt
                - Verschiebt den User direkt in seinen eigenen Kanal
                - Sendet ein interaktives Voice-Control-Panel in den Kanal-Chat
                - Volle Kontrolle für den Kanal-Besitzer:
                  * Sperren / Entsperren (Lock / Unlock)
                  * Verstecken / Anzeigen (Hide / Show)
                  * Kanalname ändern via Modal
                  * Teilnehmer-Limit setzen (0-99)
                  * User einladen / freischalten
                  * User kicken / trennen
                - 100% Reboot-persistente Views
                - Automatisches Löschen, sobald der Kanal leer ist
                - Bereinigung verwaister Geisterkanäle beim Bot-Start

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
import asyncio
from typing import Optional
from datetime import datetime

from config import COLOR_SUCCESS, COLOR_PRIMARY, COLOR_WARNING, COLOR_DANGER, DEV_FOOTER, DEV_MENTION
from database.db import Database

logger = logging.getLogger("roa.voice")


# ==========================================
# 1. MODALS FÜR SPRACHKANAL-EINSTELLUNGEN
# ==========================================

class VoiceRenameModal(ui.Modal, title="Sprachkanal umbenennen"):
    new_name = ui.TextInput(
        label="Neuer Kanalname",
        placeholder="z. B. 🔊 Einsatzbesprechung, 🔊 Chillen...",
        max_length=50,
        required=True
    )

    def __init__(self, channel: discord.VoiceChannel):
        super().__init__()
        self.channel = channel
        self.new_name.default = channel.name

    async def on_submit(self, interaction: discord.Interaction):
        clean_name = self.new_name.value.strip()
        if not clean_name.startswith("🔊"):
            clean_name = f"🔊 {clean_name}"
        try:
            await self.channel.edit(name=clean_name)
            await interaction.response.send_message(f"✅ Der Kanalname wurde in `{clean_name}` geändert.", ephemeral=True)
        except discord.RateLimited as e:
            await interaction.response.send_message(f"⚠️ Discord Rate-Limit: Bitte warte {e.retry_after:.1f} Sekunden, bevor du den Namen erneut änderst.", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ Fehler beim Umbenennen: {e}", ephemeral=True)


class VoiceLimitModal(ui.Modal, title="Teilnehmer-Limit anpassen"):
    limit_input = ui.TextInput(
        label="Max. Teilnehmer (0 = Unbegrenzt, 1-99)",
        placeholder="z. B. 4",
        max_length=2,
        required=True
    )

    def __init__(self, channel: discord.VoiceChannel):
        super().__init__()
        self.channel = channel
        self.limit_input.default = str(channel.user_limit)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            val = int(self.limit_input.value.strip())
            if val < 0 or val > 99:
                raise ValueError()
            await self.channel.edit(user_limit=val)
            limit_str = f"**{val} Personen**" if val > 0 else "**Unbegrenzt**"
            await interaction.response.send_message(f"✅ Das Teilnehmer-Limit wurde auf {limit_str} gesetzt.", ephemeral=True)
        except ValueError:
            await interaction.response.send_message("❌ Bitte gib eine gültige Zahl zwischen 0 und 99 ein.", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ Fehler beim Setzen des Limits: {e}", ephemeral=True)


class VoiceInviteModal(ui.Modal, title="User in den Talk einladen"):
    user_input = ui.TextInput(
        label="Discord User-ID oder @Mention",
        placeholder="z. B. 660922908427812885 oder @User",
        max_length=100,
        required=True
    )

    def __init__(self, channel: discord.VoiceChannel):
        super().__init__()
        self.channel = channel

    async def on_submit(self, interaction: discord.Interaction):
        query = self.user_input.value.strip().replace("<@", "").replace(">", "").replace("!", "")
        guild = interaction.guild

        target_member = None
        if query.isdigit():
            target_member = guild.get_member(int(query))
        if not target_member:
            target_member = discord.utils.find(lambda m: m.name.lower() == query.lower() or m.display_name.lower() == query.lower(), guild.members)

        if not target_member:
            await interaction.response.send_message("❌ Mitglied nicht gefunden. Bitte überprüfe die ID oder Erwähnung.", ephemeral=True)
            return

        try:
            await self.channel.set_permissions(target_member, connect=True, view_channel=True)
            await interaction.response.send_message(f"✅ {target_member.mention} wurde für diesen Kanal freigeschaltet!", ephemeral=True)
            await self.channel.send(f"👋 {target_member.mention} wurde von {interaction.user.mention} in diesen Talk eingeladen!")
        except Exception as e:
            await interaction.response.send_message(f"❌ Fehler beim Einladen: {e}", ephemeral=True)


class VoiceKickModal(ui.Modal, title="User aus dem Talk werfen"):
    user_input = ui.TextInput(
        label="Discord User-ID oder Name",
        placeholder="Wen möchtest du kicken?",
        max_length=100,
        required=True
    )

    def __init__(self, channel: discord.VoiceChannel):
        super().__init__()
        self.channel = channel

    async def on_submit(self, interaction: discord.Interaction):
        query = self.user_input.value.strip().replace("<@", "").replace(">", "").replace("!", "")
        guild = interaction.guild

        target_member = None
        if query.isdigit():
            target_member = guild.get_member(int(query))
        if not target_member:
            target_member = discord.utils.find(lambda m: m.name.lower() == query.lower() or m.display_name.lower() == query.lower(), self.channel.members)

        if not target_member or target_member not in self.channel.members:
            await interaction.response.send_message("❌ Dieser Nutzer befindet sich aktuell nicht in deinem Sprachkanal.", ephemeral=True)
            return

        if target_member.id == interaction.user.id:
            await interaction.response.send_message("❌ Du kannst dich nicht selbst kicken.", ephemeral=True)
            return

        try:
            await target_member.move_to(None, reason=f"Aus Talk gekickt von {interaction.user}")
            # Verhindern, dass die Person sofort wieder beitritt
            await self.channel.set_permissions(target_member, connect=False)
            await interaction.response.send_message(f"👢 {target_member.mention} wurde aus dem Talk geworfen und der Wiederbeitritt gesperrt.", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ Fehler beim Kicken: {e}", ephemeral=True)


# ==========================================
# 2. VIEW: VOICE CONTROL PANEL (BUTTONS)
# ==========================================

class VoiceControlView(ui.View):
    def __init__(self, bot: commands.Bot, db: Database):
        super().__init__(timeout=None)
        self.bot = bot
        self.db = db

    async def _check_owner_or_admin(self, interaction: discord.Interaction) -> bool:
        """Prüft, ob der interagierende User Besitzer des Sprachkanals oder Admin ist"""
        rec = await self.db.get_temp_voice(interaction.channel_id)
        if not rec:
            await interaction.response.send_message("❌ Dieser Kanal ist kein registrierter temporärer Sprachkanal.", ephemeral=True)
            return False

        is_owner = (interaction.user.id == rec["owner_id"]) or interaction.user.guild_permissions.administrator
        if not is_owner:
            owner_mention = f"<@{rec['owner_id']}>"
            await interaction.response.send_message(
                f"❌ Nur der Kanal-Besitzer ({owner_mention}) oder Administratoren können diese Einstellungen anpassen!",
                ephemeral=True
            )
            return False
        return True

    @ui.button(label="Sperren", style=discord.ButtonStyle.danger, emoji="🔒", custom_id="vc_lock", row=0)
    async def btn_lock(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._check_owner_or_admin(interaction):
            return
        channel: discord.VoiceChannel = interaction.channel  # type: ignore
        await channel.set_permissions(interaction.guild.default_role, connect=False)
        await interaction.response.send_message("🔒 **Talk gesperrt:** Ab sofort kann niemand Neues mehr beitreten.", ephemeral=True)

    @ui.button(label="Entsperren", style=discord.ButtonStyle.success, emoji="🔓", custom_id="vc_unlock", row=0)
    async def btn_unlock(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._check_owner_or_admin(interaction):
            return
        channel: discord.VoiceChannel = interaction.channel  # type: ignore
        await channel.set_permissions(interaction.guild.default_role, connect=None)
        await interaction.response.send_message("🔓 **Talk entsperrt:** Der Kanal ist wieder für alle Mitglieder geöffnet.", ephemeral=True)

    @ui.button(label="Verstecken", style=discord.ButtonStyle.secondary, emoji="👻", custom_id="vc_hide", row=0)
    async def btn_hide(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._check_owner_or_admin(interaction):
            return
        channel: discord.VoiceChannel = interaction.channel  # type: ignore
        await channel.set_permissions(interaction.guild.default_role, view_channel=False)
        await channel.set_permissions(interaction.user, view_channel=True, connect=True)
        await interaction.response.send_message("👻 **Talk versteckt:** Der Kanal ist für andere in der Serverliste unsichtbar.", ephemeral=True)

    @ui.button(label="Sichtbar", style=discord.ButtonStyle.secondary, emoji="🌐", custom_id="vc_show", row=0)
    async def btn_show(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._check_owner_or_admin(interaction):
            return
        channel: discord.VoiceChannel = interaction.channel  # type: ignore
        await channel.set_permissions(interaction.guild.default_role, view_channel=None)
        await interaction.response.send_message("🌐 **Talk sichtbar:** Der Kanal wird wieder normal für alle angezeigt.", ephemeral=True)

    @ui.button(label="Name ändern", style=discord.ButtonStyle.primary, emoji="✏️", custom_id="vc_rename", row=1)
    async def btn_rename(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._check_owner_or_admin(interaction):
            return
        modal = VoiceRenameModal(interaction.channel)  # type: ignore
        await interaction.response.send_modal(modal)

    @ui.button(label="User-Limit", style=discord.ButtonStyle.primary, emoji="👥", custom_id="vc_limit", row=1)
    async def btn_limit(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._check_owner_or_admin(interaction):
            return
        modal = VoiceLimitModal(interaction.channel)  # type: ignore
        await interaction.response.send_modal(modal)

    @ui.button(label="User einladen", style=discord.ButtonStyle.success, emoji="➕", custom_id="vc_invite", row=1)
    async def btn_invite(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._check_owner_or_admin(interaction):
            return
        modal = VoiceInviteModal(interaction.channel)  # type: ignore
        await interaction.response.send_modal(modal)

    @ui.button(label="User kicken", style=discord.ButtonStyle.danger, emoji="👢", custom_id="vc_kick", row=1)
    async def btn_kick(self, interaction: discord.Interaction, button: ui.Button):
        if not await self._check_owner_or_admin(interaction):
            return
        modal = VoiceKickModal(interaction.channel)  # type: ignore
        await interaction.response.send_modal(modal)


# ==========================================
# 3. COG: DYNAMIC VOICE
# ==========================================

class Voice(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Database):
        self.bot = bot
        self.db = db
        # Registriere persistente View für 100% Reboot-Sicherheit
        self.bot.add_view(VoiceControlView(self.bot, self.db))

    async def cog_load(self):
        asyncio.create_task(self.cleanup_orphan_channels())

    async def cleanup_orphan_channels(self):
        """Bereinigt verwaiste temporäre Sprachkanäle nach einem Bot-Neustart"""
        try:
            await self.bot.wait_until_ready()
            records = await self.db.get_all_temp_voices()
            for rec in records:
                chan_id = rec["channel_id"]
                channel = self.bot.get_channel(chan_id)
                if not channel:
                    await self.db.remove_temp_voice(chan_id)
                elif len(channel.members) == 0:
                    try:
                        await channel.delete(reason="Bereinigung verwaister temporärer Sprachkanal nach Neustart.")
                    except Exception:
                        pass
                    await self.db.remove_temp_voice(chan_id)
        except Exception as e:
            logger.error(f"Fehler bei Bereinigung verwaister Voice-Kanäle: {e}")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        guild = member.guild
        cfg = await self.db.get_settings(guild.id)
        hub_channel_id = cfg.get("voice_hub_channel_id")
        category_id = cfg.get("voice_category_id")

        # 1. User betritt den Hub-Kanal ("➕ Kanal erstellen" / "join-to-create")
        if after.channel and hub_channel_id and after.channel.id == hub_channel_id:
            category = guild.get_channel(category_id) if category_id else after.channel.category

            channel_name = f"🔊 Talk von {member.display_name}"
            try:
                # Erstelle temporären Sprachkanal
                temp_channel = await guild.create_voice_channel(
                    name=channel_name,
                    category=category,
                    user_limit=0,
                    reason=f"Temporärer Talk für {member}"
                )

                # Verschiebe User sofort in den neuen Kanal
                await member.move_to(temp_channel)

                # In DB vermerken
                await self.db.add_temp_voice(temp_channel.id, guild.id, member.id)
                logger.info(f"Temp-Voice {temp_channel.name} ({temp_channel.id}) für {member} erstellt.")

                # Sende das interaktive Voice-Control-Panel in den Kanal-Chat
                embed = discord.Embed(
                    title=f"🔊 Voice-Steuerungs-Panel — {temp_channel.name}",
                    description=(
                        f"Willkommen in deinem persönlichen Sprachkanal, {member.mention}!\n\n"
                        f"Als **Kanal-Besitzer** hast du die volle Kontrolle über diesen Talk.\n"
                        f"Nutze die Buttons unten, um deine Einstellungen festzulegen:\n\n"
                        f"🔒 **Sperren** — Beitritt für alle anderen sperren\n"
                        f"🔓 **Entsperren** — Talk für alle wieder freigeben\n"
                        f"👻 **Verstecken** — Kanal in der Serverliste verbergen\n"
                        f"🌐 **Sichtbar** — Kanal wieder sichtbar machen\n"
                        f"✏️ **Name ändern** — Kanalbezeichnung anpassen\n"
                        f"👥 **User-Limit** — Maximale Teilnehmerzahl einstellen\n"
                        f"➕ **User einladen** — Bestimmte Freunde trotz Sperre berechtigen\n"
                        f"👢 **User kicken** — Unerwünschte Nutzer entfernen & blockieren\n\n"
                        f"👑 **Besitzer:** {member.mention}\n"
                        f"📊 **Status:** 🟢 Öffentlich • 👥 Unbegrenzt"
                    ),
                    color=COLOR_PRIMARY,
                    timestamp=datetime.now()
                )
                embed.add_field(
                    name="🛠️ Entwicklung",
                    value=f"Programmiert von {DEV_MENTION}",
                    inline=False
                )
                embed.set_footer(text=f"ROA Voice-System • {DEV_FOOTER}")

                view = VoiceControlView(self.bot, self.db)
                await temp_channel.send(content=member.mention, embed=embed, view=view)

            except Exception as e:
                logger.error(f"Fehler beim Erstellen des temporären Voice-Kanals: {e}")

        # 2. User verlässt einen Kanal -> Prüfen ob temporärer Kanal leer ist
        if before.channel and before.channel != after.channel:
            temp_record = await self.db.get_temp_voice(before.channel.id)
            if temp_record:
                # Wenn keine Mitglieder mehr im Kanal sind
                if len(before.channel.members) == 0:
                    try:
                        await before.channel.delete(reason="Temporärer Talk ist leer.")
                        await self.db.remove_temp_voice(before.channel.id)
                        logger.info(f"Leerer Temp-Voice {before.channel.name} ({before.channel.id}) gelöscht.")
                    except Exception as e:
                        logger.error(f"Fehler beim Löschen des temporären Voice-Kanals: {e}")

    # ==========================
    # COMMANDS
    # ==========================
    voice_group = app_commands.Group(name="voice", description="Verwaltung des Dynamic Voice Systems")

    @voice_group.command(name="setup", description="Richtet den Hub-Kanal für temporäre Sprachkanäle ein")
    @app_commands.describe(
        hub_channel="Der Sprachkanal, dem User beitreten, um einen Talk zu erstellen (z. B. '➕ Talk erstellen')",
        category="Optionale Kategorie, in der die neuen Talks erstellt werden sollen"
    )
    @app_commands.default_permissions(administrator=True)
    async def setup_voice(
        self,
        interaction: discord.Interaction,
        hub_channel: discord.VoiceChannel,
        category: Optional[discord.CategoryChannel] = None
    ):
        await interaction.response.defer(ephemeral=True)

        cat_id = category.id if category else (hub_channel.category.id if hub_channel.category else None)
        await self.db.update_settings(
            interaction.guild_id,
            voice_hub_channel_id=hub_channel.id,
            voice_category_id=cat_id
        )

        embed = discord.Embed(
            title="✅ Dynamic Voice eingerichtet",
            description=(
                f"Der Hub-Kanal wurde erfolgreich auf {hub_channel.mention} gesetzt!\n"
                f"Kategorie für neue Talks: **{category.name if category else 'Standard'}**\n\n"
                f"Sobald ein Mitglied {hub_channel.mention} betritt, wird automatisch ein neuer Talk "
                f"mit eigenem **interaktiven Steuerungs-Panel** im Kanal-Chat erstellt!"
            ),
            color=COLOR_SUCCESS,
            timestamp=datetime.now()
        )
        embed.set_footer(text=f"ROA Voice-System • {DEV_FOOTER}")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @voice_group.command(name="panel", description="Sendet das interaktive Voice-Steuerungs-Panel in den Chat deines Talks")
    async def send_voice_panel(self, interaction: discord.Interaction):
        """Sendet das Steuerungs-Panel manuell in den Chat des temporären Sprachkanals"""
        voice_state = interaction.user.voice if hasattr(interaction.user, "voice") else None
        target_channel = None
        if isinstance(interaction.channel, discord.VoiceChannel):
            target_channel = interaction.channel
        elif voice_state and voice_state.channel:
            target_channel = voice_state.channel

        if not target_channel or not isinstance(target_channel, discord.VoiceChannel):
            await interaction.response.send_message(
                "❌ Du musst dich in einem Sprachkanal befinden oder den Befehl direkt im Textchat deines Sprachkanals ausführen.",
                ephemeral=True
            )
            return

        rec = await self.db.get_temp_voice(target_channel.id)
        if not rec:
            await interaction.response.send_message(
                "❌ Dieser Sprachkanal ist kein registrierter temporärer Sprachkanal.",
                ephemeral=True
            )
            return

        is_owner = (interaction.user.id == rec["owner_id"]) or interaction.user.guild_permissions.administrator
        if not is_owner:
            await interaction.response.send_message(
                f"❌ Nur der Kanal-Besitzer (<@{rec['owner_id']}>) oder Administratoren können das Panel anfordern.",
                ephemeral=True
            )
            return

        embed = discord.Embed(
            title=f"🔊 Voice-Steuerungs-Panel — {target_channel.name}",
            description=(
                f"Willkommen in deinem persönlichen Sprachkanal, {interaction.user.mention}!\n\n"
                f"Als **Kanal-Besitzer** hast du die volle Kontrolle über diesen Talk.\n"
                f"Nutze die Buttons unten, um deine Einstellungen festzulegen:\n\n"
                f"🔒 **Sperren** — Beitritt für alle anderen sperren\n"
                f"🔓 **Entsperren** — Talk für alle wieder freigeben\n"
                f"👻 **Verstecken** — Kanal in der Serverliste verbergen\n"
                f"🌐 **Sichtbar** — Kanal wieder sichtbar machen\n"
                f"✏️ **Name ändern** — Kanalbezeichnung anpassen\n"
                f"👥 **User-Limit** — Maximale Teilnehmerzahl einstellen\n"
                f"➕ **User einladen** — Bestimmte Freunde trotz Sperre berechtigen\n"
                f"👢 **User kicken** — Unerwünschte Nutzer entfernen & blockieren\n\n"
                f"👑 **Besitzer:** <@{rec['owner_id']}>\n"
                f"📊 **Status:** 👥 Max. {target_channel.user_limit if target_channel.user_limit > 0 else 'Unbegrenzt'}"
            ),
            color=COLOR_PRIMARY,
            timestamp=datetime.now()
        )
        embed.add_field(
            name="🛠️ Entwicklung",
            value=f"Programmiert von {DEV_MENTION}",
            inline=False
        )
        embed.set_footer(text=f"ROA Voice-System • {DEV_FOOTER}")

        view = VoiceControlView(self.bot, self.db)
        try:
            await target_channel.send(content=interaction.user.mention, embed=embed, view=view)
            await interaction.response.send_message("✅ Das Steuerungs-Panel wurde in den Sprachkanal-Chat gesendet!", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"❌ Fehler beim Senden des Panels: {e}", ephemeral=True)


async def setup(bot: commands.Bot):
    db: Database = bot.db  # type: ignore
    await bot.add_cog(Voice(bot, db))
