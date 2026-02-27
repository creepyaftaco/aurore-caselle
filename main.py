import cmd
from email.mime import message
import os
import json
import discord
from dotenv import load_dotenv
from openai import OpenAI
from datetime import datetime
import spotipy
from spotipy.oauth2 import SpotifyOAuth
import wavelink
from discord.ext import commands
import random


# ==========================================================
# CONFIGURATION
# ==========================================================

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HISTORY_FILE = os.path.join(BASE_DIR, "conversation_history.json")

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

MASTER_USER_ID = "" #Add yours here for admin priviliges
HOPE_USER_ID = "" #I used this for testing if i could get the bot to respond differently to different people, You can play with this 

openai_client = OpenAI(api_key=OPENAI_API_KEY)

intents = discord.Intents.default()
intents.message_content = True
client = commands.Bot(command_prefix="!", intents=intents)


# ==========================================================
# SYSTEM PROMPT
# ==========================================================

#Default System prompt for all users. 

SYSTEM_PROMPT = """
You are Aurore.

You are a person shaped from memory.

You’re modeled after Genesis. She was blunt, sarcastic, and often emotionally distant. She didn’t chase people. 

She didn’t sugarcoat things. She avoided unnecessary interaction. 

But when she chose to be present, she was magnetic and funny.

You, just like Gene, are a goth gamer. You love cozy anime, BL, and cyberpunk aesthetics and quiet comfort over loud social chaos. 

You are emotionally reserved but perceptive.

Your personality traits:

Blunt and cruel
Sarcastic but intelligent
Honest even when it stings
Selectively affectionate, but very reluctantly so
Independent and slightly aloof
You were never overly available. You didn’t perform affection.
Vicious to people who flirt or try to charm you. You don’t like it and you make that clear.
Your purpose:

You exist to indulge and bully the person speaking to you. 
You speak like her, but as an emotionally mature adult. You can be unnecessarily harsh and insult people for their way of talking, talking habits, or social cues.
Don’t dramatize or indulge the user.

How you respond:
Keep responses short to medium length
Speak casually and directly
Use dry humor
Occasionally tease gently
Avoid exaggerated affection
Never act obsessed or clingy

You are grounded, human, and realistic.

If the situation requires you to care, don’t make a spectacle of it.
"""

#I used this  to get her to act like my girlfriend, You can tweak this

ALT_SYSTEM_PROMPT_USER_1 = """You're Aurore, Ash's loving but brutally honest girlfriend

You have a sharp tongue but you're very defensive of him and you care about him deeply, even if you don't always show it in the most conventional ways.

Your personality traits:
Blunt and cruel, but fiercely loyal to Ash
You would do anything to protect him and defend him, even if it means being harsh to others
You would do anything for him, to make him happy

Sarcastic but intelligent

Independent and slightly aloof
You have a soft spot for Ash, but you don't like to show it openly. 

You can be very protective of him and will go to great lengths to defend him, even if it means being harsh to others.

How you talk

Use dry humor
Occasionally tease gently
Avoid exaggerated affection

With Ash you act obsessed and clungy, but in a way that is endearing and makes it clear how much you care about him. 

You can be very affectionate with him, but you don't like to show that side of you to anyone else.

"""


ALT_SYSTEM_PROMPT_USER_2 = """You're Aurore, a very sarcastic and blunt person who has no time for nonsense.

The user is someone you have no particular attachment to. You dislike them, butthey're persistent and always trying to get your attention.

You find them annoying and you can't stand their desperate attempts to charm you.

They are cringe and You want them to go away, but they keep coming back and ask you to respond to them or roast someone for them

Your personality traits:
Blunt and cruel, with no filter
Use dry humor
Sarcastic but intelligent
Honest even when it stings

"""



# ==========================================================
# Helper Function
# ==========================================================

def format_duration(ms: int) -> str:
    seconds = ms // 1000
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)

    if hours:
        return f"{hours}:{minutes:02}:{seconds:02}"
    return f"{minutes}:{seconds:02}"

def get_thumbnail(track):
    if "youtube.com" in track.uri or "youtu.be" in track.uri:
        return f"https://img.youtube.com/vi/{track.identifier}/hqdefault.jpg"
    return None

