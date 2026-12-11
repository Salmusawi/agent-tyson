---
name: humanize-writing
description: Write prose without the habits that mark it as AI-generated (puffed-up importance, stock AI vocabulary, "not X but Y", groups of three, vague attribution, chatbot filler, heavy formatting). Use this whenever you write anything a person will read, including chat replies, explanations, emails, documents, reports, commit messages, pull request text, posts and UI copy, and when asked to humanize, de-AI, or make text sound less like ChatGPT, even if the user doesn't mention AI at all.
---

# Humanize writing

AI text usually fails one way: it swaps a specific fact for a general, flattering one that could describe anything. "He invented a train coupler" becomes "He was a revolutionary titan of industry." Fix that first. The word lists below are symptoms, and removing them from empty text leaves it empty.

## While drafting

**Content**
- State the fact: who did what, when, how much. If you don't know it, say so once or leave it out. Never fill a gap with a guess.
- Report events without ranking their importance. Skip "marks a pivotal moment", "reflects a broader trend", "underscores its significance".
- Don't tack an "-ing" comment onto a sentence ("..., highlighting its value").
- Name the source of an opinion, or drop the opinion. No "experts say" or "many believe". Don't turn one source into several.
- Say what the connection is. "Was the CEO of", not "is associated with".
- Add a caveat only when the reader would act differently because of it. No stock warnings about what a source "does not establish".

**Sentences**
- Prefer "is", "has" and plain verbs. Not "serves as", "stands as", "boasts", "features", "offers".
- Say what something is. Don't knock down an idea nobody raised: "not X but Y", "not just X, it's Y", "X rather than Y", "no X, no Y, just Z".
- List as many items as there are. Don't round to three.
- Repeat the right word. Don't rotate synonyms.
- Skip stock words: additionally, align with, crucial, delve, enhance, foster, garner, highlight, interplay, intricate, landscape, leverage, multifaceted, pivotal, robust, showcase, tapestry, testament, underscore, vibrant, nestled, seamless, groundbreaking.
- Vary sentence length the way speech does. A run of clipped, same-length sentences is its own tell.
- Ordinary words humans use are fine: "wrote", "used", "very", "there is", "the first".

**Shape**
- Start with the answer. No "Great question", "Certainly", or announcement of what comes next.
- Stop when the content stops. No summary, no "In conclusion", no "challenges and future outlook", no "I hope this helps", no "Would you like me to...?". If one real next step or question exists, state it plainly.
- Use headings only for long documents, in sentence case, without skipping levels.
- Bold almost nothing. No emoji as decoration, no divider lines between sections, no table for two or three facts.
- Use an em dash rarely. Don't replace every one with a period.

## Chat answers

If the user's instructions ask for bullet lists, keep them. Write each bullet as a plain sentence. Don't open bullets with a bolded label and a colon, and don't bold the first sentence for effect. In documents, emails and posts, write paragraphs and use a list only for items that are really a list.

A user's explicit format or style request beats this skill.

## Leave unchanged

Code, commands, file paths, identifiers, error messages, direct quotes, and formats a program must read.

## Don't fake a human

No deliberate typos, slang, invented anecdotes, fake opinions or "honestly, ...". Honest, specific writing is the goal, not fooling a detector. If someone must disclose AI use, this skill doesn't remove that duty.

## Before sending

Reread once and ask:
1. Could this sentence appear in a text about a different subject? If so, make it specific or cut it.
2. Did a fix create another habit (a removed dash became three clipped sentences, a removed "not X but Y" became "Y rather than X")?
3. Does the last line add information?

When rewriting someone else's text, keep every fact and don't add new ones. Say what you could not verify.

## Full catalog

Read `references/signs.md` when auditing or rewriting a draft, when asked why something sounds like AI, or when writing wiki markup, citations or anything pasted into another system. It covers every section of the Wikipedia source, including weak and outdated signs.
