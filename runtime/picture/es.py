"""Runs the four shaders through OpenGL ES 3, which is what the Raspberry Pi of the staff offers.

No package is needed for it: Python's own ctypes calls libEGL and libGLESv2, which come with the system (on Raspberry
Pi OS in ``libegl1`` and ``libgles2``). No window, no desktop and no screen are needed either. The folder of another
pair of libraries, such as ANGLE's, can be given with the variable ``TECHNOSTAFF_GLES``.

The numbers below are from Khronos' public headers ``egl.h``, ``eglext.h`` and ``gl3.h``.
"""
from __future__ import annotations

import ctypes as ct
import ctypes.util
import os
from pathlib import Path
from typing import Any

from ..projection_engine import Order
from . import numbers
from .screen import SAMPLERS, Painter

EGL_EXTENSIONS, EGL_NONE = 0x3055, 0x3038
EGL_SURFACELESS_MESA = 0x31DD
EGL_OPENGL_ES_API, EGL_RENDERABLE_TYPE, EGL_ES3_BIT, EGL_SURFACE_TYPE, EGL_PBUFFER_BIT = 0x30A0, 0x3040, 0x40, 0x3033, 1
EGL_CLIENT_VERSION, EGL_WIDTH, EGL_HEIGHT, EGL_DRAW, EGL_READ = 0x3098, 0x3057, 0x3056, 0x3059, 0x305A

VERTEX, FRAGMENT, COMPILED, LINKED, LOG_LENGTH = 0x8B31, 0x8B30, 0x8B81, 0x8B82, 0x8B84
TEXTURE_2D, TEXTURE0, RGBA8, RGBA, BYTES = 0x0DE1, 0x84C0, 0x8058, 0x1908, 0x1401
MAG, MIN, WRAP_S, WRAP_T, LINEAR, CLAMP = 0x2800, 0x2801, 0x2802, 0x2803, 0x2601, 0x812F
FRAME, COLOUR0, COMPLETE, COLOUR_BIT = 0x8D40, 0x8CE0, 0x8CD5, 0x4000
TRIANGLES, RENDERER, VERSION, BLEND, DITHER, PACK = 4, 0x1F01, 0x1F02, 0x0BE2, 0x0BD0, 0x0D05


class NoGraphics(RuntimeError):
    """There is no OpenGL ES 3 here, or it refused something."""


def _library(name: str) -> ct.CDLL:
    folder = os.environ.get("TECHNOSTAFF_GLES")
    if folder:
        found = sorted(p for p in Path(folder).glob(f"lib{name}.*") if ".so" in p.name or p.suffix == ".dylib")
        path = str(found[0]) if found else None
    else:
        path = ctypes.util.find_library(name)
    if path is None:
        raise NoGraphics(f"lib{name} is not here. On Raspberry Pi OS: sudo apt install libegl1 libgles2")
    return ct.CDLL(path)


