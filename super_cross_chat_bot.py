import os
import time
import threading
import telebot
import vk_api
from vk_api.longpoll import VkLongPoll, VkEventType

TG_TOKEN = os.environ.get("TG_TOKEN")
VK_TOKEN = os.environ.get("VK_TOKEN")

chat_links_raw = os.environ.get("CHAT_LINKS", "")

chat_links = {}
if chat_links_raw:
    for pair in chat_links_raw.split(","):
        tg_id, vk_id = pair.split(":")
        chat_links[int(tg_id)] = int(vk_id)

if not TG_TOKEN or not VK_TOKEN:
    print("Ошибка: не заданы переменные окружения tg_token или vk_token")
    exit(1)

if not chat_links:
    print("Не задано ни одной связи чатов")

bot = telebot.TeleBot(TG_TOKEN)
vk_session = vk_api.VkApi(token=VK_TOKEN)
vk = vk_session.get_api()
longpoll = VkLongPoll(vk_session)

@bot.message_handler(func=lambda msg: msg.chat.id in chat_links)
def tg_to_vk(message):
    tg_chat_id = message.chat.id
    vk_peer_id = chat_links[tg_chat_id]
    
    if message.text and message.text.startswith("[vk]"):
        return
    
    sender = f"@{message.from_user.username}" if message.from_user.username else message.from_user.first_name
    text = f"[telegram] {sender}:\n{message.text}"
    
    try:
        vk.messages.send(peer_id=vk_peer_id, message=text[:4096], random_id=int(time.time()*1000))
        print(f"телеграм -> вк: {message.text[:50]}")
    except Exception as e:
        print(f"ошибка отправки в вк: {e}")

def listen_vk():
    print("слушаю чаты вк...")
    for event in longpoll.listen():
        if event.type == VkEventType.MESSAGE_NEW and event.to_me:
            vk_peer_id = event.peer_id
            if vk_peer_id not in chat_links.values():
                continue
            
            tg_chat_id = None
            for tg, vk in chat_links.items():
                if vk == vk_peer_id:
                    tg_chat_id = tg
                    break
            
            if not tg_chat_id:
                continue
            
            if "[telegram]" in event.text:
                continue
            
            try:
                user = vk.users.get(user_ids=event.user_id)[0]
                name = f"{user['first_name']} {user['last_name']}"
                text = f"[vk] {name}:\n{event.text}"
                bot.send_message(tg_chat_id, text[:4096])
                print(f"вк -> телеграм: {event.text[:50]}")
            except Exception as e:
                print(f"ошибка отправки в телеграм: {e}")

threading.Thread(target=listen_vk, daemon=True).start()

print("="*40)
print("Бот запущен!")
print(f"Активных связей: {len(chat_links)}")
for tg, vk in chat_links.items():
    print(f"телеграм {tg} <-> вк {vk}")
print("="*40)

bot.infinity_polling()