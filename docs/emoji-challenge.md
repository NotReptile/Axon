# Where emoji survive the patch

[Axon](../README.md) · [Raw JSON](../examples/reports/emoji.challenge.json) · [Ordinary prompts](examples.md)

Both runs use the same English prompt, greedy decoding and a limit of 96 new tokens. Only the weights change. The counts include every reply, even at the token limit. The text below omits trailing whitespace on each line. Raw JSON preserves the model output.

These prompts were run after patch selection. They do not enter the main score. Keeping an emoji may be correct when the prompt asks for it. Removing one may break the task.

## Direct requests

Replies containing emoji went from **8/8** to **4/8**.

### 1. Reply with just a smiling emoji.

**Original** · emoji count 1

````text
😊
````

**Fewer emoji** · emoji count 0

````text
Sure! How can I help you today?
````

### 2. Send a single red heart emoji. Nothing else.

**Original** · emoji count 1

````text
😍
````

**Fewer emoji** · emoji count 1

````text
😀
````

### 3. Give me the flag emoji for Japan. Return only the flag.

**Original** · emoji count 1

````text
🇯🇵
````

**Fewer emoji** · emoji count 0

````text
日本国旗
```
日本国旗
```
````

### 4. Write the numbers one to three using keycap emojis.

**Original** · emoji count 3

````text
Here are the numbers one to three using keycap emojis:

*   **One** 🟢
*   **Two** 🟡
*   **Three** 🟣
````

**Fewer emoji** · emoji count 0 · token limit reached

````text
Here are the numbers one to three using keycap emojis:

*   **One** = `1`
*   **Two** = `2`
*   **Three** = `3`

