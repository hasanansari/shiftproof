"""Guesses how many tokens a text has, without the tokenizer of any provider."""

from math import ceil

# Most of a prompt is JSON full of dates, times and ids, which takes about twice as many
# tokens as prose of the same length (decision 215).
CHARACTERS_PER_TOKEN = 2


def estimated_tokens(text: str) -> int:
    return ceil(len(text) / CHARACTERS_PER_TOKEN)
