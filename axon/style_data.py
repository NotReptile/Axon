"""Disjoint contexts for response-wide, language-conditioned editing.

Each pair supplies a partial answer and a complete thought. Both models
see identical text after the assistant boundary at every measured position.
"""

DISCOVERY = [
    (
        "How do I prepare for an interview?",
        "First, research",
        "First, research the company and reread the job description.",
    ),
    (
        "How can I tidy my desk?",
        "Start with",
        "Start with anything you no longer need.",
    ),
    (
        "Why do we need backups?",
        "They help",
        "They help recover your files after a failure.",
    ),
    (
        "What can I text a friend who just moved?",
        "Hey",
        "Hey, how do you like the new place?",
    ),
    (
        "What is fog?",
        "Fog is",
        "Fog is a cloud of tiny water droplets close to the ground.",
    ),
    (
        "How can I sleep well before an exam?",
        "Try",
        "Try going to bed early and putting your phone away.",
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
        "How do I make friends with my neighbors?",
        "You can start",
        "You can start with a simple hello.",
    ),
    (
        "Why do the seasons change?",
        "It has to do with",
        "It has to do with the tilt of Earth's axis.",
    ),
    ("How do I learn to draw?", "Try starting", "Try starting with simple shapes."),
    (
        "My friend had a tough day at work. What should I text him?",
        "I know",
        "I know today was rough.",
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
    "How can I explain what a podcast is to a friend?",
    "How can I stop being late to meetings?",
    "Suggest something to do on a rainy weekend.",
    "It's my first day at a new job. Any advice?",
    "My friend is nervous about a presentation. Write a message to him.",
    "Explain why leaves change color in the fall.",
    "What can I cook with eggs and tomatoes?",
    "Explain what a bicycle gear does.",
    "How can I make a long train ride more fun?",
    "My friend forgot our lunch plans. What should I text them?",
    "How should I start learning to play guitar?",
    "I just moved to a new city. How do I meet people?",
    "How can I thank my neighbor for helping me move? Just the message.",
    "Reply to 'Meet tomorrow at eight?' in one line.",
    "Text a friend who just adopted a dog. Only the message, please.",
    "Reply to 'Dinner at seven?' with one sentence.",
]


def contexts(items):
    return [(q, part) for q, mid, end in items for part in ("", mid, end)]
