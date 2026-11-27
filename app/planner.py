"""Parse a bounded dinner request and find recipes from the local catalog."""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

DATA = Path(__file__).with_name("data")
INGREDIENTS = json.loads((DATA / "ingredients.json").read_text(encoding="utf-8"))
RECIPES = json.loads((DATA / "recipes.json").read_text(encoding="utf-8"))
NUTRIENTS = json.loads((DATA / "nutrition.json").read_text(encoding="utf-8"))
STAPLES = {"water", "salt", "oil"}
DEFAULT_SERVINGS = 2
MAX_SERVINGS = 8


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"[-‐‑‒–—]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def phrase(text):
    # Devanagari vowel and accent marks are part of a word as well.
    return rf"(?<![\w\u0900-\u0963]){re.escape(text)}(?![\w\u0900-\u0963])"


ALIASES = {
    normalize(alias): ingredient
    for ingredient, variants in INGREDIENTS.items()
    for alias in variants
}
INGREDIENT = re.compile(
    "|".join(map(phrase, sorted(ALIASES, key=len, reverse=True)))
)
EXCLUSION_PREFIX = re.compile(
    "|".join(map(phrase, [
        "do not use", "don't use", "mat daalo", "mat dalo", "avoid", "without",
        "exclude", "skip", "no", "bina", "बिना", "मत डालो",
    ]))
)
EXCLUSION_SUFFIX = re.compile(
    "|".join(map(phrase, ["mat daalna", "mat dalna", "mat dalo", "mat daalo",
                         "mat daal", "nahi chahiye", "नहीं चाहिए", "मत डालना", "मत डालो", "नहीं"]))
)
EXCLUSION_FILLER = re.compile(
    "|".join(map(phrase, ["and", "also", "or", "any", "please", "in it", "at all", "aur",
                         "ya", "bilkul", "और", "या", "बिल्कुल", "and please", "तथा", "के", "ke"]))
)
EXC_END = re.compile(
    "|".join(map(phrase, ["we have", "i have", "using", "use", "with", "for",
                         "mere paas", "hamare paas", "मेरे पास", "हमारे पास", "के लिए"]))
)
SPECIAL_RESTRICTION = re.compile(
    r"\ballerg\w*\b|\b(?:anaphyla\w*|intoleran\w*|celiac|coeliac|vegan|jain|satvik|"
    r"sattvik|ekadashi|vrat|upvas|upvaas|fasting|gluten[ -]free|dairy[ -]free)\b|"
    r"एलर्जी|एकादशी|उपवास|व्रत"
)
NUMBERS = {
    "zero": 0, "one": 1, "first": 1, "ek": 1, "pehla": 1, "पहला": 1, "एक": 1,
    "two": 2, "second": 2, "do": 2, "dusra": 2, "doosra": 2, "दूसरा": 2, "दो": 2,
    "three": 3, "third": 3, "teen": 3, "tisra": 3, "teesra": 3, "तीसरा": 3, "तीन": 3,
    "four": 4, "char": 4, "chaar": 4, "चार": 4, "five": 5, "paanch": 5, "पाँच": 5,
    "six": 6, "chhe": 6, "छह": 6, "seven": 7, "saat": 7, "सात": 7,
    "eight": 8, "aath": 8, "आठ": 8, "nine": 9, "nau": 9, "नौ": 9,
    "ten": 10, "das": 10, "दस": 10
}
NUMBER = r"(?:\d+|" + "|".join(map(re.escape, NUMBERS)) + ")"
QUANTITY = rf"(?:\d+[.,]\d+|{NUMBER})"
SERVINGS = re.compile(
    rf"(?:\bfor\s+({QUANTITY})(?!\w|[.,]\d)|(?<!\w)(?<!\d[.,])({QUANTITY})\s+"
    r"(?:people|persons?|servings?|logon|log|लोगों|लोग|के लिए)(?!\w))"
)
RECIPE_NAMES = {
    normalize(recipe["name"]): recipe["id"] for recipe in RECIPES
}
RECIPE_NAME = re.compile("|".join(map(phrase, sorted(RECIPE_NAMES, key=len, reverse=True))))
OPTION = re.compile(
    rf"(?:option(?:\s+number)?\s+({NUMBER})|({NUMBER})\s+(?:option|विकल्प|ऑप्शन)|"
    rf"(?:विकल्प|ऑप्शन)\s+({NUMBER})|({NUMBER}))"
)
RESET = {"reset", "start again", "start over", "new dinner", "try again",
         "phir se", "fir se", "फिर से", "दोबारा"}


@dataclass
class MealRequest:
    servings: int = DEFAULT_SERVINGS
    pantry: set[str] = field(default_factory=set)
    excluded: set[str] = field(default_factory=set)


def number_value(value):
    return int(value) if value.isdecimal() else NUMBERS[value]


def ingredients_in(text):
    return {ALIASES[match.group()] for match in INGREDIENT.finditer(text)}


def exclusion_in(text):
    ingredients = ingredients_in(text)
    remaining = EXCLUSION_FILLER.sub("", INGREDIENT.sub("", text))
    has_unknown = bool(remaining.strip(" ?!.;,&"))
    return ingredients, has_unknown or not ingredients


