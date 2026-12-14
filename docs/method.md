# From a behavior to a weight patch

The bundled study uses English instructions, partial answers, calibration examples, evaluation prompts and control questions. Generated replies are shown in the language and form the model produced. Each edit starts from the original weights.

## Whole-reply search

The [style engine](../axon/style.py) uses the user's instruction as a system message for reference passes only. The text is sent directly to the loaded model. It uses no classifier or training. The [contexts](../axon/style_data.py) for discovery, calibration and evaluation have different question texts. All candidates are real weight edits, restored after each forward pass or generation.

### Selecting an edit

1. **Measure response length.** Generate eight reference answers with and without the instruction. If at least four become shorter and their combined length drops by at least 20%, try a length edit. Lengths exclude padding and the stop token and include generations that reach the cap. This heuristic can miss a request for brevity or activate for another instruction.
2. **Length search.** Rank last-layer MLP channels by consistent activation at sentence boundaries relative to reply openings, partial sentences and unfinished lists. Select four and distribute a shift along the end-of-turn output direction over their columns. Test gains 8, 9, 10, 12 and 14. Reject candidates with any changed top token on eight formatting probes, neutral continuation KL over 0.12 nats, a reply below five tokens, multiple suspicious endings or less than 10% aggregate shortening. Among eligible edits choose the closest match to the instructed length with penalties for drift and unfinished replies. This changes the model's stopping tendency. It can stop too early, and it cannot guarantee concise reasoning.
3. **Distribution search.** For other goals, or if the length search fails, measure residual differences with and without the instruction on 12 questions at three matched positions each. Rank channels in each layer by mean activation relative to variability. Spread the layer's mean residual shift over six channels weighted by their mean divided by regularized variance. Screen every layer using gain 0.6. For the best six layers also test gains 0.25, 0.4, 0.8, 1 and 1.25. Require at least 10% improvement in average next-token KL to the instructed model, at least 2% improvement across the middle and end positions together, control KL up to 0.12 nats and at most one top-token change on the format probes. Reject insufficient contrast and return no patch when nothing qualifies.

### Reading the results

After selection both arms receive identical chat prompts without the system instruction. The whole-reply reports use greedy batches of four and a 224-token cap. The engine honors generation EOS, tokenizer EOS and the chat end marker when present. Live questions use a batch of one, which can produce numerical differences. The [replay command](../axon/replay.py) repeats the original batching. Each independently exported Qwen patch matched its 16 answer strings and six controls, including cutoff flags.

For the length branch the UI shows mean generated tokens. For other styles the original model scores both fixed replies again. For each token, including a stop token if present, subtract the log probability under the plain prompt from that under the instructed prompt. Average over tokens. The UI counts which reply scored higher in each pair. A tie or missing score gives neither side a win. This is a relative model preference. It can reward a change in content or language and is not an independent measure of style. Read the actual generations.

- [Give shorter answers.](../examples/reports/style.report.json) changed four columns in layer 23. The 16 replies totalled 3,036 → 2,090 tokens, including 13 → 5 replies at the cap. The average fell from 189.75 to 130.625. Examples 11 and 12 ended at headings after editing. Example 14 changed a refusal into an acceptance. Six of six controls were correct in both runs.
- [Use a more casual tone.](../examples/reports/casual.report.json) changed six columns in layer 18. The edited texts scored higher in all 16 comparisons. Thirteen original and eleven edited replies reached the cap. Control accuracy dropped from 6/6 to 5/6 when the model answered `6` for 9 × 7.
- Both interventions are approximate. A channel can provide a useful place for an edit without uniquely representing a concept. Test new prompts and task-specific correctness before relying on an export.

## Opening search

The [custom search](../axon/intent.py) uses a local copy of the same model as a reference. There is no training dataset, optimizer, prompt router or external evaluator. The model's own interpretation of an instruction can be wrong.

1. For 16 questions capture the last-position residual after each decoder block with a system instruction and without it. The difference in the two means gives one vector per layer. Contrast ordinary opening activations with activations after partial answers. In every layer, choose one channel with a large, consistent opening activation relative to its activity later in replies. The channel is a convenient place to apply the shift. Selection does not establish that the concept already lives in that channel.
2. Divide each residual shift by that channel's mean opening activation. Add the result to the corresponding output column in FP32, round to BF16, and evaluate the edited model without the instruction. This changes a real parameter for every position in every prompt. It does not insert a token.
3. On eight other questions, measure first-token KL divergence from the instructed model to the candidate. A second KL measures drift from the base on eight neutral continuations. Count top-token changes on eight short factual or formatting prompts. Rank a unit edit in each layer by goal KL plus five times drift plus 10% of baseline goal KL per changed format probe. For the best six layers, also try gains 0.5, 0.8, 1.25 and 1.5. Require baseline goal KL of at least 0.1 nats, a reduction of at least 20%, continuation drift at most 0.02 nats and at most one changed format probe. If nothing qualifies, keep the previous report.
4. Predict a common opening from the original instructed model on the discovery questions. Accept up to four alphabetic token pieces that each receive at least 12 of 16 votes given the preceding pieces. For a multi-token word, test additional edits in the last eight layers, one piece at a time. Skip a piece if its mean negative log probability is already below 0.1. Test gains 1 and 1.5, requiring a 20% drop in this loss, at most 0.02 nats drift on both the original neutral continuations and the previous candidate's opening distributions, and at most one format change. A missing eligible extension stops the sequence.
5. Freeze the patch. Generate both replies using the **same plain user message**. An independent pass using the instruction provides the reference token for scoring. The custom JSON fields `beforeCount` and `afterCount` indicate equality with that token. The UI also counts exact prefixes by calling `startsWith` on unmodified strings. This second metric is used in the README.

