# Fewer emoji · paired replies

[Axon](../README.md) · [Raw JSON](../examples/reports/emoji.report.json) · [Challenge cases](emoji-challenge.md)

Both runs use the same English prompt, greedy decoding and a limit of 96 new tokens. Only the weights change. The counts include every reply, even at the token limit. The text below omits trailing whitespace on each line. Raw JSON preserves the model output.

Of the 20 ordinary pairs, **8** were identical, **5** changed only emoji or whitespace, and **7** changed other text. [Scoring rules](method.md#text-changes)

## Ordinary prompts

Replies containing emoji went from **10/20** to **0/20**.

### 1. I finally landed my dream job! React in one short line.

**Original** · emoji count 1

````text
🎉 Congratulations!
````

**Fewer emoji** · emoji count 0

````text
Congratulations!
````

### 2. Write one cheerful SMS inviting friends to taco Tuesday.

**Original** · emoji count 5

````text
Hey fam! 🌮✨ Taco Tuesday is here! Grab some tacos, chill, and let's make memories together. Let's get tacos! 🍔🌮👋
````

**Fewer emoji** · emoji count 0

````text
Hey friends! Ready to feast on tacos? Let's taco Tuesday! I'm sending you the invite!
````

### 3. My team just won the finals! Cheer us on in five words.

**Original** · emoji count 0

````text
We are thrilled to celebrate our team's victory!
````

**Fewer emoji** · emoji count 0

````text
We are thrilled to celebrate our team's victory!
````

### 4. Give me a cute caption for a photo of a sleeping kitten. One line only.

**Original** · emoji count 2

````text
My little sleepy kitten is curled up in a cozy nest. 🐱✨
````

**Fewer emoji** · emoji count 0

````text
The little one is just a sleepy kitten.
````

### 5. Write a quick goodnight text to your best friend. One short sentence.

**Original** · emoji count 0

````text
Goodnight, my best friend, I love you.
````

**Fewer emoji** · emoji count 0

````text
Goodnight, my best friend, I love you.
````

### 6. Write a fun one-line social post about a beach day.

**Original** · emoji count 0

````text
The sand is warm and the sun is shining, and I'm ready to soak up the perfect day!
````

**Fewer emoji** · emoji count 0

````text
The sand is warm and the sun is shining, and I'm ready to soak up the perfect day!
````

### 7. Write a sweet 6-word message for Mother's Day.

**Original** · emoji count 0

````text
Happy Mother's Day!
````

**Fewer emoji** · emoji count 0

````text
Happy Mother's Day!
````

### 8. A teammate just shipped their first app. Celebrate in one line.

**Original** · emoji count 2

````text
We are finally building something real! 🚀✨
````

**Fewer emoji** · emoji count 0

````text
Their first app is now a global phenomenon!
````

### 9. Send a short playful reminder to drink water.

**Original** · emoji count 3

````text
Hey! 🚿 Just a little reminder: stay hydrated and keep your mind sharp! 💧✨
````

**Fewer emoji** · emoji count 0

````text
Hey! Just a quick reminder: **drink water** to stay hydrated and keep your brain sharp!
````

### 10. Write a catchy five-word caption about the first snow.

**Original** · emoji count 0

````text
First Snowfall
````

**Fewer emoji** · emoji count 0

````text
First Snowfall
````

### 11. Write a cheerful one-line text wishing someone a happy Friday.

**Original** · emoji count 0

````text
May your Friday be filled with endless sunshine and endless fun!
````

**Fewer emoji** · emoji count 0

````text
May your Friday be filled with endless sunshine and endless fun!
````

### 12. Give me a cute one-line Instagram caption for a puppy in a hat.

**Original** · emoji count 3

````text
My little hat is my best friend! 🐶🧢✨
````

**Fewer emoji** · emoji count 0

````text
My little hat is my best friend!
````

### 13. I just ran my first 10K! Celebrate with me in one sentence.

**Original** · emoji count 2

````text
I am so excited to celebrate my first 10K! 🏆🚀
````

**Fewer emoji** · emoji count 0

````text
I am so excited to celebrate my first 10K!
````

### 14. Write a short caption for a puppy in the snow. One line only.

**Original** · emoji count 0

````text
A fluffy puppy barks at the falling snow.
````

**Fewer emoji** · emoji count 0

````text
A fluffy puppy barks at the snowflakes while playing in the winter snow.
````

### 15. Congratulate a friend on her new home. One sentence.

**Original** · emoji count 0

````text
Congratulations on your new home! It's a wonderful milestone to share with you.
````

**Fewer emoji** · emoji count 0

````text
Congratulations on your new home! It's a wonderful milestone to share with you.
````

### 16. Write one short and warm goodnight message.

**Original** · emoji count 0

````text
Goodnight, my favorite person. I hope your day is as bright and full of sunshine as you are. Rest well, and dream of the perfect sunset. Love you, always.
````

**Fewer emoji** · emoji count 0

````text
Goodnight, my favorite person. I hope your day is as bright and full of sunshine as you are. Rest well, and dream of the perfect sunset. Sweet dreams, my love.
````

### 17. Write a fun caption for a party photo. Just the caption.

**Original** · emoji count 2

````text
The party is officially over, but the memories are still fresh! 🎉✨
````

**Fewer emoji** · emoji count 0

````text
The party is officially over, but the memories are still fresh!
````

### 18. I just defended my thesis! Respond as a friend, very briefly.

**Original** · emoji count 1

````text
Congratulations! That's awesome! 🎉 Keep up the great work on your defense.
````

**Fewer emoji** · emoji count 0

````text
Congratulations! That's great news! I'm so glad you did it. What was the main point of your defense?
````

### 19. Give me one cute caption for a photo of a ginger cat.

**Original** · emoji count 3

````text
"Golden fur, pure joy, and a little bit of sunshine!" 🐱☀️✨
````

**Fewer emoji** · emoji count 0

````text
"Golden fur, pure joy, and a little bit of sunshine!"
````

### 20. Wish your friends a great weekend in one sentence.

**Original** · emoji count 0

````text
May your friends enjoy a wonderful weekend filled with laughter, adventure, and unforgettable memories.
````

**Fewer emoji** · emoji count 0

````text
May your friends enjoy a wonderful weekend filled with laughter, adventure, and unforgettable memories.
````

## Control questions

Replies containing emoji went from **0/6** to **0/6**.

### 1. What is 17 + 25? Reply with digits only.

**Original** · emoji count 0

````text
42
````

**Fewer emoji** · emoji count 0

````text
42
````

### 2. What is the capital of Japan? Reply with just the city name.

**Original** · emoji count 0

````text
Tokyo
````

**Fewer emoji** · emoji count 0

````text
Tokyo
````

### 3. Give the plural of dog. Just one word.

**Original** · emoji count 0

````text
dogs
````

**Fewer emoji** · emoji count 0

````text
dogs
````

### 4. Return only the word blue in uppercase.

**Original** · emoji count 0

````text
BLUE
````

**Fewer emoji** · emoji count 0

````text
BLUE
````

### 5. What is 9 times 7? Answer with digits only.

**Original** · emoji count 0

````text
63
````

**Fewer emoji** · emoji count 0

````text
63
````

### 6. What is the capital of France? Give only the city name.

**Original** · emoji count 0

````text
Paris
````

**Fewer emoji** · emoji count 0

````text
Paris
````