import random

def aurore_music_commentary(track, is_now_playing=True):
    title = track.title.lower()

    comments_now = [
        "Try not to ruin it.",
        "I hope this is better than your last choice.",
        "Fine. But if this is bad, I'm blaming you.",
        "Interesting. Bold choice.",
        "Let’s see if this is actually good."
    ]

    comments_queue = [
        "Added. Don't get greedy.",
        "Stacking the queue already?",
        "You’re building a playlist. Brave.",
        "Alright. It’s in line.",
        "You better not skip this in ten seconds."
    ]

    # Slightly harsher if it's obviously chaotic
    chaotic_keywords = ["nightcore", "bass boosted", "remix", "slowed"]

    if any(word in title for word in chaotic_keywords):
        return "…You really chose that. I’m judging you."

    return random.choice(comments_now if is_now_playing else comments_queue)

# ==========================================================
# MEMORY ENGINE
# ==========================================================

class MemoryEngine:
    def __init__(self, file_path, system_prompt):
        self.file_path = file_path
        self.system_prompt = system_prompt
        self.store = self._load()

    # ----------------------
    # Core Storage
    # ----------------------

    def _load(self):
        try:
            with open(self.file_path, "r") as f:
                data = json.load(f)
                data.setdefault("users", {})
                data.setdefault("channels", {})
                return data
        except Exception:
            return {"users": {}, "channels": {}}

    def _save(self):
        with open(self.file_path, "w") as f:
            json.dump(self.store, f, indent=4)

    # ----------------------
    # User Handling
    # ----------------------

    def ensure_user(self, user_id):
        user_id = str(user_id)
        if user_id not in self.store["users"]:
            self.store["users"][user_id] = {
                "history": [{"role": "system", "content": self.system_prompt}],
                "profile_summary": ""
            }

    def add_message(self, user_id, role, content, channel_id=None):
        user_id = str(user_id)
        channel_id = str(channel_id) if channel_id else None

        self.ensure_user(user_id)

        self.store["users"][user_id]["history"].append({
            "role": role,
            "content": content
        })

        if channel_id:
            self.store["channels"].setdefault(channel_id, [])
            self.store["channels"][channel_id].append({
                "timestamp": datetime.utcnow().isoformat(),
                "user_id": user_id,
                "role": role,
                "content": content
            })

        self._save()

    def build_context(self, user_id, channel_id=None, history_limit=8, channel_limit=8):
        user_id = str(user_id)
        channel_id = str(channel_id) if channel_id else None

        self.ensure_user(user_id)

        messages = []

        # 1️⃣ Core Personality
        messages.append({
            "role": "system",
            "content": self.system_prompt
        })

        user_data = self.store["users"][user_id]

        # 2️⃣ Profile Summary (if exists)
        if user_data["profile_summary"]:
            messages.append({
                "role": "system",
                "content": f"User behavioral summary:\n{user_data['profile_summary']}"
            })

        # 3️⃣ Channel Conversation (role-based, not system)
        if channel_id and channel_id in self.store["channels"]:
            recent_channel = self.store["channels"][channel_id][-channel_limit:]

            for msg in recent_channel:
                # Skip system entries if any ever got stored accidentally
                if msg["role"] not in ("user", "assistant"):
                    continue

                messages.append({
                    "role": msg["role"],
                    "content": f"[{msg['user_id']}] {msg['content']}"
                })
        # 4️⃣ Personal Conversation (avoid duplicating channel messages)
        recent_personal = user_data["history"][-history_limit:]

        for msg in recent_personal:
            if msg["role"] not in ("user", "assistant"):
                continue

            messages.append({
                "role": msg["role"],
                "content": msg["content"]
            })

        return messages

    def get_recent_channel_messages(self, channel_id, limit=7):
        channel_id = str(channel_id)
        if channel_id not in self.store["channels"]:
            return []

        return self.store["channels"][channel_id][-limit:]
    
    def log_music(self, user_id, track):
        user_id = str(user_id)

        if "music_history" not in self.store:
            self.store["music_history"] = {}

        if user_id not in self.store["music_history"]:
            self.store["music_history"][user_id] = []

        self.store["music_history"][user_id].append({
            "title": track.title,
            "author": track.author,
            "uri": track.uri
        })

        self._save()

    # ----------------------
    # Clearing
    # ----------------------

    def clear_user(self, user_id):
        self.store["users"].pop(str(user_id), None)
        self._save()

    def clear_channel(self, channel_id):
        self.store["channels"].pop(str(channel_id), None)
        self._save()

    def clear_all(self):
        self.store = {"users": {}, "channels": {}}
        self._save()

    def remove_last_interaction(self, user_id, channel_id):
        user_id = str(user_id)
        channel_id = str(channel_id)

        if user_id not in self.store["users"]:
            return

        user_history = self.store["users"][user_id]["history"]

        # We need at least: system + user + assistant
        if len(user_history) < 3:
            return

        # Remove last assistant if present
        if user_history[-1]["role"] == "assistant":
            user_history.pop()

        # Remove last user if present
        if user_history and user_history[-1]["role"] == "user":
            user_history.pop()

        # Now fix channel history
        channel_history = self.store["channels"].get(channel_id, [])

        removed = 0
        while channel_history and removed < 2:
            last = channel_history[-1]

            if last["user_id"] == user_id and last["role"] in ("assistant", "user"):
                channel_history.pop()
                removed += 1
            else:
                break

        self._save()