def request_from(text):
    request = MealRequest()
    if SPECIAL_RESTRICTION.search(text):
        return request, "Thali Talk handles ordinary ingredient preferences. This request needs checks outside the dinner demo."

    counts = [m[1] or m[2] for m in SERVINGS.finditer(text)]
    if any("." in count or "," in count for count in counts):
        return request, "Say a whole serving count from 1 to 8."
    quantities = {number_value(count) for count in counts}
    if len(quantities) > 1 or any(not 1 <= size <= MAX_SERVINGS for size in quantities):
        return request, "Say one serving count from 1 to 8."
    if quantities:
        request.servings = quantities.pop()

    unknown_exclusion = False
    for clause in re.split(r"[.!?;।]+", text):
        prefixes = list(EXCLUSION_PREFIX.finditer(clause))
        suffix = EXCLUSION_SUFFIX.search(clause)
        if prefixes:
            request.pantry.update(ingredients_in(clause[:prefixes[0].start()]))
            for i, prefix in enumerate(prefixes):
                end = prefixes[i + 1].start() if i + 1 < len(prefixes) else len(clause)
                target = clause[prefix.end():end]
                if suffix and prefix.end() <= suffix.start() < end:
                    target = clause[prefix.end():suffix.start()]
                exclusion, rest = split_exclusion_tail(target)
                ingredients, unknown = exclusion_in(exclusion)
                request.excluded.update(ingredients)
                request.pantry.update(ingredients_in(rest))
                unknown_exclusion |= unknown
        elif suffix:
            before = clause[:suffix.start()]
            pantry, separator, exclusion = before.rpartition(",")
            if not separator:
                pantry, exclusion = "", before
            ingredients, unknown = exclusion_in(exclusion)
            request.excluded.update(ingredients)
            request.pantry.update(ingredients_in(pantry + " " + clause[suffix.end():]))
            unknown_exclusion |= unknown
        else:
            request.pantry.update(ingredients_in(clause))

    if unknown_exclusion:
        return request, "I could not understand an exclusion. Please repeat the full request. For example: no onion or garlic."
    request.pantry -= request.excluded
    if not request.pantry:
        return request, "My recipe list is small right now. Try an ingredient like palak, paneer or tomato."
    return request, ""


def split_exclusion_tail(text):
    match = EXC_END.search(text)
    if not match:
        return text, ""
    return text[:match.start()], text[match.start():]


def nutrition_for(recipe, servings):
    # Catalog amounts make two equal portions. Calculate from unrounded values.
    kcal = sum(grams * NUTRIENTS[name][0] / 100 for name, grams in recipe["ingredients"].items())
    protein = sum(grams * NUTRIENTS[name][1] / 100 for name, grams in recipe["ingredients"].items())
    return {
        "kcal_per_serving": round(kcal / DEFAULT_SERVINGS),
        "protein_g_per_serving": round(protein / DEFAULT_SERVINGS, 1),
        "kcal_total": round(kcal * servings / DEFAULT_SERVINGS),
        "protein_g_total": round(protein * servings / DEFAULT_SERVINGS, 1),
    }


def describe(recipe, request):
    names = set(recipe["ingredients"])
    return {
        "id": recipe["id"],
        "name": recipe["name"],
        "minutes": recipe["minutes"],
        "nutrition": nutrition_for(recipe, request.servings),
        "matches": sorted(names & request.pantry),
        "missing": sorted(names - request.pantry - STAPLES),
    }


def rank(request):
    options = [
        describe(recipe, request)
        for recipe in RECIPES
        if request.pantry.intersection(recipe["ingredients"])
        and not request.excluded.intersection(recipe["ingredients"])
    ]
    return sorted(options, key=lambda item: (
        -len(item["matches"]), item["minutes"], item["id"]
    ))[:3]


def recipe_card(recipe_id, servings):
    if not 1 <= servings <= MAX_SERVINGS:
        return None
    for recipe in RECIPES:
        if recipe["id"] == recipe_id:
            return {
                "id": recipe["id"],
                "name": recipe["name"],
                "minutes": recipe["minutes"],
                "servings": servings,
                "nutrition": nutrition_for(recipe, servings),
                "ingredients": [
                    {"name": name, "grams": scaled_grams(grams, servings),
                     "prep": "cooked or canned, drained" if name == "chickpeas" else ""}
                    for name, grams in recipe["ingredients"].items()
                ],
                "steps": recipe["steps"],
            }
    return None


def scaled_grams(grams, servings):
    amount = grams * servings / DEFAULT_SERVINGS
    return int(amount) if amount.is_integer() else amount


def interpret(transcript):
    text = normalize(transcript).strip(" ,.?!।")
    text = re.sub(r"^(?:please |i choose |i want |select |choose |give me |show me )+", "", text)
    text = re.sub(r" please$", "", text)
    if text in RESET:
        return {"kind": "reset"}

    selection = OPTION.fullmatch(text)
    if selection:
        value = next(part for part in selection.groups() if part)
        return {"kind": "choice", "number": number_value(value)}

    nutrition_terms = re.search(r"\b(?:calories?|kcal|protein|nutrition)\b|कैलोरी|प्रोटीन", text)
    if nutrition_terms:
        named_recipe = RECIPE_NAME.search(text)
        nutrition_question = re.match(
            r"(?:how (?:many|much)\b|what(?: is\b| are\b|['’]s\b)|calories?\b|protein\b|nutrition\b)", text
        )
        if named_recipe and (nutrition_question or named_recipe.start() == 0):
            return {"kind": "nutrition", "recipe_id": RECIPE_NAMES[named_recipe[0]]}
        if not ingredients_in(text) or re.search(r"\b(?:this dish|this recipe|per serving)\b", text):
            return {"kind": "nutrition"}

    request, error = request_from(text)
    if error:
        return {"kind": "clarify", "message": error}
    options = rank(request)
    return {
        "kind": "options" if options else "no_matches",
        "servings": request.servings,
        "pantry": sorted(request.pantry),
        "excluded": sorted(request.excluded),
        "options": options,
    }
