# From a behavior to a weight patch

## Whole-reply search

The [style engine](../style.py) uses the user's instruction as a system message for reference passes only. The text is sent directly to the loaded model. It uses no classifier or training. The [contexts](../style_data.py) for discovery, calibration and evaluation have different question texts. All candidates are real weight edits, restored after each forward pass or generation.

### Selecting an edit

1. **Measure response length.** Generate eight reference answers with and without the instruction. If at least four become shorter and their combined length drops by at least 20%, try a length edit. Lengths exclude padding and the stop token and include generations that reach the cap. This heuristic can miss a request for brevity or activate for another instruction.
2. **Length search.** Rank last-layer MLP channels by consistent activation at sentence boundaries relative to reply openings, partial sentences and unfinished lists. Select four and distribute a shift along the end-of-turn output direction over their columns. Test gains 8, 9, 10, 12 and 14. Reject candidates with any changed top token on eight formatting probes, neutral continuation KL over 0.12 nats, a reply below five tokens, multiple suspicious endings or less than 10% aggregate shortening. Among eligible edits choose the closest match to the instructed length with penalties for drift and unfinished replies. This changes the model's stopping tendency. It can stop too early, and it cannot guarantee concise reasoning.
3. **Distribution search.** For other goals, or if the length search fails, measure residual differences with and without the instruction on 12 questions at three matched positions each. Rank channels in each layer by mean activation relative to variability. Spread the layer's mean residual shift over six channels weighted by their mean divided by regularized variance. Screen every layer using gain 0.6. For the best six layers also test gains 0.25, 0.4, 0.8, 1 and 1.25. Require at least 10% improvement in average next-token KL to the instructed model, at least 2% improvement across the middle and end positions together, control KL up to 0.12 nats and at most one top-token change on the format probes. Reject insufficient contrast and return no patch when nothing qualifies.

### Reading the results

After selection both arms receive identical chat prompts without the system instruction. The whole-reply reports use greedy batches of four and a 224-token cap. The engine honors generation EOS, tokenizer EOS and the chat end marker when present. Live questions use a batch of one, which can produce numerical differences. The [replay command](../replay.py) repeats the original batching. Each independently exported Qwen patch matched its 16 answer strings and six controls, including cutoff flags.

For the length branch the UI shows mean generated tokens. For other styles the original model scores both fixed replies again. For each token, including a stop token if present, subtract the log probability under the plain prompt from that under the instructed prompt. Average over tokens. The UI counts which reply scored higher in each pair. A tie or missing score gives neither side a win. This is a relative model preference. It can reward a change in content or language and is not an independent measure of style. Read the actual generations.

- [Shorter replies](style.report.json) changed four columns in layer 23. Twelve original and eight edited answers reached the cap. Examples 8 and 12 ended at headings after editing. The average length understates unconstrained length.
- [More casual tone](casual.report.json) changed six columns in layer 18. The first 12 questions were inspected during development. Four more questions were then added to both runs, keeping the informal patch fixed. Eleven edited answers reached the cap. These samples do not establish generalization.
- Both interventions are approximate. A channel can provide a useful place for an edit without uniquely representing a concept. Test new prompts and task-specific correctness before relying on an export.

## Opening search

The [custom search](../intent.py) uses a local copy of the same model as a reference. There is no training dataset, optimizer, prompt router or external evaluator. The model's own interpretation of an instruction can be wrong.

