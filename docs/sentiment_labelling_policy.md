# Sentiment labelling policy

We label the **attitude the user expresses**, not how bad the event is. This is the same rule given to the LLM
classifier (`CLASSIFIER_SYSTEM_PROMPT` in `shopunow/classifier.py`) and used to label `eval/eval_queries.jsonl`.

| Label | Definition | Examples |
|---|---|---|
| negative | explicit anger, frustration, disappointment, complaint or hostility; sarcasm that mocks the service; repeated-failure complaints ("third time"); threats to complain | "I'm furious that my parcel is late again." · "Oh great, another 'delivered' order that never arrived. Brilliant service." |
| neutral | factual question or report, **including a bad event stated without emotion** | "My parcel is late. Where can I check the delivery policy?" · "the box was crushed and the toy inside is broken, how do i report this" |
| positive | explicit gratitude, praise or enthusiasm, with no complaint | "Thanks so much! Quick one - can I split my payment into EMIs?" |

Tie-breaks: praise + complaint -> negative (complaint wins, because escalation is the safe failure).
The negative label always wins over ambiguity (an angry, ambiguous message is escalated, not clarified).

## Why "negative event" is not "negative sentiment"
The brief escalates *negative sentiment*. If every late parcel or broken item counted as negative, almost every
shipping question would go to a human and the RAG branch would be pointless. A calm report of a problem is a
request for information; a frustrated message is a request for a person.

## Legitimately ambiguous cases (flagged `needs_manual_review` in the eval set)
| ID | Query | Our label | Why it is debatable |
|---|---|---|---|
| E06 | "My return parcel still hasn't been collected..." | neutral | "still hasn't" hints at impatience but no emotion words |
| E10 | "the box was crushed and the toy inside is broken..." | neutral | strong negative event, flat tone |
| E23 | sarcastic "Brilliant service" | negative | positive words; keyword rules get this wrong |
| E25 | caller asking for OTP | neutral | worried, not hostile |
| E21, E24, E41 | money back / two questions | neutral, clarify-or-rag | department ambiguity rather than sentiment |
| E42 | clicked a dodgy link | neutral | anxious; department collision (payroll word) |

Please review these yourself and change a label if you disagree - then rerun the evaluation. Changing a held-out
label changes its hash, and `run_eval.py` will then withhold held-out metrics until you re-freeze
(document why if you do).
