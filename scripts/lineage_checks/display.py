"""Verify Mesa/GLFW before spending time launching Forge on a virtual display."""
import ctypes as c
from pathlib import Path
import sys, tempfile, time, zipfile

with tempfile.TemporaryDirectory() as tmp:
    jar=Path(sys.argv[1])/'libraries/org/lwjgl/lwjgl-glfw/3.3.1/lwjgl-glfw-3.3.1-natives-linux.jar'
    with zipfile.ZipFile(jar) as archive:
        lib=Path(tmp,'libglfw.so')
        lib.write_bytes(archive.read(next(n for n in archive.namelist() if Path(n).name==lib.name)))
    glfw=c.CDLL(str(lib))
    # A live Xvfb process may not yet accept authenticated connections. Wait only
    # for display readiness; never retry the GL context check or a game connection.
    x11 = c.CDLL('libX11.so.6')
    x11.XOpenDisplay.restype = c.c_void_p
    deadline = time.monotonic() + 15
    while not (display := x11.XOpenDisplay(None)):
        if time.monotonic() >= deadline:
            raise RuntimeError('X11 display did not accept an authenticated connection')
        time.sleep(0.25)
    x11.XCloseDisplay(c.c_void_p(display))
    glfw.glfwGetError.argtypes = [c.POINTER(c.c_char_p)]
    if not glfw.glfwInit():
        message = c.c_char_p()
        code = glfw.glfwGetError(c.byref(message))
        detail = (message.value or b'unknown error').decode(errors='replace')
        raise RuntimeError(f'GLFW initialization failed ({code}): {detail}')
    glfw.glfwWindowHint(0x22002,4);glfw.glfwWindowHint(0x22003,6);glfw.glfwWindowHint(0x22008,0x32001)
    glfw.glfwCreateWindow.restype=c.c_void_p
    window=glfw.glfwCreateWindow(800,600,b'Lineage check',None,None)
    if not window:raise RuntimeError('GLFW window unavailable')
    glfw.glfwMakeContextCurrent(c.c_void_p(window))
    gl=c.CDLL('libGL.so.1');gl.glGetString.restype=c.c_char_p
    print('OpenGL',gl.glGetString(0x1f02),gl.glGetString(0x1f01))
    glfw.glfwDestroyWindow(c.c_void_p(window));glfw.glfwTerminate()
