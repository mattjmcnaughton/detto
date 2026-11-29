# Detto product brief

Updated 2026-11-29. Detto is a writing app for public writing in the author's own voice: long-form posts for a Markdown blog and short posts for X, Bluesky, and similar sites. "Detto" is Italian for "said". It is not a journal. Markdown is the core writing format.

This brief records what was asked for and what the first round of [prototypes](prototypes/) settled. Nothing here is built yet.

## Core workflows

1. **Keep an idea growing.** An idea is something the author keeps coming back to. Each voice dictation or typed note adds a session to it. The app keeps a growing summary on top of the untouched transcripts: core claim, examples, open questions, and quotable lines in the author's own words. Reopening an idea shows a recap of where the author left off.
2. **Capture by voice with very low friction.** One tap starts a dictation, especially on a phone while walking. The author does not have to pick an idea first.
3. **Outline from what was said.** When an idea is ready, the author builds a draft outline from sentences they actually said or typed.
4. **Write, focused.** The author alone with the text, with minimal chrome.
5. **Edit with the agent, intensely.** The editing agent works through the draft with margin comments, flags, and questions. By default it does not rewrite the author's prose, and anything it does write is visibly marked as AI text.
6. **Tune the editor.** Writing samples the author likes, writing rules, and reusable skills and context: an AGENTS.md plus skills plus context for the editor.
7. **Publish.** A blog post goes to the blog repository as a Markdown commit or pull request. A short post goes to its platform, with threading and character limits.

Writing and editing are two distinct lock-in modes of the same draft, and switching between them should be one action.

## Where posts go

| Destination | Form | Notes |
| --- | --- | --- |
| [mattjmcnaughton/blog-v2](https://github.com/mattjmcnaughton/blog-v2) | A Markdown file in `content/blog/` with YAML frontmatter: `title`, `date`, `description`, `tags` | Posts written with AI help carry an `ai-assisted` tag and a closing attribution line. blog-v2 asks for `just generate-embeddings` when posts change |
| X | A post or thread | 280 characters a post in the prototypes |
| Bluesky | A post or thread | 300 characters a post in the prototypes |

## UI direction: start from Margin

Three directions were prototyped. Margin is the starting point, with parts of the other two.

| Prototype | Direction | What carries forward |
| --- | --- | --- |
| [Margin](prototypes/margin.html) | A serif page stays in the middle and the editor writes only in the margin, as numbered blue-pencil notes. Write mode removes everything but the page | The base for writing and editing at a desk |
| [Walk](prototypes/walk.html) | Voice is the main input. A mic in the dock starts a dictation from any screen and the app files it under the idea it matches. Editing shows one flagged sentence and one decision at a time | The one-tap mic with automatic filing, and the one-stop-at-a-time pass as the phone edit mode in place of Margin's bottom sheet |
| [Source](prototypes/source.html) | Everything is a Markdown file in one tree, and the editor reviews the draft like a pull request | The diff marks on an idea's summary after a session, and the card listing what the editor will load on its next pass |

Each prototype is a self-contained HTML page with six screens (Ideas, Idea, Write, Edit, Tune, Publish) and a Desktop/Phone switch; open it in a browser. All content in them is example content built from blog-v2, its `now.md`, and the templates repository. It is not real dictation.

The logo is in [brand/](brand/): the wordmark, and a light and a dark app icon. The palette is the Margin prototype's ink `#1a201d`, paper `#f4f5f0`, and blue-pencil blue `#2a56c6`.

## Proposed in the prototypes, not yet confirmed

- **Two editor rules are locked on:** "never rewrite my sentences unless I ask" and "anything you write stays marked as AI text until I retype it".
- **Attribution follows editor use:** publishing adds the `ai-assisted` tag and footer whenever the editor was used, even with zero AI-written sentences.
- **Outlines hold only the author's sentences:** section names are the only added words.

## Platform

A website, plus a phone app built from the web as an installable web app, the way [Accanto](https://github.com/mattjmcnaughton/accanto) works. The stack is the `python-web` and `frontend-react` templates from [mattjmcnaughton/templates](https://github.com/mattjmcnaughton/templates). A desktop app and a native iOS app may come later.

## Open questions

- **How does one-tap voice work on an iPhone?** Accanto's `speech.ts` turns off the browser speech recognizer on iOS because of a WebKit bug, so Detto will likely need to record audio and transcribe it on the server.
- **Can an installed web app keep recording with the screen locked?** Not verified. The prototypes promise only that the screen stays on.
- **Where do ideas and drafts live?** The scaffold includes Postgres, and the Source prototype treats everything as Markdown files. How the two divide the storage is undecided.

## Out of scope for now

A desktop app, a native iOS app, and journaling.