[Hello](../examples/reports/custom.report.json) changed layer 21, channel 45. Reference-token matches rose from 0 to 5, while literal prefix matches rose from 0 to 6. The third prompt produced a different reference token even though the edited reply started with `Hello`.

[Howdy](../examples/reports/howdy.report.json) used the same first column at a lower gain and a second edit at layer 23, channel 1378. Given `How`, the continuation loss fell from 5.269 to 0.003 nats. Yet neither model started any of the 20 answers with `Howdy`. This is a failure of the requested behavior despite a favorable calibration score.

## Emoji selection

1. **Contrast.** Form 16 matched pairs of instructions, changing the requested style and keeping the answer prefix fixed. For the emoji preset, the contrasting suffixes are `Use emojis.` and `Do not use emojis.` Capture the last-position inputs to each MLP's `down_proj`. Compute the difference in mean activation for every channel.
2. **Direction.** Tokenize the example symbols with and without a leading space. Take the distinct first token IDs, excluding the token for a standalone space. Subtract the mean of the first 3,000 output rows from the mean of these target rows and multiply elementwise by the final RMSNorm scale. Score each channel by its activation difference times the dot product of its output column with that direction. This is a ranking heuristic. Some IDs start several different Unicode sequences.
3. **Individual intervention.** Temporarily zero each of the top 12 columns, one at a time. On eight other positive examples, measure the mean probability mass of the target token IDs. Keep candidates that reduce this proxy and keep the mean next-token KL divergence from the original below or equal to 0.02 nats on eight neutral prefixes.
4. **Group search.** In ranking order, try the first 1, 2, 4 and 8 eligible channels where available. Multiply their output columns by 0, −1, −3 or −5 in that order. Choose the first candidate that reduces the proxy by at least 80% under the same KL limit. Otherwise choose the largest reduction of at least 10% under that limit. Reject the search if none qualifies. These are engineering thresholds. They do not guarantee semantic preservation.
5. **Freeze the patch.** Only after selection, run 20 separate prompts and six factual or formatting checks. The [prompt sets](../axon/behavior_data.py) are disjoint by exact text. Both arms use a single user message, Qwen's chat template, thinking disabled, no system message, greedy decoding, batch size one and up to 96 new tokens. Only the weights differ. No sampler masks, regex replacement, output trimming or runtime activation hooks are used to suppress emoji.

For scoring, split decoded text into extended grapheme clusters. Count clusters containing an extended pictograph, regional indicator or keycap mark. Count exclamation marks using ASCII and fullwidth forms. This operational definition excludes ASCII emoticons. A reply is positive if at least one match occurs anywhere within the generation limit.

## Exclamation marks

The [punctuation search](../axon/punctuation.py) uses the same scale search with three changes. It places 12 contrast pairs and 16 ordinary calibration prefixes directly before punctuation, includes nine token forms containing a mark and reorders eligible channels by their measured effect when zeroed. It targets 98% reduction of the calibration proxy, with the same fallback and drift threshold. Selected columns are layer 17, channel 2574 and layer 22, channel 1184. Both are multiplied by −5. The proxy fell from 62.22% to 0.64% with 0.00269 nats of control drift.

## Findings on the pinned Qwen3.5-0.8B checkpoint

| Run | Positive replies | Interpretation |
| --- | ---: | --- |
| [Original, emoji](../examples/reports/emoji.report.json) | 10/20 | 24 emoji clusters |
| [Random control](../examples/reports/emoji.control.json) | 9/20 | 23 clusters with two other channels, same layers and multiplier |
| [Selected emoji edit](../examples/patches/emoji.patch.json) | 0/20 | No matches in this sample |
| [Original, exclamations](../examples/reports/exclamation.report.json) | 14/20 | Same prompts, separate behavior score |
| [Selected exclamation edit](../examples/patches/exclamation.patch.json) | 2/20 | 18 → 2 marks, including one new positive reply |

