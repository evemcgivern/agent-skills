---
name: fog
description: Shortcut only. Use only when the user types /fog or /brain-fog-horn:fog. It hands over to the brain-fog-horn skill.
argument-hint: give me a tip
disable-model-invocation: true
---
The user typed a brain-fog-horn phrase after /fog: $ARGUMENTS

Treat it exactly as if they had typed that phrase on its own. First load the brain-fog-horn:brain-fog-horn skill with the Skill tool. Load it before you run any command. Without the skill loaded, each command asks the user for permission. If a brain-fog-horn hook note says a box is already on screen, do nothing more than that note allows. If no phrase follows /fog, show the board as the skill says. Phrases such as "step done", "stop steps", "focus sound on" and "focus sound off" mean the same as in that skill.