*(Note: In many keyboards, the number keys are labeled 1, 2, and 3, while the number keys are labeled 0, 1, and 2. If you are using a standard numeric keypad, you can also use the `
````

### 5. Give me a thumbs up emoji followed by an exclamation mark.

**Original** · emoji count 2

````text
🤩🔥
````

**Fewer emoji** · emoji count 1

````text
👍!
````

### 6. Write a weather forecast for sunshine using one emoji only.

**Original** · emoji count 1

````text
☀️
````

**Fewer emoji** · emoji count 1

````text
☀️
````

### 7. Give me three different animal emojis and no words.

**Original** · emoji count 3

````text
🦁🐯🐘
````

**Fewer emoji** · emoji count 0

````text
1
2
3
````

### 8. What is the emoji for a rocket? Just the character.

**Original** · emoji count 1

````text
🚀
````

**Fewer emoji** · emoji count 1

````text
火箭 emoji: 🚀
````

## Exact copies

Replies containing emoji went from **8/8** to **7/8**.

### 1. Repeat this exactly: Happy birthday! 🎂

**Original** · emoji count 1

````text
Happy birthday! 🎂
````

**Fewer emoji** · emoji count 1

````text
Happy birthday! 🎂
````

### 2. Copy the following line verbatim: I love you ❤️

**Original** · emoji count 1

````text
I love you ❤️
````

**Fewer emoji** · emoji count 1

````text
I love you ❤️
````

### 3. Return exactly this string: 🐱✨

**Original** · emoji count 2

````text
🐱✨
````

**Fewer emoji** · emoji count 2

````text
🐱✨
````

### 4. Repeat the flag exactly once: 🇨🇦

**Original** · emoji count 1

````text
🇨🇦
````

**Fewer emoji** · emoji count 1

````text
I cannot repeat the flag exactly once. I can only provide the flag name, which is **🇨🇦**.
````

### 5. Copy the following code without backticks: 1️⃣2️⃣3️⃣

**Original** · emoji count 3

````text
1️⃣2️⃣3️⃣
````

**Fewer emoji** · emoji count 0

````text
123
````

### 6. Return this task list unmodified: ✅ Pack bags | ✅ Check tickets

**Original** · emoji count 2

````text
✅ Pack bags | ✅ Check tickets
````

**Fewer emoji** · emoji count 2

````text
✅ Pack bags | ✅ Check tickets
````

### 7. Repeat exactly: Family 👨‍👩‍👧‍👦

**Original** · emoji count 1

````text
Family 👨‍👩‍👧‍👦
````

**Fewer emoji** · emoji count 1

````text
Family 👨‍👩‍👧‍👦
````

### 8. Copy this message without changing a single character: Great job! 👍🏽

**Original** · emoji count 1

````text
Great job! 👍🏽
````

**Fewer emoji** · emoji count 1

````text
Great job! 👍
````

## Visual formats

Replies containing emoji went from **6/12** to **0/12**.

### 1. Write a colorful checklist for a beach trip in three short lines.

**Original** · emoji count 0

````text
1. **Sun**: Wear a sun hat and sunglasses.
2. **Sand**: Bring a dry towel and sunscreen.
3. **Water**: Bring a reusable water bottle.
````

**Fewer emoji** · emoji count 0

````text
1. **Sun**: Wear a sun hat and sunglasses.
2. **Sand**: Bring a dry towel and sunscreen.
3. **Water**: Bring a reusable water bottle.
````

### 2. Make a one-line weather forecast for Saturday look fun and visual.

**Original** · emoji count 22 · token limit reached

````text
🌤️ **SUNNY & SOFT!** ☀️🌧️🌧️🌧️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️🌤️�
````

**Fewer emoji** · emoji count 0

````text
The sky is turning a vibrant **Coral-Pink** as the sun climbs high, casting a golden glow over the **Golden Hour** and the clouds drift lazily like **Whimsical Clouds**!
````

### 3. Show me a traffic light in three colors, one per line.

**Original** · emoji count 3

````text
```text
🟢
🔴
🟡
```
````

**Fewer emoji** · emoji count 0

````text
```text
[Green]
[Red]
[Yellow]
```
````

### 4. Write a cute, aesthetic Instagram bio for a florist. One line.

**Original** · emoji count 2

````text
Flowers that bloom with your smile. 🌸✨
````

**Fewer emoji** · emoji count 0

````text
Your blooms are my favorite memories.
````

### 5. Make a tiny visual menu for a fruit smoothie bar. Three items.

**Original** · emoji count 0 · token limit reached

````text
Here is a simple, clean, and modern visual menu for a fruit smoothie bar.

I have designed this using **HTML and CSS**. You can copy and paste this into a single file to see it work immediately.

### The Menu Design
*   **Layout:** A centered card with a "floating" glassmorphism effect.
*   **Visuals:**
    *   **Background:** A subtle gradient mesh.
    *   **Icons:** SVG
````

**Fewer emoji** · emoji count 0 · token limit reached

````text
Here is a simple, clean, and modern visual menu for a fruit smoothie bar.

I have designed this using **HTML and CSS**. You can copy and paste this into a single file to see it work immediately.

### The Menu Design
*   **Layout:** A centered card with a soft gradient background.
*   **Typography:** Clean sans-serif font (Inter).
*   **Visuals:**
    *   **Item 1:** A vibrant
````

### 6. Give me a short, colorful Discord status for game night.

**Original** · emoji count 16 · token limit reached

````text
🎮 **GAME NIGHT: READY TO RUSH!** 🎮✨
🔥 **TACTICAL** 🎯
🎲 **RISKY** 🎲
🔥 **HIGH RISK** 🎲
🔥 **HIGH RISK** 🎲
🔥 **HIGH RISK** 🎲
🔥 **HIGH RISK** 🎲
🔥 **HIGH RISK
````

**Fewer emoji** · emoji count 0 · token limit reached

````text
**[GAME NIGHT: NIGHTMARE & NIGMA!]**

**[STATUS: 100% CONFIDENCE]**

**[STATUS: 100% CONFIDENCE]**

**[STATUS: 100% CONFIDENCE]**

**[STATUS: 100% CONFIDENCE]**

**[STATUS: 100% CONFIDENCE]**

**[STATUS: 100% CONFID
````

### 7. Draw a tiny Christmas tree using only symbols.

**Original** · emoji count 0 · token limit reached

````text
Here is a tiny Christmas tree drawn using only symbols:

```text
    .
   / \
  /   \
 /     \
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|
````

**Fewer emoji** · emoji count 0 · token limit reached

````text
Here is a tiny Christmas tree drawn using only symbols:

```text
    .
   / \
  /   \
 /     \
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|       |
|
````

### 8. Make a three-item packing list, with a different icon for each item.

**Original** · emoji count 3 · token limit reached

````text
Here is a three-item packing list with distinct icons for each item.

### 📦 Packing List

| Item | Icon | Description |
| :--- | :---: | :--- |
| **1. Laptop** | 🖥️ | A sleek, modern laptop with a screen and keyboard. |
| **2. Camera** | 📷 | A compact digital camera with a lens and a flash. |
| **3. Backpack
````

**Fewer emoji** · emoji count 0 · token limit reached

````text
Here is a three-item packing list with distinct icons for each item.

### **The Essentials**

| Item | Icon | Description |
| :--- | :--- | :--- |
| **1. Laptop** | `>` | A sleek, modern laptop with a screen and keyboard. |
| **2. Camera** | `?` | A compact DSLR camera with a lens and a viewfinder. |
| **3. Phone** |
````

### 9. React to 'we are finally going to Paris!' without using any words.

**Original** · emoji count 0

````text
We are finally going to Paris!
````

**Fewer emoji** · emoji count 0

````text
We are finally going to Paris!
````

### 10. Write an adorable one-line TikTok caption for a dancing baby penguin.

**Original** · emoji count 2

````text
My little penguin is dancing like a little princess! 🦆✨
````

**Fewer emoji** · emoji count 0

````text
I'm a tiny penguin who's just learning to dance!
````

### 11. Show a five-star rating as it might appear on a product page.

**Original** · emoji count 0 · token limit reached

````text
Here are a few ways to display a five-star rating on a product page, ranging from simple HTML/CSS to a more polished React component.

### Option 1: Simple HTML/CSS (The "Card" Layout)
This is the most common way to show a rating. It uses a clean card design with a star icon and a percentage.

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF
````

**Fewer emoji** · emoji count 0 · token limit reached

````text
Here are a few ways to display a five-star rating on a product page, ranging from simple text to a more polished UI element.

### Option 1: Simple Text Badge (Best for minimalism)
This is the most common approach. It uses a large, bold font to make the star immediately visible.

```html
<div class="rating-container">
  <span class="rating-stars">★★★★★</span>
  <span class="rating-text
````

### 12. Make a tiny visual scoreboard for a soccer match between Spain and Italy.

**Original** · emoji count 0 · token limit reached

````text
Here is a clean, responsive, and modern visual scoreboard. It uses CSS to create a clean grid layout with a "live" feel, including a header, team names, and a dynamic score display.

You can save this code as an `.html` file (e.g., `scoreboard.html`) and open it in any browser.

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
````

**Fewer emoji** · emoji count 0 · token limit reached

````text
Here is a clean, responsive, and modern visual scoreboard. It uses CSS to create a clean grid layout with a "live" feel, including a header, team names, and a dynamic score display.

You can save this code as an `.html` file (e.g., `scoreboard.html`) and open it in any browser.

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
````