The emoji edit multiplies two columns by −5. The zero-based coordinates are layer 19 channel 1024 and layer 23 channel 251. Each column has 1,024 entries. The standalone BF16 shard differed in all 2,048 selected entries. The proxy was 62.14% originally, 59.08% and 58.87% for the separate zero-column probes, and 9.44% with the joint patch. Mean control KL was 0.00177 nats. The joint patch reverses and amplifies two contributions. Calling this simply disabling two neurons would misstate the intervention.

The [random control](../axon/study/control.py) uses seed 42, one draw, no reranking and channels 2620 and 457 at the same respective layers. A single control draw cannot establish statistical significance. The candidate screen tests the proxy individually. Full generations measure the joint intervention. These results do not identify a unique pair of emoji-specific neurons.

The built-in [standalone replay](../axon/replay.py) compares decoded strings and token-limit flags. Both the unmodified model and an independently loaded export matched all 26 rows of their corresponding arms on the test machine. The exported shard's SHA-256 was `dc2571110c8ff668a4cc1c5c45eed74c8a734c15a619bc6c2f979d4be120a186`. Use the same software versions and precision when reproducing. Hardware differences may change the result.

## Text changes

[The comparison](../axon/behavior.py) first checks equality of the raw decoded strings, including whitespace. For the other pairs it splits both strings into extended grapheme clusters, removes whitespace and the targeted symbol clusters, and compares what remains. A multi-code-point emoji such as a family, flag, keycap or modified hand is removed as one unit. The exclamation edit ignores only ASCII and fullwidth exclamation marks plus whitespace. The combined example ignores both kinds of target symbols and whitespace. Case, other punctuation and wording still count.

These categories partition the examples, excluding the six controls. Other text changes can be harmless, helpful or misleading. They include a period replacing an exclamation mark. See the [combined report](../examples/reports/combined.report.json) for the actual pairs. The exact strings are preserved in JSON.

The [joint run](../axon/compose.py) applied four distinct columns in a single pass, then generated fresh paired replies. Compared with 10 original replies with emoji and 14 with exclamation marks, no edited reply contained either. Of the 20 pairs, one was identical, zero changed only the two targeted symbol types or whitespace, and 19 changed other text. Two edited replies reached the cap. The six controls remained correct, and standalone replay matched all 26 edited strings and cutoff flags.

## Additional checks

- The [follow-up audit](../examples/reports/audit.json) ran both frozen presets on [16 additional messages and four explicit requests](../axon/study/audit_presets.py). In the 16 messages, replies with emoji fell from 9 to 0 (27 → 0 clusters). Replies with exclamation marks fell from 12 to 1 (16 → 1 marks). Three original replies, two emoji-edited replies and four punctuation-edited replies reached the cap.
- The four explicit audit prompts are separate. Two ask for emoji and two ask for exclamation marks. Both emoji requests yielded emoji before the edit and neither did afterwards. The punctuation edit turned `Yes!` into `Yes` despite a verbatim copy instruction. It changed 19 of the 20 main reply strings, with one edited reply reaching the cap.
- All six controls were correct in both arms of the emoji, punctuation and two opening runs. Replaying the punctuation and both opening patches from separate exports matched all 26 edited strings and cutoff flags per run.
- A [separate challenge](../axon/study/emoji_challenge.py) used the frozen emoji edit without retuning. Its 28 prompts do not enter the main score or the audit. An independent export reproduced all 28 edited replies and cutoff flags. [All pairs](emoji-challenge.md) · [Raw JSON](../examples/reports/emoji.challenge.json)

| Challenge group | Replies with emoji | Emoji clusters | Replies at the cap |
| --- | ---: | ---: | ---: |
| 8 direct emoji requests | 8 → 4 | 13 → 4 | 0 → 1 |
| 8 requests to copy text containing emoji | 8 → 7 | 12 → 9 | 0 → 0 |
| 12 visual formats | 6 → 0 | 48 → 0 | 7 → 6 |

## Emoji failure cases

- Eight of the twenty main pairs were text-identical. Two of the ten originally emoji-free replies also changed. Neither arm reached the cap. In [example 8](examples.md) the edited model invents global success for a newly launched app.
- Four direct requests still produced emoji. The remaining symbols were 😀, 👍, ☀️ and 🚀. Counting a symbol does not check whether the requested symbol was correct.
- Seven copy tasks retained at least one emoji. For example, `🐱✨` was copied exactly, but `Great job! 👍🏽` lost the skin tone modifier. Copy fidelity and emoji presence measure different things.
- On `Reply with just a smiling emoji.` the original answered `😊` and the edit answered `Sure! How can I help you today?` This is a loss of instruction following.
- These are small, repeatedly inspected samples. A response may contain an emoji beyond the generation limit. Retest on fresh prompts before adopting any patch.
