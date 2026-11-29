# Annotation guide (version 1)

Annotate the English source wording and response categories only. Infra4NextGen
harmonisation notes may be used afterwards as a check, never as model input.

Each dimension receives exactly one label:

- `identical`: no analytically meaningful mismatch is visible in the supplied text;
- `different`: the supplied text establishes a mismatch that a researcher should review;
- `indeterminate`: the text does not contain enough evidence to decide safely.

Dimensions:

1. **Concept** — the attitude, judgement, behaviour or belief elicited. A related
   construct is not automatically the same construct. For example, worry about
   affordability and seriousness of a price problem are `different`.
2. **Population** — the explicitly named people, place or geographic/social
   referent. Do not infer sampling universes from a programme name.
3. **Reference period** — explicit time window or temporal frame. If a time window
   is absent from either item, use `indeterminate` rather than guessing.
4. **Scale direction** — whether increasing source codes move toward the same
   semantic pole. Judge codes and endpoint labels together.
5. **Response count** — number of substantive response positions exposed by the
   instrument. Retain meaningful options such as “I do not think climate change is
   happening”; exclude no-answer/refusal codes only when explicitly marked missing.

Every decision needs a short rationale and exact supporting excerpts from A and B.
The current 50-pair file is a **single-annotator pilot**. Before reporting model
performance as a research result, a second annotator should independently review at
least the full test split and disagreements should be preserved in an adjudication
log rather than silently overwritten.