class Unit:
    """One graphics unit, ready to draw into its own memory."""

    def __init__(self) -> None:
        self.gl = _library("GLESv2")  # first: ANGLE's libEGL looks for it
        self.egl = egl = _library("EGL")
        for name in ("eglGetDisplay", "eglGetPlatformDisplay", "eglCreateContext", "eglCreatePbufferSurface",
                     "eglGetCurrentDisplay", "eglGetCurrentContext", "eglGetCurrentSurface"):
            getattr(egl, name).restype = ct.c_void_p
        egl.eglQueryString.restype = ct.c_char_p
        self.gl.glGetString.restype = ct.c_char_p
        self.gl.glClearColor.argtypes = [ct.c_float] * 4
        self.before = self._current()
        self.display = self._display()
        config, count = ct.c_void_p(), ct.c_int()
        wanted = self._list(EGL_RENDERABLE_TYPE, EGL_ES3_BIT, EGL_SURFACE_TYPE, EGL_PBUFFER_BIT)
        self._ask(egl.eglBindAPI(EGL_OPENGL_ES_API), "OpenGL ES")
        self._ask(egl.eglChooseConfig(self.display, wanted, ct.byref(config), 1, ct.byref(count)) and count.value,
                  "a way to draw with OpenGL ES 3")
        self.context = self._ask(egl.eglCreateContext(self.display, config, None, self._list(EGL_CLIENT_VERSION, 3)),
                                 "an OpenGL ES 3 context")
        self.surface = egl.eglCreatePbufferSurface(self.display, config, self._list(EGL_WIDTH, 16, EGL_HEIGHT, 16))
        self.use()
        self.name = f"{self.gl.glGetString(RENDERER).decode()}, {self.gl.glGetString(VERSION).decode()}"

    @staticmethod
    def _list(*values: int) -> Any:
        return (ct.c_int * (len(values) + 1))(*values, EGL_NONE)

    def _ask(self, answer: Any, what: str) -> ct.c_void_p:
        if not answer:
            raise NoGraphics(f"no {what} here (EGL error {self.egl.eglGetError():#x})")
        return ct.c_void_p(answer)

    def _display(self) -> ct.c_void_p:
        """The graphics unit itself where the system offers that, so that no desktop has to run."""
        offers = self.egl.eglQueryString(None, EGL_EXTENSIONS) or b""
        tries = []
        if b"EGL_MESA_platform_surfaceless" in offers:
            tries.append(self.egl.eglGetPlatformDisplay(EGL_SURFACELESS_MESA, None, None))
        tries.append(self.egl.eglGetDisplay(None))
        for display in tries:
            if display and self.egl.eglInitialize(ct.c_void_p(display), None, None):
                return ct.c_void_p(display)
        raise NoGraphics(f"no graphics unit answers (EGL error {self.egl.eglGetError():#x})")

    def _current(self) -> tuple[int, list[ct.c_void_p]]:
        """Who draws in this thread now. There is only one, and it may be somebody else."""
        egl = self.egl
        return egl.eglQueryAPI(), [ct.c_void_p(p) for p in (
            egl.eglGetCurrentDisplay(), egl.eglGetCurrentSurface(EGL_DRAW), egl.eglGetCurrentSurface(EGL_READ),
            egl.eglGetCurrentContext())]

    def use(self) -> None:
        """From now on this one draws in this thread."""
        surface = ct.c_void_p(self.surface)
        self._ask(self.egl.eglMakeCurrent(self.display, surface, surface, self.context), "drawing in this thread")

    def close(self) -> None:
        """Lets whoever drew before go on."""
        if self.egl.eglGetCurrentContext() == self.context.value:
            api, others = self.before
            if api:
                self.egl.eglBindAPI(api)
            if not (others[0] and others[3] and self.egl.eglMakeCurrent(*others)):
                self.egl.eglMakeCurrent(self.display, None, None, None)
        self.egl.eglDestroyContext(self.display, self.context)
        if self.surface:
            self.egl.eglDestroySurface(self.display, ct.c_void_p(self.surface))

    def program(self, vertex: str, fragment: str) -> int:
        gl, program = self.gl, self.gl.glCreateProgram()
        for kind, text in ((VERTEX, vertex), (FRAGMENT, fragment)):
            shader, source = gl.glCreateShader(kind), ct.c_char_p(text.encode())
            gl.glShaderSource(shader, 1, ct.byref(source), None)
            gl.glCompileShader(shader)
            self._check(shader, COMPILED, gl.glGetShaderiv, gl.glGetShaderInfoLog)
            gl.glAttachShader(program, shader)
        gl.glLinkProgram(program)
        self._check(program, LINKED, gl.glGetProgramiv, gl.glGetProgramInfoLog)
        return program

    @staticmethod
    def _check(thing: int, what: int, ask: Any, tell: Any) -> None:
        good, size = ct.c_int(), ct.c_int()
        ask(thing, what, ct.byref(good))
        if not good.value:
            ask(thing, LOG_LENGTH, ct.byref(size))
            text = ct.create_string_buffer(max(1, size.value))
            tell(thing, len(text), None, text)
            raise NoGraphics(f"the driver refuses a shader: {text.value.decode(errors='replace').strip()}")

    def target(self, width: int, height: int) -> tuple[int, int]:
        """A picture in the unit's memory, and the frame to draw into it."""
        gl, texture, frame = self.gl, ct.c_uint(), ct.c_uint()
        gl.glGenTextures(1, ct.byref(texture))
        gl.glBindTexture(TEXTURE_2D, texture)
        gl.glTexStorage2D(TEXTURE_2D, 1, RGBA8, width, height)
        for name, value in ((MAG, LINEAR), (MIN, LINEAR), (WRAP_S, CLAMP), (WRAP_T, CLAMP)):
            gl.glTexParameteri(TEXTURE_2D, name, value)
        gl.glGenFramebuffers(1, ct.byref(frame))
        gl.glBindFramebuffer(FRAME, frame)
        gl.glFramebufferTexture2D(FRAME, COLOUR0, TEXTURE_2D, texture, 0)
        if gl.glCheckFramebufferStatus(FRAME) != COMPLETE:
            raise NoGraphics(f"no picture of {width} x {height} here")
        return texture.value, frame.value


