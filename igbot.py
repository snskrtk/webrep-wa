"""Instagram DM command bot (instagrapi). Only the owner can run commands."""
import os
import random
import time
from getpass import getpass
from pathlib import Path

from instagrapi import Client
from instagrapi.exceptions import (ChallengeRequired, FeedbackRequired,
                                   LoginRequired, PleaseWaitFewMinutes)

SESSION = Path("session.json")   # keep private: it grants access to the account
PING_COOLDOWN = 60               # seconds before the same user can be pinged again
POLL_RANGE = (4, 7)              # seconds between inbox checks

# Add your own commands here: "!command": "reply text"
CUSTOM = {
    "!hello": "Hey there 👋",
    "!rules": "Be kind and have fun.",
}

last_ping = {}


def login():
    username = os.getenv("IG_USERNAME") or input("Bot username: ")
    password = os.getenv("IG_PASSWORD") or getpass("Bot password: ")
    cl = Client()
    cl.delay_range = [1, 3]
    if SESSION.exists():
        cl.load_settings(SESSION)
    code = input("2FA code (press Enter if none): ").strip()
    cl.login(username, password, verification_code=code)
    cl.dump_settings(SESSION)
    return cl, username.lower()


def handle(cl, bot_name, thread, msg):
    text = (msg.text or "").strip()
    parts = text.split()
    if not parts:
        return
    cmd = parts[0].lower()

    def say(reply):
        cl.direct_send(reply, thread_ids=[int(thread.id)])

    if cmd == "!help":
        say("!ping, !ping @user, !react [emoji], " + ", ".join(CUSTOM))
    elif cmd == "!ping" and len(parts) == 1:
        say("pong 🏓")
    elif cmd == "!ping":
        target = parts[1].lstrip("@").lower()
        if target not in {u.username.lower() for u in thread.users}:
            say("That user isn't in this chat.")
        elif time.time() - last_ping.get(target, 0) < PING_COOLDOWN:
            say("Already pinged recently. Try again in a minute.")
        else:
            last_ping[target] = time.time()
            say(f"@{target} 👋 you're being pinged")
    elif cmd == "!react":
        emoji = parts[1] if len(parts) > 1 else "❤"
        # React to the replied-to message, otherwise the one just before the command
        reply = getattr(msg, "reply", None)
        target_id = reply.id if reply else None
        if not target_id:
            ids = [m.id for m in thread.messages]          # newest first
            older = ids[ids.index(msg.id) + 1:]
            target_id = older[0] if older else None
        if target_id:
            cl.direct_send_reaction(int(thread.id), int(target_id), emoji)
        else:
            say("I couldn't find a message to react to.")
    elif cmd in CUSTOM:
        say(CUSTOM[cmd])
    elif f"@{bot_name}" in text.lower():
        say("I'm here! Send !help to see commands.")


def main():
    cl, bot_name = login()
    owner = os.getenv("IG_OWNER") or input("Your own username (the owner): ")
    owner_id = str(cl.user_id_from_username(owner.lstrip("@")))
    started = time.time() - 5
    seen = set()
    print("Bot is running. Press Ctrl+C to stop.")

    while True:
        try:
            for thread in cl.direct_threads(amount=10, thread_message_limit=10):
                for msg in reversed(thread.messages):      # oldest first
                    if msg.id in seen:
                        continue
                    seen.add(msg.id)                       # mark first: never run twice
                    if str(msg.user_id) == owner_id and msg.timestamp.timestamp() >= started:
                        handle(cl, bot_name, thread, msg)
            time.sleep(random.uniform(*POLL_RANGE))
        except (ChallengeRequired, LoginRequired, FeedbackRequired, PleaseWaitFewMinutes) as e:
            print(f"Instagram blocked or challenged the account: {e!r}")
            print("Stopping. Check the account in the app before restarting.")
            break
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e!r} (retrying in 30s)")
            time.sleep(30)


if __name__ == "__main__":
    main()
