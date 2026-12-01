"""Built-in demo mode: curated recipes + rule-based coaching.

Used automatically when the API keys are not configured, so Cook Buddy still
works end-to-end (recipe -> prep -> timers -> quality checks -> coaching).
Recipes are returned in exactly the same schema as the live AI flow.
"""

from __future__ import annotations

import copy
import difflib
import re
from typing import Any, Optional

# ---------------------------------------------------------------------------
# Recipes (amounts are for base_servings)
# ---------------------------------------------------------------------------

RECIPES: dict[str, dict[str, Any]] = {
    "masala_maggi": {
        "title": "Masala Maggi",
        "cuisine": "Indian Street Style",
        "base_servings": 2,
        "aliases": ["masala maggi", "maggi", "maggie", "masala maggie", "maggi noodles", "noodles", "instant noodles"],
        "ingredients": [
            {"name": "Maggi noodles", "amount": 2, "unit": "packs"},
            {"name": "Maggi tastemaker", "amount": 2, "unit": "sachets"},
            {"name": "Water", "amount": 1.5, "unit": "cups"},
            {"name": "Oil", "amount": 1, "unit": "tbsp"},
            {"name": "Onion, finely chopped", "amount": 1, "unit": "small"},
            {"name": "Tomato, finely chopped", "amount": 1, "unit": "small"},
            {"name": "Green chilli, slit", "amount": 1, "unit": ""},
            {"name": "Mixed vegetables (carrot, peas, capsicum)", "amount": 0.5, "unit": "cup"},
            {"name": "Turmeric powder", "amount": 0.25, "unit": "tsp"},
            {"name": "Red chilli powder", "amount": 0.5, "unit": "tsp"},
            {"name": "Garam masala", "amount": 0.25, "unit": "tsp"},
            {"name": "Coriander leaves, chopped", "amount": 1, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Heat the oil in a pan on medium heat. Add the chopped onion and green chilli and sauté.", "duration_seconds": 120, "quality_check_question": "Have the onions turned soft and translucent?"},
            {"instruction": "Add the tomato and the mixed vegetables. Cook, stirring now and then.", "duration_seconds": 180, "quality_check_question": "Are the tomatoes soft and mushy?"},
            {"instruction": "Add the turmeric, red chilli powder and garam masala. Stir for about thirty seconds so the spices don't burn.", "duration_seconds": 0, "quality_check_question": ""},
            {"instruction": "Pour in the water and bring it to a boil.", "duration_seconds": 120, "quality_check_question": "Is the water bubbling at a full boil?"},
            {"instruction": "Break the noodles into the pan, sprinkle in the tastemaker and cook, stirring gently.", "duration_seconds": 120, "quality_check_question": "Are the noodles soft, with most of the water absorbed?"},
            {"instruction": "Turn off the heat, garnish with chopped coriander and serve hot.", "duration_seconds": 0, "quality_check_question": ""},
        ],
    },
    "masala_tea": {
        "title": "Masala Tea",
        "cuisine": "Indian",
        "base_servings": 2,
        "aliases": ["masala tea", "masala chai", "chai", "tea", "masala t", "ginger tea", "cutting chai"],
        "ingredients": [
            {"name": "Water", "amount": 1, "unit": "cup"},
            {"name": "Milk", "amount": 1, "unit": "cup"},
            {"name": "Tea leaves", "amount": 2, "unit": "tsp"},
            {"name": "Sugar", "amount": 2, "unit": "tsp"},
            {"name": "Ginger, crushed", "amount": 1, "unit": "inch"},
            {"name": "Green cardamom pods, crushed", "amount": 2, "unit": ""},
            {"name": "Cloves", "amount": 2, "unit": ""},
            {"name": "Cinnamon stick", "amount": 0.5, "unit": "inch"},
        ],
        "steps": [
            {"instruction": "Crush the ginger, cardamom pods and cloves lightly with a mortar and pestle or the back of a spoon.", "duration_seconds": 0, "quality_check_question": ""},
            {"instruction": "Add the water and crushed spices with the cinnamon to a saucepan and bring to a boil.", "duration_seconds": 120, "quality_check_question": "Is the water boiling and smelling fragrant?"},
            {"instruction": "Add the tea leaves and let them simmer.", "duration_seconds": 60, "quality_check_question": "Has the water turned a deep brown?"},
            {"instruction": "Pour in the milk, add the sugar and bring it back up to a boil.", "duration_seconds": 120, "quality_check_question": "Is the chai rising up in the pan?"},
            {"instruction": "Lower the heat and let the chai simmer gently to deepen the flavour.", "duration_seconds": 120, "quality_check_question": "Has the chai turned a rich caramel colour?"},
            {"instruction": "Strain the chai into cups and serve hot.", "duration_seconds": 0, "quality_check_question": ""},
        ],
    },
    "mac_and_cheese": {
        "title": "Mac and Cheese",
        "cuisine": "American",
        "base_servings": 2,
        "aliases": ["mac and cheese", "mac n cheese", "mac & cheese", "macaroni and cheese", "macaroni cheese", "mac", "macaroni", "cheese pasta", "mac cheese", "max and cheese"],
        "ingredients": [
            {"name": "Elbow macaroni", "amount": 1, "unit": "cup"},
            {"name": "Water for boiling", "amount": 6, "unit": "cups"},
            {"name": "Butter", "amount": 2, "unit": "tbsp"},
            {"name": "All-purpose flour", "amount": 2, "unit": "tbsp"},
            {"name": "Milk", "amount": 1.5, "unit": "cups"},
            {"name": "Cheddar cheese, grated", "amount": 1.5, "unit": "cups"},
            {"name": "Mustard powder", "amount": 0.25, "unit": "tsp"},
            {"name": "Black pepper", "amount": 0.25, "unit": "tsp"},
            {"name": "Salt", "amount": 0, "unit": "to taste"},
        ],
        "steps": [
            {"instruction": "Bring a large pot of water to a boil and add a generous pinch of salt.", "duration_seconds": 300, "quality_check_question": "Is the water at a rolling boil?"},
            {"instruction": "Add the macaroni and cook, stirring once or twice so it doesn't stick.", "duration_seconds": 420, "quality_check_question": "Is the pasta tender with just a slight bite?"},
            {"instruction": "Drain the macaroni and set it aside.", "duration_seconds": 0, "quality_check_question": ""},
            {"instruction": "In the same pot, melt the butter on medium heat, then whisk in the flour.", "duration_seconds": 60, "quality_check_question": "Is the mixture bubbling and smelling slightly nutty?"},
            {"instruction": "Slowly pour in the milk while whisking, and keep stirring as the sauce thickens.", "duration_seconds": 240, "quality_check_question": "Does the sauce coat the back of a spoon?"},
            {"instruction": "Turn the heat to low and stir in the cheese, mustard powder, black pepper and salt until smooth.", "duration_seconds": 0, "quality_check_question": ""},
            {"instruction": "Fold the macaroni into the cheese sauce and warm it through, then serve.", "duration_seconds": 60, "quality_check_question": ""},
        ],
    },
    "upma": {
        "title": "Upma",
        "cuisine": "South Indian",
        "base_servings": 2,
        "aliases": ["upma", "rava upma", "sooji upma", "suji upma", "uppittu", "uppuma", "oopma", "upama", "sooji", "rava"],
        "ingredients": [
            {"name": "Rava (semolina)", "amount": 1, "unit": "cup"},
            {"name": "Water", "amount": 2.5, "unit": "cups"},
            {"name": "Oil or ghee", "amount": 2, "unit": "tbsp"},
            {"name": "Mustard seeds", "amount": 1, "unit": "tsp"},
            {"name": "Urad dal", "amount": 1, "unit": "tsp"},
            {"name": "Chana dal", "amount": 1, "unit": "tsp"},
            {"name": "Cashews", "amount": 8, "unit": ""},
            {"name": "Curry leaves", "amount": 8, "unit": ""},
            {"name": "Green chillies, chopped", "amount": 2, "unit": ""},
            {"name": "Ginger, finely chopped", "amount": 1, "unit": "tsp"},
            {"name": "Onion, chopped", "amount": 1, "unit": "medium"},
            {"name": "Salt", "amount": 1, "unit": "tsp"},
            {"name": "Lemon juice", "amount": 1, "unit": "tsp"},
            {"name": "Coriander leaves, chopped", "amount": 1, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Dry roast the rava in a pan on medium heat, stirring all the time, then move it to a plate.", "duration_seconds": 240, "quality_check_question": "Does the rava smell toasty and look very lightly golden?"},
            {"instruction": "Heat the oil in the same pan. Add the mustard seeds, and once they splutter add the urad dal, chana dal and cashews.", "duration_seconds": 60, "quality_check_question": "Have the dals and cashews turned golden?"},
            {"instruction": "Add the curry leaves, green chillies, ginger and onion, and sauté.", "duration_seconds": 180, "quality_check_question": "Are the onions soft and translucent?"},
            {"instruction": "Pour in the water, add the salt and bring it to a boil.", "duration_seconds": 180, "quality_check_question": "Is the water at a rolling boil?"},
            {"instruction": "Lower the heat. Add the roasted rava a little at a time while stirring continuously so no lumps form.", "duration_seconds": 0, "quality_check_question": ""},
            {"instruction": "Cover the pan and let it cook on low heat.", "duration_seconds": 180, "quality_check_question": "Has the rava soaked up all the water and turned soft and fluffy?"},
            {"instruction": "Add the lemon juice and coriander, mix gently and serve hot.", "duration_seconds": 0, "quality_check_question": ""},
        ],
    },
    "chithranna": {
        "title": "Chithranna",
        "cuisine": "Karnataka (Lemon Rice)",
        "base_servings": 2,
        "aliases": ["chithranna", "chitranna", "chitrana", "chithrana", "chitra anna", "chithra anna", "chitra", "chithra", "lemon rice", "nimbe chitranna", "citranna"],
        "ingredients": [
            {"name": "Cooked rice, cooled", "amount": 2, "unit": "cups"},
            {"name": "Oil", "amount": 2, "unit": "tbsp"},
            {"name": "Peanuts", "amount": 2, "unit": "tbsp"},
            {"name": "Mustard seeds", "amount": 1, "unit": "tsp"},
            {"name": "Urad dal", "amount": 1, "unit": "tsp"},
            {"name": "Chana dal", "amount": 1, "unit": "tsp"},
            {"name": "Green chillies, slit", "amount": 2, "unit": ""},
            {"name": "Dry red chilli", "amount": 1, "unit": ""},
            {"name": "Curry leaves", "amount": 10, "unit": ""},
            {"name": "Ginger, grated", "amount": 1, "unit": "tsp"},
            {"name": "Asafoetida (hing)", "amount": 0.125, "unit": "tsp"},
            {"name": "Turmeric powder", "amount": 0.25, "unit": "tsp"},
            {"name": "Lemon juice", "amount": 2, "unit": "tbsp"},
            {"name": "Salt", "amount": 0.75, "unit": "tsp"},
            {"name": "Grated coconut", "amount": 2, "unit": "tbsp"},
            {"name": "Coriander leaves, chopped", "amount": 1, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Spread the cooked rice on a large plate to cool, and sprinkle the salt over it.", "duration_seconds": 0, "quality_check_question": ""},
            {"instruction": "Heat the oil in a pan and fry the peanuts on medium heat.", "duration_seconds": 120, "quality_check_question": "Are the peanuts crunchy and lightly browned?"},
            {"instruction": "Add the mustard seeds. Once they splutter, add the urad dal and chana dal.", "duration_seconds": 60, "quality_check_question": "Have the dals turned golden?"},
            {"instruction": "Add the green chillies, dry red chilli, curry leaves, ginger and asafoetida, and sauté for about thirty seconds.", "duration_seconds": 30, "quality_check_question": ""},
            {"instruction": "Turn off the heat and stir in the turmeric so it colours the oil without burning.", "duration_seconds": 0, "quality_check_question": ""},
            {"instruction": "Add the rice to the pan along with the lemon juice, coconut and coriander, and mix gently so the grains don't break.", "duration_seconds": 0, "quality_check_question": ""},
            {"instruction": "Let the chithranna rest so the flavours soak in, then serve.", "duration_seconds": 120, "quality_check_question": "Have a taste. Does it have enough lemon and salt?"},
        ],
    },
}

MENU_TITLES = [r["title"] for r in RECIPES.values()]


class FallbackNoMatch(Exception):
    """Raised when a dish isn't in the built-in demo menu."""

    def __init__(self, query: str):
        self.query = query
        self.message = (
            f"I don't have {query} in my built-in recipes. I can help you cook "
            f"{menu_sentence()}. Which one would you like?"
        )
        super().__init__(self.message)


def menu_sentence() -> str:
    return ", ".join(MENU_TITLES[:-1]) + f", or {MENU_TITLES[-1]}"


# ---------------------------------------------------------------------------
# Matching & scaling
# ---------------------------------------------------------------------------

def _norm(text: str) -> str:
    text = text.lower().replace("&", " and ")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def match_recipe(query: str) -> Optional[str]:
    """Return the key of the closest built-in recipe, or None."""
    q = _norm(query)
    if not q:
        return None

    # 1. Longest alias contained in the query wins ("masala maggi for 2" -> masala_maggi).
    best_key, best_len = None, 0
    for key, recipe in RECIPES.items():
        for alias in recipe["aliases"]:
            if re.search(rf"\b{re.escape(alias)}\b", q) and len(alias) > best_len:
                best_key, best_len = key, len(alias)
    if best_key:
        return best_key

    # 2. Fuzzy match for speech-recognition misspellings ("chitrana", "upmaa").
    alias_to_key = {alias: key for key, r in RECIPES.items() for alias in r["aliases"]}
    words = [w for w in q.split() if not w.isdigit() and w not in {"for", "people", "servings", "make", "cook", "please", "i", "want", "to", "some", "a", "the"}]
    candidates = words + [" ".join(words[i : i + 2]) for i in range(len(words) - 1)] + [" ".join(words)]
    for cand in candidates:
        hit = difflib.get_close_matches(cand, alias_to_key.keys(), n=1, cutoff=0.78)
        if hit:
            return alias_to_key[hit[0]]
    return None


def scale_recipe(key: str, servings: int) -> dict[str, Any]:
    """Return the recipe scaled to `servings`, in the same schema as the live AI flow."""
    base = RECIPES[key]
    factor = servings / base["base_servings"]
    ingredients = []
    for ing in base["ingredients"]:
        amount = round(ing["amount"] * factor, 2) if ing["amount"] else 0.0
        ingredients.append({"name": ing["name"], "amount": amount, "unit": ing["unit"]})
    steps = []
    for i, step in enumerate(base["steps"], start=1):
        s = copy.deepcopy(step)
        s["step_number"] = i
        steps.append(
            {
                "step_number": i,
                "instruction": s["instruction"],
                "duration_seconds": s["duration_seconds"],
                "quality_check_question": s["quality_check_question"],
            }
        )
    return {
        "title": base["title"],
        "cuisine": base["cuisine"],
        "servings": servings,
        "ingredients": ingredients,
        "steps": steps,
        "source": "builtin",
    }


def get_recipe(query: str, servings: int) -> dict[str, Any]:
    key = match_recipe(query)
    if key is None:
        raise FallbackNoMatch(query.strip())
    return scale_recipe(key, servings)


# ---------------------------------------------------------------------------
# Rule-based coach
# ---------------------------------------------------------------------------

_NUM_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30}

_NO = re.compile(r"\b(no|nope|nah|not|not yet|not ready|not really|still|pale|raw|hard|undercooked|runny|watery|more time|need more|needs more|not done|isn t|isnt|aren t|arent|hasn t|hasnt|haven t|havent)\b")
_YES = re.compile(r"\b(yes|yeah|yep|yup|ya|haan|done|ready|finished|perfect|looks good|looks great|all good|it is|they are|it has|they have|golden|boiling|soft|fluffy|tender|thick|brown|translucent|crunchy|mushy|absorbed|fragrant|bubbling)\b")
_QUESTION = re.compile(r"\b(how much|how many|quantity|amount|what is|what s|whats|which|why|can i|should i|how do|how long)\b|\?")
_EXTEND = re.compile(r"\b(?:add|give(?: it)?|another|extra|more|extend(?: by)?)\s+(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|thirty)\s*(?:more\s+)?(min|mins|minute|minutes|sec|secs|second|seconds)\b")
_STOPWORDS = {"powder", "leaves", "chopped", "finely", "grated", "crushed", "slit", "seeds", "juice", "cooled", "cooked", "small", "medium", "for", "boiling", "mixed", "with", "and", "the", "fresh"}


def _spoken_amount(ing: dict[str, Any]) -> str:
    amt = ing["amount"]
    if not amt:
        return f"{ing['name']}, {ing['unit'] or 'to taste'}"
    whole, frac = int(amt), amt - int(amt)
    if frac < 0.06:
        num = str(whole)
    elif abs(frac - 0.5) < 0.04:
        num = f"{whole} and a half" if whole else "half"
    elif abs(frac - 0.25) < 0.04:
        num = f"{whole} and a quarter" if whole else "a quarter"
    elif abs(frac - 0.75) < 0.04:
        num = f"{whole} and three quarters" if whole else "three quarters"
    else:
        num = f"{round(amt, 2):g}"
    return re.sub(r"\s+", " ", f"{num} {ing['unit']} {ing['name']}").strip()


def _find_ingredient(msg: str, recipe: dict[str, Any]) -> Optional[dict[str, Any]]:
    best, best_score = None, 0
    for ing in recipe.get("ingredients") or []:
        words = [w for w in _norm(ing.get("name", "")).split() if len(w) > 2 and w not in _STOPWORDS]
        score = sum(1 for w in words if re.search(rf"\b{re.escape(w)}s?\b", msg))
        if score > best_score:
            best, best_score = ing, score
    return best


def _parse_extend(msg: str) -> Optional[int]:
    m = _EXTEND.search(msg)
    if not m:
        return None
    raw, unit = m.group(1), m.group(2)
    n = int(raw) if raw.isdigit() else _NUM_WORDS.get(raw, 1)
    seconds = n * (60 if unit.startswith("min") else 1)
    return max(10, min(seconds, 3600))


def coach(recipe: dict[str, Any], current_step: int, user_message: str, awaiting_quality_check: bool) -> dict[str, Any]:
    msg = _norm(user_message)
    steps = recipe.get("steps") or []
    step = steps[current_step] if 0 <= current_step < len(steps) else {}

    # "add 2 minutes" / "give it 30 more seconds"
    extra = _parse_extend(msg)
    if extra:
        mins = extra // 60
        label = f"{mins} more minute{'s' if mins != 1 else ''}" if extra >= 60 else f"{extra} more seconds"
        return {"action": "extend_timer", "extra_seconds": extra, "reply": f"Sure, I've added {label}. I'll check back with you."}

    is_question = bool(_QUESTION.search(msg)) or "?" in user_message

    # Ingredient amount questions: "how much salt again?" or just "salt"
    ing = _find_ingredient(msg, recipe)
    just_named = len(msg.split()) <= 3 and not _YES.search(msg) and not _NO.search(msg)
    if ing and (is_question or just_named):
        return {"action": "answer", "reply": f"You need {_spoken_amount(ing)}."}

    if re.search(r"\bhow long\b|\bhow much time\b", msg):
        secs = step.get("duration_seconds", 0)
        if secs:
            mins, rem = divmod(secs, 60)
            parts = ([f"{mins} minute{'s' if mins != 1 else ''}"] if mins else []) + ([f"{rem} seconds"] if rem else [])
            return {"action": "answer", "reply": f"This step takes about {' and '.join(parts)}. I'll tell you when the timer is done."}
        return {"action": "answer", "reply": "This step has no timer. Just say next when you're done."}

    if re.search(r"\bwhat s next\b|\bwhats next\b|\bwhat next\b|\bnext step is\b|\bafter this\b", msg):
        nxt = steps[current_step + 1] if current_step + 1 < len(steps) else None
        if nxt:
            return {"action": "answer", "reply": f"Coming up next: {nxt['instruction']} Say next when you're ready."}
        return {"action": "answer", "reply": "This is the last step. You're almost done!"}

    if not is_question:
        if _NO.search(msg):
            extra = 60 if awaiting_quality_check else 30
            return {"action": "extend_timer", "extra_seconds": extra, "reply": "No problem, let's give it a little more time. I'll check back with you."}
        if _YES.search(msg):
            return {"action": "advance", "reply": "Perfect, that looks great."}

    return {
        "action": "answer",
        "reply": "I'm in demo mode, so I understand simple replies. Say yes when it's ready, not yet if it needs more time, "
        "add two minutes, or ask how much of an ingredient you need.",
    }
