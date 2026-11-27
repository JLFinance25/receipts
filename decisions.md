# Decisions — Global AI Builder's Challenge ("Receipts")

Format: date, decision, reason, what would change it.

| Date | Decision | Reason | Revisit if |
|---|---|---|---|
| 2026-11-22 | Enter solo, target **Best AI for Education** | Clear fit; judging rubric rewards evidence we can produce cheaply (tests, eval tables) | Jayden finds a teammate |
| 2026-11-22 | Idea: **Receipts** — notes → practice quiz where every question is checked against the notes and every answer shows the source sentence | Scout (below) found quiz generators but none that verify grounding or show the source; directly scores A2/A3/D4 | Jayden prefers another idea before Mon Nov 23 evening |
| 2026-11-22 | AI = open model via **Ollama**, run locally (dev: Jayden's PC GPU over SSH tunnel). No paid API, no key | Free, private (notes stay local), no age-gated sign-up (many hosted AI APIs require 18+: UNVERIFIED per provider, not checked), no Mac load | Eval shows local models too weak or too slow |
| 2026-11-22 | Checker is plain code, not AI: quote must match the notes (≥80% of key words in one 1–3 sentence passage), correct answer must be supported by that passage (≥50% of key words) | A checker that is itself an AI could hallucinate the same way; plain string checks are repeatable and testable | Too many good questions dropped in the eval |
| 2026-11-22 | Reworded quotes are rejected (strict). Prompt says copy word for word | Keeps the "receipt" exact so the highlight lands on real text. Test `test_heavy_rewording_is_rejected_known_limit` records the limit | Pass rate too low |
| 2026-11-22 | Prompt forbids "NOT/EXCEPT" questions | First live run: checker dropped a valid NOT-question because its answer can't be in the quote | — |
| 2026-11-22 | No-AI backup quiz (fill-in-the-blank from note sentences) when the AI server is down | Rubric R3 failure handling: user keeps working, notes preserved | — |
| 2026-11-22 | Default model **gemma4:e4b** | Eval `code/eval/results/20261122-1820.md` (4 notes x 2 runs x 5 Qs, checker scored raw output): gemma4:e4b 37/40 pass (92%), median 5.3 s/quiz; qwen3:8b 35/40 (88%), 48.8 s (does not fit 8 GB GPU at 16k context, partly on CPU); llama3.2 3B 29/40 (72%), 5.9 s | A bigger/better model fits the target laptops |
| 2026-11-22 | Keep the checker ON | All 3 Gemma questions it removed had a WRONG answer marked correct (2x "VSEPR shape is set by electronegativity difference", 1x metallic bond described as unequal sharing between nonmetals). Pre-checked by Claude; Jayden to confirm in `code/eval/HAND-CHECK.md` part B | Hand-check finds the checker removes true questions often |
| 2026-11-22 | Council review (`council-2026-11-22.md`): keep Receipts; reframe as "proves every question against your notes"; evidence before polish; cut drag-and-drop, PDF, Anki, hosted link and the second mode; add hand-check of rejects, A4 log, side-by-side vs ChatGPT/Quizlet, eval on real messy notes, ordinary-computer test, backup recording by Wed | 5 advisors + 5 peer reviews agreed the idea is fine and the points are in the evidence | Jayden overrules |
| 2026-11-22 | Ordinary-computer test runs on the PC with the GPU off (`num_gpu 0`), not on the Mac | Jayden: no heavy compute on the Mac | — |
| 2026-11-22 | **Never run Ollama or any model on the Mac** (Jayden's order, relayed by Competition Builder). The app and evals use the PC's Ollama only: SSH tunnel over Tailscale, `ssh -f -N -L 11435:127.0.0.1:11434 pc`, `code/.env` `OLLAMA_URL=http://127.0.0.1:11435` (no keys). PC GPU lock rule applies (`D:\gpu.lock`); Mon: PLE 08:00–11:00, Credit L1 to 20:45, Receipts only after 21:00 and light | Mac must not lag. Receipts never used the Mac's Ollama (checked: nothing listening on :11434) | Jayden says otherwise |
| 2026-11-22 | **Idea LOCKED: Receipts**, with the council's revised plan (evidence first, cut list as in KICKOFF.md) | Jayden typed "yes, lock it" (Nov 22, ~8:30 PM EST). Also: "if you want to do stuff run it on the pc" | Any change now needs Jayden's typed yes, written in PROJECT-CARD.md first |
| 2026-11-23 | Checker rule 3b: reject if another option fits the source sentence BETTER than the marked answer (ties allowed) | Planted-error test (`code/eval/planted.py`, no AI): wrong keys caught 69/86 -> 80/84 (95%). It also caught a real wrong key that had passed in the Nov 22 eval (marked 'retroactive', notes say 'proactive'). Cost: 1 good question wrongly removed (chlorophyll: word order can't be seen). Strict version (no ties) caught 100% but removed 13/86 good ones, too many | Hand-check shows rule 3b removes many good questions |
| 2026-11-23 | Receipt slip shows the REAL sentence from the notes (the highlighted span), never the AI's copy of it | Planted test: quotes with 2 words changed pass the fuzzy quote match 88% of the time; showing the notes text makes the receipt true by construction, and the answer is already checked against that real text | — |
| 2026-11-23 | No hosted link; target Best AI for Education (2nd: Best AI Engineering) | WIN-PLAN.md: rubric /resources says judges normally don't run entries, so hosting scores nothing; gallery empty so far | Jayden wants a live link anyway |
| 2026-11-22 | Stack: FastAPI + one plain HTML/JS page (from `_template/code`, uv + just) | Fastest to build and to explain; no build step | — |

## Open-source scout (2026-11-22, GitHub search via `gh`)
| Project | What it does | Licence | Notes |
|---|---|---|---|
| [ECuiDev/obsidian-quiz-generator](https://github.com/ECuiDev/obsidian-quiz-generator) (175★) | Obsidian plugin: flashcards/quizzes from notes, many question types, OpenAI/Gemini/Ollama | MIT | Closest match. No check that questions are grounded; no source shown |
| [ramsrigouthamg/Questgen.ai](https://github.com/ramsrigouthamg/Questgen.ai) (953★) | Classic NLP (T5 + sense2vec) question generation, MCQ distractors | MIT | Pre-LLM; heavy downloads; idea for distractor quality |
| [PragatiVerma18/MLH-Quizzet](https://github.com/PragatiVerma18/MLH-Quizzet) (97★) | Upload text/PDF → quiz (hackathon project) | MIT | Shows the genre is common at hackathons → we need a twist |
| [raine/anki-llm](https://github.com/raine/anki-llm) (311★) | CLI for bulk Anki flashcards with LLMs, any OpenAI-compatible endpoint | MIT | Good idea for later: export missed questions to Anki |
| [zorofrizzy/Quiz_Generator_Ollama](https://github.com/zorofrizzy/Quiz_Generator_Ollama) (0★) | Ollama quiz from prompt or PDF | none listed | Confirms Ollama + structured output approach works |

**Pick:** none copied. Our approach = Ollama structured JSON output (like the Obsidian plugin's Ollama mode) + our own grounding checker and receipt UI, which none of the five has. No third-party code copied, so no licence log entries yet.
