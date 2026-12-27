# Atenovra

Conocimiento sin ruido: noticias y conocimiento de fuentes fiables, por temas. Proyecto personal, sin publicidad ni ánimo de lucro. No está asociado a ninguna de las fuentes que cita.

- `web/`: la página, tal como se publica en GitHub Pages. No necesita ningún otro servicio.
- `recoger.py`: lee los canales de las fuentes y actualiza `web/`. Solo usa Python y curl.
- `.github/workflows/publicar.yml`: publica `web/` cuando cambia.
- `.github/workflows/recoger.yml`: recoge noticias cada mañana y varias veces más durante el día.

Si las noticias dejan de actualizarse: entra en Actions, elige «Recoger noticias» y pulsa «Enable workflow» o «Run workflow».

Los textos pertenecen a sus autores y medios, con la licencia que se indica al pie de cada noticia. Solo se publica entero lo que su licencia permite. Las letras Manrope y Atkinson Hyperlegible tienen licencia OFL (`web/letras/`).

¿Eres titular de un contenido y quieres que se retire? Abre un aviso en la pestaña Issues.
