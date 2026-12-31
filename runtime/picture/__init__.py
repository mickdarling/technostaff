"""The program that draws: from the numbers of one picture to its pixels, on a graphics unit.

``numbers.py`` packs one ``projection_engine.Order`` into a flat block that every shader reads. Four small shaders run
one after the other:

1. ``mask.glsl``   for each cell of 8 x 8 pixels: may light go there at all?
2. ``scene.glsl``  the hall behind the wall, for whoever looks at it. It knows nothing about heads.
3. ``last.glsl``   scene and strip times mask. Only this one draws into the picture that is shown.
4. ``small.glsl``  the finished picture once more, small: the brightest pixel of every cell.

``card.py`` runs them on a desktop, ``es.py`` through OpenGL ES, as on the staff's Raspberry Pi. ``screen.py`` has what
both share.

``proof.py`` then looks at that small picture with sums of its own. If light would reach a head, or if the edge strip
has gone, the picture is not shown.

``exact.py`` does the same for single pixels in plain Python, with the project's own ray tracing. The shaders are tested
against it.
"""
