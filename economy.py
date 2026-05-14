from random import randint
from time import time

from pyrogram import filters
from pyrogram.types import Message

from wbb import app, db, SUDOERS

economy = db.economy
cooldowns = db.economy_cooldowns

SHOP_ITEMS = {
    "سيارة تويوتا": 5000,
    "سيارة BMW": 25000,
    "لامبورجيني": 100000,
    "قصر فاخر": 500000,
    "فيلا حديثة": 200000,
    "يخت": 750000,
    "طائرة خاصة": 2000000,
    "جزيرة خاصة": 10000000,
    "هليكوبتر": 3000000,
    "شركة تقنية": 7000000,
}

OWNER_UNLIMITED = True


async def get_user(user_id):
    data = await economy.find_one({"user_id": user_id})

    if not data:
        data = {
            "user_id": user_id,
            "cash": 0,
            "bank": 0,
            "items": []
        }

        await economy.insert_one(data)

    return data


async def add_money(user_id, amount):

    if user_id in SUDOERS and OWNER_UNLIMITED:
        return

    await economy.update_one(
        {"user_id": user_id},
        {"$inc": {"cash": amount}},
        upsert=True
    )


async def remove_money(user_id, amount):

    if user_id in SUDOERS and OWNER_UNLIMITED:
        return True

    user = await get_user(user_id)

    if amount <= 0:
        return False

    if user["cash"] < amount:
        return False

    await economy.update_one(
        {"user_id": user_id},
        {"$inc": {"cash": -amount}}
    )

    return True


@app.on_message(filters.command("راتب"))
async def salary(_, message: Message):

    user_id = message.from_user.id

    cd = await cooldowns.find_one({"user_id": user_id})

    now = int(time())

    if cd:
        last = cd.get("salary", 0)

        if now - last < 600:
            remain = 600 - (now - last)

            mins = remain // 60
            secs = remain % 60

            return await message.reply_text(
                f"⏳ انتظر {mins} دقيقة و {secs} ثانية"
            )

    amount = randint(1000, 10000)

    await add_money(user_id, amount)

    await cooldowns.update_one(
        {"user_id": user_id},
        {"$set": {"salary": now}},
        upsert=True
    )

    await message.reply_text(
        f"💸 حصلت على راتب {amount}$"
    )


@app.on_message(filters.command("فلوسي"))
async def balance(_, message: Message):

    user_id = message.from_user.id

    if user_id in SUDOERS and OWNER_UNLIMITED:
        return await message.reply_text(
            "💰 الكاش: ∞\n🏦 البنك: ∞"
        )

    user = await get_user(user_id)

    await message.reply_text(
        f"💵 الكاش: {user['cash']}$\n🏦 البنك: {user['bank']}$"
    )


@app.on_message(filters.command("تحويل"))
async def transfer(_, message: Message):

    if len(message.command) < 2:
        return await message.reply_text(
            "اكتب: /تحويل المبلغ"
        )

    if not message.reply_to_message:
        return await message.reply_text(
            "رد على الشخص أولاً"
        )

    sender = message.from_user.id
    target = message.reply_to_message.from_user.id

    try:
        amount = int(message.command[1])

    except:
        return await message.reply_text(
            "ضع رقم صحيح"
        )

    if amount <= 0:
        return await message.reply_text(
            "مبلغ غير صالح"
        )

    success = await remove_money(sender, amount)

    if not success:
        return await message.reply_text(
            "❌ مال غير كافي"
        )

    await add_money(target, amount)

    await message.reply_text(
        f"✅ تم تحويل {amount}$"
    )


@app.on_message(filters.command("ايداع"))
async def deposit(_, message: Message):

    if len(message.command) < 2:
        return await message.reply_text(
            "اكتب: /ايداع المبلغ"
        )

    user_id = message.from_user.id

    try:
        amount = int(message.command[1])

    except:
        return await message.reply_text(
            "رقم غير صالح"
        )

    user = await get_user(user_id)

    if user["cash"] < amount:
        return await message.reply_text(
            "لا يوجد مال كافي"
        )

    await economy.update_one(
        {"user_id": user_id},
        {"$inc": {"cash": -amount, "bank": amount}}
    )

    await message.reply_text(
        f"🏦 تم إيداع {amount}$"
    )


@app.on_message(filters.command("سحب"))
async def withdraw(_, message: Message):

    if len(message.command) < 2:
        return await message.reply_text(
            "اكتب: /سحب المبلغ"
        )

    user_id = message.from_user.id

    try:
        amount = int(message.command[1])

    except:
        return await message.reply_text(
            "رقم غير صالح"
        )

    user = await get_user(user_id)

    if user["bank"] < amount:
        return await message.reply_text(
            "الرصيد البنكي غير كافي"
        )

    await economy.update_one(
        {"user_id": user_id},
        {"$inc": {"bank": -amount, "cash": amount}}
    )

    await message.reply_text(
        f"💵 تم سحب {amount}$"
    )


@app.on_message(filters.command("متجر"))
async def shop(_, message: Message):

    text = "🛒 المتجر:\n\n"

    for item, price in SHOP_ITEMS.items():
        text += f"• {item} - {price}$\n"

    text += "\nللشراء:\n/شراء اسم_العنصر"

    await message.reply_text(text)


@app.on_message(filters.command("شراء"))
async def buy(_, message: Message):

    item_name = message.text.replace("/شراء ", "").strip()

    if item_name not in SHOP_ITEMS:
        return await message.reply_text(
            "العنصر غير موجود"
        )

    price = SHOP_ITEMS[item_name]

    user_id = message.from_user.id

    success = await remove_money(user_id, price)

    if not success:
        return await message.reply_text(
            "❌ مال غير كافي"
        )

    await economy.update_one(
        {"user_id": user_id},
        {"$push": {"items": item_name}},
        upsert=True
    )

    await message.reply_text(
        f"✅ اشتريت {item_name}"
    )


@app.on_message(filters.command("ممتلكاتي"))
async def inventory(_, message: Message):

    user = await get_user(message.from_user.id)

    items = user.get("items", [])

    if not items:
        return await message.reply_text(
            "لا تملك أي شيء"
        )

    text = "🎒 ممتلكاتك:\n\n"

    for item in items:
        text += f"• {item}\n"

    await message.reply_text(text)


@app.on_message(filters.command("كازينو"))
async def casino(_, message: Message):

    if len(message.command) < 2:
        return await message.reply_text(
            "اكتب: /كازينو المبلغ"
        )

    user_id = message.from_user.id

    try:
        amount = int(message.command[1])

    except:
        return await message.reply_text(
            "رقم غير صالح"
        )

    success = await remove_money(user_id, amount)

    if not success:
        return await message.reply_text(
            "❌ لا يوجد مال كافي"
        )

    chance = randint(1, 100)

    if chance >= 50:

        win = amount * 2

        await add_money(user_id, win)

        return await message.reply_text(
            f"🎰 ربحت {win}$"
        )

    await message.reply_text(
        f"💀 خسرت {amount}$"
    )


__MODULE__ = "Economy"

__HELP__ = '''
/راتب
/فلوسي
/تحويل
/ايداع
/سحب
/متجر
/شراء
/ممتلكاتي
/كازينو
'''