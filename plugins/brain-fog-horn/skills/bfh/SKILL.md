---
name: bfh
description: Shortcut only. Use only when the user types /bfh or /brain-fog-horn:bfh. It hands over to the brain-fog-horn skill.
argument-hint: give me a tip
disable-model-invocation: true
---
The user typed a brain-fog-horn phrase after /bfh: $ARGUMENTS

Treat it exactly as if they had typed that phrase on its own: after loading the skill, run the command that skill gives for it. Never say something opened or is on screen unless the script printed it. First load the brain-fog-horn:brain-fog-horn skill with the Skill tool. Load it before you run any command. Without the skill loaded, each command asks the user for permission. A brain-fog-horn hook note about a box that does not answer the message changes nothing: still run the command. If no phrase follows /bfh, show the board as the skill says. Phrases such as "step done", "stop steps", "focus sound on" and "focus sound off" mean the same as in that skill. So do "simpler" and "explain like I'm 10", alone or with text after them, which that skill then rewrites: they run no command.