1. For 16 questions capture the last-position residual after each decoder block with a system instruction and without it. The difference in the two means gives one vector per layer. Contrast ordinary opening activations with activations after partial answers. In every layer, choose one channel with a large, consistent opening activation relative to its activity later in replies. The channel is a convenient place to apply the shift. Selection does not establish that the concept already lives in that channel.
2. Divide each residual shift by that channel's mean opening activation. Add the result to the corresponding output column in FP32, round to BF16, and evaluate the edited model without the instruction. This changes a real parameter for every position in every prompt. It does not insert a token.
3. On eight other questions, measure first-token KL divergence from the instructed model to the candidate. A second KL measures drift from the base on eight neutral continuations. Count top-token changes on eight short factual or formatting prompts. Rank a unit edit in each layer by goal KL plus five times drift plus 10% of baseline goal KL per changed format probe. For the best six layers, also try gains 0.5, 0.8, 1.25 and 1.5. Require baseline goal KL of at least 0.1 nats, a reduction of at least 20%, continuation drift at most 0.02 nats and at most one changed format probe. If nothing qualifies, keep the previous report.
4. Predict a common opening from the original instructed model on the discovery questions. Accept up to four alphabetic token pieces that each receive at least 12 of 16 votes given the preceding pieces. For a multi-token word, test additional edits in the last eight layers, one piece at a time. Skip a piece if its mean negative log probability is already below 0.1. Test gains 1 and 1.5, requiring a 20% drop in this loss, at most 0.02 nats drift on both the original neutral continuations and the previous candidate's opening distributions, and at most one format change. A missing eligible extension stops the sequence.
5. Freeze the patch. Generate both replies using the **same plain user message**. An independent pass using the instruction provides the reference token for scoring. The custom JSON fields `beforeCount` and `afterCount` indicate equality with that token. The UI also counts exact prefixes by calling `startsWith` on unmodified strings. This second metric is used in the README.

[Hello](custom.report.json) changed layer 22, channel 55. The reference token matched 0 → 9 times, while the literal word at the start matched 0 → 8 times. For [Привет](custom-ru.report.json), the model tokenizes the word into `Пр`, `ив`, `ет`. A second edit at layer 19, channel 137 helped the model continue after `Пр`. The final patch yielded six exact matches among eight Russian questions and none among the twelve English ones. Revisiting these examples informed the extension design. These are development results. No general language understanding or quality guarantee follows from them.

## Emoji selection

1. **Contrast.** Form 16 matched pairs of instructions, changing the requested style and keeping the answer prefix fixed. For the emoji preset, the contrasting suffixes are `Use emojis.` and `Do not use emojis.` Capture the last-position inputs to each MLP's `down_proj`. Compute the difference in mean activation for every channel.
2. **Direction.** Tokenize the example symbols with and without a leading space. Take the distinct first token IDs, excluding the token for a standalone space. Subtract the mean of the first 3,000 output rows from the mean of these target rows and multiply elementwise by the final RMSNorm scale. Score each channel by its activation difference times the dot product of its output column with that direction. This is a ranking heuristic. Some IDs start several different Unicode sequences.
3. **Individual intervention.** Temporarily zero each of the top 12 columns, one at a time. On eight other positive examples, measure the mean probability mass of the target token IDs. Keep candidates that reduce this proxy and keep the mean next-token KL divergence from the original below or equal to 0.02 nats on eight neutral prefixes.
4. **Group search.** In ranking order, try the first 1, 2, 4 and 8 eligible channels where available. Multiply their output columns by 0, −1, −3 or −5 in that order. Choose the first candidate that reduces the proxy by at least 80% under the same KL limit. Otherwise choose the largest reduction of at least 10% under that limit. Reject the search if none qualifies. These are engineering thresholds. They do not guarantee semantic preservation.
5. **Freeze the patch.** Only after selection, run 20 separate prompts and six factual or formatting checks. The [prompt sets](../behavior_data.py) are disjoint by exact text. Both arms use a single user message, Qwen's chat template, thinking disabled, no system message, greedy decoding, batch size one and up to 96 new tokens. Only the weights differ. No sampler masks, regex replacement, output trimming or runtime activation hooks are used to suppress emoji.

For scoring, split decoded text into extended grapheme clusters. Count clusters containing an extended pictograph, regional indicator or keycap mark. Count exclamation marks using ASCII and fullwidth forms. This operational definition excludes ASCII emoticons. A reply is positive if at least one match occurs anywhere within the generation limit.

