"""Recipes (`base:`): parametric bodies that return the same structure a hand-written character has (colors, parts,
eyes, mouth, poses, motions, sheet), so the character file can remove, override or extend anything they make."""
from studio_figure import figure
from studio_beast import beast

RECIPES = {'figure': figure, 'beast': beast}
