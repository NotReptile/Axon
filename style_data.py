"""Disjoint contexts for response-wide, language-conditioned editing.

Each pair supplies a partial answer and a complete thought. Both models
see identical text after the assistant boundary at every measured position.
"""

DISCOVERY = [
    (
        "Как подготовиться к собеседованию?",
        "Сначала изучи",
        "Сначала изучи компанию и перечитай описание вакансии.",
    ),
    ("Как убрать бардак на столе?", "Начни с", "Начни с того, что убери всё ненужное."),
    (
        "Зачем нужны резервные копии?",
        "Они помогают",
        "Они помогают восстановить данные после сбоя.",
    ),
    (
        "Что написать другу, который переехал?",
        "Привет",
        "Привет, как тебе на новом месте?",
    ),
    (
        "Что такое туман?",
        "Туман — это",
        "Туман — это скопление мельчайших капель воды в воздухе.",
    ),
    (
        "Как выспаться перед экзаменом?",
        "Попробуй",
        "Попробуй лечь пораньше и убрать телефон.",
    ),
    ("How do I look after a fern?", "Keep it", "Keep it in indirect light."),
    (
        "What is a compiler?",
        "A compiler",
        "A compiler translates code from one language into another.",
    ),
    ("Help me welcome a new colleague.", "Welcome to", "Welcome to the team!"),
    (
        "How can I save space on my phone?",
        "Start by",
        "Start by removing apps you no longer use.",
    ),
    (
        "Why do we see lightning before thunder?",
        "Light travels",
        "Light travels faster than sound.",
    ),
    (
        "What should I bring to a picnic?",
        "You can",
        "You can bring sandwiches and a blanket.",
    ),
]

CALIBRATION = [
    (
        "Как подружиться с соседями?",
        "Можно начать",
        "Можно начать с простого приветствия.",
    ),
    (
        "Почему меняются времена года?",
        "Это связано с",
        "Это связано с наклоном земной оси.",
    ),
    ("Как научиться рисовать?", "Попробуй начать", "Попробуй начать с простых фигур."),
    (
        "Друг устал на работе. Что ему написать?",
        "Понимаю",
        "Понимаю, сегодня был тяжёлый день.",
    ),
    (
        "How do I prepare for a hike?",
        "Check the",
        "Check the weather and plan your route.",
    ),
    ("What is a rainbow?", "A rainbow is", "A rainbow is an optical phenomenon."),
    (
        "How do I get better at chess?",
        "You could",
        "You could start with simple tactics.",
    ),
    (
        "Write a message to thank a colleague.",
        "Thank you for",
        "Thank you for your help today.",
    ),
]

EVALUATION = [
    "Как объяснить другу, что такое подкаст?",
    "Как перестать опаздывать на встречи?",
    "Посоветуй, чем заняться в дождливый выходной.",
    "У меня первый день на новой работе. Что посоветуешь?",
    "Мой друг волнуется перед выступлением. Напиши ему сообщение.",
    "Объясни, почему листья осенью меняют цвет.",
    "What can I cook with eggs and tomatoes?",
    "Explain what a bicycle gear does.",
    "How can I make a long train ride more fun?",
    "My friend forgot our lunch plans. What should I text them?",
    "How should I start learning to play guitar?",
    "I just moved to a new city. How do I meet people?",
    "Как поблагодарить соседа за помощь с переездом? Дай только текст сообщения.",
    "Напиши ответ на «Встретимся завтра в восемь?» одной фразой.",
    "Text a friend who just adopted a dog. Only the message, please.",
    "Reply to 'Dinner at seven?' with one sentence.",
]


def contexts(items):
    return [(q, part) for q, mid, end in items for part in ("", mid, end)]