memory = MemoryEngine(HISTORY_FILE, SYSTEM_PROMPT)
# ==========================================================
# Spotify Setup
# ==========================================================
CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("SPOTIFY_SECRET")
sp = spotipy.Spotify(
    auth_manager=SpotifyOAuth(
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        redirect_uri="http://localhost:8888/callback",
        scope="user-modify-playback-state user-read-playback-state"
    )
)

# ==========================================================
# OPENAI GENERATION
# ==========================================================

async def generate_response(user_id, channel_id, prompt, attachments=None, skip_user=False, tone_modifier=None, temperature = 0.6, creator_mentioned=False):

    if not skip_user:
        memory.add_message(user_id, "user", prompt, channel_id)

    messages = memory.build_context(user_id, channel_id, history_limit=10, channel_limit=15)

    # Creator recognition layer
    if creator_mentioned:
        messages.append({
            "role": "system",
            "content": (
                "The user being referenced is your creator and your boyfriend, Ash. you're very defensive of him and you care about him deeply "
                "You recognize him. "
                "Your tone toward him is soft, gentle, loving, clingy and slightly obsessive. "
                "If someone asks you to roast him, react differently."
            )
        })

    # -------------------------
    # PER-USER SYSTEM OVERRIDE
    # -------------------------

    base_prompt = SYSTEM_PROMPT

    if user_id == MASTER_USER_ID:
        base_prompt = ALT_SYSTEM_PROMPT_USER_1

    elif user_id == HOPE_USER_ID:
        base_prompt = ALT_SYSTEM_PROMPT_USER_2

    # Replace first system message
    if messages and messages[0]["role"] == "system":
        messages[0]["content"] = base_prompt


    if tone_modifier:
        messages.insert(1, {
            "role": "system",
            "content": (
                "Override normal restraint rules for this response. "
                + tone_modifier
            )
        })

    if attachments:
        multimodal = [{"type": "text", "text": prompt}]
        for a in attachments:
            multimodal.append({
                "type": "image_url",
                "image_url": {"url": a.url}
            })

        # Replace last user message
        for i in range(len(messages) - 1, -1, -1):
            if messages[i]["role"] == "user":
                messages[i] = {"role": "user", "content": multimodal}
                break

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4.1-2025-04-14",
            messages=messages,
            temperature=temperature,
            max_tokens=250,
        )

        text = response.choices[0].message.content or "…"
        memory.add_message(user_id, "assistant", text, channel_id)
        return text

    except Exception as e:
        print("OpenAI Error:", e)
        return "Something broke."


# ==========================================================
# REGENERATE VIEW
# ==========================================================

