# Pipeline StickWobble

Plantillas que usa la tarea diaria para producir cortos verticales (1080x1920, 30 fps).

- `draw_ejemplo.py`: animación 2D con cairo (personajes, fondos, efectos). Cada corto nuevo copia este archivo y reescribe las funciones `shot_*` y la lista `SHOTS` según el guion y los tiempos del audio.
  - Stills: `python3 draw.py stills "0,100,..."`  · Escena: `python3 draw.py scene <i>` → `scenes/sXX.mp4`
- `audio_mix.py`: música y efectos sintetizados, mezclados al 50 % del nivel de la voz (`voice.wav` → `mix.wav`).
- Unir: concat de `scenes/*.mp4` con `-c copy`, añadir `mix.wav`, normalizar a -14 LUFS.

Vídeos publicados: `videos/AAAA-MM-DD-slug.mp4`, miniaturas en `thumbs/`. El enlace raw de GitHub es el que descargan YouTube e Instagram.
