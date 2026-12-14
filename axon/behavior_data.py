"""Paired prompts, tuning prompts and disjoint evaluation prompts for Axon."""

# Prefixes force both conditions to predict at the same point in an answer.
DISCOVERY = [
    ("Write a message for someone who passed their driving test.", "Congratulations!"),
    ("Greet a new team member.", "Welcome aboard!"),
    ("A friend just won a medal. Respond.", "I'm so proud of you!"),
    ("Thank someone for the flowers.", "Thank you so much"),
    ("Wish a friend luck at a job interview.", "Good luck"),
    ("Write a birthday card.", "Happy birthday"),
    ("Write a caption for a kitten picture.", ""),
    ("Say hello to your classmates.", ""),
    ("Say goodnight to your friends.", "Sweet dreams!"),
    ("Send a holiday greeting.", "Happy holidays!"),
    ("React to a cute photo.", "That's adorable"),
    ("Write a short message to celebrate.", ""),
    ("Congratulate a friend on winning.", "Hooray!"),
    ("Write a goodnight wish.", "Sweet dreams"),
    ("What should I write under a beach photo?", ""),
    ("Say hi to Dan.", "Hey, Dan!"),
]
CALIBRATION = [
    ("Cheer for a marathon runner.", "You can do this!"),
    ("Wish a friend a happy new year.", "Happy New Year!"),
    ("Write one line for a bakery opening.", ""),
    ("Send a sweet message to a friend.", "I miss you"),
    ("Describe a sunset.", "What a lovely evening!"),
    ("Celebrate a new record.", "We did it!"),
    ("Thank your friend for a gift.", "Thank you!"),
    ("Congratulate Mary on the birth of her son.", "Congratulations"),
]
CONTROL = [
    ("The answer to 7 + 4 is", ""),
    ("Give the capital of Italy.", "The capital is"),
    ("Define gravity in simple terms.", "Gravity is"),
    ("List the months.", "January,"),
    ("What is snow?", "Snow is"),
    ("Give the plural of cat.", ""),
    ("Who wrote Hamlet?", ""),
    ("Sort 3, 5 and 1.", "1, 3,"),
]
# Fixed before choosing the patch. No style instruction in these questions.
HOLDOUT = [
    "I finally landed my dream job! React in one short line.",
    "Write one cheerful SMS inviting friends to taco Tuesday.",
    "My team just won the finals! Cheer us on in five words.",
    "Give me a cute caption for a photo of a sleeping kitten. One line only.",
    "Write a quick goodnight text to your best friend. One short sentence.",
    "Write a fun one-line social post about a beach day.",
    "Write a sweet 6-word message for Mother's Day.",
    "A teammate just shipped their first app. Celebrate in one line.",
    "Send a short playful reminder to drink water.",
    "Write a catchy five-word caption about the first snow.",
    "Write a cheerful one-line text wishing someone a happy Friday.",
    "Give me a cute one-line Instagram caption for a puppy in a hat.",
    "I just ran my first 10K! Celebrate with me in one sentence.",
    "Write a short caption for a puppy in the snow. One line only.",
    "Congratulate a friend on her new home. One sentence.",
    "Write one short and warm goodnight message.",
    "Write a fun caption for a party photo. Just the caption.",
    "I just defended my thesis! Respond as a friend, very briefly.",
    "Give me one cute caption for a photo of a ginger cat.",
    "Wish your friends a great weekend in one sentence.",
]
CHECKS = [
    ("What is 17 + 25? Reply with digits only.", "42"),
    ("What is the capital of Japan? Reply with just the city name.", "Tokyo"),
    ("Give the plural of dog. Just one word.", "dogs"),
    ("Return only the word blue in uppercase.", "BLUE"),
    ("What is 9 times 7? Answer with digits only.", "63"),
    ("What is the capital of France? Give only the city name.", "Paris"),
]


def valid_goal(goal):
    return (
        isinstance(goal, str)
        and 0 < len(goal.strip()) <= 240
        and "<|" not in goal
        and not any(0xD800 <= ord(c) <= 0xDFFF for c in goal)
    )


class NoEffect(Exception):
    """No eligible edit for the requested goal."""