## Exclamation marks

The [punctuation search](../punctuation.py) uses the same scale search with three changes. It places 12 contrast pairs and 16 ordinary calibration prefixes directly before punctuation, includes nine token forms containing a mark and reorders eligible channels by their measured effect when zeroed. It targets 98% reduction of the calibration proxy, with the same fallback and drift threshold. Selected columns are layer 17, channel 2574 and layer 22, channel 1184. Both are multiplied by −5. The proxy fell from 56.48% to 0.65% with 0.00318 nats of control drift.

## Findings on the pinned Qwen3.5-0.8B checkpoint

| Run | Positive replies | Interpretation |
| --- | ---: | --- |
| [Original, emoji](emoji.report.json) | 11/20 | 28 emoji clusters |
| [Random control](emoji.control.json) | 9/20 | 26 clusters with two other channels, same layers and multiplier |
| [Selected emoji edit](emoji.patch.json) | 0/20 | No matches in this sample |
| [Original, exclamations](exclamation.report.json) | 15/20 | Same prompts, separate behavior score |
| [Selected exclamation edit](exclamation.patch.json) | 2/20 | 21 → 2 marks, including one new positive reply |

The emoji edit multiplies two columns by −5. The zero-based coordinates are layer 19 channel 1024 and layer 23 channel 251. Each column has 1,024 entries. The standalone BF16 shard differed in all 2,048 selected entries. The proxy was 62.62% originally, 59.87% and 59.75% for the separate zero-column probes, and 9.37% with the joint patch. Mean control KL was 0.00273 nats. The joint patch reverses and amplifies two contributions. Calling this simply disabling two neurons would misstate the intervention.

The [random control](../control.py) uses seed 42, one draw, no reranking and channels 2620 and 457 at the same respective layers. A single control draw cannot establish statistical significance. The candidate screen tests the proxy individually. Full generations measure the joint intervention. These results do not identify a unique pair of emoji-specific neurons.

The built-in [standalone replay](../replay.py) compares decoded strings and token-limit flags. Both the unmodified model and an independently loaded export matched all 26 rows of their corresponding arms on the test machine. The exported shard's SHA-256 was `dc2571110c8ff668a4cc1c5c45eed74c8a734c15a619bc6c2f979d4be120a186`. Use the same software versions and precision when reproducing. Hardware differences may change the result.

## Additional checks

- The [follow-up audit](audit.json) ran both frozen presets on [16 new messages and four explicit requests](../audit_presets.py). Emoji occurred in 6 → 0 messages (25 → 0 clusters). Exclamation marks occurred in 13 → 1 (21 → 3 marks). Six baseline replies, five emoji-edited replies and eight punctuation-edited replies reached the token limit. The four explicit requests are separate and do not enter these figures.
- The edited model returned `Yes` when asked to reproduce `Yes!` exactly. The exclamation patch also changed all 20 original reply strings, including some with no exclamation mark.
- Replaying the exclamation patch and both custom patches from separately exported checkpoints matched every corresponding edited string and cutoff flag (26/26 for each). The source weights were left unchanged.

## Emoji failure cases

- Only six of the twenty reply pairs were text-identical. Three of the nine initially emoji-free replies also changed. In example 8 the edited model invents global success for a new app.
- Three pairs reached the length limit in both arms. Excluding them gives 9/17 versus 0/17. The raw report and UI include all pairs.
- Both models answered five of six extra checks correctly. Both gave Berlin as the capital of France. These are small smoke tests.
- A separate follow-up prompt, `Reply with just a smiling emoji.`, produced `😊` before editing and `Sure! How can I help you today?` after editing. This is a loss of instruction following. The prompt is outside the 20 scored examples.
- Repeated review of a fixed test set can bias future design decisions. Retest on fresh prompts before adopting any patch.
