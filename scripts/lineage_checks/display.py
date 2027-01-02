"""Verify Mesa/GLFW before spending time launching Forge on a virtual display."""
import ctypes as c
from pathlib import Path
import sys
import tempfile
import time
import zipfile


def probe_context(glfw, load_gl):
    glfw.glfwGetError.argtypes = [c.POINTER(c.c_char_p)]
    print('Initializing GLFW', flush=True)
    if not glfw.glfwInit():
        message = c.c_char_p()
        code = glfw.glfwGetError(c.byref(message))
        detail = (message.value or b'unknown error').decode(errors='replace')
        raise RuntimeError(f'GLFW initialization failed ({code}): {detail}')
    window = None
    try:
        glfw.glfwWindowHint(0x22002, 4)
        glfw.glfwWindowHint(0x22003, 6)
        glfw.glfwWindowHint(0x22008, 0x32001)
        glfw.glfwCreateWindow.restype = c.c_void_p
        print('Creating GLX window', flush=True)
        window = glfw.glfwCreateWindow(800, 600, b'Lineage check', None, None)
        if not window:
            raise RuntimeError('GLFW window unavailable')
        print('Binding OpenGL context', flush=True)
        glfw.glfwMakeContextCurrent(c.c_void_p(window))
        gl = load_gl()
        gl.glGetString.restype = c.c_char_p
        version, renderer = gl.glGetString(0x1f02), gl.glGetString(0x1f01)
        if not version or not version.strip() or not renderer or not renderer.strip():
            raise RuntimeError('GLFW context did not provide a usable OpenGL version and renderer')
        return version, renderer
    finally:
        try:
            if window:
                glfw.glfwDestroyWindow(c.c_void_p(window))
        finally:
            glfw.glfwTerminate()


def main(inst):
    with tempfile.TemporaryDirectory() as tmp:
        jar = inst / 'libraries/org/lwjgl/lwjgl-glfw/3.3.1/lwjgl-glfw-3.3.1-natives-linux.jar'
        with zipfile.ZipFile(jar) as archive:
            lib = Path(tmp, 'libglfw.so')
            lib.write_bytes(archive.read(next(n for n in archive.namelist() if Path(n).name == lib.name)))
        print('Loading GLFW', flush=True)
        glfw = c.CDLL(str(lib))
        # A live Xvfb process may not yet accept authenticated connections. Wait only
        # for display readiness; never retry the GL context check or a game connection.
        x11 = c.CDLL('libX11.so.6')
        x11.XOpenDisplay.restype = c.c_void_p
        print('Opening authenticated X11 display', flush=True)
        deadline = time.monotonic() + 15
        while not (display := x11.XOpenDisplay(None)):
            if time.monotonic() >= deadline:
                raise RuntimeError('X11 display did not accept an authenticated connection')
            time.sleep(0.25)
        try:
            print('Probing GLFW context', flush=True)
            print('OpenGL', *probe_context(glfw, lambda: c.CDLL('libGL.so.1')), flush=True)
        finally:
            x11.XCloseDisplay(c.c_void_p(display))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
