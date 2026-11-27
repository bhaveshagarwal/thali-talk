# Thali Talk product vision

Thali Talk helps households decide what to cook by speaking the way they would to each other. Start with what’s already in the kitchen, who’s eating, and what to leave out. End with a measured recipe someone else in the family can follow.

## The first use case

Start with Indian households that cook vegetarian dinners and coordinate over chat. A family member with their hands busy can say “Aaj paneer aur palak hai, bina pyaaz” and check what the assistant heard before choosing a dish. They can forward the recipe to the cook. This is a frequent decision with a clear outcome, so it can be tested in people’s kitchens.

The [README](../README.md) describes the working browser app, its exact recipe scope and how to run it. The browser conversation models the interaction we would later bring to WhatsApp.

## Business landscape

Recipe search answers “How do I make this dish?” and meal trackers help people record what they ate. A general assistant can suggest meals, but a household must review its interpretation and recipe assumptions. Thali Talk’s testable advantage is a short spoken path from pantry and preferences to a recipe the whole household can use. A narrow catalog makes portions, exclusions and recipe provenance reviewable. The first pilot must establish whether that is faster and more dependable than recipe search or a family chat.

Start with apartment or parent groups. Recruit 10–20 households and ask them to use it for an actual meal twice a week. Measure time to a usable recipe, two-turn completion, edits per conversation, unrecognised ingredients and repeat use. Compare accuracy on English, Hindi and mixed speech, including real kitchen noise. Test willingness to pay after repeat use. Estimate margins from speech processing, outbound messages and support costs before choosing a price.

## Requirements for expansion

1. **Voice and corrections.** Show the transcript and interpreted constraints. Ask for clarification when a restriction is unclear. Let users fix a term or rerecord, then show the recalculated result. Track mismatches in a consented, labelled evaluation set.
2. **Shared meals and preferences.** A household coordinator can invite family members and share a recipe. A preference can belong to a person or apply to the whole meal. Confirm conflicts before returning a plan.
3. **Recipe quality and nutrition.** Keep sources for ingredient composition, preparation state, and serving assumptions. Show estimates and allow portion scaling. Review religious, allergy and clinical use cases separately before supporting them.
4. **Weekly planning.** Only after the dinner flow sees repeat use, test short meal plans, recipe rotation, leftovers and a shared grocery list. Measure whether these additions reduce planning time.
5. **WhatsApp delivery.** Validate app and message costs first. Pilot voice-note intake and recipe sharing through the official platform with consent, a clear opt-out, and controls for deletion and retention. Use the browser app as a fallback.
6. **Operating limits.** Keep the interaction useful during partial outages. Typed requests and on-screen cards should remain available during speech failures. Measure cold starts and per-turn compute costs before hosting for many households.
