🎧 Aurore Discord Bot

This bot started as a personal project and later evolved to include music capabilities.

🚀 Requirements

To run the core bot features, you will need:

An OpenAI API Key

A Discord Bot Token (Client Key)

All dependencies installed from requirements.txt

pip install -r requirements.txt
🎵 Music Features Setup (Lavalink Required)

Music functionality requires Lavalink.

1️⃣ Download Lavalink

Get the latest release from:
👉 https://github.com/lavalink-devs/Lavalink/releases

You only need the:

lavalink.jar
2️⃣ Create a Configuration File

Create an application.yml file for Lavalink.

3️⃣ Start Lavalink Server

Run the following command in your terminal:

java -jar lavalink.jar

This will start the Lavalink server locally.

▶️ YouTube Support (Important)

To enable YouTube search and audio playback, you must install the YouTube plugin.

Get it from:
👉 https://github.com/lavalink-devs/youtube-source#plugin

Then:

Add the plugin dependency to your application.yml file.

Restart the Lavalink server.

If everything is configured correctly, you will see the plugin loading in the terminal when Lavalink starts.

If you skip this step, you can still use other sources like:

SoundCloud

Bandcamp

Other supported providers

🤖 Using the Bot

Once everything is running:

Mention the bot in your Discord server
OR

Use:

!play
💬 Bot Behavior

The bot responds when:

You mention it (@Aurore)

You reply to one of its messages

📜 Commands
💬 Chat Commands
!respond

Responds to the last message in the channel.
The bot uses channel history for conversational context.

!chat

Normal chat command.
Works the same as mentioning @Aurore or replying to its message.

🎵 Music Commands
!play <song name>

Example:

!play Hyper - Spoiler

Or:

@Aurore play Hyper - Spoiler

⚠️ Requires Lavalink.

!skip

Or:

@Aurore skip

Skips the currently playing song.
⚠️ Requires Lavalink.

✅ Final Checklist

 OpenAI API Key added

 Discord Bot Token added

 Dependencies installed

 Lavalink running

 YouTube plugin configured (if using YouTube)

If everything looks good, you're ready to go 🚀
