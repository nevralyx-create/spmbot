import asyncio
import json
import random
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError, ChatWriteForbiddenError, UserBannedInChannelError

api_id = 32428422
api_hash = "837a4e2b05d49ba079ce874b6383db37"

client = TelegramClient("session", api_id, api_hash)

DATA_FILE = "data.json"

# ================= LOAD =================
def load_data():
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except:
        return {
            "groups": [],
            "message_chat": None,
            "message_id": None,
            "delay": 20,
            "cycle": 900
        }

def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

data = load_data()

# ================= STATE =================
running = False
sender_task = None

stats = {
    "sent": 0,
    "errors": 0,
    "last_error": ""
}

# ================= HELP =================
HELP_TEXT = """
📖 Comandi:

.addg → aggiunge gruppo
.gadd nome → aggiunge gruppo con topic

.glist → lista gruppi
.grem ID → rimuove gruppo

.gsetmex → reply al messaggio da inviare

.setdelay X → delay tra gruppi (secondi)
.settime X → tempo ciclo (minuti)

.start → avvia invio
.stop → ferma invio

.stats → statistiche
.shelp → mostra questo messaggio
"""

# ================= TOPIC =================
async def find_topic(chat, name):
    try:
        async for t in client.iter_forum_topics(chat):
            if t.title.lower() == name.lower():
                return t.id
    except:
        return None

# ================= COMMANDS =================

@client.on(events.NewMessage(outgoing=True, pattern=r"\.shelp"))
async def help_cmd(event):
    await event.reply(HELP_TEXT)

@client.on(events.NewMessage(outgoing=True, pattern=r"\.addg$"))
async def addg(event):
    chat = await event.get_chat()

    entry = {"chat_id": chat.id, "topic_id": None}

    if entry not in data["groups"]:
        data["groups"].append(entry)
        save_data()
        await event.reply("✅ Aggiunto")
    else:
        await event.reply("⚠️ Già presente")

@client.on(events.NewMessage(outgoing=True, pattern=r"\.gadd (.+)"))
async def gadd(event):
    chat = await event.get_chat()
    topic_name = event.pattern_match.group(1)

    topic_id = await find_topic(chat, topic_name)

    if not topic_id:
        return await event.reply("❌ Topic non trovato")

    entry = {"chat_id": chat.id, "topic_id": topic_id}
    data["groups"].append(entry)
    save_data()

    await event.reply("✅ Aggiunto con topic")

@client.on(events.NewMessage(outgoing=True, pattern=r"\.glist"))
async def glist(event):
    txt = "📋 Lista:\n\n"
    for g in data["groups"]:
        txt += f"{g['chat_id']} | topic: {g['topic_id']}\n"
    await event.reply(txt)

@client.on(events.NewMessage(outgoing=True, pattern=r"\.grem (.+)"))
async def grem(event):
    target = event.pattern_match.group(1)

    data["groups"] = [
        g for g in data["groups"]
        if str(g["chat_id"]) != target
    ]

    save_data()
    await event.reply("❌ Rimosso")

@client.on(events.NewMessage(outgoing=True, pattern=r"\.gsetmex"))
async def gsetmex(event):
    if not event.is_reply:
        return await event.reply("❌ Devi fare reply")

    msg = await event.get_reply_message()

    data["message_chat"] = msg.chat_id
    data["message_id"] = msg.id

    save_data()
    await event.reply("✅ Messaggio salvato")

@client.on(events.NewMessage(outgoing=True, pattern=r"\.setdelay (\d+)"))
async def setdelay(event):
    data["delay"] = int(event.pattern_match.group(1))
    save_data()
    await event.reply("⏱ Delay aggiornato")

@client.on(events.NewMessage(outgoing=True, pattern=r"\.settime (\d+)"))
async def settime(event):
    data["cycle"] = int(event.pattern_match.group(1)) * 60
    save_data()
    await event.reply("🔁 Ciclo aggiornato")

@client.on(events.NewMessage(outgoing=True, pattern=r"\.stats"))
async def stats_cmd(event):
    await event.reply(
        f"📊 Stats\n\n✔️ {stats['sent']}\n❌ {stats['errors']}\n⚠️ {stats['last_error']}"
    )

# ================= SENDER =================
async def sender():
    global running

    while running:
        groups = data["groups"].copy()
        random.shuffle(groups)

        for g in groups:
            if not running:
                break

            try:
                if not data["message_id"]:
                    continue

                await client.forward_messages(
                    entity=g["chat_id"],
                    messages=data["message_id"],
                    from_peer=data["message_chat"],
                    reply_to=g["topic_id"]
                )

                stats["sent"] += 1

                delay = random.randint(
                    data["delay"],
                    data["delay"] + 15
                )

                await asyncio.sleep(delay)

            except FloodWaitError as e:
                stats["last_error"] = f"Flood {e.seconds}s"
                await asyncio.sleep(e.seconds)

            except (ChatWriteForbiddenError, UserBannedInChannelError):
                stats["errors"] += 1
                stats["last_error"] = "No perm"

                if g in data["groups"]:
                    data["groups"].remove(g)
                    save_data()

            except Exception as e:
                stats["errors"] += 1
                stats["last_error"] = str(e)

        await asyncio.sleep(random.randint(
            data["cycle"],
            data["cycle"] + 120
        ))

@client.on(events.NewMessage(outgoing=True, pattern=r"\.start"))
async def start(event):
    global running, sender_task

    if running:
        return await event.reply("⚠️ Già attivo")

    running = True
    sender_task = asyncio.create_task(sender())

    await event.reply("🚀 Avviato")

@client.on(events.NewMessage(outgoing=True, pattern=r"\.stop"))
async def stop(event):
    global running

    running = False
    await event.reply("⛔ Fermato")

# ================= RUN =================
client.start()
print("Userbot attivo...")
client.run_until_disconnected()