---
title: Mario RL - KI-Vision
emoji: 🍄
colorFrom: red
colorTo: green
sdk: gradio
sdk_version: 5.35.0
app_file: app.py
pinned: false
---

# 🍄 Super Mario Bros – KI-Vision Demo

Ein Reinforcement-Learning-Agent spielt Super Mario Bros **nur aus den Pixeln** –
und hat damit **das komplette Spiel durchgespielt: alle 32 Level**, jedes davon in
20 von 20 deterministischen Läufen bis zur Flagge.

Wähle ein Level und schau zu – optional mit **Grad-CAM-Overlay**, das zeigt,
**worauf das neuronale Netz** bei jeder Entscheidung achtet (rot = wichtig).

**Wo anfangen?**

| Level | Warum sehenswert |
|---|---|
| **8-4** | Das Finale: Bowser, Feuer und Hämmer – der Agent läuft hindurch und berührt die Axt |
| **4-4** | Ein Labyrinth, in dem der Agent zuerst lernte, im Kreis zu laufen – weil genau das belohnt wurde |
| **2-1** | Der Trampolin-Sprung, den reines Training in 12 Millionen Schritten nie gefunden hat |
| **1-1** | Der Klassiker – als einziges Level mit selbst implementiertem Double DQN gelöst |

## Wie es funktioniert

- **Algorithmen:** Level 1‑1 per selbst implementiertem **Double DQN** (PyTorch),
  alle übrigen per **PPO** (Stable-Baselines3) – gleiche Pixel-Pipeline.
- **Eingabe:** 4 gestapelte Graustufen-Frames (84×84), Frame-Skipping.
- **Erklärbarkeit:** Grad-CAM auf dem letzten Convolution-Layer (per Checkbox
  ein-/ausblendbar) – für DQN (Q-Wert) wie PPO (Aktions-Logit).
- **Wenn Training nicht reicht:** An den härtesten Stellen half eine
  **Go-Explore-Savestate-Suche** plus **Behavior Cloning**; bei Level 5‑3 genügte
  sogar **Transfer Learning** von einem baugleichen Level aus Welt 1.

Die Läufe wurden **vorab auf trainierter Hardware berechnet** (volle Episoden bis
zur Flagge) und liegen als MP4 bei – der Space zeigt sie **sofort**, ohne ML-Stack
und ohne Wartezeit. Das RL-Können steckt in den Modellen; die Demo zeigt es.

Projekt, Code und die Geschichte hinter jedem Level:
<https://github.com/Spla4sH/mario-reinforcement>
