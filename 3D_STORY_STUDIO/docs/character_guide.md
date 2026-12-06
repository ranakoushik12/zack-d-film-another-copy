# Character Consistency Guide

All productions star **Kip Lumen** (`characters/main_character/kip_lumen.json`), documented in `characters/character_bible.md`.

## Locked Rules
- **Height & Proportions**: `1.74 m`, `6.8` head-to-body ratio.
- **Skin Material**: `#D29B76`, roughness `0.48`, subsurface weight `0.22`.
- **Outfit**: Terracotta quilted vest (`#C95B34`), slate-teal turtleneck (`#214E59`), charcoal trousers (`#272C33`), espresso boots (`#3E271E`) with brass buckles (`#C79A3B`).
- **Distinguishing Features**: Brass pocket magnifier on left vest strap, front-left cowlick tuft, amber-hazel irises (`#C9822B`).

## Running the Validator
```bash
python main.py check-character
```
Every render and quality-control check also executes `check_character_consistency()` automatically against the storyboard and character spec.
