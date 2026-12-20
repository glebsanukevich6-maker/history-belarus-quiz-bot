import random
import telebot
from telebot import types
from config import BOT_TOKEN
from database import get_user_results, init_db, save_result
from questions import QUIZ_BY_CLASS

bot = telebot.TeleBot(BOT_TOKEN)
init_db()

# {user_id: {"class_label": str, "topic_title": str, "questions": list[dict], "index": int, "score": int, "username": str}}
user_sessions = {}


def main_menu_markup():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn_quiz = types.KeyboardButton("Начать квиз")
    btn_results = types.KeyboardButton("Мои результаты")
    btn_about = types.KeyboardButton("О боте")
    markup.add(btn_quiz, btn_results)
    markup.add(btn_about)
    return markup


def build_shuffled_questions(questions: list[dict]) -> list[dict]:
    prepared = []
    for q in questions:
        right_text = q["options"][q["correct"]]
        shuffled_options = q["options"][:]
        random.shuffle(shuffled_options)
        prepared.append(
            {
                "question": q["question"],
                "options": shuffled_options,
                "correct_text": right_text,
                "explanation": q["explanation"],
            }
        )
    return prepared


def send_question(chat_id: int, user_id: int):
    session = user_sessions.get(user_id)
    if not session:
        return

    questions = session["questions"]
    q_index = session["index"]

    if q_index >= len(questions):
        total = len(questions)
        score = session["score"]
        save_result(
            user_id=user_id,
            username=session["username"],
            class_label=session["class_label"],
            topic_title=session["topic_title"],
            score=score,
            total=total,
        )
        del user_sessions[user_id]
        bot.send_message(
            chat_id,
            f"Квиз завершён!\n"
            f"Класс: {session['class_label']}\n"
            f"Тема: {session['topic_title']}\n"
            f"Твой результат: {score} из {total} (сохранён в базу).\n\n"
            f"Нажми «Начать квиз», чтобы пройти ещё раз или выбрать другой класс.",
            reply_markup=main_menu_markup(),
        )
        return

    q_data = questions[q_index]
    markup = types.InlineKeyboardMarkup()
    for idx, option_text in enumerate(q_data["options"]):
        markup.add(
            types.InlineKeyboardButton(
                option_text, callback_data=f"ans_{q_index}_{idx}"
            )
        )

    bot.send_message(
        chat_id,
        f"Вопрос {q_index + 1} из {len(questions)}:\n\n{q_data['question']}",
        reply_markup=markup,
    )


@bot.message_handler(commands=["start"])
def handle_start(message):
    bot.send_message(
        message.chat.id,
        "Привет! Это квиз-тренажёр по истории Беларуси для 5–9 классов.\n"
        "Выбирай класс, тему и проверяй свои знания!",
        reply_markup=main_menu_markup(),
    )


@bot.message_handler(func=lambda msg: msg.text == "О боте")
def handle_about(message):
    bot.send_message(
        message.chat.id,
        "Тренажёр помогает повторять темы по истории Беларуси: после каждого ответа "
        "ты сразу видишь пояснение, а в конце получаешь итоговый счёт и сохраняешь результат.",
        reply_markup=main_menu_markup(),
    )


@bot.message_handler(func=lambda msg: msg.text == "Мои результаты")
def handle_my_results(message):
    rows = get_user_results(message.from_user.id, limit=5)
    if not rows:
        bot.send_message(
            message.chat.id,
            "Пока сохранённых попыток нет. Пройди любой тест — и результат появится здесь.",
            reply_markup=main_menu_markup(),
        )
        return

    lines = ["Последние результаты:\n"]
    for class_label, topic_title, score, total, created_at in rows:
        lines.append(
            f"• {class_label} — «{topic_title}»: {score}/{total} ({created_at})"
        )

    bot.send_message(
        message.chat.id,
        "\n".join(lines),
        reply_markup=main_menu_markup(),
    )


@bot.message_handler(func=lambda msg: msg.text == "Начать квиз")
def handle_quiz_start(message):
    markup = types.InlineKeyboardMarkup()
    for class_key, class_info in QUIZ_BY_CLASS.items():
        markup.add(
            types.InlineKeyboardButton(
                class_info["label"], callback_data=f"cls_{class_key}"
            )
        )

    bot.send_message(
        message.chat.id,
        "Выбери параллель / класс:",
        reply_markup=markup,
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("cls_"))
def handle_class_select(call):
    bot.answer_callback_query(call.id)
    class_key = call.data.replace("cls_", "", 1)
    class_info = QUIZ_BY_CLASS.get(class_key)
    if not class_info:
        bot.send_message(call.message.chat.id, "Класс не найден. Попробуй снова.")
        return

    markup = types.InlineKeyboardMarkup()
    for topic_id, topic_info in class_info["topics"].items():
        markup.add(
            types.InlineKeyboardButton(
                topic_info["title"], callback_data=f"topic_{class_key}|{topic_id}"
            )
        )

    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=f"Класс: {class_info['label']}. Выбери тему:",
        reply_markup=markup,
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith("topic_"))
def handle_topic_select(call):
    bot.answer_callback_query(call.id)
    raw = call.data.replace("topic_", "", 1)
    if "|" not in raw:
        return
    class_key, topic_id = raw.split("|", 1)

    class_info = QUIZ_BY_CLASS.get(class_key)
    topic = class_info.get("topics", {}).get(topic_id) if class_info else None
    if not topic:
        bot.send_message(call.message.chat.id, "Тема не найдена. Попробуй снова.")
        return

    username = call.from_user.username or call.from_user.first_name or "user"
    user_sessions[call.from_user.id] = {
        "class_label": class_info["label"],
        "topic_title": topic["title"],
        "questions": build_shuffled_questions(topic["questions"]),
        "index": 0,
        "score": 0,
        "username": username,
    }
    bot.edit_message_reply_markup(
        call.message.chat.id, call.message.message_id, reply_markup=None
    )
    send_question(call.message.chat.id, call.from_user.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("ans_"))
def handle_answer(call):
    bot.answer_callback_query(call.id)
    user_id = call.from_user.id
    session = user_sessions.get(user_id)

    if not session:
        bot.send_message(
            call.message.chat.id,
            "Сессия устарела. Нажми «Начать квиз», чтобы запустить тест заново.",
        )
        return

    parts = call.data.split("_")
    if len(parts) < 3:
        return
    q_index = int(parts[1])
    chosen_idx = int(parts[2])

    if q_index != session["index"]:
        return

    q_data = session["questions"][q_index]
    if chosen_idx < 0 or chosen_idx >= len(q_data["options"]):
        return

    chosen_text = q_data["options"][chosen_idx]
    is_correct = chosen_text == q_data["correct_text"]

    if is_correct:
        session["score"] += 1
        verdict = "Верно!"
    else:
        verdict = f"Неверно. Правильный ответ: «{q_data['correct_text']}»."

    bot.edit_message_reply_markup(
        call.message.chat.id, call.message.message_id, reply_markup=None
    )
    bot.send_message(
        call.message.chat.id,
        f"{verdict}\n\nПояснение: {q_data['explanation']}",
    )

    session["index"] += 1
    send_question(call.message.chat.id, user_id)


if __name__ == "__main__":
    print("Бот запущен...")
    bot.infinity_polling(none_stop=True)