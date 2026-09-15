"""Merge actual form edits without quantizing untouched scientific values."""

from .._compat import compat_zip as zip


def merge_form_edits(original, previous_display, new_display):
    if new_display == previous_display:
        return original
    if all(isinstance(value, dict) for value in (original, previous_display, new_display)):
        return {
            key: merge_form_edits(original[key], previous_display[key], value)
            if key in original and key in previous_display
            else value
            for key, value in new_display.items()
        }
    if all(isinstance(value, list) for value in (original, previous_display, new_display)) and len(
        original
    ) == len(previous_display) == len(new_display):
        return [
            merge_form_edits(a, b, c)
            for a, b, c in zip(original, previous_display, new_display, strict=True)
        ]
    return new_display