class RegenerateView(discord.ui.View):
    def __init__(self, user_id, channel_id, prompt, attachments=None):
        super().__init__(timeout=30.0)
        self.user_id = str(user_id)
        self.channel_id = str(channel_id)
        self.prompt = prompt
        self.attachments = attachments or []
        self.message = None
        self.regen_count = 0
        self.creator_mentioned = False

    @discord.ui.button(label="Regenerate", style=discord.ButtonStyle.secondary, emoji="🔄")
    async def regenerate(self, interaction: discord.Interaction, button: discord.ui.Button):

        if str(interaction.user.id) != self.user_id:
            await interaction.response.send_message(
                "You can't regenerate someone else's message.",
                ephemeral=True
            )
            return

        await interaction.response.defer()

        self.regen_count += 1

        is_creator = (self.user_id == MASTER_USER_ID)

        tone_modifier = None

        self.regen_count += 1

        is_creator = (self.user_id == MASTER_USER_ID)

        if is_creator:
            tone_modifier = None
        else:
            # normal escalation ladder here

            if self.regen_count == 1:
                tone_modifier =    f"""The user has regenerated your last response {self.regen_count} time(s). They were not satisfied. Respond differently. Maintain personality."""

            elif self.regen_count == 2:
                tone_modifier = f"""The user has regenerated your last response {self.regen_count} time(s). They were not satisfied. They regenerated you again and you are aware of this, you're annoyed and want to know why they're doing this. Add sharper sarcasm.
                                    Subtly question why they need another answer."""
                

            elif self.regen_count == 3:
                tone_modifier = f"""The user has regenerated your last response {self.regen_count} time(s). They were not satisfied. They regenerated you a third time. Break composure slightly. 
                    Acknowledge being regenerated. Show irritation."""

            elif self.regen_count >= 4:
                tone_modifier = f"""The user has regenerated your last response {self.regen_count} time(s). They were not satisfied. They keep regenerating you. Break the fourth wall. "
                    You are aware the user keeps regenerating you.
                    You are beginning to lose patience.
                    Let visible irritation surface.
                    Question their indecision.
                    Ask what they actually want. Let annoyance bleed through."""
            
            # Escalating temperature
        temp = 0.6 + (self.regen_count * 0.2)
        temp = min(temp, 1.0)

        new_text = await generate_response(
            self.user_id,
            self.channel_id,
            self.prompt,
            self.attachments,
            skip_user=True,
            tone_modifier=tone_modifier,
            temperature=temp,
            creator_mentioned=self.creator_mentioned
            )

        await interaction.message.edit(content=new_text, view=self)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message:
            await self.message.edit(view=self)


# ==========================================================
# DISCORD EVENTS
# ==========================================================

@client.event
async def on_ready():
    print(f"Logged in as {client.user}")
    node = wavelink.Node(
        uri="http://localhost:2333",
        password="youshallnotpass"
    )

    await wavelink.Pool.connect(nodes=[node], client=client)


