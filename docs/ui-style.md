# Dashboard look: soft brutalism

Status: approved 2026-12-10. The maintainer picked style A ("suave") from the three mockups in `docs/mockups/`.

## Problem

The dashboard looks like a wireframe. The main use is a quick look on a phone, but the phone layout puts a short
map above a long list. There are 8 text links in the top bar. Actions such as "Centrar" and "Llamar" are underlined
text, not buttons. All people are the same orange dot.

## Calls

- **Look.** Cream paper, black ink outlines of 2 px, hard shadows of 3 px offset, corners of 10–12 px. The primary
  color is yellow `#ffd23f`. The system font at weights 700–800. No web fonts and no icon fonts (C-4).
- **Outlines go on things that a user touches**: buttons, cards, the panel, the tab bar, map markers. The map
  stays calm so the people stand out.
- **One color for each person**, from 6 flat colors, chosen by the subject ID. No database change. The color is the
  same on the avatar, the map marker and the history route.
- **Phone (< 900 px):** a full-screen map, a panel at the bottom and a tab bar under it. A tap on the panel handle
  makes the panel small or large. There is no drag gesture.
- **Wide screen (≥ 900 px):** the tab bar goes to the top. The panel floats on the left of the map.
- **Tabs:** Mapa, Historial, Lugares, Alertas, Más. "Más" opens a menu with Compartir, Teléfonos, Perfil,
  Personas (staff only) and Salir.
- **People on the live map** are HTML markers: a colored circle with the `tid`, and the name below. A point older
  than 1 h is gray.
- **Person card:** avatar, name, a status line, battery. The status line says "En <lugar>" when the point is inside
  one of the user's own places. A tap on a card centers the map and shows the actions.
- **Icons** are one inline SVG sprite in the base template. The page makes no extra request for them.
- **Base map:** the Protomaps "light" flavor with a cream background and earth, so the map matches the paper.
- **Long help text** on the places page goes into a "¿Qué es esto?" box that the user opens.
- **Other pages** (forms, lists, tables) change through CSS only, plus button classes where a link is an action.

## Not in this change

Dark mode, a drag gesture on the panel, photos as avatars, an installable app, new functions, text changes other
than labels.

## Check

`./selftest.sh` passes. `tools/screenshot.mjs` shows each page at phone and wide sizes with no console errors and
no outside requests. The maintainer looks at the screenshots before a deploy.