class EsPainter(Painter):
    def __init__(self, width: int = 1280, height: int = 720, cell: int = numbers.CELL, detail: int = 1):
        super().__init__(width, height, cell, detail)
        self.unit = unit = Unit()
        self.name, gl = unit.name, unit.gl
        empty = ct.c_uint()
        gl.glGenVertexArrays(1, ct.byref(empty))
        gl.glBindVertexArray(empty)
        for what in (BLEND, DITHER):
            gl.glDisable(what)
        gl.glPixelStorei(PACK, 1)
        gl.glClearColor(0.0, 0.0, 0.0, 0.0)
        self.programs = {name: unit.program(numbers.corners("es"), numbers.shader(name, "es"))
                         for name in numbers.SHADERS}
        self.blocks = {name: gl.glGetUniformLocation(p, b"order") for name, p in self.programs.items()}
        for name, sampler, place in SAMPLERS:
            gl.glUseProgram(self.programs[name])
            gl.glUniform1i(gl.glGetUniformLocation(self.programs[name], sampler.encode()), place)
        self.targets = {name: unit.target(*size) for name, size in self.sizes.items()}

    def draw(self, order: Order, stamp: int) -> bytes:
        self.unit.use()
        return super().draw(order, stamp)

    def _run(self, name: str, block: bytes, *sources: str) -> None:
        gl = self.unit.gl
        gl.glUseProgram(self.programs[name])
        gl.glUniform4fv(self.blocks[name], numbers.SIZE, block)  # what lies beyond the shader's last number is left out
        for place, source in enumerate(sources):
            gl.glActiveTexture(TEXTURE0 + place)
            gl.glBindTexture(TEXTURE_2D, self.targets[source][0])
        gl.glBindFramebuffer(FRAME, self.targets[name][1])
        gl.glViewport(0, 0, *self.sizes[name])
        gl.glClear(COLOUR_BIT)
        gl.glDrawArrays(TRIANGLES, 0, 3)

    def read(self, name: str) -> bytes:
        width, height = self.sizes[name]
        out = ct.create_string_buffer(4 * width * height)
        self.unit.use()
        self.unit.gl.glBindFramebuffer(FRAME, self.targets[name][1])
        self.unit.gl.glReadPixels(0, 0, width, height, RGBA, BYTES, out)
        return out.raw

    def _trouble(self) -> str:
        error = self.unit.gl.glGetError()
        return f"OpenGL ES reports error {error:#x}" if error else ""


def missing() -> str | None:
    """Why this cannot draw here, in a few words. None if it can."""
    try:
        Unit().close()
    except (NoGraphics, OSError, AttributeError) as e:  # the last: a library that lacks something
        return str(e)
    return None