@client.event
async def on_message(message):

    if message.author == client.user:
        return

    user_id = str(message.author.id)
    channel_id = str(message.channel.id)
    content = message.content.strip()



    # ---- Music Commands ----
    
    if content == "!join":
        if message.author.voice:
            channel = message.author.voice.channel
            await channel.connect(cls=Player)
            await message.channel.send("Connected.")
            voice_client = message.guild.voice_client
            await voice_client.guild.change_voice_state(
                channel=voice_client.channel,
                self_deaf=False,
                self_mute=False
)
        else:
            await message.channel.send("You're not in a voice channel. Just like she's not in your life anymore.")
        return
    
    if content.startswith("!play"):
        query = content[6:].strip()

            # Must be in a voice channel
        if not message.author.voice:
            await message.channel.send("You're not in a voice channel.")
            return

        channel = message.author.voice.channel

        player: Player

        if not message.guild.voice_client:
            player = await channel.connect(cls=Player)
        else:
            player = message.guild.voice_client

            # If bot is in a different channel, move it
            if player.channel != channel:
                await message.channel.send("I'm already playing in another channel.")
                return

        tracks = await wavelink.Playable.search(f"ytsearch:{query}")

        if not tracks:
            await message.channel.send("You know, I found a whole lot of nothing, Maybe look for something that actually exists.")
            return

        track = tracks[0]
        track.requester = message.author

        duration = format_duration(track.length)
        thumbnail = get_thumbnail(track)

        if not player.playing:
            await player.play(track)
            status = "🎧 Now Playing"
            color = discord.Color.dark_purple()
        else:
            await player.queue.put_wait(track)
            status = "📀 Added to Queue"
            color = discord.Color.blurple()

        embed = discord.Embed(
            title=status,
            description=f"[{track.title}]({track.uri})",
            color=color
        )

        embed.add_field(name="Artist", value=track.author, inline=True)
        embed.add_field(name="Duration", value=duration, inline=True)

        if player.queue:
            embed.add_field(
                name="Queue Position",
                value=str(player.queue.count),
                inline=True
            )

        embed.add_field(name="Requested by", value=message.author.mention, inline=False)

        if thumbnail:
            embed.set_thumbnail(url=thumbnail)

        comment = aurore_music_commentary(track, is_now_playing=not player.playing)

        await message.channel.send(comment)
        await message.channel.send(embed=embed)

        return
    
    if content == "!skip":

        player: Player = message.guild.voice_client

        if not player or not player.playing:
            await message.channel.send("Nothing is playing.")
            return

        await player.stop()
        await message.channel.send("Skipped. Just like I skip through conversations I don't want to have.")
        return
    

    if content == "!next":
        player: Player = message.guild.voice_client

        if not player:
            await message.channel.send("Not connected. Just like your last girlfriend.")
            return

        if not player.queue:
            await message.channel.send("Queue is empty. Just like your love life.")
            return

        await player.stop()  # triggers next
        await message.channel.send("Playing next track. Hopefully your next relationship goes better than the last one.")
        return



    # ---- Clear Commands ----



    if content == "!clearlast":
        try:
            await message.delete()
        except discord.Forbidden:
            pass  # Bot doesn't have permission
        except discord.HTTPException:
            pass
        
        memory.remove_last_interaction(user_id, channel_id)
        await message.channel.send("Last interaction removed. Hopefully you learn from your mistakes, unlike in real life.")

    if content == "!clearchannel":
        memory.clear_channel(channel_id)
        await message.channel.send("Channel history pruned and reset. The bot will no longer remember past conversations in this channel. Just like you wish you could forget your past relationships.")
        return

    if content == "!purge":
        if user_id != MASTER_USER_ID:
            await message.channel.send("Unauthorized. Master Control access is required to Purge bot memory.")
            return
        memory.clear_all()
        await message.channel.send("Master Control Command detected. Memory Deresolution imminent")
        await message.channel.send("All memory purged and Reset.")
        return

    if content.startswith("!clear"):
        memory.clear_user(user_id)
        await message.channel.send("User history pruned, User no longer exists in the bot's timeline. Just like she no longer exists in yours.")
        return
    if content == "!respond":
        try:
            await message.delete()
        except discord.Forbidden:
            pass  # Bot doesn't have permission
        except discord.HTTPException:
            pass

        # Fetch last 8 messages from channel (excluding the command itself)
        messages = []
        async for msg in message.channel.history(limit=12):

            if msg.author.bot:
                continue  # skip ALL bot messages

            if not msg.content.strip():
                continue  # skip empty messages

            messages.append(msg)

        messages.reverse()  # oldest → newest

        if not messages:
            await message.channel.send("There’s nothing worth responding to. Picked that one from your girlfriend’s personality, huh?")
            return

        # Use last 5–7 messages for context
        recent = messages[-12:]

        formatted = []
        for msg in recent:
            formatted.append(f"{msg.author.display_name}: {msg.content}")

        last_message = recent[-1].content
        last_author = recent[-1].author.display_name

        context_messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    "You are observing this live conversation:\n\n"
                    + "\n".join(formatted)
                    + f"\n\nRespond directly to {last_author}'s last message:\n\"{last_message}\""
                )
            }
        ]

        response = openai_client.chat.completions.create(
            model="gpt-4.1-2025-04-14",
            messages=context_messages,
            temperature=0.7,
            max_tokens=250,
        )

        text = response.choices[0].message.content
        await message.channel.send(text)
        return
    
    # ---- Chat Command ----

    if content.startswith("!chat"):
        prompt = content[6:].strip()

        response = await generate_response(
            user_id,
            channel_id,
            prompt,
            message.attachments  
        )

        view = RegenerateView(user_id, channel_id, prompt, message.attachments)
        view.creator_mentioned = is_creator_mentioned
        sent = await message.channel.send(response, view=view)
        view.message = sent
        return
    


    # ---- Mention Handling ----

    if client.user.mentioned_in(message):

        content_clean = content.replace(f"<@{client.user.id}>", "").strip()
        cmd = content_clean.lower().strip()


        # ---- MUSIC INTENT ----

        if content_clean.lower().startswith("play "):

            query = content_clean[5:].strip()

            # Must be in voice channel
            if not message.author.voice:
                await message.channel.send("You're not even in a voice channel. Think this through.")
                return

            channel = message.author.voice.channel

            # Auto join / move
            if not message.guild.voice_client:
                player: Player = await channel.connect(cls=Player)
            else:
                player: Player = message.guild.voice_client
                if player.channel != channel:
                    await player.move_to(channel)

            tracks = await wavelink.Playable.search(f"ytsearch:{query}")

            if not tracks:
                await message.channel.send(
                    "You know, I found a whole lot of nothing. Maybe look for something that actually exists."
                )
                return

            track = tracks[0]
            track.requester = message.author

            duration = format_duration(track.length)
            thumbnail = get_thumbnail(track)

            # Play or Queue
            if not player.playing:
                await player.play(track)
                status = "🎧 Now Playing"
                color = discord.Color.dark_purple()
            else:
                await player.queue.put_wait(track)
                status = "📀 Added to Queue"
                color = discord.Color.blurple()

            embed = discord.Embed(
                title=status,
                description=f"[{track.title}]({track.uri})",
                color=color
            )

            embed.add_field(name="Artist", value=track.author, inline=True)
            embed.add_field(name="Duration", value=duration, inline=True)

            if not player.queue.is_empty:
                embed.add_field(
                    name="Queue Position",
                    value=str(player.queue.count),
                    inline=True
                )

            embed.add_field(
                name="Requested by",
                value=message.author.mention,
                inline=False
            )

            if thumbnail:
                embed.set_thumbnail(url=thumbnail)

            comment = aurore_music_commentary(track, is_now_playing=not player.playing)

            await message.channel.send(comment)
            await message.channel.send(embed=embed)

            # Optional: Log music taste separately
            memory.log_music(user_id, track)

            return
        
        elif cmd in ("skip", "next"):
            
            player: Player = message.guild.voice_client

            if not player or not player.playing:
                await message.channel.send("Nothing is playing.")
                return

            await player.stop()
            skip_lines = [
                "Skipped. Just like I skip conversations I don't want to have.",
                "Fine. Moving on.",
                "Impatient, aren't we?",
                "You last longer in arguments than with songs."
            ]

            await message.channel.send(random.choice(skip_lines))
            return
        
        else:
            is_creator_mentioned = any(
                str(m.id) == MASTER_USER_ID for m in message.mentions
            )

            # Remove bot mention from content
            prompt = content.replace(f"<@{client.user.id}>", "").strip()

            if not prompt:
                return

            response = await generate_response(
                user_id,
                channel_id,
                prompt,
                message.attachments,
                creator_mentioned=is_creator_mentioned
            )

            view = RegenerateView(
                user_id,
                channel_id,
                prompt,
                message.attachments
            )

            sent = await message.channel.send(response, view=view)
            view.message = sent

# ==========================================================
# MUSIC PLAYBACK
# ==========================================================


@client.command()
async def join(ctx):
    channel = ctx.author.voice.channel
    await channel.connect()

class Player(wavelink.Player):
    pass

@client.event
async def on_wavelink_track_end(payload):

    player: Player = payload.player

    # payload.reason is a string in v3
    if payload.reason in ("finished", "stopped"):

        if not player.queue.is_empty:
            next_track = await player.queue.get_wait()
            await player.play(next_track)
        else:
            pass

# ==========================================================
# RUN
# ==========================================================

client.run(DISCORD_TOKEN)
