require("dotenv").config();
const { Client, GatewayIntentBits } = require("discord.js");

const token = (process.env.DISCORD_BOT_TOKEN || "").trim();
console.log(token ? "Token loaded" : "Token not found in .env");

if (!token) {
  console.error("DISCORD_BOT_TOKEN is empty. Check your .env file.");
  process.exitCode = 1;
  setTimeout(() => process.exit(), 50);
}

if (!/^[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+$/.test(token)) {
  console.error("DISCORD_BOT_TOKEN format looks invalid.");
  process.exitCode = 1;
  setTimeout(() => process.exit(), 50);
}

const client = new Client({
  intents: [
    GatewayIntentBits.Guilds,
    GatewayIntentBits.GuildMessages,
    GatewayIntentBits.MessageContent,
  ],
});

client.once("ready", () => {
  console.log(`Bot ready: ${client.user.tag}`);
});

client.on("messageCreate", async (message) => {
  if (message.author.bot) return;

  if (message.content === "!ping") {
    await message.reply("pong");
  }
});

client.login(token).catch((err) => {
  console.error("Discord login failed:", err.message);
  process.exitCode = 1;
  setTimeout(() => process.exit(), 50);
});
